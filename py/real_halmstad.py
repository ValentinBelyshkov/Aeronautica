#!/usr/bin/env python3
"""Turns the visible videos of the Halmstad "Drone-detection-dataset" (v1.0.0, CC0) into a YOLO set for train_compare.py.
Downloads nothing: give it a folder where the dataset already is.

  real_halmstad.py <dataset folder> --out <new folder>      [--every 8] [--helicopters negatives|drop] [--keep-internet]

Train, val and test are divided by CLIP, never by frame. Neighbouring clip numbers stay together, clips that look alike too.
The list is written once to split.json and used again later. LOOK at the pictures in <out>/look before any training:
the reader of the labels was checked by its authors on infrared clips only.

Needs numpy, Pillow, opencv-python, openpyxl (description of the clips) and mcos-decoder (labels).
"""
import argparse
import json
import os
import random
import re
import sys
from collections import Counter

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from train_compare import dhash, similar

OURS = {0: 'drone', 1: 'plane', 2: 'rover', 3: 'person', 4: 'car', 5: 'bird'}
CLASS = {'DRONE': 0, 'AIRPLANE': 1, 'BIRD': 5, 'HELICOPTER': None}
SHARE = {'train': 0.50, 'val': 0.15, 'test': 0.35}
NET = re.compile(r'youtube|internet|virtual airfield|sk678387|https?://|www\.', re.I)
CLIP = re.compile(r'^V_([A-Z]+)_(\d+)$', re.I)


def need(module, package):
    try:
        return __import__(module)
    except ImportError:
        sys.exit('Нет пакета %s. Поставить: python -m pip install %s' % (package, package))


def describe(root):
    """clip -> {'distance', 'internet', 'text'} out of the spreadsheet. The columns are not documented, so whole rows are searched"""
    books = [os.path.join(a, f) for a, _, b in os.walk(root) for f in b if f.lower().endswith('.xlsx') and not f.startswith('~')]
    out = {}
    if books:
        need('openpyxl', 'openpyxl')
        from openpyxl import load_workbook
        for p in books:
            for sheet in load_workbook(p, read_only=True, data_only=True):
                for row in sheet.iter_rows(values_only=True):
                    cells = [str(c).strip() for c in row if c is not None]
                    clips = [os.path.splitext(c)[0].upper() for c in cells if CLIP.match(os.path.splitext(c)[0])]
                    if len(clips) != 1:
                        continue
                    text = ' | '.join(cells)
                    d = next((c.lower() for c in cells if c.lower() in ('close', 'medium', 'distant')), None)
                    out[clips[0]] = {'distance': d, 'internet': bool(NET.search(text)), 'text': text}
    return out


def labels(path):
    """[(x, y, w, h) or None] for every frame"""
    try:
        from mcos_decoder import load_groundtruth
    except ImportError:
        sys.exit('Нет пакета mcos-decoder, он читает разметку MATLAB. Поставить: python -m pip install mcos-decoder')
    return load_groundtruth(path)


def find(root):
    out = []
    for a, _, b in os.walk(root):
        have = {f.lower(): f for f in b}
        for f in sorted(b):
            stem, ext = os.path.splitext(f)
            m = CLIP.match(stem)
            if m and ext.lower() in ('.mp4', '.avi') and m.group(1).upper() in CLASS:
                lab = have.get((stem + '_LABELS.mat').lower())
                out.append({'clip': stem.upper(), 'class': m.group(1).upper(), 'number': int(m.group(2)), 'video': os.path.join(a, f), 'labels': os.path.join(a, lab) if lab else None})
    return sorted(out, key=lambda c: (c['class'], c['number']))


def frames(cv2, c, every):
    """(number, BGR picture) of every n-th frame"""
    v, i = cv2.VideoCapture(c['video']), 0
    while v.grab():
        if i % every == 0:
            ok, im = v.retrieve()
            if ok:
                yield i, im
        i += 1
    c['frames'] = i
    v.release()


