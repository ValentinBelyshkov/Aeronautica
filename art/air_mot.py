"""Motors of the parts list, real sizes: *_s stands, *_b turns"""
from air_lib import *

# outer diameter, height of the propeller seat, slots, open (FPV) or closed bell
MOTORS = {"1404_3800": (.0185, .0135, 9, 1), "2207_1950": (.0285, .0190, 12, 1), "2807_1300": (.0335, .0210, 12, 1),
          "3115_900": (.0375, .0300, 12, 1), "4114_340": (.0470, .0290, 18, 0), "6215_180": (.0700, .0370, 24, 0), "8318_100": (.0920, .0420, 24, 0),
          "154_30": (.1780, .0780, 36, 0), "stock": (.0290, .0270, 12, 0)}


def motor(name, od, h, slots, fpv):
    R = od / 2
    a = M(min(od / .03, 2))
    # base: bearing holder with four feet and screws
    a.lathe([(0, 0), (R * .52, 0), (R * .56, h * .02), (R * .56, h * .09), (R * .36, h * .15), (R * .36, h * .86), (0, h * .86)], METAL, (.10, .10, .11), seg=28)
    for k in range(4):
        q = rot((0, 0, 1), 45 + 90 * k)
        a.rbox(q @ V(R * .66, 0, h * .055), (R * .5, R * .36, h * .11), h * .02, METAL, (.10, .10, .11), R=q)
        a.screw(q @ V(R * .74, 0, h * .11), (0, 0, 1), R * .22, STEEL, 8)
    # stator: laminated iron, copper teeth
    z0, z1 = h * .24, h * .74
    for k in range(slots):
        q = rot((0, 0, 1), 360 * k / slots)
        w = TAU * R * .62 / slots
        a.rbox(q @ V(R * .60, 0, (z0 + z1) / 2), (R * .40, w * .80, (z1 - z0) * 1.02), w * .25, COPPER, (1, 1, 1), R=q)
        if fpv:
            a.rbox(q @ V(R * .845, 0, (z0 + z1) / 2), (R * .07, w * 1.18, (z1 - z0) * .86), R * .01, METAL, (.16, .15, .15), R=q)
    a.cyl((0, 0, z0 + h * .1), (0, 0, z1 - h * .1), R * .42, PLASTIC, DARK, seg=20)
    for k in range(3):                       # leads
        y = (k - 1) * R * .20
        a.wire([(-R * .5, y, h * .20), (-R * .82, y, h * .10), (-R * 1.02, y, h * .06), (-R * 1.5, y, h * .055)], R * .075, (.02, .02, .022))
    s = a.object("mot_%s_s" % name)
    b = M(min(od / .03, 2))
    bell, acc = (.045, .046, .052), (.9, .9, .9)
    zb, zt = h * .20, h * .84
    n = 40 if od < .06 else 56
    ring = [(R * .905, zb), (R * .965, zb), (R * .985, zb + h * .02), (R * .985, zb + h * .10, (METAL, bell, 0)), (R, zb + h * .12), (R, zt - h * .16), (R * .985, zt - h * .14, (METAL, acc, 2)), (R * .985, zt - h * .06), (R * .97, zt)]
    if fpv:
        b.lathe(ring + [(R * .84, zt + h * .045), (R * .80, zt + h * .03), (R * .82, zt - h * .06), (R * .905, zt - h * .10), (R * .905, zb)], METAL, bell, seg=n)
        for k in range(6):                   # spokes, leaning like fan blades
            q = rot((0, 0, 1), 60 * k)
            b.tube([q @ V(R * .24, -R * .10, h * .93), q @ V(R * .45, -R * .05, h * .915), q @ V(R * .66, R * .02, h * .885), q @ V(R * .84, R * .10, h * .845)], [R * .13, R * .10, R * .095, R * .125], METAL, bell, flat=.42, wide=q @ V(0, 1, 0), seg=10)
        b.lathe([(R * .16, h * .80), (R * .30, h * .82), (R * .31, h * .96), (R * .29, h), (0, h)], METAL, acc, 2, seg=24)
    else:
        ribs = [(R * .90, zt + h * .04), (R * .84, zt + h * .06), (R * .82, zt + h * .035, (METAL, tuple(np.multiply(bell, .6)), 0)), (R * .55, zt + h * .035), (R * .53, zt + h * .07), (R * .40, zt + h * .09, (METAL, acc, 2)), (R * .385, h * .985), (R * .37, h), (0, h)]
        b.lathe(ring + ribs, METAL, bell, seg=n)
        b.lathe([(R * .8, zt - h * .10), (R * .905, zt - h * .10), (R * .905, zb)][::-1], METAL, BLACK, seg=n)
        m = 12
        for k in range(m):                   # cooling windows seen as dark slots with raised vanes
            q = rot((0, 0, 1), 360 * (k + .5) / m)
            b.rbox(q @ V(R * .69, 0, zt + h * .036), (R * .20, R * .15, h * .012), h * .004, GLASS, BLACK, R=q)
            q = rot((0, 0, 1), 360 * k / m)
            b.rbox(q @ V(R * .69, 0, zt + h * .045), (R * .27, R * .045, h * .04), h * .012, METAL, bell, R=q)
        for k in range(4):
            q = rot((0, 0, 1), 90 * k)
            b.screw(q @ V(R * .27, 0, h), (0, 0, 1), R * .13, STEEL, 8)
    m = 14 if slots <= 12 else 28 if od < .1 else 42
    for k in range(m if fpv else 0):         # magnets
        q = rot((0, 0, 1), 360 * k / m)
        b.rbox(q @ V(R * .875, 0, zb + h * .27), (R * .055, TAU * R * .875 / m * .82, h * .50), R * .012, METAL, (.62, .62, .60), R=q)
    if od > .06:
        for t in (.3, 1.87, 3.44, 5.01):     # print on the bell
            e = np.array([[np.cos(t + x) * R * 1.003, np.sin(t + x) * R * 1.003, z] for x in np.linspace(-.35, .35, 8) for z in (zb + h * .20, zb + h * .40)])
            f = [[i * 2, i * 2 + 2, i * 2 + 3, i * 2 + 1] for i in range(7)]
            uv = [(.39 + .42 * i / 7, 1 - (.475 - .095 * j)) for i in range(8) for j in (0, 1)]
            b.add(e, f, DECAL, (.65, .65, .66), 0, uv=uv)
    r = b.object("mot_%s_b" % name)
    bake([s, r], od * .35)


def build(name, tmp):
    for k, v in MOTORS.items():
        motor(k, *v)
