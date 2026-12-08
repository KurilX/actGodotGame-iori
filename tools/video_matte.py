"""白底视频抠图：两个引擎，一个讲究质量，一个讲究速度。

**model（默认）**：`anime-seg` 的 isnetis.onnx —— 二次元角色抠图的事实标准，
就是 `rembg` 里 `isnet-anime` 用的同一套权重（原仓库 skytnt/anime-seg）。
它对「白衬衫 / 白袜子 / 白刀身」这种和背景同色的主体有正确判断，
泛洪算法在这类图上会啃掉袖子（实测整条手臂被抠穿）。

**flood**：从画面边缘泛洪的连通域算法，几十毫秒一帧。
只用在不值得跑模型的地方：胶片条缩略图、模型不可用时的兜底。

为什么不做「先泛洪再模型」：两者判据冲突，混合只会互相拆台。
选哪个引擎由页面上的开关决定，导出的 PNG 用当前选中的引擎。
"""
from __future__ import annotations

import threading
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

# 渲染版本号：抠图算法改了就要 +1，让服务端/前端的磁盘缓存自动失效。
# 不做这件事的话，改了算法但参数签名没变，用户看到的还是旧缓存图
# （这个坑真实踩过：改了 edge_extend 之后工作台一直显示带白边的旧图）。
RENDER_VERSION = 3

# ---------------------------------------------------------------- 通用

# 视频编码在画面最外圈留了 1~4px 暗边（实测首/末 3 行亮度掉到 210），一律当背景
BORDER = 4
# 背景亮度容差：背景本体 248~251，往下浮这么多都算背景
BG_LUM_TOL = 16
# 背景必须是低饱和的灰白。刀光是暖白 (235,226,211)，chroma≈25，卡在这里外面
BG_MAX_CHROMA = 12
# 去白边：轮廓外圈的颜色回填圈数。
# 视频压缩会把纸白糊进描边最外几圈，把这圈颜色换成内芯色（形状不变）。
# 3 圈最干净；代价是描边会略粗一点，对这个画风是无害的。
DESPILL_REPAINT = 3
# 轮廓收缩：模型给的边界比真实轮廓宽约 1px，那圈是「角色色 + 纸白」的混合。
# 直接腐蚀 1px 比涂颜色彻底；本素材有 2px 深色描边，收 1px 看不出来。
DESPILL_SHRINK = 1
# 内部白缝剔除：**默认关闭**。见 despill() 的说明。
DESPILL_SEAMS = False
DESPILL_SEAM_MAX_AREA = 60
DESPILL_SEAM_TOL = 4
# 落地影：暖棕，比背景暗一截且 R 明显大于 B
SHADOW_R_MIN = 90
SHADOW_RB_MIN = 22
SHADOW_MIN_AREA = 40
# 模型二值化阈值：越高质量越好但会啃细节；0.5 是 segmentation 常用值
MODEL_THRESHOLD = 0.5

MODEL_PATH = Path(__file__).resolve().parent / "vendor" / "models" / "isnetis.onnx"
_MODEL_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
_MODEL_STD = np.array([0.229, 0.224, 0.225], np.float32)
_MODEL_SIZE = 1024

# RMBG-1.4（BRIA）：通用抠图里最强的开源权重之一，对「主体内部漏进背景」
# 比 anime-seg 克制得多（实测白缝像素 6.3% vs 8.1%）。
# 归一化不同：RMBG 用 0.5/1.0，别和 anime-seg 搞混。
RMBG_PATH = Path(__file__).resolve().parent / "vendor" / "models" / "rmbg14.onnx"
_RMBG_MEAN = np.array([0.5, 0.5, 0.5], np.float32)
_RMBG_STD = np.array([1.0, 1.0, 1.0], np.float32)

_sess = None
_sess_lock = threading.Lock()
_rmbg_sess = None
_rmbg_lock = threading.Lock()


def _thread_count() -> int:
    """推理线程数：按实际核数来，不要硬编码。

    本机 12 核实测 12 线程最快；但部署到 2 核服务器后，硬编码 12 会让
    onnxruntime 起 12 个线程抢 2 个核，上下文切换把单帧拖到 20 秒
    （本机同等模型只要 3-4 秒）。取 min(核数, 12)，并允许环境变量覆盖。
    """
    import os

    env = (os.environ.get("MATTE_THREADS") or "").strip()
    if env.isdigit() and int(env) > 0:
        return int(env)
    try:
        import os as _os
        cores = len(_os.sched_getaffinity(0))  # Linux 下更准（尊重 cgroup 限制）
    except (AttributeError, OSError):
        cores = os.cpu_count() or 4
    return max(1, min(cores, 12))


