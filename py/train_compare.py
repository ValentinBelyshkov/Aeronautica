#!/usr/bin/env python3
"""Do our synthetic pictures help a detector on REAL ones? Trains the same small YOLO on four sets:
real only, real + synthetic, real + synthetic without birds, synthetic only. All are tested on the same real pictures
that took no part in the training or in any choice.

  train_compare.py <dataset dir> --real <folder with dataset.yaml, YOLO format>     [--steps 6000] [--seeds 0,1,2] [--ratios 0.5,1,2]
  train_compare.py <dataset dir> --mechanics-test                                   only checks that the script works

The real folder needs train, val and test. py/real_halmstad.py makes one out of the Halmstad videos, split by clip.
The plan (sets, steps, allowed loss) is written to compare/plan.json before the first training. The share of synthetics
and the confidence threshold are chosen on val. Intervals come from resampling whole clips of test.
Result: compare.json in the dataset folder, report.py shows it. Needs ultralytics.

The model starts from random weights (yolov8n.yaml). A .pt file is used if it is already on the disk;
the script goes to the internet only with --allow-download.
"""
import argparse
import hashlib
import json
import math
import os
import random
import shutil
import socket
import subprocess
import sys
import time

import numpy as np

EXT = ('.jpg', '.jpeg', '.png', '.bmp', '.webp')
SIZES = [(0, 16), (16, 32), (32, 96), (96, 1e9)]
FLOOR = 0.1                         # below this mAP50 the network has not learned and equal numbers prove nothing
IOUS = np.linspace(0.5, 0.95, 10)
METRICS = {'map50': 'mAP50', 'map': 'mAP50-95', 'recall': 'Найдено', 'r0': 'Мельче 16 px', 'r1': '16–32 px', 'r2': '32–96 px', 'r3': 'От 96 px'}
ARMS = {'real': 'Только реальные', 'mix': 'Реальные и синтетика', 'nobird': 'Реальные и синтетика без птиц', 'syn': 'Только синтетика'}


def no_network():
    os.environ['YOLO_OFFLINE'] = 'true'          # also turns off the statistics ultralytics sends
    real = socket.socket.connect

    def connect(self, address):
        if isinstance(address, tuple) and address[0] not in ('127.0.0.1', '::1', 'localhost'):
            raise ConnectionError('network is off, use --allow-download')
        return real(self, address)
    socket.socket.connect = connect


# --- data

def read_yaml(p):
    import yaml
    with open(p, encoding='utf-8') as f:
        d = yaml.safe_load(f)
    n = d['names']
    d['names'] = {int(k): str(v) for k, v in (n.items() if isinstance(n, dict) else enumerate(n))}
    root = d.get('path') or '.'
    d['root'] = root if os.path.isabs(root) else os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(p)), root))
    return d


def pictures(d, part):
    """[(image, label file)] of a part of a YOLO dataset"""
    out = []
    for p in ([d[part]] if isinstance(d.get(part), str) else d.get(part) or []):
        p = os.path.join(d['root'], p)
        if os.path.isfile(p):
            with open(p, encoding='utf-8') as f:
                files = [x.strip() if os.path.isabs(x.strip()) else os.path.join(d['root'], x.strip()) for x in f if x.strip()]
        else:
            files = [os.path.join(a, x) for a, _, b in os.walk(p) for x in b if x.lower().endswith(EXT)]
        for f in sorted(files):
            a, sep, b = f.replace('\\', '/').rpartition('/images/')
            out.append((f, os.path.splitext(a + '/labels/' + b if sep else f)[0] + '.txt'))
    return out


def boxes(lab):
    if not os.path.exists(lab):
        return []
    with open(lab, encoding='utf-8') as f:
        return [(int(float(v[0])),) + tuple(map(float, v[1:5])) for v in map(str.split, f) if len(v) >= 5]


