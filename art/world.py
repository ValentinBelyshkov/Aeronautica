"""Everything of the test range: textures, trees, containers, small things, grass.
python art/world.py scans sky people things    only from the scans: downloads them, skies, people, plants and things
python art/world.py                    all, about 10 minutes
python art/world.py pack bake          only some steps: cards surfaces trees props pack bake
Needs Blender (env BLENDER) and Godot (configs/local.json). Raw pictures go to build/art, results to sim/assets.

Scanned sets: put the files into a folder and write it into SOURCE below, then run "pack bake". The usual names of
Poly Haven and ambientCG are understood (_diff/_Color, _nor_gl/_NormalGL, _rough/_Roughness, _ao/_AmbientOcclusion,
_disp/_Displacement, _arm). Nothing in the program changes; the size of a tile is in TEX at the top of sim/world/sim_world.gd."""
import json
import os
import subprocess
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parent.parent
RAW = Path(os.environ.get("WORLD_RAW", ROOT / "build/art"))
MODELS, TEXTURES = ROOT / "sim/assets/models", ROOT / "sim/assets/textures"
# set of the program -> (folder or file prefix, size in pixels)
SCANS = Path(os.environ.get("WORLD_SCANS", ROOT / "data/scans"))      # filled by art/scans.py
SOURCE = {
    "grass": (SCANS / "ph_tex/grass_ground", 2048),
    "dirt": (SCANS / "ph_tex/dirt", 1024),
    "asphalt": (SCANS / "acg/Road012B", 1024),
    "concrete": (SCANS / "ph_tex/asphalt_06", 1024),
    "paint": (RAW / "paint", 1024),
    "rust": (RAW / "rust", 1024),
    "bark_spruce": (SCANS / "ph_tex/pine_bark", 1024),
    "bark_birch": (RAW / "bark_birch", 1024),
    "bark_oak": (SCANS / "acg/Bark012", 1024),
    "cards": (RAW / "cards", 2048),
    "plant_one": (SCANS / "ph_model/grass_medium_01/textures", 2048), "plant_two": (SCANS / "ph_model/grass_medium_02/textures", 1024),
    "plant_dandelion": (SCANS / "ph_model/dandelion_01/textures", 1024), "plant_celandine": (SCANS / "ph_model/celandine_01/textures", 1024),
    "plant_nettle": (SCANS / "ph_model/nettle_plant/textures", 1024), "plant_shrub": (SCANS / "ph_model/shrub_02/textures", 1024),
    "plant_wire": (SCANS / "ph_model/modular_chainlink_fence/textures/modular_chainlink_fence_wire", 1024),
}
# scans whose average colour (sRGB, 0..255) is brought to this one: the season of the photo is not the season of the range
TONE = {"grass": (68, 78, 41), "bark_oak": (98, 86, 66), "dirt": (76, 73, 54)}
NAMES = {"color": ("_color", "_diff", "_albedo", "_basecolor", "_col"), "normal": ("_normalgl", "_nor_gl", "_normal"), "rough": ("_roughness", "_rough"),
         "ao": ("_ambientocclusion", "_ao"), "height": ("_displacement", "_disp", "_height"), "arm": ("_arm",), "alpha": ("_opacity", "_alpha", "_mask")}


def find(src, part):
    files = sorted(src.iterdir()) if src.is_dir() else sorted(src.parent.glob(src.name + "_*"))
    for key in NAMES[part]:
        for f in files:
            if key in f.stem.lower() and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".tif"):
                return f


def grey(f, n):
    a = np.asarray(Image.open(f))
    a = a.astype(np.float32) / (65535.0 if a.dtype in (np.uint16, np.int32) else 255.0)
    a = a if a.ndim == 2 else a[..., 0]
    return np.asarray(Image.fromarray(a).resize((n, n), Image.LANCZOS))


