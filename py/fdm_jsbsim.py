#!/usr/bin/env python3
"""JSBSim as a physics backend of the simulator: one UDP request = one step.

Request  (little endian): u32 magic, u32 cmd (1 reset, 2 step, 3 quit), 19 doubles:
  dt, F xyz [N] body FRD without gravity, M xyz [Nm], aileron, elevator, throttle, rudder (-1..1),
  wind NED xyz [m/s], pn, pe, pd [m], yaw [rad], reserved
Answer: u32 magic, u32 cmd, 16 doubles: pn pe pd, v NED, quaternion wxyz (body->NED), p q r, accelerometer xyz
"""
import argparse
import math
import os
import socket
import struct
import sys
import time

import jsbsim

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'configs', 'jsbsim')
MAGIC = 0x4A534246
REQ = struct.Struct('<II19d')
ANS = struct.Struct('<II16d')
FT = 0.3048
LBF = 4.4482216152605
LBFT = 1.3558179483314


class Fdm:
    def __init__(self, kind):
        self.model = 'aero_uav' if kind == 'plane' else 'aero_body'
        self.f = None

    def reset(self, r):
        dt = r[0] or 0.0025
        f = jsbsim.FGFDMExec(ROOT, None)
        f.set_debug_level(0)
        for call, sub in ((f.set_aircraft_path, 'aircraft'), (f.set_engine_path, 'engine'), (f.set_systems_path, 'systems')):
            call(os.path.join(ROOT, sub))
        if not f.load_model(self.model):
            raise RuntimeError('JSBSim did not load ' + self.model)
        f.set_dt(dt)
        self.pn, self.pe, self.pd = r[14:17]
        self.h0 = 300.0 + self.pd        # altitude reference: world zero = 300 m AMSL
        f['ic/lat-geod-deg'] = 45.0
        f['ic/long-gc-deg'] = 0.0
        f['ic/h-sl-ft'] = (self.h0 - self.pd) / FT
        f['ic/psi-true-deg'] = math.degrees(r[17]) % 360.0
        f['ic/theta-deg'] = 0.0
        f['ic/phi-deg'] = 0.0
        f['ic/u-fps'] = 0.0
        if not f.run_ic():
            raise RuntimeError('JSBSim run_ic failed')
        self.f = f
        self.vn = self.ve = 0.0
        self.alt0 = f['position/h-sl-ft']

    def step(self, r):
        f = self.f
        dt = r[0]
        for i, a in enumerate(('fx', 'fy', 'fz')):
            f['external_reactions/%s/magnitude' % a] = r[1 + i] / LBF
        for i, a in enumerate(('l', 'm', 'n')):
            f['ext/%s-lbsft' % a] = r[4 + i] / LBFT
        f['ext/ail'], f['ext/elev'], f['ext/rud'] = r[7], r[8], r[10]
        for i, a in enumerate(('north', 'east', 'down')):
            f['atmosphere/wind-%s-fps' % a] = r[11 + i] / FT
        f.run()
        vn, ve = f['velocities/v-north-fps'] * FT, f['velocities/v-east-fps'] * FT
        self.pn += 0.5 * (vn + self.vn) * dt
        self.pe += 0.5 * (ve + self.ve) * dt
        self.vn, self.ve = vn, ve
        self.last = r

    def state(self):
        f = self.f
        pd = self.pd - (f['position/h-sl-ft'] - self.alt0) * FT
        ph, th, ps = (f['attitude/phi-rad'] * .5, f['attitude/theta-rad'] * .5, f['attitude/psi-rad'] * .5)
        cr, sr, cp, sp, cy, sy = math.cos(ph), math.sin(ph), math.cos(th), math.sin(th), math.cos(ps), math.sin(ps)
        q = (cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy)
        m = f['inertia/mass-slugs']
        # specific force = all forces except gravity / mass
        s = [f['forces/fb%s-total-lbs' % a] / m * FT for a in 'xyz']
        return (self.pn, self.pe, pd, self.vn, self.ve, f['velocities/v-down-fps'] * FT) + q + (
            f['velocities/p-rad_sec'], f['velocities/q-rad_sec'], f['velocities/r-rad_sec']) + tuple(s)


def alive(pid):
    if not pid:
        return True
    if os.name != 'nt':
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return code.value == 259


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', type=int, default=9700)
    ap.add_argument('--kind', default='plane')
    ap.add_argument('--mass', type=float, default=0)
    ap.add_argument('--parent', type=int, default=0, help='exit when this process is gone')
    a = ap.parse_args()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(('127.0.0.1', a.port))
    s.settimeout(2.0)
    fdm = Fdm(a.kind)
    t_check = time.time()
    while True:
        if time.time() - t_check > 2:
            t_check = time.time()
            if not alive(a.parent):
                return
        try:
            d, addr = s.recvfrom(2048)
        except socket.timeout:
            continue
        except ConnectionResetError:      # Windows reports a closed peer this way
            continue
        if len(d) != REQ.size:
            continue
        v = REQ.unpack(d)
        if v[0] != MAGIC:
            continue
        if v[1] == 3:
            return
        if v[1] == 1:
            fdm.reset(v[2:])
        elif fdm.f is None:
            continue
        else:
            fdm.step(v[2:])
        s.sendto(ANS.pack(MAGIC, v[1], *fdm.state()), addr)


if __name__ == '__main__':
    sys.exit(main())
