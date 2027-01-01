#!/usr/bin/env python3
"""One HTML page about a generated dataset: verdict, main numbers, pictures with boxes, histograms. Works offline.

  report.py <dataset dir> [--open]      writes report.html into the folder

Needs numpy and Pillow.
"""
import argparse
import base64
import html
import io
import json
import os
import sys
import webbrowser

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_dataset as chk

RU = chk.RU
COLOR = {'drone': '#338ced', 'plane': '#e76624', 'rover': '#00a888', 'person': '#d28e05', 'car': '#e24d8b', 'bird': '#0aac23'}
MARK = {'ok': ('✓', '#0aac23', 'в порядке'), 'warn': ('!', '#fbb315', 'замечание'), 'fail': ('✕', '#dc3c3d', 'ошибка')}
CSS = """
:root{color-scheme:dark;--page:#0b0b0b;--card:#191919;--ink:#efefef;--dim:#9c9c9c;--line:#303030;--axis:#474747;--blue:#338ced}
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1120px;margin:0 auto;padding:36px 24px 60px}h1{font-size:34px;line-height:1.2;margin:6px 0 8px;font-weight:650;text-wrap:balance}
h2{font-size:19px;margin:44px 0 4px;font-weight:600}h3{font-size:15px;margin:0;font-weight:600}p{margin:0 0 12px;max-width:75ch}.dim{color:var(--dim)}
.badge{display:inline-flex;align-items:center;gap:8px;color:var(--dim)}.dot{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:50%;color:#0b0b0b;font-size:12px;font-weight:800;flex:none}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin:26px 0 0}.card{background:var(--card);border-radius:10px;padding:16px 18px;min-width:0}
.tile b{display:block;font-size:30px;line-height:1.25;font-weight:600}.tile span{color:var(--dim);font-size:13px}
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:10px;margin-top:14px}.shots figure{margin:0}.shots img{width:100%;display:block;border-radius:6px}
figcaption{color:var(--dim);font-size:12.5px;padding-top:4px}.crops{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px}.crops figure{margin:0;width:104px}.crops img{width:104px;height:104px;border-radius:6px;display:block;image-rendering:pixelated}
.legend{display:flex;flex-wrap:wrap;gap:6px 18px;color:var(--dim);font-size:13px;margin-top:8px}.legend i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.charts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr));gap:12px;margin-top:14px}svg{display:block;width:100%;height:auto;margin-top:10px}svg text{fill:var(--dim);font-size:12px}svg .v{fill:var(--ink)}
rect.hit{fill:transparent}rect.hit:hover{fill:rgba(255,255,255,.06)}details{margin-top:6px;font-size:13px;color:var(--dim)}summary{cursor:pointer}
.wide{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px}td,th{text-align:left;padding:8px 14px 8px 0;border-bottom:1px solid var(--line);vertical-align:top;font-weight:400}th{color:var(--dim)}td .dot{width:18px;height:18px;font-size:11px}
code{font:13px ui-monospace,Consolas,monospace;background:#262626;border-radius:4px;padding:2px 6px;overflow-wrap:anywhere}
#tip{position:fixed;pointer-events:none;background:#2a2a2a;border-radius:6px;padding:6px 10px;font-size:13px;opacity:0;box-shadow:0 4px 16px rgba(0,0,0,.5)}
"""
JS = """const t=document.getElementById('tip');addEventListener('mousemove',e=>{const h=e.target.closest&&e.target.closest('[data-tip]');t.style.opacity=h?1:0;
if(h){t.textContent=h.dataset.tip;t.style.left=Math.min(e.clientX+14,innerWidth-t.offsetWidth-8)+'px';t.style.top=(e.clientY+16)+'px'}})"""


def esc(x):
    return html.escape(str(x), quote=True)


def num(v):
    return '{:,}'.format(int(v)).replace(',', '\u202f')


def plural(n, one, few, many):
    n = abs(int(n))
    return many if 10 < n % 100 < 20 else one if n % 10 == 1 else few if 1 < n % 10 < 5 else many


