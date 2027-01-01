"""Runs inside Blender, see air.py"""
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import air_lib as L

WHERE = {"q3": "fpv", "q5": "fpv", "q7": "fpv", "q10": "fpv", "q17": "big", "h10": "big", "h18": "big", "h30": "big", "o18": "big", "h63": "man", "o63": "man"}
tmp, out, *parts = sys.argv[sys.argv.index("--") + 1:]
SIZE = {"q3": .75, "q5": .75, "q7": .85, "q10": .95, "q17": 1.1, "h10": 1.1, "h18": 1.3, "h30": 1.45, "o18": 1.35, "h63": 1.7, "o63": 1.7, "plane": 1.2}
for p in parts:
    L.reset()
    importlib.import_module("air_" + WHERE.get(p, p)).build(p, tmp)
    L.lighten(SIZE.get(p, 1.0))
    L.export(os.path.join(out, "air_%s.glb" % p))
