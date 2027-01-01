"""Shared parts: propellers, batteries, regulators, cargo, camera on a gimbal, and the texture atlas"""
from air_lib import *

CHORD = {"tri": ([0, .10, .22, .45, .70, .90, .97, 1], [.10, .11, .165, .215, .190, .135, .095, .03]),
         "two": ([0, .10, .22, .40, .70, .90, .97, 1], [.11, .12, .165, .185, .150, .105, .075, .025]),
         "carb": ([0, .08, .18, .32, .65, .90, .97, 1], [.07, .075, .115, .145, .108, .070, .050, .018])}


def blade(m, kind, pd, mat, col, tip, q=None, r0=.05, z=0.0, thick=1.0, sweep=.02):
    """Twisted and tapered, turns counter-clockwise seen from above. pd: pitch / diameter"""
    st = np.concatenate([np.linspace(r0, .9, 17), [.93, .955, .975, .99, 1.0]])
    n = 9
    x = (1 - np.cos(np.linspace(0, np.pi, n))) / 2
    th = 5 * (.2969 * np.sqrt(x) - .1260 * x - .3516 * x ** 2 + .2843 * x ** 3 - .1015 * x ** 4)
    vs = []
    for r in st:
        c = interp(*CHORD[kind], r)
        b = min(np.arctan(pd / (np.pi * max(r, .12))), np.radians(38))
        t = interp([0, .12, .3, .7, 1], [.34, .24, .13, .085, .06], r) * thick
        cam = .055 * 4 * x * (1 - x) * min(r / .2, 1)
        up, lo = cam + t * th, cam - t * th
        lo[-1], up[-1] = cam[-1] - .004, cam[-1] + .004
        s = np.concatenate([x, x[-1:0:-1]])      # leading edge -> trailing edge -> back
        h = np.concatenate([up, lo[-1:0:-1]])
        s0 = .32 - s
        sw = -sweep * max(r - .55, 0) ** 2 * 5
        y = (s0 * np.cos(b) - h * np.sin(b)) * c + sw
        zz = (s0 * np.sin(b) + h * np.cos(b)) * c + z + .015 * r * r
        vs.extend(np.stack([np.full(len(s), r), y, zz], 1))
    k = 2 * n - 1
    v = np.array(vs)
    fs, ms = [], []
    for i in range(len(st) - 1):
        for j in range(k):
            fs.append([i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j][::-1])
            ms.append((mat, tip if tip and st[i] >= .9 else col, 2 if mat == GLOSS else 0))
    fs.append([(len(st) - 1) * k + j for j in range(k)][::-1]); ms.append(ms[-1])
    fs.append([j for j in range(k)]); ms.append(ms[0])
    if q is not None:
        v = v @ np.asarray(q).T
    m.add(v, fs, ms)


def mirror(m):
    """The same propeller for the other direction"""
    o = M(m.k)
    o.v = [np.concatenate(m.v) * V(1, -1, 1)]
    o.f = [f[::-1] for f in m.f]
    k = 0
    for f in m.f:
        o.uv.extend(m.uv[k:k + len(f)][::-1]); o.a.extend(m.a[k:k + len(f)][::-1]); k += len(f)
    o.n = m.n
    return o


def props():
    for name, kind, n, pd in (("tri", "tri", 3, .80), ("two", "two", 2, .47), ("carb", "carb", 2, .34)):
        m = M(6.0 if kind != "carb" else 4.0)
        mat, col, tip = (GLOSS, (.85, .85, .85), None) if kind == "tri" else (PLASTIC, (.03, .031, .034), (.55, .56, .57)) if kind == "two" else (CARBON, (1, 1, 1), (.85, .85, .83))
        for i in range(n):
            q = rot((0, 0, 1), 360 * i / n)
            if kind == "carb":
                blade(m, kind, pd, CARBON, col, None, q, .02, .026)
            else:
                blade(m, kind, pd, mat, col, tip, q, .05, .05 if kind == "tri" else .037)
        if kind == "carb":
            m.lathe([(0, 0), (.058, 0), (.062, .004), (.062, .009), (.058, .012), (0, .012)], METAL, (.09, .09, .1), seg=24)
            m.lathe([(0, .038), (.058, .038), (.062, .042), (.062, .049), (.050, .054), (0, .054)], METAL, (.9, .9, .9), 2, seg=24)
            m.rbox((0, 0, .026), (.13, .062, .024), .008, CARBON)
            for x, y in ((.036, 0), (-.036, 0), (0, .036), (0, -.036)):
                m.screw((x, y, .054), (0, 0, 1), .018, STEEL, 8)
        else:
            h, u = (.100, .085) if kind == "tri" else (.074, .050)          # hub, lock nut
            m.lathe([(0, 0), (.092, 0), (.100, .010), (.100, h - .014), (.090, h - .002), (.070, h + .002), (.066, h - .006), (0, h - .006)], mat, col, 2 if mat == GLOSS else 0, seg=22)
            m.lathe([(0, h - .006), (.066, h - .006), (.072, h), (.072, h + u * .6), (.062, h + u * .75), (.040, h + u * .75), (.036, h + u), (.028, h + u * 1.06), (0, h + u * 1.06)], METAL, (.10, .10, .11), 0, seg=6)
        a = m.object("prop_%s_1" % name, sharp=45)
        b = mirror(m).object("prop_%s_-1" % name, sharp=45)
        bake([a], .12); bake([b], .12)


