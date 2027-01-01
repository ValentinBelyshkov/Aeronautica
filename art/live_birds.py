# Birds: 0 peregrine falcon, 1 herring gull, 2 hooded crow, 3 golden eagle -> sim/assets/models/live_bird_<n>.glb
# Rebuild all: for i in 0 1 2 3; do blender -b --factory-startup -P art/live_birds.py -- $i; done
import sys, os, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from live_common import *

A = np.array
HEAD_X = 0
SP = [
    dict(name="falcon", span=1.05, C=0.15, shoulder=(.055, .040, .016), elbow=(.028, .110, .020), wrist=(.072, .215, .022), hand=(.055, .300, .020),
         pth=(14, 71), plen=[.138, .147, .157, .168, .184, .200, .216, .232, .243, .232], pw=.029, sw=.031, slen=(.108, .134), ns=13, finger=0.0, point=.55,
         bx=[.158, .150, .135, .115, .095, .070, .040, .010, -.030, -.070, -.110, -.145, -.165],
         bw=[.0085, .0158, .0222, .0243, .0252, .0340, .0460, .0500, .0460, .0360, .0240, .0150, .0070],
         bz=[.0040, .0050, .0060, .0060, .0040, .0020, .0000, -.002, -.002, .0000, .0030, .0050, .0050], neck=.090,
         tail=(-.120, .160, 22, .030), eye=(.1405, 63, .0047), brow=.0019, beak=dict(l=.0164, h=.0140, w=.0064, hook=.0085, col=(.40, .45, .50), tip=(.09, .09, .10), cere=(.84, .66, .22)),
         iris=(.085, .048, .032), leg=(.92, .70, .13), legr=.0046, raptor=True, shing=(26, .0115)),
    dict(name="gull", span=1.40, C=.175, shoulder=(.050, .046, .020), elbow=(.030, .150, .026), wrist=(.085, .300, .032), hand=(.060, .400, .030),
         pth=(13, 70), plen=[.166, .174, .186, .200, .216, .238, .260, .282, .302, .314], pw=.033, sw=.034, slen=(.126, .163), ns=14, finger=0.0, point=.62,
         bx=[.235, .226, .207, .180, .150, .120, .080, .030, -.030, -.090, -.140, -.180, -.210],
         bw=[.0080, .0145, .0240, .0280, .0270, .0320, .0480, .0610, .0600, .0460, .0300, .0180, .0080],
         bz=[.0100, .0120, .0140, .0140, .0100, .0060, .0010, -.003, -.003, .0010, .0040, .0060, .0060], neck=.140,
         tail=(-.155, .175, 24, .038), eye=(.212, 66, .0058), brow=.0008, beak=dict(l=.052, h=.0165, w=.0095, hook=.006, col=(.93, .74, .16), tip=(.93, .76, .25), cere=None),
         iris=(.93, .88, .55), leg=(.86, .60, .56), legr=.0042, raptor=False, shing=(28, .014)),
    dict(name="crow", span=.96, C=.17, shoulder=(.050, .040, .018), elbow=(.018, .115, .022), wrist=(.062, .200, .024), hand=(.046, .275, .022),
         pth=(14, 78), plen=[.160, .168, .178, .190, .208, .224, .234, .228, .204, .160], pw=.036, sw=.037, slen=(.130, .155), ns=12, finger=.42, point=.80,
         bx=[.165, .156, .140, .120, .095, .070, .040, .000, -.040, -.080, -.115, -.145, -.165],
         bw=[.0085, .0150, .0215, .0245, .0255, .0330, .0450, .0510, .0480, .0380, .0260, .0150, .0070],
         bz=[.0060, .0070, .0080, .0080, .0050, .0020, .0000, -.002, -.002, .0000, .0030, .0050, .0050], neck=.090,
         tail=(-.120, .185, 24, .038), eye=(.143, 64, .0047), brow=.0006, beak=dict(l=.050, h=.0185, w=.0120, hook=.005, col=(.14, .14, .145), tip=(.12, .12, .125), cere=None),
         iris=(.09, .055, .04), leg=(.15, .15, .155), legr=.0036, raptor=False, shing=(26, .0125)),
    dict(name="eagle", span=2.10, C=.36, shoulder=(.120, .080, .034), elbow=(.050, .270, .044), wrist=(.130, .490, .050), hand=(.100, .650, .048),
         pth=(12, 76), plen=[.355, .365, .382, .402, .440, .478, .500, .486, .440, .370], pw=.066, sw=.071, slen=(.300, .345), ns=14, finger=.62, point=.82,
         bx=[.330, .318, .292, .262, .230, .190, .130, .050, -.030, -.100, -.170, -.230, -.270],
         bw=[.0130, .0210, .0310, .0360, .0400, .0540, .0780, .0930, .0890, .0720, .0500, .0300, .0140],
         bz=[.0100, .0120, .0150, .0150, .0100, .0060, .0010, -.004, -.004, .0010, .0060, .0100, .0100], neck=.215,
         tail=(-.195, .310, 27, .062), eye=(.301, 60, .0080), brow=.0040, beak=dict(l=.041, h=.0268, w=.0108, hook=.016, col=(.33, .35, .38), tip=(.08, .08, .085), cere=(.84, .66, .22)),
         iris=(.55, .33, .10), leg=(.92, .72, .16), legr=.0095, raptor=True, shing=(30, .021)),
]
AT = 2048
CELL = 56
COL = dict(tail=24, gcov=30, pcov=31, mcov=32, tcov=33, tert=34, scap=35)


# ---------------------------------------------------------------- body surface
class Body:
    def __init__(s, sp):
        s.sp = sp; s.x0 = sp["bx"][0]; s.x1 = sp["bx"][-1]; s.L = s.x0 - s.x1
        s.rx = A(sp["bx"][::-1]); s.rw = A(sp["bw"][::-1]); s.rz = A(sp["bz"][::-1])

    def x_of(s, t):                         # t 0 beak .. 1 tail, more stations on the head
        hl = (s.x0 - s.sp["neck"]) / s.L
        return s.x0 - s.L * curve([0, .55, 1], [0, hl, 1], t)

    def pos(s, x, ph):
        hw = curve(s.rx, s.rw, x); zc = curve(s.rx, s.rz, x)
        b = smooth(s.sp["neck"] + .02, s.sp["neck"] - .1 * s.L, x)
        hu = hw * (.93 + (.70 - .93) * b); hd = hw * (.92 + (.93 - .92) * b)
        t = smooth(s.sp["tail"][0] + .05 * s.L, s.x1, x); hu = hu * (1 - .35 * t); hd = hd * (1 - .3 * t)
        c = np.cos(ph); sn = np.sin(ph)
        r = 1.0 / (np.abs(c) ** 2.25 + np.abs(sn) ** 2.25) ** (1 / 2.25)
        ex, ea, er = s.sp["eye"]                                 # socket and brow ridge
        dx = (x - ex) / er; da = (np.abs(ph) - math.radians(ea)) * hw / er
        k = -.16 * er / .02 * .02 * np.exp(-(dx ** 2 + da ** 2) / 2.2) * 1.2
        k = k + s.sp["brow"] * np.exp(-((dx - .25) / 1.9) ** 2 - ((da + 1.12 - .16 * dx) / .50) ** 2)
        keel = 1 + .05 * b * np.exp(-((np.abs(ph) - np.pi) / .35) ** 2)
        return np.stack([x + 0 * ph, sn * (hw * r + k), zc + np.where(c > 0, hu, hd * keel) * c * r + k * c * .6], -1)


