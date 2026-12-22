/* ===== 工作台访问解锁（公网部署时生效） =====
 *
 * 部署形态：
 *   · 本机 127.0.0.1       —— 服务端不锁，这段代码静默什么都不做
 *   · GitHub Pages        —— 静态页，API 指向绝对地址，需要密钥
 *   · 服务器 /bench/xxx/  —— nginx 反代，需要密钥
 *
 * 机制：把密钥存 localStorage，所有 fetch 自动带 X-Access-Key 头；
 * 收到 403 + {auth:true} 时弹框要密钥，填对后重试。
 *
 * 为什么用请求头而不是 cookie：cookie 受 SameSite/跨站限制，
 * Pages 版要跨域打到服务器，header 最省事（服务器侧也配了 CORS）。
 */
(function () {
  'use strict';
  if (window.__benchAuthReady) return;
  window.__benchAuthReady = true;

  var STORE_KEY = 'bench.accessKey';
  var HEADER = 'X-Access-Key';
  var origin = window.location.origin;

  function getKey() {
    try { return localStorage.getItem(STORE_KEY) || ''; } catch (e) { return ''; }
  }
  function setKey(v) {
    try {
      if (v) localStorage.setItem(STORE_KEY, v);
      else localStorage.removeItem(STORE_KEY);
    } catch (e) {}
  }

  // ---- 给所有 fetch 自动加头 ----
  var nativeFetch = window.fetch ? window.fetch.bind(window) : null;
  if (nativeFetch) {
    window.fetch = function (input, init) {
      init = init || {};
      var url = typeof input === 'string' ? input : (input && input.url) || '';
      var isApi = /\/api\//.test(url);
      if (isApi) {
        var k = getKey();
        if (k) {
          var h = new Headers(init.headers || (input && input.headers) || {});
          if (!h.has(HEADER)) h.set(HEADER, k);
          init.headers = h;
        }
        // Pages 跨域：带上 cookie 以便 /__auth 的 Set-Cookie 也能用
        if (init.credentials === undefined) init.credentials = 'include';
      }
      return nativeFetch(input, init).then(function (res) {
        if (res.status === 403 || res.status === 401) {
          var ct = res.headers.get('content-type') || '';
          if (ct.indexOf('json') >= 0) {
            // 克隆一份读，避免吃掉业务侧的 body
            res.clone().json().then(function (d) {
              if (d && d.auth) showUnlock(d.error || '需要访问密钥');
            }).catch(function () {});
          }
        }
        return res;
      });
    };
  }

  // ---- 给 <img>/<video>/sendBeacon 等「带不了请求头」的 URL 补 ?key= ----
  // 服务器端 key_from_request 本来就认 ?key= 查询参数（应急通道）。
  function authUrl(u) {
    var k = getKey();
    if (!k || !u || u.indexOf('key=') >= 0) return u;
    return u + (u.indexOf('?') >= 0 ? '&' : '?') + 'key=' + encodeURIComponent(k);
  }

  // ---- 解锁浮层 ----
  var overlay = null;

  function buildOverlay(msg) {
    if (overlay) return overlay;
    overlay = document.createElement('div');
    overlay.id = '__benchUnlock';
    overlay.innerHTML = [
      '<div class="bu-back"></div>',
      '<div class="bu-box" role="dialog" aria-modal="true">',
      '  <h3>这个工作台需要授权</h3>',
      '  <p class="bu-sub"></p>',
      '  <label>访问密钥',
      '    <input id="buInput" type="password" autocomplete="current-password"',
      '           placeholder="粘贴管理员给你的 key">',
      '  </label>',
      '  <div class="bu-row">',
      '    <button id="buGo">进入</button>',
      '    <button id="buCancel" class="bu-ghost">取消</button>',
      '  </div>',
      '  <p class="bu-tip">密钥保存在本机浏览器；换设备或清缓存要重新输入。</p>',
      '</div>'
    ].join('');
    var style = document.createElement('style');
    style.textContent = [
      '#__benchUnlock{position:fixed;inset:0;z-index:99999;display:flex;',
      'align-items:center;justify-content:center;font:14px/1.6 "Segoe UI",',
      '"Microsoft YaHei",sans-serif}',
      '#__benchUnlock .bu-back{position:absolute;inset:0;background:#000a;',
      'backdrop-filter:blur(2px)}',
      '#__benchUnlock .bu-box{position:relative;width:min(92vw,400px);',
      'background:#16181b;border:1px solid #3a4048;border-radius:4px;',
      'padding:22px 22px 16px;color:#e8e8e5;box-shadow:0 12px 40px #000a}',
      '#__benchUnlock h3{margin:0 0 4px;font-size:15px;font-weight:600}',
      '#__benchUnlock .bu-sub{margin:0 0 16px;font-size:11.5px;color:#c9884f;',
      'font-family:ui-monospace,Consolas,monospace;min-height:1em}',
      '#__benchUnlock label{display:block;font-size:11.5px;color:#8d9299}',
      '#__benchUnlock input{display:block;width:100%;box-sizing:border-box;',
      'margin-top:6px;padding:8px 10px;background:#0b0c0e;border:1px solid #33383f;',
      'border-radius:2px;color:#e8e8e5;font:13px ui-monospace,Consolas,monospace}',
      '#__benchUnlock input:focus{outline:none;border-color:#c4603f}',
      '#__benchUnlock .bu-row{display:flex;gap:8px;margin-top:14px}',
      '#__benchUnlock button{flex:1;padding:8px;border-radius:2px;font:inherit;',
      'font-weight:600;cursor:pointer;border:1px solid #c4603f;background:#c4603f;',
      'color:#fff}',
      '#__benchUnlock button:hover{background:#d46d4a}',
      '#__benchUnlock .bu-ghost{background:transparent;color:#8d9299;',
      'border-color:#33383f;font-weight:400}',
      '#__benchUnlock .bu-tip{margin:12px 0 0;font-size:10.5px;color:#454b53}'
    ].join('');
    document.head.appendChild(style);
    document.body.appendChild(overlay);

    var input = overlay.querySelector('#buInput');
    var sub = overlay.querySelector('.bu-sub');

    function submit() {
      var v = (input.value || '').trim();
      if (!v) { sub.textContent = '先填密钥'; input.focus(); return; }
      setKey(v);
      hide();
      // 重新加载最省事：所有首屏请求重跑一遍，不用追踪每个模块的初始化
      window.location.reload();
    }

    overlay.querySelector('#buGo').onclick = submit;
    overlay.querySelector('#buCancel').onclick = hide;
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); submit(); }
    });
    overlay.dataset.sub = '';
    overlay.__setMsg = function (m) { sub.textContent = m || ''; };
    return overlay;
  }

  function showUnlock(msg) {
    buildOverlay(msg);
    overlay.style.display = 'flex';
    overlay.__setMsg(msg);
    var input = overlay.querySelector('#buInput');
    if (input) { input.focus(); input.select(); }
  }

  function hide() {
    if (overlay) overlay.style.display = 'none';
  }

  // ---- 手动触发：Ctrl+Shift+K 换密钥 ----
  window.addEventListener('keydown', function (e) {
    if (e.ctrlKey && e.shiftKey && (e.key === 'K' || e.key === 'k')) {
      e.preventDefault();
      showUnlock('手动更换密钥');
    }
  });

  window.__benchAuth = {
    // Status probes are public, never attach a key/cookies or open the unlock dialog.
    probe: (url, init) => nativeFetch(url, Object.assign({}, init, {credentials:'omit'})),
    getKey: getKey, setKey: setKey, show: showUnlock, hide: hide,
    authUrl: authUrl,
    reset: function () { setKey(''); window.location.reload(); }
  };
})();