def loop(w, z0, z1, r, n=4):
    """Rounded rectangle in the YZ plane"""
    return np.array([(0, p[0], p[1]) for p in fillet([(-w, z0), (w, z0), (w, z1), (-w, z1)], r, n)])


def strap(m, x, w, z1, width, z0=-.002, r=.007):
    p = loop(w + .0012, z0, z1 + .0012, r)
    p = np.concatenate([p, p[:1]])
    m.tube(p + V(x, 0, 0), width / 2, WEB, (.05, .05, .055), flat=.08, wide=(1, 0, 0), seg=8, cap=False)
    m.rbox((x, w * .35, z1 + .0030), (width * 1.02, .034, .0022), .0009, WEB, (.05, .05, .055))
    m.rbox((x, -w * .25, z1 + .0035), (width * 1.25, .013, .0035), .0014, METAL, STEEL)
    m.quad((x, w * .35, z1 + .00415), (0, .013, 0), (-width * .34, 0, 0), (.38, .38, .83, .48), DECAL, (.7, .7, .7))


def leads(m, x, y, z, k=1.0, plug=(.95, .62, .03)):
    """Main and balance leads leaving the back of a pack"""
    e = V(x - .034 * k, y + .012 * k, z + .020 * k)
    d = unit((.55, .5, .25))
    for s, c in ((1, (.55, .012, .012)), (-1, (.014, .014, .015))):
        o = V(-.3, .33, 0) * s * .010 * k
        m.wire([(x + .004, y + s * .006 * k, z), (x - .012 * k, y + s * .006 * k, z + .001), e - d * .012 * k + o * .7, e + o], .0030 * k, c, 7, 8)
        m.cyl(e + o - d * .003 * k, e + o + d * .009 * k, .0040 * k, GLOSS, (.02, .02, .022) if s < 0 else (.5, .012, .012), seg=10)
    F = frame(d, (-.3, .33, 0))
    m.rbox(e + d * .016 * k, (.022 * k, .0115 * k, .018 * k), .0022 * k, PLASTIC, plug, R=F, seg=2)
    m.rbox(e + d * .0262 * k, (.019 * k, .0085 * k, .004 * k), .001 * k, PLASTIC, tuple(np.multiply(plug, .7)), R=F)
    b = V(x - .020 * k, y - .022 * k, z + .014 * k)
    for i in range(7):
        c = [(.5, .02, .02), (.02, .02, .02), (.55, .5, .05), (.03, .3, .06), (.03, .1, .5), (.5, .5, .5), (.02, .02, .02)][i]
        t = (i - 3) * .0019 * k
        m.wire([(x + .002, y - .014 * k + t * .6, z - .006 * k), (x - .014 * k, y - .016 * k + t, z - .006 * k), b + V(0, t, 0)], .0007 * k, c, 5, 5)
    m.rbox(b + V(.004, 0, .004) * k, (.011 * k, .0165 * k, .006 * k), .0008 * k, PLASTIC, (.75, .74, .70), R=rot((0, 1, 0), -40))


