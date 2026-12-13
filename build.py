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
from pw import camera, ground, layout, life, lighting, opening, pieces, render, village  # noqa: E402
from mathutils import Vector  # noqa: E402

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


def walk_path(bridge):
    """People: from beside the bridge, over the arch, into the west forest."""
    ox, oy, yaw, L, span, hgt, zb = bridge["arch"]
    c, s_ = __import__("math").cos(yaw), __import__("math").sin(yaw)
    W = lambda x, y: Vector((ox + x * c - y * s_, oy + x * s_ + y * c, 0))
    a, b = W(0, L / 2 - span / 2), W(0, L / 2 + span / 2)
    if a.x < b.x:   # walk east -> west
        a, b = b, a
        arch_pts = [(1 - i / 30) for i in range(31)]
    else:
        arch_pts = [i / 30 for i in range(31)]
    pts = []
    start = a + (a - b).normalized() * 0.55 + Vector((0, -0.03, 0))
    for i in range(20):
        p = start.lerp(a, i / 20)
        pts.append(Vector((p.x, p.y, layout.relief1(p.x, p.y))))
    for u in arch_pts:
        p = W(0, L / 2 + (u - 0.5) * span)
        pts.append(Vector((p.x, p.y, zb + hgt * __import__("math").sin(__import__("math").pi * u))))
    end1 = b + (b - a).normalized() * 0.45
    end2 = end1 + Vector((-0.5, 0.25, 0))
    for q0, q1 in ((b, end1), (end1, end2)):
        for i in range(1, 21):
            p = q0.lerp(q1, i / 20)
            pts.append(Vector((p.x, p.y, layout.relief1(p.x, p.y))))
    cum = [0.0]
    for p, q in zip(pts, pts[1:]):
        cum.append(cum[-1] + (q.xy - p.xy).length)
    import numpy as np
    cum = np.array(cum)

    def fn(s):
        j = int(np.clip(np.searchsorted(cum, s) - 1, 0, len(pts) - 2))
        f = (s - cum[j]) / max(1e-9, cum[j + 1] - cum[j])
        p = pts[j].lerp(pts[j + 1], min(max(f, 0), 1))
        d = pts[j + 1] - pts[j]
        return p, __import__("math").atan2(d.y, d.x)

    return fn, float(cum[-1]), pts


def build_world(coll, lights):
    import math
    world = C.collection("Ground", coll)
    pcs = C.collection("Pieces", coll)
    vil = C.collection("Village", coll)
    liv = C.collection("Life", coll)
    cutters = C.collection("Cutters", coll)
    mountains = pieces.build_mountains(pcs)
    mrects = [(x - w / 2, x + w / 2, hy - 0.04, hy + h) for x, hy, w, h, _ in pieces.MOUNTAINS]
    flaps, fr, nb = pieces.build_river(pcs)
    bridge = pieces.build_bridge(pcs, fr, nb)
    path_fn, path_len, path_pts = walk_path(bridge)
    people = village.build_people(vil, path_fn, path_len)
    birds = life.build_birds(liv)
    avoid = [lambda x, y, r, R=R: R[0] - r < x < R[1] + r and R[2] - r < y < R[3] + r for R in mrects]
    avoid.append(lambda x, y, r: layout.in_village(x, y, r + 0.05))
    avoid.append(lambda x, y, r: min((Vector((x, y)) - p.xy).length for p in path_pts) < r + 0.05)
    t_cam, (cpos, _, _, _) = camera.sample()
    low = [Vector((p[0], p[1])) for t, p in zip(t_cam, cpos) if 21.0 < t < 34.0 and p[2] < 0.7][::10]
    avoid.append(lambda x, y, r: min((Vector((x, y)) - q).length for q in low) < r + 0.14)
    trees = pieces.build_trees(pcs, avoid)
    slit_trees = pieces.build_slit_trees(pcs, avoid)
    roll = village.build_roll(vil)
    houses = [village.build_house(vil, i, h, lights) for i, h in enumerate(village.HOUSES)]
    mill = village.build_windmill(vil)
    boat = life.build_boat(liv)
    n_seg = len(fr) - 1
    ripples = life.build_ripples(liv, lambda s: 14.0 + (s / layout.RIVER.length) * n_seg * 0.11 + 0.4)
    lanterns = life.build_lanterns(liv, lights)
    sky = life.build_sky(liv)
    # the moment the cut sheet replaces the blank one, a shiver runs out from the
    # centre across every cut piece, as if the knife has just passed
    for ob in mountains + flaps + trees + [bridge]:
        d = math.hypot(ob.location.x, ob.location.y)
        tc = opening.SWAP + 0.05 + d / 4.5
        z0 = ob.location.z
        C.animate(ob, "location", lambda t, tc=tc, z0=z0, ob=ob: (ob.location.x, ob.location.y,
                  z0 + 0.006 * math.sin(math.pi * C.clamp01((t - tc) / 0.1))), tc - 0.05, tc + 0.15)
    top = ground.build_top(world, cutters)
    layer, board = ground.build_layers(world)
    # everything in the world appears when the opening sheet is swapped for the cut one
    for c in (world, pcs, vil):
        for ob in c.all_objects:
            if ob.type == "MESH" and not (ob.animation_data and ob.animation_data.action and
                                          any(fc.data_path == "hide_render" for fc in _fcurves(ob))):
                C.visible_between(ob, opening.SWAP)
    for ob in liv.all_objects:
        if ob.type == "MESH" and not any(fc.data_path == "hide_render" for fc in _fcurves(ob)):
            C.visible_between(ob, opening.SWAP)


def _fcurves(ob):
    ad = ob.animation_data
    if not ad or not ad.action:
        return []
    out = []
    for layer in ad.action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="preview", choices=MODES)
    ap.add_argument("--frames", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--save", default="")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--cam", default="", help="debug: static camera 'x,y,z,tx,ty,tz,lens'")
    args = ap.parse_args(argv)

    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    render.setup(scene, **MODES[args.mode])
    render.compositor(scene)
    root = scene.collection
    coll = C.collection("World", root)
    lights = C.collection("Lights", root)
    lighting.build(lights, scene)
    camera.build(C.collection("Camera", root))
    opening.build(coll)
    build_world(coll, lights)
    if args.cam:
        v = [float(a) for a in args.cam.split(",")]
        cam = scene.camera
        cam.animation_data_clear(); cam.data.animation_data_clear()
        cam.location = v[:3]
        cam.rotation_quaternion = (Vector(v[3:6]) - Vector(v[:3])).to_track_quat("-Z", "Y")
        cam.data.lens = v[6]
        cam.data.dof.use_dof = False
    print(f"[build] scene built in {time.time() - t0:.1f}s")
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))
    if args.no_render:
        return
    out = args.out or os.path.join(C.ROOT, "render", args.mode)
    render.frames(scene, parse_frames(args.frames), out)


main()
