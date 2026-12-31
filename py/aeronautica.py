#!/usr/bin/env python3
"""Control a running simulator from Python or the command line. Standard library only.

  aeronautica.py status
  aeronautica.py fly kind=copter count=2 physics=jolt
  aeronautica.py takeoff id=0 alt=15
"""
import json
import os
import socket
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Sim:
    def __init__(self, port=8770, timeout=180):
        self.s = socket.create_connection(('127.0.0.1', port), 5)
        self.s.settimeout(timeout)
        self.f = self.s.makefile('rb')

    def __call__(self, cmd, **kw):
        self.s.sendall((json.dumps(dict(kw, cmd=cmd)) + '\n').encode())
        line = self.f.readline()
        if not line:
            raise ConnectionError('simulator closed the connection')
        return json.loads(line)

    def vehicle(self, i=0):
        return next((v for v in self('status')['vehicles'] if v['id'] == i), None)

    def wait(self, cond, timeout, step=0.3):
        t = time.time() + timeout
        while time.time() < t:
            s = self('status')
            if cond(s):
                return s
            time.sleep(step)
        return None


def find_godot():
    cfg = {}
    p = os.path.join(ROOT, 'configs', 'local.json')
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            cfg = json.load(f)
    return os.environ.get('GODOT') or cfg.get('godot') or 'godot'


def launch(*args, port=8770, wait=90):
    """Start the simulator window and wait for its API. Returns (process, Sim)."""
    os.makedirs(os.path.join(ROOT, 'runs'), exist_ok=True)
    log = open(os.path.join(ROOT, 'runs', 'sim_%d.log' % port), 'wb')
    app = os.environ.get('AERO_APP')           # path to Aeronautica.exe: check a built package instead of the sources
    cmd = [app] if app else [find_godot(), '--path', os.path.join(ROOT, 'sim')]
    p = subprocess.Popen(cmd + ['--', '--api', str(port)] + [str(a) for a in args],
                         stdout=log, stderr=subprocess.STDOUT)
    t = time.time() + wait
    while time.time() < t:
        try:
            s = Sim(port)
            s('status')
            return p, s
        except (OSError, ConnectionError):
            if p.poll() is not None:
                raise RuntimeError('simulator exited with code %s' % p.returncode)
            time.sleep(0.5)
    raise TimeoutError('simulator did not open the API port %d' % port)


def parse(v):
    try:
        return json.loads(v)
    except ValueError:
        return v


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    kw = dict(a.split('=', 1) for a in sys.argv[2:])
    port = int(kw.pop('port', 8770))
    r = Sim(port)(sys.argv[1], **{k: parse(v) for k, v in kw.items()})
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(r, ensure_ascii=False, indent=1))
    sys.exit(0 if r.get('ok') else 1)