def dot(s):
    return '<span class="dot" style="background:%s" title="%s">%s</span>' % (MARK[s][1], MARK[s][2], MARK[s][0])


def jpg(im, q=82):
    b = io.BytesIO()
    im.save(b, 'JPEG', quality=q)
    return 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()


def ticks(top):
    for s in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 50000, 100000, 500000, 10 ** 6, 10 ** 7):
        if top / s <= 4:
            return [i * s for i in range(int(np.ceil(top / s)) + 1)]
    return [0, top]


def table(head, rows):
    return '<details><summary>Таблица</summary><table><tr>%s</tr>%s</table></details>' % (''.join('<th>%s</th>' % h for h in head),
        ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % esc(c) for c in r) for r in rows))


def columns(title, sub, names, vals, unit, tips=None):
    """Histogram. unit: genitive forms of what is counted"""
    W, H, L, B, T = 480, 220, 44, 28, 18
    tk = ticks(max(vals + [1]))
    y = lambda v: T + (H - T - B) * (1 - v / tk[-1])
    bw = (W - L) / len(vals)
    out = ''.join('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="%s"/><text x="%d" y="%.1f" text-anchor="end">%s</text>' % (L, W, y(t), y(t), 'var(--line)' if t else 'var(--axis)', L - 8, y(t) + 4, num(t)) for t in tk)
    peak = vals.index(max(vals))
    for i, v in enumerate(vals):
        x, w = L + bw * i, min(24, bw - 2)
        if v:
            h, x0 = H - B - y(v), x + (bw - w) / 2
            r = min(4, h)
            out += '<path fill="var(--blue)" d="M%.1f %.1fv%.1fq0 %.1f %.1f %.1fh%.1fq%.1f 0 %.1f %.1fv%.1fz"/>' % (x0, H - B, -(h - r), -r, r, -r, w - 2 * r, r, r, r, h - r)
        if i == peak and v:
            out += '<text class="v" x="%.1f" y="%.1f" text-anchor="middle">%s</text>' % (x + bw / 2, y(v) - 5, num(v))
        out += '<text x="%.1f" y="%d" text-anchor="middle">%s</text>' % (x + bw / 2, H - 9, esc(names[i]))
        out += '<rect class="hit" x="%.1f" y="%d" width="%.1f" height="%d" data-tip="%s: %s %s"/>' % (x, T, bw, H - T - B, esc((tips or names)[i]), num(v), plural(v, *unit))
    return '<div class="card"><h3>%s</h3><div class="dim">%s</div><svg viewBox="0 0 %d %d" role="img" aria-label="%s">%s</svg>%s</div>' % (title, sub, W, H, esc(title), out, table([sub, unit[2]], zip(tips or names, vals)))


def bars(title, sub, rows, unit):
    """rows: name, value, colour"""
    W, L, S = 480, 84, 34
    top = max([r[1] for r in rows] + [1])
    out = ''
    for i, (n, v, c) in enumerate(rows):
        y, w = i * S + 8, (W - L - 56) * v / top
        out += '<text class="v" x="%d" y="%d" text-anchor="end">%s</text>' % (L - 10, y + 14, esc(n))
        if v:
            r = min(4, w)
            out += '<path fill="%s" d="M%d %dh%.1fq%.1f 0 %.1f %.1fv%.1fq0 %.1f %.1f %.1fh%.1fz"/>' % (c, L, y, w - r, r, r, r, 18 - 2 * r, r, -r, r, -(w - r))
        out += '<text x="%.1f" y="%d">%s</text><rect class="hit" x="0" y="%d" width="%d" height="%d" data-tip="%s: %s %s"/>' % (L + w + 8, y + 14, num(v), y - 8, W, S, esc(n), num(v), plural(v, *unit))
    return '<div class="card"><h3>%s</h3><div class="dim">%s</div><svg viewBox="0 0 %d %d" role="img" aria-label="%s">%s</svg>%s</div>' % (title, sub, W, len(rows) * S + 6, esc(title), out, table(['Класс', unit[2]], [r[:2] for r in rows]))


