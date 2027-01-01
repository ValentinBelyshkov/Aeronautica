"""Mapping plane of 1.9 m: composite hull, high wing with hinged surfaces, folding propeller. Gear as in core/airframe.gd"""
from air_lib import *
from air_kit import blade

WHITE = (.95, .95, .95)
SEC = {"w": ([-.90, -.895, -.87, -.60, -.35, -.20, -.05, .10, .25, .38, .46, .487, .492], [.006, .012, .017, .025, .036, .053, .074, .083, .080, .066, .050, .0415, .0400]),
       "t": ([-.90, -.895, -.87, -.60, -.35, -.20, -.05, .10, .25, .38, .46, .487, .492], [.050, .056, .062, .070, .076, .085, .0955, .0990, .0870, .0650, .0480, .0415, .0400]),
       "b": ([-.90, -.895, -.87, -.60, -.35, -.20, -.05, .10, .25, .38, .46, .487, .492], [.036, .030, .025, .012, -.008, -.035, -.066, -.082, -.079, -.064, -.048, -.0415, -.0400])}


def hull(u, v):
    x = np.asarray(u, float)
    w, t, b = (interp(*SEC[k], x) for k in "wtb")
    c, s = sup(v, interp([-.9, -.3, .1, .40, .49], [2.0, 2.2, 2.7, 2.3, 2.0], x))
    return np.stack([x, c * w, (t + b) / 2 + s * (t - b) / 2], -1)


def foil(s, t=.12, cam=.035):
    """Airfoil by chord fraction: upper and lower height"""
    s = np.asarray(s, float)
    h = 5 * t * (.2969 * np.sqrt(np.maximum(s, 0)) - .1260 * s - .3516 * s ** 2 + .2843 * s ** 3 - .1015 * s ** 4) + .0012 * s
    c = np.where(s < .4, cam / .16 * (.8 * s - s * s), cam / .36 * (.2 + .8 * s - s * s))
    return c + h, c - h


class Surf:
    """Lifting surface: sections [(span, leading edge point, chord)], thick: unit vector of the thickness"""
    def __init__(s, secs, thick, t=.12, cam=.035):
        s.q = np.array([a[0] for a in secs]); s.le = np.array([a[1] for a in secs], float); s.c = np.array([a[2] for a in secs])
        s.n = np.asarray(thick, float); s.t, s.cam = t, cam

    def at(s, q, f, h):
        le = np.stack([np.interp(q, s.q, s.le[:, k]) for k in range(3)], -1)
        c = np.interp(q, s.q, s.c)
        return le + (c * -np.asarray(f))[..., None] * V(1, 0, 0) + (c * h)[..., None] * s.n

    def loop(s, q, f0, f1, nose):
        """Closed section from chord f0 to f1. nose: round front of a hinged part"""
        k = np.linspace(0, 1, 15)
        x = f0 + (f1 - f0) * (k ** 1.7 if f0 == 0 else k)
        up, lo = foil(x, s.t, s.cam)
        if nose:
            r = (up[0] - lo[0]) / 2
            a = np.linspace(np.pi / 2, -np.pi / 2, 7)[1:-1]
            fx = np.concatenate([x[::-1], f0 - r * np.cos(a), x[1:]]) ; fh = np.concatenate([up[::-1], (up[0] + lo[0]) / 2 + r * np.sin(a), lo[1:]])
            fx = np.insert(fx, len(x) + 5, f0); fh = np.insert(fh, len(x) + 5, lo[0])
        else:
            fx = np.concatenate([x[::-1], x[1:] if f0 == 0 else x]); fh = np.concatenate([up[::-1], lo[1:] if f0 == 0 else lo])
            if f1 < 1:                           # hollow behind, for the nose of the hinged part
                r = (up[-1] - lo[-1]) / 2
                a = np.linspace(-np.pi / 2, np.pi / 2, 7)[1:-1]
                fx = np.concatenate([fx, f1 - r * .9 * np.cos(a)]); fh = np.concatenate([fh, (up[-1] + lo[-1]) / 2 + r * np.sin(a)])
        return fx, fh

    def add(s, m, q0, q1, f0=0.0, f1=1.0, nose=False, paint=None, n=10, caps=(True, True)):
        qs = np.linspace(q0, q1, n)
        rows = []
        for q in qs:
            fx, fh = s.loop(q, f0, f1, nose)
            rows.append(s.at(np.full(len(fx), q), fx, fh))
        k = len(rows[0])
        v = np.concatenate(rows)
        # which way round the loops run decides the sides of the faces
        nn = np.cross(rows[0][1] - rows[0][0], rows[1][0] - rows[0][0])
        flip = nn.dot(s.n) < 0
        fs, ms = [], []
        for i in range(n - 1):
            p = paint((qs[i] + qs[i + 1]) / 2) if paint else (PAINT, WHITE, 1)
            for j in range(k):
                f = [i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j]
                fs.append(f[::-1] if flip else f); ms.append(p)
        for i, on in ((0, caps[0]), (n - 1, caps[1])):
            if on:
                f = [i * k + j for j in range(k)]
                fs.append(f[::-1] if (i == 0) != flip else f); ms.append(ms[0] if i == 0 else ms[-1])
        m.add(v, fs, ms)

    def hinge(s, q0, q1, f):
        up, lo = foil(np.array([f]), s.t, s.cam)
        h = (up + lo) / 2
        return s.at(np.array([q0]), [f], h)[0], s.at(np.array([q1]), [f], h)[0]


