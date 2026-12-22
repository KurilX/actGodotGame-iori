"""Read-only, unauthenticated smoke of the published Pages route from its actual origin.
Returns 0 only if public JSON endpoints are reachable and applicable; 2 = degraded/blocked.
Makes GET requests only, to URLs declared by the public workbench; never generates an image.
"""
import argparse
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

DEFAULT = "https://kurilx.github.io/actGodotGame-iori/workbench/"
PROBES = {"kframe": ("config","videos"), "sheet": ("sheets","sheets"),
          "align": ("manifest","animations"), "arkgen": ("config","models")}


def get(url, origin):
    req = Request(url, headers={"Origin":origin,"User-Agent":"sequence-workbench-public-smoke/1"})
    with urlopen(req,timeout=10) as response:
        body=response.read(4*1024*1024+1)
        if len(body)>4*1024*1024:raise ValueError("response too large")
        return body,response.headers


def run(url):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname:raise ValueError("an explicit public HTTPS Pages URL is required")
    root=url.rstrip("/")+"/";origin=f"{p.scheme}://{p.netloc}"
    body,_=get(root,origin)
    print("hub HTML:",len(body),"bytes; static cards:",body.count(b'<article class="card"'))
    degraded=int(body.count(b'<article class="card"') != 4)
    for station,(route,field) in PROBES.items():
        try:
            page,_=get(urljoin(root,station+"/"),origin)
            config,_=get(urljoin(root,station+"/__bench_config.js"),origin)
            match=re.search(rb'window\.API_BASE\s*=\s*("(?:[^"\\]|\\.)*")',config)
            if not match or b"<html" not in page.lower():raise ValueError("missing station/config")
            api=urljoin(root,json.loads(match[1])).rstrip("/")+"/api/"+route
            if urlsplit(api).scheme!="https":raise ValueError("non-HTTPS API")
            data,headers=get(api,origin)
            if urlsplit(api).netloc!=p.netloc and headers.get("Access-Control-Allow-Origin") not in ("*",origin):
                raise ValueError("cross-origin JSON is not readable from Pages")
            obj=json.loads(data)
            if field not in obj:raise ValueError("unexpected JSON shape")
            if station in ("sheet","align") and not obj[field]:
                raise ValueError("reference/source library empty; offline ZIP still usable")
            print(station,"OK: public JSON")
        except HTTPError as exc:
            if station=="arkgen" and exc.code in (401,403):
                good="application/json" in exc.headers.get("Content-Type","") and json.loads(exc.read(65536)).get("auth") is True
                if good:print(station,"restricted (not tested with a key)");continue
            print(station,"blocked: HTTP",exc.code);degraded+=1
        except (URLError,OSError,ValueError) as exc:
            print(station,"unavailable:",str(exc)[:160]);degraded+=1
    return 2 if degraded else 0


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages",default=DEFAULT)
    try:raise SystemExit(run(parser.parse_args().pages))
    except (URLError,OSError,ValueError) as err:print("Pages unavailable:",err);raise SystemExit(2)