def hist(vals, edges):
    v = np.asarray(vals, float)
    return [int(((v >= a) & (v < b)).sum()) for a, b in zip(edges[:-1], edges[1:])]


def font(size):
    for f in ('segoeui.ttf', 'DejaVuSans.ttf', 'arial.ttf'):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def shot(d, f, w=640):
    """Frame with the boxes of the YOLO file, as a training program would read them"""
    im = Image.open(os.path.join(d, f['file'])).convert('RGB')
    W0, H0 = im.size
    im = im.resize((w, round(w * H0 / W0)), Image.LANCZOS)
    g, fn = ImageDraw.Draw(im), font(13)
    names = {o['yolo']: o['name'] for o in f['objects']}
    with open(chk.path(d, 'labels', f, 'txt')) as t:
        for line in t:
            c, x, y, bw, bh = map(float, line.split())
            n = names.get(int(c), '?')
            b = [(x - bw / 2) * w - 2, (y - bh / 2) * im.height - 2, (x + bw / 2) * w + 2, (y + bh / 2) * im.height + 2]
            col = COLOR.get(n, '#ffffff')
            g.rectangle(b, outline=col, width=2)
            if b[2] - b[0] < 26 and len(names) > 0 and len(f['objects']) > 3:
                continue                     # a crowd: the colour is enough, tags would cover the targets
            tw = g.textlength(RU.get(n, n), fn)
            ty = b[1] - 18 if b[1] > 20 else b[3] + 1
            tx = min(max(b[0], 0), w - tw - 8)
            g.rectangle([tx, ty, tx + tw + 8, ty + 17], fill=col)
            g.text((tx + 4, ty), RU.get(n, n), fill='#0b0b0b', font=fn)
    return im


def pick(frames, n):
    """Different pictures: most of them with objects, one empty, spread over brightness"""
    full = sorted((f for f in frames if f['objects']), key=lambda f: f['luma'])
    empty = [f for f in frames if not f['objects']][:1]
    k = min(n - len(empty), len(full))
    return [full[int((i + 0.5) * len(full) / k)] for i in range(k)] + empty if k else empty


def crops(d, frames):
    """The smallest objects of every class, enlarged"""
    best = {}
    for f in frames:
        for o in f['objects']:
            if o['visible'] > 0.9 and o['truncated'] == 0:
                best.setdefault(o['name'], []).append((chk.side(o), f, o))
    out = ''
    for n, v in sorted(best.items(), key=lambda x: x[1][0][2]['yolo']):
        v.sort(key=lambda x: x[0])
        for s, f, o in [v[int(len(v) * q)] for q in ((0.02, 0.2, 0.5) if len(best) < 4 else (0.02, 0.3))]:
            b, h = o['box'], max(s * 0.8, 8)
            cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            im = Image.open(os.path.join(d, f['file'])).convert('RGB').crop([int(cx - h), int(cy - h), int(cx + h), int(cy + h)]).resize((104, 104), Image.NEAREST if s < 40 else Image.LANCZOS)
            out += '<figure><img src="%s" alt="%s"><figcaption>%s, %d px<br>%.0f м</figcaption></figure>' % (jpg(im, 88), RU.get(n, n), RU.get(n, n), s, o['dist'])
    return out


