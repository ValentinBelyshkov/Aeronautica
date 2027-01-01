"""Machines that lift a person: tube frame, seat, roll hoop, skids, nose fairing. z = 0 is the axis of the arms, the ground is at -0.75"""
from air_lib import *
from air_big import arm_end, fold_joint

FRAMES = {"h63": (1.8, 6, .72), "o63": (2.25, 8, .80)}
FRAME = (.055, .056, .062)
FLOOR = -.63


def node(m, p, r, d=(0, 0, 1)):
    """Welded joint of tubes"""
    m.lathe([(0, -r), (r * .5, -r * .87), (r * .87, -r * .5), (r, 0), (r * .87, r * .5), (r * .5, r * .87), (0, r)], PAINT, FRAME, 0, p, frame(d), 18)


def nose(u, v):
    """Fairing over the feet, u from the open back to the tip"""
    u = np.asarray(u, float)
    t = np.clip((u - .45) / .55, 0, 1) * np.pi / 2
    x = np.where(u < .45, .30 + .36 * u / .45, .66 + .36 * np.sin(t))
    s = np.where(u < .45, 1 - .06 * (u / .45) ** 2, .94 * np.maximum(np.cos(t), .03) ** .75)
    c, z = sup(v, 3.2)
    mid = -.375 - .05 * np.clip((x - .5) / .5, 0, 1)
    return np.stack([x, c * .345 * s, mid + np.where(z > 0, z * .285 * s, z * .270 * s ** .8)], -1)


