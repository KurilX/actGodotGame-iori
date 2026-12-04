import subprocess

cd = r"D:\Program Files\Projects\personal\actGame\.agents\skills\byted-ark-seedream-skill"
node = r"D:\tools\nodejs\node-v24.19.0-win-x64\node.exe"
r = subprocess.run([node, "scripts/generate.js", "--list-models"], cwd=cd,
                   capture_output=True, text=True, encoding="utf-8",
                   errors="replace", timeout=120)
out = (r.stdout or "")
lines = out.splitlines()
in_models = False
for ln in lines:
    s = ln.strip()
    if s.startswith('"models"'):
        in_models = True
        continue
    if in_models and ('"id"' in s or '"model"' in s or '"status"' in s
                      or '"name"' in s or '"endpoint"' in s):
        print(s)
