#!/usr/bin/env python3
"""MCP server of the simulator: stdio, standard library only.

  claude mcp add aeronautica -- python <repo>/py/mcp_server.py
"""
import base64
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aeronautica as aero

PORT = int(os.environ.get('AERO_PORT', 8770))
RUNS = os.path.join(aero.ROOT, 'runs')
NUM, STR, INT = {'type': 'number'}, {'type': 'string'}, {'type': 'integer'}
PHYS = {'type': 'string', 'enum': ['standard', 'jolt']}
VID = dict(INT, description='vehicle number from sim_status, default 0')


def T(desc, props=None, req=()):
    return {'description': desc, 'inputSchema': {'type': 'object', 'properties': props or {}, 'required': list(req), 'additionalProperties': False}}


TOOLS = {
    'sim_start': T('Open the simulator window if it is not running.'),
    'sim_quit': T('Close the simulator.'),
    'sim_status': T('State of the simulator, vehicles, weather and the current mission.'),
    'fly': T('Put a copter on the range and start its autopilot (simulated ArduPilot only). Ends the previous flight.',
             {'count': dict(INT, minimum=1, maximum=10), 'physics': PHYS, 'seed': INT}),
    'takeoff': T('Arm the simulated copter and take off. Answers after lift-off or with the reason of a refusal.', {'id': VID, 'alt': dict(NUM, minimum=2, maximum=300)}, ['alt']),
    'goto': T('Fly to a point, metres east and north of the range centre.', {'id': VID, 'east': NUM, 'north': NUM, 'alt': dict(NUM, minimum=2, maximum=300)}, ['east', 'north', 'alt']),
    'set_mode': T('Change the flight mode.', {'id': VID, 'mode': {'type': 'string', 'enum': ['GUIDED', 'LOITER', 'RTL', 'LAND', 'BRAKE']}}, ['mode']),
    'weather': T('Wind and light. wind and gust in m/s, wind_dir and sun angles in degrees, clouds and fog 0..1.',
                 {k: NUM for k in ('wind', 'gust', 'wind_dir', 'sun_elev', 'sun_az', 'clouds', 'fog')}),
    'screenshot': T('Picture from the simulator window or from the on-board camera.', {'camera': {'type': 'string', 'enum': ['window', 'onboard']}}),
    'run_mission': T('Fly a whole mission on a fresh copter, check it and write the passport. Takes a few minutes. '
                     'mission is a name from configs/missions; or give points [[east, north, alt], ...] from the take-off place.',
                     {'mission': STR, 'points': {'type': 'array', 'items': {'type': 'array', 'items': NUM, 'minItems': 3, 'maxItems': 3}}, 'physics': PHYS, 'seed': INT, 'name': STR}),
    'repeat_run': T('Fly again exactly as the passport of a run says and compare the results.', {'run': STR}, ['run']),
    'make_dataset': T('Start generating a labelled dataset (YOLO, COCO, masks, depth). Answers at once; watch it with dataset_status. About 150-300 frames a minute. '
                      'scenario: sky = drones, planes and birds against the sky; range = all classes on the ground and in the air.',
                      {'count': dict(INT, minimum=1, maximum=100000), 'scenario': {'type': 'string', 'enum': ['sky', 'range']},
                       'classes': {'type': 'array', 'items': {'type': 'string', 'enum': ['drone', 'plane', 'rover', 'person', 'car', 'bird']}, 'description': 'default: all of the scenario'},
                       'width': INT, 'height': INT, 'seed': dict(INT, description='same seed, same labels'), 'val': dict(NUM, description='share of the validation part, default 0.15'),
                       'masks': {'type': 'boolean'}, 'depth': {'type': 'boolean'}, 'name': STR}, ['count']),
    'dataset_status': T('Progress of the generation. When it is over, checks the labels and builds report.html.', {'name': dict(STR, description='folder in runs, default: the last one')}),
    'dataset_stop': T('Stop the generation and keep the frames that are ready.'),
    'list_runs': T('Finished runs that have a passport, with verdicts.'),
}


class ToolError(Exception):
    pass


def sim():
    try:
        return aero.Sim(PORT, timeout=900)
    except OSError:
        raise ToolError('The simulator is not running. Call sim_start first.')


def text(x):
    return [{'type': 'text', 'text': x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)}]


def ask(cmd, **kw):
    try:
        r = sim()(cmd, **kw)
    except (OSError, ConnectionError, ValueError) as e:
        raise ToolError('The simulator did not answer: %s' % e)
    if not r.get('ok'):
        raise ToolError(r.get('error') or 'The simulator refused the command.')
    return r


