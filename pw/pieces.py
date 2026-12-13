"""Pieces cut from the top sheet that stand up on hinges: mountains, trees, river
flaps and the bridge. Each is built flat in a hinge frame (local +X along the hinge,
body toward +Y) and keyed with stepped hinge angles and a centre-crease fold."""
import math
import random

import numpy as np
from mathutils import Vector

from . import core as C
from . import ground as G
from .layout import RIVER, X0, X1, Y0, Y1, relief1, river_half_width
from .materials import PAL, paper_pair

SHEET_MATS = None


def mats():
    global SHEET_MATS
    if SHEET_MATS is None:
        SHEET_MATS = paper_pair("sheet", PAL["sheet"])
    return SHEET_MATS


def local_to_world(pts, origin, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return [(origin[0] + x * c - y * s, origin[1] + x * s + y * c) for x, y in pts]


def _median(apex, k):
    return [(apex[0] * i / k, apex[1] * i / k) for i in range(1, k)]


def build_piece(name, coll, origin, yaw, outline=None, right=None, left=None,
                fold_deg=0.0, materials=None, group="main", circle=None, cut=True, z_base=None):
    """Create a piece object and register its cut. Returns the object."""
    if outline is not None:
        verts2, tris = C.triangulate(outline)
        boundary = C.ensure_ccw(outline)
        side = [0.0] * len(verts2)
    else:
        apex = right[-1]
        med = _median(apex, max(3, int(Vector((*apex, 0)).length / 0.02)))
        verts2 = [right[0]] + right[1:-1] + [apex] + med + left[1:-1]
        nR = len(right) - 2
        i_apex = 1 + nR
        i_med = list(range(i_apex + 1, i_apex + 1 + len(med)))
        i_left = list(range(i_apex + 1 + len(med), len(verts2)))
        poly_r = [0] + list(range(1, 1 + nR)) + [i_apex] + i_med[::-1]
        poly_l = [0] + i_left + [i_apex] + i_med[::-1]
        tris = []
        for poly in (poly_r, poly_l):
            pts = [verts2[i] for i in poly]
            if C.polygon_area(pts) < 0:
                poly = poly[::-1]; pts = pts[::-1]
            for a, b, c in C.triangulate(pts)[1]:
                tris.append((poly[a], poly[b], poly[c]))
        boundary = [verts2[i] for i in [0] + list(range(1, 1 + nR)) + [i_apex] + i_left[::-1]]
        m = Vector((*apex, 0)).normalized()
        side = [m.x * p[1] - m.y * p[0] for p in verts2]  # >0 on the right
    world = local_to_world(verts2, origin, yaw)
    zb = relief1(origin[0], origin[1]) if z_base is None else z_base
    verts = [(x, y, relief1(wx, wy) - zb) for (x, y), (wx, wy) in zip(verts2, world)]
    me = C.mesh_from_data(name, verts, tris, uvs=world)
    for mt in materials or mats():
        me.materials.append(mt)
    ob = C.new_object(name, me, coll, location=(origin[0], origin[1], zb))
    ob.rotation_euler = (0, 0, yaw)
    C.add_solidify(ob)
    if fold_deg and outline is None:
        a = math.radians(fold_deg)
        ob.shape_key_add(name="Basis")
        k = ob.shape_key_add(name="fold")
        apex = Vector((*right[-1], 0))
        mdir = apex.normalized()
        perp = Vector((mdir.y, -mdir.x, 0))
        for i, (v, s) in enumerate(zip(verts, side)):
            p = Vector(v)
            foot = mdir * p.dot(mdir)
            off = p.dot(perp)
            k.data[i].co = foot + perp * off * math.cos(a) - Vector((0, 0, abs(off) * math.sin(a))) \
                + Vector((0, 0, p.z))
    if cut:
        G.register_cut(local_to_world(boundary, origin, yaw), circle, group)
    return ob


def key_hinge(ob, angle_fn, t0, t1, jitter=0.0, seed=0):
    C.animate(ob, "rotation_euler", angle_fn, t0, t1, index=0, jitter=jitter, seed=seed)


def key_fold(ob, fn, t0, t1):
    key = ob.data.shape_keys
    C.animate(key, 'key_blocks["fold"].value', fn, t0, t1)


def pop(t, start, dur, target, decay=6.0, freq=10.0):
    return target * C.spring((t - start) / dur, decay, freq)


# ======================================================================= mountains
MOUNTAINS = [  # x, hinge y, width, height, start time
    (-2.15, 0.78, 1.45, 1.05, 10.0),
    (-0.78, 0.8, 1.3, 1.22, 10.35),
    (1.62, 0.8, 1.25, 1.12, 10.7),
    (2.62, 0.9, 0.66, 0.78, 11.05),
    (-1.95, 0.08, 0.95, 0.56, 11.5),
    (-0.6, 0.1, 0.72, 0.48, 11.8),
    (1.5, 0.12, 0.9, 0.6, 12.1),
    (2.5, 0.14, 0.7, 0.46, 12.35),
]


def mountain_contour(w, h, rng, sign, ax):
    """From the base centre, out to the base corner, then up a ridge of shoulders and
    notches to the apex at (ax, h)."""
    corner = sign * w / 2
    pts = [(0.0, 0.0), (corner, 0.0)]
    n = rng.choice([5, 6, 7])
    for i in range(1, n):
        u = i / n
        x = corner + (ax - corner) * u
        y = h * (u ** 1.25)
        if i % 2:      # shoulder peak
            y += h * rng.uniform(0.06, 0.16) * math.sin(math.pi * u)
        else:          # notch
            y -= h * rng.uniform(0.02, 0.06) * math.sin(math.pi * u)
        pts.append((x, max(0.02 * h, y)))
    pts.append((ax, h))
    return pts


def build_mountains(coll):
    obs = []
    for i, (x, hy, w, h, t0) in enumerate(MOUNTAINS):
        rng = random.Random(100 + i)
        ax = rng.uniform(-0.14, 0.14) * w
        right = mountain_contour(w, h, rng, 1, ax)
        left = mountain_contour(w, h, rng, -1, ax)
        right = right[:2] + C.wobble(right[2:-1], 0.008, i * 7, closed=False) + right[-1:]
        left = left[:2] + C.wobble(left[2:-1], 0.008, i * 7 + 3, closed=False) + left[-1:]
        ob = build_piece(f"Mountain{i}", coll, (x, hy), 0.0, right=right, left=left, fold_deg=38,
                         circle=None)
        stand = math.radians(88 + rng.uniform(-3, 3))
        key_hinge(ob, lambda t, t0=t0, s=stand: pop(t, t0, 1.5, s, 5.0, 7.0), t0 - 0.1, t0 + 2.2,
                  jitter=math.radians(0.12), seed=i)
        key_fold(ob, lambda t, t0=t0: C.spring((t - t0 - 0.35) / 1.3, 5.0, 8.0), t0, t0 + 2.2)
        obs.append(ob)
    return obs


# ======================================================================= river
RIVER_SEG = 0.17
BRIDGE_AT = 0.62    # fraction along river


def river_frames():
    n = int(RIVER.length / RIVER_SEG)
    out = []
    for i in range(n + 1):
        s = RIVER.length * i / n
        p, d = RIVER.at(s)
        nrm = Vector((-d.y, d.x, 0))
        hw = river_half_width(s)
        out.append((s, p, nrm, hw))
    return out


def build_river(coll, t_start=14.0, t_seg=0.11):
    fr = river_frames()
    # one cut for the whole river bed
    left_bank = [(p + nrm * hw).to_tuple(4)[:2] for s, p, nrm, hw in fr]
    right_bank = [(p - nrm * hw).to_tuple(4)[:2] for s, p, nrm, hw in fr]
    # the river runs off the front edge of the sheet
    (_, pe, ne, we), (_, pq, _, _) = fr[-1], fr[-2]
    ext = (pe - pq).normalized() * 0.12
    left_bank.append((pe + ne * we + ext).to_tuple()[:2])
    right_bank.append((pe - ne * we + ext).to_tuple()[:2])
    G.register_cut(left_bank + right_bank[::-1], None, "river")
    nb = int(BRIDGE_AT * (len(fr) - 1))
    flaps = []
    for i in range(len(fr) - 1):
        if i == nb:
            continue
        (s0, p0, n0, w0), (s1, p1, n1, w1) = fr[i], fr[i + 1]
        t0 = t_start + i * t_seg
        for side, sgn in (("L", 1), ("R", -1)):
            a, b = p0 + n0 * w0 * sgn, p1 + n1 * w1 * sgn
            inside = (p0 + p1) / 2
            origin, yaw = C.hinge_frame(a, b, inside)
            poly = [a.to_tuple()[:2], b.to_tuple()[:2], p1.to_tuple()[:2], p0.to_tuple()[:2]]
            loc = C.to_local(poly, origin, yaw)
            ob = build_piece(f"Flap{i}{side}", coll, origin, yaw, outline=loc, cut=False)
            target = math.radians(176 + random.Random(i * 2 + sgn).uniform(-2, 2))
            tt = t0 + (0.04 if side == "R" else 0.0)
            key_hinge(ob, lambda t, tt=tt, g=target: g * C.spring((t - tt) / 0.75, 7.0, 9.0) if t < tt + 1.2
                      else g, tt - 0.05, tt + 1.25, jitter=math.radians(0.1), seed=i * 3 + sgn)
            flaps.append(ob)
    return flaps, fr, nb


def build_bridge(coll, fr, nb, t0=17.2):
    """The river cover at the bridge stays whole, is cut a little longer than the river
    is wide, and arches up as its ends slide in."""
    (s0, p0, n0, w0), (s1, p1, n1, w1) = fr[nb], fr[nb + 1]
    c = (p0 + p1) / 2
    along = (p1 - p0).normalized()
    nrm = Vector((-along.y, along.x, 0))
    hw = max(w0, w1)
    over = 0.07
    L = 2 * (hw + over)
    width = (p1 - p0).length
    a = c - nrm * (hw + over)
    origin, yaw = C.hinge_frame(a - along * width / 2, a + along * width / 2, c)
    # local: X across the bridge width, Y across the river (0..L)
    ny = 40
    xs = [-width / 2, -width / 6, width / 6, width / 2]
    verts2, faces = [], []
    for j in range(ny + 1):
        for x in xs:
            verts2.append((x, L * j / ny))
    for j in range(ny):
        for i in range(len(xs) - 1):
            q = j * len(xs) + i
            faces.append((q, q + 1, q + len(xs) + 1, q + len(xs)))
    world = local_to_world(verts2, origin, yaw)
    zb = relief1(origin[0], origin[1])
    verts = [(x, y, relief1(wx, wy) - zb) for (x, y), (wx, wy) in zip(verts2, world)]
    me = C.mesh_from_data("bridge", verts, faces, uvs=world)
    for mt in mats():
        me.materials.append(mt)
    ob = C.new_object("Bridge", me, coll, location=(origin[0], origin[1], zb))
    ob.rotation_euler = (0, 0, yaw)
    C.add_solidify(ob)
    # arch shape: length preserving sine arch
    span_ratio = 0.84
    span = L * span_ratio
    hgt = _arch_height(L, span)
    ob.shape_key_add(name="Basis")
    k = ob.shape_key_add(name="fold")
    for i, (x, y, z) in enumerate(verts):
        u = y / L
        yy = L / 2 + (u - 0.5) * span
        k.data[i].co = (x, yy, z + hgt * math.sin(math.pi * u))
    key_fold(ob, lambda t: C.spring((t - t0) / 1.1, 5.5, 8.5), t0 - 0.05, t0 + 1.6)
    # the bridge is cut out along with its bank tabs
    outline = [(-width / 2, 0), (width / 2, 0), (width / 2, L), (-width / 2, L)]
    G.register_cut(local_to_world(outline, origin, yaw), None, "bridge")
    ob["arch"] = (origin[0], origin[1], yaw, L, span, hgt, zb)
    return ob


def _arch_height(L, span):
    lo, hi = 0.0, L
    for _ in range(50):
        h = (lo + hi) / 2
        xs = np.linspace(0, 1, 400)
        y = h * np.sin(np.pi * xs)
        length = np.sum(np.hypot(np.diff(xs) * span, np.diff(y)))
        lo, hi = (h, hi) if length < L else (lo, h)
    return h


# ======================================================================= trees
def pine_contour(h, w, rng, sign):
    tw, th = 0.012 * (h / 0.25), h * 0.13
    tiers = rng.choice([3, 4, 4, 5])
    pts = [(0.0, 0.0), (sign * tw, 0.0), (sign * tw, th)]
    y = th
    for i in range(tiers):
        frac = 1 - i / tiers
        ww = w * (0.45 + 0.55 * frac) * rng.uniform(0.9, 1.08)
        pts.append((sign * ww / 2, y))
        y_next = th + (h - th) * (i + 1) / tiers * 0.98
        if i < tiers - 1:
            pts.append((sign * ww * 0.18, y_next - (h - th) / tiers * 0.25))
        y = y_next - (h - th) / tiers * 0.25
    pts.append((0.0, h))
    return pts


def round_contour(h, w, rng, sign):
    tw, th = 0.011 * (h / 0.22), h * 0.3
    R = w / 2
    cy = h - R
    pts = [(0.0, 0.0), (sign * tw, 0.0), (sign * tw, th)]
    n = 9
    start = -math.asin(min(0.95, tw / R)) - math.pi / 2
    a0 = -math.pi / 2 + 0.35
    for i in range(n + 1):
        a = a0 + (math.pi / 2 - a0) * i / n
        rr = R * (1 + 0.06 * math.sin(i * 2.3 + rng.uniform(0, 6)))
        pts.append((sign * rr * math.cos(a), cy + rr * math.sin(a)))
    pts[-1] = (0.0, pts[-1][1])
    return pts


def cypress_contour(h, w, rng, sign):
    tw, th = 0.01, h * 0.08
    pts = [(0.0, 0.0), (sign * tw, 0.0), (sign * tw, th)]
    n = 8
    for i in range(n):
        u = (i + 0.5) / n
        pts.append((sign * (w / 2) * math.sin(math.pi * (0.15 + 0.85 * u)) ** 0.8 * (1 - 0.3 * u),
                    th + (h - th) * u))
    pts.append((0.0, h))
    return pts


FOREST_ZONES = [  # (x0, x1, y0, y1, density weight)
    (-2.9, -0.75, -1.9, -0.05, 1.0),
    (0.85, 2.95, -0.55, 0.12, 0.8),
    (-0.2, 1.0, -1.95, -1.1, 0.5),
    (-2.9, -0.2, 0.0, 0.8, 0.6),
    (-0.3, 1.1, 0.2, 1.95, 0.4),
    (0.8, 2.95, 0.15, 0.85, 0.4),
]
EPICENTRES = [((-1.8, -1.0), 15.4), ((1.9, -0.25), 16.6), ((0.55, -1.55), 17.6),
              ((-2.6, 0.4), 16.2), ((0.4, 1.4), 15.0)]


def build_trees(coll, avoid, n_max=240, seed=7):
    rng = random.Random(seed)
    trees = []
    tries = 0
    while len(trees) < n_max and tries < 60000:
        tries += 1
        z = rng.choices(FOREST_ZONES, weights=[zz[4] for zz in FOREST_ZONES])[0]
        x, y = rng.uniform(z[0], z[1]), rng.uniform(z[2], z[3])
        kind = rng.choices(["pine", "round", "cypress"], weights=[5, 3, 1.5])[0]
        h = rng.uniform(0.17, 0.4) * (1.2 if kind == "cypress" else 1)
        w = h * {"pine": rng.uniform(0.55, 0.75), "round": rng.uniform(0.6, 0.8),
                 "cypress": rng.uniform(0.28, 0.36)}[kind]
        yaw = rng.uniform(0, 2 * math.pi)
        cx, cy = x + -math.sin(yaw) * h / 2, y + math.cos(yaw) * h / 2
        r = math.hypot(w / 2, h / 2) * 0.92 + 0.008
        if not (X0 + 0.08 < cx - r and cx + r < X1 - 0.08 and Y0 + 0.08 < cy - r and cy + r < Y1 - 0.08):
            continue
        d, s = RIVER.closest(cx, cy)
        if d < 2 * river_half_width(s) + r + 0.02:   # leave room for the opened flaps
            continue
        if any(f(cx, cy, r) for f in avoid):
            continue
        if not G.free(cx, cy, r):
            continue
        contour = {"pine": pine_contour, "round": round_contour, "cypress": cypress_contour}[kind]
        right = contour(h, w, random.Random(len(trees) * 3 + 1), 1)
        left = contour(h, w, random.Random(len(trees) * 3 + 1), -1)
        right = right[:3] + C.wobble(right[3:-1], 0.002, len(trees), closed=False) + right[-1:]
        left = left[:3] + C.wobble(left[3:-1], 0.002, len(trees) + 99, closed=False) + left[-1:]
        i = len(trees)
        ob = build_piece(f"Tree{i}", coll, (x, y), yaw, right=right, left=left,
                         fold_deg=rng.uniform(30, 48), circle=(cx, cy, r))
        # ripple outward from the nearest epicentre
        (ex, ey), te = min(EPICENTRES, key=lambda e: math.hypot(x - e[0][0], y - e[0][1]))
        t0 = te + math.hypot(x - ex, y - ey) / 0.9 + rng.uniform(0, 0.25)
        stand = math.radians(90 + rng.uniform(-6, 4))
        key_hinge(ob, lambda t, t0=t0, s=stand: pop(t, t0, 0.8, s, 6.0, 11.0), t0 - 0.05, t0 + 1.2,
                  jitter=math.radians(0.15), seed=i)
        key_fold(ob, lambda t, t0=t0: C.spring((t - t0 - 0.12) / 0.7, 6.0, 10.0), t0, t0 + 1.2)
        trees.append(ob)
    print(f"[trees] {len(trees)} trees after {tries} tries")
    return trees


# ======================================================================= slit trees
SLIT_COLOURS = [("#3f5f3a", 4), ("#5f7f4a", 4), ("#7f9a6a", 3), ("#9a9a52", 1.5), ("#c98b3a", 0.8),
                ("#f3ede1", 1.2)]


def build_slit_trees(coll, avoid, n_max=190, seed=17):
    """Coloured trees pushed up from beneath through thin slits, like scenery rising
    through a stage floor; they open their centre fold once they are up."""
    from .village import net_mats
    rng = random.Random(seed)
    zones = FOREST_ZONES + [(-2.9, -0.2, -0.05, 0.12, 0.5), (0.85, 2.95, -0.6, 0.1, 0.4)]
    trees, spots = [], []
    tries = 0
    while len(trees) < n_max and tries < 80000:
        tries += 1
        z = rng.choices(zones, weights=[zz[4] for zz in zones])[0]
        x, y = rng.uniform(z[0], z[1]), rng.uniform(z[2], z[3])
        kind = rng.choices(["pine", "round", "cypress"], weights=[5, 3, 2])[0]
        h = rng.uniform(0.14, 0.34) * (1.2 if kind == "cypress" else 1)
        w = h * {"pine": rng.uniform(0.55, 0.75), "round": rng.uniform(0.6, 0.8),
                 "cypress": rng.uniform(0.28, 0.36)}[kind]
        r = w * 0.42 + 0.01
        if not (X0 + 0.06 < x - r and x + r < X1 - 0.06 and Y0 + 0.06 < y - r and y + r < Y1 - 0.06):
            continue
        d, s = RIVER.closest(x, y)
        if d < 2 * river_half_width(s) + r + 0.02:
            continue
        if any(f(x, y, r) for f in avoid):
            continue
        if not G.free(x, y, r) or any(math.hypot(x - a, y - b) < r + c for a, b, c in spots):
            continue
        spots.append((x, y, r))
        yaw = rng.uniform(0, 2 * math.pi)
        i = len(trees)
        contour = {"pine": pine_contour, "round": round_contour, "cypress": cypress_contour}[kind]
        right = contour(h, w, random.Random(i * 5 + 2), 1)
        left = contour(h, w, random.Random(i * 5 + 2), -1)
        right = right[:3] + C.wobble(right[3:-1], 0.002, i + 500, closed=False) + right[-1:]
        left = left[:3] + C.wobble(left[3:-1], 0.002, i + 900, closed=False) + left[-1:]
        col = rng.choices([c for c, _ in SLIT_COLOURS], weights=[wt for _, wt in SLIT_COLOURS])[0]
        mats_ = net_mats(f"tree_{col}", col, inner_hex=col)
        ob = build_piece(f"SlitTree{i}", coll, (x, y), yaw, right=right, left=left,
                         fold_deg=rng.uniform(35, 55), materials=mats_, cut=False, z_base=relief1(x, y))
        ob.rotation_euler = (math.pi / 2, 0, yaw)
        (ex, ey), te = min(EPICENTRES, key=lambda e: math.hypot(x - e[0][0], y - e[0][1]))
        t0 = te + 0.35 + math.hypot(x - ex, y - ey) / 0.8 + rng.uniform(0, 0.35)
        z0 = relief1(x, y)
        C.animate(ob, "location",
                  lambda t, t0=t0, x=x, y=y, z0=z0, h=h: (x, y, z0 - (h + 0.02) * (1 - C.spring((t - t0) / 0.55, 6.5, 12.0))),
                  t0 - 0.05, t0 + 0.9)
        key_fold(ob, lambda t, t0=t0: C.spring((t - t0 - 0.3) / 0.6, 6.0, 10.0), t0, t0 + 1.2)
        C.visible_between(ob, t0 - 0.05)
        trees.append(ob)
    print(f"[slit trees] {len(trees)} after {tries} tries")
    return trees
