"""Local campaign editor for the existing hub. Only validated fields reach disk."""
from __future__ import annotations
from pathlib import Path
from datetime import datetime
import hashlib
import struct
from functools import lru_cache
import json
import os
import re
import shutil
import subprocess
import threading
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "levels/thread.json"
LOCK = threading.Lock()
PREVIEW = None
MOVES = "突扫波闪震种跃扇环雨吸"


@lru_cache(maxsize=1)
def font_chars():
    """Read the project font's format 4 cmap for browser-safe story edits."""
    font = Path(__file__).resolve().parents[1]/"assets/fonts/game_zh.ttf"
    buf = font.read_bytes()
    def word(pos):
        return struct.unpack_from(">H",buf,pos)[0]
    def offset(pos):
        return struct.unpack_from(">I",buf,pos)[0]
    table = next(offset(n+8) for n in range(12,12+word(4)*16,16) if buf[n:n+4]==b"cmap")
    base = next(table+offset(n+4) for n in range(table+4,table+4+word(table+2)*8,8)
                if word(table+offset(n+4))==4)
    count = word(base+6)//2
    chars = set()
    for i in range(count):
        start = word(base+16+count*2+i*2)
        end = word(base+14+i*2)
        delta = word(base+16+count*4+i*2)
        pos = base+16+count*6+i*2
        distance = word(pos)
        for code in range(start,end+1):
            glyph = word(pos+distance+2*(code-start)) if distance else code
            if glyph and (glyph+delta)%65536:
                chars.add(chr(code))
    return chars


def validate(rows):
    if not isinstance(rows, list) or len(rows) != 12:
        raise ValueError("需要 12 个区域")
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError("区域数据无效")
        maps, chains = row.get("maps"), row.get("chains")
        if not isinstance(maps, list) or len(maps) != 4:
            raise ValueError(f"第 {n} 区需要四张图")
        for i, layout in enumerate(maps):
            if i == 3 and layout == "0000000":
                continue
            if i == 3 or not isinstance(layout, str) or not re.fullmatch("00[0-4]{8,16}00", layout):
                raise ValueError(f"第 {n} 区第 {i+1} 图需 12 至 20 格，首尾各两格为 0，首领房固定")
            if any(abs(int(a)-int(b)) > 1 for a,b in zip(layout, layout[1:])):
                raise ValueError(f"第 {n} 区第 {i+1} 图相邻高度差不能超过一格")
        if not isinstance(chains, list) or len(chains) != 3 or any(
            not isinstance(s, str) or not re.fullmatch(f"[{MOVES}]{{2,8}}", s) for s in chains):
            raise ValueError(f"第 {n} 区的每阶段连招需 2 至 8 招")
        for k, lo, hi in [("hp",30,300),("limit",12,150)]:
            if type(row.get(k)) is not int or not lo <= row[k] <= hi:
                raise ValueError(f"第 {n} 区 {k} 必须为 {lo} 到 {hi} 的整数")
        for k in ("intro","memory","outro"):
            if not isinstance(row.get(k),str) or not 1 <= len(row[k]) <= 33 or not row[k].strip() or not row[k].isprintable():
                raise ValueError(f"第 {n} 区的故事文字需 1 至 33 个可见字符")
            missed = set(row[k])-font_chars()
            if missed:
                raise ValueError(f"第 {n} 区有网页字体未收录的字 " + "".join(sorted(missed)))
    return rows


def find_godot():
    declared = os.environ.get("GODOT")
    if declared and Path(declared).is_file():
        return declared
    system = shutil.which("godot4") or shutil.which("godot")
    if system:
        return system
    local = sorted((ROOT / ".tmp_godot").glob("Godot_v4*win64.exe"))
    return str(local[-1]) if local else None


def snapshot():
    raw = BOOK.read_bytes()
    return {"data":json.loads(raw), "revision":hashlib.sha256(raw).hexdigest(),
            "preview":bool(find_godot())}


def save(payload):
    with LOCK:
        current = snapshot()
        if payload.get("revision") != current["revision"]:
            raise ValueError("关卡已被其他窗口修改。请先导出草稿，再刷新页面。")
        proposed = validate(payload.get("data"))
        for old,new in zip(current["data"], proposed):
            for key in ("maps","chains","hp","limit","intro","outro","memory"):
                old[key] = new[key]
        archive = ROOT / ".godot/thread_backups"
        archive.mkdir(parents=True, exist_ok=True)
        backup = archive / datetime.now().strftime("thread-%Y%m%d-%H%M%S-%f.json")
        shutil.copyfile(BOOK,backup)
        with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=BOOK.parent,delete=False) as f:
            json.dump(current["data"],f,ensure_ascii=False,indent=2)
            f.write("\n")
        os.replace(f.name,BOOK)
        return {"revision":snapshot()["revision"], "backup":backup.name}


def preview(payload):
    global PREVIEW
    section, room = payload.get("zone"), payload.get("room")
    if type(section) is not int or type(room) is not int or not (0<=section<12 and 0<=room<4):
        raise ValueError("区域或地图编号超出范围")
    exe = find_godot()
    if not exe:
        raise ValueError("未找到 Godot 4。请设置 GODOT 环境变量，或使用项目本地版本。")
    with LOCK:
        if PREVIEW and PREVIEW.poll() is None:
            raise ValueError("已有试跑窗口，请先关闭再启动。")
        PREVIEW = subprocess.Popen([exe,"--path",str(ROOT),"--","--thread-preview",str(section),str(room)],
            cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return {"started":True}


def route(handler,path):
    if not path.startswith("/api/thread/") and path!="/thread":
        return False
    port = handler.server.server_port
    hosts = {f"127.0.0.1:{port}",f"localhost:{port}"}
    if handler.client_address[0]!="127.0.0.1" or handler.headers.get("Host") not in hosts:
        handler._send(403,b"local only")
        return True
    try:
        if handler.command=="POST":
            if (handler.headers.get("Origin") not in {"http://"+v for v in hosts}
                    or handler.headers.get("X-Thread-Editor")!="1"
                    or handler.headers.get_content_type()!="application/json"
                    or not 0<int(handler.headers.get("Content-Length","0"))<=128000):
                handler._send(403,b"local editor required")
                return True
            action = {"/api/thread/save": save, "/api/thread/preview": preview}.get(path)
            if not action:
                handler._send(404)
            else:
                payload = handler._body()
                if not isinstance(payload,dict): raise ValueError("请求格式不正确")
                handler._json(200,action(payload))
        elif path=="/thread":
            handler._send(200,(ROOT/"tools/thread.html").read_bytes(),"text/html; charset=utf-8")
        elif path=="/api/thread/book":
            handler._json(200,snapshot())
        elif re.fullmatch(r"/api/thread/((lords|pose[012]|mob[012])_(0[0-9]|1[01])|sky[123])\.png",path):
            handler._send(200,(ROOT/"art/thread"/Path(path).name).read_bytes(),"image/png")
        elif re.fullmatch(r"/api/thread/(land|duel)([0-9]|1[01])\.ogg",path):
            handler._send(200,(ROOT/"assets/audio/thread"/Path(path).name).read_bytes(),"audio/ogg")
        else: handler._send(404)
    except (ValueError,OSError,TypeError) as exc:
        handler._json(400,{"error":str(exc)})
    return True
