"""Folding frames of round carbon tubes: camera quad 17 inch, hexas 10, 18, 30 inch, octo 18 inch. z = 0 is the axis of the arms"""
from air_lib import *

#        centre-motor, arms, tube radius, height above the ground, motor plate radius
FRAMES = {"q17": (.350, 4, .0100, .1470, .027), "h10": (.275, 6, .0080, .1155, .022), "h18": (.500, 6, .0125, .2100, .038), "h30": (.825, 6, .0200, .3465, .050), "o18": (.650, 8, .0125, .2730, .038)}
SHELL = (.92, .92, .92)


def arm_end(m, q, R, rt, rp, front, lamp=1.0):
    """Clamp, motor plate and lamp at the end of an arm along local x"""
    f = lambda x, y, z: q @ V(x, y, z)
    w = rp * 1.25
    for s in (1, -1):                            # two halves of the clamp
        m.rbox(f(R, 0, s * rt * .62), (w * 1.5, rt * 2.75, rt * 1.12), rt * .28, METAL, (.055, .056, .062), R=q, seg=2)
    for x in (-.58, .58):
        for y in (1, -1):
            m.screw(f(R + x * w, y * rt * 1.12, rt * 1.18), (0, 0, 1), rt * .42, STEEL, 8)
            m.screw(f(R + x * w, y * rt * 1.12, -rt * 1.18), (0, 0, -1), rt * .42, STEEL, 8)
    m.plate(circle(R, 0, rp, 36), [circle(R, 0, rp * .22, 12)] + [slot((R + np.cos(a) * rp * .52, np.sin(a) * rp * .52), (R + np.cos(a) * rp * .62, np.sin(a) * rp * .62), rp * .06) for a in np.radians([0, 90, 180, 270])], rt * 1.20, rt * .22, ch=.0006, T=lambda v: v @ q.T)
    m.cyl(f(R + w * .73, 0, 0), f(R + w * .88, 0, 0), rt * 1.05, PLASTIC, DARK, seg=20)
    # position lamp under the motor
    c = (1.0, .06, .03) if front else (.04, 1.0, .12)
    m.lathe([(0, -rt * .85), (rt * .80, -rt * .85), (rt * .95, -rt * .70), (rt * .95, 0), (0, 0)], PLASTIC, (.65, .65, .64), 0, f(R, 0, -rt * 1.18), None, 20)
    m.lathe([(0, -rt * .55), (rt * .35, -rt * .50), (rt * .62, -rt * .30), (rt * .72, 0), (0, 0)], LED, c, 0, f(R, 0, -rt * 1.18 - rt * .83), None, 18)


def fold_joint(m, q, x, rt):
    """Hinge of a folding arm with its lock ring"""
    f = lambda a, b, c: q @ V(a, b, c)
    X = q @ V(1, 0, 0)
    F = frame(X, (0, 0, 1))
    m.lathe([(rt * 1.02, 0), (rt * 1.45, 0), (rt * 1.55, rt * .12), (rt * 1.55, rt * 1.5), (rt * 1.35, rt * 1.7), (rt * 1.02, rt * 1.7)], METAL, (.055, .056, .062), 0, f(x, 0, 0), F, 26)
    m.lathe([(rt * 1.05, 0), (rt * 1.62, 0), (rt * 1.72, rt * .10), (rt * 1.72, rt * .50), (rt * 1.62, rt * .60), (rt * 1.72, rt * .70), (rt * 1.72, rt * 1.10), (rt * 1.62, rt * 1.2), (rt * 1.05, rt * 1.2)], METAL, (.9, .9, .9), 2, f(x + rt * 1.9, 0, 0), F, 26)
    m.lathe([(rt * 1.02, 0), (rt * 1.40, 0), (rt * 1.46, rt * .1), (rt * 1.30, rt * 1.3), (rt * 1.02, rt * 1.3)], METAL, (.055, .056, .062), 0, f(x + rt * 3.2, 0, 0), F, 26)
    m.cyl(f(x + rt * .8, rt * 1.35, -rt * 1.3), f(x + rt * .8, rt * 1.35, rt * 1.3), rt * .55, METAL, (.075, .076, .082), seg=14)
    m.screw(f(x + rt * .8, rt * 1.35, rt * 1.3), (0, 0, 1), rt * .7, STEEL)
    m.rbox(f(x + rt * .8, -rt * 1.5, 0), (rt * 1.3, rt * .5, rt * .9), rt * .15, METAL, (.075, .076, .082), R=q)