def _mem_low_power() -> bool:
    """内存吃紧的机器上启用省内存模式。

    1.8GB 的小机器把 onnxruntime 默认内存 arena 撑到 1GB+，推理时会被
    内核 OOM-killer 直接 SIGKILL（表现为「精修跑一半服务就死」）。
    省内存模式（关闭内存 arena + 顺序执行）能砍掉一部分峰值，
    代价是慢一些 —— 内存不够时，慢总比被杀强。

    判据用 MemTotal，阈值 2.5GB。实测这台机器 MemTotal=1.87GB：
    原先写 1.6GB 导致判定为「不是小机器」，省内存模式根本没启用。
    """
    import os
    env = (os.environ.get("MATTE_LOW_MEMORY") or "").strip().lower()
    if env in ("1", "true", "yes", "on"):
        return True
    if env in ("0", "false", "no", "off"):
        return False
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return kb < 2_600_000   # 2.6GB
    except OSError:
        pass
    return False


def _make_session(path: Path):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    n = _thread_count()
    opts.intra_op_num_threads = n
    opts.inter_op_num_threads = 1
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    if _mem_low_power():
        # 关掉内存 arena（默认会预分配并长期持有大块内存），
        # 并让算子顺序执行而不是并行抢占 —— 两者合计把小机器上的
        # 峰值内存压到一半左右。实测 1.8G 机器上不会再被 OOM 杀。
        opts.enable_cpu_mem_arena = False
        opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    return ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])


def model_available(which: str = "anime") -> bool:
    return (RMBG_PATH if which == "rmbg" else MODEL_PATH).is_file()


def _session(which: str = "anime"):
    """懒加载 + 单例。onnxruntime 的 session 创建要 1~2 秒，不能每帧建一个。"""
    global _sess, _rmbg_sess
    if which == "rmbg":
        if _rmbg_sess is not None:
            return _rmbg_sess
        with _rmbg_lock:
            if _rmbg_sess is None:
                _rmbg_sess = _make_session(RMBG_PATH)
            return _rmbg_sess
    if _sess is not None:
        return _sess
    with _sess_lock:
        if _sess is None:
            _sess = _make_session(MODEL_PATH)
        return _sess


def _bg_luminance(lum: np.ndarray) -> float:
    """用画面内侧一圈的中位数当背景亮度，每帧自适应（实测帧间只差 1 级）。"""
    ring = np.concatenate([
        lum[BORDER:BORDER + 8, :].ravel(), lum[-BORDER - 8:-BORDER, :].ravel(),
        lum[:, BORDER:BORDER + 8].ravel(), lum[:, -BORDER - 8:-BORDER].ravel(),
    ])
    return float(np.median(ring))


