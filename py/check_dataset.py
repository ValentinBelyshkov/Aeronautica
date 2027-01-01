#!/usr/bin/env python3
"""Checks a generated dataset against itself: labels, masks, depth and the known 3D positions must agree.

  check_dataset.py <dataset dir> [--limit N]          writes check.json into the folder, exit code 1 if something is wrong
  check_dataset.py <dataset dir> --same <other dir>   were the labels repeated with the same seed?

Needs numpy and Pillow.
"""
import argparse
import hashlib
import json
import os
import sys
from collections import Counter

import numpy as np
from PIL import Image

OK, WARN, FAIL = 'ok', 'warn', 'fail'
RU = {'drone': 'дрон', 'plane': 'самолёт', 'rover': 'ровер', 'person': 'человек', 'car': 'машина', 'bird': 'птица'}


def read(d):
    """meta, frames, coco of a dataset folder"""
    with open(os.path.join(d, 'meta.json'), encoding='utf-8') as f:
        meta = json.load(f)
    if meta.get('type') != 'dataset' or 'format' not in meta:
        raise SystemExit('Это не датасет нового формата: %s' % d)
    with open(os.path.join(d, 'frames.jsonl'), encoding='utf-8') as f:
        frames = [json.loads(x) for x in f if x.strip()]
    with open(os.path.join(d, 'annotations_coco.json'), encoding='utf-8') as f:
        coco = json.load(f)
    return meta, frames, coco


def path(d, kind, fr, ext):
    return os.path.join(d, kind, fr['split'], '%06d.%s' % (fr['id'], ext))


def unrle(s):
    h, w = s['size']
    if sum(s['counts']) != h * w:
        return None
    v = np.zeros(len(s['counts']), bool)
    v[1::2] = True
    return np.repeat(v, s['counts']).reshape(w, h).T


def side(o):
    b = o['box']
    return max(b[2] - b[0], b[3] - b[1])


def shift(gray, mask, b):
    """Offset of the picture from the mask, pixels: where the outline of the mask meets the strongest edges"""
    y0, x0, r = b[1] - 6, b[0] - 6, 3
    if y0 < 0 or x0 < 0 or b[3] + 6 > gray.shape[0] or b[2] + 6 > gray.shape[1]:
        return None
    g, m = gray[y0:b[3] + 6, x0:b[2] + 6], mask[y0:b[3] + 6, x0:b[2] + 6]
    gy, gx = np.gradient(g)
    e = np.hypot(gx, gy)
    my, mx = np.gradient(m.astype(np.float32))
    ys, xs = np.nonzero(np.hypot(mx, my))
    ok = (ys >= r) & (ys < g.shape[0] - r) & (xs >= r) & (xs < g.shape[1] - r)
    s = {(dx, dy): e[ys[ok] + dy, xs[ok] + dx].mean() for dx in range(-r, r + 1) for dy in range(-r, r + 1)}
    best = max(s, key=s.get)
    return best if s[best] > 6 else None         # too pale to tell