def on(d):
    """Axes of a hinged part: Y along the hinge, X forward"""
    x = unit(V(1, 0, 0) - d * d[0])
    return np.stack([x, d, np.cross(x, d)], 1)


def wheel(name, c, r, w, parent=None):
    m = M()
    F = frame((0, 1, 0))
    m.lathe([(r * .60, -w * .36), (r * .72, -w * .48), (r * .88, -w * .46), (r * .97, -w * .30), (r, -w * .12), (r * .985, -w * .10), (r * .985, w * .10), (r, w * .12), (r * .97, w * .30), (r * .88, w * .46), (r * .72, w * .48), (r * .60, w * .36)], SEAT, (.030, .030, .032), 0, c, F, 40)
    m.lathe([(0, -w * .44), (r * .16, -w * .44), (r * .20, -w * .30), (r * .46, -w * .22), (r * .56, -w * .36), (r * .63, -w * .36), (r * .63, w * .36), (r * .56, w * .36), (r * .46, w * .22), (r * .20, w * .30), (r * .16, w * .44), (0, w * .44)], METAL, ALU, 0, c, F, 32)
    for k in range(5):
        for s in (1, -1):
            q = rot((0, 1, 0), 72 * k) @ V(r * .33, s * w * .245, 0)
            m.cyl(np.asarray(c) + q, np.asarray(c) + q + V(0, s * .0006, 0), r * .085, GLASS, BLACK, seg=10)
    for s in (1, -1):
        m.screw(np.asarray(c) + V(0, s * w * .44, 0), (0, s, 0), r * .2, STEEL)
    return m.object(name, c, parent=parent)