def pack(only=()):
    """NAME_a: colour + height (alpha for the twigs), NAME_n: normal xy, roughness, occlusion"""
    out = RAW / "packed"; out.mkdir(parents=True, exist_ok=True)
    for name, (src, n) in SOURCE.items():
        if only and name not in only:
            continue
        im = Image.open(find(src, "color"))
        col = np.asarray(im.convert("RGB").resize((n, n), Image.LANCZOS)).astype(np.float32) / 255
        if name in TONE:
            col = col ** (np.log(np.array(TONE[name]) / 255.0) / np.log(col.mean((0, 1)))).astype(np.float32)
        lum = col.mean(-1)
        soft = lambda a, r: gaussian_filter(a.astype(np.float32), r, mode="wrap")
        arm = find(src, "arm")
        arm = np.asarray(Image.open(arm).convert("RGB").resize((n, n), Image.LANCZOS)) / 255.0 if arm else None
        f = find(src, "height")
        h = grey(f, n) if f else np.clip((soft(lum, 2) - soft(lum, 40)) * 2.2 + 0.5, 0, 1)
        h = np.clip((h - np.percentile(h, 1)) / max(np.percentile(h, 99) - np.percentile(h, 1), 1e-3), 0, 1)
        f = find(src, "ao")
        ao = grey(f, n) if f else arm[..., 0] if arm is not None else np.clip(0.55 + lum * 1.6, 0, 1)
        f = find(src, "rough")
        ro = grey(f, n) if f else arm[..., 1] if arm is not None else np.full((n, n), 0.62 if name == "cards" else 0.9)
        nr = np.asarray(Image.open(find(src, "normal")).convert("RGB").resize((n, n), Image.LANCZOS)).astype(np.float32) / 255
        cut = name == "cards" or name.startswith("plant_")
        if cut:          # colour spreads under the transparent part, or the edges go dark far away
            f = find(src, "alpha")
            h = grey(f, n) if f else np.asarray(im.convert("RGBA").resize((n, n), Image.LANCZOS))[..., 3] / 255.0
            for a in (col, nr):
                m = (h > 0.5).astype(np.float32); acc, w = a * m[..., None], m.copy(); res = acc.copy(); got = m.copy()
                for r in (2, 6, 18, 60, 200):
                    b = np.stack([soft(acc[..., i], r) for i in range(3)], -1); bw = soft(w, r)
                    t = np.clip(bw * 8, 0, 1) * (1 - got); res += b / np.maximum(bw, 1e-4)[..., None] * t[..., None]; got += t
                a[:] = np.where((h > 0.5)[..., None], a, res + (1 - got)[..., None] * a[h > 0.5].mean(0))
            ao = np.ones((n, n))
        for suffix, a in (("a", np.dstack([col, h])), ("n", np.dstack([nr[..., :2], ro, ao])))[:1 if name.startswith("plant_") else 2]:
            Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(out / f"{name}_{suffix}.png")
    for f in RAW.glob("*_mask.png"):
        im = Image.open(f)
        im.convert("RGBA" if im.mode == "RGBA" else "L").save(out / f.name)


def run(kind, *cmd):
    q = os.environ.get("HEAVY")      # an optional wrapper that waits for a free slot
    subprocess.run((["bash", q, kind] if q else []) + [str(c) for c in cmd], check=True)


def main(steps):
    RAW.mkdir(parents=True, exist_ok=True); MODELS.mkdir(parents=True, exist_ok=True); TEXTURES.mkdir(parents=True, exist_ok=True)
    blender = [os.environ.get("BLENDER", "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"), "-b", "--factory-startup", "-P"]
    godot = json.loads((ROOT / "configs/local.json").read_text())["godot"]
    here = ROOT / "art"
    for s in steps:
        if s == "scans":
            run("py", sys.executable, "-I", here / "scans.py", SCANS)
        elif s == "sky":
            run("godot", godot, "--headless", "--path", ROOT / "sim", "-s", here / "world_sky.gd", "--", SCANS / "hdri", TEXTURES)
        elif s == "people":
            run("blender", *blender, here / "scan_people.py", "--", SCANS)
        elif s == "things":
            run("blender", *blender, here / "scan_props.py", "--", SCANS, MODELS)
        elif s == "cards":
            run("blender", *blender, here / "world_cards.py", "--", RAW)
        elif s == "surfaces":
            run("py", sys.executable, here / "world_surfaces.py", RAW)
        elif s in ("trees", "props"):
            run("blender", *blender, here / f"world_{s}.py", "--", MODELS)
        elif s == "pack":
            pack([x for x in steps if x in SOURCE])
        elif s == "bake":
            run("godot", godot, "--headless", "--path", ROOT / "sim", "--import")
            run("godot", godot, "--path", ROOT / "sim", "-s", here / "world_bake.gd", "--", RAW / "packed", TEXTURES)


main(sys.argv[1:] or ["cards", "surfaces", "trees", "props", "pack", "bake"])
