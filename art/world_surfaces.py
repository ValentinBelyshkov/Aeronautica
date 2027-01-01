"""Tiling PBR sets drawn with numpy: the stand-ins for scanned ones.
python art/world_surfaces.py OUT_DIR [asphalt ...]     (normally started by art/world.py)
Every set is NAME_color.png, NAME_normal.png (OpenGL, Y up), NAME_rough.png, NAME_ao.png, NAME_height.png."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

OUT = sys.argv[1]
rng = np.random.default_rng(11)


def noise(n, cells, cy=None):
    """Periodic value noise, 0..1"""
    cy = cy or cells
    g = rng.random((cy, cells))
    x, y = np.arange(n) * cells / n, np.arange(n) * cy / n
    xi, yi = x.astype(int), y.astype(int)
    fx, fy = x - xi, y - yi
    fx, fy = fx ** 3 * (fx * (fx * 6 - 15) + 10), fy ** 3 * (fy * (fy * 6 - 15) + 10)
    a = g[yi][:, xi]; b = g[yi][:, (xi + 1) % cells]; c = g[(yi + 1) % cy][:, xi]; d = g[(yi + 1) % cy][:, (xi + 1) % cells]
    fy = fy[:, None]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(n, cells, octaves=6, gain=0.5, cy=None):
    s, a, t = 0, 1, 0
    for i in range(octaves):
        if cells * 2 ** i > n / 2:
            break
        s = s + a * noise(n, cells * 2 ** i, (cy or cells) * 2 ** i); t += a; a *= gain
    return s / t


def cells(n, k, sx=1.0, sy=1.0, warp=None):
    """Periodic Voronoi: distance to the nearest and the second point, index. sx, sy squeeze it (whole numbers of repeats)"""
    p = rng.random((k, 2))
    y, x = np.mgrid[0:n, 0:n] / n
    if warp is not None:
        x, y = x + warp[0], y + warp[1]
    box = np.array([sx, sy])
    d, i = cKDTree(p * box, boxsize=box).query((np.stack([x, y], -1) % 1.0) * box, k=2, workers=4)
    return d[..., 0] * np.sqrt(k), d[..., 1] * np.sqrt(k), i[..., 0]


def blur(a, s):
    return gaussian_filter(a, s, mode="wrap")


def lerp(a, b, t):
    return a * (1 - t) + b * t


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rgb(c, k):
    return np.asarray(c)[None, None, :] * np.asarray(k)[..., None]


def png(name, a):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(f"{OUT}/{name}.png")


def save(name, color, height, rough, size_m, depth_m, ao=1.0):
    """depth_m: metres between height 0 and 1; size_m: metres in one tile"""
    n = height.shape[0]
    k = depth_m * n / size_m
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5 * k
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5 * k
    nn = np.stack([-dx, dy, np.ones_like(dx)], -1)
    nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
    cav = np.clip(1 - (blur(height, n / 90) - height).clip(0) * 2.2, 0.25, 1) * np.clip(1 - (blur(height, n / 300) - height).clip(0) * 2.0, 0.3, 1)
    png(name + "_color", color); png(name + "_normal", nn * 0.5 + 0.5); png(name + "_rough", rough * np.ones_like(height))
    png(name + "_ao", cav * ao); png(name + "_height", height)


def asphalt(n=1024):                 # 3 m
    d1, d2, i = cells(n, 26000)
    e1, e2, j = cells(n, 5200)
    tone = rng.random(26000)[i]; big = rng.random(5200)[j]
    s1 = step(0.9, 0.25, d1); s2 = step(0.62, 0.2, e1) * (big > 0.45)
    h = np.maximum(s1 * (0.35 + 0.35 * tone), s2 * (0.6 + 0.4 * big))
    lo = fbm(n, 3, 5)
    c = 0.235 + 0.12 * (tone - 0.4) * s1 + 0.17 * (big - 0.55) * s2 + 0.07 * (lo - 0.5)
    c = c * (0.72 + 0.42 * h)
    col = rgb([1.0, 0.985, 0.955], c)
    col += rgb([0.10, 0.07, 0.03], s2 * (big > 0.86))
    pit = step(0.70, 0.80, fbm(n, 24, 4))
    h = h * (1 - 0.8 * pit); col *= (1 - 0.35 * pit)[..., None]
    save("asphalt", col, h * 0.8 + lo * 0.2, 0.86 + 0.1 * (1 - h) - 0.12 * step(0.55, 0.75, lo), 3.0, 0.006)


def concrete(n=1024):                # 3.5 m, one slab
    lo, mid, hi = fbm(n, 3, 6), fbm(n, 10, 6), fbm(n, 90, 3)
    broom = fbm(n, 4, 3, 0.7, cy=220)
    d1, _, i = cells(n, 7000); r = rng.random(7000)[i]
    pit = step(0.55, 0.25, d1 / np.maximum(r, 0.05) ** 2) * (r > 0.93) * step(0.45, 0.6, mid + 0.1 * r)
    wear = step(0.52, 0.66, mid)
    e1, _, j = cells(n, 14000); st = rng.random(14000)[j]
    stone = step(0.6, 0.3, e1) * wear
    c = 0.53 + 0.13 * (lo - 0.5) + 0.06 * (hi - 0.5) + 0.035 * (broom - 0.5) + stone * (st - 0.5) * 0.16 - 0.05 * wear
    col = np.stack([c * 1.02, c, c * 0.945], -1)
    dirt = step(0.50, 0.72, fbm(n, 5, 6))
    col = lerp(col, col * np.array([0.72, 0.68, 0.60]), dirt[..., None] * 0.7)
    col *= (1 - 0.45 * pit)[..., None]
    h = 0.6 + 0.12 * (broom - 0.5) + 0.10 * (hi - 0.5) + 0.2 * (lo - 0.5) - 0.45 * pit - 0.12 * wear + 0.12 * stone
    save("concrete", col, h, 0.88 - 0.08 * dirt + 0.05 * wear, 3.5, 0.006)


def dirt(n=1024):                    # 2.5 m
    lo, mid, hi = fbm(n, 4, 7), fbm(n, 14, 6), fbm(n, 70, 3)
    w = (fbm(n, 12, 4) - 0.5) * 0.03, (fbm(n, 12, 4) - 0.5) * 0.03
    d1, d2, i = cells(n, 1500, warp=w); r = rng.random(1500)[i]; g = rng.random(1500)[i]
    peb = np.sqrt(np.clip(1 - (d1 / (0.10 + 0.34 * r ** 3)) ** 2, 0, 1)) * (r > 0.35)
    f1, _, k = cells(n, 16000, warp=w); q = rng.random(16000)[k]
    grit = np.sqrt(np.clip(1 - (f1 / (0.2 + 0.35 * q)) ** 2, 0, 1)) * (q > 0.4)
    h = 0.45 * lo + 0.25 * mid + 0.10 * hi
    h = np.maximum(h + 0.06 * grit, h * 0.75 + 0.40 * peb * (0.4 + r * 0.6))
    c = 0.40 + 0.34 * (lo - 0.5) + 0.22 * (mid - 0.5) + 0.12 * (hi - 0.5)
    col = np.stack([c * 1.12, c * 0.92, c * 0.70], -1)
    pc = rgb([1.0, 0.95, 0.86], 0.38 + 0.26 * g) * (0.75 + 0.3 * mid)[..., None]
    col = lerp(col, pc, (peb > 0.12)[..., None] * 0.85)
    col = lerp(col, col * (0.8 + 0.5 * q)[..., None], (grit > 0.1)[..., None] * 0.6)
    save("dirt", col, np.clip(h, 0, 1), 0.93, 2.5, 0.05)


def bark(n=1024):
    # spruce: small round scales
    w = (fbm(n, 6, 4) - 0.5) * 0.05, (fbm(n, 6, 4) - 0.5) * 0.05
    d1, d2, i = cells(n, 420, 1.0, 1.0, w); r = rng.random(420)[i]
    e1, e2, j = cells(n, 1900, 1.0, 1.0, w); q = rng.random(1900)[j]
    fine = fbm(n, 40, 4)
    h = step(0.0, 0.35, d2 - d1) * (0.45 + 0.4 * r) + 0.22 * step(0.0, 0.3, e2 - e1) * q + 0.15 * (fine - 0.5)
    c = 0.30 + 0.16 * (r - 0.5) + 0.12 * (q - 0.5) + 0.14 * (fine - 0.5)
    col = np.stack([c * 1.16, c * 0.96, c * 0.80], -1) * (0.45 + 0.65 * np.clip(h, 0, 1))[..., None]
    save("bark_spruce", col, np.clip(h, 0, 1), 0.92, 0.8, 0.02)
    # oak: long deep furrows
    wx = (fbm(n, 5, 4, cy=8) - 0.5) * 0.10
    d1, d2, i = cells(n, 170, 1.0, 0.28, (wx, (fbm(n, 6, 3) - 0.5) * 0.1)); r = rng.random(170)[i]
    grain = fbm(n, 70, 4, 0.6, cy=14)
    ridge = step(0.0, 0.26, (d2 - d1)) ** 0.8
    h = ridge * (0.65 + 0.25 * r) + 0.30 * (grain - 0.5) * ridge
    c = 0.36 + 0.12 * (r - 0.5) + 0.24 * (grain - 0.5)
    moss = step(0.55, 0.75, fbm(n, 4, 5)) * ridge
    col = np.stack([c * 1.05, c * 0.96, c * 0.84], -1) * (0.48 + 0.58 * np.clip(h, 0, 1))[..., None]
    col = lerp(col, col * np.array([0.85, 1.05, 0.62]), moss[..., None] * 0.6)
    save("bark_oak", col, np.clip(h, 0, 1), 0.94, 1.0, 0.035)
    # birch: white with dark dashes and black cracks
    lo = fbm(n, 5, 6); hor = fbm(n, 5, 5, 0.6, cy=60)
    c = 0.80 + 0.12 * (lo - 0.5) + 0.12 * (hor - 0.5)
    col = np.stack([c * 1.0, c * 0.97, c * 0.91], -1)
    col = lerp(col, np.ones_like(col) * np.array([0.72, 0.56, 0.42]), (step(0.6, 0.8, hor) * 0.35)[..., None])
    h = 0.6 + 0.15 * (hor - 0.5)
    y, x = np.mgrid[0:n, 0:n] / n
    dash = np.zeros((n, n)); crack = np.zeros((n, n))
    for k in range(260):
        cx, cy, l, t = rng.random(), rng.random(), rng.uniform(0.012, 0.07), rng.uniform(0.0012, 0.0032)
        dx, dy = (x - cx + 0.5) % 1 - 0.5, (y - cy + 0.5) % 1 - 0.5
        dash = np.maximum(dash, step(1.0, 0.6, np.sqrt((dx / l) ** 2 + (dy / t) ** 2)))
    wob = (fbm(n, 16, 5) - 0.5)
    for k in range(9):
        cx, cy, l, t = rng.random(), rng.random(), rng.uniform(0.05, 0.13), rng.uniform(0.015, 0.05)
        dx, dy = (x - cx + 0.5) % 1 - 0.5, (y - cy + 0.5) % 1 - 0.5
        crack = np.maximum(crack, step(1.05, 0.75, np.sqrt((dx / l) ** 2 + ((dy + np.abs(dx) * 0.35) / t) ** 2) + wob * 1.5))
    col = lerp(col, np.ones_like(col) * np.array([0.24, 0.20, 0.17]), (dash * 0.8)[..., None])
    rough_c = rgb([0.17, 0.15, 0.135], 0.5 + 0.9 * fbm(n, 60, 3))
    col = lerp(col, rough_c, crack[..., None])
    h = h - 0.10 * dash + crack * (fbm(n, 40, 4) - 0.55) * 1.4
    save("bark_birch", col, np.clip(h, 0, 1), 0.62 + 0.3 * crack, 0.8, 0.012)


def steel(n=1024):                   # 2 m: painted steel (grey, the paint colour multiplies it) and rust
    lo, mid, hi = fbm(n, 4, 6), fbm(n, 20, 6), fbm(n, 160, 2)
    scr = np.zeros((n, n))
    im = Image.new("L", (n, n), 0); d = ImageDraw.Draw(im)
    for _ in range(170):
        x, y, a, l = rng.random() * n, rng.random() * n, rng.normal(0, 0.5) + (np.pi / 2 if rng.random() < 0.3 else 0), rng.uniform(10, 130)
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                d.line([x + ox, y + oy, x + ox + np.cos(a) * l, y + oy + np.sin(a) * l], fill=int(rng.uniform(60, 220)), width=1)
    scr = np.asarray(im) / 255.0
    drip = fbm(n, 60, 4, 0.6, cy=3)
    c = 0.78 + 0.16 * (lo - 0.5) + 0.12 * (mid - 0.5) + 0.05 * (hi - 0.5) + 0.12 * (drip - 0.5) + 0.12 * scr
    save("paint", rgb([1, 1, 1], c), 0.5 + 0.18 * (hi - 0.5) + 0.25 * (mid - 0.5) - 0.2 * scr, 0.50 + 0.30 * (lo - 0.4) + 0.12 * (mid - 0.5) - 0.1 * scr, 2.0, 0.0022)
    d1, d2, i = cells(n, 2500, warp=((mid - 0.5) * 0.02, (lo - 0.5) * 0.02)); r = rng.random(2500)[i]
    f = fbm(n, 30, 5)
    t = np.clip(0.5 * lo + 0.6 * f + 0.3 * (r - 0.5), 0, 1)
    dark, warm, light = np.array([0.20, 0.105, 0.07]), np.array([0.43, 0.215, 0.10]), np.array([0.60, 0.36, 0.18])
    col = np.where((t < 0.55)[..., None], lerp(dark, warm, np.clip(t / 0.55, 0, 1)[..., None]), lerp(warm, light, np.clip((t - 0.55) / 0.45, 0, 1)[..., None]))
    save("rust", col, np.clip(0.4 * f + 0.4 * r * step(0, 0.3, d2 - d1) + 0.3 * hi, 0, 1), 0.88 + 0.08 * f, 2.0, 0.008)


def masks(n=1024):
    """macro: four different noises for blending and colour. wear: R cracks, G sealed joints, B stains, A small chips (12 m)"""
    png("macro_mask", np.stack([(a - a.min()) / (a.max() - a.min()) for a in (fbm(512, 4, 7), fbm(512, 5, 7), fbm(512, 24, 5), fbm(512, 9, 6, 0.65))], -1))
    w = (fbm(n, 14, 6) - 0.5) * 0.035, (fbm(n, 14, 6) - 0.5) * 0.035
    d1, d2, i = cells(n, 26, warp=w)
    keep = fbm(n, 6, 3)
    crack = step(0.014, 0.004, d2 - d1) * step(0.42, 0.55, keep)
    e1, e2, j = cells(n, 700, warp=w)
    allig = step(0.10, 0.03, e2 - e1) * step(0.62, 0.72, fbm(n, 5, 4))      # crocodile cracks in weak places
    crack = np.maximum(crack, allig * 0.8)
    g1, g2, _ = cells(n, 11, warp=((fbm(n, 9, 4) - 0.5) * 0.05, (fbm(n, 9, 4) - 0.5) * 0.05))
    seal = step(0.022, 0.014, (g2 - g1) + (fbm(n, 40, 3) - 0.5) * 0.012) * step(0.45, 0.5, fbm(n, 4, 2))
    stain = np.zeros((n, n)); y, x = np.mgrid[0:n, 0:n] / n; wob = fbm(n, 18, 5) - 0.5
    for _ in range(26):
        cx, cy, r = rng.random(), rng.random(), rng.uniform(0.006, 0.035)
        q = np.hypot((x - cx + 0.5) % 1 - 0.5, (y - cy + 0.5) % 1 - 0.5) / r + wob * 0.9
        stain = np.maximum(stain, step(1.0, 0.5, q) * rng.uniform(0.35, 1.0))
    chip = fbm(n, 90, 4, 0.6)
    png("wear_mask", np.stack([crack, seal, stain, (chip - chip.min()) / (chip.max() - chip.min())], -1))


def marks():
    """Made-up container markings, white on nothing: L8, 2048 x 1024. Left half: side wall, right half: door and small plates"""
    im = Image.new("L", (2048, 1024), 0); d = ImageDraw.Draw(im)
    def f(s):
        for name in ("bahnschrift.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
            try:
                return ImageFont.truetype(name, s)
            except OSError:
                pass
        return ImageFont.load_default()
    d.text((60, 60), "AERONAUTICA", font=f(150), fill=255)
    d.text((66, 215), "TEST RANGE  ·  FIELD STORAGE", font=f(44), fill=230)
    d.rectangle([60, 285, 960, 295], fill=230)
    for k, t in enumerate(("ANTC 104 582 7", "ANTC 217 036 1", "ANTC 330 915 4", "ANTC 482 660 9")):      # one row for an instance
        d.text((1080, 40 + k * 120), t, font=f(96), fill=255)
    for k, t in enumerate(("MAX GROSS   20 000 KG", "TARE         2 210 KG", "NET         17 790 KG", "CU.CAP.       33.1 M3")):
        d.text((1080, 560 + k * 52), t, font=f(42), fill=235)
    d.polygon([(1090, 960), (1150, 850), (1210, 960)], outline=255, width=8); d.text((1137, 885), "!", font=f(60), fill=255)
    d.text((1240, 890), "KEEP CLEAR OF DOORS", font=f(40), fill=235)
    im.save(f"{OUT}/marks_mask.png")


for f in sys.argv[2:] or ("asphalt", "concrete", "dirt", "bark", "steel", "masks", "marks"):
    rng = np.random.default_rng(11)
    globals()[f]()
