"""Four-wheel field robot. Rebuild:  blender -b --factory-startup -P art/ground_rover.py [-- <atlas size> <samples>]
Writes sim/assets/models/ground_rover.glb. Metres, X forward, Y left, Z up, origin of the airframe (wheel centres at z = -0.045)."""
import os, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from ground_lib import *
import ground_bake as gb

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sim", "assets", "models", "ground_rover.glb")
k = lambda mat, col, rough, metal=0.0, **q: dict(mat=mat, col=col if isinstance(col, tuple) else (col,) * 3, rough=rough, metal=metal, **q)
ALU = k("alu", (.42, .425, .435), .42, 1.0); ANOD = k("coat", (.018, .019, .021), .42, .35); ORANGE = k("coat", (.62, .10, .012), .36, .45); STEEL = k("steel", (.42, .42, .43), .30, 1.0); ZINC = k("steel", (.50, .50, .49), .38, 1.0)
BLACKP = k("plastic", .022, .52); GREY = k("plastic", (.10, .103, .108), .55); RUB = k("rubber", (.020, .020, .021), .80); PAINT = k("paint", .75, .33); GLASS = k("gloss", (.006, .007, .012), .06, dust=.3); WHITE = k("plastic", .70, .42); BRASS = k("steel", (.62, .42, .16), .3, 1.0)
WX, WY, WZ, WR = .26, .19, -.045, .092
YAX = np.stack([A(1, 0, 0), A(0, 0, -1), A(0, 1, 0)], 1)        # kit axis Z -> +Y
XAX = frame((1, 0, 0))


def bolt(m, p, n=(0, 0, 1), r=.0028, h=.0022, washer=True):
    M = frame(n)
    if washer: m.add(lathe([(r * 1.55, 0), (r * 1.5, .0006), (r, .0006)], 12, 40, **ZINC), M, p)
    m.add(screw(r, h, **STEEL), M, A(*p) + unit(A(*n)) * (.0005 if washer else 0))


def wheel():
    """Outer side at +Y, axis through the origin"""
    m = Mesh(); w = .040; r0 = lambda y: .0825 - 5.0 * np.abs(y) ** 2.2
    side = [(.0565, .029), (.0600, .0335), (.066, .0372), (.0725, .0385), (.0775, .0365)]
    crown = [(r0(y), y) for y in np.linspace(-.034, .034, 9)]
    m.add(lathe([(r, -y) for r, y in side] + crown + side[::-1], 68, 50, **RUB), YAX)
    lug = Mesh(); L = .0315
    for sg in (1, -1):
        q = rbox((.0092, L, .0125), .0016, 1, **RUB)

        def bend(p, sg=sg):
            t = p[:, 1] + L / 2                                   # 0 middle .. L shoulder
            y = sg * (.0012 + t * 1.12); fall = np.clip((t - .021) / .0105, 0, 1)
            r = WR - .0062 + p[:, 2] * (1 - .25 * fall) - .0075 * fall ** 1.6
            a = (p[:, 0] * (1.0 - .16 * (p[:, 2] / .00625)) + t * .62) / WR + (0 if sg > 0 else np.pi / 17)
            return np.stack([r * np.sin(a), y, r * np.cos(a)], 1)
        lug.add(warp(q, bend))
        k2 = rbox((.0052, .0034, .012), .0010, 1, **RUB)           # knobs of the shoulder
        lug.add(warp(k2, lambda p, sg=sg: (lambda a, r: np.stack([r * np.sin(a), sg * (.0372 + p[:, 1]), r * np.cos(a)], 1))((p[:, 0]) / .072 + (.30 if sg > 0 else .30 + np.pi / 17), .0715 + p[:, 2])))
    for i in range(17): m.add(lug, rot("y", i * 360 / 17))
    for y in (1, -1): m.add(lathe([(.0660, .0), (.0668, .0004), (.0676, .0)], 60, 60, **RUB), YAX * [1, 1, y], (0, .0379 * y, 0))
    # rim: barrel, bead lock ring, six spokes, hub
    m.add(lathe([(.050, -.030), (.0585, -.0315), (.0595, -.029), (.0565, -.025), (.0535, -.018), (.0535, .018), (.0565, .025), (.0585, .0285), (.052, .0285), (.0500, .024), (.0500, -.030)], 60, 30, **ANOD), YAX)
    m.add(ring(.0475, .0600, .0042, .0009, 60, **ALU), YAX, (0, .0288, 0))
    for i in range(12):
        a = i * np.pi / 6 + .13; bolt(m, (.0537 * np.sin(a), .0329, .0537 * np.cos(a)), (0, 1, 0), .0026, .0018, False)
    holes = []
    for i in range(6):
        c = i * np.pi / 3; h = [(.0185, -.19), (.0185, .19), (.041, .355), (.041, .12), (.041, -.12), (.041, -.355)]
        holes.append(fillet([(r * np.cos(c + a), r * np.sin(c + a)) for r, a in h], [.002, .002, .004, 0, 0, .004], 4))
    t = np.arange(48) * np.pi / 24
    m.add(plate(np.stack([.0496 * np.cos(t), .0496 * np.sin(t)], 1), .0055, holes, .0008, **ANOD), YAX, (0, .0185, 0))
    m.add(cyl(.0150, .0165, .0022, 32, **ALU), YAX, (0, .0165, 0)); m.add(cyl(.0118, .040, .001, 28, **ANOD), YAX, (0, -.020, 0))
    m.add(ring(.0062, .0105, .001, .0003, 20, **ZINC), YAX, (0, .0329, 0)); m.add(nut(.0070, .0052, **ORANGE), YAX, (0, .0336, 0)); m.add(cyl(.0028, .0085, .0007, 14, **STEEL), YAX, (0, .0336, 0))
    m.add(tube([(.047 * .7, .0245, .047 * .7), (.044 * .7, .0325, .044 * .7)], .0021, 8, **BRASS))
    return m


