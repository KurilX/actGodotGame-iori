"""End-to-end offline/local QA. Real HTTP services and headless browser, synthetic PNGs only.
python tools/verify_sequence_workbench.py [--browser "path/to/chrome.exe"]
No real project assets, servers, API keys, image generation or uploads.
"""
import argparse
from contextlib import ExitStack, contextmanager
from functools import partial
from http.client import HTTPConnection
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlparse
from zipfile import ZipFile

from playwright.sync_api import sync_playwright
from PIL import Image

TOOLS=Path(__file__).resolve().parent
import bench_auth
import build_bench_frontend as build
import sheet_studio_server as sheet
import layout_server as align


@contextmanager
def serving(handler):
    srv=ThreadingHTTPServer(("127.0.0.1",0),handler)
    worker=Thread(target=srv.serve_forever,daemon=True);worker.start()
    try:yield srv.server_port
    finally:srv.shutdown();srv.server_close();worker.join()


def run(browser_exe):
    with ExitStack() as stack:
        tmp=Path(stack.enter_context(TemporaryDirectory()))
        src=tmp/"docs/refs/ai/kframes/demo"
        src.mkdir(parents=True); frames=[]
        for i in range(6):
            name=f"walk_{i}.png"
            im=Image.new("RGBA",(300,300));im.paste((200,10*i,54,255),(18+i,80,180,230));im.save(src/name)
            frames.append(dict(file=name,hold=i+1,index=i,duration=i+1))
        (src/"durations.json").write_text(json.dumps({"walk":dict(fps=12,speed=12,loop=True,frames=frames)}))
        sheet.ROOT=align.ROOT=tmp
        sheet.EXPORT_ROOT=tmp/"docs/refs/ai/sheet_frames"
        sheet.LAYOUT=tmp/"docs/refs/ai/sheet_studio.json"
        align.FRAMES=tmp/"no-profile-data"
        # Explicit isolated guards; never consult env or send user credentials.
        sheet.GUARD=align.GUARD=bench_auth.Guard()
        ports={"sheet":stack.enter_context(serving(sheet.Handler)),"align":stack.enter_context(serving(align.Handler))}
        web=tmp/"www"; flags={"offline":False, "sheetDown":False, "arkCalls":0}
        for sub,name in build.PAGES.items():
            build.build_one(TOOLS/name,web/"workbench"/sub,"/bench"+("/"+sub if sub!="." else ""),sub, TOOLS/"bench_auth_client.js",sub!=".")
        class Proxy(SimpleHTTPRequestHandler):
            def log_message(self,*args):pass
            def proxy(self):
                route=urlparse(self.path).path.split("/")
                if len(route)<5 or route[1]!="bench":return False
                sub=route[2]
                if flags["offline"] or (sub=="sheet" and flags["sheetDown"]):self.send_error(503);return True
                if sub=="arkgen" or sub=="kframe":
                    if self.command!="GET" or not self.path.endswith("/api/config"):flags["arkCalls"]+=1
                    self.send_response(403 if sub=="arkgen" else 200);self.send_header("Content-Type","application/json");self.end_headers()
                    self.wfile.write(b'{"auth":true}' if sub=="arkgen" else b'{"videos":[],"ffmpeg":true}')
                    return True
                c=HTTPConnection("127.0.0.1",ports[sub],timeout=10)
                try:
                    data=self.rfile.read(int(self.headers.get("Content-Length",0))) or None
                    c.request(self.command,self.path.split("/"+sub,1)[1],data,{"Content-Type":"application/json"})
                    r=c.getresponse();body=r.read();self.send_response(r.status);self.send_header("Content-Type",r.getheader("Content-Type"));self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
                finally:c.close()
                return True
            def do_GET(self):
                if not self.proxy():super().do_GET()
            def do_POST(self):
                if not self.proxy():self.send_error(404)
        port=stack.enter_context(serving(partial(Proxy,directory=str(web))))
        url=f"http://127.0.0.1:{port}/workbench/"
        pw=stack.enter_context(sync_playwright())
        chrome=pw.chromium.launch(headless=True,executable_path=browser_exe or None)
        stack.callback(chrome.close)
        ctx=chrome.new_context(accept_downloads=True);stack.callback(ctx.close)
        p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
        p.goto(url);assert p.locator("#grid .card").count()==4
        p.wait_for_function("document.querySelector('#sheet-studio .stateTxt').textContent.includes('素材可用')")
        assert "访问受限" in p.locator("#ark-gen .stateTxt").inner_text()
        assert p.locator("#__benchUnlock").count()==0
        flags["offline"]=True;p.click("#refreshBtn")
        p.wait_for_function("Array.from(document.querySelectorAll('.stateTxt')).every(e=>e.textContent.includes('不可用'))")
        assert p.locator("#grid a[href]").count()==4 and p.locator("#upCount").inner_text()=="0"
        flags["offline"]=False;flags["sheetDown"]=True;p.click("#refreshBtn")
        p.wait_for_function("document.querySelector('#video-kframe .stateTxt').textContent.includes('在线')")
        assert "不可用" in p.locator("#sheet-studio .stateTxt").inner_text()
        flags["sheetDown"]=False;p.click("#sheet-studio .retry")
        p.wait_for_function("document.querySelector('#sheet-studio .stateTxt').textContent.includes('素材可用')")
        p.goto(url+"sheet/?import=missing-source");assert p.locator("#exportBtn").is_disabled()
        p.wait_for_function("document.querySelector('#analyzeState').textContent.includes('缺失')")
        p.goto(url+"sheet/?import=docs/refs/ai/kframes/demo")
        p.wait_for_function("!document.querySelector('#exportBtn').disabled")
        assert p.locator("#sizeSel").input_value()=="source"
        p.click("#exportBtn");p.locator("#batchNext").wait_for()
        assert "6 帧" in p.locator("#batchInfo").inner_text()
        with p.expect_download() as d:p.click("#batchDownload")
        initial=tmp/"initial.zip";d.value.save_as(initial)
        p.click("#batchNext");p.wait_for_function("!document.querySelector('#seqOut').disabled")
        assert (p.locator("#seqFrame option").count(),p.locator("#seqCanvas").evaluate("e=>e.width"))==(6,300),p.locator("#seqInfo").inner_text()
        p.select_option("#seqFrame","5");assert p.locator("#seqHold").input_value()=="6"
        p.click("#seqPlay");p.click("#seqPlay")
        with p.expect_download() as d:p.click("#seqOut")
        copy=tmp/"again.zip";d.value.save_as(copy)
        with ZipFile(initial) as a, ZipFile(copy) as b:
            m, n=json.loads(a.read("manifest.json")),json.loads(b.read("manifest.json"))
            assert n["parentBatch"]==m["batch"] and n["clips"]==m["clips"]
            assert all(a.read(fr["file"])==b.read(fr["file"]) for fr in frames)
        flags["offline"]=True
        p.goto(url+"align/?batch="+"0"*32);p.wait_for_function("document.querySelector('#seqInfo').textContent.includes('未载入其他素材')")
        assert p.locator("#seqOut").is_disabled()
        p.set_input_files("#seqFile",str(initial));p.wait_for_function("!document.querySelector('#seqOut').disabled")
        p.fill("#seqX","3");p.locator("#seqX").press("Tab");p.fill("#seqHold","9");p.locator("#seqHold").press("Tab")
        with p.expect_download() as d:p.click("#seqOut")
        edited=tmp/"edited.zip";d.value.save_as(edited)
        with ZipFile(edited) as z, ZipFile(initial) as orig:
            m=json.loads(z.read("manifest.json"));assert m["clips"][0]["frames"][0]["hold"]==9
            assert z.read("walk_0.png")!=orig.read("walk_0.png")
        assert not sheet.LAYOUT.exists() and not (tmp/"art").exists()
        assert not flags["arkCalls"] and not errors,(flags,errors)
        print("PASS: four static stations / offline / partial / recovery / restricted without prompt")
        print("PASS: exact K-frame -> sheet -> align batch; PNG pixels/order/6 holds survive; blocked missing source")
        print("PASS: offline ZIP import, pixel offset + hold edit, PNG ZIP export; zero project writes or paid calls")


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--browser")
    run(ap.parse_args().browser)