def batteries():
    """One litre each, bottom at z = 0, plug backwards"""
    L_, W, H = .167, .0836, .0717
    m = M()
    n = 6
    m.rbox((0, 0, H / 2), (L_, W, H), .0065, LIPO, seg=2, fit=2)
    for i in range(1, n):
        for sg in (1, -1):
            m.rbox((sg * (L_ / 2 - .0002), 0, H * i / n), (.0016, W * .90, .0014), .0006, GLOSS, BLACK)
    m.rbox((-L_ / 2, 0, H * .72), (.006, W * .72, H * .3), .002, GLOSS, (.02, .02, .022))
    strap(m, L_ * .24, W / 2, H, .020); strap(m, -L_ * .22, W / 2, H, .020)
    leads(m, -L_ / 2, 0, H * .72)
    a = m.object("bat_lipo"); bake([a], .05)
    # round cells under heat-shrink film
    m = M()
    d, W, H = .0290, .0975, .0585
    L_ = 6 * d
    pts = []
    for lay, sg in ((0, -1), (1, 1)):
        for i in (range(6) if lay == 0 else range(5, -1, -1)):
            cx, cz = -L_ / 2 + d * (i + .5), d * (lay + .5)
            r0, r1 = (-150, -30) if lay == 0 else (30, 150)
            if lay == 0 and i == 0: r0 = -270
            if lay == 0 and i == 5: r1 = 90 - 0
            if lay == 1 and i == 5: r0 = -90 + 0
            if lay == 1 and i == 0: r1 = 270
            for t in np.radians(np.linspace(r0, r1, 6 if r1 - r0 < 130 else 11)):
                pts.append((cx + np.cos(t) * d / 2, cz + np.sin(t) * d / 2))
    pts = np.array(pts)
    keep = [0] + [i for i in range(1, len(pts)) if np.hypot(*(pts[i] - pts[i - 1])) > .0012]
    m.plate(pts[keep], [], -W / 2, W, GLOSS, (.02, .055, .22), 0, .0016, T=lambda v: np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1), side=1)
    for i in range(6):
        for lay in (0, 1):
            for sg in (1, -1):
                c = V(-L_ / 2 + d * (i + .5), sg * W / 2, d * (lay + .5))
                m.cyl(c - V(0, sg * .001, 0), c + V(0, sg * .0007, 0), d * .40, GLOSS, (.03, .07, .26), seg=20)
                m.cyl(c, c + V(0, sg * .0013, 0), d * .16, METAL, STEEL, seg=12)
    m.quad((.004, 0, H + .0004), (.060, 0, 0), (0, .034, 0), (0, .24, 1, .89), LIPO)
    strap(m, L_ * .30, W / 2, H, .018); strap(m, -L_ * .30, W / 2, H, .018)
    leads(m, -L_ / 2, 0, H * .72, .9, (.75, .30, .02))
    a = m.object("bat_ion"); bake([a], .05)
    # case of a large battery
    m = M(2)
    L_, W, H = .170, .0800, .0735
    m.rbox((0, 0, H * .46), (L_, W, H * .92), .0050, SMART, seg=2, fit=2)
    m.rbox((0, 0, H * .93), (L_ * .97, W * .94, H * .08), .003, PLASTIC, DARK, seg=2)
    for x in np.linspace(-.40, .40, 9):
        for sg in (1, -1):
            m.rbox((x * L_, sg * W * .5, H * .16), (.0045, .0030, H * .22), .001, PLASTIC, GREY)
    for x in (1, -1):
        for y in (1, -1):
            for z in (.06, .86):
                m.rbox((x * (L_ / 2 - .006), y * (W / 2 - .006), z * H), (.0145, .0145, .012), .003, PLASTIC, DARK, seg=2)
        m.rbox((x * .036, 0, H * 1.02), (.010, .016, H * .14), .003, PLASTIC, DARK, seg=2)
        m.rbox((x * L_ * .5, 0, H * .62), (.003, .026, .020), .0012, METAL, ALU)
        m.screw((x * (L_ / 2 + .0015), .009, H * .62), (x, 0, 0), .004); m.screw((x * (L_ / 2 + .0015), -.009, H * .62), (x, 0, 0), .004)
    m.tube(spline([(-.036, 0, H * 1.06), (-.030, 0, H * 1.13), (0, 0, H * 1.15), (.030, 0, H * 1.13), (.036, 0, H * 1.06)], 5), .0052, PLASTIC, (.05, .05, .055), seg=10)
    m.rbox((-.070, 0, H * .985), (.016, .030, .004), .0012, PLASTIC, BLACK)
    for s, c in ((1, (.55, .012, .012)), (-1, (.014, .014, .015))):
        m.wire([(-L_ / 2 + .002, s * .012, H * .30), (-L_ / 2 - .014, s * .012, H * .32), (-L_ / 2 - .020, s * .011, H * .60), (-L_ / 2 - .004, s * .010, H * .98), (-.062, s * .008, H * 1.03)], .0032, c, 7, 8)
    a = m.object("bat_case"); bake([a], .05)