def lay(items, dst, ids):
    """Pictures and labels with common class numbers in one folder. ids: old class -> new one. Returns [new image paths], boxes"""
    for k in ('images', 'labels'):
        os.makedirs(os.path.join(dst, k), exist_ok=True)
    n, out = 0, []
    for i, (img, lab) in enumerate(items):
        name = '%s_%06d' % (os.path.basename(dst), i)
        to = os.path.join(dst, 'images', name + os.path.splitext(img)[1].lower())
        try:
            os.link(img, to)
        except OSError:
            shutil.copyfile(img, to)
        rows = ['%d %.6f %.6f %.6f %.6f' % ((ids[b[0]],) + b[1:]) for b in boxes(lab) if b[0] in ids]
        n += len(rows)
        out.append(to)
        with open(os.path.join(dst, 'labels', name + '.txt'), 'w') as f:
            f.write('\n'.join(rows))
    return out, n


def digest(p):
    with open(p, 'rb') as f:
        return hashlib.sha1(f.read()).hexdigest()


def dhash(im):
    """256 bits of a PIL picture, or None when there is nothing to compare: an empty sky looks like any other"""
    a = np.asarray(im.convert('L').resize((17, 16), 2), np.int16)
    d = np.diff(a, axis=1)
    return None if (np.abs(d) > 3).mean() < 0.25 else np.packbits(d > 0)


def similar(a, b, limit=20):
    """Pairs (i, j) of pictures that are nearly the same. a, b: lists of dhash() results"""
    ib = [i for i, x in enumerate(b) if x is not None]
    if not ib:
        return []
    B, bits = np.array([b[i] for i in ib]), np.unpackbits(np.arange(256, dtype=np.uint8)[:, None], axis=1).sum(1)
    return [(i, ib[j]) for i, x in enumerate(a) if x is not None for j in np.nonzero(bits[B ^ x].sum(1) <= limit)[0]]


# --- measuring

def detect(model, files, imgsz, device):
    """For every picture: detections (class, confidence, right at each IoU), truth (class, size, found with which confidence), raw boxes"""
    from PIL import Image
    out = []
    for p in files:
        with Image.open(p) as im:
            W, H = im.size
        a, _, b = p.rpartition(os.sep + 'images' + os.sep)
        gt = [(c, (x - w / 2) * W, (y - h / 2) * H, (x + w / 2) * W, (y + h / 2) * H) for c, x, y, w, h in boxes(os.path.join(a, 'labels', os.path.splitext(b)[0] + '.txt'))]
        b = model.predict(p, imgsz=imgsz, conf=0.001, iou=0.6, max_det=300, verbose=False, device=device)[0].boxes
        out.append(match(b.cls.cpu().numpy().astype(int), b.conf.cpu().numpy(), b.xyxy.cpu().numpy(), np.array(gt, float).reshape(-1, 5)))
    return out


