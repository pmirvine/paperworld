"""Act 1: one blank sheet hangs in darkness, folds into quarters, falls and opens flat."""
import math

import numpy as np
from mathutils import Euler, Matrix, Vector

from . import core as C
from .layout import X0, X1, Y0, Y1, relief
from .materials import PAL, paper_pair

# beats (seconds)
FOLD1 = (3.6, 4.9)
FOLD2 = (5.0, 6.1)
DESCENT = (5.9, 7.7)
UNFOLD2 = (7.45, 8.15)
UNFOLD1 = (8.1, 8.95)
SETTLE = (8.85, 9.5)
SWAP = 9.6

R1, R2 = 0.009, 0.028          # crease radii (second fold wraps the doubled packet)
FLOAT_C = Vector((0.0, 0.4, 2.1))


def graded(a, b, bands, coarse):
    """Coordinates from a to b, fine near 0 (bands: [(radius, spacing), ...])."""
    xs = {0.0}
    lo = 0.0
    for rad, sp in bands:
        n = int(math.ceil((rad - lo) / sp))
        for i in range(1, n + 1):
            v = lo + (rad - lo) * i / n
            xs.add(v); xs.add(-v)
        lo = rad
    for side, end in ((1, b), (-1, a)):
        span = abs(end) - lo
        n = int(math.ceil(span / coarse))
        for i in range(1, n + 1):
            xs.add(side * (lo + span * i / n))
    return np.array(sorted(x for x in xs if a - 1e-9 <= x <= b + 1e-9))


def fold(P, origin, n, u, theta, r):
    """Fold every point with (P-origin).n > 0 up (toward u) about the crease line,
    with a rounded crease of radius r."""
    if theta <= 1e-6:
        return P
    rel = P - origin
    d = rel @ n
    h = rel @ u
    m = d > 0
    L = theta * r
    dn = d.copy(); dz = h.copy()
    a = m & (d <= L)
    phi = d[a] / r
    rad = r - h[a]
    dn[a] = rad * np.sin(phi)
    dz[a] = r - rad * np.cos(phi)
    b = m & (d > L)
    rb = r - h[b]
    e = d[b] - L
    dn[b] = rb * math.sin(theta) + e * math.cos(theta)
    dz[b] = r - rb * math.cos(theta) + e * math.sin(theta)
    return P + np.outer(dn - d, n) + np.outer(dz - h, u)


def angles(t):
    th1 = math.pi * (C.smoother(C.lin(t, *FOLD1)) - C.ease_out(C.lin(t, *UNFOLD1), 2.2))
    th2 = (math.pi - 0.05) * (C.smoother(C.lin(t, *FOLD2)) - C.smoother(C.lin(t, *UNFOLD2)))
    return max(th1, 0.0), max(th2, 0.0)


def deform(t, rest):
    x, y = rest[:, 0], rest[:, 1]
    P = rest.copy()
    # floating: slow travelling undulation, fading before the first fold
    a = 0.05 * (1 - C.smooth(C.lin(t, 2.6, 3.55)))
    if a > 0:
        P[:, 2] += a * (np.sin(1.7 * x - 1.3 * t + 0.6 * y) * (0.6 + 0.4 * (x / 3))
                        + 0.5 * np.sin(1.1 * y + 0.9 * t)) + 0.012 * x * x * (1 - C.lin(t, 2.6, 3.55))
    th1, th2 = angles(t)
    P = fold(P, np.array([0.0, 0, 0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), th1, R1)
    P = fold(P, np.array([0.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0]), th2, R2)
    # applied after folding so the crease geometry stays valid:
    # the air under a falling sheet lifts its edges, then it bounces as it lands
    fall = C.smooth(C.lin(t, 6.8, 7.6)) * (1 - C.smooth(C.lin(t, 7.6, 8.2)))
    land = math.exp(-max(0.0, t - UNFOLD1[1]) * 5.0) * C.lin(t, UNFOLD1[1] - 0.25, UNFOLD1[1])
    bounce = land * math.cos(max(0.0, t - UNFOLD1[1]) * 14.0)
    edge = (np.abs(x) / 3) ** 3 + (np.abs(y) / 2) ** 3
    P[:, 2] += (0.05 * fall + 0.07 * max(bounce, 0.0)) * edge * (1 if th1 < 0.5 and th2 < 0.5 else 0.3)
    # residual creases appear as the sheet settles
    P[:, 2] += relief(x, y) * C.smooth(C.lin(t, SETTLE[0], SETTLE[1]))
    return P.astype(np.float32)


def transform(t):
    """Object location/rotation: hangs, turns, then lies down so that the opened
    sheet ends exactly at the origin."""
    th1, th2 = angles(t)
    s1 = th1 / math.pi if t < UNFOLD2[0] else 1.0 * (t < UNFOLD1[1]) * (th1 / math.pi)
    o = Vector((-1.5 * min(1, th1 / math.pi * 1.05), -1.0 * min(1, th2 / math.pi * 1.05), 0.0))
    k = C.smoother(C.lin(t, *DESCENT))
    rx = math.radians(74 - 4 * C.smooth(t / 6)) * (1 - k)
    # starts nearly edge-on (a thin bright line), then turns to face us
    rz = math.radians(-24 + 14 * C.smooth(t / 6.5) - 78 * (1 - C.smoother(C.lin(t, 0.2, 3.4)))) * (1 - k)
    ry = math.radians(4 * math.sin(t * 0.7)) * (1 - k)
    R = Euler((rx, ry, rz)).to_matrix()
    bob = Vector((0.0, 0.0, 0.05 * math.sin(t * 1.1)))
    loc_float = FLOAT_C + bob - R @ o
    loc = loc_float * (1 - k)
    return tuple(loc) + (rx, ry, rz)


def build(coll):
    xs = graded(X0, X1, [(0.05, 0.005), (0.3, 0.02)], 0.06)
    ys = graded(Y0, Y1, [(0.12, 0.006), (0.35, 0.02)], 0.06)
    nx, ny = len(xs), len(ys)
    X, Y = np.meshgrid(xs, ys)
    rest = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], axis=1)
    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.append((a, a + 1, a + nx + 1, a + nx))
    me = C.mesh_from_data("opening_sheet", rest, faces, uvs=rest[:, :2])
    ob = C.new_object("OpeningSheet", me, coll)
    C.assign_materials(ob, paper_pair("sheet", PAL["sheet"]))
    C.add_solidify(ob)
    for p in ob.data.polygons:
        p.use_smooth = True
    C.bake_deform(ob, "opening_sheet", deform, 0.0, SWAP + 0.1, rest)
    C.animate(ob, "location", lambda t: transform(t)[:3], 0.0, SETTLE[1])
    C.animate(ob, "rotation_euler", lambda t: transform(t)[3:], 0.0, SETTLE[1])
    C.visible_between(ob, 0.0, SWAP)
    print(f"opening sheet: {len(rest)} verts")
    return ob
