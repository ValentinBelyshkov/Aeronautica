"""Carbon X frames of 3, 5, 7 and 10 inches: arms between plates, standoffs, stack, camera, antennas. z = 0 is the ground"""
from air_lib import *

#        centre-motor, arm, bottom plate, standoffs, stack side
FRAMES = {"q3": (.070, .0030, .0015, .018, .0275), "q5": (.1125, .0050, .0025, .025, .037), "q7": (.160, .0060, .0025, .028, .037), "q10": (.215, .0070, .0030, .034, .040)}


def fpv(name, R, ta, tb, hs, st):
    m = M()
    k = R / .1125
    h = min(k, 1.25) ** .6                       # hardware grows slower than the frame
    zs = tb + ta                                 # motor seat
    zm = zs + .002                               # above the middle plate
    zt = zm + hs                                 # top plate
    a = R / 2 ** .5
    hole = lambda x, y, r=.0016: circle(x, y, r * h, 10)
    # bottom plate
    b = fillet(sym([(.46 * R, .10 * R), (.34 * R, .21 * R), (.10 * R, .19 * R), (-.10 * R, .19 * R), (-.34 * R, .21 * R), (-.46 * R, .10 * R)]), .05 * R)
    so = [(.55 * R, .085 * R), (.20 * R, .165 * R), (-.20 * R, .165 * R), (-.55 * R, .085 * R)]
    m.plate(b, [slot((.05 * R, .07 * R), (-.05 * R, .07 * R), .025 * R), slot((.05 * R, -.07 * R), (-.05 * R, -.07 * R), .025 * R), circle(0, 0, .03 * R, 14), slot((.30 * R, 0), (.38 * R, 0), .03 * R), slot((-.30 * R, 0), (-.38 * R, 0), .03 * R)], 0, tb)
    # arms
    w, rp = .062 * R, (.150 if k < 1.2 else .125) * R
    mh = {"q3": .0045, "q5": .008, "q7": .0095, "q10": .0125}[name]
    r0, tip = .13 * R, R + rp
    d = np.arccos(min(w * .85 / rp, 1))
    arc = [(R + rp * np.cos(t), rp * np.sin(t)) for t in np.linspace(np.pi - (np.pi / 2 - d) * 1.6, 0, 9)[:-1]]
    half = [(r0, .0), (r0 + w * 1.1, w * 1.1), (.40 * R, w * 1.15), (R - rp * 1.7, w * .85)] + arc
    out = np.array(half + [(tip, 0)] + [(x, -y) for x, y in half[1:][::-1]])
    out = fillet([(*p, w * .6 if 1 <= i <= 3 or i >= len(out) - 3 else 0) for i, p in enumerate(out)], 0)
    holes = [circle(R, 0, mh * .42, 14)]
    for t in (45, 135, 225, 315):
        c = V(R, 0) + mh * V(np.cos(np.radians(t)), np.sin(np.radians(t)))
        e = V(np.cos(np.radians(t)), np.sin(np.radians(t))) * mh * .14
        holes.append(slot(c - e, c + e, .0017 * h, 5))
    if k > 1.2:
        holes += [slot((.50 * R, 0), (.62 * R, 0), w * .42), slot((.70 * R, 0), (.78 * R, 0), w * .36)]
    for i, sg in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        q = rot((0, 0, 1), 45 + 90 * i)
        m.plate(out, holes, tb, ta, ch=.0005, T=lambda v: v @ q.T)
        f = lambda x, y, z: q @ V(x, y, z)
        for t in (45, 135, 225, 315):
            c = mh * V(np.cos(np.radians(t)), np.sin(np.radians(t)))
            m.screw(f(R + c[0], c[1], tb), (0, 0, -1), .0050 * h, (.09, .09, .10))
        # printed skid under the motor, so the frame lies flat
        m.lathe([(rp * .55, tb), (rp * .50, .0002), (rp * .30, .0002), (rp * .28, tb)], TPU, (.9, .9, .9), 2, f(R - rp * 1.55, 0, 0), None, 18)
        m.tube([f(R - rp * 1.55, w * 1.02, tb + ta * .5), f(R - rp * 1.55, w * 1.02, zs + .0008), f(R - rp * 1.55, 0, zs + .0012), f(R - rp * 1.55, -w * 1.02, zs + .0008), f(R - rp * 1.55, -w * 1.02, tb + ta * .5)], .0045 * h, TPU, (.9, .9, .9), 2, flat=.25, wide=f(1, 0, 0), seg=8)
        # three phase wires in a sleeve, light board at the root of the motor
        for y in (-1, 0, 1):
            m.wire([f(R - rp * .55, y * .0030 * h, zs + .0016), f(R - rp * 1.1, y * .0022 * h, zs + .0014 * h), f(.62 * R, y * .0021 * h, zs + .0013 * h), f(.36 * R, y * .0021 * h, zs + .0013 * h), f(.24 * R, y * .003 * h, zs + .0035), f(.17 * R, y * .004 * h, zs + .006)], .00095 * h, (.02, .02, .022), 4)
        for x in (.50, .40):
            m.tube([f(x * R, w * 1.22, tb), f(x * R, w * 1.22, zs + .001), f(x * R, .004 * h, zs + .0032 * h), f(x * R, -.004 * h, zs + .0032 * h), f(x * R, -w * 1.22, zs + .001), f(x * R, -w * 1.22, tb), f(x * R, 0, tb - .0004), f(x * R, w * 1.22, tb)], .0035 * h, WEB, (.05, .05, .055), flat=.12, wide=f(1, 0, 0), seg=8, cap=False)
        c = (1.0, .06, .03) if sg[0] > 0 else (.04, 1.0, .12)
        m.rbox(f(.58 * R, 0, zs + .0032 * h), (.019 * h, w * 1.5, .0012), .0003, PLASTIC, (.05, .05, .055), R=q)
        for x in (-1, 0, 1):
            m.rbox(f(.58 * R + x * .0062 * h, 0, zs + .0046 * h), (.0046 * h, .0046 * h, .0018), .0004, LED, c, 0, R=q)
            m.rbox(f(.58 * R + x * .0062 * h, 0, zs + .0040 * h), (.0052 * h, .0052 * h, .0014), .0003, GLOSS, (.7, .7, .68), R=q)
        for c in ((.22 * R, 0), (.30 * R, 0)):
            m.screw(f(c[0], c[1], 0), (0, 0, -1), .0055 * h); m.screw(f(c[0], c[1], zm), (0, 0, 1), .0055 * h, STEEL)
    # middle plate
    mp = fillet(sym([(.60 * R, .115 * R), (.42 * R, .125 * R), (.28 * R, .20 * R), (0, .16 * R), (-.28 * R, .20 * R), (-.42 * R, .125 * R), (-.60 * R, .115 * R)]), .03 * R)
    m.plate(mp, [slot((.40 * R, 0), (.50 * R, 0), .035 * R), slot((-.40 * R, 0), (-.50 * R, 0), .035 * R)], zs, .002)
    for x, y in so:
        for s in (1, -1):                        # turned standoffs with a knurled belt
            r = .0026 * h
            m.lathe([(0, 0), (r * .8, 0), (r, r * .2), (r, hs * .33), (r * .72, hs * .36), (r * .72, hs * .64), (r, hs * .67), (r, hs - r * .2), (r * .8, hs), (0, hs)], METAL, (.9, .9, .9), 2, (x, s * y, zm), None, 14)
            m.screw((x, s * y, zt + .002), (0, 0, 1), .0055 * h)
            if abs(x) > .3 * R:
                m.screw((x, s * y, zs), (0, 0, -1), .0055 * h)
    # top plate
    tp = fillet(sym([(.60 * R, .115 * R), (.40 * R, .12 * R), (.20 * R, .20 * R), (-.20 * R, .20 * R), (-.40 * R, .12 * R), (-.60 * R, .115 * R)]), .03 * R)
    hol = [slot((x * R + .02 * R, y * R), (x * R - .02 * R, y * R), .014 * R) for x in (.32, 0, -.32) for y in (.085, -.085)] + [fillet([(.24 * R, -.03 * R), (.24 * R, .03 * R), (.06 * R, .03 * R), (.06 * R, -.03 * R)], .02 * R), fillet([(-.06 * R, -.03 * R), (-.06 * R, .03 * R), (-.24 * R, .03 * R), (-.24 * R, -.03 * R)], .02 * R), slot((.46 * R, .03 * R), (.46 * R, -.03 * R), .02 * R)]
    m.plate(tp, hol, zt, .002)
    m.plate(fillet(sym([(.27 * R, .15 * R), (-.27 * R, .15 * R)]), .02 * R), [], zt + .002, .0022, WEB, (.05, .05, .055), side=.8)
    # stack: power board with transistors, flight board, capacitor
    z = zm + .004 * h
    for i, t in enumerate((.0032, .0016)):
        m.plate(fillet([(st / 2, st / 2), (-st / 2, st / 2), (-st / 2, -st / 2), (st / 2, -st / 2)], .004 * h), [], z, t, PLASTIC, (.02, .024, .034))
        m.quad((0, 0, z + t + .0002), (0, -st / 2 * .97, 0), (st / 2 * .97, 0, 0), (0, 0, 1, 1), PCB)
        m.quad((0, 0, z - .0002), (0, st / 2 * .97, 0), (st / 2 * .97, 0, 0), (0, 0, 1, 1), PCB)
        if i == 0:
            for x in range(4):
                for y in (-1, 1):
                    m.rbox(((x - 1.5) * st * .21, y * st * .33, z + t + .0006), (st * .17, st * .20, .0014), .0003, PLASTIC, BLACK)
                    m.rbox(((x - 1.5) * st * .21, y * st * .47, z + t + .0008), (st * .10, st * .09, .0014), .0005, METAL, STEEL)
        else:
            m.rbox((0, -st * .5, z + t + .0016), (.009 * h, .008 * h, .0032), .0008, METAL, STEEL)
            m.rbox((st * .12, .06 * st, z + t + .0006), (st * .26, st * .26, .0012), .0003, PLASTIC, BLACK)
            for x in (-.3, 0, .3):
                m.rbox((x * st, st * .42, z + t + .0018), (.0085 * h, .0045 * h, .0034), .0006, PLASTIC, (.7, .69, .65))
                for j in range(4):
                    m.wire([(x * st + (j - 1.5) * .0016 * h, st * .47, z + t + .002), (x * st + (j - 1.5) * .0016 * h, st * .60, z + t + .001), (x * st * .7 - .05 * R, .13 * R, z - .003)], .0005 * h, [(.5, .02, .02), (.02, .02, .02), (.55, .5, .05), (.5, .5, .5)][j], 4, 5)
        z += .0095 * h
    q = st / 2 * .84
    for x in (q, -q):
        for y in (q, -q):
            m.cyl((x, y, zm), (x, y, z - .002), .0015 * h, METAL, STEEL, seg=8)
            m.cyl((x, y, zm + .0075 * h), (x, y, zm + .0125 * h), .0028 * h, PLASTIC, (.55, .02, .02), seg=10)
            m.cyl((x, y, z - .0045), (x, y, z - .002), .0028 * h, PLASTIC, (.03, .03, .035), seg=6)
    c = V(-.36 * R, 0, zm + .0062 * h)
    m.lathe([(0, 0), (.0046 * h, 0), (.0050 * h, .0006), (.0050 * h, .018 * h), (.0046 * h, .0186 * h, (METAL, ALU, 0)), (0, .0184 * h)], GLOSS, (.02, .022, .03), 0, c - V(0, .009 * h, 0), frame((0, 1, 0)), 18)
    # battery lead: out at the back, plug up to the pack
    e = V(-.66 * R, -.03 * R, zt - .004)
    for s, col in ((1, (.55, .012, .012)), (-1, (.014, .014, .015))):
        m.wire([(-st * .48, s * .005 * h, zm + .007 * h), (-.42 * R, s * .012 * h, zm + .010 * h), (-.56 * R, s * .006 * h - .02 * R, zt - .010 * h), e + V(0, s * .0038 * h, 0)], .0021 * h, col, 6, 8)
    F = frame((-.75, 0, .66), (0, 1, 0))
    m.rbox(e + V(-.006, 0, .0055) * h, (.0158 * h, .0080 * h, .0165 * h), .0016 * h, PLASTIC, (.95, .62, .03), R=F, seg=2)
    # camera between two printed brackets
    cs = min(.019, .19 * R)
    cc = V(.56 * R, 0, zm + hs * .52)
    A = rot((0, 1, 0), -25)
    g = lambda x, y, z: cc + A @ V(x, y, z)
    m.rbox(g(-.001, 0, 0), (cs * .72, cs, cs), .0016, PLASTIC, (.028, .028, .031), R=A, seg=2)
    m.rbox(g(cs * .40, 0, 0), (cs * .10, cs * .96, cs * .96), .0012, METAL, (.9, .9, .9), 2, R=A)
    m.lathe([(cs * .37, 0), (cs * .37, cs * .22), (cs * .42, cs * .25), (cs * .42, cs * .48), (cs * .38, cs * .53), (cs * .32, cs * .53), (cs * .28, cs * .42)], METAL, (.030, .030, .034), 0, g(cs * .42, 0, 0), A @ frame((1, 0, 0)), 28)
    m.dome(g(cs * .84, 0, 0), A @ V(1, 0, 0), cs * .30, cs * .10, GLASS, (.03, .015, .05), seg=26, n=6)
    for x, y in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        m.screw(g(cs * .455, x * cs * .39, y * cs * .39), A @ V(1, 0, 0), .0022, STEEL, 8)
    for s in (1, -1):
        y = cs / 2 + .0008
        m.plate(fillet([(-.10 * R, 0), (.075 * R, 0), (.10 * R, hs * .5), (.05 * R, hs), (-.06 * R, hs), (-.05 * R, hs * .5)], .004), [], 0, .0030, TPU, (.9, .9, .9), 2, T=lambda v: np.stack([v[:, 0] + .56 * R, (y + .003 if s > 0 else -y) - v[:, 2], v[:, 1] + zm], 1), side=1)
        m.screw(g(0, s * (y + .003), 0), (0, s, 0), .0042 * h, STEEL)
    # back: printed holder, video antenna, receiver antennas
    m.rbox((-.60 * R, 0, zm + hs * .5), (.010 * h, .20 * R, hs * .92), .0025 * h, TPU, (.9, .9, .9), 2, seg=2)
    o = V(-.62 * R, 0, zm + hs * .72)
    D = unit((-.75, .0, .70))
    ln = .040 * h if k < 1.2 else .062
    m.cyl(o - D * .004, o + D * .010 * h, .0046 * h, TPU, (.9, .9, .9), 2, seg=16)
    m.cyl(o + D * .008 * h, o + D * .013 * h, .0032 * h, METAL, (.75, .52, .16), seg=6)
    m.tube([o + D * .012 * h, o + D * ln], .0014 * h, GLOSS, (.02, .02, .022), seg=8)
    m.lathe([(0, 0), (.0050 * h, 0), (.0078 * h, .0022 * h), (.0082 * h, .006 * h), (.0074 * h, .0125 * h), (.0050 * h, .0148 * h), (0, .0155 * h)], GLOSS, (.9, .9, .9), 2, o + D * ln, frame(D), 26)
    for s in (1, -1):
        p = V(-.60 * R, s * .085 * R, zm + hs * .8)
        dd = unit((-.35, s * .8, .75))
        m.tube([p, p + dd * .012 * h], .0018 * h, TPU, (.9, .9, .9), 2, seg=8)
        m.tube([p + dd * .008 * h, p + dd * .052 * h], .00085 * h, GLOSS, (.02, .02, .022), seg=6)
        m.tube([p + dd * .040 * h, p + dd * .056 * h], .0013 * h, GLOSS, (.5, .5, .48), seg=6)
    m.rbox((-.655 * R, 0, zm + hs * .22), (.0016, .16 * R, .007 * h), .0004, PLASTIC, (.05, .05, .055))
    for y in (-1.5, -.5, .5, 1.5):
        m.rbox((-.655 * R - .0012, y * .038 * R, zm + hs * .22), (.0016, .0048 * h, .0048 * h), .0004, LED, (.04, 1.0, .12), 0)
    if k > 1.2:                                  # long range: satellite receiver on a mast at the back
        p = V(-.50 * R, 0, zt + .002)
        m.cyl(p, p + V(0, 0, .006), .012, TPU, (.9, .9, .9), 2, seg=20)
        q = p + V(-.045, 0, .014)
        m.tube([p + V(0, 0, .003), p + V(-.02, 0, .006), q - V(0, 0, .002)], .0045, TPU, (.9, .9, .9), 2, flat=.6, wide=(0, 1, 0))
        m.rbox(q + V(0, 0, .004), (.026, .026, .009), .003, PLASTIC, (.05, .05, .055), seg=2)
        m.rbox(q + V(0, 0, .0095), (.018, .018, .004), .0008, SEAT, (.55, .50, .42))
    o = m.object(name)
    mark(name + "_seat", (0, 0, zs)); mark(name + "_bat", (0, 0, zt + .0044)); mark(name + "_load", (0, 0, 0)); mark(name + "_cam", cc + V(cs, 0, 0))
    bake([o], .03 * k)


def build(name, tmp):
    fpv(name, *FRAMES[name])