def arm(lower):
    """A-arm: pivot axis X at the origin, ball joint at +Y"""
    m = Mesh(); L = .080 if lower else .070; b = .034 if lower else .024; w = .0125 if lower else .0095; t = .007 if lower else .0055
    o = fillet([(-b - .007, -.004), (-b + .009, -.004), (-b * .28, L * .40), (b * .28, L * .40), (b - .009, -.004), (b + .007, -.004), (w * .85, L - .004), (0, L + .008), (-w * .85, L - .004)], [.003, .003, .008, .008, .003, .003, .006, .006, .006], 5)
    hs = [fillet([(-.0045, L * .55), (.0045, L * .55), (.003, L * .78), (-.003, L * .78)], .002, 4)]
    m.add(plate(o, t, hs, .0010, **ANOD), pos=(0, 0, -t / 2))
    for s in (-1, 1): m.add(tube([(s * b - .009, 0, 0), (s * b + .009, 0, 0)], .0052, 14, **ANOD)); m.add(ball(.0036, 12, **STEEL), pos=(s * (b + .009), 0, 0))
    m.add(tube([(-b - .013, 0, 0), (b + .013, 0, 0)], .0022, 10, **STEEL)); m.add(ball(.0062, 18, **STEEL), pos=(0, L, 0)); m.add(ring(.0055, .0082, t + .0016, .0006, 22, **ALU), pos=(0, L, -t / 2 - .0008))
    if lower:
        for s in (-1, 1): m.add(rbox((.0035, .012, .013), .0012, 2, **ANOD), pos=(-.019 + s * .0062, .022, .006))
        m.add(tube([(-.028, .022, .0085), (-.010, .022, .0085)], .0019, 10, **STEEL))
    return m