def groups(clips, block, hashes):
    """Clips that must be on one side: blocks of neighbouring numbers, joined when their pictures look alike"""
    at, k, last = {}, -1, None
    for c in clips:
        if last is None or c['class'] != last['class'] or c['number'] - last['number'] > 1 or n >= block:
            k, n = k + 1, 0
        at[c['clip']], last, n = k, c, n + 1
    up = list(range(k + 1))

    def root(i):
        while up[i] != i:
            i = up[i]
        return i
    own = [c['clip'] for c in clips for _ in hashes[c['clip']]]
    flat = [h for c in clips for h in hashes[c['clip']]]
    for i, j in similar(flat, flat):
        a, b = root(at[own[i]]), root(at[own[j]])
        up[max(a, b)] = min(a, b)
    out = {}
    for c in clips:
        out.setdefault(root(at[c['clip']]), []).append(c)
    return list(out.values())


def divide(gr, seed, tries=300):
    """Group by group to the side that lacks this class and distance most; the best of many random orders"""
    rnd = random.Random(seed)
    keys = lambda g: Counter((c['class'], d) for c in g for d in (c['distance'], 'all'))      # the class as a whole counts too
    total = sum((keys(g) for g in gr), Counter())
    price = lambda got: sum((got[t][x] / total[x] - SHARE[t]) ** 2 / SHARE[t] + (x[1] == 'all' and not got[t][x]) for t in SHARE for x in total)
    best = None
    for _ in range(tries):
        rnd.shuffle(gr)
        got, out = {s: Counter() for s in SHARE}, {}
        for g in gr:
            k = keys(g)
            s = min(SHARE, key=lambda t: price(dict(got, **{t: got[t] + k})))
            got[s] += k
            out.update({c['clip']: s for c in g})
        if best is None or price(got) < best[0]:
            best = price(got), out
    return best[1]


def look(cv2, dst, c, shots):
    """Contact sheet of one clip: whole frames with the box and an enlarged target"""
    rows = []
    for i, im, b in shots:
        a = im.copy()
        crop = np.zeros((im.shape[0], im.shape[0], 3), np.uint8)
        if b:
            x, y, w, h = b
            cv2.rectangle(a, (int(x) - 2, int(y) - 2), (int(x + w) + 2, int(y + h) + 2), (0, 220, 255), 1)
            r = max(w, h, 12)
            x0, y0 = int(x + w / 2 - r), int(y + h / 2 - r)
            pad = cv2.copyMakeBorder(im, 400, 400, 400, 400, cv2.BORDER_CONSTANT)
            z = pad[max(y0 + 400, 0):y0 + 400 + int(2 * r), max(x0 + 400, 0):x0 + 400 + int(2 * r)]
            if z.size:
                k = im.shape[0] / z.shape[0]
                crop = cv2.resize(z, (im.shape[0], im.shape[0]), interpolation=cv2.INTER_NEAREST)
                cv2.rectangle(crop, (int((x - x0) * k), int((y - y0) * k)), (int((x + w - x0) * k), int((y + h - y0) * k)), (0, 220, 255), 2)
        cv2.putText(a, '%s frame %d%s' % (c['clip'], i, '' if b else ' no label'), (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 220, 255), 1)
        rows.append(np.hstack([a, crop]))
    if rows:
        os.makedirs(os.path.join(dst, 'look'), exist_ok=True)
        write(cv2, os.path.join(dst, 'look', c['clip'] + '.jpg'), np.vstack(rows), 88)


