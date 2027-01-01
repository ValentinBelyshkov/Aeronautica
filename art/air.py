"""All aircraft models: python art/air.py [-v] [kit mot stock plane q3 q5 q7 q10 q17 h10 h18 h30 o18 h63 o63]   (needs Blender 5.2, Godot, numpy, Pillow)
Draws the textures, builds the meshes in Blender with their light levels, bakes occlusion; Godot packs all into sim/assets/models/air_*.res,
which load without any work at the start. Programs: BLENDER and GODOT in the environment, Godot also from configs/local.json"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "sim", "assets", "models")
BLENDER = os.environ.get("BLENDER", "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe")
ALL = ["kit", "mot", "stock", "plane", "q3", "q5", "q7", "q10", "q17", "h10", "h18", "h30", "o18", "h63", "o63"]
GODOT = os.environ.get("GODOT") or json.load(open(os.path.join(HERE, "..", "configs", "local.json"), encoding="utf-8"))["godot"]
args = sys.argv[1:]
tmp = tempfile.mkdtemp()
if "--tmp" in args:                              # keep the steps apart: --tmp DIR [--mesh | --pack]
    i = args.index("--tmp"); tmp = args[i + 1]; del args[i:i + 2]
parts = [a for a in args if a[0] != "-"] or ALL
os.makedirs(OUT, exist_ok=True)


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("\n".join(x for x in p.stdout.splitlines() if "-v" in args or x.startswith("FILE")))
    if p.returncode or "SCRIPT ERROR" in p.stdout + p.stderr:
        sys.exit(p.stdout[-3000:] + p.stderr[-3000:])


if "--pack" not in args:
    subprocess.check_call([sys.executable, os.path.join(HERE, "air_tex.py"), tmp])
    run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", os.path.join(HERE, "air_geo.py"), "--", tmp, tmp] + parts)
if "--mesh" not in args:
    run([GODOT, "--headless", "--path", os.path.join(HERE, "..", "sim"), "-s", os.path.join(HERE, "air_pack.gd"), "--", tmp, os.path.abspath(OUT)] + parts)
