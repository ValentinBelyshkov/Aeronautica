"""Atlas of 4x4 material tiles for the aircraft: air_a.jpg (colour) and air_b.jpg (normal x, normal y, roughness).
Called by art/air.py. Everything is drawn here, tiles repeat without seams."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

N = 512
TAU_ = 2 * np.pi
rng = np.random.default_rng(7)
Y, X = np.mgrid[0:N, 0:N] / N


def noise(f0, f1=None, ax=1.0, ay=1.0):
    """Seamless noise 0..1 with wavelengths N/f1..N/f0 pixels, stretched by ax, ay"""
    f1 = f1 or f0 * 4
    s = np.fft.fft2(rng.standard_normal((N, N)))
    k = np.fft.fftfreq(N, 1 / N)
    r = np.hypot(k[None, :] * ax, k[:, None] * ay)
    s *= np.exp(-(r / f1) ** 2) * (1 - np.exp(-(r / f0) ** 2)) / np.maximum(r, 1) ** .7
    o = np.real(np.fft.ifft2(s))
    lo, hi = np.percentile(o, [1, 99])
    return np.clip((o - lo) / (hi - lo), 0, 1)


def nrm(h, k):
    """Height in pixels -> normal x, y (Godot and glTF: +Y up in texture space)"""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5 * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5 * k
    l = np.sqrt(dx * dx + dy * dy + 1)
    return -dx / l * .5 + .5, dy / l * .5 + .5


def tile(rgb, h=None, k=1.0, rough=.5, n=None):
    rgb = np.broadcast_to(np.asarray(rgb, float) if np.ndim(rgb) != 2 else np.asarray(rgb)[..., None], (N, N, 3))
    nx, ny = n if n else nrm(h if h is not None else np.zeros((N, N)), k)
    b = np.stack([nx, ny, np.broadcast_to(rough, (N, N))], -1)
    return np.clip(rgb, 0, 1), np.clip(b, 0, 1)


def scratches(n, lo=20, hi=160, w=1):
    im = Image.new("L", (N * 3, N * 3))
    d = ImageDraw.Draw(im)
    for _ in range(n):
        x, y = rng.uniform(N, 2 * N, 2)
        a, l = rng.uniform(0, 6.28), rng.uniform(lo, hi)
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                d.line([x + ox, y + oy, x + ox + np.cos(a) * l, y + oy + np.sin(a) * l], int(rng.uniform(60, 255)), w)
    return np.asarray(im)[N:2 * N, N:2 * N] / 255.


def font(s):
    return ImageFont.load_default(s)


def draw(bg, f):
    """PIL drawing at double size -> float image"""
    im = Image.new("RGB", (N * 2, N * 2), bg)
    f(ImageDraw.Draw(im), im)
    return np.asarray(im.resize((N, N), Image.LANCZOS)) / 255.


def lum(a):
    return a.mean(-1)


def paint():
    m, g, s = noise(2, 8), noise(40, 120), scratches(26)
    c = .95 + .05 * m - .05 * (noise(6, 30) > .8) * g
    return tile(np.stack([c, c, c * .995], -1), noise(20, 50) * .5 - s * .25, .10, .27 + .16 * m + .06 * g + .2 * s)


def carbon():
    """2x2 twill, 8 tows across the tile, clear coat with fine waves"""
    n = 8
    u, v = X * n, Y * n
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    warp = ((iu + iv) % 4) < 2
    fu, fv = u % 1 - .5, v % 1 - .5
    along = np.where(warp, fv, fu)
    across = np.where(warp, fu, fv)
    f = noise(60, 200, 1, .06) * warp + noise(60, 200, .06, 1) * ~warp
    edge = np.clip(1 - (np.abs(across) * 2) ** 8, 0, 1)
    c = (.055 + .06 * warp + .045 * f) * (.45 + .55 * edge)
    tx = np.where(warp, across * .26, along * .12)
    ty = np.where(warp, along * .12, across * .26)
    w = nrm(noise(3, 12), 2.0)
    nx, ny = .5 + tx * .5 + (w[0] - .5) + (f - .5) * .05 * warp, .5 - ty * .5 + (w[1] - .5) + (f - .5) * .05 * ~warp
    return tile(np.stack([c, c * 1.01, c * 1.05], -1), rough=.30 + .1 * f + .15 * (1 - edge), n=(nx, ny))


def plastic():
    g, m = noise(60, 220), noise(3, 12)
    c = .92 + .08 * g - .06 * m
    return tile(c, g, .8, .52 + .16 * g + .06 * m)


def metal():
    b, m, s = noise(20, 250, .02, 1), noise(3, 20), scratches(16, 10, 70)
    c = .84 + .1 * b + .06 * m
    return tile(np.stack([c, c, c * 1.01], -1), b * .5 - s, .35, .24 + .2 * b + .12 * m + .15 * s)


def copper():
    n = 14
    v = (Y * n) % 1 - .5
    h = np.sqrt(np.clip(.25 - v * v, 0, 1)) * 2
    c = np.stack([.86 * h + .06, .40 * h + .03, .15 * h + .02], -1) * (.8 + .2 * noise(4, 40)[..., None])
    return tile(c, h * N / n * .5, .9, .28 + .3 * (1 - h))


def pcb():
    hh = np.zeros((N, N))

    def f(d, im):
        for _ in range(70):
            x, y = rng.uniform(0, 1000, 2)
            p = [(x, y)]
            for _ in range(4):
                a, l = rng.integers(0, 8) * np.pi / 4, rng.uniform(30, 160)
                p.append((p[-1][0] + np.cos(a) * l, p[-1][1] + np.sin(a) * l))
            d.line(p, (26, 30, 40), 7)
        for _ in range(120):
            x, y = rng.uniform(10, 1010, 2)
            d.ellipse([x - 6, y - 6, x + 6, y + 6], (170, 150, 90))
        for x, y, w, h, t in [(300, 290, 230, 230, "H743"), (620, 340, 150, 150, "GYRO"), (120, 420, 120, 170, "OSD"), (430, 640, 260, 100, "MEM"), (700, 620, 170, 210, "BEC"), (150, 700, 180, 180, "")]:
            for i in range(int(w // 20)):
                for yy in (y - 12, y + h):
                    d.rectangle([x + 6 + i * 20, yy, x + 16 + i * 20, yy + 12], (190, 190, 185))
            d.rectangle([x, y, x + w, y + h], (20, 20, 22))
            d.text((x + w * .16, y + h * .36), t, (120, 122, 125), font(int(min(w, h) * .26)))
        for _ in range(90):
            x, y = rng.uniform(40, 980, 2)
            w, h = (26, 14) if rng.random() < .5 else (14, 26)
            d.rectangle([x - 6, y - 4, x + w + 6, y + h + 4], (185, 185, 180))
            d.rectangle([x, y, x + w, y + h], (120, 88, 58) if rng.random() < .6 else (15, 15, 16))
        for i in range(12):
            for k in (0, 1):
                d.rectangle([30 + i * 82, 6 + k * 970, 82 + i * 82, 46 + k * 970], (214, 178, 90))
                d.rectangle([6 + k * 970, 30 + i * 82, 46 + k * 970, 82 + i * 82], (214, 178, 90))
        d.text((420, 860), "AERO FC", (215, 215, 215), font(46))
    c = draw((13, 16, 24), f)
    hh = np.asarray(Image.fromarray((lum(c) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.8))) / 255.
    return tile(c, hh * 3, .8, .32 + .15 * noise(30))


def web():
    """Woven strap"""
    n = 24
    u, v = X * n, Y * n
    w = (np.floor(u) + np.floor(v)) % 2 < 1
    h = np.where(w, np.cos((u % 1 - .5) * np.pi), np.cos((v % 1 - .5) * np.pi))
    c = (.45 + .55 * h) * (.85 + .15 * noise(20, 100))
    return tile(c, h * 4, .8, .9)


def label(kind):
    def f(d, im):
        w = 1024
        if kind == 0:                       # LiPo pack: dark wrap, coloured band, print
            d.polygon([(0, 250), (640, 250), (500, 560), (0, 560)], (238, 238, 236))
            d.polygon([(660, 250), (740, 250), (600, 560), (520, 560)], (150, 150, 150))
            d.text((40, 270), "AERO", (12, 12, 14), font(200))
            d.text((44, 470), "HIGH DISCHARGE", (60, 60, 64), font(56))
            d.text((40, 600), "Li-Po", (240, 240, 240), font(120))
            d.text((40, 745), "GRAPHENE  POWER  PACK", (170, 170, 174), font(46))
            for i, t in enumerate(["CHARGE BALANCED ONLY", "DO NOT PUNCTURE", "STORE AT 3.80 V / CELL"]):
                d.text((580, 612 + i * 40), t, (150, 150, 155), font(28))
            d.polygon([(900, 700), (985, 850), (815, 850)], (240, 190, 20))
            d.text((886, 742), "!", (15, 15, 15), font(96))
        else:                               # large smart battery
            d.rectangle([60, 330, 560, 520], (235, 236, 238))
            d.text((90, 350), "AERO CELL", (15, 16, 18), font(88))
            d.text((90, 450), "SMART  BATTERY  /  HV", (70, 72, 76), font(38))
            for i in range(5):
                d.rounded_rectangle([640 + i * 66, 360, 690 + i * 66, 392], 10, (60, 230, 110) if i < 4 else (40, 60, 45))
            d.polygon([(720, 440), (790, 560), (650, 560)], (245, 195, 20))
            d.text((706, 462), "!", (10, 10, 10), font(84))
            for i, t in enumerate(["HIGH VOLTAGE. AUTHORISED SERVICE ONLY", "KEEP DRY / IP54   MAX 60 C"]):
                d.text((70, 560 + i * 40), t, (150, 152, 156), font(26))
    c = draw((34, 35, 38) if kind == 0 else (46, 48, 51), f)
    g = noise(2, 9) if kind == 0 else noise(80, 200)
    return tile(c, g * (4 if kind == 0 else 1), .55, (.26 if kind == 0 else .45) + .15 * g)


def decals():
    """White = the colour of the vertex, black = the paint under it"""
    def f(d, im):
        W = (255, 255, 255)
        d.text((20, 0), "AERO-27", W, font(236))              # 0..0.27
        for i in range(24):                                   # 0.30..0.36 warning stripes
            d.polygon([(i * 60 - 60, 368), (i * 60 - 30, 368), (i * 60 + 10, 308), (i * 60 - 20, 308)], W)
        d.text((24, 390), "NO STEP", W, font(80))             # 0.38..0.48
        d.text((400, 390), "AERONAUTICA", W, font(62))
        d.text((24, 500), "CAUTION: PROPELLER", W, font(44))  # 0.49..0.55
        d.text((560, 500), "BATTERY  > >", W, font(44))
        r = np.random.default_rng(3)                          # 0.58..0.98 code
        for i in range(17):
            for k in range(17):
                eye = [(i, k), (16 - i, k), (i, 16 - k)]
                on = r.random() < .5
                for a, b in eye:
                    if a < 7 and b < 7:
                        m = max(abs(a - 3), abs(b - 3))
                        on = m != 2
                    elif a < 8 and b < 8:
                        on = False
                if on:
                    d.rectangle([40 + i * 22, 600 + k * 22, 61 + i * 22, 621 + k * 22], W)
        for i in range(9):                                    # vents
            d.rounded_rectangle([500 + i * 54, 610, 526 + i * 54, 780], 12, W)
        d.ellipse([520, 830, 660, 970], W); d.ellipse([545, 855, 635, 945], (0, 0, 0)); d.ellipse([570, 880, 610, 920], W)
        d.polygon([(760, 830), (960, 900), (760, 970), (810, 900)], W)
    c = draw((0, 0, 0), f)
    return tile(c, rough=.4 + .1 * noise(10))


def box():
    def f(d, im):
        d.rectangle([0, 440, 1024, 584], (196, 164, 112))
        d.rectangle([0, 508, 1024, 514], (96, 70, 44))
        d.rectangle([620, 90, 940, 350], (236, 234, 228))
        for i in range(44):
            x = 640 + i * 6.4
            if rng.random() < .55:
                d.rectangle([x, 230, x + rng.uniform(1, 5), 330], (15, 15, 15))
        d.text((640, 104), "AERO DELIVERY", (20, 20, 20), font(36))
        d.text((640, 150), "ZONE 27 / 2.0 KG", (20, 20, 20), font(30))
        for i in range(2):
            x = 90 + i * 170
            d.line([x + 60, 860, x + 60, 720], (60, 40, 25), 18)
            d.polygon([(x + 20, 750), (x + 60, 680), (x + 100, 750)], (60, 40, 25))
        d.line([80, 890, 350, 890], (60, 40, 25), 14)
    c = draw((158, 118, 76), f)
    fl = np.sin(X * N * 2 * np.pi / 8)
    n = noise(8, 60)
    return tile(c * (.86 + .14 * n[..., None]) + .012 * fl[..., None], n * 3 + fl * .3, .5, .82 + .1 * n - .4 * ((Y > .43) & (Y < .57)))


def seat():
    g = noise(30, 110)
    u, v = X * 8, Y * 8
    dots = np.exp(-(((u % 1 - .5) ** 2 + (v % 1 - .5) ** 2) / .012))
    return tile(.9 - .5 * dots + .1 * g, g * 2 - dots * 6, .8, .62 + .1 * g)


def tpu():
    """Printed part: layer lines"""
    n = 40
    h = np.abs(np.sin(Y * n * np.pi)) ** .5
    j = noise(3, 60, .05, 1)
    return tile(.72 + .28 * h - .1 * j, (h + j * .5) * 4, .7, .55 + .2 * (1 - h))


def smooth():
    s, m = scratches(24, 8, 60), noise(2, 10)
    return tile(.96 + .04 * m, m * 3, .2, .22 + .10 * m + .25 * s)


def grime():
    """Not a material: red = finger marks and wipes, green = dust and specks, blue = large stains. Laid over everything by the shader"""
    fp = np.zeros((N, N))
    for _ in range(9):
        cx, cy, a = rng.uniform(0, 1), rng.uniform(0, 1), rng.uniform(0, 3.14)
        dx, dy = (X - cx + .5) % 1 - .5, (Y - cy + .5) % 1 - .5
        u, v = dx * np.cos(a) + dy * np.sin(a), -dx * np.sin(a) + dy * np.cos(a)
        r = np.hypot(u / .045, v / .065)
        k = rng.uniform(-.4, .4)
        ridge = .5 + .5 * np.sin(np.hypot(u + k * .03, v * .75 + .02) * TAU_ / .0052 + 3 * noise(4, 12))
        fp = np.maximum(fp, np.clip(1.15 - r, 0, 1) ** .5 * (r < 1.15) * ridge * rng.uniform(.4, 1) * (.4 + .6 * noise(6, 40)))
    wipe = noise(3, 40, .25, 1) ** 2 * .45
    g = (noise(60, 250) > .93) * .7 + noise(100, 256) * .3
    return tile(np.stack([np.clip(fp + wipe, 0, 1), np.clip(g, 0, 1), noise(1.5, 7)], -1), rough=.06)


def main(out):
    tiles = [paint(), carbon(), plastic(), metal(), copper(), pcb(), web(), label(0), label(1), decals(),
             grime(), tile([1, 1, 1], rough=.3), box(), seat(), tpu(), smooth()]
    for i, n in ((0, "a"), (1, "b")):
        im = np.concatenate([np.concatenate([t[i] for t in tiles[r * 4:r * 4 + 4]], 1) for r in range(4)], 0)
        Image.fromarray((im * 255 + .5).astype(np.uint8)).save(f"{out}/air_{n}.png")


main(sys.argv[1])