# ---------------------------------------------------------------- plumage colours (sRGB)
def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def paint_body(sp, P, ph, R, T, E, X):
    """P positions, ph angle, R feather id, T along the feather, E distance to its edge"""
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    n = sp["name"]; L = sp["bx"][0] - sp["bx"][-1]; under = np.abs(ph) / np.pi            # 0 back, 1 belly
    wob = (fbm(P * 90 / (L / .32), 3, 3) - .5)
    hx = (x - sp["neck"]) / (sp["bx"][0] - sp["neck"])                                    # 0 neck .. 1 beak
    if n == "falcon":
        back = mix((.30, .32, .35), (.43, .455, .485), T * .5 + R * .5)
        back = mix(back, (.19, .20, .225), smooth(.25, .05, np.abs(T - .55)) * .55)
        belly = mix((.93, .90, .84), (.90, .82, .72), smooth(-.02, .06, x) * smooth(.12, .06, x) + wob * .5)
        bar = (.55 + .45 * R) * smooth(.13, .06, np.abs(T - .74 + .16 * X * X)) * smooth(.055, .015, x) + smooth(.10, .05, np.hypot(T - .8, X * .35)) * smooth(.0, .03, x) * smooth(.105, .06, x)
        belly = mix(belly, (.24, .225, .22), bar * .85)
        c = mix(back, belly, smooth(.44, .54, under + wob * .10))
        cap = mix((.15, .155, .17), (.22, .225, .24), R)
        throat = A((.95, .93, .88))
        cx = np.degrees(np.abs(ph))
        head = mix(cap, throat, smooth(82, 95, cx + wob * 20 + (R - .5) * 9))
        k = np.clip((cx - 74) / 82, 0, 1); mous = smooth(.24, .08, np.abs(hx - .675 + .09 * k + wob * .16 + (R - .5) * .07) + .10 * k * k) * smooth(1, .80, k + (R - .5) * .12)      # moustache
        cap2 = smooth(.40, .16, hx + wob * .25) * smooth(116, 92, cx + wob * 30)
        head = mix(head, cap, np.maximum(mous * (cx > 60), cap2) * smooth(164, 150, cx))
        c = mix(c, head, smooth(-.18, .05, hx + wob * .2))
        ex, ea, er = sp["eye"]; d = np.hypot((x - ex), (np.abs(ph) - math.radians(ea)) * .021) / er
        fw = (x - ex) / er / np.maximum(d, .2); d = d + .10 * (noise(np.stack([np.arctan2(np.abs(ph) - math.radians(ea), (x - ex) * 45) * 3, 0 * x], -1), 5) - .5) - .07 * fw
        c = mix(c, c * .55, smooth(1.5, 1.05, d)); c = mix(c, (.64, .54, .28), smooth(1.00, .95, d)); c = mix(c, (.13, .11, .09), smooth(.90, .84, d))
        gp = smooth(3.4, 1.8, np.abs(cx - 103)) * smooth(ex + .0085, ex + .0115, x + wob * .003); c = mix(c, (.78, .63, .28), gp * .85)      # narrow bare ring round a dark eye
    elif n == "gull":
        grey = mix((.49, .505, .53), (.55, .565, .59), R)
        white = mix((.86, .86, .85), (.92, .92, .91), R)
        c = mix(grey, white, smooth(.40, .47, under + wob * .05))
        c = mix(c, white, smooth(.055, .085, x + wob * .02)); c = mix(c, white, smooth(-.10, -.13, x))
        ex, ea, er = sp["eye"]; d = np.hypot((x - ex), (np.abs(ph) - math.radians(ea)) * .026) / er
        c = mix(c, (.84, .36, .13), smooth(.99, .92, d))
    elif n == "crow":
        grey = mix((.46, .45, .44), (.55, .54, .525), R); grey = mix(grey, (.40, .39, .38), smooth(.10, .0, E) * .35)
        blk = mix((.13, .132, .145), (.19, .195, .215), R * .6 + T * .4)
        bib = smooth(.052, .070, x + wob * .03 + (under - .5) * .030)
        c = mix(grey, blk, bib); c = mix(c, blk, smooth(-.105, -.12, x + wob * .02) * smooth(.62, .5, under))
    else:
        c = mix((.27, .20, .145), (.42, .32, .225), R * .75 + smooth(.8, 1, T) * .25)
        c = mix(c, (.33, .25, .185), smooth(.45, .75, under) * .6)
        gold = mix((.50, .375, .23), (.68, .53, .33), R * .6 + T * .4)
        c = mix(c, gold, smooth(-.30, .15, hx + wob * .3) * smooth(1.0, .62, hx) * smooth(.80, .52, under + wob * .1) * .95)
        c = mix(c, (.45, .32, .19), smooth(-.16, -.22, x) * .5)
        ex, ea, er = sp["eye"]; cx = np.degrees(np.abs(ph)); d = np.hypot((x - ex), (np.abs(ph) - math.radians(ea)) * .034) / er
        c = mix(c, c * .5, smooth(1.5, 1.0, d)); c = mix(c, (.50, .44, .33), smooth(.0, .012, x - ex - .004) * smooth(26, 14, np.abs(cx - 78)) * .55)      # bare lores
        gp = smooth(5.6, 3.2, np.abs(cx - 103 + wob * 5)) * smooth(ex - .006, ex + .003, x); c = mix(c, (.78, .61, .24), gp * .9); c = mix(c, (.25, .16, .08), smooth(1.1, .3, np.abs(cx - 103)) * smooth(ex - .004, ex + .004, x) * .8)
    return c * (1 - .16 * smooth(.09, .0, E))[..., None]


def paint_feather(sp, kind, i, top, T, X):
    """T 0 quill .. 1 tip, X -1 inner vane .. 1 leading vane"""
    n = sp["name"]; q = np.stack([X * 1.5 + i * 7.1, T * 5], -1); w = fbm(q, 3, 5 + i) - .5
    o = np.ones(T.shape + (3,)); edge = smooth(.80, 1.0, np.abs(X)); tip = smooth(.93, .99, T)
    if n == "falcon":
        base = mix((.28, .295, .32), (.37, .39, .42), .5 + w)
        if kind in "PST":
            nb = 14 if kind == "P" else 11 if kind == "S" else 11
            bar = smooth(-.15, .45, np.sin((T * nb + X * X * .35 + w * .5) * 2 * np.pi))
            if top:
                c = mix(base, (.185, .195, .215), bar * .75 * smooth(.95, .8, T)); c = c * (.80 if kind == "P" else 1.0) * (1 - .25 * smooth(.6, 1, T) * (kind == "P"))[..., None]
                c = mix(c, (.68, .66, .62), tip * .9 + edge * .10)
            else:
                c = mix((.81, .80, .775), (.43, .425, .43), bar * smooth(1.02, .4, X) * .85)
                c = mix(c, (.24, .24, .26), smooth(.80, .97, T) * .8 * (kind != "T")); c = mix(c, (.40, .40, .41), smooth(.45, .75, X) * .75 * (kind == "P"))
                c = mix(c, (.80, .78, .73), tip * .7)
        elif top: c = mix(base * .95, (.17, .19, .23), smooth(-.1, .5, np.sin(T * 5 * 2 * np.pi)) * .6); c = mix(c, (.52, .55, .58), smooth(.86, .98, T) * .7)
        else: c = mix((.90, .87, .81), (.42, .41, .41), smooth(-.1, .6, np.sin((T * 6 + X * X * .3) * 2 * np.pi)) * .7)
    elif n == "gull":
        g = mix((.485, .50, .525), (.545, .56, .585), .5 + w); wh = o * A((.90, .90, .89))
        if kind == "P":
            c = g if top else mix(wh * .93, (.80, .82, .85), .5 + w)
            k = {5: .80, 6: .64, 7: .50, 8: .40, 9: .30}.get(i, 2.0)
            c = mix(c, (.14, .14, .145) if top else (.21, .21, .215), smooth(k - .02, k + .03, T + .10 * X * (i > 6)))
            if i >= 8: c = mix(c, wh, smooth(.105, .085, np.abs(T - (.82 if i == 9 else .80))) * smooth(1.2, .9, np.abs(X)))
            c = mix(c, wh, smooth(.955, .97, T) if i < 9 else 0 * T)
            if i < 5: c = mix(c, wh, smooth(.84, .88, T))
        elif kind == "S": c = mix(g if top else wh * .94, wh, smooth(.80, .84, T))
        elif kind == "T": c = wh * (.97 + .06 * w)[..., None]
        elif kind == "C" and top: c = mix(g, (.60, .615, .64), smooth(.9, 1, T) * .5)
        else: c = wh * (.97 + .05 * w)[..., None]
    elif n == "crow":
        c = mix((.13, .132, .145), (.19, .195, .215), .5 + w + .25 * (X > 0))
        if not top: c = mix((.27, .27, .275), (.37, .37, .375), .5 + w); c = mix(c, (.20, .20, .205), smooth(.55, .9, T) * .6 * (kind in 'PS'))
        c = mix(c, (.26, .255, .25), (tip * .6 + edge * .2))
    else:
        dark = mix((.21, .165, .13), (.30, .24, .185), .5 + w)
        if kind in "PST":
            nb = {"P": 9, "S": 8, "T": 7}[kind]
            v = smooth(.0, .6, np.sin((T ** .9 * nb + w * 1.4 + X * .3) * 2 * np.pi))
            grey = mix((.40, .35, .29), (.50, .45, .38), .5 + w) if top else mix((.60, .54, .46), (.70, .64, .55), .5 + w)
            c = mix(grey if not top else mix(dark, grey, .35 * o[..., 0]), dark, v * .75)
            c = mix(c, (.17, .145, .125) if top else (.25, .215, .185), smooth(.42, .62, T) if kind == "P" else smooth(.70, .82, T))
            if top: c = mix(c, (.20, .155, .12), .45 * o[..., 0])
        elif top:
            c = mix((.27, .205, .145), (.39, .30, .21), .5 + w); c = mix(c, (.50, .375, .24), smooth(.72, 1, T) * (.75 if i == 32 else .4) + edge * .2)
        else: c = mix((.41, .315, .23), (.56, .43, .31), .5 + w); c = mix(c, (.42, .30, .19), smooth(.85, 1, T) * .5)
    # shaft
    s = smooth(.055, .025, np.abs(X - .0)) * smooth(1.0, .85, T)
    shaft = {"falcon": (.12, .11, .11), "gull": (.75, .74, .70), "crow": (.04, .04, .05), "eagle": (.10, .07, .05)}[n] if top else {"falcon": (.86, .82, .74), "gull": (.86, .85, .82), "crow": (.17, .16, .16), "eagle": (.55, .47, .37)}[n]
    c = mix(c, shaft, s * .8)
    fine = noise(np.stack([(T * 150 - np.abs(X) * 22), X * 3], -1), 3) - .5                # barbs
    # contact shade where vanes overlap, and the darker double layer seen against the light
    k = .26 if n == "gull" else .20
    sh = k * smooth(.15, 1.0, X) + .10 * smooth(.50, .25, T) if not top else k * smooth(-.35, -1.0, X) + .12 * smooth(.45, .2, T)
    if kind == "C": sh = sh * .6 + .10 * smooth(.45, .1, T)
    return c * (1 + .10 * fine)[..., None] * (1 - sh)[..., None]


