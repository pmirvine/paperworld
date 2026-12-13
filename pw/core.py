"""Timeline, easing, stepped keyframing, mesh building and point-cache helpers."""
import math
import os
import random
import struct

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

FPS = 60
DURATION = 45.0
FRAMES = int(FPS * DURATION)          # 2700
STEP = 2                              # object animation is posed "on twos"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "render", "cache")
os.makedirs(CACHE, exist_ok=True)

T_PAPER = 0.006                       # card thickness (scene units, 1u ~ 10cm)


# ---------------------------------------------------------------- time
def F(s):
    """Scene frame for time s (seconds)."""
    return 1 + int(round(s * FPS))


def time_of(frame):
    return (frame - 1) / FPS


def pose_frames(t0, t1, step=None):
    step = step or STEP
    f0 = max(1, F(t0))
    f0 -= (f0 - 1) % step
    f1 = min(FRAMES, F(t1) + step)
    return list(range(f0, f1 + 1, step))


def posed_time(t, step=None):
    """Quantise a continuous time onto the stop-motion pose grid."""
    step = step or STEP
    f = F(t)
    f -= (f - 1) % step
    return time_of(f)


# ---------------------------------------------------------------- easing
def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def lin(t, t0, t1):
    return clamp01((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t1)


def smooth(x):
    x = clamp01(x)
    return x * x * (3 - 2 * x)


def smoother(x):
    x = clamp01(x)
    return x * x * x * (x * (x * 6 - 15) + 10)


def ease_out(x, p=3):
    x = clamp01(x)
    return 1 - (1 - x) ** p


def ease_in(x, p=3):
    return clamp01(x) ** p


def spring(x, decay=6.0, freq=10.0):
    """Under-damped step response: 0 -> 1 with overshoot, zero start velocity."""
    if x <= 0:
        return 0.0
    if x >= 1.4:
        return 1.0
    return 1 - math.exp(-decay * x) * (math.cos(freq * x) + decay / freq * math.sin(freq * x))


def mix(a, b, s):
    if isinstance(a, (tuple, list, Vector)):
        return tuple(ai + (bi - ai) * s for ai, bi in zip(a, b))
    return a + (b - a) * s


# ---------------------------------------------------------------- keyframes
def _fcurve(idblock, path, index):
    ad = idblock.animation_data or idblock.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(f"{idblock.name}_act")
    return ad.action.fcurve_ensure_for_datablock(idblock, path, index=index)


def write_keys(idblock, path, frames, values, interp="CONSTANT", index=0):
    """values: scalars (one fcurve at `index`) or tuples (one fcurve per component)."""
    if not frames:
        return
    vals = np.asarray(values, dtype=np.float64)
    comps = [(index, vals)] if vals.ndim == 1 else [(c, vals[:, c]) for c in range(vals.shape[1])]
    for idx, col in comps:
        fc = _fcurve(idblock, path, idx)
        kp = fc.keyframe_points
        assert len(kp) == 0, f"{idblock.name}.{path}[{idx}] already keyed"
        kp.add(len(frames))
        co = np.empty(2 * len(frames))
        co[0::2] = frames
        co[1::2] = col
        kp.foreach_set("co", co)
        if interp != "BEZIER":
            for k in kp:
                k.interpolation = interp
        fc.update()


def animate(idblock, path, fn, t0, t1, step=None, interp="CONSTANT", jitter=0.0, seed=0, index=0):
    """Key fn(t) on the stop-motion pose grid between t0 and t1."""
    frames = pose_frames(t0, t1, step)
    rng = random.Random(seed)
    vals = []
    for f in frames:
        v = fn(time_of(f))
        if jitter:
            if isinstance(v, (tuple, list)):
                v = tuple(c + rng.gauss(0, jitter) for c in v)
            else:
                v = v + rng.gauss(0, jitter)
        vals.append(v)
    write_keys(idblock, path, frames, vals, interp, index)


def animate_every_frame(idblock, path, fn, t0=0.0, t1=DURATION, interp="LINEAR"):
    frames = list(range(max(1, F(t0)), min(FRAMES, F(t1)) + 1))
    write_keys(idblock, path, frames, [fn(time_of(f)) for f in frames], interp)


def visible_between(obj, t0, t1=DURATION + 1):
    """Object renders only for t0 <= t < t1."""
    frames, vals = [1], [1.0]
    if t0 > 0:
        frames.append(F(t0)); vals.append(0.0)
    else:
        vals[0] = 0.0
    if t1 <= DURATION:
        frames.append(F(t1)); vals.append(1.0)
    for path in ("hide_render", "hide_viewport"):
        write_keys(obj, path, frames, vals)


# ---------------------------------------------------------------- meshes
def mesh_from_data(name, verts, faces, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate(clean_customdata=False)
    if uvs is not None:
        uvl = me.uv_layers.new(name="UVMap")
        loop_vi = np.empty(len(me.loops), dtype=np.int64)
        me.loops.foreach_get("vertex_index", loop_vi)
        uv = np.asarray(uvs, dtype=np.float32)[loop_vi]
        uvl.data.foreach_set("uv", uv.ravel())
    me.update()
    return me


def polygon_area(pts):
    a = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i][:2]
        x1, y1 = pts[(i + 1) % len(pts)][:2]
        a += x0 * y1 - x1 * y0
    return a / 2


def ensure_ccw(pts):
    return list(pts) if polygon_area(pts) > 0 else list(reversed(pts))


def triangulate(outline, holes=()):
    """Triangulate a 2D polygon (with optional holes). Returns verts2d, tris."""
    loops = [ensure_ccw(outline)] + [list(reversed(ensure_ccw(h))) for h in holes]
    verts = [p for loop in loops for p in loop]
    tris = tessellate_polygon([[(p[0], p[1], 0.0) for p in loop] for loop in loops])
    tris = [(a, c, b) if _tri_area(verts, a, b, c) < 0 else (a, b, c) for a, b, c in tris]
    return verts, tris


def _tri_area(v, a, b, c):
    return (v[b][0] - v[a][0]) * (v[c][1] - v[a][1]) - (v[c][0] - v[a][0]) * (v[b][1] - v[a][1])


def resample_closed(pts, spacing):
    """Insert points so no edge is longer than spacing (for hand-cut wobble)."""
    out = []
    n = len(pts)
    for i in range(n):
        a = Vector((*pts[i][:2], 0)); b = Vector((*pts[(i + 1) % n][:2], 0))
        k = max(1, int(math.ceil((b - a).length / spacing)))
        for j in range(k):
            p = a.lerp(b, j / k)
            out.append((p.x, p.y))
    return out


def wobble(pts, amp, seed, closed=True, keep=()):
    """Hand-cut imperfection: jitter points along their normals smoothly."""
    rng = random.Random(seed)
    n = len(pts)
    noise = [rng.uniform(-1, 1) for _ in range(n)]
    sm = [(noise[i - 1] + 2 * noise[i] + noise[(i + 1) % n]) / 4 for i in range(n)]
    out = []
    for i, p in enumerate(pts):
        if i in keep:
            out.append(p); continue
        a = pts[i - 1] if (closed or i > 0) else p
        b = pts[(i + 1) % n] if (closed or i < n - 1) else p
        tx, ty = b[0] - a[0], b[1] - a[1]
        L = math.hypot(tx, ty) or 1
        out.append((p[0] - ty / L * amp * sm[i], p[1] + tx / L * amp * sm[i]))
    return out


def new_object(name, me, collection=None, location=(0, 0, 0)):
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    ob.location = location
    return ob


def add_solidify(ob, thickness=T_PAPER, rim_material_offset=1, offset=-1.0):
    m = ob.modifiers.new("thickness", "SOLIDIFY")
    m.thickness = thickness
    m.offset = offset
    m.use_even_offset = True
    m.use_quality_normals = True
    m.material_offset_rim = rim_material_offset
    return m


def assign_materials(ob, mats):
    for m in mats:
        ob.data.materials.append(m)


def collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def empty(name, coll, location=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.05
    coll.objects.link(e)
    e.location = location
    if parent:
        e.parent = parent
    return e


def hinge_frame(a, b, inside):
    """Local frame for a piece hinged on edge a-b with its body on side `inside`.
    Returns (origin, yaw) where local +X runs along the hinge, +Y into the piece."""
    a = Vector((*a[:2], 0)); b = Vector((*b[:2], 0)); inside = Vector((*inside[:2], 0))
    x = (b - a).normalized()
    y = Vector((-x.y, x.x, 0))
    if (inside - a).dot(y) < 0:
        x = -x; y = -y
    return (a + b) / 2, math.atan2(x.y, x.x)


def to_local(pts, origin, yaw):
    c, s = math.cos(-yaw), math.sin(-yaw)
    return [((p[0] - origin[0]) * c - (p[1] - origin[1]) * s,
             (p[0] - origin[0]) * s + (p[1] - origin[1]) * c) for p in pts]


# ---------------------------------------------------------------- point cache
def write_pc2(path, frames_xyz, start_frame=1):
    frames_xyz = [np.asarray(a, dtype="<f4") for a in frames_xyz]
    n = frames_xyz[0].shape[0]
    with open(path, "wb") as fh:
        fh.write(b"POINTCACHE2\0")
        fh.write(struct.pack("<iiffi", 1, n, float(start_frame), 1.0, len(frames_xyz)))
        for a in frames_xyz:
            fh.write(a.tobytes())


def attach_pc2(ob, path, start_frame):
    m = ob.modifiers.new("cache", "MESH_CACHE")
    m.cache_format = "PC2"
    m.filepath = path
    m.frame_start = start_frame
    m.frame_scale = 1.0
    m.interpolation = "NONE"
    m.time_mode = "FRAME"
    m.play_mode = "SCENE"
    m.deform_mode = "OVERWRITE"
    m.forward_axis = "POS_Y"
    m.up_axis = "POS_Z"
    # put it first in the stack
    while ob.modifiers.find(m.name) > 0:
        with bpy.context.temp_override(object=ob):
            bpy.ops.object.modifier_move_up(modifier=m.name)
    return m


def bake_deform(ob, name, fn, t0, t1, rest):
    """Bake fn(t, rest)->(N,3) for every frame t0..t1 (posed on the stop-motion grid)."""
    f0, f1 = F(t0), F(t1)
    cache = {}
    arrays = []
    for f in range(f0, f1 + 1):
        tp = posed_time(time_of(f))
        if tp not in cache:
            cache[tp] = fn(tp, rest)
        arrays.append(cache[tp])
    path = os.path.join(CACHE, f"{name}.pc2")
    write_pc2(path, arrays, f0)
    return attach_pc2(ob, path, f0)