def knuckle():
    """Wheel carrier: steering axis Z through the origin at the ball joints, wheel centre at +Y .042"""
    m = Mesh()
    o = fillet([(-.0105, -.036), (.0105, -.036), (.015, -.010), (.015, .014), (.0085, .034), (-.0085, .034), (-.015, .014), (-.015, -.010)], .004, 4)
    m.add(plate(o, .0085, [], .0009, **ALU), np.stack([A(1, 0, 0), A(0, 0, 1), A(0, -1, 0)], 1), (0, .0095, 0))
    m.add(cyl(.0155, .016, .0015, 32, **ALU), YAX, (0, .0075, 0)); m.add(ring(.0075, .0128, .002, .0004, 28, **STEEL), YAX, (0, .0225, 0)); m.add(cyl(.0052, .034, .0006, 16, **STEEL), YAX, (0, .009, 0))
    for z in (-.033, .031): m.add(cyl(.0055, .010, .001, 16, **ALU), pos=(0, 0, z - .005)); bolt(m, (0, 0, z + (.005 if z > 0 else -.005)), (0, 0, np.sign(z)), .003, .0026)
    m.add(plate(fillet([(-.004, 0), (-.036, -.006), (-.036, .006), (-.004, .013)], .003, 4), .005, [], .0007, **ALU), pos=(0, .002, -.0065)); m.add(ball(.0048, 14, **STEEL), pos=(-.032, .002, .0015))
    return m


def shock(part):
    """Coil-over along +Z: low = rod with lower eye at the origin, top = body with the upper eye at the origin (hanging down), coil from 0 to 1"""
    m = Mesh()
    if part == "low":
        m.add(ring(.0024, .0056, .008, .0007, 20, **ANOD), YAX, (0, -.004, 0)); m.add(cyl(.0044, .010, .001, 16, **ANOD), pos=(0, 0, .0045)); m.add(cyl(.0019, .090, .0003, 14, **{**STEEL, "rough": .12, "dust": .3}), pos=(0, 0, .012)); m.add(ring(.002, .0108, .0026, .0006, 28, **ORANGE), pos=(0, 0, .0125)); m.add(lathe([(.0052, .0151), (.0055, .019), (.0045, .0205), (.0052, .022), (.0042, .0245), (.002, .0255)], 18, 60, **RUB))
    elif part == "top":
        m.add(ring(.0024, .0060, .008, .0007, 20, **ANOD), YAX, (0, -.004, 0)); L = -.058
        m.add(lathe([(.0066, L), (.0074, L + .001), (.0074, L + .007), (.0066, L + .008), (.0066, -.012), (.0078, -.0115), (.0078, -.0055), (.0065, -.004), (0, -.004)], 28, 30, **ORANGE)); m.add(lathe([(.002, L - .0015), (.006, L - .0015), (.0066, L)], 24, 30, **ANOD))
        m.add(lathe([(.0066 + .0007 * (i % 2), -.052 + i * .0009) for i in range(20)], 24, 20, **ORANGE))
        m.add(ring(.0064, .0112, .0042, .0007, 28, **ANOD), pos=(0, 0, -.0225))
        for i in range(8): a = i * np.pi / 4; m.add(rbox((.0018, .0022, .0044), .0005, 1, **ANOD), rot("z", np.degrees(a)), (.0115 * np.cos(a), .0115 * np.sin(a), -.0204))
    else:
        m.add(spring(.0091, .00125, .104, 12, 14, 7, **k("coat", (.55, .55, .56), .28, .8)))
    return m


def rail(m, a, b, s=.020):
    """2020 aluminium profile between two points"""
    h = s / 2; q = []
    for i in range(4):
        c, d = np.cos(i * np.pi / 2), np.sin(i * np.pi / 2)
        for x, y in ((-h + .0012, -h), (-.0031, -h), (-.0028, -h + .0018), (-.0052, -h + .0018), (-.0024, -h + .0058), (.0024, -h + .0058), (.0052, -h + .0018), (.0028, -h + .0018), (.0031, -h), (h - .0012, -h)): q.append((x * c - y * d, x * d + y * c))
    a, b = A(*a), A(*b); m.add(sweep(np.stack([a, b]), q, up=(0, 0, 1), crease=20, caps=False, **ALU)); d = unit(b - a)
    for p, sg in ((a, -1), (b, 1)): m.add(rbox((s, s, .003), .0012, 2, **BLACKP), frame(d * sg), p + d * sg * .0014)