def write(cv2, p, im, q=95):
    ok, b = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, q])     # imwrite cannot handle Russian letters in a path
    b.tofile(p)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('dir')
    p.add_argument('--out', required=True)
    p.add_argument('--every', type=int, default=8, help='take every n-th frame')
    p.add_argument('--helicopters', choices=['negatives', 'drop'], default='negatives', help='not our class: pictures without boxes, counted apart; or left out')
    p.add_argument('--keep-internet', action='store_true', help='keep the clips taken from the internet')
    p.add_argument('--no-description', action='store_true', help='go on without the spreadsheet: origin unknown, distance by size of the target')
    p.add_argument('--block', type=int, default=5, help='how many neighbouring clips stay together')
    p.add_argument('--look', type=int, default=3, help='clips of every class to draw for a human')
    p.add_argument('--seed', type=int, default=0)
    a = p.parse_args()
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding='utf-8')
    cv2 = need('cv2', 'opencv-python')
    from PIL import Image
    clips = find(a.dir)
    if not clips:
        sys.exit('В %s нет роликов вида V_DRONE_001.mp4' % a.dir)
    if os.path.exists(os.path.join(a.out, 'images')):
        sys.exit('Папка %s уже занята. Деление в split.json можно оставить, images и labels удалите' % a.out)
    info, drop = describe(a.dir), {}
    print('Роликов: %s' % dict(Counter(c['class'] for c in clips)))
    unknown = [c['clip'] for c in clips if c['clip'] not in info]
    if unknown and not a.no_description:
        sys.exit('Нет описания у %d роликов (%s…): неизвестно, какие взяты из интернета. Нужен файл Video_dataset_description.xlsx, или --no-description' % (len(unknown), ', '.join(unknown[:3])))
    for c in clips:
        d = info.get(c['clip'], {})
        c['internet'], c['distance'] = d.get('internet'), d.get('distance')
        if c['labels'] is None:
            drop[c['clip']] = 'нет файла разметки'
        elif c['internet'] and not a.keep_internet:
            drop[c['clip']] = 'взят из интернета'
        elif c['class'] == 'HELICOPTER' and a.helicopters == 'drop':
            drop[c['clip']] = 'вертолёт'
    if info and not any(d['internet'] for d in info.values()):
        print('ВНИМАНИЕ: в описании не нашлось ни одного ролика из интернета, хотя авторы о них пишут. Проверьте clips.json')

    # first pass: labels, length, what the picture looks like
    hashes = {}
    for c in clips:
        if c['clip'] in drop:
            continue
        c['boxes'] = labels(c['labels'])
        hashes[c['clip']] = [dhash(Image.fromarray(im[:, :, ::-1])) for _, im in frames(cv2, c, 30)]
        size = [max(b[2], b[3]) for b in c['boxes'] if b]
        if abs(len(c['boxes']) - c['frames']) > 2:
            drop[c['clip']] = 'кадров %d, а в разметке %d' % (c['frames'], len(c['boxes']))
        elif not size:
            drop[c['clip']] = 'в разметке нет ни одной рамки'
        else:
            c['target_px'] = float(np.median(size))
            if not c['distance']:
                c['distance'] = 'close' if c['target_px'] >= 32 else 'medium' if c['target_px'] >= 12 else 'distant'
                c['distance_by_size'] = True
    keep = [c for c in clips if c['clip'] not in drop]
    for why, n in Counter(re.sub(r'\d+', 'N', x) for x in drop.values()).items():
        print('Убрано роликов: %d, %s' % (n, why))
    if len({c['class'] for c in keep} - {'HELICOPTER'}) == 0:
        sys.exit('Не осталось роликов с нашими классами')

    # the split is made once
    os.makedirs(a.out, exist_ok=True)
    sp = os.path.join(a.out, 'split.json')
    if os.path.exists(sp):
        with open(sp, encoding='utf-8') as f:
            split = json.load(f)['clips']
        if set(split) != {c['clip'] for c in keep}:
            sys.exit('split.json сделан для другого набора роликов. Деление менять после начала обучения нельзя, возьмите другую папку --out')
        print('Деление взято из split.json')
    else:
        gr = groups(keep, a.block, hashes)
        big = max(len(g) for g in gr) / len(keep)
        if big > 0.25:
            print('ВНИМАНИЕ: %.0f%% роликов похожи друг на друга и попали в одну группу' % (100 * big))
        split = divide(gr, a.seed)
        with open(sp, 'w', encoding='utf-8') as f:
            json.dump({'seed': a.seed, 'block': a.block, 'share': SHARE, 'groups': [[c['clip'] for c in g] for g in gr], 'clips': split}, f, indent=1)
    side = {s: [h for c in keep if split[c['clip']] == s for h in hashes[c['clip']]] for s in SHARE}
    leak = len(similar(side['train'], side['test'])) + len(similar(side['val'], side['test']))
    print('Почти одинаковых кадров между обучением и проверкой: %d' % leak)
    if leak:
        sys.exit('Деление с утечкой, так обучать нельзя: удалите split.json или увеличьте --block')

    # second pass: pictures, labels, sheets for a human
    for s in SHARE:
        for k in ('images', 'labels'):
            os.makedirs(os.path.join(a.out, k, s))
    out, drawn = [], Counter()
    for c in keep:
        s, cls, shots = split[c['clip']], CLASS[c['class']], []
        for i, im in frames(cv2, c, a.every):
            H, W = im.shape[:2]
            b = c['boxes'][i] if i < len(c['boxes']) else None
            if b:
                x0, y0, x1, y1 = max(b[0], 0), max(b[1], 0), min(b[0] + b[2], W), min(b[1] + b[3], H)
                b = (x0, y0, x1 - x0, y1 - y0) if x1 - x0 > 0.5 and y1 - y0 > 0.5 else None
            name = '%s_%06d' % (c['clip'], i)
            write(cv2, os.path.join(a.out, 'images', s, name + '.jpg'), im)
            with open(os.path.join(a.out, 'labels', s, name + '.txt'), 'w') as f:
                if b and cls is not None:
                    f.write('%d %.6f %.6f %.6f %.6f\n' % (cls, (b[0] + b[2] / 2) / W, (b[1] + b[3] / 2) / H, b[2] / W, b[3] / H))
            out.append({'name': name, 'clip': c['clip'], 'class': c['class'].lower(), 'label': cls, 'split': s, 'distance': c['distance'], 'box': b})
            shots.append((i, im, b))
        if drawn[c['class']] < a.look:
            drawn[c['class']] += 1
            look(cv2, a.out, c, [shots[int(k * (len(shots) - 1) / 3)] for k in range(4)] if shots else [])
    dump = lambda n, x: json.dump(x, open(os.path.join(a.out, n), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    dump('frames.json', out)
    dump('clips.json', [dict({k: v for k, v in c.items() if k not in ('boxes', 'video', 'labels')}, split=split.get(c['clip']), dropped=drop.get(c['clip']), description=info.get(c['clip'], {}).get('text')) for c in clips])
    with open(os.path.join(a.out, 'dataset.yaml'), 'w', encoding='utf-8') as f:
        f.write('# Halmstad Drone-detection-dataset v1.0.0, CC0, visible clips, every %d-th frame\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n%s\n' % (a.every, '\n'.join('  %d: %s' % x for x in OURS.items())))
    print('%-6s %7s %7s  %s' % ('часть', 'роликов', 'кадров', 'роликов по классам и дальности'))
    for s in SHARE:
        k = [c for c in keep if split[c['clip']] == s]
        print('%-6s %7d %7d  %s' % (s, len(k), sum(x['split'] == s for x in out), ', '.join('%s/%s %d' % (x + (n,)) for x, n in sorted(Counter((c['class'].lower(), c['distance']) for c in k).items()))))
        lack = {c['class'] for c in keep} - {c['class'] for c in k}
        if lack:
            print('ВНИМАНИЕ: в части %s нет классов: %s. Попробуйте другой --block или --seed до начала обучения' % (s, ', '.join(sorted(lack)).lower()))
    print('ПОСМОТРИТЕ ГЛАЗАМИ на рамки: %s. Если рамка не на цели, разметка прочитана неверно и обучать нельзя' % os.path.join(a.out, 'look'))


if __name__ == '__main__':
    main()