def match(cls, conf, box, gt):
    order = np.argsort(-conf, kind='stable')
    cls, conf, box = cls[order], conf[order], box[order]
    g = gt[:, 1:]
    iw = np.minimum(box[:, None, 2], g[None, :, 2]) - np.maximum(box[:, None, 0], g[None, :, 0])
    ih = np.minimum(box[:, None, 3], g[None, :, 3]) - np.maximum(box[:, None, 1], g[None, :, 1])
    inter = np.clip(iw, 0, None) * np.clip(ih, 0, None)
    area = lambda b: (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    iou = inter / np.maximum(area(box)[:, None] + area(g)[None] - inter, 1e-9) * (cls[:, None] == gt[None, :, 0])
    tp, found = np.zeros((len(cls), len(IOUS)), bool), np.full(len(gt), -1.0)
    for k, t in enumerate(IOUS):
        free = np.ones(len(gt), bool)
        for i in range(len(cls)):                       # the surest answer takes the object, a second one is a mistake
            v = np.where(free, iou[i], 0) if len(gt) else np.zeros(1)
            j = int(v.argmax())
            if v[j] >= t:
                free[j], tp[i, k] = False, True
                if k == 0:
                    found[j] = conf[i]
    return {'cls': cls, 'conf': conf, 'tp': tp, 'box': box, 'gt': gt[:, 0].astype(int), 'side': np.maximum(g[:, 2] - g[:, 0], g[:, 3] - g[:, 1]), 'found': found}


class Scores:
    """Detections of one model on one set, ready for weighing pictures (weight = how many times a clip was drawn)"""

    def __init__(self, res):
        cat = lambda k: np.concatenate([r[k] for r in res]) if res else np.zeros(0)
        self.img = np.repeat(np.arange(len(res)), [len(r['cls']) for r in res])
        self.gimg = np.repeat(np.arange(len(res)), [len(r['gt']) for r in res])
        self.cls, self.conf, self.tp, self.gt, self.side, self.found, self.n = cat('cls'), cat('conf'), cat('tp'), cat('gt'), cat('side'), cat('found'), len(res)
        o = np.argsort(-self.conf, kind='stable')
        self.img, self.cls, self.conf, self.tp = self.img[o], self.cls[o], self.conf[o], self.tp[o]

    def ap(self, w=None, ious=slice(None)):
        """Mean over classes that are in the set, one value per IoU"""
        w = np.ones(self.n) if w is None else w
        out = []
        for c in np.unique(self.gt):
            total = w[self.gimg[self.gt == c]].sum()
            if not total:
                continue
            m = self.cls == c
            ww, tp = w[self.img[m]][:, None], self.tp[m][:, ious]
            T, N = np.cumsum(tp * ww, 0), np.cumsum(ww, 0)
            row = []
            for k in range(tp.shape[1]):
                # beyond the last found object the precision is zero, as in COCO. Ultralytics draws a slope there and
                # gives 0.5 to a class with one lucky answer, so its numbers are a little higher
                r = np.concatenate([[0], T[:, k] / total, [T[-1, k] / total if len(T) else 0, 1]])
                p = np.concatenate([[1], T[:, k] / np.maximum(N[:, 0], 1e-9), [0, 0]])
                p = np.maximum.accumulate(p[::-1])[::-1]
                x = np.linspace(0, 1, 101)
                y = np.interp(x, r, p)
                row.append(float(((y[1:] + y[:-1]) / 2).sum() / 100))
            out.append(row)
        return np.mean(out, 0) if out else np.zeros(len(IOUS[ious]))

    def threshold(self):
        """Confidence with the best F1 over all classes"""
        if not len(self.conf) or not len(self.gt):
            return 0.25
        t = np.cumsum(self.tp[:, 0])
        f = 2 * t / (np.arange(1, len(t) + 1) + len(self.gt))
        return float(self.conf[f.argmax()]) if f.max() > 0 else 0.25

    def recall(self, conf):
        hit = self.found >= conf
        out = {'recall': float(hit.mean()) if len(hit) else None, 'false_per_image': float(((self.conf >= conf) & ~self.tp[:, 0]).sum() / max(self.n, 1))}
        for i, (a, b) in enumerate(SIZES):
            m = (self.side >= a) & (self.side < b)
            out['r%d' % i] = float(hit[m].mean()) if m.any() else None
        return out


def bootstrap(arms, clips, pairs, times=1000):
    """95 % intervals of mAP50 and of its differences. Whole clips and training runs are drawn again: frames of one clip are not independent.
    arms: name -> [Scores of every seed]; clips: clip of every picture"""
    names, at = np.unique(clips, return_inverse=True)
    rng = np.random.default_rng(0)
    runs = len(next(iter(arms.values())))
    val = {k: [] for k in arms}
    for _ in range(times):
        w = np.bincount(rng.integers(0, len(names), len(names)), minlength=len(names))[at].astype(float)
        s = rng.integers(0, runs, runs)
        v = {k: [sc.ap(w, slice(0, 1))[0] for sc in r] for k, r in arms.items()}
        for k in arms:
            val[k].append(np.mean([v[k][i] for i in s]))
    q = lambda x: [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]
    return {k: q(v) for k, v in val.items()}, {'%s-%s' % p: q(np.subtract(val[p[0]], val[p[1]])) for p in pairs if p[0] in val and p[1] in val}


def mean_std(v):
    v = [x for x in v if x is not None]
    if not v:
        return {'mean': None, 'std': 0.0}
    return {'mean': float(np.mean(v)), 'std': float(np.std(v, ddof=1)) if len(v) > 1 else 0.0}


def judge(diff, ci, margin, runs, base=1.0):
    """passed is None when the data do not settle it"""
    t = 'Разница mAP50 %+.3f, с вероятностью 95%% от %+.3f до %+.3f, допустимая потеря %.3f.' % (diff, ci[0], ci[1], margin)
    if base < FLOOR:
        return None, 'Сравнивать нечего: сеть, обученная только на реальных снимках, почти ничего не находит (mAP50 %.3f). Нужно больше шагов обучения или снимков. ' % base + t
    if runs < 3:
        return None, 'Запусков меньше трёх, вывод делать рано. ' + t
    if ci[0] > -margin:
        return True, ('С синтетикой на реальных снимках лучше. ' if ci[0] > 0 else 'С синтетикой на реальных снимках не хуже. ') + t
    if ci[1] < -margin:
        return False, 'С синтетикой на реальных снимках хуже. ' + t
    return None, 'Не доказано ни то, ни другое: данных мало для такой точности. ' + t


# --- training

class Lab:
    def __init__(self, a, work, names):
        self.a, self.work, self.names = a, work, names

    def train(self, key, files, seed):
        from ultralytics import YOLO
        a = self.a
        lst, y = os.path.join(self.work, key + '.txt'), os.path.join(self.work, key + '.yaml')
        with open(lst, 'w', encoding='utf-8') as f:
            f.write('\n'.join(files))
        with open(y, 'w', encoding='utf-8') as f:
            json.dump({'path': self.work, 'train': lst, 'val': 'val/images', 'names': dict(enumerate(self.names))}, f)      # JSON is valid YAML
        per = math.ceil(len(files) / a.batch)
        ep = max(1, round(a.steps / per))
        name = '%s_%d' % (key, seed)
        t = time.time()
        # val=False: the last epoch is taken, nothing is chosen on the way
        YOLO(a.model, task='detect').train(data=y, epochs=ep, imgsz=a.imgsz, batch=a.batch, seed=seed, deterministic=True, device=a.device, workers=a.workers, amp=a.amp, val=False, plots=False,
                                           optimizer=a.optimizer, lr0=a.lr, pretrained=not a.model.endswith('.yaml'), project=self.work, name=name, exist_ok=True, verbose=False)
        return YOLO(os.path.join(self.work, name, 'weights', 'last.pt')), {'seed': seed, 'epochs': ep, 'steps': ep * per, 'images': len(files), 'minutes': round((time.time() - t) / 60, 2)}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('dir')
    p.add_argument('--real', help='real pictures: folder with dataset.yaml (or data.yaml), or the yaml itself')
    p.add_argument('--mechanics-test', action='store_true', help='a part of the synthetic set plays the real one')
    p.add_argument('--classes', help='names, comma separated; default: all that both sets have')
    p.add_argument('--model', default='yolov8n.yaml')
    p.add_argument('--steps', type=int, default=6000, help='training steps, the same for every variant')
    p.add_argument('--seeds', default='0,1,2')
    p.add_argument('--ratios', default='1', help='synthetic pictures per real one; several values: the best on val is taken, tried with the first seed')
    p.add_argument('--margin', type=float, default=0.02, help='allowed loss of mAP50, decide before the training')
    p.add_argument('--arms', default='real,mix,nobird,syn')
    p.add_argument('--imgsz', type=int, default=640)
    p.add_argument('--batch', type=int, default=0, help='default 16, or 8 on a video card with less than 6 GB')
    p.add_argument('--device', default='cpu', help='cpu, 0 (first CUDA card)')
    p.add_argument('--amp', action='store_true', help='half precision, for CUDA')
    p.add_argument('--workers', type=int, default=0)
    p.add_argument('--optimizer', default='AdamW')
    p.add_argument('--lr', type=float, default=0.001)
    p.add_argument('--limit', type=int, default=0, help='at most N real training pictures')
    p.add_argument('--bootstrap', type=int, default=1000)
    p.add_argument('--allow-similar', action='store_true', help='do not stop when train and test have nearly the same pictures')
    p.add_argument('--allow-download', action='store_true')
    a = p.parse_args()
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding='utf-8')
    if bool(a.real) == a.mechanics_test:
        p.error('нужно одно из двух: --real <папка> или --mechanics-test')
    if not a.model.endswith('.yaml') and not os.path.exists(a.model) and not a.allow_download:
        sys.exit('Нет файла весов %s. Скачать можно только с флагом --allow-download, без весов: --model yolov8n.yaml' % a.model)
    if not a.allow_download:
        no_network()
    if a.device != 'cpu' or not a.batch:
        import torch
        if a.device != 'cpu' and not torch.cuda.is_available():
            sys.exit('CUDA не видна этому Python (torch %s). Без неё: --device cpu' % torch.__version__)
        a.batch = a.batch or (8 if a.device != 'cpu' and torch.cuda.get_device_properties(int(a.device)).total_memory < 6e9 else 16)

    syn = read_yaml(os.path.join(a.dir, 'dataset.yaml'))
    with open(os.path.join(a.dir, 'meta.json'), encoding='utf-8') as f:
        meta = json.load(f)
    have = [syn['names'][i] for i in meta['class_ids']]
    clip, negative, split_sha = {}, {}, None
    if a.mechanics_test:
        rest = pictures(syn, 'train')
        real, parts, syn_train = syn, {'train': rest[::4], 'val': rest[1::4], 'test': pictures(syn, 'val')}, rest[2::4] + rest[3::4]
    else:
        y = a.real if os.path.isfile(a.real) else next((q for q in (os.path.join(a.real, n) for n in ('dataset.yaml', 'data.yaml')) if os.path.exists(q)), None)
        if y is None:
            sys.exit('В папке %s нет dataset.yaml' % a.real)
        real = read_yaml(y)
        if not real.get('test') or not real.get('val'):
            sys.exit('Нужны три части: train, val и test. На val выбираются настройки, test трогается один раз')
        parts, syn_train = {k: pictures(real, k) for k in ('train', 'val', 'test')}, pictures(syn, 'train') + pictures(syn, 'val')
        fr = os.path.join(real['root'], 'frames.json')
        if os.path.exists(fr):
            with open(fr, encoding='utf-8') as f:
                for x in json.load(f):
                    clip[x['name']] = x['clip']
                    if x['label'] is None:
                        negative[x['name']] = x['class']
        sp = os.path.join(real['root'], 'split.json')
        split_sha = digest(sp) if os.path.exists(sp) else None
    want = [x.strip() for x in a.classes.split(',')] if a.classes else have
    names = [n for n in want if n in have and n in real['names'].values()]
    if not names:
        sys.exit('Нет общих классов: в синтетике %s, в реальных %s' % (have, list(real['names'].values())))
    rnd = random.Random(0)
    if a.limit:
        parts['train'] = sorted(rnd.sample(parts['train'], min(a.limit, len(parts['train']))))
    if not all(parts.values()) or not syn_train:
        sys.exit('Мало снимков: %s, синтетики %d' % ({k: len(v) for k, v in parts.items()}, len(syn_train)))

    # the test must be unknown to the training
    from PIL import Image
    known = {digest(x[0]) for k in ('train', 'val') for x in parts[k]} | {digest(x[0]) for x in syn_train}
    twins = sum(digest(x[0]) in known for x in parts['test'])
    if twins:
        sys.exit('В test %d снимков, которые есть в обучении: сравнение было бы нечестным' % twins)
    near = 0
    if not a.mechanics_test:
        h = {k: [dhash(Image.open(x[0])) for x in parts[k]] for k in ('train', 'test')}
        near = len({j for _, j in similar(h['train'], h['test'])})
        if near and not a.allow_similar:
            sys.exit('В test %d снимков почти как в train. Нужно другое деление по роликам, или --allow-similar, если это проверено глазами' % near)

    work = os.path.abspath(os.path.join(a.dir, 'compare'))
    shutil.rmtree(work, ignore_errors=True)
    ids = lambda d: {i: names.index(n) for i, n in d['names'].items() if n in names}
    key = lambda f: os.path.splitext(os.path.basename(f))[0]
    test = parts['test']
    neg = [x for x in test if key(x[0]) in negative]
    test = [x for x in test if key(x[0]) not in negative]
    laid, count = {}, {}
    for k, v, d in (('train', parts['train'], real), ('val', parts['val'], real), ('test', test, real), ('neg', neg, real), ('syn', syn_train, syn)):
        laid[k], count[k] = lay(v, os.path.join(work, k), ids(d))
    if not count['test'] or not count['val']:
        sys.exit('В val или test нет ни одной рамки нужных классов')
    bird = {i for i, n in syn['names'].items() if n == 'bird'}
    syn_all = laid['syn'][:]
    syn_nobird = [f for f, x in zip(laid['syn'], syn_train) if not any(b[0] in bird for b in boxes(x[1]))]
    rnd.shuffle(syn_all)
    rnd.shuffle(syn_nobird)
    ratios = [float(x) for x in a.ratios.split(',')]
    seeds = [int(x) for x in a.seeds.split(',')]
    arms = [k for k in ARMS if k in a.arms.split(',') and not (k == 'nobird' and ('bird' not in have or not syn_nobird))]
    if 'real' not in arms or 'mix' not in arms:
        sys.exit('--arms: нужны хотя бы real и mix')
    clips = [clip.get(key(x[0]), key(x[0])) for x in test]
    plan = {'created': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mechanics_test': a.mechanics_test, 'criterion': 'нижняя граница 95% интервала разницы mAP50 (с синтетикой минус без неё) выше -margin', 'margin': a.margin,
            'classes': names, 'arms': arms, 'seeds': seeds, 'ratios': ratios, 'steps': a.steps, 'split_sha1': split_sha, 'test_images': len(test), 'test_clips': len(set(clips)), 'test_boxes': count['test'],
            'similar_allowed': near, 'settings': {k: getattr(a, k) for k in ('model', 'imgsz', 'batch', 'device', 'amp', 'optimizer', 'lr', 'limit')}}
    with open(os.path.join(work, 'plan.json'), 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    print('Классы: %s. Реальных: train %d, val %d, test %d (%d роликов, рамок %d). Синтетики %d, без птиц %d' % (', '.join(names), len(laid['train']), len(laid['val']), len(test), len(set(clips)), count['test'], len(syn_all), len(syn_nobird)))

    lab = Lab(a, work, names)
    take = lambda pool, r: pool[:max(1, round(r * len(laid['train'])))]
    sets = lambda r: {'real': laid['train'], 'mix': laid['train'] + take(syn_all, r), 'nobird': laid['train'] + take(syn_nobird, r), 'syn': syn_all}
    jobs = len(arms) * len(seeds) + (len(ratios) if len(ratios) > 1 else 0)
    done, t0 = 0, time.time()

    def tell(text):
        m = (time.time() - t0) / 60
        print('[%d/%d] %s. Прошло %.0f мин, осталось примерно %.0f' % (done, jobs, text, m, m / done * (jobs - done)), flush=True)

    best, tried = ratios[0], {}
    if len(ratios) > 1:
        for r in ratios:
            m, _ = lab.train('pick', sets(r)['mix'], seeds[0])
            tried[r] = float(Scores(detect(m, laid['val'], a.imgsz, a.device)).ap()[0])
            done += 1
            tell('доля синтетики %g: mAP50 на val %.3f' % (r, tried[r]))
        best = max(tried, key=tried.get)
    use, res, scores = sets(best), {k: [] for k in arms}, {k: [] for k in arms}
    for seed in seeds:
        for k in arms:
            m, r = lab.train(k, use[k], seed)
            r['conf'] = Scores(detect(m, laid['val'], a.imgsz, a.device)).threshold()
            s = Scores(detect(m, laid['test'], a.imgsz, a.device))
            ap = s.ap()
            r.update(s.recall(r['conf']), map50=float(ap[0]), map=float(ap.mean()))
            if neg:
                n = detect(m, laid['neg'], a.imgsz, a.device)
                r['alarm'] = float(np.mean([(x['conf'] >= r['conf']).any() for x in n]))
            res[k].append(r)
            scores[k].append(s)
            done += 1
            tell('%s, seed %d: mAP50 %.3f, найдено %.0f%%' % (ARMS[k], seed, r['map50'], 100 * (r['recall'] or 0)))

    ci, dci = bootstrap(scores, clips, [('mix', 'real'), ('nobird', 'real'), ('syn', 'real'), ('nobird', 'mix')], a.bootstrap)
    avg = {k: float(np.mean([r['map50'] for r in v])) for k, v in res.items()}
    passed, text = judge(avg['mix'] - avg['real'], dci['mix-real'], a.margin, len(seeds), avg['real'])
    notes = []
    if 'nobird' in arms:
        notes.append('Без синтетических птиц: разница с обучением без синтетики %+.3f (от %+.3f до %+.3f)' % ((avg['nobird'] - avg['real'],) + tuple(dci['nobird-real'])))
    if neg:
        notes.append('Ложные срабатывания на вертолётах, доля кадров: ' + ', '.join('%s %.0f%%' % (ARMS[k].lower(), 100 * np.mean([r['alarm'] for r in res[k]])) for k in arms))
    if len(set(clips)) == len(test) and not a.mechanics_test:
        notes.append('Роликов в наборе не указано, кадры считались независимыми: интервалы могут быть уже настоящих')
    if near:
        notes.append('В test оставлено %d снимков, похожих на train' % near)
    if a.mechanics_test:
        passed, text = None, 'Скрипт отработал от начала до конца. О пользе синтетики эти числа не говорят: реальных снимков здесь нет, их место заняла часть самой синтетики.'
    out = {'mechanics_test': a.mechanics_test, 'passed': passed, 'verdict': text, 'notes': notes, 'plan': plan, 'metrics': METRICS, 'ratio': best, 'ratio_on_val': tried, 'difference_ci95': dci,
           'arms': {k: {'title': ARMS[k], 'images': len(use[k]), 'runs': res[k], 'ci95': ci[k], 'summary': {q: mean_std([r[q] for r in res[k]]) for q in METRICS}} for k in arms},
           'how': 'Модель %s, %s, по %d шагов обучения у каждого варианта, запусков: %d. Проверка: %d %s снимков, %d рамок. Доля синтетики (%g на один реальный) и порог уверенности выбраны на val. Интервалы: 95%%, по целым роликам. mAP считается строже, чем в ultralytics, поэтому числа чуть ниже.' % (
               a.model, 'с нуля' if a.model.endswith('.yaml') else 'с готовых весов', a.steps, len(seeds), len(test), 'СИНТЕТИЧЕСКИХ' if a.mechanics_test else 'реальных', count['test'], best)}
    with open(os.path.join(a.dir, 'compare.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for k in ('train', 'val', 'test', 'neg', 'syn'):
        shutil.rmtree(os.path.join(work, k), ignore_errors=True)
    print('\n'.join([('ПРОВЕРКА МЕХАНИКИ, НЕ КАЧЕСТВА. ' if a.mechanics_test else '') + text] + notes))
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'report.py'), a.dir])


if __name__ == '__main__':
    main()