def angle(m, p, dx, dy):
    """Corner bracket in the horizontal plane"""
    q = Mesh(); q.add(rbox((.020, .0035, .017), .0009, 1, **ALU), pos=(.010, .00175, .0085)); q.add(rbox((.0035, .020, .017), .0009, 1, **ALU), pos=(.00175, .010, .0085)); bolt(q, (.013, .0035, .0085), (0, 1, 0), .0026, .002)
    m.add(q, np.diag([dx, dy, 1.0]), p)


def cable(m, pts, r=.0024, n=7, **q): m.add(tube(spline(pts, n), r, 9, **(q or RUB)))


def plug(m, p, n, r=.0075, **q):
    """Round waterproof connector looking along n"""
    M = frame(n); m.add(nut(r * 1.18, .003, **STEEL), M, p); g = lathe([(r, .002), (r, .013), (r * .9, .0142), (r * .62, .0150), (r * .55, .022), (r * .42, .023), (0, .023)], 24, 30, **(q or BLACKP)); m.add(g, M, p)
    for i in range(8): a = i * np.pi / 4; m.add(rbox((.0018, .0016, .008), .0004, 1, **BLACKP), M @ rot("z", np.degrees(a)), A(*p) + M @ A(r * np.cos(a), r * np.sin(a), .0075))