def escs():
    m = M()                                  # 13 g: board in a clear sleeve. Hangs under the arm: top z = 0, x outwards
    m.rbox((0, 0, -.0035), (.036, .0175, .0055), .0014, GLOSS, (.016, .016, .018), seg=2)
    m.quad((0, 0, -.00632), (.015, 0, 0), (0, -.0075, 0), (.08, .1, .92, .55), PCB)
    m.rbox((.003, 0, -.0070), (.020, .012, .0016), .0004, METAL, ALU)
    for y in (-1, 0, 1):
        m.wire([(.017, y * .005, -.0035), (.024, y * .0055, -.0025), (.034, y * .004, -.0008)], .0012, (.02, .02, .022))
    for y in (-1, 1):
        m.wire([(-.017, y * .004, -.0035), (-.026, y * .004, -.002), (-.036, y * .003, -.0008)], .0016, (.5, .012, .012) if y > 0 else (.014, .014, .015))
    a = m.object("esc_s"); bake([a], .02)
    m = M()                                  # 150 g: finned case
    m.rbox((0, 0, -.007), (.086, .040, .014), .0030, METAL, (.055, .056, .062), seg=2)
    for i in range(9):
        m.rbox((0, (i - 4) * .0044, -.0175), (.078, .0016, .010), .0006, METAL, (.055, .056, .062))
    for x in (1, -1):
        for y in (1, -1):
            m.cyl((x * .039, y * .016, -.0002), (x * .039, y * .016, -.0165), .0042, METAL, (.055, .056, .062), seg=12)
            m.screw((x * .039, y * .016, -.0165), (0, 0, -1), .005, STEEL)
    m.quad((0, .0201, -.007), (-.026, 0, 0), (0, 0, .0052), (.38, .38, .83, .48), DECAL, (.7, .7, .7))
    m.quad((0, -.0201, -.007), (.026, 0, 0), (0, 0, .0052), (.03, .49, .48, .55), DECAL, (.7, .55, .05))
    for y in (-1, 0, 1):
        m.wire([(.041, y * .010, -.007), (.055, y * .010, -.006), (.072, y * .006, -.001)], .0024, (.02, .02, .022))
    for y in (-1, 1):
        m.wire([(-.041, y * .009, -.007), (-.055, y * .009, -.006), (-.074, y * .005, -.001)], .0030, (.5, .012, .012) if y > 0 else (.014, .014, .015))
    a = m.object("esc_l"); bake([a], .03)


def cargo():
    """1.25 x 1 x 0.8, hangs from z = 0"""
    m = M(1)
    m.rbox((0, 0, -.4), (1.25, 1, .8), .012, BOX, fit=1)
    for x in (-.36, .36):
        p = loop(.503, -.803, .003, .02, 3)
        p = np.concatenate([p, p[:1]]) + V(x, 0, 0)
        m.k = 8
        m.tube(p, .035, WEB, (.75, .30, .03), flat=.10, wide=(1, 0, 0), seg=8, cap=False)
        m.k = 1
    a = m.object("box_s"); bake([a], .3)
    m = M(8)
    m.rbox((0, 0, -.46), (1.20, .95, .66), .045, PLASTIC, (.055, .058, .064), seg=2)
    m.rbox((0, 0, -.075), (1.25, 1.0, .15), .045, PLASTIC, (.075, .078, .085), seg=2)
    m.rbox((0, 0, -.165), (1.23, .98, .02), .008, GLOSS, BLACK)
    for x in (-.45, -.27, .27, .45):
        for sg in (1, -1):
            m.rbox((x, sg * .478, -.48), (.055, .035, .52), .014, PLASTIC, (.055, .058, .064))
    for y in (-.32, 0, .32):
        for sg in (1, -1):
            m.rbox((sg * .603, y, -.52), (.035, .055, .44), .014, PLASTIC, (.055, .058, .064))
    for sg in (1, -1):
        for x in (-.36, .36):
            m.rbox((x, sg * .505, -.165), (.10, .035, .17), .012, METAL, ALU)
            m.rbox((x, sg * .527, -.135), (.06, .02, .10), .008, METAL, STEEL)
        m.tube(spline([(-.13, sg * .49, -.30), (-.12, sg * .55, -.31), (0, sg * .565, -.315), (.12, sg * .55, -.31), (.13, sg * .49, -.30)], 4), .022, PLASTIC, DARK, seg=8)
        m.quad((0, sg * .4765, -.56), (-sg * .20, 0, 0), (0, 0, .055), (.0, .02, 1.0, .25), DECAL, (.8, .8, .8))
        m.quad((0, sg * .4765, -.70), (-sg * .24, 0, 0), (0, 0, .02), (0, .305, 1, .358), DECAL, (.85, .55, .03))
    a = m.object("box_l"); bake([a], .3)


