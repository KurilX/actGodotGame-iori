"""One-command local regression for the campaign; no writes to the player's save."""
from pathlib import Path
import argparse
import os
import re
import subprocess
import sys
import tempfile
import thread_bench as bench
import build_campaign_atlas as atlas
from validate_campaign_atlas import check as validate_atlas

def run(root, exe, suite, work, env, licensed_music):
    log = work/(suite + ".log")
    args = [exe,"--path",str(root),"--log-file",str(log),"--headless","--fixed-fps","120"]
    if suite=="import":
        args += ["--import"]
    else:
        args += ["--script","tools/verify_"+suite+".gd","--quit-after","480000" if suite=="thread_atlas" else "150000"]
        game_flags = ["--iori-licensed-music"] if licensed_music else []
        if not suite.startswith("thread") and suite not in ("save","audio_chain","music_score","hollow_integration","chapter_light","foe_score","copper_ui"):
            game_flags.append("--autoplay")
        if suite=="foe_score": game_flags.append("--require-foe-art")
        if game_flags:
            args += ["--"] + game_flags
    try:
        r = subprocess.run(args,env=env,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=500 if suite=="thread_atlas" else 155)
    except subprocess.TimeoutExpired:
        print("TIMEOUT",suite,flush=True)
        return False
    text = r.stdout.decode("utf-8","replace")
    if not text.strip() and log.exists(): text = log.read_text(encoding="utf8",errors="replace")
    messages = [s for s in text.splitlines() if "PASS" in s or "AUDIO_CHECK_DONE" in s or "Combat clears" in s]
    errors = [s for s in text.splitlines() if ("SCRIPT ERROR:" in s or "FAIL" in s or "Error importing" in s or "Failed to load" in s)]
    ok = r.returncode==0 and not errors and (suite=="import" or messages)
    if suite=="thread_fight" and "Combat clears 12/12" not in text: ok=False
    print("ok" if ok else "FAIL",suite," ".join(messages[-1:]),flush=True)
    if errors or not ok: print("\n".join(errors[:10]) or text[-1000:])
    if suite=="thread_fight": print("\n".join(line for line in text.splitlines() if " try " in line))
    if os.environ.get("THREAD_LOG_DIR"):
        folder=Path(os.environ["THREAD_LOG_DIR"])
        folder.mkdir(exist_ok=True,parents=True)
        (folder/(suite+".log")).write_text(text,encoding="utf8")
    return bool(ok)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--godot",default=bench.find_godot())
    p.add_argument("--full",action="store_true",help="also test the classic room and play all 12 bosses")
    p.add_argument("--import-assets",action="store_true")
    p.add_argument("--licensed-music",action="store_true",help="test with all five verified local Maou Damashii tracks")
    opt=p.parse_args()
    if not opt.godot: p.error("Use --godot PATH, or set GODOT")
    root=bench.ROOT
    compiled=atlas.build()
    assert atlas.encode(compiled)==atlas.OUTPUT.read_text(encoding="utf8"),"stale compiled campaign atlas"
    validate_atlas(compiled)
    data=bench.validate(bench.snapshot()["data"])
    assert len({name for row in data for name in row["mobs"]})==36
    assert len({row["boss"] for row in data})==12
    assert len({name for row in data for name in row["rooms"]})==48
    txt="".join(text for machine in compiled["mechanisms"] for text in machine)+(root/"levels/thread.json").read_text(encoding="utf8") + (root/"levels/villages.json").read_text(encoding="utf8")
    scripts=list((root/"src/campaign").glob("*.gd"))+[root/"src/player/player.gd",root/"src/ui/main_menu.gd",root/"src/ui/controller_input.gd"]
    for path in scripts: txt+="".join(re.findall('"([^"\\n]+)"',path.read_text(encoding="utf8")))
    missed={c for c in txt if ord(c)>127} - bench.font_chars()
    if missed: raise ValueError("字库未收录 "+"".join(sorted(missed)))
    for i in range(12):
        for key in ["lords","pose0","pose1","pose2","mob0","mob1","mob2"]+[f"m{role}p{pose}" for role in range(3) for pose in range(2)]:
            assert (root/f"art/thread/{key}_{i:02}.png").is_file()
    print("ok 12 regions / 48 maps / 12 bosses / 36 mobs / story glyphs",flush=True)
    tests=(["import"] if opt.import_assets else [])+["thread","thread_controller","thread_input","thread_route","thread_village","copper_ui","music_score"]
    if opt.full:
        tests += ["thread_atlas","hollow_integration","chapter_light","foe_score"]
        tests += "thread_fight headless combat attack_once autocombo heavy enemies level boss bg tutorial touch skill_tree save combo_meter hurt_anim ori_motion audio_chain".split()
    with tempfile.TemporaryDirectory(prefix="thread-check-") as d:
        env=os.environ.copy()
        env.update(APPDATA=d,LOCALAPPDATA=d,XDG_DATA_HOME=d,XDG_CONFIG_HOME=d,XDG_CACHE_HOME=d)
        if sys.platform=="darwin": env["HOME"]=d
        failed=[n for n in tests if not run(root,opt.godot,n,Path(d),env,opt.licensed_music)]
    if failed:
        print("FAILED",", ".join(failed))
        return 1
    print("PASS",len(tests),"Godot runs")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