def chassis():
    m = Mesh()
    # tub: belly plate, side rails, cross members, bulkheads
    m.add(plate(fillet([(-.215, -.060), (.215, -.060), (.300, -.036), (.300, .036), (.215, .060), (-.215, .060), (-.300, .036), (-.300, -.036)], .008, 4), .003, [fillet([(x - .022, -.03), (x + .022, -.03), (x + .022, .03), (x - .022, .03)], .006, 4) for x in (-.07, .07)], .0006, **ALU), pos=(0, 0, -.092))
    for y in (-.065, .065): rail(m, (-.285, y, .004), (.285, y, .004))
    for x in (-.275, -.10, .10, .275): rail(m, (x, -.055, .004), (x, .055, .004))
    for x in (-.265, -.11, -.09, .09, .11, .265):
        for s in (-1, 1):
            angle(m, (x, s * .055, -.0045), np.sign(-x) if abs(x) > .2 else (1 if (x in (-.09, .11)) else -1), -s)
    for x in (-.075, .075):
        for s in (-1, 1): m.add(plate(rrect(.12, .070, .006, 4), .0025, [rrect(.020, .034, .005, 3) + [d, 0] for d in (-.036, 0, .036)], .0005, **ALU), np.stack([A(1, 0, 0), A(0, 0, 1), A(0, -1, 0)], 1), (x, s * .0605 + .00125, -.044))
    # gear boxes and shock towers at both ends
    for e in (1, -1):
        q = Mesh(); q.add(rbox((.080, .104, .078), .010, 3, **ANOD), pos=(WX, 0, -.047)); q.add(rbox((.052, .060, .020), .006, 3, **ANOD), pos=(WX, 0, -.004)); q.add(cyl(.021, .118, .003, 32, **ALU), YAX, (WX, -.059, WZ))
        for y in (-.04, .04):
            for z in (-.078, -.016): bolt(q, (WX + .040, y, z), (1, 0, 0), .0028)
        t = fillet([(-.050, -.022), (.050, -.022), (.054, .010), (.088, .062), (.086, .076), (.068, .077), (.036, .040), (-.036, .040), (-.068, .077), (-.086, .076), (-.088, .062), (-.054, .010)], [.004, .004, .02, .006, .005, .008, .012, .012, .008, .005, .006, .02], 5)
        th = [np.stack([.0042 * np.cos(a) + c, .0042 * np.sin(a) + .008], 1) for a in [np.arange(12) * np.pi / 6] for c in (-.030, 0, .030)] + [fillet([(s * .046, .020), (s * .070, .055), (s * .062, .062), (s * .040, .032)], .003, 4) for s in (1, -1)]
        for x in (-.0145, .0105): q.add(plate(t, .004, th, .0006, **ANOD), np.stack([A(0, 1, 0), A(0, 0, 1), A(1, 0, 0)], 1), (WX + x, 0, 0))
        for s in (-1, 1):
            q.add(tube([(WX - .026, s * .0785, .0685), (WX + .018, s * .0785, .0685)], .0022, 10, **STEEL)); q.add(nut(.0042, .0035, **STEEL), XAX, (WX + .0145, s * .0785, .0685))
            q.add(cyl(.0105, .012, .002, 22, **RUB), YAX, (WX, s * .058 - .006, WZ))
            for z, b in ((-.077, .034), (-.020, .024)):
                for d in (-1, 1): q.add(rbox((.007, .022, .013), .002, 2, **ALU), pos=(WX + d * (b - .013), s * .062, z))
        m.add(q, np.diag([e, e, 1.0]))
    # bumpers
    for e in (1, -1):
        p = spline([(.285, -.052, -.030), (.325, -.056, -.034), (.338, -.040, -.036), (.340, 0, -.036), (.338, .040, -.036), (.325, .056, -.034), (.285, .052, -.030)], 6); q = Mesh(); q.add(tube(p, .0065, 14, **ANOD))
        for y in (-.026, .026): q.add(tube([(.338, y, -.037), (.300, y, -.086)], .0045, 12, **ANOD))
        m.add(q, np.diag([e, e, 1.0]))
    eye = Mesh(); eye.add(sweep(np.stack([.011 * np.cos(a := np.linspace(0, 2 * np.pi, 25)[:-1]), 0 * a, .011 * np.sin(a)], 1), circle(.0032, 10), up=(0, 1, 0), closed=True, **k("coat", (.55, .02, .015), .4))); m.add(eye, pos=(-.350, 0, -.036))
    # electronics case: tinted shell, seam, lid with screws
    z0, z1 = .020, .098
    m.add(rbox((.392, .244, z1 - .012 - z0), .011, 4, **PAINT), pos=(0, 0, (z0 + z1 - .012) / 2)); m.add(rbox((.384, .236, .010), .002, 2, **RUB), pos=(0, 0, z1 - .0135))
    lid = plate(rrect(.394, .246, .013, 6), .010, [], .0022, **PAINT); m.add(lid, pos=(0, 0, z1 - .011))
    for x in (-.182, -.061, .061, .182):
        for y in (-.108, .108): bolt(m, (x, y, z1 - .001), (0, 0, 1), .0032, .0026)
    m.add(plate(rrect(.150, .100, .006, 4), .0030, [], .0006, **ANOD), pos=(-.075, 0, z1 - .001))        # heat sink
    for y in np.linspace(-.045, .045, 13): m.add(rbox((.146, .0018, .012), .0006, 1, **ANOD), pos=(-.075, y, z1 + .008))
    for s in (-1, 1):                                                   # side: vents, label, handles
        for i in range(7): m.add(rbox((.0042, .003, .030), .0014, 2, **BLACKP), rot("y", 18), (.094 + i * .011, s * .1213, .054))
        h = spline([(-.150, s * .121, .050), (-.150, s * .140, .050), (-.144, s * .146, .050), (-.086, s * .146, .050), (-.080, s * .140, .050), (-.080, s * .121, .050)], 5); m.add(tube(h, .0042, 12, **ANOD))
        for x in (-.150, -.080): m.add(cyl(.0078, .003, .0008, 20, **ANOD), YAX if s > 0 else frame((0, -1, 0)), (x, s * .1215, .050))
        M = np.stack([A(-s, 0, 0), A(0, 0, 1), A(0, s, 0)], 1)
        m.add(plate(rrect(.105, .034, .004, 3), .0006, [], .0002, **{**WHITE, "col": (.62, .62, .60)}), M, (.005, s * .1220, .052)); m.add(text("AERONAUTICA", .0128, .0008, bold=.01, **BLACKP), M, (.005, s * .1220, .059)); m.add(text("FIELD UNIT 04  24V", .0072, .0008, **BLACKP), M, (.005, s * .1220, .0455))
    # rear wall: plugs and wiring to the gear boxes and mast
    X = -.196
    for y, r in ((-.080, .0085), (-.045, .0075), (-.012, .0065), (.030, .0085)): plug(m, (X, y, .050), (-1, 0, 0), r)
    cable(m, [(X - .021, -.080, .050), (-.236, -.080, .048), (-.244, -.070, .025), (-.236, -.046, .000), (-.232, -.030, -.012)], .0036); cable(m, [(X - .020, -.045, .050), (-.230, -.044, .046), (-.234, -.030, .025), (-.228, -.012, .000)], .003); cable(m, [(X - .019, -.012, .050), (-.226, -.010, .052), (-.232, .02, .062), (-.215, .060, .090), (-.200, .078, .112), (-.180, .082, .108)], .0022, 7, **k("plastic", (.02, .02, .022), .45))
    cable(m, [(X - .021, .030, .050), (-.238, .032, .045), (-.240, .040, .016), (-.234, .046, -.012)], .0036, 7, **k("plastic", (.50, .10, .01), .5))
    for y in (-1, 1): cable(m, [(-.20, y * .072, .024), (-.10, y * .079, .017), (.02, y * .079, .018), (.14, y * .078, .017), (.215, y * .066, .010), (.232, y * .045, -.012)], .0030); [m.add(ring(.0032, .0046, .004, .0006, 14, **WHITE), XAX, (x, y * .079, .0175)) for x in (-.06, .04, .12)]
    # emergency stop, power switch, light, satellite receiver
    m.add(cyl(.0185, .008, .001, 36, **k("plastic", (.72, .43, .01), .45)), pos=(-.168, -.070, z1 - .001)); m.add(cyl(.0085, .016, .001, 24, **BLACKP), pos=(-.168, -.070, z1)); m.add(lathe([(.0085, .013), (.0145, .0135), (.0165, .016), (.0165, .0195), (.0145, .0235), (.008, .0255), (0, .026)], 36, 28, **k("plastic", (.50, .008, .008), .30)), pos=(-.168, -.070, z1))
    m.add(rbox((.022, .016, .004), .001, 2, **BLACKP), pos=(-.168, -.022, z1 + .001)); m.add(rbox((.015, .010, .007), .002, 2, **BLACKP), rot("y", 10), (-.168, -.022, z1 + .003))
    m.add(cyl(.0145, .005, .001, 32, **BLACKP), pos=(.165, .085, z1 - .001))
    G = (.045, -.075); m.add(cyl(.010, .034, .001, 20, **ANOD), pos=(*G, z1 - .001)); m.add(lathe([(.026, .033), (.0300, .0338), (.0315, .036), (.0317, .039)] + [(.0317 * np.cos(a) ** .55, .039 + .017 * np.sin(a)) for a in np.linspace(.12, 1.52, 10)] + [(0, .0560)], 48, 35, **WHITE), pos=(*G, z1)); m.add(cyl(.0305, .003, .001, 40, **BLACKP), pos=(*G, z1 + .031))
    cable(m, [(G[0] - .008, G[1], z1 + .028), (G[0] - .026, G[1] + .002, z1 + .018), (G[0] - .034, G[1] + .012, z1 + .003), (G[0] - .036, G[1] + .03, z1 + .0015), (.03, -.02, z1 + .0015), (.07, -.004, z1 + .002)], .0017)
    for x, y in ((.050, .022), (.070, -.004)): m.add(nut(.0062, .004, **BLACKP), pos=(x, y, z1 - .001)); m.add(cyl(.0044, .007, .001, 16, **BLACKP), pos=(x, y, z1))
    # mast with the lidar base
    T = (.100, 0.0); m.add(cyl(.024, .005, .0012, 36, **ALU), pos=(*T, z1 - .001)); m.add(ring(.0092, .015, .016, .0015, 28, **ALU), pos=(*T, z1 + .003)); m.add(cyl(.0095, .158, .001, 28, **k("coat", (.016, .017, .018), .30, .0)), pos=(*T, z1))
    for i in range(4): a = i * np.pi / 2 + .78; bolt(m, (T[0] + .019 * np.cos(a), .019 * np.sin(a), z1 + .004), (0, 0, 1), .0022)
    bolt(m, (T[0], .015, z1 + .011), (0, 1, 0), .0022, washer=False); m.add(plate(rrect(.070, .070, .010, 4), .004, [], .0007, **ALU), pos=(*T, z1 + .152)); m.add(cyl(.0355, .016, .0015, 48, **ANOD), pos=(*T, z1 + .156))
    for i in range(20): a = i * np.pi / 10; m.add(rbox((.0016, .0036, .011), .0005, 1, **ANOD), rot("z", np.degrees(a)), (T[0] + .0360 * np.cos(a), .0360 * np.sin(a), z1 + .1635))
    for i in range(4): a = i * np.pi / 2 + .78; bolt(m, (T[0] + .0410 * np.cos(a), .0410 * np.sin(a), z1 + .156), (0, 0, 1), .0021)
    cable(m, [(.068, .006, z1 + .163), (.052, .008, z1 + .158), (.058, .006, z1 + .135), (.087, .009, z1 + .11), (.089, .010, z1 + .06), (.086, .012, z1 + .022), (.066, .018, z1 + .002), (.050, .022, z1 + .0015)], .0022)
    for z in (.045, .100): m.add(ring(.0096, .0116, .005, .0006, 20, **BLACKP), pos=(*T, z1 + z)); m.add(rbox((.006, .006, .005), .001, 1, **BLACKP), pos=(T[0] - .0125, .009, z1 + z + .0025))
    # stereo camera on the front tower
    C = (.292, 0, .078); m.add(plate(fillet([(0, -.018), (.040, -.018), (.040, .018), (0, .018)], .004, 4), .003, [], .0005, **ALU), pos=(.262, 0, .0405 + .016)); m.add(rbox((.012, .030, .022), .002, 2, **ALU), pos=(.262, 0, .047)); m.add(cyl(.008, .012, .001, 18, **ANOD), pos=(.288, 0, .0585))
    q = Mesh(); q.add(rbox((.027, .122, .031), .0100, 5, **k("coat", (.05, .052, .056), .34, .7))); q.add(rbox((.002, .112, .022), .0009, 2, **GLASS), pos=(.0131, 0, 0))
    for y, r in ((-.042, .0078), (.042, .0078), (.012, .0060)):
        q.add(ring(r, r + .0016, .0022, .0005, 32, **BLACKP), XAX, (.0132, y, 0)); q.add(ball(r, 28, half=True, scale=(1, 1, .28), **{**GLASS, "col": (.010, .008, .030), "rough": .04, "dust": .12}), XAX, (.0137, y, 0)); q.add(ring(r * .5, r * .62, .0004, .0001, 28, **k("gloss", (.05, .05, .055), .25, .6)), XAX, (.0156, y, 0))
    for y in (-.057, .057):
        for i in range(2): q.add(rbox((.017, .0012, .022), .0004, 1, **ANOD), pos=(-.002, y * (1.0 + .035 * i), 0))
    m.add(q, rot("y", 6), (.296, 0, .0865)); cable(m, [(.282, .030, .086), (.262, .032, .088), (.248, .030, .080), (.222, .028, .066), (.197, .028, .060)], .0022); plug(m, (.196, .028, .058), (1, 0, 0), .0055)
    # antenna foot
    m.add(cyl(.0088, .010, .001, 24, **BLACKP), pos=(-.172, .083, z1 - .001)); m.add(nut(.0062, .006, **BRASS), pos=(-.172, .083, z1 + .009))
    return m


