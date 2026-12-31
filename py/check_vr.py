#!/usr/bin/env python3
"""Flight with the VR picture, without a headset: Godot's phone interface draws the same two eyes.

  check_vr.py [quality=low]      AERO_APP=<path to Aeronautica.exe> checks a built package
"""
import sys
import time

import aeronautica as A

sys.stdout.reconfigure(encoding='utf-8')
bad = 0


def ok(name, good, info=''):
    global bad
    bad += not good
    print('PASS' if good else 'FAIL', name, info, flush=True)


def fps():
    time.sleep(2)
    f = []
    for _ in range(8):
        f.append(s('status')['fps'])
        time.sleep(0.4)
    return sorted(f)[4], min(f)


kw = dict(a.split('=', 1) for a in sys.argv[1:])
# the button of the settings: the program starts again with OpenXR switched on and tells that there is no headset
p, s = A.launch('--quality', 'low', '--bench', '8781', '--hw', '14565', port=8792)
s('graphics', panel=True)
time.sleep(1)
s('screenshot', name='vr_settings')
for k in (1, 2):                    # twice: the headset may be plugged in after the first try
    s('weather', clouds=0.77)       # a new start is known by the usual weather
    s('vr', button=True)
    new = False
    for _ in range(80):
        time.sleep(0.4)
        try:
            s = A.Sim(8792)
            new = s('status')['weather']['clouds'] != 0.77
            if new:
                break
        except (OSError, ConnectionError):
            pass
    ok('перезапуск кнопкой, раз %d' % k, new)
time.sleep(1)
s('screenshot', name='vr_restarted')
s('quit')
time.sleep(1)
p, s = A.launch('--quality', kw.get('quality', 'low'), '--bench', '8781', '--hw', '14565', '--instance', '30', port=8791)
try:
    r = s('vr', on=True)
    ok('без шлема понятный отказ', not r['ok'] and 'Шлем' in r['error'], r['error'])
    r = s('vr', on=True, test=True)
    time.sleep(1)
    ok('меню на экране в шлеме', s('vr')['shows'] == 'screen', r['error'])
    s('fly', kind='copter', physics='standard', preset='fpv5')
    s('camera', mode=1)
    r = s('takeoff', id=30, alt=12)
    ok('взлёт', r['ok'], r)
    ok('внутри дрона', s('vr')['shows'] == 'inside')
    s('goto', id=30, east=30, north=20, alt=12)
    f = fps()
    s('vr', shot='vr_fly')
    s('vr', on=False)
    w = fps()
    ok('кадры в шлеме не хуже 80% от окна', f[0] > w[0] * 0.8, (f, w))
    s('vr', on=True, test=True)
    time.sleep(1)
    s('radio', video='analog', noise_db=42)
    time.sleep(0.5)
    ok('помехи в шлеме', s('vr', shot='vr_noise')['ok'])
    s('radio', noise_db=0)
    s('vr', vr_level=True)
    s('camera', mode=2)
    time.sleep(1)
    s('vr', shot='vr_ground')
    s('camera', mode=1)
    s('vr', vr_mode='screen')
    f = fps()
    ok('экран, как в FPV-очках', s('vr')['shows'] == 'screen', f)
    s('vr', shot='vr_screen')
    s('screenshot', name='vr_window')
    s('vr', on=False)
    time.sleep(1)
    s('screenshot', name='vr_off')
    v = s.vehicle(30)
    ok('летит дальше после выключения', v['armed'] and v['rel_alt'] > 10 and not s('vr')['on'], (v['mode'], v['rel_alt']))
finally:
    try:
        s('quit')
        p.wait(6)
    except Exception:
        p.kill()
print('ошибок', bad)
sys.exit(bad > 0)
