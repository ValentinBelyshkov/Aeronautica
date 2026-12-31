#!/usr/bin/env python3
"""Checks in flight: busy autopilot port, first-person view, radio shadow, tricks, loss of control, motor failure.

  check_features.py [standard|jolt]      AERO_APP=<path to Aeronautica.exe> checks a built package
"""
import math
import socket
import sys
import threading
import time

import aeronautica as A

sys.stdout.reconfigure(encoding='utf-8')
bad = 0


def ok(name, good, info=''):
    global bad
    bad += not good
    print('PASS' if good else 'FAIL', name, info, flush=True)


phys = sys.argv[1] if len(sys.argv) > 1 else 'standard'
busy = socket.socket()                      # somebody already holds the port of the first autopilot
busy.bind(('0.0.0.0', 5790))
busy.listen(1)
p, s = A.launch('--quality', 'medium', '--bench', '8781', '--hw', '14565', port=8791)
try:
    s('fly', kind='copter', physics=phys, preset='fpv5')
    t = time.time()
    while time.time() - t < 45:
        v = (s('status')['vehicles'] or [{}])[0]
        if v.get('sitl') or v.get('connected') or v.get('t', 0) > 1:
            break
        time.sleep(1)
    k = v.get('id', 0)
    ok('порт занят, взят другой', k == 11, k)
    r = s('takeoff', id=k, alt=25)
    ok('взлёт', r['ok'], r)
    s('camera', mode=1)
    time.sleep(1)
    s('screenshot', name='f_fpv')

    s2, r, up = A.Sim(8791), [], 0
    th = threading.Thread(target=lambda: r.append(s2('trick', id=k, name='flip')))
    th.start()
    t = time.time()
    while time.time() - t < 6:
        up = max(up, abs(s.vehicle(k)['rpy_deg'][0]))
        time.sleep(0.03)
    th.join()
    r = r[0]
    v = s.vehicle(k)
    ok('сальто', r['ok'] and up > 120 and v['rel_alt'] > 15 and max(map(abs, v['rpy_deg'][:2])) < 15, (r, round(up), v['mode'], v['rel_alt']))

    r = s('trick', id=k, name='orbit')
    e, d = [], []
    for _ in range(16):
        v = s.vehicle(k)
        e.append((v['east'], v['north']))
        time.sleep(0.5)
    ok('облёт', r['ok'] and v['mode'] == 'CIRCLE' and math.dist(e[0], e[-1]) > 1.5, (r, round(math.dist(e[0], e[-1]), 1)))

    r = s('trick', id=k, name='chase_car')
    time.sleep(9)
    s('screenshot', name='f_chase')
    v = s.vehicle(k)
    ok('погоня за машиной', r['ok'] and v['mode'] == 'GUIDED' and v['speed'] > 1, (r, v['speed'], v['rel_alt']))

    s('radio', video='analog', mw=25, control_loss=True)
    s('pilot', sticks=[0., 0., 0., 0.], on=True)
    s('mode', id=k, mode='LOITER')
    time.sleep(2)
    a = s.vehicle(k)['mode']
    s('radio', noise_db=60)
    time.sleep(4)
    r, v = s('radio'), s.vehicle(k)
    s('screenshot', name='f_noise')
    ok('связь пропала, автопилот возвращается сам', a == 'LOITER' and r['rc_quality'] == 0 and v['mode'] in ('RTL', 'LAND', 'SMART_RTL'), (a, v['mode'], r['rc_rssi'], r['rc_quality']))
    s('radio', noise_db=0, control_loss=False)
    s('pilot', on=False)

    r = s('trick', id=k, name='motor_fail')
    time.sleep(6)
    v = s.vehicle(k)
    s('camera', mode=0)
    time.sleep(1)
    s('screenshot', name='f_fail')
    ok('отказ мотора: квадрокоптер падает', r['ok'] and v['rel_alt'] < 1.5, (v['rel_alt'], v['rpy_deg']))
finally:
    try:
        s('quit')
        p.wait(6)
    except Exception:
        p.kill()
    busy.close()
print('ошибок', bad)
sys.exit(bad > 0)