class Check:
    def __init__(self, d, limit=0):
        self.d = d
        self.meta, self.frames, self.coco = read(d)
        self.rows = []
        self.limit = limit
        self.sample = self.frames if not limit or limit >= len(self.frames) else self.frames[::max(1, len(self.frames) // limit)][:limit]

    def add(self, key, title, status, value, note=''):
        self.rows.append({'key': key, 'title': title, 'status': status, 'value': value, 'note': note})

    def run(self):
        if not self.frames:
            self.add('files', 'Файлы', FAIL, '0 кадров')
            return self.result()
        self.structure()
        self.pixels()
        self.balance()
        self.copies()
        return self.result()

    def result(self):
        s = [r['status'] for r in self.rows]
        return {'verdict': FAIL if FAIL in s else WARN if WARN in s else OK, 'frames': len(self.frames), 'checked': len(self.sample), 'rows': self.rows}

    # --- files, YOLO against COCO
    def structure(self):
        m, bad = self.meta, []
        want = [('images', 'jpg'), ('labels', 'txt')] + ([('masks_class', 'png'), ('masks_instance', 'png')] if m['options']['masks'] else []) + ([('depth', 'npz')] if m['options']['depth'] else [])
        for kind, ext in want:
            have = {(s, f) for s in ('train', 'val') for f in os.listdir(os.path.join(self.d, kind, s)) if not f.endswith('.cache')}
            need = {(f['split'], '%06d.%s' % (f['id'], ext)) for f in self.frames}
            bad += ['%s: нет %d, лишних %d' % (kind, len(need - have), len(have - need))] if need != have else []
        if len(self.frames) != m['count'] or len({f['id'] for f in self.frames}) != len(self.frames):
            bad.append('число кадров не сходится с meta.json')
        self.add('files', 'Файлы на месте', FAIL if bad else OK, '%d кадров' % len(self.frames), '; '.join(bad))

        im = {i['id']: i for i in self.coco['images']}
        cats = {c['id']: c['name'] for c in self.coco['categories']}
        ann = {}
        bad = Counter()
        for a in self.coco['annotations']:
            ann.setdefault(a['image_id'], []).append(a)
            bad['ссылка на кадр'] += a['image_id'] not in im
            bad['класс'] += a['category_id'] not in cats
            x, y, w, h = a['bbox']
            bad['рамка вне кадра'] += x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > m['width'] or y + h > m['height']
        bad['повтор номера'] += len(self.coco['annotations']) - len({a['id'] for a in self.coco['annotations']})
        bad['кадры'] += set(im) != {f['id'] for f in self.frames}
        worst, n = 0.0, 0
        for f in self.frames:
            with open(path(self.d, 'labels', f, 'txt')) as t:
                yolo = [list(map(float, x.split())) for x in t if x.strip()]
            c = ann.get(f['id'], [])
            if len(yolo) != len(c) or len(c) != len(f['objects']):
                bad['число рамок'] += 1
                continue
            for y, a in zip(yolo, c):
                n += 1
                bad['номер класса'] += int(y[0]) != a['category_id'] - 1
                b = a['bbox']
                g = [(y[1] - y[3] / 2) * m['width'], (y[2] - y[4] / 2) * m['height'], y[3] * m['width'], y[4] * m['height']]
                worst = max(worst, max(abs(p - q) for p, q in zip(g, b)))
        bad = {k: v for k, v in bad.items() if v}
        self.add('yolo_coco', 'YOLO и COCO совпадают', FAIL if bad or worst > 0.05 else OK, '%d рамок, расхождение до %.3f px' % (n, worst), ', '.join('%s: %d' % x for x in bad.items()))
        miss = sum(f['unlabelled'] for f in self.frames)
        self.add('unlabelled', 'Нет видимых объектов без рамки', FAIL if miss else OK, '%d' % miss, 'слишком мелкие и почти закрытые объекты убираются из сцены до снимка')

    # --- masks, depth and geometry
    def pixels(self):
        o = self.meta['options']
        if not o['masks']:
            self.add('masks', 'Маски', WARN, 'нет', 'без масок рамки проверить нечем')
            return
        cats = {a['image_id']: [] for a in self.coco['annotations']}
        for a in self.coco['annotations']:
            cats[a['image_id']].append(a)
        box = px = cls = rle = stray = n = 0
        rel, depth_bad, off, off_bad, size_bad, geo = [], 0, [], 0, 0, 0
        hid = hid_ok = cut = cut_bad = holes = 0
        moved = []
        for f in self.sample:
            mi = np.asarray(Image.open(path(self.d, 'masks_instance', f, 'png')))
            mc = np.asarray(Image.open(path(self.d, 'masks_class', f, 'png')))
            dep = np.load(path(self.d, 'depth', f, 'npz'))['depth'].astype(np.float32) if o['depth'] else None
            H, W = mi.shape
            stray += len(set(np.unique(mi)) - {0} - {x['id'] for x in f['objects']})
            if dep is not None:
                holes += int(((mc > 0) != (dep > 0)).sum())
            sharp = not any(f['faults']['motion_px']) and not f['faults']['defocus_px']
            gray = np.asarray(Image.open(path(self.d, 'images', f, 'jpg')).convert('L'), np.float32) if sharp else None
            for x, a in zip(f['objects'], cats.get(f['id'], [])):
                n += 1
                b = x['box']
                m = mi == x['id']
                ys, xs = np.nonzero(m)
                if not len(ys):
                    box = max(box, 999)
                    continue
                box = max(box, max(abs(p - q) for p, q in zip(b, [xs.min(), ys.min(), xs.max() + 1, ys.max() + 1])))
                px += len(ys) != x['px'] or a['area'] != x['px']
                cls += bool((mc[m] != x['cls']).any())
                r = unrle(a['segmentation'])
                rle += r is None or not np.array_equal(r, m)
                if sharp and side(x) >= 12 and x['visible'] > 0.95 and not x['overlap']:
                    v = shift(gray, m, b)
                    moved += [v] if v else []
                edge = b[0] == 0 or b[1] == 0 or b[2] == W or b[3] == H
                cut += edge
                cut_bad += edge and x['truncated'] == 0 or (not edge and x['truncated'] > 0.5 and x['visible'] > 0.9 and not x['overlap'])
                k, R = f['intrinsics'], x['radius_m']
                cx, cy, cz = x['center_cam']
                if dep is not None:
                    e = float(np.median(dep[ys, xs])) - cz
                    depth_bad += abs(e) > R * 1.05 + cz * 0.001
                    if cz > 10 * R:
                        rel.append(abs(e) / cz)
                if x['visible'] > 0.95 and x['truncated'] == 0 and not x['overlap']:
                    geo += 1
                    u, v = k['cx'] + k['fx'] * cx / cz, k['cy'] + k['fy'] * cy / cz
                    d = np.hypot(u - (b[0] + b[2]) / 2, v - (b[1] + b[3]) / 2)
                    off.append(d / max(side(x), 1))
                    off_bad += not (b[0] - 1.5 <= u <= b[2] + 1.5 and b[1] - 1.5 <= v <= b[3] + 1.5)
                    size_bad += cz > 3 * R and side(x) > 2 * R * k['fy'] / (cz - R) * np.hypot(1, max(abs(cx), abs(cy)) / cz) * 1.05 + 1.5
                if dep is not None and x['visible'] < 0.9 and x['truncated'] == 0:
                    y0, y1, x0, x1 = max(b[1] - 3, 0), b[3] + 3, max(b[0] - 3, 0), b[2] + 3
                    q, near = dep[y0:y1, x0:x1], float(dep[ys, xs].max())
                    hid += 1
                    hid_ok += bool(((q > 0) & (q < near) & ~m[y0:y1, x0:x1]).any())
        self.add('boxes', 'Рамки совпадают с масками', FAIL if box > 0 or px or cls or stray else OK, '%d рамок, расхождение до %d px' % (n, box),
                 '' if not (px or cls or stray) else 'площадь: %d, класс: %d, лишние номера: %d' % (px, cls, stray))
        self.add('rle', 'Контуры COCO совпадают с масками', FAIL if rle else OK, '%d из %d' % (n - rle, n))
        if moved:
            v = np.array(moved)
            near = float((np.abs(v).max(1) <= 1).mean())
            self.add('picture', 'Маска лежит на объекте в снимке', FAIL if near < 0.8 or np.abs(np.median(v, 0)).max() > 0 else OK, 'сдвиг не больше 1 px у %.0f%% из %d' % (100 * near, len(v)), 'средний сдвиг %.2f, %.2f px' % tuple(v.mean(0)))
        if o['depth']:
            med, p95 = (100 * float(np.median(rel)), 100 * float(np.percentile(rel, 95))) if rel else (0, 0)
            self.add('depth', 'Глубина сходится с положением', FAIL if depth_bad else OK, 'ошибка %.2f%%, у 95%% объектов до %.2f%%' % (med, p95),
                     'вне размеров объекта: %d из %d; проценты по %d далёким объектам' % (depth_bad, n, len(rel)))
            self.add('holes', 'У каждой точки с глубиной есть класс', FAIL if holes else OK, '%d точек без пары' % holes)
            if hid:
                self.add('occlusion', 'Перед закрытыми объектами есть преграда', OK if hid_ok >= 0.95 * hid else WARN, '%d из %d' % (hid_ok, hid))
        if geo:
            self.add('projection', '3D-центр попадает в рамку', FAIL if off_bad > geo * 0.02 or size_bad else OK, '%d из %d' % (geo - off_bad, geo),
                     'смещение от центра рамки: медиана %.0f%% её размера; рамок больше самого объекта: %d' % (100 * np.median(off), size_bad))
        self.add('truncated', 'Обрезанные краем отмечены', OK if cut_bad <= 0.03 * max(n, 1) else WARN, '%d у края, спорных %d' % (cut, cut_bad))

    # --- what the set consists of
    def balance(self):
        m = self.meta
        obj = [(f, x) for f in self.frames for x in f['objects']]
        empty = sum(not f['objects'] for f in self.frames) / len(self.frames)
        self.add('empty', 'Пустые кадры', OK if 0.02 <= empty <= 0.25 else WARN, '%.0f%%' % (100 * empty), 'нужны, чтобы сеть не видела цели там, где их нет')
        c = Counter(x['yolo'] for _, x in obj)
        names = {int(k) - 1: v for k, v in m['classes'].items()}
        low = [RU[names[i]] for i in m['class_ids'] if c[i] < 0.4 * len(obj) / max(len(m['class_ids']), 1)]
        note = ('мало: ' + ', '.join(low) if low else '') + ('; нет моделей: ' + ', '.join(RU.get(k, 'дрон') for k in m['missing_models']) if m['missing_models'] else '')
        self.add('classes', 'Классы', FAIL if not obj else WARN if low or m['missing_models'] else OK, ', '.join('%s %d' % (RU[names[i]], c[i]) for i in m['class_ids']), note.strip('; '))
        if obj:
            s = np.array([side(x) for _, x in obj])
            self.add('tiny', 'Мелкие цели', FAIL if s.min() < m['rules']['min_side_px'] else OK, 'от %d px, мельче 16 px: %.0f%%' % (s.min(), 100 * (s < 16).mean()))
        v = [f for f in self.frames if f['split'] == 'val']
        seen = {x['yolo'] for f in v for x in f['objects']}
        lack = [RU[names[i]] for i in m['class_ids'] if i not in seen and c[i]]
        good = not lack and abs(len(v) / len(self.frames) - m['options']['val']) < 0.03 + 1 / len(self.frames)
        self.add('split', 'Проверочная часть', OK if good else WARN, '%d из %d кадров' % (len(v), len(self.frames)), 'нет классов: ' + ', '.join(lack) if lack else '')

    # --- repeats and leakage between train and val
    def copies(self):
        sha, thumbs = Counter(), []
        for f in self.frames:
            p = path(self.d, 'images', f, 'jpg')
            with open(p, 'rb') as t:
                sha[hashlib.sha1(t.read()).hexdigest()] += 1
            im = Image.open(p)
            if im.size != (self.meta['width'], self.meta['height']):
                self.add('size', 'Размер кадра', FAIL, '%s: %dx%d' % ((os.path.basename(p),) + im.size))
            im.draft('RGB', (128, 72))
            thumbs.append(np.asarray(im.convert('L').resize((32, 18), Image.BILINEAR), np.float32).ravel())
        same = sum(v - 1 for v in sha.values())
        t = np.array(thumbs)
        # full of objects and nearly the same picture: a frame of the validation part is known from training
        tr = np.array([f['split'] == 'train' for f in self.frames])
        leak = close = 0
        nearest = []
        for i in np.nonzero(~tr)[0]:
            if not tr.any():
                break
            e = np.abs(t[tr] - t[i]).mean(1)
            j = np.nonzero(tr)[0][e.argmin()]
            nearest.append(float(e.min()))
            if e.min() < 2.0:
                a, b = self.frames[i]['objects'], self.frames[j]['objects']
                close += 1
                leak += bool(a) and len(a) == len(b) and all(np.abs(np.subtract(p['box'], q['box'])).max() < 0.03 * self.meta['width'] for p, q in zip(a, b))
        lab = Counter(json.dumps([x['box'] for x in f['objects']]) for f in self.frames if f['objects'])
        rep = sum(v - 1 for v in lab.values())
        self.add('copies', 'Повторы кадров', FAIL if same or rep else OK, '%d' % (same + rep))
        self.add('leak', 'Утечка из обучения в проверку', FAIL if leak else OK, '%d кадров' % leak,
                 'похожих по общему виду: %d, с разными объектами или пустые' % (close - leak) if close > leak else '')


def same(a, b):
    """The same options and seed must give the same labels and depth"""
    fa, fb = read(a)[1], read(b)[1]
    diff = [x['id'] for x, y in zip(fa, fb) if [(o['yolo'], o['box'], o['px'], o['id']) for o in x['objects']] != [(o['yolo'], o['box'], o['px'], o['id']) for o in y['objects']]]
    pic = [float(np.abs(np.asarray(Image.open(os.path.join(a, x['file'])), np.float32) - np.asarray(Image.open(os.path.join(b, y['file'])), np.float32)).mean()) for x, y in zip(fa, fb)]
    print('кадров %d и %d, разметка отличается в %d %s' % (len(fa), len(fb), len(diff), diff[:10]))
    print('яркость пикселей отличается в среднем на %.2f из 255, в худшем кадре на %.2f' % (np.mean(pic), np.max(pic)))
    return not diff and len(fa) == len(fb)


def check(d, limit=0):
    r = Check(d, limit).run()
    with open(os.path.join(d, 'check.json'), 'w', encoding='utf-8') as f:
        json.dump(r, f, ensure_ascii=False, indent=1, default=float)
    return r


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('dir')
    p.add_argument('--limit', type=int, default=0, help='check masks and depth of N frames only')
    p.add_argument('--same')
    a = p.parse_args()
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding='utf-8')
    if a.same:
        sys.exit(0 if same(a.dir, a.same) else 1)
    r = check(a.dir, a.limit)
    for x in r['rows']:
        print('%-5s %-42s %s%s' % (x['status'].upper(), x['title'], x['value'], '   (%s)' % x['note'] if x['note'] else ''))
    print('ИТОГ:', {'ok': 'всё сходится', 'warn': 'сходится, есть замечания', 'fail': 'ОШИБКИ'}[r['verdict']])
    sys.exit(1 if r['verdict'] == FAIL else 0)


if __name__ == '__main__':
    main()