def compare(d):
    p = os.path.join(d, 'compare.json')
    if not os.path.exists(p):
        return '<h2>Помогает ли набор нейросети</h2><p class="dim">Ещё не проверено. Нужны реальные снимки с рамками: <code>python py/train_compare.py %s --real папка_со_снимками</code></p>' % esc(d.replace('\\', '/'))
    with open(p, encoding='utf-8') as f:
        c = json.load(f)
    fm = lambda m: '%.3f <span class="dim">±%.3f</span>' % (m['mean'], m['std']) if m and m.get('mean') is not None else '<span class="dim">нет</span>'
    keys = list(c['metrics'])
    rows = ''.join('<tr><td>%s</td><td>%s</td><td class="dim">%.3f–%.3f</td>%s</tr>' % (esc(x['title']), num(x['images']), x['ci95'][0], x['ci95'][1], ''.join('<td>%s</td>' % fm(x['summary'][k]) for k in keys)) for x in c['arms'].values())
    state = 'warn' if c['mechanics_test'] or c['passed'] is None else 'ok' if c['passed'] else 'fail'
    lead = 'Проверка механики, а не качества: вместо реальных снимков взята синтетика' if c['mechanics_test'] else c['verdict']
    return '<h2>Помогает ли набор нейросети</h2><p class="badge">%s %s</p>%s<div class="wide"><table><tr><th>На чём училась</th><th>Снимков</th><th>mAP50, интервал 95%%</th>%s</tr>%s</table></div><p class="dim" style="margin-top:10px">%s</p>' % (
        dot(state), esc(lead), ''.join('<p class="dim">%s</p>' % esc(x) for x in ([c['verdict']] if c['mechanics_test'] else []) + c['notes']), ''.join('<th>%s</th>' % esc(c['metrics'][k]) for k in keys), rows, esc(c['how']))