def bg_color(rgb: np.ndarray) -> np.ndarray:
    """背景色：四角各取一块的中位数。比「全图众数」稳，不会被大片白衣服带偏。"""
    h, w = rgb.shape[:2]
    band = max(8, min(60, h // 20, w // 20))
    corners = [rgb[:band, :band], rgb[:band, -band:],
               rgb[-band:, :band], rgb[-band:, -band:]]
    return np.median(np.concatenate([c.reshape(-1, 3) for c in corners]), axis=0)


def _repaint_ring(rgb: np.ndarray, mask: np.ndarray, iters: int) -> np.ndarray:
    """把 mask 最外 iters 圈的颜色换成「真正内芯」的颜色（mask 本身不变）。

    只动 RGB、不动 alpha：形状和像素阶梯完整保留，只是不再被纸白污染。
    参考色必须取「腐蚀 iters 圈之后的内芯」——拿紧邻内圈当参考等于把白涂到白上，
    迭代多少轮都削不干净（sheet_cutter 里同一个坑）。
    """
    if iters <= 0:
        return rgb.astype(np.uint8).copy()
    core = ndimage.binary_erosion(mask, iterations=iters)
    if not core.any():
        return rgb.astype(np.uint8).copy()
    band = mask & ~core
    if not band.any():
        return rgb.astype(np.uint8).copy()
    out = rgb.astype(np.float32).copy()
    idx = ndimage.distance_transform_edt(
        ~core, return_distances=False, return_indices=True)
    out[band] = out[idx[0][band], idx[1][band]]
    return np.clip(out, 0, 255).astype(np.uint8)


def edge_extend(rgb: np.ndarray, alpha: np.ndarray, iters: int = 0) -> np.ndarray:
    """把透明区的 RGB 用最近的「不透明像素颜色」填满（color bleed）。

    为什么必须做：PNG 的透明区仍然带着 RGB 值。抠图后那些像素是原始纸白
    （实测 249,248,247），浏览器缩放/抗锯齿时是按普通插值算的，白色就会
    **渗进边缘**——于是原尺寸看很干净，页面上缩小显示却有一圈白边。
    把透明区的 RGB 换成邻近角色色之后，渗出来的就是角色色，白边消失。

    `iters=0` 表示填到整个透明区（用距离变换，O(n)）。
    """
    known = alpha > 0
    if not known.any() or known.all():
        return rgb
    idx = ndimage.distance_transform_edt(
        ~known, return_distances=False, return_indices=True)
    out = rgb.astype(np.uint8).copy()
    out[~known] = rgb[idx[0][~known], idx[1][~known]]
    return out


def despill(rgb: np.ndarray, alpha: np.ndarray,
            tol: int = DESPILL_SEAM_TOL, max_area: int = DESPILL_SEAM_MAX_AREA,
            repaint: int = DESPILL_REPAINT,
            seams: bool = DESPILL_SEAMS,
            shrink: int = DESPILL_SHRINK) -> tuple[np.ndarray, np.ndarray]:
    """去掉抠图后残留的纸白：收缩外圈 + 轮廓颜色回填（默认），内部白缝（可选）。

    **收缩外圈（默认 1px）**：模型给的边界比真实轮廓宽 1 像素，那圈像素本身
    就是「角色色 + 纸白」的混合，看起来发白。直接腐蚀 1px 比回填颜色更彻底，
    代价是轮廓细一点点 —— 对这个像素画风（有 2px 深色描边）完全看不出来。

    **轮廓回填**：把最外几圈 RGB 换成内芯色，形状不变。收缩后仍然做一遍，
    因为视频压缩把纸白糊得比较深。

    **内部白缝（默认关）**：头发之间、胳膊缝里确实会漏进纸白，但白衬衫、
    白袜子、刀身和纸白是同一个颜色，任何「按颜色 + 小面积」的剔除都会在
    衣服上挖洞；而泛洪连通性对这块也不灵（模型输出的是孤立小块，不连通）。
    试过闭运算填缝，但会把整片背景也填上（102 万像素），不可行。
    结论：这部分留着，比破衣服强。

    返回 (alpha01, rgb)，两者都是新数组。
    """
    out_a = alpha.astype(np.float32).copy()
    out_rgb = rgb
    if shrink > 0:
        # 只收紧「贴背景」的最外圈，不动内部
        core = ndimage.binary_erosion(out_a > 0.5, iterations=shrink)
        out_a = np.where(ndimage.binary_dilation(core, iterations=shrink),
                         out_a, 0.0)
    if seams:
        bg = bg_color(rgb)
        mask = (out_a > 0.5)
        d = np.abs(rgb.astype(np.int16) - bg.astype(np.int16)).max(axis=2)
        kill = mask & (d <= tol)
        lab, n = ndimage.label(kill)
        for cid in range(1, n + 1):
            comp = lab == cid
            if int(comp.sum()) > max_area:
                continue          # 面积大 = 衣服/刀身，留着
            out_a[comp] = 0.0
    out_rgb = _repaint_ring(rgb, out_a > 0.5, repaint)
    return out_a, out_rgb


def model_mask(rgb: np.ndarray, threshold: float = MODEL_THRESHOLD) -> np.ndarray:
    """anime-seg 推理：返回 HxW 的 0..1 alpha（已缩回原尺寸）。

    模型输入固定 1024×1024 —— 它内部就是这么训练的，改成别的尺寸 onnx 直接报错。
    原图 768×1344 会先拉伸到正方形，再按原尺寸插值回来；因为角色是居中的，
    拉伸形变只影响精度不影响判定，实测边缘仍然贴合。
    """
    if not model_available():
        raise RuntimeError(f"模型缺失：{MODEL_PATH}")
    h, w = rgb.shape[:2]
    im = Image.fromarray(rgb).resize((_MODEL_SIZE, _MODEL_SIZE), Image.BILINEAR)
    x = np.array(im, np.float32) / 255.0
    x = (x - _MODEL_MEAN) / _MODEL_STD
    x = np.transpose(x, (2, 0, 1))[None]
    out = _session().run(None, {"img": x})[0][0, 0]
    m = np.clip(out, 0.0, 1.0)
    small = Image.fromarray((m * 255).astype(np.uint8))
    big = np.array(small.resize((w, h), Image.BILINEAR), np.float32) / 255.0
    # 模型边界外那圈编码暗边不该留下
    big[:BORDER, :] = 0
    big[-BORDER:, :] = 0
    big[:, :BORDER] = 0
    big[:, -BORDER:] = 0
    return (big >= threshold).astype(np.float32)


def rmbg_mask(rgb: np.ndarray, threshold: float = MODEL_THRESHOLD) -> np.ndarray:
    """RMBG-1.4 推理：返回 HxW 的 0..1 二值 alpha。

    和 anime-seg 的区别（实测同一帧）：
      · 主体内部漏进背景的量少一半（白缝 6.3% vs 8.1%）
      · 代价是柔和边缘更容易被削掉一点，轮廓会略"瘦"
    归一化用 0.5/1.0（RMBG 官方配置），不是 ImageNet 那套。
    """
    if not model_available("rmbg"):
        raise RuntimeError(f"模型缺失：{RMBG_PATH}")
    h, w = rgb.shape[:2]
    im = Image.fromarray(rgb).resize((_MODEL_SIZE, _MODEL_SIZE), Image.BILINEAR)
    x = np.array(im, np.float32) / 255.0
    x = (x - _RMBG_MEAN) / _RMBG_STD
    x = np.transpose(x, (2, 0, 1))[None]
    out = _session("rmbg").run(None, {"input": x})[0][0, 0]
    m = np.clip(out, 0.0, 1.0)
    small = Image.fromarray((m * 255).astype(np.uint8))
    big = np.array(small.resize((w, h), Image.BILINEAR), np.float32) / 255.0
    big[:BORDER, :] = 0
    big[-BORDER:, :] = 0
    big[:, :BORDER] = 0
    big[:, -BORDER:] = 0
    return (big >= threshold).astype(np.float32)


# ---------------------------------------------------------------- 泛洪引擎

def flood_alpha(rgb: np.ndarray, bg_lum: float | None = None,
                tol: int = BG_LUM_TOL, chroma_max: int = BG_MAX_CHROMA) -> np.ndarray:
    """连通域兜底：从画面边缘泛洪，只有「边缘能走通的白」才算背景。

    角色被深色描边包着，内部的白色天然走不通，所以衣服里的白保得住 ——
    但袖子外侧那种「贴着边缘、颜色又和白底一样」的地方会被误判，
    这就是模型引擎存在的原因。
    """
    rgb = rgb[..., :3]
    h, w = rgb.shape[:2]
    r = rgb[..., 0].astype(np.int16)
    g = rgb[..., 1].astype(np.int16)
    b = rgb[..., 2].astype(np.int16)
    lum = rgb.astype(np.float32).mean(axis=2)
    chroma = (np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)).astype(np.int16)

    base = _bg_luminance(lum) if bg_lum is None else float(bg_lum)

    paper = (lum >= base - tol) & (chroma <= chroma_max) & ((r - b) <= 10)
    shadow_pass = (r > SHADOW_R_MIN) & ((r - b) > SHADOW_RB_MIN) & \
                  (np.minimum(np.minimum(r, g), b) < 240)

    walkable = paper | shadow_pass
    walkable[:BORDER, :] = True
    walkable[-BORDER:, :] = True
    walkable[:, :BORDER] = True
    walkable[:, -BORDER:] = True

    lab, n = ndimage.label(walkable)
    if n == 0:
        return np.ones((h, w), np.float32)
    edge_ids = set(np.concatenate(
        [lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]]).tolist())
    edge_ids.discard(0)
    reachable = np.isin(lab, list(edge_ids))

    bg = reachable & paper
    fg = ~bg
    sl, ns = ndimage.label(shadow_pass & bg)
    if ns:
        grow = ndimage.binary_dilation(fg, iterations=2)
        for cid in range(1, ns + 1):
            comp = sl == cid
            if comp.sum() < SHADOW_MIN_AREA:
                continue
            if (comp & grow).any():
                fg |= comp
    return fg.astype(np.float32)


