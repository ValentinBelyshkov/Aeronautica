"""Downloads the scanned originals listed in art/scans.json (about 640 MB) into data/scans. Needed only to rebuild the models:
the finished ones are in sim/assets. Files that are already there and whole are not fetched again.
python art/scans.py [OUT_DIR]"""
import hashlib
import json
import os
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data/scans"))


def whole(o, p):
    if not os.path.exists(p):
        return False
    if p.endswith(".zip"):
        return zipfile.is_zipfile(p) and zipfile.ZipFile(p).testzip() is None
    if o["md5"]:
        return hashlib.md5(open(p, "rb").read()).hexdigest() == o["md5"]
    return os.path.getsize(p) == o["size"]


def fetch(o):
    p = os.path.join(OUT, o["path"])
    os.makedirs(os.path.dirname(p), exist_ok=True)
    err = None
    for _ in range(10):
        if whole(o, p):
            break
        try:
            r = urllib.request.urlopen(urllib.request.Request(o["url"], headers={"User-Agent": "asset-fetch/1.0"}), timeout=60)
            with open(p + ".part", "wb") as f:
                while True:
                    c = r.read(1 << 18)
                    if not c:
                        break
                    f.write(c)
            os.replace(p + ".part", p)
        except Exception as e:
            err = e
            time.sleep(3)
    else:
        print("FAILED", o["path"], err)
        return False
    if p.endswith(".zip"):           # pictures only, without folders
        d = p[:-4]
        os.makedirs(d, exist_ok=True)
        z = zipfile.ZipFile(p)
        for n in z.namelist():
            if n.lower().endswith(".jpg"):
                with open(os.path.join(d, os.path.basename(n)), "wb") as f:
                    f.write(z.read(n))
    return True


if __name__ == "__main__":
    files = json.load(open(os.path.join(ROOT, "art/scans.json")))
    with ThreadPoolExecutor(8) as ex:
        ok = list(ex.map(fetch, files))
    print("%d of %d files in %s" % (sum(ok), len(ok), OUT))
    sys.exit(0 if all(ok) else 1)