def big(name, R, n, rt, gear, rp):
    m = M(1.0 if R < .4 else 1.6)
    br = .30 * R
    S = br / .15
    tp = max(.0015, .0022 * S ** .5)
    zg = rt * 1.12                               # plates touch the clamps
    front = {}
    ang = [360 * (i + .5) / n for i in range(n)]
    # hull of plates: flat before every arm
    pts = []
    for a in ang:
        for d in (-1, 1):
            t = np.radians(a)
            hw = min(br * np.sin(np.pi / n) * .80, rt * 3.4)
            pts.append((np.cos(t) * br * 1.02 - np.sin(t) * d * hw, np.sin(t) * br * 1.02 + np.cos(t) * d * hw))
    hull = fillet(pts, br * .06, 3)
    cut = [circle(*(rot((0, 0, 1), a + 180 / n)[:2, 0] * br * .70), br * (.13 if n < 8 else .09), 16) for a in ang]
    m.plate(hull, cut, zg, tp, ch=.0005)
    m.plate(hull, cut + [circle(0, 0, br * .16, 20)], -zg - tp, tp, ch=.0005)
    for i, a in enumerate(ang):
        q = rot((0, 0, 1), a)
        f = lambda x, y, z: q @ V(x, y, z)
        fr = np.cos(np.radians(a)) > .01
        x1 = br * 1.10
        m.tube([f(br * .42, 0, 0), f(x1 + rt * 1.2, 0, 0)], rt * .94, CARBON, seg=22)
        m.tube([f(x1 + rt * 1.2, 0, 0), f((x1 + R) / 2, 0, 0), f(R + rp * .9, 0, 0)], rt, CARBON, seg=24)
        for x in (.56, .90):                     # clamps between the plates
            w = br * .085
            for s in (1, -1):
                m.rbox(f(x * br, 0, s * rt * .57), (w, rt * 3.3, rt * 1.08), rt * .20, METAL, (.075, .076, .082), R=q)
            for y in (1, -1):
                m.screw(f(x * br, y * rt * 1.3, zg + tp), (0, 0, 1), .0055 * S ** .5); m.screw(f(x * br, y * rt * 1.3, -zg - tp), (0, 0, -1), .0055 * S ** .5)
        fold_joint(m, q, x1, rt)
        arm_end(m, q, R, rt, rp, fr)
        for y in (-1, 0, 1):                     # motor leads go down into the tube
            m.wire([f(R - rp * .9, y * rt * .30, rt * 1.5), f(R - rp * 1.35, y * rt * .28, rt * 1.35), f(R - rp * 1.75, y * rt * .22, rt * .85)], rt * .13, (.02, .02, .022), 4, 6)
        m.lathe([(rt * .5, 0), (rt * .42, rt * .16), (0, rt * .16)], PLASTIC, BLACK, 0, f(R - rp * 1.72, 0, rt * .93), None, 14)
        if R > .3:                               # reflective band and number
            x = .62 * R
            m.lathe([(rt * 1.012, 0), (rt * 1.012, .030 * S)], GLOSS, (.9, .9, .9), 2, f(x, 0, 0), frame(q @ V(1, 0, 0), (0, 0, 1)), 24)
    zt = zg + tp
    # spacers between the plates
    for a in ang:
        p = rot((0, 0, 1), a + 180 / n) @ V(br * .90, 0, 0)
        m.cyl(p - V(0, 0, zg), p + V(0, 0, zg), .0035 * S ** .5, METAL, (.9, .9, .9), 2, seg=12)
    # canopy over the autopilot: nose of the body
    x0, x1, W, H = br * .22, br * 1.16, br * .47, max(br * .36, .036)
    k = .62

    def P(u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        t = np.clip((u - k) / (1 - k), 0, 1) * np.pi / 2
        x = np.where(u < k, x0 + (x1 - x0) * .62 * u / k, x0 + (x1 - x0) * (.62 + .38 * np.sin(t)))
        s = np.where(u < k, 1 - .10 * (1 - u / k) ** 2, np.maximum(np.cos(t), .02) ** .8)
        c, z = sup(v, 3.0)
        h = np.where(z > 0, H * s ** .75 * (1 - .10 * (1 - np.clip(u / k, 0, 1))), H * .10)
        return np.stack([x, c * W * s, zt + H * .10 + z * h], -1)

    def skin(u, v):
        if v > .5 or v < .035 or v > .465:
            return PLASTIC, DARK, 0
        if .150 < v < .172 or .328 < v < .350:
            return GLOSS, (.9, .9, .9), 2
        return PAINT, SHELL, 1
    us = np.concatenate([np.linspace(0, k, 9), k + (1 - k) * np.linspace(0, 1, 13)[1:]])
    vs = sorted(set(np.round(np.concatenate([np.linspace(0, .5, 33), np.linspace(.5, 1, 9)[:-1], [.035, .465, .150, .172, .328, .350]]), 4)))
    g = .0011 * S ** .5
    m.loft(P, us, vs, skin, gu=[(.16, .06, .44), (.52, .06, .44)], gv=[(.10, .16, .52), (.40, .16, .52)], w=g, d=g * 1.3, flip=True)
    m.patch(P, (.24, .46), (.295, .205), (0, 0, 1, .262), off=.0003, swap=True, n=(14, 22))
    for v0, v1 in ((.055, .095), (.405, .445)):  # air slots
        m.patch(P, (.22, .46), (v0, v1), (.475, .59, .99, .77), BLACK, off=.0003, n=(10, 5))
    for u, v in ((.19, .125), (.19, .375), (.49, .125), (.49, .375)):
        e = 1e-3
        p = P(u, v); nn = np.cross(P(u + e, v) - P(u - e, v), P(u, v + e) - P(u, v - e))
        m.screw(p + unit(nn) * .0002, nn if nn[2] > 0 else -nn, .0055 * S ** .5)
    # front camera in the nose
    c = P(.86, .25) * V(1, 0, 0) + V(0, 0, zt + H * .42)
    r = .0085 * S ** .4
    m.cyl(c - V(r * 1.5, 0, 0), c + V(r * 1.4, 0, 0), r * 1.45, PLASTIC, DARK, seg=26, ch=r * .2)
    m.lathe([(r * 1.1, 0), (r * 1.1, r * .5), (r * 1.0, r * .6), (r * .85, r * .6), (r * .75, r * .2)], METAL, (.03, .03, .034), 0, c + V(r * 1.35, 0, 0), frame((1, 0, 0)), 26)
    m.dome(c + V(r * 1.5, 0, 0), (1, 0, 0), r * .80, r * .28, GLASS, (.03, .015, .05), seg=24, n=6)
    # battery tray on rails
    L_ = br * .86
    m.rbox((-br * .38, 0, zt + .0020), (L_ * 2 * .62, br * .52, .0030), .001, WEB, (.05, .05, .055))
    for s in (1, -1):
        m.rbox((-br * .38, s * br * .31, zt + .003 * S), (L_ * 1.3, .007 * S, .006 * S), .0012, METAL, (.075, .076, .082))
        for x in (-.85, -.38, .08):
            m.screw((br * x, s * br * .31, zt + .006 * S), (0, 0, 1), .005 * S ** .5, STEEL)
    # satellite receiver on a folding mast
    p = V(-br * .30, br * .74, zt)
    hm = max(.075, .085 * S)
    m.cyl(p, p + V(0, 0, .006 * S), .013 * S ** .6, METAL, (.055, .056, .062), seg=22)
    m.rbox(p + V(0, 0, .012 * S), (.012 * S ** .6, .010 * S ** .6, .016 * S), .002, METAL, (.9, .9, .9), 2)
    m.tube([p + V(0, 0, .012 * S), p + V(0, 0, hm)], .0042 * S ** .5, CARBON, seg=14)
    rg = .030 if S > .8 else .023
    m.lathe([(0, 0), (rg * .30, 0), (rg * .9, .004), (rg, .006), (rg, .0085, (PLASTIC, DARK, 0)), (rg * .985, .0092), (rg, .0100), (rg * .98, .0145), (rg * .80, .0178), (rg * .4, .0192), (0, .0196)], GLOSS, (.86, .86, .85), 0, p + V(0, 0, hm), None, 36)
    m.quad(p + V(0, 0, hm + .0199), (rg * .30, 0, 0), (0, rg * .30, 0), (.70, .80, .96, .96), DECAL, (.6, .05, .03), 0)
    # radio antennas behind
    for s in (1, -1):
        p = V(-br * .84, s * br * .34, -zg)
        d = unit((-.45, s * .30, -.9 if gear > .2 else -.55))
        ln = min(.115 * S ** .3, gear * .62)
        m.cyl(p - V(0, 0, tp), p + V(0, 0, .004) - V(0, 0, tp + .010), .0045, METAL, (.75, .52, .16), seg=6)
        m.tube([p - V(0, 0, tp + .006), p - V(0, 0, tp + .011) + d * .006, p - V(0, 0, tp + .010) + d * ln], [.0042, .0042, .0034], PLASTIC, DARK, seg=12)
    # power unit, ranging and flow sensors, mounting rails below
    zb = -zg - tp
    bx = V(br * .34, 0, zb - .010 * S)
    m.rbox(bx, (br * .50, br * .50, .020 * S), .003 * S, METAL, (.055, .056, .062), seg=2)
    for i in range(9):
        m.rbox(bx + V(0, (i - 4) * br * .052, -.012 * S), (br * .46, br * .012, .007 * S), .0006, METAL, (.055, .056, .062))
    p = V(br * .74, 0, zb)
    m.rbox(p - V(0, 0, .008), (.020, .036, .016), .003, PLASTIC, DARK, seg=2)
    for y in (.0095, -.0095):
        m.lathe([(.0075, 0), (.0075, .002), (.0062, .0024), (.0058, .0006), (0, .0008, (GLASS, (.03, .01, .012), 0))], PLASTIC, BLACK, 0, p + V(0, y, -.016), frame((0, 0, -1)), 20)
    for s in (1, -1):
        m.tube([(-br * .85, s * br * .30, zb - .012 * S), (br * .12, s * br * .30, zb - .012 * S)], .0045 * S ** .7, CARBON, seg=14)
        for x in (-.72, -.02):
            m.rbox((br * x, s * br * .30, zb - .008 * S), (.012 * S ** .7, .016 * S ** .7, .020 * S), .002, METAL, (.075, .076, .082))
    # looms: from the power unit to the arms
    for i, a in enumerate(ang):
        q = rot((0, 0, 1), a)
        for s, cc in ((1, (.55, .012, .012)), (-1, (.014, .014, .015))):
            o = q @ V(br * .46, s * rt * .3, 0)
            m.wire([V(br * .15, 0, zb * .55) + q @ V(br * .10, s * rt * .2, 0), q @ V(br * .30, s * rt * .35, zb * .30), o], .0016 * S ** .6, cc, 4, 6)
    # legs
    yf, zf = .55 * R, -gear + rt * .95
    legs = [0.0] if R < .8 else [-.32 * br, .32 * br]
    for s in (1, -1):
        for x in legs:
            top = V(x, s * br * .66, zb)
            foot = V(x * 1.6, s * yf, zf)
            d = unit(foot - top)
            m.rbox(top + d * rt * .8, (rt * 3.4, rt * 3.0, rt * 2.6), rt * .4, METAL, (.055, .056, .062), R=frame(d, (1, 0, 0)), seg=2)
            m.lathe([(rt * .8, 0), (rt * 1.25, 0), (rt * 1.25, rt * 1.1), (rt * 1.1, rt * 1.3), (rt * .8, rt * 1.3)], METAL, (.9, .9, .9), 2, top + d * rt * 2.0, frame(d), 22)
            m.tube([top + d * rt, (top + foot) / 2, foot], rt * .78, CARBON, seg=20)
            m.tube([foot - V(rt * 2.4, 0, 0), foot + V(rt * 2.4, 0, 0)], rt * 1.12, PLASTIC, DARK, seg=20)
            m.tube([foot - d * rt * 3.0, foot], rt * 1.05, PLASTIC, DARK, seg=20)
            for t in (-1.7, 1.7):
                m.screw(foot + V(t * rt, s * rt * 1.08, 0), (0, s, 0), rt * .5, STEEL, 8)
        a = V(-.50 * R, s * yf, zf); b = V(.50 * R, s * yf, zf)
        m.tube([a, V(0, s * yf, zf), b], rt * .78, CARBON, seg=20)
        for p, t in ((a, -1), (b, 1)):
            m.tube([p, p - V(t * .16 * R, 0, 0)], rt * .945, SEAT, (.045, .045, .05), seg=20)       # foam
            m.dome(p, (t, 0, 0), rt * .95, rt * .5, PLASTIC, DARK, seg=18)
    o = m.object(name)
    mark(name + "_seat", (0, 0, rt * 1.42)); mark(name + "_bat", (-br * .38, 0, zt + .0036)); mark(name + "_load", (-br * .30, 0, zb - .018 * S))
    mark(name + "_esc", (R - rp * 1.25 - rt * 3.2 - .03 * S ** .8, 0, -rt * .98)); mark(name + "_gim", (br * .62, 0, zb - .024)); mark(name + "_cam", c + V(r * 2.2, 0, 0))
    bake([o], .06 * S)


def build(name, tmp):
    big(name, *FRAMES[name])