def lidar():
    """Turning head, origin on the axis at its foot"""
    m = Mesh(); m.add(lathe([(.0300, 0), (.0335, .0010), (.0345, .0022), (.0345, .0065), (.0330, .0072)], 48, 30, **ANOD))
    m.add(lathe([(.0330, .0072), (.0334, .0080), (.0334, .0335), (.0330, .0343)], 56, 60, **{**GLASS, "col": (.010, .003, .006), "dust": .5})); m.add(lathe([(.0330, .0343), (.0345, .0350), (.0345, .0400), (.0325, .0424), (.0290, .0432), (0, .0436)], 56, 26, **ANOD))
    for i in range(24): a = i * np.pi / 12; m.add(rbox((.010, .0014, .0012), .0005, 1, **ANOD), rot("z", np.degrees(a)), (.0235 * np.cos(a), .0235 * np.sin(a), .0437))
    m.add(cyl(.0105, .0012, .0004, 28, **ALU), pos=(0, 0, .0432)); m.add(plate(rrect(.004, .012, .001, 3), .0005, [], .0001, **WHITE), rot("y", 90), (.0333, 0, .0045 + .034)); m.add(rbox((.0040, .020, .0045), .0012, 2, **WHITE), pos=(.0325, 0, .0375))
    return m


def antenna():
    m = Mesh(); z = 0.0
    m.add(cyl(.0052, .008, .001, 18, **BRASS)); m.add(spring(.0042, .0009, .020, 9, 12, 6, **STEEL), pos=(0, 0, .007)); m.add(cyl(.0046, .009, .001, 18, **BLACKP), pos=(0, 0, .026))
    m.add(lathe([(.0030, .034), (.0026, .060), (.0016, .200), (.0014, .222)], 12, 60, **k("plastic", (.02, .02, .021), .4))); m.add(ball(.0034, 14, **k("plastic", (.60, .06, .01), .4)), pos=(0, 0, .224))
    return m