def build(name, tmp):
    m = M()

    def skin(u, v):
        if u > .458:
            return PLASTIC, DARK, 0
        if v > .56 and v < .94:
            return GLOSS, (.9, .9, .9), 2
        return PAINT, WHITE, 1
    us = np.concatenate([[-.90, -.895, -.885], np.linspace(-.87, .46, 52), [.470, .480, .487, .492]])
    vs = sorted(set(np.round(np.concatenate([np.linspace(0, 1, 49)[:-1], [.56, .94]]), 5)))
    m.loft(hull, us, vs, skin, gu=[(.458, 0, 1), (.405, .10, .40), (.165, .10, .40), (-.215, 0, 1), (.13, .60, .90), (-.02, .60, .90)],
           gv=[(.10, .165, .405), (.40, .165, .405), (.60, -.02, .13), (.90, -.02, .13), (0, -.87, .458), (.5, -.87, .458)], w=.0007, d=.0012, flip=True)
    e = 1e-3
    for u, v in ((.39, .125), (.39, .375), (.18, .125), (.18, .375), (.285, .115), (.285, .385), (.118, .62), (.118, .88), (-.008, .62), (-.008, .88), (.445, .03), (.445, .47), (.445, .25), (.445, .75)):
        nn = unit(-np.cross(hull(u + e, v) - hull(u - e, v), hull(u, v + e) - hull(u, v - e)))
        m.screw(hull(u, v) - nn * .0006, nn, .0060, STEEL)
    # lettering, slots, marks
    m.patch(hull, (-.19, -.40), (.03, .17), (0, 0, 1, .262), (.05, .05, .055), 1, .0003, (14, 7), fv=True)
    m.patch(hull, (-.40, -.19), (.47, .33), (0, 0, 1, .262), (.05, .05, .055), 1, .0003, (14, 7), fv=True)
    for a, b in ((.045, .085), (.455, .415)):
        m.patch(hull, (.02, .12) if a < .25 else (.02, .12), (a, b), (.475, .59, .99, .77), BLACK, 1, .0003, (10, 5))
    m.patch(hull, (.215, .185), (.285, .215), (.02, .385, .33, .485), (.45, .05, .03), 1, .0003, (10, 6), swap=True)
    # wing: one piece over the hull
    dih = .05
    secs = lambda s: [(0, (.150, 0, .088), .300), (.42, (.150, s * .42, .088 + .42 * dih), .300), (.84, (.118, s * .84, .088 + .84 * dih), .235), (.905, (.104, s * .905, .088 + .905 * dih), .200), (.935, (.080, s * .935, .0885 + .935 * dih), .140), (.948, (.052, s * .948, .090 + .948 * dih), .080)]
    objs = []
    for s, t in ((1, "l"), (-1, "r")):
        w = Surf(secs(s), (0, -s * dih, 1))
        tipc = lambda q: (GLOSS, (.9, .9, .9), 2) if q > .60 and q < .655 or q > .845 else (PAINT, WHITE, 1)
        w.add(m, 0, .440, n=12, caps=(False, True))
        w.add(m, .440, .840, 0, .735, paint=tipc, n=23)
        w.add(m, .840, .948, paint=tipc, n=12)
        a, b = w.hinge(.444, .836, .755)
        al = M(); w.add(al, .444, .836, .755, 1.0, True, tipc, 20)
        d = unit(b - a) * s                      # always to the left: a positive turn lifts the trailing edge
        objs.append(al.object("ail_" + t, a if s > 0 else b, on(d)))
        # horn, rod and servo cover
        q = .63
        lo = w.at(np.array([q]), [.55], foil(np.array([.55]), .12, .035)[1])[0]
        m.rbox(lo + V(.01, 0, -.0015), (.050, .024, .007), .003, PLASTIC, DARK, seg=2)
        hz = w.at(np.array([q]), [.80], foil(np.array([.80]), .12, .035)[1])[0]
        m.tube([lo + V(-.004, 0, -.008), hz + V(0, 0, -.011)], .0009, METAL, STEEL, seg=8)
        m.rbox(lo + V(-.002, 0, -.006), (.005, .0018, .012), .0006, PLASTIC, (.6, .6, .58))
        # panel line between the centre piece and the outer wing, walkway mark
        g = w.at(np.full(15, .30), np.linspace(.02, .98, 15), foil(np.linspace(.02, .98, 15))[0] + .0002)
        m.tube(g, .0005, GLOSS, BLACK, seg=5, cap=False)
        qs, fc = np.meshgrid(np.linspace(.235, .165, 8), np.linspace(.84, .775, 4), indexing="ij")      # read from behind
        if s < 0:
            qs = qs[::-1]
        pt = w.at(qs.ravel(), fc.ravel(), foil(fc.ravel())[0]) + V(0, 0, .0006)
        uv = [(.02 + .31 * i / 7, 1 - (.485 - .10 * j / 3)) for i in range(8) for j in range(4)]
        m.add(pt, [[i * 4 + j, (i + 1) * 4 + j, (i + 1) * 4 + j + 1, i * 4 + j + 1] for i in range(7) for j in range(3)], DECAL, (.45, .05, .03), 1, uv=uv)
        # wing tip lamp
        c = w.at(np.array([.925]), [.03], np.array([.012]))[0]
        m.rbox(c, (.030, .012, .010), .0045, GLOSS, (.85, .85, .84), seg=2)
        m.rbox(c + V(.008, s * .002, 0), (.020, .0125, .0078), .0036, LED, (1.0, .05, .03) if s > 0 else (.04, 1.0, .12), 0, seg=2)
    m.rbox((.0, 0, .086), (.30, .10, .020), .008, PAINT, WHITE, 1, seg=2)          # saddle
    for x in (.09, -.10):
        for y in (.030, -.030):
            m.screw((x, y, .1085 + (.012 if x > 0 else -.002)), (0, 0, 1), .009, STEEL)
    # tail
    hs = {}
    for s, t in ((1, "l"), (-1, "r")):
        w = Surf([(0, (-.715, 0, .050), .175), (.27, (-.745, s * .27, .050), .135), (.305, (-.760, s * .305, .050), .105), (.322, (-.785, s * .322, .050), .062)], (0, 0, 1), .09, 0)
        w.add(m, 0, .322, 0, .60, n=16, caps=(False, True))
        a, b = w.hinge(.022, .318, .625)
        el = M(); w.add(el, .022, .318, .625, 1.0, True, None, 14)
        objs.append(el.object("ele_" + t, a if s > 0 else b, on(unit(b - a) * s)))
    f = Surf([(0, (-.660, 0, .060), .235), (.06, (-.705, 0, .120), .185), (.22, (-.768, 0, .280), .125), (.245, (-.785, 0, .305), .100), (.255, (-.805, 0, .315), .065)], (0, 1, 0), .09, 0)
    f.add(m, 0, .255, 0, .60, paint=lambda q: (GLOSS, (.9, .9, .9), 2) if q > .17 else (PAINT, WHITE, 1), n=20, caps=(False, True))
    a, b = f.hinge(.012, .250, .625)
    ru = M(); f.add(ru, .012, .250, .625, 1.0, True, lambda q: (GLOSS, (.9, .9, .9), 2) if q > .17 else (PAINT, WHITE, 1), 14)
    objs.append(ru.object("rud", a, on(unit(b - a))))
    for p, q in (((-.64, .0262, .050), (-.835, .020, .066)), ((-.64, -.0262, .050), (-.835, -.020, .030))):
        m.tube([V(*p) + V(.05, -np.sign(p[1]) * .002, 0), p, q], .0009, METAL, STEEL, seg=8)
    m.lathe([(0, 0), (.0055, 0), (.0062, .002), (.0050, .009), (0, .011)], LED, (1.0, .95, .9), 0, (-.898, 0, .043), frame((-1, 0, 0)), 18)
    for z, d in ((.0985, 1), (-.0665, -1)):      # strobes
        p = V(-.055 if d > 0 else -.05, 0, z + (.004 if d > 0 else 0))
        m.lathe([(.0120, 0), (.0120, .0015), (.0095, .003)], PLASTIC, DARK, 0, p, frame((0, 0, d)), 26)
        m.dome(p + V(0, 0, d * .002), (0, 0, d), .0092, .0085, LED, (1.0, .95, .9), 1, seg=22)
    # satellite receiver, antennas, speed probe, survey camera
    m.lathe([(.028, 0), (.0285, .003), (.027, .008), (.020, .0115), (.008, .013), (0, .0132)], GLOSS, (.86, .86, .85), 0, (-.155, 0, .0865), None, 34)
    m.tube([(-.30, 0, .077), (-.305, 0, .088), (-.345, 0, .190)], [.0036, .0036, .0020], PLASTIC, DARK, seg=12)
    m.tube([(.085, .58, .118), (.215, .58, .116)], .0030, METAL, ALU, seg=14)
    m.lathe([(.0030, 0), (.0024, .010), (.0015, .010), (.0013, .002)], METAL, ALU, 0, (.215, .58, .116), frame((1, 0, 0)), 14)
    m.lathe([(.030, 0), (.030, .004), (.027, .006), (.022, .006), (.021, .001)], METAL, (.055, .056, .062), 0, (.055, 0, -.0790), frame((0, 0, -1)), 36)
    m.dome((.055, 0, -.0795), (0, 0, -1), .0212, .004, GLASS, (.03, .015, .05), seg=30, n=6)
    # main gear: sprung composite bow, brake, axle
    for s in (1, -1):
        p = spline([(-.060, s * .010, -.0695), (-.061, s * .050, -.0760), (-.068, s * .130, -.1080), (-.078, s * .186, -.1380), (-.080, s * .196, -.1450)], 6)
        m.tube(p, np.linspace(.020, .0115, len(p)), CARBON, flat=.20, wide=(1, 0, 0), seg=14)
        m.rbox((-.080, s * .1975, -.1445), (.018, .008, .020), .002, METAL, (.075, .076, .082))
        m.cyl((-.080, s * .195, -.1450), (-.080, s * .234, -.1450), .0030, METAL, STEEL, seg=12)
        m.lathe([(.018, 0), (.018, .0015), (.008, .0016)], METAL, STEEL, 0, (-.080, s * .203, -.1450), frame((0, s, 0)), 28)
    for x in (-.048, -.074):
        for y in (.016, -.016):
            m.screw((x, y, -.0735), (0, 0, -1), .007, STEEL)
    m.cyl((.350, 0, -.060), (.350, 0, -.084), .0085, METAL, (.075, .076, .082), seg=20)
    # motor and cooling in the nose
    c = V(.478, 0, 0)
    m.lathe([(.0385, 0), (.0380, .0145), (.030, .0150), (.030, .004), (0, .004)], PLASTIC, DARK, 0, c, frame((1, 0, 0)), 44)
    for k in range(10):
        q = rot((1, 0, 0), 36 * k)
        m.rbox(q @ V(.4935, .0340, 0), (.0030, .0060, .0085), .001, GLASS, BLACK, R=q)
    m.lathe([(.0210, 0), (.0215, .001), (.0215, .012), (.0195, .0135), (0, .0135)], METAL, (.055, .056, .062), 0, (.484, 0, 0), frame((1, 0, 0)), 36)
    main = m.object("plane")
    n = M()                                      # nose leg: turns with the rudder
    for s in (1, -1):
        n.tube([(.350, s * .0155, -.096), (.350, s * .0155, -.150)], .0034, METAL, ALU, seg=12)
        n.screw((.350, s * .0172, -.150), (0, s, 0), .007, STEEL)
    n.rbox((.350, 0, -.095), (.016, .040, .009), .0025, METAL, (.075, .076, .082), seg=2)
    n.cyl((.350, 0, -.092), (.350, 0, -.076), .0060, METAL, STEEL, seg=18)
    n.cyl((.350, -.0155, -.150), (.350, .0155, -.150), .0026, METAL, STEEL, seg=12)
    nose = n.object("nose", (.350, 0, -.095))
    ws = [wheel("wheel_n", V(.350, 0, -.1500), .0450, .020, nose), wheel("wheel_l", V(-.080, .2200, -.1400), .0550, .024), wheel("wheel_r", V(-.080, -.2200, -.1400), .0550, .024)]
    # folding propeller, axis = local z
    sp = M()
    sp.lathe([(0, 0), (.0375, 0), (.0395, .0015), (.0395, .006), (.0385, .014), (.0350, .027), (.0285, .040), (.0195, .050), (.009, .0560), (0, .0575)], GLOSS, (.9, .9, .9), 2, seg=44)
    for s in (1, -1):
        sp.rbox((s * .0300, 0, .0150), (.030, .017, .015), .004, PLASTIC, BLACK, seg=2)
        sp.cyl((s * .0240, -.0095, .0150), (s * .0240, .0095, .0150), .0032, METAL, STEEL, seg=14)
    spin = sp.object("spinner")
    bl = M(4)
    R, h = .150, .0240
    o = M(4); blade(o, "two", .55, PLASTIC, (.030, .031, .034), (.80, .80, .78), None, .20, 0, .9)
    v = np.concatenate(o.v) * R - V(h, 0, 0)
    bl.add(v, o.f, [(o.a[i][0], o.a[i][2:], 0) for i in np.cumsum([0] + [len(x) for x in o.f])[:-1]])
    bl.lathe([(0, -.0062), (.0062, -.0062), (.0066, -.0055), (.0066, .0055), (.0062, .0062), (0, .0062)], PLASTIC, (.030, .031, .034), 0, (0, 0, 0), frame((0, 1, 0)), 20)
    fold = bl.object("fold_blade", sharp=45)
    mark("plane_prop", (.497, 0, 0)); mark("plane_fold", (h, 0, .0150))
    bake([main, nose, *objs, *ws], .10)
    bake([spin], .03); bake([fold], .03)