# ---------------------------------------------------------------- 对外

# model   = anime-seg（二次元角色专用，白衣服保得住）
# rmbg    = RMBG-1.4（通用最强之一，内缝漏白更少）
# flood   = 边缘泛洪（几十毫秒，缩略图/兜底）
ENGINES = ("model", "rmbg", "flood")
DEFAULT_ENGINE = "rmbg"


def engine_ready(engine: str) -> bool:
    if engine == "model":
        return model_available("anime")
    if engine == "rmbg":
        return model_available("rmbg")
    return True


def alpha_for(rgb: np.ndarray, engine: str = DEFAULT_ENGINE,
              tol: int = BG_LUM_TOL, chroma_max: int = BG_MAX_CHROMA,
              soft: bool = True) -> np.ndarray:
    """按引擎出 alpha（0..255 uint8）。soft 只对泛洪有意义，模型本身带渐变。"""
    if engine == "rmbg" and engine_ready("rmbg"):
        return (rmbg_mask(rgb) * 255).astype(np.uint8)
    if engine == "model" and engine_ready("model"):
        return (model_mask(rgb) * 255).astype(np.uint8)
    # 泛洪返回的是 0/1 浮点，这里必须放大到 0/255 —— 否则存成 PNG 后整张全透明
    a = (flood_alpha(rgb, tol=tol, chroma_max=chroma_max) * 255).astype(np.uint8)
    if soft:
        lum = rgb[..., :3].astype(np.float32).mean(axis=2)
        a = soft_edges(a, rgb, _bg_luminance(lum))
    return a