def shaft():
    """Drive shaft of unit length along +Y"""
    m = Mesh(); m.add(cyl(.0042, 1.0, .0005, 14, **STEEL), YAX); return m


def rod(): return Mesh().add(cyl(.0024, 1.0, .0003, 12, **STEEL))


def led():
    return lathe([(.0125, 0), (.0125, .008), (.0112, .0115), (.007, .0135), (0, .014)], 32, 40, mat="led")


def main():
    a = [float(x) for x in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else []
    size, spp = int(a[0]) if a else 2048, int(a[1]) if len(a) > 1 else 24
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for n, q in gb.KINDS.items(): gb.material(n, q, (.27, .205, .135), -.13, .05)
    parts = [("chassis", chassis(), (0, 0, 0)), ("wheel", wheel(), (WX, WY, WZ)), ("arm_lower", arm(True), (WX, .070, -.077)), ("arm_upper", arm(False), (WX, .075, -.020)), ("knuckle", knuckle(), (WX, .148, WZ)),
             ("shock_low", shock("low"), (.8, 0, 0)), ("shock_top", shock("top"), (.8, .1, 0)), ("coil", shock("coil"), (.8, .2, 0)), ("lidar", lidar(), (.100, 0, .270)), ("antenna", antenna(), (-.172, .083, .113)), ("shaft", shaft(), (.8, .3, 0)), ("rod", rod(), (.8, -.3, 0))]
    for n, m, _ in parts: print("%-10s %6d" % (n, m.tris()))
    obs = [gb.to_object(n, m, p) for n, m, p in parts]
    obs[0]["down"] = 1
    tmp = tempfile.mkdtemp(); im = gb.bake(obs, size, os.environ.get("ART_TMP", tmp), "rover", spp)
    surf = {n: "paint" if n == "paint" else "trim" for n in gb.KINDS}
    nodes = [(n, gb.from_object(o, surf), p, None) for (n, _, p), o in zip(parts, obs)] + [("led", led(), (.165, .085, .101), None)]
    t = dict(base="rover_albedo", normal="rover_normal", orm="rover_orm"); save(OUT, nodes, im, {"trim": t, "paint": t})


if __name__ == "__main__":
    main()
