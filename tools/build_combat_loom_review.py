"""Build the offline visual review from two actual Godot capture directories."""
from pathlib import Path
import argparse, base64, json
from bake_combat_loom import ROOT,OUT,ROWS
def url(file): return "data:image/png;base64,"+base64.b64encode(file.read_bytes()).decode("ascii")
def main():
    parser=argparse.ArgumentParser();parser.add_argument("before",type=Path);parser.add_argument("after",type=Path);parser.add_argument("html",type=Path);args=parser.parse_args()
    chapters=json.loads((ROOT/"levels/thread.json").read_text(encoding="utf8"))
    names=["碎瓷鸣钟","菌丝温床","开炉","霜铃三叠","退潮","日影夹击","红绳结","逆风排阵","焚页","镜光","时针回环","天幕落针"]
    scenes=[("01-air","挥空 · 只见针锋"),("02-stitch","轻击 · 锁针"),("03-weft","重击 · 梭锤"),("04-break","破势 · 断绳"),("05-soft","减弱模式 · 固定针印"),("06-parry","弹反 · 梭盾"),("07-wound","受伤 · 散线")]
    data={"chapter":[[x["name"],x["boss"],names[i]] for i,x in enumerate(chapters)],"player":scenes,"rows":ROWS,"images":{},"color":url(OUT/"color.png"),"light":url(OUT/"light.png")}
    keys=[k for k,_ in scenes]+["boss-%02d-%s"%(z,mode) for z in range(12) for mode in ["tell","strike","signature"]]
    for k in keys: data["images"][k]=[url(d/(k+".png")) for d in [args.before,args.after]]
    html=(Path(__file__).with_name("combat_loom_review.html")).read_text(encoding="utf8")
    args.html.write_text(html.replace("/*__DATA__*/{}",json.dumps(data,ensure_ascii=False,separators=(",",":"))),encoding="utf8")
    print("paired scenes",len(keys),"html bytes",args.html.stat().st_size)
if __name__=="__main__":main()
