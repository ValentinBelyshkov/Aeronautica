#!/usr/bin/env python3
"""Flies drones of the configurator with the real autopilot, several at a time, without a window.

  check_builds.py fpv5 hexa18 man63 [physics=standard]
"""
import math
import os
import subprocess
import sys
import threading
import time

import aeronautica as A


def run(i, name, physics, out, kw):
    log = open(os.path.join(A.ROOT, 'runs', 'build_%s.log' % name), 'wb')
    app = os.environ.get('AERO_APP')
    cmd = [app, '--headless'] if app else [A.find_godot(), '--headless', '--path', os.path.join(A.ROOT, 'sim')]
    k = 20 + i
    port = 8800 + i
    p = subprocess.Popen(cmd + ['--', '--api', str(port), '--bench', str(8820 + i), '--hw', str(14600 + i), '--instance', str(k), '--quality', 'low'],
                         stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
    class R(list):
        def append(self, r):
            print('PASS' if r[1] else 'FAIL', name, '%.0f с' % (time.time() - t0), *r[::2], flush=True)
            list.append(self, r)
    t0 = time.time()
    res = R()
    try:
        for _ in range(80):
            try:
                s = A.Sim(port)
                break
            except OSError:
                time.sleep(0.5)
        v = lambda: s('status')['vehicles'][0]
        r = s('fly', kind='copter', preset=name, physics=physics)
        assert r['ok'], r
        big = name.startswith(('man', 'hexa', 'octo'))
        r = s('takeoff', id=k, alt=10)
        if name == 'joke':
            res.append(('не взлетает', not r['ok'], v()['rel_alt']))
            return
        res.append(('взлёт', r['ok'], r.get('error')))
        if not r['ok']:
            return
        time.sleep(11 if big else 7)
        h, t = [], []
        for _ in range(20):
            x = v()
            h.append(x['rel_alt'])
            t.append(math.hypot(*x['rpy_deg'][:2]))
            time.sleep(0.2)
        res.append(('висит', max(h) - min(h) < 0.6 and abs(h[-1] - 10) < 1 and max(t) < 4, 'высота %.2f..%.2f, крен до %.1f' % (min(h), max(h), max(t))))
        s('goto', id=k, east=x['east'] + 25, north=x['north'], alt=10)
        e0, t, way = x['east'], [], []
        for _ in range(int(kw.get('steps', 85 if big else 60))):
            x = v()
            t.append(math.hypot(*x['rpy_deg'][:2]))
            way.append((round(x['east'] - e0, 1), round(x['rel_alt'], 1)))
            time.sleep(0.2)
        if kw.get('trace'):
            print(name, way[::5], flush=True)
        res.append(('точка 25 м', abs(x['east'] - e0 - 25) < 1.5 and x['speed'] < 0.6 and max(t) < 35, 'ошибка %.2f м, крен до %.0f, скорость %.2f' % (x['east'] - e0 - 25, max(t), x['speed'])))
        s('mode', id=k, mode='LAND')
        for _ in range(60):
            x = v()
            if not x['armed']:
                break
            time.sleep(1)
        res.append(('посадка', not x['armed'] and abs(x['rel_alt']) < 0.3, x['rel_alt']))
        res.append(('батарея', x['battery']['fault'] == '', x['battery']))
    except Exception as e:
        res.append(('сбой', False, repr(e)))
    finally:
        out[name] = res
        try:
            s('quit')
            p.wait(6)
        except Exception:
            p.kill()


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    names = [a for a in sys.argv[1:] if '=' not in a]
    kw = dict(a.split('=', 1) for a in sys.argv[1:] if '=' in a)
    out = {}
    th = [threading.Thread(target=run, args=(i, n, kw.get('physics', 'standard'), out, kw)) for i, n in enumerate(names)]
    for t in th:
        t.start()
        time.sleep(1.5)
    for t in th:
        t.join()
    bad = 0
    for n in names:
        for r in out[n]:
            bad += not r[1]
    sys.exit(1 if bad else 0)