def dataset_status(name):
    d = None
    if name:
        if os.path.basename(name) != name or name in ('.', '..'):
            raise ToolError('name is a folder in runs, not a path')
        d = os.path.join(RUNS, name)
    try:
        s = sim()('status')['dataset']
        if s['running'] and (d is None or os.path.basename(s['dir']) == name):
            return s
        d = d or s['dir']
    except (ToolError, OSError, ValueError):
        if d is None:
            raise ToolError('The simulator is not running. Give the name of the dataset.')
    if not d or not os.path.exists(os.path.join(d, 'meta.json')):
        raise ToolError('There is no finished dataset %s' % (name or ''))
    r = subprocess.run([sys.executable, os.path.join(aero.ROOT, 'py', 'report.py'), d], stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8')
    if r.returncode:
        raise ToolError('The report failed: %s' % r.stderr[-500:])
    out = {'running': False, 'dir': d, 'report': os.path.join(d, 'report.html')}
    for k, f in (('check', 'check.json'), ('compare', 'compare.json')):
        p = os.path.join(d, f)
        if os.path.exists(p):
            with open(p, encoding='utf-8') as q:
                j = json.load(q)
            out[k] = j if k == 'check' else {'verdict': j['verdict'], 'mechanics_test': j['mechanics_test']}
    return out


def call(name, a):
    if name == 'sim_start':
        try:
            aero.Sim(PORT)('status')
            return text('already running')
        except (OSError, ConnectionError):
            aero.launch(port=PORT)
            return text('started')
    if name == 'sim_quit':
        return text(ask('quit'))
    if name == 'sim_status':
        return text(ask('status'))
    if name == 'screenshot':
        r = ask('onboard' if a.get('camera') == 'onboard' else 'screenshot', name='mcp')
        with open(r['path'], 'rb') as f:
            d = base64.b64encode(f.read()).decode()
        return [{'type': 'image', 'data': d, 'mimeType': 'image/png' if r['path'].endswith('.png') else 'image/jpeg'}]
    if name == 'run_mission':
        a = dict(a)
        if 'points' in a:
            if 'mission' in a:
                raise ToolError('Give either mission or points.')
            p = a.pop('points')
            a['mission'] = {'name': 'custom', 'alt': p[0][2] if p else 10, 'points': p}
        return text(ask('mission', **a))
    if name == 'repeat_run':
        return text(ask('repeat', run=a['run']))
    if name == 'make_dataset':
        return text(ask('dataset', **a))
    if name == 'dataset_status':
        return text(dataset_status(a.get('name')))
    if name == 'list_runs':
        out = []
        for d in sorted(os.listdir(RUNS)) if os.path.isdir(RUNS) else []:
            p = os.path.join(RUNS, d, 'passport.json')
            if os.path.exists(p):
                with open(p, encoding='utf-8') as f:
                    j = json.load(f)
                out.append({'run': d, 'created': j.get('created'), 'physics': j.get('physics'), 'passed': j['result']['passed'], 'error': j['result']['error']})
        return text(out)
    if name == 'fly':
        a = dict(a, kind='copter')
    return text(ask({'set_mode': 'mode'}.get(name, name), **a))


def handle(m):
    meth, p = m.get('method'), m.get('params') or {}
    if meth == 'initialize':
        return {'protocolVersion': p.get('protocolVersion') if p.get('protocolVersion') in ('2024-11-05', '2025-03-26', '2025-06-18') else '2025-06-18',
                'capabilities': {'tools': {}}, 'serverInfo': {'name': 'aeronautica', 'version': '0.1.0'},
                'instructions': 'UAV simulator. Everything here is simulated, no real vehicle is controlled. Usual order: sim_start, run_mission, screenshot, list_runs. Datasets: make_dataset, dataset_status.'}
    if meth == 'ping':
        return {}
    if meth == 'tools/list':
        return {'tools': [dict(v, name=k) for k, v in TOOLS.items()]}
    if meth == 'tools/call':
        n, a = p.get('name'), p.get('arguments') or {}
        if n not in TOOLS:
            raise KeyError('unknown tool %s' % n)
        s = TOOLS[n]['inputSchema']
        try:
            bad = [k for k in a if k not in s['properties']] + [k for k in s['required'] if k not in a]
            if bad:
                raise ToolError('Wrong or missing arguments: %s' % ', '.join(bad))
            return {'content': call(n, a)}
        except (ToolError, RuntimeError, TimeoutError, OSError) as e:
            return {'content': text(str(e)), 'isError': True}
    raise KeyError('unknown method %s' % meth)


def main():
    out = sys.stdout.buffer
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        i = None
        try:
            m = json.loads(line)
            i = m.get('id')
            r = handle(m) if i is not None else None
            if i is None:
                continue
            a = {'jsonrpc': '2.0', 'id': i, 'result': r}
        except ValueError as e:
            a = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': str(e)}}
        except KeyError as e:
            a = {'jsonrpc': '2.0', 'id': i, 'error': {'code': -32601, 'message': str(e.args[0])}}
        out.write((json.dumps(a, ensure_ascii=False) + '\n').encode())
        out.flush()


if __name__ == '__main__':
    main()