def render_rgba(rgb: np.ndarray, engine: str = DEFAULT_ENGINE,
                tol: int = BG_LUM_TOL, chroma_max: int = BG_MAX_CHROMA,
                soft: bool = True, despill_on: bool = True) -> Image.Image:
    """抠一张图，返回带干净边缘的 RGBA。

    这是**唯一推荐的入口**。除了算 alpha，它做三件事，缺一不可：

      1. `despill`：收缩轮廓 1px + 回填边缘颜色 —— 修「像素本身发白」
      2. `edge_extend`：把透明区的 RGB 填成邻近角色色 —— 修「缩放时白边渗出」
         （透明区原本带着纸白的 RGB，浏览器缩放按普通插值算，白色会渗进边缘，
         表现为原尺寸看很干净、页面上缩小显示却有一圈白边）
      3. 保证 alpha 是 0..255 而不是 0/1
    """
    if engine == "rmbg" and engine_ready("rmbg"):
        a01 = rmbg_mask(rgb)
    elif engine == "model" and engine_ready("model"):
        a01 = model_mask(rgb)
    else:
        a01 = flood_alpha(rgb, tol=tol, chroma_max=chroma_max)
    out_rgb = rgb
    if despill_on:
        a01, out_rgb = despill(rgb, a01)
    a8 = np.clip(np.round(a01 * 255), 0, 255).astype(np.uint8)
    # 最后一步：透明区的 RGB 也不能留纸白（否则缩放时渗出白边）
    out_rgb = edge_extend(out_rgb, a8)
    return Image.fromarray(np.dstack([out_rgb, a8]), "RGBA")


def soft_edges(alpha: np.ndarray, rgb: np.ndarray, bg_lum: float) -> np.ndarray:
    """把紧贴背景的那 1px 前景按「离背景色多远」调成半透明，边缘不发硬。"""
    bg = alpha == 0
    band = (~bg) & ndimage.binary_dilation(bg, iterations=1)
    if not band.any():
        return alpha
    lum = rgb[..., :3].astype(np.float32).mean(axis=2)
    span = max(1.0, 255.0 - bg_lum)
    t = np.clip((bg_lum - lum) / span, 0.0, 1.0)
    out = alpha.astype(np.float32)
    out[band] = np.clip(out[band] * (0.35 + 0.65 * t[band]), 0, 255)
    return out.astype(np.uint8)


def matte_image(path: Path, engine: str = DEFAULT_ENGINE, soft: bool = True) -> Image.Image:
    """读一张图 → 返回抠好背景的 RGBA。"""
    with Image.open(path) as im:
        rgb = np.array(im.convert("RGB"))
    alpha = alpha_for(rgb, engine=engine, soft=soft)
    return Image.fromarray(np.dstack([rgb, alpha]), "RGBA")


def trimmed_bbox(alpha: np.ndarray, pad: int = 0) -> tuple[int, int, int, int] | None:
    """主体外接框（x0, y0, x1, y1，含端点）；全透明返回 None。"""
    ys, xs = np.where(alpha > 8)
    if len(ys) == 0:
        return None
    h, w = alpha.shape
    return (max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad),
            min(w - 1, int(xs.max()) + pad), min(h - 1, int(ys.max()) + pad))


def checkboard(w: int, h: int, cell: int = 16) -> Image.Image:
    """给预览用的棋盘底（看透明区）。"""
    yy, xx = np.mgrid[0:h, 0:w]
    m = ((yy // cell) + (xx // cell)) % 2 == 0
    out = np.empty((h, w, 3), np.uint8)
    out[m] = (44, 46, 50)
    out[~m] = (56, 58, 63)
    return Image.fromarray(out, "RGB")
