#!/usr/bin/env python3
"""Acceptance of stage 1: the same mission many times in one simulator session, then repeats from passports.

  accept.py standard=10 jolt=3 [mission=square] [seed=1] [out=accept]
"""
import json
import os
import sys

import aeronautica as aero

KEYS = ['point_error_m', 'landing_error_m', 'ekf_error_m', 'tilt_deg', 'flight_time_s', 'fps_avg', 'fps_min', 'fps_low_share', 'rtf_avg', 'rtf_min']


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    kw = dict(a.split('=', 1) for a in sys.argv[1:])
    name = kw.get('out', 'accept')
    proc, sim = aero.launch()
    sim.s.settimeout(600)
    out = {}
    try:
        for ph in ('standard', 'jolt'):
            rows, first = [], None
            for i in range(int(kw.get(ph, 0))):
                r = sim('mission', mission=kw.get('mission', 'square'), physics=ph, seed=int(kw.get('seed', 1)), name='%s_%s_%02d' % (name, ph, i + 1))
                res = r.get('result', {'passed': False, 'error': r.get('error')})
                first = first or r.get('run')
                rows.append(res)
                print(ph, i + 1, 'PASS' if res['passed'] else 'FAIL', res.get('error'), {k: res.get('metrics', {}).get(k) for k in KEYS}, flush=True)
            if not rows:
                continue
            m = [r['metrics'] for r in rows if r.get('metrics') and r['passed']]
            rep = sim('repeat', run=first).get('result', {})
            out[ph] = {'passed': sum(r['passed'] for r in rows), 'total': len(rows), 'spread': {k: [min(x[k] for x in m), max(x[k] for x in m)] for k in KEYS} if m else {},
                       'repeat': rep.get('repeat'), 'repeat_passed': rep.get('passed')}
            print(json.dumps({ph: out[ph]}, ensure_ascii=False), flush=True)
    finally:
        with open(os.path.join(aero.ROOT, 'runs', name + '.json'), 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        try:
            sim('quit')
            proc.wait(10)
        except Exception:
            proc.kill()
    return 0 if out and all(o['passed'] == o['total'] and o['repeat_passed'] for o in out.values()) else 1


if __name__ == '__main__':
    sys.exit(main())
