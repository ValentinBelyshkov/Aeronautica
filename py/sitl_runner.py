#!/usr/bin/env python3
"""Runs ArduPilot SITL instances and a small UDP relay between them and the simulator.

Runs where the ArduPilot binaries are: Linux, macOS, WSL, or Windows with a Cygwin build (--bin-dir). Only the standard library is used.

  sitl_runner.py --vehicle copter --count 2 --home 55.75,37.61,150,0 [--ardupilot ~/ardupilot] [--params extra.parm]

Vehicle i (from 0):  physics relay  UDP 9502 + 10 i   (the simulator says HELLO here)
                     MAVLink        TCP 5790 + 10 i   ground station (Mission Planner, QGroundControl)
                                    TCP 5792 + 10 i   simulator window
                                    TCP 5793 + 10 i   scripts, MCP
The relay lets the simulator speak first, so a Windows host needs no inbound firewall rule for WSL.
"""
import argparse
import math
import os
import select
import shutil
import signal
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__)))
WIN = {'copter': 'ArduCopter.exe', 'plane': 'ArduPlane.exe', 'rover': 'ArduRover.exe'}
BIN = {'copter': 'arducopter', 'plane': 'arduplane', 'rover': 'ardurover'}
STOCK = {'copter': 'Tools/autotest/default_params/copter.parm', 'plane': None, 'rover': 'Tools/autotest/default_params/rover.parm'}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--vehicle', choices=list(BIN), default='copter')
    ap.add_argument('--count', type=int, default=1)
    ap.add_argument('--first', type=int, default=0, help='number of the first instance (to add vehicles)')
    ap.add_argument('--home', action='append', default=[], help='lat,lon,alt,yaw; repeat for every vehicle')
    ap.add_argument('--ardupilot', default=os.environ.get('ARDUPILOT', '~/ardupilot'))
    ap.add_argument('--bin-dir', default='', help='folder with ready binaries instead of an ArduPilot source tree')
    ap.add_argument('--params', default='', help='extra parameter files, comma separated')
    ap.add_argument('--base-port', type=int, default=5790)
    ap.add_argument('--idle', type=float, default=40, help='stop when the simulator is silent for this many seconds')
    ap.add_argument('--work', default='~/.aeronautica/sitl')
    ap.add_argument('--log', default='', help='also write messages to this file, the simulator shows errors from it')
    a = ap.parse_args()
    if a.log:
        sys.stdout = open(a.log, 'w', encoding='utf-8', buffering=1)
    root = os.path.expanduser(a.ardupilot)
    exe = os.path.join(root, 'build/sitl/bin', BIN[a.vehicle])
    if a.bin_dir:
        exe = os.path.abspath(os.path.join(os.path.expanduser(a.bin_dir), (WIN if os.name == 'nt' else BIN)[a.vehicle]))
    if not os.access(exe, os.X_OK):
        print('ERROR no %s: build it with  cd %s && ./waf configure --board sitl && ./waf %s' % (exe, root, a.vehicle), flush=True)
        return 2
    homes = a.home or ['55.752,37.6175,150,0']
    procs, links = [], {}

    def stop(*_):
        for p in procs:
            if p.poll() is None:
                p.terminate()
        t = time.time() + 2
        for p in procs:
            try:
                p.wait(max(0.1, t - time.time()))
            except subprocess.TimeoutExpired:
                p.kill()
        os._exit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    for k in range(a.count):
        i = a.first + k
        up = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        down = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # the previous flight may still be closing
        for s, addr in ((up, ('127.0.0.1', 9002 + 10 * i)), (down, ('127.0.0.1' if os.name == 'nt' else '0.0.0.0', 9502 + 10 * i))):
            t = time.time() + 8
            while True:
                try:
                    s.bind(addr)
                    break
                except OSError as e:
                    if time.time() > t:
                        print('ERROR instance %d: ports are busy, another SITL is running (%s)' % (i, e), flush=True)
                        stop()
                    time.sleep(0.25)
        L = {'i': i, 'up': up, 'down': down, 'sitl': None, 'sim': None, 'last': None}
        links[up.fileno()] = ('up', L)
        links[down.fileno()] = ('down', L)
        wd = os.path.expanduser(os.path.join(a.work, '%s_%d' % (a.vehicle, i)))
        os.makedirs(wd, exist_ok=True)
        stock = os.path.join(root, STOCK[a.vehicle] or '-')
        parms = [stock] if os.path.exists(stock) else []
        parms.append(os.path.join(HERE, 'configs/params/%s.parm' % a.vehicle))
        parms += [p for p in a.params.split(',') if p]
        if a.bin_dir:       # short relative names: the package may lie in a folder with spaces, commas or Cyrillic
            for n, p in enumerate(parms):
                shutil.copyfile(p, os.path.join(wd, 'defaults_%d.parm' % n))
            parms = ['defaults_%d.parm' % n for n in range(len(parms))]
        # the simulator sets the pace; with speedup 1 SITL would also sleep and the picture would stutter
        cmd = [exe, '--model', 'JSON:127.0.0.1', '--speedup', '100', '--base-port', str(a.base_port + (10 * i if a.bin_dir else 0)),       # the 4.7 Windows build does not add the instance itself
               '-I%d' % i,
               '--sysid', str(i + 1), '--home', homes[min(k, len(homes) - 1)], '--defaults', ','.join(p.replace(os.sep, '/') for p in parms),
               '--serial0', 'tcp:0', '--serial1', 'tcp:2', '--serial2', 'tcp:3', '--wipe']
        log = open(os.path.join(wd, 'sitl.log'), 'wb')
        procs.append(subprocess.Popen(cmd, cwd=wd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL))
        print('START %s %d  relay udp %d  mavlink tcp %d' % (a.vehicle, i, 9502 + 10 * i, a.base_port + 10 * i), flush=True)
    t_seen = time.time() + 60          # a minute to start the simulator
    while True:
        for fd in select.select(list(links), [], [], 1.0)[0]:
            side, L = links[fd]
            try:
                d, addr = L[side].recvfrom(4096)
            except ConnectionResetError:       # Windows reports a closed UDP peer this way
                continue
            if side == 'up':
                L['sitl'] = addr
                L['last'] = d
                if L['sim']:
                    L['down'].sendto(d, L['sim'])
            elif d == b'HELLO':
                t_seen = max(t_seen, time.time())
                if L['sim'] != addr:
                    L['sim'] = addr
                    if L['last']:      # the frame SITL is waiting for an answer to
                        L['down'].sendto(L['last'], addr)
            elif d == b'QUIT':
                print('QUIT from the simulator', flush=True)
                stop()
            elif d[:2] == b'RC' and len(d) == 34:      # 16 channels, straight to the RC input port of SITL
                L['up'].sendto(d[2:], ('127.0.0.1', 5501 + 10 * L['i']))
            else:
                t_seen = max(t_seen, time.time())
                L['sim'] = addr
                if L['sitl']:
                    L['up'].sendto(d, L['sitl'])
        for p in procs:
            if p.poll() is not None:
                print('ERROR SITL exited with code %s, see %s' % (p.returncode, os.path.expanduser(a.work)), flush=True)
                stop()
        if time.time() - t_seen > a.idle:
            print('IDLE: the simulator is silent, stopping', flush=True)
            stop()


if __name__ == '__main__':
    sys.exit(main())