def build(d):
    m, frames, _ = chk.read(d)
    p = os.path.join(d, 'check.json')
    if os.path.exists(p) and os.path.getmtime(p) >= os.path.getmtime(os.path.join(d, 'meta.json')):
        with open(p, encoding='utf-8') as f:
            c = json.load(f)
    else:
        c = chk.check(d, 1000)
    obj = [o for f in frames for o in f['objects']]
    side = [chk.side(o) for o in obj]
    bad = [r for r in c['rows'] if r['status'] == 'fail']
    warn = [r for r in c['rows'] if r['status'] == 'warn']
    n = len(frames)
    if bad:
        head = 'Набор использовать нельзя: ' + '; '.join(r['title'][0].lower() + r['title'][1:] for r in bad[:2]) + ' — проверка не прошла'
    else:
        head = 'Разметка верна, набор готов к обучению' + (' с оговорками' if warn else '')
    say = '%s %s, %s %s. ' % (num(n), plural(n, 'кадр', 'кадра', 'кадров'), num(len(obj)), plural(len(obj), 'объект', 'объекта', 'объектов'))
    if m['stopped']:
        say += 'Остановлен раньше времени: просили %s. ' % num(m['asked'])
    if warn:
        say += 'Замечания: ' + '; '.join('%s — %s' % (r['title'].lower(), r['note'] or r['value']) for r in warn) + '.'
    small = 100 * float(np.mean(np.array(side) < 16)) if side else 0
    empty = 100 * sum(not f['objects'] for f in frames) / max(n, 1)
    dist = [o['dist'] for o in obj]
    tiles = [(num(n), 'кадров %d×%d' % (m['width'], m['height'])), (num(len(obj)), 'объектов с рамками'), ('%.0f%%' % small, 'целей мельче 16 px'), ('%.0f%%' % empty, 'кадров без целей'),
             ('%.0f м' % (np.median(dist) if dist else 0), 'половина целей ближе')]
    ex = [5, 8, 12, 16, 24, 32, 48, 64, 96, 128, 256, 1e9]
    ed = [0, 5, 10, 20, 40, 80, 160, 320, 1e9]
    rng = lambda e, u: ['%d–%d %s' % (a, b, u) if b < 1e8 else 'от %d %s' % (a, u) for a, b in zip(e[:-1], e[1:])]
    low = lambda e: ['%d' % a if b < 1e8 else '%d+' % a for a, b in zip(e[:-1], e[1:])]
    O, K = ('объект', 'объекта', 'объектов'), ('кадр', 'кадра', 'кадров')
    names = {int(k) - 1: v for k, v in m['classes'].items()}
    ids = [i for i in m['class_ids']]
    lum = [f['luma'] * 100 for f in frames]
    charts = columns('Размер целей', 'Длинная сторона рамки, px', low(ex), hist(side, ex), O, rng(ex, 'px')) \
        + bars('Классы', 'Сколько объектов', [(RU.get(names[i], names[i]), sum(o['yolo'] == i for o in obj), COLOR.get(names[i], '#338ced')) for i in ids], O) \
        + columns('Дальность', 'До ближайшей точки цели, м', low(ed), hist(dist, ed), O, rng(ed, 'м')) \
        + columns('Свет', 'Средняя яркость кадра, % от белого', ['%d' % i for i in range(0, 100, 10)], hist(lum, list(range(0, 100, 10)) + [101]), K, ['%d–%d%%' % (i, i + 10) for i in range(0, 100, 10)])
    legend = ''.join('<span><i style="background:%s"></i>%s, класс %d</span>' % (COLOR.get(names[i], '#fff'), RU.get(names[i], names[i]), i) for i in ids)
    shots = ''.join('<figure><img src="%s" alt="Кадр %d"><figcaption>№ %d · солнце %.0f° · облака %.0f%%%s</figcaption></figure>' % (jpg(shot(d, f)), f['id'], f['id'], f['weather']['sun_elev'], 100 * f['weather']['clouds'],
                    ' · смаз %.0f px' % np.hypot(*f['faults']['motion_px']) if any(f['faults']['motion_px']) else '') for f in pick(frames, 12))
    checks = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td><td class="dim">%s</td></tr>' % (dot(r['status']), esc(r['title']), esc(r['value']), esc(r['note'])) for r in c['rows'])
    v = m['versions']
    page = """<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><style>%s</style></head><body><main>
<div class="badge">%s Датасет «%s»</div><h1>%s</h1><p class="dim">%s</p><div class="tiles">%s</div>
<h2>Кадры с разметкой</h2><p class="dim">Рамки прочитаны из файлов YOLO, как их увидит программа обучения.</p><div class="legend">%s</div><div class="shots">%s</div>
<h2>Мелкие цели крупно</h2><div class="crops">%s</div>
<h2>Из чего состоит</h2><div class="charts">%s</div>
%s
<h2>Проверка разметки</h2><div class="wide"><table>%s</table></div>
<h2>Как обучать</h2><p><code>yolo detect train model=yolov8n.yaml data=%s classes=%s</code></p>
<p class="dim">Номера классов постоянные, поэтому наборы можно смешивать. Для других программ есть annotations_coco.json, маски и глубина в метрах.</p>
<details><summary>Как повторить этот набор</summary><p style="margin-top:8px">Сценарий %s, seed %d, %dx%d. Aeronautica %s, Godot %s, %s. Сделан %s за %.0f с, %.0f кадров в минуту.</p></details>
</main><div id="tip"></div><script>%s</script></body></html>""" % (
        esc(m['title']), CSS, dot(c['verdict']), esc(m['title']), esc(head), esc(say), ''.join('<div class="card tile"><b>%s</b><span>%s</span></div>' % t for t in tiles), legend, shots, crops(d, frames), charts, compare(d), checks,
        esc(os.path.join(os.path.abspath(d), 'dataset.yaml')), esc(json.dumps(ids).replace(' ', '')), esc(m['scenario']), m['seed'], m['width'], m['height'], esc(v['app']), esc(v['godot']), esc(v['gpu']), esc(m['created'].replace('T', ' ')), m['seconds'], m['frames_per_minute'], JS)
    out = os.path.join(d, 'report.html')
    with open(out, 'w', encoding='utf-8') as f:
        f.write(page)
    return out, c


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('dir')
    p.add_argument('--open', action='store_true')
    a = p.parse_args()
    for f in filter(None, (sys.stdout, sys.stderr)):      # a program without a console has none
        f.reconfigure(encoding='utf-8')
    if not os.path.exists(os.path.join(a.dir, 'meta.json')):
        sys.exit('Отчёт пока есть только для датасетов: в папке нет meta.json')
    out, c = build(a.dir)
    print(out, c['verdict'])
    if a.open:
        webbrowser.open('file:///' + os.path.abspath(out).replace('\\', '/'))


if __name__ == '__main__':
    main()