def atlas(sp, body):
    alb = np.full((AT, AT, 3), .5); hn = np.full((AT, AT, 3), (.5, .5, 1.0)); ro = np.full((AT, AT), .7)
    rf, rb = {1: (.74, .84), 2: (.40, .62)}.get(SP.index(sp), (.62, .82))
    # flight feathers and coverts
    T, X = np.meshgrid((np.arange(512) + .5) / 512, (np.arange(CELL) + .5) / CELL * 2 - 1, indexing="ij")
    splits = np.random.RandomState(4)
    for i in range(36):
        kind = "P" if i < 10 else "S" if i < 24 or i == 34 else "T" if i < 30 else "C"
        for top in (0, 1):
            y0 = 512 * top; x0 = i * CELL
            alb[y0:y0 + 512, x0:x0 + CELL] = paint_feather(sp, kind, i, bool(top), T, X)
            barb = noise(np.stack([(T * 110 - np.abs(X) * 16), X * 2.0 + i], -1), 7)
            h = .00006 * barb + .00035 * smooth(.09, .0, np.abs(X)) - .0005 * X * X
            for _ in range(5):                                                            # small gaps in the vane
                t0 = splits.uniform(.3, .95); sg = splits.choice([-1, 1]); h = h - .00022 * smooth(.012, 0, np.abs(T - t0 + (1 - np.abs(X)) * .10)) * (X * sg > .25)
            ro[y0:y0 + 512, x0:x0 + CELL] = rf + .16 * (barb - .5) + .10 * smooth(.6, 1, np.abs(X)) + (0 if top else .08) - .18 * smooth(.07, .02, np.abs(X))
            hn[y0:y0 + 512, x0:x0 + CELL] = normal_from_height(h, .034 / CELL, sp["C"] * 1.3 / 512, .9)
    # body
    W, H = 1408, 1024
    V, U = np.meshgrid((np.arange(H) + .5) / H, (np.arange(W) + .5) / W, indexing="ij")
    ph = (U * 2 - 1) * np.pi; x = body.x_of(1 - V); P = body.pos(x, ph)
    nu, sl = sp["shing"]
    row = 1.0 - V[:, :1]; rl = sl * (.55 + .45 * smooth(sp["neck"] + .02, sp["neck"] - .06, x[:, :1]))
    Vr = np.cumsum((np.abs(np.gradient(x[:, :1], axis=0)) / rl)[::-1], 0)[::-1] + 0 * U
    fold = np.abs(ph) / np.pi
    h, R, Tt, E = shingles(U * nu, Vr, 1)
    hm = smooth(sp["neck"] - .02, sp["neck"] + .03, x + .02 * (fbm(P * 60, 2, 4) - .5))                     # small feathers on the head and neck
    eg = sp["name"] == "eagle"; h2, R2, T2, E2 = shingles(U * nu * (2.0 if eg else 3.3), Vr * (.62 if eg else 1.7), 2, eg)
    if eg: h2 = h2 * 2.2
    h = h * (1 - hm) + h2 * .5 * hm; R = R * (1 - hm) + R2 * hm; Tt = Tt * (1 - hm) + T2 * hm; E = np.where(hm > .5, E2 * .7 if eg else .06 + E2, E)
    cx = (U * nu - np.where(np.floor(Vr) % 2 == 0, 0, .5)); cx = cx - np.round(cx)
    alb[1024:, :W] = paint_body(sp, P, ph, R, Tt, E, cx * 2) * (.93 + .14 * noise(np.stack([U * 520, Vr * 6], -1), 2))[..., None]
    st = noise(np.stack([U * 430, Vr * 5], -1), 8) * (1 - hm) + (.6 * noise(np.stack([U * 300 + 3 * fbm(P * 160, 2, 6), Vr * 5], -1), 8) + .4 * noise(np.stack([U * 620, Vr * 9], -1), 9)) * hm
    h = h * .055 * rl * (1 - .55 * hm) + (.00016 - .00005 * hm) * st
    alb[1024:, :W] *= (1 + .24 * hm * (st - .5))[..., None]
    su = 2 * np.pi * .9 * np.maximum(curve(body.rx, body.rw, x[:, :1]), .35 * max(sp["bw"])) / W; sv = np.maximum(np.abs(np.gradient(x[:, :1], axis=0)), .3 * body.L / H)
    ro[1024:, :W] = rb + .10 * hm * (1.3 - rb) + .16 * hm * (st - .5) + .12 * (R - .5) + .10 * smooth(.09, 0, E) + .10 * (noise(np.stack([U * 420, Vr * 5], -1), 8) - .5)
    hn[1024:, :W] = normal_from_height(h, su, sv, 1.0)
    # arm surface: u around the profile (0 top trailing edge, .5 leading edge, 1 bottom trailing edge), v along the span
    N = 640
    V, U = np.meshgrid((np.arange(N) + .5) / N, (np.arange(N) + .5) / N, indexing="ij")
    ch = np.abs(U * 2 - 1); d = 1 - ch                                                      # 1 at the trailing edge
    h, R, Tt, E = shingles(V * 34, ch * (9 if sp["C"] < .3 else 10), 5)
    Xc = 0 * U
    top = paint_feather(sp, "C", 32, True, .15 + .8 * Tt, Xc + .3); bot = paint_feather(sp, "C", 30, False, .15 + .8 * Tt, Xc + .3)
    if sp["name"] == "falcon": top = mix((.29, .30, .315), (.42, .435, .452), R * .6 + smooth(.7, 1, Tt) * .5); bot = mix((.91, .88, .82), (.42, .41, .41), smooth(.2, .08, np.abs(Tt - .7)) * .65)
    if sp["name"] == "eagle": top = mix(top, (.47, .345, .21), smooth(.55, .95, ch) * smooth(.75, .4, V) * .55 * (.5 + R))
    c = np.where((U < .5)[..., None], top, bot); c = c * (.88 + .24 * R)[..., None] * (1 - .20 * smooth(.09, 0, E))[..., None]
    alb[1408:, 1408:] = c
    ro[1408:, 1408:] = rb - .06 + .14 * (R - .5) + .10 * smooth(.09, 0, E)
    hn[1408:, 1408:] = normal_from_height(h * .0011 * sp["C"] / .15, sp["C"] * .9 / N, sp["span"] * .3 / N, 1.0)
    # beak: v root .. tip, u around; legs; eye
    V, U = np.meshgrid((np.arange(256) + .5) / 256, (np.arange(256) + .5) / 256, indexing="ij"); b = sp["beak"]; low = U > .5; Ub = (U * 2) % 1.0                # left half: upper mandible, right half: lower
    c = mix(b["col"], b["tip"], smooth(.42, .92, V)) if sp["raptor"] else mix(b["col"], b["tip"], smooth(.45, .9, V)); gr = smooth(.03, .01, np.abs(np.abs(Ub - .5) - .22)) * ~low
    c = mix(c, A(b["col"]) * .45, gr * .7)
    if b["cere"]: c = mix(c, b["cere"], smooth(.015, -.015, V - np.where(low, .26, .40 + .05 * np.cos(Ub * 2 * np.pi))))
    if b["cere"]:
        c = mix(c, A(b["cere"]) * .72, (fbm(np.stack([U * 30, V * 16], -1), 7, 3) - .35) * 1.3 * smooth(.42, .36, V)); edge = smooth(.02, -.03, V - .07 - .13 * (noise(np.stack([U * 70, V * 3], -1), 9) - .3))
        face = A((.20, .205, .22) if sp["name"] == "falcon" else (.45, .34, .20)); pale = A((.84, .83, .80) if sp["name"] == "falcon" else (.42, .32, .20)); c = mix(c, np.where(low[..., None], pale, face), edge)
    if sp["name"] == "gull": c = mix(c, (.78, .12, .06), smooth(.13, .09, np.hypot((np.abs(Ub - .5) - .15) * .8, V - .80)) * low)
    c = mix(c, (.03, .03, .03), smooth(.035, .02, np.hypot((np.abs(Ub - .5) - .30) * .9, (V - .40) * .42)) * ~low * (not sp["raptor"]))      # nostril
    alb[1024:1280, 1408:1664] = c * (.94 + .12 * fbm(np.stack([U * 14, V * 5], -1), 3))[..., None]
    c = mix(A(sp["leg"]) * .75, sp["leg"], noise(np.stack([U * 7, V * 26], -1), 4)); c = mix(c, (.05, .05, .055), smooth(.86, .9, V))
    alb[1024:1280, 1664:1856] = c[:, :192]
    ro[1024:1280, 1408:1664] = .26 + .22 * fbm(np.stack([np.arange(256)[None] * .06 + 0 * V, np.arange(256)[:, None] * .03 + 0 * V], -1), 4)
    if b["cere"]: ro[1024:1280, 1408:1664] += .26 * smooth(.42, .36, V)
    ro[1024:1280, 1664:1856] = .42 + .2 * noise(np.stack([U * 7, V * 26], -1), 4)[:, :192]
    hn[1024:1280, 1664:1856] = normal_from_height(.0003 * noise(np.stack([U * 7, V * 26], -1), 4), .0002, .0002)[:, :192]
    V, U = np.meshgrid((np.arange(192) + .5) / 96 - 1, (np.arange(192) + .5) / 96 - 1, indexing="ij"); r = np.hypot(U, V); an = np.arctan2(V, U)
    ir = A(sp["iris"]); c = mix(ir * 1.15, ir * .55, smooth(.40, .74, r) + (noise(np.stack([an * 9, r * 3], -1), 1) - .5) * .5)
    pu = .40 if sp["name"] in ("gull", "eagle") else .5
    c = mix(c, (.012, .012, .014), smooth(pu + .03, pu, r)); c = mix(c, (.03, .025, .02), smooth(.72, .80, r))
    alb[1024:1216, 1856:2048] = c; ro[1024:1216, 1856:2048] = .04
    return alb, hn, np.stack([np.ones_like(ro), np.clip(ro, .03, 1), np.zeros_like(ro)], -1)


