"""Build the Paperworld scene and render it.

    blender -b -P build.py -- --mode preview --frames 1-2700:30
    blender -b -P build.py -- --mode final
"""
import argparse
import os
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for m in [m for m in sys.modules if m == "pw" or m.startswith("pw.")]:
    del sys.modules[m]

from pw import core as C  # noqa: E402
from pw import camera, lighting, opening, render  # noqa: E402

MODES = {
    "preview": dict(res=(960, 540), samples=16),
    "mid": dict(res=(1920, 1080), samples=32),
    "final": dict(res=(3840, 2160), samples=48),
}


def parse_frames(spec):
    if not spec:
        return list(range(1, C.FRAMES + 1))
    out = []
    for part in spec.split(","):
        step = 1
        if ":" in part:
            part, step = part.split(":"); step = int(step)
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1, step))
        else:
            out.append(int(part))
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="preview", choices=MODES)
    ap.add_argument("--frames", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--save", default="")
    ap.add_argument("--no-render", action="store_true")
    args = ap.parse_args(argv)

    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    render.setup(scene, **MODES[args.mode])
    root = scene.collection
    coll = C.collection("World", root)
    lighting.build(C.collection("Lights", root), scene)
    camera.build(C.collection("Camera", root))
    opening.build(coll)
    print(f"[build] scene built in {time.time() - t0:.1f}s")
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))
    if args.no_render:
        return
    out = args.out or os.path.join(C.ROOT, "render", args.mode)
    render.frames(scene, parse_frames(args.frames), out)


main()