def gimbal():
    """Yaw axis through the origin, z down from the damper plate. yaw -> roll -> camera, each node on its axis"""
    ax = V(0, 0, -.036)
    y = M()
    y.lathe([(0, 0), (.0125, 0), (.0135, -.001), (.0135, -.010), (.0125, -.0112), (0, -.0112)][::-1], METAL, (.055, .056, .062), seg=32)
    y.lathe([(.01355, -.0052), (.0138, -.0048), (.0138, -.0036), (.01355, -.0032)], METAL, (.9, .9, .9), 2, seg=32)
    y.tube(spline([(-.004, 0, -.0130), (-.019, 0, -.0135), (-.0290, 0, -.018), (-.0315, 0, -.028), (-.0315, 0, -.036)], 6), .0062, METAL, (.075, .076, .082), flat=.55, wide=(0, 1, 0), seg=14)
    y.cyl((-.0350, 0, -.036), (-.0275, 0, -.036), .0118, METAL, (.055, .056, .062), ch=.0009, seg=32)
    y.screw((-.0350, 0, -.036), (-1, 0, 0), .006, STEEL)
    r = M()
    r.cyl((-.0270, 0, -.036), (-.0215, 0, -.036), .0114, METAL, (.075, .076, .082), ch=.0009, seg=32)
    r.tube(spline([(-.0240, .004, -.036), (-.0240, .020, -.036), (-.0215, .0285, -.036), (-.012, .0310, -.036), (.001, .0310, -.036)], 6), .0060, METAL, (.075, .076, .082), flat=.50, wide=(0, 0, 1), seg=14)
    r.cyl((0, .0265, -.036), (0, .0345, -.036), .0112, METAL, (.055, .056, .062), ch=.0009, seg=32)
    r.lathe([(.0070, 0), (.0070, .0004), (0, .0004)], METAL, (.9, .9, .9), 2, (0, .0345, -.036), frame((0, 1, 0)), 24)
    c = M()
    c.cyl((0, .0205, -.036), (0, .0258, -.036), .0106, METAL, (.075, .076, .082), ch=.0008, seg=28)
    c.rbox((0, 0, -.036), (.036, .041, .031), .0065, PLASTIC, (.055, .056, .060), seg=4)
    c.rbox((-.0182, 0, -.036), (.002, .028, .020), .0008, METAL, (.09, .09, .10))
    for i in range(6):
        c.rbox((-.0196, 0, -.036 + (i - 2.5) * .0032), (.0022, .026, .0011), .0004, METAL, (.09, .09, .10))
    # lens: stepped barrel, coated glass
    c.lathe([(.0148, 0), (.0148, .0030), (.0140, .0036), (.0136, .0036), (.0136, .0095), (.0142, .0100), (.0142, .0140), (.0134, .0148), (.0112, .0148), (.0104, .0118), (.0100, .0090)], METAL, (.030, .030, .034), 0, (.0170, 0, -.036), frame((1, 0, 0)), 36)
    c.lathe([(.01425, 0), (.01425, .0012)], METAL, (.9, .9, .9), 2, (.0288, 0, -.036), frame((1, 0, 0)), 36)
    c.dome((.0262, 0, -.036), (1, 0, 0), .0102, .0030, GLASS, (.030, .016, .045), seg=32, n=7)
    c.rbox((.0178, -.0145, -.0245), (.0018, .0060, .0040), .0008, GLASS, (.02, .004, .006))
    c.quad((.006, 0, -.0202), (0, -.011, 0), (.0024, 0, 0), (.38, .38, .83, .48), DECAL, (.6, .6, .6))
    a = y.object("gim_yaw")
    b = r.object("gim_roll", ax, parent=a)
    d = c.object("gim_cam", ax, parent=b)
    bake([a, b, d], .02)


def build(name, tmp):
    props(); batteries(); escs(); cargo(); gimbal()