def uvrect(x0, y0, w, h, u, v):
    return ((x0 + u * w) / AT, (y0 + v * h) / AT)


# ---------------------------------------------------------------- geometry
def feather(M, base, th, L, W, col, wfn, lead=.4, roll=.16, pitch=-.05, droop=.05, sweep=.03, point=.7, finger=0.0, seg=8, nc=4, two=True, thick=.0004, square=False):
    """One feather of the left wing. th: degrees from straight back towards outside; wfn(t) -> weights"""
    a = math.radians(th); d = A([-math.cos(a), math.sin(a), 0]); l = A([math.sin(a), math.cos(a), 0]); up = A([0, 0, 1.0])
    ts = np.concatenate([np.linspace(0, .62, seg // 2 + 1)[:-1], 1 - (1 - np.linspace(0, 1, seg - seg // 2 + 1)) ** 1.6 * .38])
    xs = np.linspace(-1, 1, nc + 1)
    for top in ((1, 0) if two else (1,)):
        P = []; Wt = []; UV = []
        for t in ts:
            t2 = min(t, .995)
            w = .32 + .68 * float(smooth(0, .28, t))
            wl = lead; wi = 1 - lead
            if finger > 0:                     # emargination: outer part narrows on both vanes
                k = 1 - finger * float(smooth(.38, .56, t)); wl *= 1 - .45 * (1 - k); wi *= k
            if t2 > point:
                s = (t2 - point) / (1 - point); e = (max(1 - s ** 2.2, 0)) ** (.62 if not square else .4); wl *= e; wi *= e
            c = A(base) + d * L * t - l * sweep * L * t * t + up * (L * (pitch * t - droop * t * t))
            row = []; wr = []; ur = []
            for x in xs:
                off = x * (wl if x > 0 else wi) * w * W * 1.0
                z = roll * off - .10 * abs(off) * abs(x) - (0 if top else thick * (1 - abs(x) ** 3) * (1 - t * .6))
                row.append(c + l * off + up * z); wr.append(wfn(t)); ur.append(uvrect(col * CELL + 1.5, 512 * top + 2, CELL - 3, 508, (x + 1) / 2, t))
            P.append(row); Wt.append(wr); UV.append(ur)
        M.grid(P, Wt, UV, 0, flip=bool(top))


def mirror(M, D):
    """append D and its mirror image to M"""
    for sgn in (1, -1):
        o = len(M.v)
        for p, w in zip(D.v, D.w):
            M.v.append((p[0], p[1] * sgn, p[2])); M.w.append({(b[:-2] + ("_L" if sgn > 0 else "_R")) if b[-2:] == "_L" else b: x for b, x in w.items()})
        for f, uv, m in zip(D.f, D.uv, D.m):
            f = tuple(i + o for i in f)
            M.f.append(f if sgn > 0 else f[::-1]); M.uv.append(uv if sgn > 0 else uv[::-1]); M.m.append(m)


def lerp(a, b, t): return A(a) + (A(b) - A(a)) * t


def wmix(*kv):
    d = {}
    for b, w in kv:
        if w > 1e-3: d[b] = d.get(b, 0) + w
    return d


def tube(M, pts, rad, wfn, rect, mat, n=8, flat=1.0, v0=0.0, v1=1.0, caps=True):
    pts = [A(p) for p in pts]; P = []; W = []; UV = []; up = A([0, 0, 1.0])
    for i, p in enumerate(pts):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]; d = d / np.linalg.norm(d)
        s = np.cross(d, up if abs(d[2]) < .9 else A([1.0, 0, 0])); s /= np.linalg.norm(s); u = np.cross(s, d)
        t = i / (len(pts) - 1); r = rad[i]
        P.append([p + (s * math.cos(a) + u * math.sin(a) * flat) * r for a in np.linspace(0, 2 * np.pi, n, endpoint=False)])
        W.append([wfn(t)] * n); UV.append([uvrect(*rect, j / n, v0 + (v1 - v0) * t) for j in range(n + 1)])
    ids = M.grid(P, W, UV, mat, close=True, flip=False)
    if caps:
        M.fan(ids[-1], pts[-1] + (pts[-1] - pts[-2]) * .3, wfn(1), UV[-1], UV[-1][0], mat, flip=True)
        M.fan(ids[0], pts[0], wfn(0), UV[0], UV[0][0], mat, flip=False)


def build(vi):
    reset(); sp = SP[vi]; body = Body(sp); C = sp["C"]; rs = np.random.RandomState(vi + 3)
    S, E, W, H = [A(sp[k]) for k in ("shoulder", "elbow", "wrist", "hand")]
    M = Mesh(); D = Mesh()
    # ---- body
    ns, nr = 50, 36
    hp = np.radians(curve([0, .15, .68, 1], [0, 38, 94, 180], np.linspace(0, 1, nr // 2 + 1))); ph = np.concatenate([-hp[::-1], hp[1:]])      # columns gather at the eyes
    xs = body.x_of(np.linspace(0, 1, ns)); nk = sp["neck"]; hl = sp["bx"][0] - nk

    def bw(x):
        a = float(smooth(nk - .28 * hl, nk + .10 * hl, x)); b = float(smooth(nk + .02 * hl, nk + .42 * hl, x)); c = float(smooth(nk + .30 * hl, nk + .60 * hl, x))
        t = float(smooth(sp["tail"][0] + .10 * body.L, sp["tail"][0] - .06 * body.L, x))
        return wmix(("body", (1 - a) * (1 - t)), ("tail", t), ("neck", a * (1 - b)), ("neck2", b * (1 - c)), ("head", c))
    P = [[body.pos(x, p) for p in ph[:-1]] for x in xs]
    UV = [[uvrect(0, 1024, 1408, 1024, .001 + .998 * (ph[j] / (2 * np.pi) + .5), 1 - i / (ns - 1)) for j in range(nr + 1)] for i in range(ns)]
    ids = M.grid(P, [[bw(x)] * nr for x in xs], UV, 1, close=True, flip=True)
    M.fan(ids[-1], np.mean(P[-1], 0) - A([.01 * body.L, 0, 0]), bw(xs[-1]), UV[-1], UV[-1][nr // 2], 1, flip=False)
    M.fan(ids[0], np.mean(P[0], 0) + A([.0012, 0, 0]), bw(xs[0]), UV[0], UV[0][nr // 2], 1, flip=True)
    # ---- beak: curved upper mandible over a shorter lower one
    b = sp["beak"]; x0 = sp["bx"][0] - (.10 * b["l"] if sp["raptor"] else 0); z0 = sp["bz"][0]; hd = lambda t: {"head": 1.0}
    rect = (1408, 1024, 256, 256)
    for low in (0, 1):
        n = 11; nn = 14; P = []; UV = []
        if sp["raptor"] and not low:          # culmen and mouth edge drawn in side view, hook and tomial tooth included
            n = 20; nn = 16; tk_ = [0, .25, .5, .75, .9, 1]; hh = b["h"]; L = b["l"] * 1.14; xs_ = x0 - .14 * b["l"]; zm = z0 - .12 * hh; tooth = .075 if vi == 0 else .02
            for i in range(n):
                t = i / (n - 1); f = lambda y: float(curve(tk_, y, t)); ce = (1 + .05 * float(smooth(.46, .36, t))) * (.80 + .20 * float(smooth(0, .16, t)))
                top = A([xs_ + L * f([0, .30, .60, .86, .97, .995]), 0, zm + hh * f([.58, .61, .54, .29, .01, -.33]) * ce])
                bot = A([xs_ + L * f([0, .27, .53, .75, .89, .985]), 0, zm + hh * (f([0, 0, -.02, -.07, -.17, -.36]) - tooth * math.exp(-((t - .655) / .045) ** 2) + tooth * .7 * math.exp(-((t - .765) / .04) ** 2))])
                mid = lerp(bot, top, .36); w = b["w"] * f([1, .98, .82, .52, .28, .05]) * ce; row = []
                for j in range(nn):
                    a = 2 * np.pi * j / nn; c = math.cos(a); s_ = math.sin(a)
                    row.append(mid + ((top - mid) * abs(c) ** 1.15 if c > 0 else (bot - mid) * abs(c) ** .8) + A([0, math.copysign(abs(s_) ** .85, s_) * w * (1 if c > 0 else 1 - .12 * c * c), 0]))
                P.append(row); UV.append([uvrect(*rect, .004 + .492 * j / nn, .02 + .96 * t) for j in range(nn + 1)])
            ids = M.grid(P, [[{"head": 1.0}] * nn] * n, UV, 2, close=True, flip=False)
            M.fan(ids[-1], np.mean(P[-1], 0) + A([0, 0, -.0003]), {"head": 1.0}, UV[-1], UV[-1][0], 2, flip=True)
            # nostril in the cere: raised rim, dark hole, and the falcon's tubercle
            i, j = 5, 3; q = P[i][j]; e1 = P[i + 1][j] - P[i - 1][j]; e1 /= np.linalg.norm(e1); e2 = P[i][j - 1] - P[i][j + 1]; nn_ = np.cross(e1, e2); nn_ /= np.linalg.norm(nn_); nn_ *= np.sign(nn_[1]); e2 = np.cross(nn_, e1)
            rn = (.0012, .0012) if vi == 0 else (.0017, .0032); ye = uvrect(*rect, .12, .12); dk = uvrect(1856, 1024, 192, 192, .5, .5); hw_ = [{"head": 1.0}] * 12
            if vi == 3: e1, e2 = e1 * .87 + e2 * .5, e2 * .87 - e1 * .5
            ring = lambda k, up: [q + nn_ * up * rn[0] + (e1 * math.cos(g) * rn[0] + e2 * math.sin(g) * rn[1]) * k for g in np.linspace(0, 2 * np.pi, 12, endpoint=False)]
            rg = [ring(.02, .12), ring(.80, .12), ring(.95, .34), ring(1.15, .30), ring(1.5, -.25)]
            g0 = D.grid(rg[:2], [hw_] * 2, [[dk] * 13] * 2, 2, close=True, flip=False); D.grid(rg[1:], [hw_] * 4, [[dk] * 13] + [[ye] * 13] * 3, 2, close=True, flip=False)
            if vi == 0: D.grid([ring(.05, .42), ring(.24, .34), ring(.32, .10)], [hw_] * 3, [[ye] * 13] * 3, 2, close=True, flip=False)
            continue
        for i in range(n):
            t = i / (n - 1); ln = b["l"] * (1.0 if not low else .80)
            hk = b["hook"] * t ** 3.2 if not low else -b["hook"] * .10 * math.sin(t * np.pi)
            arch = b["h"] * .10 * math.sin(t * np.pi * .8) if not low else 0
            w = b["w"] * (1 - .55 * t) * (1 - t ** 5) ** .7 + .0003; hh = b["h"] * (.62 if not low else .40) * (1 - .30 * t - .25 * t * t) * (1 - t ** 6) ** .6 + .0003
            cx = x0 - .22 * b["l"] + (ln + .22 * b["l"]) * (t - (.10 * t ** 4 * (b["hook"] / b["l"]) if not low else 0)); cz = z0 + (.02 if not low else -.18) * b["h"] - hk + arch
            row = []
            for j in range(nn):
                a = 2 * np.pi * j / nn; c = math.cos(a); s = math.sin(a)
                zz = (c if c > 0 else c * .42) * hh if not low else (c * hh if c < 0 else c * hh * .25)
                row.append(A([cx - .30 * b["l"] * abs(s) ** 2 * (1 - t) * (.5 if low else 1), s * w * (1 if not low else .86), cz + zz]))
            P.append(row); UV.append([uvrect(*rect, .5 * low + .004 + .492 * j / nn, .02 + .96 * t) for j in range(nn + 1)])
        ids = M.grid(P, [[{"head": 1.0}] * nn] * n, UV, 2, close=True, flip=False)
        M.fan(ids[-1], np.mean(P[-1], 0) + A([.0004, 0, 0]), {"head": 1.0}, UV[-1], UV[-1][0], 2, flip=True)
    # ---- eyes
    ex, ea, er = sp["eye"]; pa = math.radians(ea); pe = body.pos(A(ex), A(pa)); q = body.pos(A(ex + .002), A(pa)) - pe; r_ = body.pos(A(ex), A(pa + .05)) - pe
    nrm = np.cross(q, r_); nrm /= np.linalg.norm(nrm); nrm *= np.sign(nrm[1]); nrm = nrm * .9 + A([.18, .25, 0]); nrm /= np.linalg.norm(nrm)
    t1 = np.cross(nrm, A([0, 0, 1.0])); t1 /= np.linalg.norm(t1); t2 = np.cross(t1, nrm); ce = pe - nrm * er * (.56 if sp["raptor"] else .50)
    P = []; UV = []; N1 = 7; N2 = 16
    for i in range(N1):
        a = (i + .15) / N1 * math.radians(88)
        P.append([ce + (nrm * math.cos(a) + (t1 * math.cos(k) + t2 * math.sin(k)) * math.sin(a)) * er for k in np.linspace(0, 2 * np.pi, N2, endpoint=False)])
        UV.append([uvrect(1856, 1024, 192, 192, .5 + .49 * math.sin(a) * math.cos(k), .5 + .49 * math.sin(a) * math.sin(k)) for k in np.linspace(0, 2 * np.pi, N2 + 1)])
    ids = D.grid(P, [[{"head": 1.0}] * N2] * N1, UV, 3, close=True, flip=True)
    D.fan(ids[0], ce + nrm * er, {"head": 1.0}, UV[0], uvrect(1856, 1024, 192, 192, .5, .5), 3, flip=False)
    # ---- loose feathers on nape and throat, coloured by the plumage they lie on
    gl = {0: .0095, 1: .011, 2: .0125, 3: .027}[vi]; uvb = lambda x, p: uvrect(0, 1024, 1408, 1024, .001 + .998 * (p / (2 * np.pi) + .5), 1 - float(np.interp(-x, -xt, tt)))
    tt = np.linspace(0, 1, 400); xt = body.x_of(tt)
    for i in range(36):
        nape = i < 22; x = nk + hl * (rs.uniform(-.25, .42) if nape else rs.uniform(-.35, .35)); p = math.radians(rs.uniform(4, 74) if nape else rs.uniform(128, 176)); ln = gl * rs.uniform(.7, 1.15); wd = ln * (.15 if vi == 3 else .24); lf = ln * rs.uniform(.07, .17)
        hr = max(float(curve(body.rx, body.rw, x)), .01); P = []; UV = []; sk_ = rs.uniform(-.25, .25) * ln / hr
        for t, k in ((0, .6), (.5, 1), (1, .05)):
            xx = x - ln * t; pp = p + sk_ * t * .4; c0 = body.pos(A(xx), A(pp)); d1 = body.pos(A(xx), A(pp + .05)) - c0; d2 = body.pos(A(xx - .002), A(pp)) - c0; no = np.cross(d2, d1); no /= np.linalg.norm(no); no = no if no @ A([0, math.sin(pp), math.cos(pp)]) > 0 else -no
            lat = d1 / np.linalg.norm(d1); P.append([c0 + lat * wd * k * s_ + no * (lf * t * t + (.00025 if s_ == 0 else -.0002) + .0002 * t) for s_ in (-1, 0, 1)]); UV.append([uvb(x - ln * t * .8, min(max(pp + s_ * k * wd / hr * .6, 0), 3.14)) for s_ in (-1, 0, 1)])
        D.grid(P, [[bw(x - ln * .3)] * 3] * 3, UV, 1, flip=True)
    if sp["raptor"]:                      # the bony brow: a feathered lip over the eye that shades its top
        P = []; UV = []; us = np.linspace(-1, 1, 11)
        for up, out in ((1.75, -.10), (1.25, .30), (.80, .40), (.62, .28), (.85, -.30)):
            row = []; uvr = []
            for u in us:
                e_ = 1 - u * u * .85; xx = ex + er * (.25 + 1.75 * u); dr = -.30 * u - .30 * u * u; base = body.pos(A(xx), A(pa - (up + dr) * er / float(curve(body.rx, body.rw, ex))))
                row.append(base + nrm * er * (out * e_ - .06 * (1 - e_))); uvr.append(uvb(xx, pa - (max(up, 1.5) + dr * .5 + .5) * er / float(curve(body.rx, body.rw, ex))))
            P.append(row); UV.append(uvr)
        D.grid(P, [[{"head": 1.0}] * 11] * 5, UV, 1, flip=True)
    # ---- legs, tucked under the tail
    lr = sp["legr"]; hx = -.35 * abs(sp["bx"][-1]); hy = max(sp["bw"]) * .42; zb = float(body.pos(A(hx), A(np.pi))[2]); hip = A([hx, hy, zb + lr * 3.6])
    k = lr / .0046; ank = hip + A([-.052 * k, -.002 * k, .000 * k]); lw = lambda t: {"leg_L": 1.0}
    lrect = (1666, 1026, 188, 252)
    th = [hip + A([.020 * k, -.003 * k, .008 * k]), hip, hip + A([-.016 * k, 0, -.001 * k]), hip + A([-.030 * k, 0, 0])]
    tube(D, th, [lr * 2.6, lr * 2.9, lr * 2.2, lr * 1.2], lw, (150, 1024 * (2 - float(np.interp(-hx, -xt, tt))) - 30, 90, 60), 1, n=10)      # thighs wear the belly plumage beside them
    tube(D, [hip + A([-.012 * k, 0, 0]), lerp(hip, ank, .5), ank], [lr * 1.0, lr * .85, lr * 1.05], lw, lrect, 2, v1=.5)
    for i, (an, ln) in enumerate([(-24, .030), (0, .036), (24, .030), (178, .014)]):
        a = math.radians(an); dr = A([-math.cos(a), math.sin(a), 0]); q = [ank]
        for j in range(1, 6): t = j / 5; q.append(ank + dr * ln * k * t * .85 + A([0, 0, -1.0]) * ln * k * (-.16 * t + (.50 * t ** 2.5)))
        q.append(q[-1] + dr * -.10 * ln * k + A([0, 0, -1.0]) * ln * k * .24)
        tube(D, q, [lr * .85, lr * .75, lr * .72, lr * .66, lr * .62, lr * .42, lr * .10], lw, lrect, 2, n=6, v0=.5)

    # ---- wing: bones first
    pth = lambda r: sp["pth"][0] + (sp["pth"][1] - sp["pth"][0]) * r ** 1.12
    sth = lambda r: -4 + (sp["pth"][0] - 2 + 4) * r ** 1.3
    fan = [("fan0_L", "forearm_L", E, sth(0)), ("fan1_L", "forearm_L", lerp(E, W, .5), sth(.5)), ("fan2_L", "hand_L", W, sth(1) + 1), ("fan3_L", "hand_L", lerp(W, H, .5), pth(.5)), ("fan4_L", "hand_L", H, pth(1))]
    dirv = lambda t: A([-math.cos(math.radians(t)), math.sin(math.radians(t)), 0.0])

    def fw_s(r):
        r = min(max(r, 0), 1)
        return wmix(("fan0_L", 1 - 2 * r), ("fan1_L", 2 * r)) if r < .5 else wmix(("fan1_L", 2 - 2 * r), ("fan2_L", 2 * r - 1))

    def fw_p(r, t=0.0, bend=True):
        r = min(max(r, 0), 1); k = float(smooth(.30, .75, t)) if bend else 0
        w = [("fan2_L", 1 - 2 * r), ("fan3_L", 2 * r)] if r < .5 else [("fan3_L", 2 - 2 * r), ("fan4_L", 2 * r - 1)]
        o = []
        for b_, x in w:
            t_ = {"fan3_L": "tip3_L", "fan4_L": "tip4_L"}.get(b_)
            o += [(b_, x * (1 - k)), (t_, x * k)] if t_ else [(b_, x)]
        return wmix(*o)
    # ---- flight feathers
    pl = sp["plen"]; root = lambda p, back: p + A([-back * C, 0, 0]); jit = lambda s: rs.uniform(-s, s)
    for i in range(10):
        r = i / 9; f = sp["finger"] * float(smooth(3, 5.5, i)); fr = lerp(W, H, r * .97)
        feather(D, root(fr, .02) + A([0, 0, -.0004 * i]), pth(r) + jit(.5), pl[i] * (1 + jit(.008)), sp["pw"] * (1.0 + .12 * (i < 6)) * (1.12 if f else 1), i, lambda t, r=r: fw_p(r, t),
                lead=.42 - .18 * r, point=sp["point"] + .10 * (1 - r) * (sp["point"] < .7), finger=f, sweep=.035 + .03 * r, seg=9, pitch=-.04, droop=.02)
    n = sp["ns"]
    for i in range(n):
        r = 1 - (i + .6) / n; ln = sp["slen"][0] + (sp["slen"][1] - sp["slen"][0]) * r + (pl[0] - sp["slen"][1]) * .5 * float(smooth(.7, 1, r))
        feather(D, root(lerp(E, W, r), .02) + A([0, 0, .0003 * i]), sth(r) + jit(.7), ln * (1 + jit(.01)), sp["sw"] * 1.12, 10 + i, lambda t, r=r: fw_s(r), lead=.44, point=.80, seg=6, pitch=-.06, droop=.05, square=True)
    for i in range(4):                      # tertials close the gap to the body
        r = i / 3; p = lerp(E, S, .18 + r * .72); ln = sp["slen"][0] * (.97 - .20 * r)
        w = wmix(("fan0_L", .8 - .55 * r), ("humerus_L", .2 + .25 * r), ("body", .30 * r))
        feather(D, root(p, .04 - .1 * r) + A([0, 0, .0045 * C / .15 + .0006 * i]), -5 - 3 * r + jit(.8), ln, sp["sw"] * 1.35, COL["tert"], lambda t, w=w: w, lead=.46, point=.72, seg=7, pitch=-.07, droop=.06)
    # ---- coverts
    zt = .030 * C; m = 14
    for up in (1, 0):
        for row, (k, back, zz, cc) in enumerate([(.50, .10, .45, "gcov"), (.31, .06, .85, "mcov")]):
            for i in range(m + 10):
                sec = i < m
                if sec:
                    r = (i + .5 * row) / m; p = lerp(E, W, r * 1.30 - .30) if r > .23 else lerp(S, E, r / .23 * .8 + .2); rr = r * 1.30 - .30; th_ = sth(max(rr, 0)); w = fw_s(rr); ln = sp["slen"][0] * k; wd = sp["sw"] * 1.30
                    if rr < 0: w = wmix(("fan0_L", .5), ("humerus_L", .5)) if rr > -.12 else wmix(("humerus_L", .8), ("body", .2))
                else:
                    r = (i - m + .4 * row) / 9; p = lerp(W, H, min(r, 1)); th_ = pth(min(r, 1)) * (.96 if row == 0 else .86); w = fw_p(min(r, 1), 0, False); ln = pl[i - m] * k * (.86 if row == 0 else .70); wd = sp["pw"] * 1.12
                feather(D, root(p, back * (1 if sec else .5)) + A([0, 0, (zt if up else -zt) * zz + (.0003 if up else -.0003) * (i % 2)]), th_ + jit(1.5), ln * (1 + jit(.04)), wd, COL[cc if sec or row else "pcov"], lambda t, w=w: w,
                        lead=.47, roll=.10 if up else .10, pitch=-.075 if up else -.02, droop=.03, point=.62, seg=4, nc=2, two=False)
                if not up:                  # seen from below: turn the last sheet over, use the underside column
                    c = 4 * 2
                    for q in range(len(D.f) - c, len(D.f)):
                        D.f[q] = D.f[q][::-1]; D.uv[q] = [(a, b_ - 512 / AT) for a, b_ in D.uv[q]][::-1]
    # scapulars over the shoulder joint
    for i in range(6):
        r = i / 5; p = S + A([.10 * C - r * .55 * C, -.10 * C + .02 * C * r, .075 * C - .02 * C * r])
        feather(D, p, 14 - 10 * r, C * (.42 + .22 * r), sp["sw"] * 1.25, COL["scap"], lambda t: {"body": .72, "humerus_L": .28}, lead=.5, roll=-.30, pitch=-.10, droop=.04, point=.55, seg=5, nc=4, two=False)
    # ---- arm: aerofoil-like fleshy front part of the wing
    qs = np.concatenate([np.linspace(0, .60, 15), np.linspace(.60, 1, 10)[1:]]); np_ = 14; P = []; Wt = []; UV = []
    y_ = [S[1] * .05, S[1], (S[1] * .5 + W[1] * .5), W[1] * .93, W[1] * 1.04, H[1], H[1] + (H[1] - W[1]) * .30]
    lx = [S[0] + .06 * C, S[0] + .16 * C, S[0] * .55 + W[0] * .45 + .10 * C, W[0] + .055 * C, W[0] + .058 * C, H[0] + .030 * C, H[0] - .10 * C]
    lz = [S[2] - .035 * C, S[2], (S[2] + W[2]) / 2, W[2], W[2], H[2], H[2] - .003]
    ca = [.52 * C, .56 * C, .50 * C, .40 * C, .37 * C, .17 * C, .05 * C]; tk = [.15, .18, .145, .115, .11, .055, .015]
    ql = [0, .10, .34, .60, .66, .92, 1.0]
    for q in qs:
        y, x, z, c, tt = [float(curve(ql, k, q)) for k in (y_, lx, lz, ca, tk)]; row = []
        for j in range(np_ + 1):
            a = j / np_ * 2 * np.pi; u = (1 + math.cos(a)) / 2                           # trailing edge -> leading edge -> trailing edge
            t = 5 * tt * C / 1.0 * (.2969 * math.sqrt(u) - .126 * u - .3516 * u * u + .2843 * u ** 3 - .1036 * u ** 4)
            sgn = 1 if j < np_ / 2 else -1
            row.append(A([x - c * u, y, z + sgn * t * (1.15 if sgn > 0 else .70) - .05 * c * u * u + .02 * c]))
        P.append(row); UV.append([uvrect(1410, 1410, 636, 636, j / np_, q) for j in range(np_ + 1)])
        e = float(smooth(.18, .46, q)); h_ = float(smooth(.55, .66, q)); b0 = float(smooth(.16, .03, q))
        w = wmix(("body", b0), ("humerus_L", (1 - b0) * (1 - e)), ("forearm_L", (1 - b0) * e * (1 - h_)), ("hand_L", (1 - b0) * h_)); Wt.append([w] * (np_ + 1))
    ids = D.grid(P, Wt, UV, 1, flip=True)
    # alula, the thumb feathers
    for i in range(3): feather(D, W + A([.035 * C - .02 * C * i, .02 * C, .045 * C - .008 * C * i]), 60 - 7 * i, C * (.42 - .08 * i), sp["pw"] * .75, COL["pcov"], lambda t: {"hand_L": 1.0}, lead=.4, point=.6, seg=4, nc=2, two=False, pitch=-.04)
    # ---- tail
    tx, tl, ta, tw = sp["tail"]; tz = sp["bz"][-2]
    for i in range(6):
        r = (i + .5) / 6; wL = r
        rnd = {0: .0, 1: .02, 2: .06, 3: .05}[vi]
        feather(D, A([tx + .02 * body.L, .004 + .010 * r * C / .15, tz + .0010 - .0012 * i]), ta * r, tl * (1 - rnd * r * r), tw, COL["tail"] + i, lambda t, r=r: wmix(("tail", 1 - r), ("tail_L", r)), lead=.46 - .08 * r, point=.86, seg=8, pitch=-.02, droop=.015, sweep=.02, roll=.05, square=True)
    for up in (1, 0):
        for i in range(4):
            r = i / 3.5
            feather(D, A([tx + .06 * body.L, .002 + .010 * r * C / .15, tz + (.006 if up else -.007) * C / .15]), ta * r * .8, tl * .46 * (1 - .15 * r), tw * 1.0, COL["tcov"], lambda t, r=r: wmix(("tail", 1 - r * .8), ("tail_L", r * .8)), lead=.5, point=.6, seg=4, nc=2, two=False, roll=.06, pitch=-.03 if up else .0, droop=.02)
            if not up:
                for q in range(len(D.f) - 8, len(D.f)): D.f[q] = D.f[q][::-1]; D.uv[q] = [(a, b_ - 512 / AT) for a, b_ in D.uv[q]][::-1]
    mirror(M, D)
    # ---- textures
    alb, nr_, orm = atlas(sp, body)
    ia = image("alb", alb); inr = image("nrm", nr_, False); ior = image("orm", orm, False)
    mats = [material("feather", ia, inr, rough_img=ior), material("body", ia, inr, rough_img=ior), material("horn", ia, inr, rough_img=ior), material("eye", ia, None, .30)]
    ob = M.build("bird", mats)
    # ---- skeleton
    hx_ = sp["bx"][0]; bz = lambda x: float(curve(body.rx, body.rz, x))
    bones = [("root", None, (0, 0, 0), (0, 0, .05)), ("body", "root", (0, 0, 0), (nk - .25 * hl, 0, bz(nk))), ("neck", "body", (nk - .20 * hl, 0, bz(nk) - .002), (nk + .18 * hl, 0, bz(nk))),
             ("neck2", "neck", (nk + .18 * hl, 0, bz(nk)), (nk + .42 * hl, 0, bz(nk + .4 * hl))), ("head", "neck2", (nk + .42 * hl, 0, bz(nk + .4 * hl)), (hx_, 0, bz(hx_))),
             ("tail", "body", (tx + .02 * body.L, 0, tz), (tx - tl, 0, tz))]
    left = [("tail_L", "tail", (tx + .02 * body.L, .010 * C / .15, tz), A([tx, 0, tz]) + dirv(ta) * tl), ("leg_L", "body", hip + A([.02 * k * 0 + .015, 0, .004]), ank),
            ("humerus_L", "body", S, E), ("forearm_L", "humerus_L", E, W), ("hand_L", "forearm_L", W, H)]
    left += [(n_, p, h, A(h) + dirv(t) * C * .8) for n_, p, h, t in fan]
    left += [("tip3_L", "fan3_L", fan[3][2] + dirv(fan[3][3]) * pl[5] * .48, fan[3][2] + dirv(fan[3][3]) * pl[5]), ("tip4_L", "fan4_L", fan[4][2] + dirv(fan[4][3]) * pl[8] * .48, fan[4][2] + dirv(fan[4][3]) * pl[8])]
    fl = lambda v: (v[0], -v[1], v[2])
    for n_, p, h, t in left:
        bones.append((n_, p, tuple(h), tuple(t)))
        bones.append((n_[:-2] + "_R", p[:-2] + "_R" if p.endswith("_L") else p, fl(h), fl(t)))
    arm = armature("Skeleton", bones); skin(ob, arm)
    clips(arm, vi, sp, fan)
    ti = [i for i, x in enumerate(ob.data.materials) if x.name == "feather"]
    export("live_bird_%d" % vi)
    return ob, arm


# ---------------------------------------------------------------- poses and clips
FAN0 = [0, 3, 6, 8, 11]                 # directions of the folded fan, degrees from straight back


def wing(P, side, fan, elev=0, fold=0, twist=0, wrist=0, tip=0, spread=0, sweep=0, elbow_el=0):
    """elev, wrist, elbow_el: up is +, degrees; fold 0..1; twist: leading edge down is +; tip: feather bend up; spread: extra fan opening"""
    g = 1 if side == "L" else -1
    rx = lambda a: rot((g, 0, 0), a); ry = lambda a: rot((0, 1, 0), a); rz = lambda a: rot((0, 0, g), a)
    h, e, w = 50 * fold + sweep, 90 * fold, 105 * fold
    F = h - e; Hh = F + w; s = "_" + side
    P["humerus" + s] = rx(elev) @ ry(twist) @ rz(h)
    P["forearm" + s] = rx(elbow_el) @ rz(-e)
    P["hand" + s] = rx(wrist) @ rz(w)
    for i, (n, par, hd, th) in enumerate(fan):
        k = min(1, fold * 1.05); t2 = th + (FAN0[i] - th) * k + spread * i / 4
        P[n[:-2] + s] = rz((th - t2) - (F if i < 2 else Hh))
    for n, i in (("tip3", 3), ("tip4", 4)):
        a = math.radians(fan[i][3]); P[n + s] = rot((math.sin(a) * g, math.cos(a), 0), tip * (1 if i == 4 else .75))


def tail(P, sp, spread=1.0, pitch=0.0, yaw=0.0, twist=0.0):
    P["tail"] = rot((0, 1, 0), pitch) @ rot((0, 0, 1), yaw) @ rot((1, 0, 0), twist)
    d = sp["tail"][2] * (1 - spread)
    P["tail_L"] = rot((0, 0, 1), d); P["tail_R"] = rot((0, 0, -1), d)


def head(P, pitch=0.0, yaw=0.0, roll=0.0):
    for n, k in (("neck", .3), ("neck2", .3), ("head", .4)):
        P[n] = rot((0, 0, 1), yaw * k) @ rot((0, 1, 0), pitch * k) @ rot((1, 0, 0), roll * k)


K = [  # up/down amplitude, mean, upstroke fold, glide: elevation, fold, wrist, tip; dive fold; body bob
    dict(A=36, mean=6, up=.42, g=(3, .13, -3, 3), dive=.90, bob=.020, tw=11, hard=50),
    dict(A=33, mean=8, up=.33, g=(9, .10, -13, 2), dive=.55, bob=.030, tw=10, hard=46),
    dict(A=40, mean=6, up=.46, g=(6, .06, -2, 10), dive=.62, bob=.026, tw=13, hard=54),
    dict(A=36, mean=8, up=.38, g=(6, .04, 1, 17), dive=.60, bob=.055, tw=11, hard=48),
]


def clips(arm, vi, sp, fan):
    k = K[vi]; tau = 2 * np.pi; g = k["g"]

    def both(P, **kw):
        wing(P, "L", fan, **kw); wing(P, "R", fan, **kw)

    def flap(amp, fold, tipk, tilt):
        def f(t):
            P = {}
            u = t + .035 * math.sin(tau * t)                                 # downstroke a little slower to start, quick at the middle
            el = lambda s: k["mean"] + amp * math.cos(tau * (s + .035 * math.sin(tau * s)))
            e = el(t); hnd = el(t - .075); up = float(smooth(.44, .66, t) * smooth(1.0, .76, t))
            dn = math.sin(tau * u)                                           # + on the way down
            both(P, elev=e * .78 + 1, elbow_el=e * .16, fold=.03 + fold * up, twist=k["tw"] * dn * (.8 if dn > 0 else 1.1), wrist=(hnd - e) * .85 + e * .10 - 10 * up, tip=tipk * max(dn, 0) - tipk * .45 * max(-dn, 0), spread=3 * max(dn, 0), sweep=-7 * max(dn, 0) + 4 * up)
            bob = -k["bob"] * math.cos(tau * (u + .02)) * amp / k["A"]
            P["root"] = (rot((0, 1, 0), 0), (0, 0, bob))
            P["body"] = rot((0, 1, 0), -tilt - 2.0 * math.sin(tau * u))
            head(P, tilt + 2.0 * math.sin(tau * u) - 1)
            tail(P, sp, .55 + .25 * max(dn, 0) + tilt * .02, 3 * math.sin(tau * u + .8) + tilt * .5)
            return P
        return f

    clip(arm, "flap", 1.0, flap(k["A"], k["up"], 20, 2), 24)
    clip(arm, "climb", 1.0, flap(k["hard"], min(k["up"] * 1.2, .6), 28, 12), 24)

    def glide(t):
        P = {}; s = math.sin(tau * t); c = math.sin(tau * 2 * t + 1)
        both(P, elev=g[0] + .8 * s, fold=g[1] + .010 * c, wrist=g[2] - .8 * s, tip=g[3] + 1.5 * c, twist=1.0 * c)
        head(P, 1 * s); tail(P, sp, .50 + .05 * c, 1.0 * s); P["root"] = (rot((1, 0, 0), .6 * c), (0, 0, .004 * s)); return P
    clip(arm, "glide", 4.0, glide, 24)

    def soar(t):
        P = {}; s = math.sin(tau * t); c = math.sin(tau * 3 * t + 1); d = math.sin(tau * 2 * t + .4)
        for sd, q in (("L", 1), ("R", -1)):
            wing(P, sd, fan, elev=g[0] + 4 + 1.6 * s + 1.8 * q * c, fold=max(0, g[1] * .3 + .015 * d * q), wrist=g[2] * .4 + 1.2 * c, tip=g[3] * 1.15 + 3 + 2 * d, twist=2.2 * q * c, spread=5, sweep=-6)
        head(P, 8 + 5 * s, 16 * d); tail(P, sp, 1.25 + .15 * d, 1.5 * s, 3 * c, 7 * c); P["root"] = (rot((1, 0, 0), 2.0 * c), (0, 0, .006 * s)); return P
    clip(arm, "soar", 6.0, soar, 36)

    def dive(t):
        P = {}; s = math.sin(tau * t); c = math.sin(tau * 2 * t + 1); f = k["dive"]
        both(P, elev=-6 - 10 * f + .8 * s, fold=f + .012 * c, twist=4 * f, wrist=-2, tip=0)
        head(P, 2); tail(P, sp, .22, 0, .6 * c); return P
    clip(arm, "dive", 1.0, dive, 12)

    def brake(t):                                                            # hanging in the air before landing: tail wide, legs down
        P = flap(k["hard"] * .8, k["up"], 22, 34)(t); tail(P, sp, 1.55, 22)
        for sd in "LR": P["leg_" + sd] = rot((0, 1, 0), -72 + 4 * math.sin(tau * t))
        return P
    clip(arm, "brake", 1.0, brake, 24)


if __name__ == "__main__":
    for v in [int(a) for a in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["0", "1", "2", "3"])]:
        build(v)