def build(name, tmp):
    R, n, rr = FRAMES[name]
    rt, rp = .0450, .1050
    m = M(3)
    ang = [360 * (i + .5) / n for i in range(n)]
    P = lambda a, r, z=0.0: V(np.cos(np.radians(a)) * r, np.sin(np.radians(a)) * r, z)
    tube = lambda *p, r=.019, k=5: m.tube(spline(p, k) if len(p) > 2 else p, r, PAINT, FRAME, seg=14)
    # upper ring, keel, posts
    for i, a in enumerate(ang):
        b = ang[(i + 1) % n]
        tube(P(a, rr), P(b, rr), r=.024)
        node(m, P(a, rr), .034)
    K = [V(.50, .40, -.665), V(-.50, .40, -.665), V(-.50, -.40, -.665), V(.50, -.40, -.665)]
    for i in range(4):
        tube(K[i], K[(i + 1) % 4], r=.021)
        node(m, K[i], .028)
    tube(V(0, .40, -.665), V(0, -.40, -.665)); tube(V(-.50, 0, -.665), V(.50, 0, -.665))
    for a in ang:
        p = P(a, rr)
        k = V(np.clip(p[0], -.50, .50), .40 * np.sign(p[1]), -.665)
        tube(p, k)
        j = P(a, rr + (R - rr) * .36, -rt * 1.1)
        tube(k, j, r=.016)
        node(m, j, .024)
    # arms
    for a in ang:
        q = rot((0, 0, 1), a)
        f = lambda x, y, z: q @ V(x, y, z)
        front = np.cos(np.radians(a)) > .01
        m.tube([f(rr - .02, 0, 0), f(rr + .30, 0, 0)], rt * .95, CARBON, seg=26)
        m.tube([f(rr + .30, 0, 0), f((R + rr) / 2, 0, 0), f(R + rp * .9, 0, 0)], rt, CARBON, seg=28)
        for y in (1, -1):                        # gussets at the ring
            m.plate(fillet([(-.02, -.075), (.13, -.035), (.13, .035), (-.02, .075), (-.075, .03), (-.075, -.03)], .015), [circle(0, 0, .018, 14)], 0, .006, METAL, (.075, .076, .082), T=lambda v: (np.stack([v[:, 0] + rr, v[:, 1], v[:, 2] + (rt * 1.02 if y > 0 else -rt * 1.02 - .006)], 1)) @ q.T)
            for x, z in ((.10, .02), (.10, -.02), (-.05, .02), (-.05, -.02)):
                m.screw(f(rr + x, z, y * (rt * 1.02 + .006)), (0, 0, y), .012, STEEL)
        fold_joint(m, q, rr + .17, rt)
        x0, x1 = rr + .17 + rt * 5.2, rr + (R - rr) * .36 - .04
        if x1 - x0 > .05:
            m.lathe([(rt * 1.01, 0), (rt * 1.06, .004), (rt * 1.06, x1 - x0 - .004), (rt * 1.01, x1 - x0)], PAINT, (.95, .95, .95), 1, f(x0, 0, 0), frame(q @ V(1, 0, 0), (0, 0, 1)), 30)
        m.lathe([(rt * 1.01, 0), (rt * 1.03, .002), (rt * 1.03, .058), (rt * 1.01, .060)], GLOSS, (.9, .9, .9), 2, f(R - .62, 0, 0), frame(q @ V(1, 0, 0), (0, 0, 1)), 30)
        arm_end(m, q, R, rt, rp, front)
        for y in (-1, 0, 1):
            m.wire([f(R - .10, y * .014, rt * 1.5), f(R - .17, y * .013, rt * 1.45), f(R - .215, y * .010, rt * .85)], .0060, (.02, .02, .022), 3, 6)
            m.wire([f(R - .215, y * .016, -rt * .9), f(R - .25, y * .016, -rt * 1.25), f(R - .30, y * .018, -rt * 1.25)], .0055, (.02, .02, .022), 3, 6)
        m.wire([f(R - .46, .012, -rt * 1.05), f((R + rr) / 2 + .1, .012, -rt * 1.10), f(rr + .30, .012, -rt * 1.10), f(rr + .02, .012, -rt * 1.3)], .0065, (.55, .012, .012), 3, 6)
        m.wire([f(R - .46, -.012, -rt * 1.05), f((R + rr) / 2 + .1, -.012, -rt * 1.10), f(rr + .30, -.012, -rt * 1.10), f(rr + .02, -.012, -rt * 1.3)], .0065, (.014, .014, .015), 3, 6)
        for x in np.linspace(rr + .32, R - .52, 4):
            m.tube(np.array([f(x, np.cos(t) * rt * 1.04, np.sin(t) * rt * 1.04 - (.012 if np.sin(t) < -.7 else 0)) for t in np.linspace(0, TAU, 21)]), .006, WEB, (.05, .05, .055), flat=.25, wide=q @ V(1, 0, 0), seg=6, cap=False)
    # skids
    for s in (1, -1):
        y = s * .95
        m.tube(spline([(-1.00, y, -.722), (-.80, y, -.728), (0, y, -.728), (.80, y, -.728), (.98, y, -.700), (1.08, y, -.630)], 5), .022, METAL, (.075, .076, .082), seg=16)
        for x in (-.55, .55):
            m.tube([(x - .10, y, -.728), (x + .10, y, -.728)], .0235, SEAT, (.03, .03, .032), seg=16)
            m.tube(spline([(x * .9, s * .40, -.655), (x * .93, s * .60, -.640), (x * .98, s * .82, -.668), (x, y, -.722)], 7), .021, METAL, (.075, .076, .082), seg=14)
            m.rbox((x, y, -.722), (.075, .060, .050), .010, METAL, FRAME, seg=2)
    # floor
    m.plate(fillet([(.52, .41), (-.52, .41), (-.52, -.41), (.52, -.41)], .03), [], FLOOR - .012, .012, CARBON, (1, 1, 1), ch=.001)
    for x in np.arange(-.02, .47, .080):         # foot grips
        for y in np.arange(-.30, .31, .075):
            m.rbox((x, y + (.03 if round(x / .080) % 2 else 0), FLOOR + .001), (.032, .010, .003), .0014, METAL, ALU, R=rot((0, 0, 1), 45 if round(y / .075) % 2 else -45))
    # seat
    sx, st = -.20, -.235                         # under the hips, top of the cushion
    A = rot((0, 1, 0), 4)
    sb = (.045, .046, .050)
    m.k = 1
    m.rbox((sx + .03, 0, st - .035), (.46, .36, .075), .030, SEAT, sb, R=A, seg=3)
    for s in (1, -1):
        m.rbox((sx + .02, s * .205, st - .010), (.44, .070, .115), .032, SEAT, (.9, .9, .9), 2, R=A, seg=3)
    B = rot((0, 1, 0), -13)
    bc = V(sx - .215, 0, st + .31)
    m.rbox(bc, (.075, .34, .62), .034, SEAT, sb, R=B, seg=3)
    for s in (1, -1):
        m.rbox(bc + B @ V(.022, s * .190, -.03), (.115, .070, .50), .033, SEAT, (.9, .9, .9), 2, R=B, seg=3)
    m.rbox(bc + B @ V(.015, 0, .385), (.085, .25, .150), .036, SEAT, sb, R=B, seg=3)
    m.k = 1.5
    m.rbox(bc + B @ V(-.050, 0, .02), (.030, .44, .74), .014, CARBON, R=B, seg=2)
    m.rbox((sx + .01, 0, st - .085), (.48, .46, .030), .012, CARBON, R=A, seg=2)
    for s in (1, -1):
        m.k = 2
        m.tube([bc + B @ V(.044, s * .075, y) for y in (.33, .1, -.12, -.30)] + [V(sx + .06, s * .11, st + .006), V(sx + .12, s * .20, st + .040)], .024, WEB, (.05, .05, .055), flat=.05, wide=(0, 1, 0), seg=8)
        m.k = 3
        m.rbox(bc + B @ V(.048, s * .075, .03), (.008, .060, .035), .003, METAL, STEEL, R=B)
        for x in (-.16, .17):
            tube(V(sx + x, s * .19, st - .09), V(sx + x * 1.25, s * .21, FLOOR), r=.014)
        # arm rests with sticks
        tube(V(sx - .17, s * .285, st + .02), V(sx - .17, s * .285, st + .20), V(sx - .05, s * .285, st + .235), V(sx + .24, s * .285, st + .235), r=.013)
        tube(V(sx + .14, s * .285, st + .235), V(sx + .14, s * .285, FLOOR), r=.013)
        m.rbox((sx + .04, s * .285, st + .262), (.26, .075, .035), .015, SEAT, sb, seg=3)
        m.rbox((sx + .235, s * .285, st + .255), (.085, .075, .050), .012, PLASTIC, DARK, seg=2)
        m.lathe([(0, 0), (.026, 0), (.024, .010), (.017, .020), (.012, .030), (.013, .045), (.017, .075), (.018, .105), (.014, .120), (0, .124)], SEAT, (.03, .03, .032), 0, (sx + .235, s * .285, st + .280), None, 22)
        m.cyl((sx + .249, s * .285, st + .385), (sx + .256, s * .285, st + .387), .006, GLOSS, (.7, .02, .02), seg=12)
    # roll hoop and braces
    hoop = [V(-.42, s * y, z) for s, y, z in ((1, .40, -.665), (1, .41, -.30), (1, .42, .10), (1, .42, .48), (1, .36, .72), (1, .18, .835), (1, 0, .855), (-1, .18, .835), (-1, .36, .72), (-1, .42, .48), (-1, .42, .10), (-1, .41, -.30), (-1, .40, -.665))]
    tube(*hoop, r=.024, k=5)
    back = P(ang[n // 2 - 1], rr)
    for s in (1, -1):
        tube(V(-.43, s * .30, .775), V(-.58, s * .30, .42), V(back[0], s * abs(back[1]), .01), r=.019)
    tube(V(-.425, .42, .22), V(-.425, -.42, .22), r=.016)
    # rescue parachute, strobe and receivers on top
    c = V(-.555, 0, .065)
    m.lathe([(0, 0), (.080, 0), (.088, .006), (.088, .030), (.085, .034), (.085, .255), (.092, .258), (.092, .285), (.084, .296), (0, .300)], GLOSS, (.9, .9, .9), 2, c, None, 40)
    for z in (.07, .20):
        m.lathe([(.086, 0), (.0885, .001), (.0885, .019), (.086, .020)], METAL, STEEL, 0, c + V(0, 0, z), None, 40)
        m.rbox(c + V(.105, 0, z + .01), (.055, .050, .022), .004, METAL, FRAME)
    m.rbox((-.462, 0, .175), (.030, .060, .30), .006, METAL, FRAME, seg=2)
    m.lathe([(.030, 0), (.030, .008), (.024, .012)], PLASTIC, DARK, 0, (-.42, 0, .876), None, 26)
    m.dome((-.42, 0, .886), (0, 0, 1), .023, .030, LED, (1.0, .95, .9), 1, seg=24)
    for s in (1, -1):
        p = V(-.435, s * .27, .800)
        m.lathe([(0, 0), (.020, 0), (.046, .004), (.050, .008), (.050, .012, (PLASTIC, DARK, 0)), (.049, .013), (.050, .0145), (.048, .022), (.038, .028), (.018, .030), (0, .0305)], GLOSS, (.86, .86, .85), 0, p + V(0, 0, .018), None, 40)
    # battery deck
    dk = -.512
    m.plate(fillet([(-.47, .235), (-.90, .235), (-.90, -.235), (-.47, -.235)], .02), [], dk, .012, CARBON, ch=.001)
    for s in (1, -1):
        tube(V(-.50, s * .22, dk - .012), V(-.885, s * .22, dk - .012), r=.016)
        tube(V(-.885, s * .22, dk - .012), V(-.50, s * .22, -.665), r=.013)
        m.tube([(-.50, s * .255, dk + .20), (-.885, s * .255, dk + .20)], .010, PAINT, FRAME, seg=10)
        for x in (-.50, -.885):
            tube(V(x, s * .225, dk), V(x, s * .255, dk + .20), r=.010)
    # nose fairing
    w = lambda u, v: (GLOSS, (.9, .9, .9), 2) if (.02 < v < .055 or .445 < v < .48) and u < .40 else (PLASTIC, DARK, 0) if .58 < v < .92 and u < .66 else (PAINT, (.95, .95, .95), 1)
    us = np.concatenate([np.linspace(0, .45, 9), .45 + .55 * np.linspace(0, 1, 17)[1:]])
    vs = sorted(set(np.round(np.concatenate([np.linspace(0, 1, 49)[:-1], [.02, .055, .445, .48, .58, .92]]), 4)))
    m.loft(nose, us, vs, w, caps=(False, True), gu=[(.40, 0, 1), (.66, 0, 1)], gv=[(.10, .40, .66), (.40, .40, .66), (0, 0, .97), (.5, 0, .97)], w=.0022, d=.004, flip=True)
    inner = lambda u, v: nose(u, v) * V(1, .972, 1) + V(-.002, 0, 0) + (np.asarray(nose(u, v)) - V(0, 0, -.40)) * V(0, 0, -.028)
    m.loft(inner, us, vs[::2], PLASTIC, DARK, 0, caps=(False, False))
    edge = nose(np.zeros(49), np.linspace(0, 1, 49))
    m.tube(edge, .008, SEAT, (.03, .03, .032), seg=8, cap=False)
    m.patch(nose, (.34, .05), (.065, .185), (0, 0, 1, .262), (.05, .05, .055), 1, .0016, (34, 14), fv=True)
    m.patch(nose, (.05, .34), (.435, .315), (0, 0, 1, .262), (.05, .05, .055), 1, .0016, (34, 14), fv=True)
    e = 1e-3
    for u in (.43, .55, .63):
        for v in (.085, .415):
            nn = unit(-np.cross(nose(u + e, v) - nose(u - e, v), nose(u, v + e) - nose(u, v - e)))
            m.screw(nose(u, v), nn, .011, STEEL)
    for s in (1, -1):                            # landing lights
        p = nose(.80, .25 - s * .19) + V(.004, 0, -.02)
        d = unit((1, s * .25, -.05))
        m.lathe([(.036, -.012), (.036, .006), (.032, .008), (.029, .003)], METAL, FRAME, 0, p, frame(d), 30)
        m.dome(p + d * .001, d, .030, .006, LED, (.55, .55, .6), 0, seg=28)
    c = nose(.95, .25) * V(1, 0, 0) + V(-.005, 0, -.40)
    m.cyl(c - V(.03, 0, 0), c + V(.022, 0, 0), .024, PLASTIC, DARK, seg=30)
    m.dome(c + V(.020, 0, 0), (1, 0, 0), .015, .006, GLASS, (.03, .015, .05), seg=26, n=6)
    # display on a stalk
    T = rot((0, 1, 0), -28)
    p = V(.47, 0, .045)
    tube(V(.52, 0, -.10), V(.515, 0, -.03), p + T @ V(.02, 0, 0), r=.012)
    m.rbox(p, (.018, .300, .190), .008, PLASTIC, DARK, R=T, seg=2)
    m.quad(p + T @ V(-.0095, 0, 0), T @ V(0, -.138, 0), T @ V(0, 0, .083), (.03, .03, .97, .97), GLASS, (.02, .05, .07))
    for i, (y, z, w_, h_, cc) in enumerate(((.075, .035, .050, .032, (.05, .55, .75)), (-.045, .045, .070, .018, (.10, .75, .30)), (-.045, .005, .070, .010, (.85, .55, .08)), (.075, -.045, .050, .020, (.5, .55, .6)), (-.045, -.045, .070, .022, (.05, .30, .55)))):
        m.quad(p + T @ V(-.0100, y, z), T @ V(0, -w_, 0), T @ V(0, 0, h_), (.07, .31, .95, .355) if i in (1, 2) else (.02, .385, .33, .485) if i == 3 else (.70, .80, .96, .96), DECAL, cc)
    o = m.object(name)
    mark(name + "_seat", (0, 0, rt * 1.42)); mark(name + "_bat", (-.690, 0, dk + .012)); mark(name + "_load", (sx + .03, 0, st)); mark(name + "_man", (sx - .03, 0, FLOOR))
    mark(name + "_esc", (R - .38, 0, -rt * 1.0)); mark(name + "_cam", c + V(.05, 0, 0))
    bake([o], .30)
    o.data.name = o.name = "full"
    reduce(o, name, 60000, 0, 38)
    bpy.data.objects.remove(o)
    # what the passenger looks like to the sun: a few thin pieces inside his body, from his feet up
    b = M(1)
    for p, r in (([(-.09, 0, .50), (-.13, 0, .78), (-.15, 0, 1.00)], .125), ([(-.14, 0, 1.00), (-.13, 0, 1.24)], .070)):
        b.tube(p, r, SEAT, seg=7)
    for s in (1, -1):
        b.tube([(-.09, s * .09, .50), (.36, s * .10, .50), (.40, s * .10, .06)], .050, SEAT, seg=5)
        b.tube([(-.14, s * .19, .97), (-.05, s * .25, .70), (.18, s * .25, .68)], .032, SEAT, seg=5)
    b.object("sitter")
