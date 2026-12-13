"""One continuous motion-control camera move, smoothed from keyed poses."""
import math

import bpy
import numpy as np
from mathutils import Vector

from . import core as C

# (time, position, look-at, focal length mm, f-stop)
KEYS = [
    (0.0, (1.9, -3.2, 2.55), (0.2, 0.4, 2.05), 50, 1.4),
    (3.0, (1.1, -3.0, 2.35), (0.0, 0.4, 2.05), 50, 1.4),
    (6.0, (0.3, -4.6, 2.9), (-0.6, -0.2, 1.3), 42, 2.0),
    (8.0, (0.2, -6.2, 3.9), (-0.4, -0.3, 0.0), 35, 4.0),
    (9.8, (0.0, -6.6, 4.4), (0.0, 0.0, 0.0), 35, 5.0),
]
SIGMA = 0.55   # seconds of smoothing


def sample(keys=None):
    keys = keys or KEYS
    ts = np.array([k[0] for k in keys])
    n = C.FRAMES
    t = np.array([C.time_of(f) for f in range(1, n + 1)])
    cols = []
    for idx in range(1, 5):
        arr = np.array([np.atleast_1d(k[idx]) for k in keys], dtype=float)
        cols.append(np.stack([np.interp(t, ts, arr[:, c]) for c in range(arr.shape[1])], axis=1))
    # gaussian smoothing with edge padding
    s = int(SIGMA * C.FPS)
    kern = np.exp(-0.5 * (np.arange(-3 * s, 3 * s + 1) / s) ** 2)
    kern /= kern.sum()
    out = []
    for a in cols:
        pad = np.pad(a, ((3 * s, 3 * s), (0, 0)), mode="edge")
        out.append(np.stack([np.convolve(pad[:, c], kern, mode="valid") for c in range(a.shape[1])], axis=1))
    return t, out


def build(coll, keys=None):
    cam_data = bpy.data.cameras.new("Camera")
    cam = bpy.data.objects.new("Camera", cam_data)
    coll.objects.link(cam)
    bpy.context.scene.camera = cam
    cam_data.sensor_width = 36
    cam_data.clip_start = 0.01
    cam_data.clip_end = 200
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_blades = 7
    cam_data.dof.aperture_ratio = 1.0
    t, (pos, tgt, lens, fstop) = sample(keys)
    frames = list(range(1, C.FRAMES + 1))
    cam.rotation_mode = "QUATERNION"
    rots, focus, prev = [], [], None
    for p, q in zip(pos, tgt):
        d = Vector(q) - Vector(p)
        quat = d.to_track_quat("-Z", "Y")
        if prev is not None and quat.dot(prev) < 0:
            quat.negate()
        prev = quat
        rots.append(tuple(quat))
        focus.append(d.length)
    C.write_keys(cam, "location", frames, [tuple(p) for p in pos], "LINEAR")
    C.write_keys(cam, "rotation_quaternion", frames, rots, "LINEAR")
    C.write_keys(cam_data, "lens", frames, lens[:, 0], "LINEAR")
    C.write_keys(cam_data, "dof.focus_distance", frames, focus, "LINEAR")
    C.write_keys(cam_data, "dof.aperture_fstop", frames, fstop[:, 0], "LINEAR")
    return cam


