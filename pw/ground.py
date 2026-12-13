"""The layered ground: a cut white top sheet over a coloured layer over a dark board.
Every piece that lifts out of the world registers its outline here; the top sheet
gets a real hole for each one, so lifting a piece reveals the colour underneath."""
import math
import random

import bpy
import numpy as np

from . import core as C
from .layout import RIVER, X0, X1, Y0, Y1, relief, river_half_width
from .materials import PAL, hexcol, paper, paper_pair

CUTS = {}           # group -> world-space polygons cut from the top sheet (no overlaps within a group)
OCCUPIED = []       # (x, y, r) circles used by placement
GAP = 1.3 * C.T_PAPER
LAYER_Z = -(C.T_PAPER + GAP)          # top of the colour layer, relative to relief


def register_cut(poly, circle=None, group="main"):
    CUTS.setdefault(group, []).append(poly)
    if circle:
        OCCUPIED.append(circle)


def free(x, y, r):
    return all(math.hypot(x - a, y - b) > r + c for a, b, c in OCCUPIED)


def _grid(x0, x1, y0, y1, sp):
    xs = np.linspace(x0, x1, int(round((x1 - x0) / sp)) + 1)
    ys = np.linspace(y0, y1, int(round((y1 - y0) / sp)) + 1)
    X, Y = np.meshgrid(xs, ys)
    nx, ny = len(xs), len(ys)
    faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i)
             for j in range(ny - 1) for i in range(nx - 1)]
    return X.ravel(), Y.ravel(), faces


def _prism(name, polys, coll, mat):
    verts, faces = [], []
    for poly in polys:
        vs, tris = C.triangulate(poly)
        n = len(vs)
        base = len(verts)
        verts += [(x, y, -0.2) for x, y in vs] + [(x, y, 0.2) for x, y in vs]
        faces += [(base + c, base + b, base + a) for a, b, c in tris]
        faces += [(base + n + a, base + n + b, base + n + c) for a, b, c in tris]
        # side walls follow the ccw outline used by triangulate
        ring = list(range(n))  # triangulate keeps the outline order (ccw) for the first loop
        for i in ring:
            j = (i + 1) % n
            faces.append((base + i, base + j, base + n + j, base + n + i))
    me = C.mesh_from_data(name, verts, faces)
    me.materials.append(mat)
    ob = C.new_object(name, me, coll)
    return ob


def build_top(coll, cutter_coll):
    """White top sheet with every registered cut, as a static mesh."""
    X, Y, faces = _grid(X0, X1, Y0, Y1, 0.04)
    Z = relief(X, Y)
    rest = np.stack([X, Y, Z], axis=1)
    me = C.mesh_from_data("top_sheet_src", rest, faces, uvs=rest[:, :2])
    mats = paper_pair("sheet", PAL["sheet"])
    for m in mats:
        me.materials.append(m)
    src = C.new_object("TopSheetSrc", me, coll)
    C.add_solidify(src)
    cutters = []
    for group, polys in CUTS.items():
        cutter = _prism(f"Cutters_{group}", polys, cutter_coll, mats[1])
        cutter.hide_render = True
        boo = src.modifiers.new(f"cuts_{group}", "BOOLEAN")
        boo.operation = "DIFFERENCE"
        boo.solver = "MANIFOLD"
        boo.object = cutter
        boo.material_mode = "TRANSFER"
        cutters.append(cutter)
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
    me2.name = "top_sheet"
    bpy.data.objects.remove(src)
    for c in cutters:
        bpy.data.objects.remove(c)
    for p in me2.polygons:
        p.use_smooth = False
    ob = C.new_object("TopSheet", me2, coll)
    print(f"[ground] top sheet: {len(me2.vertices)} verts, {sum(map(len, CUTS.values()))} cuts")
    return ob


def layer_color(x, y, rng_noise):
    d, s = RIVER.closest(x, y)
    hw = river_half_width(s)
    meadow = np.array(hexcol(PAL["meadow"])[:3])
    moss = np.array(hexcol(PAL["moss"])[:3])
    stone = np.array(hexcol(PAL["stone"])[:3])
    river = np.array(hexcol(PAL["river"])[:3])
    deep = np.array(hexcol(PAL["river_deep"])[:3])
    if d < hw + 0.03:
        k = min(1.0, d / (hw + 0.03))
        return deep * (1 - k * k) + river * k * k, -0.006 * (1 - k * k)
    g = 0.5 + 0.5 * rng_noise
    c = moss * g + meadow * (1 - g)
    if y > 0.05:
        m = min(1.0, (y - 0.05) / 0.3)
        c = c * (1 - m) + stone * m
    return c, 0.0


def build_layers(coll):
    # coloured layer (vertex colours = several papers butted together under the top sheet)
    X, Y, faces = _grid(X0 + 0.03, X1 - 0.03, Y0 + 0.03, Y1 - 0.03, 0.02)
    noise = (np.sin(X * 2.3 + 1.1) * np.cos(Y * 3.1 - 0.4) + 0.5 * np.sin(X * 5.7 + Y * 4.3)) / 1.5
    cols, dz = [], []
    for x, y, n in zip(X, Y, noise):
        c, z = layer_color(x, y, n)
        cols.append(c); dz.append(z)
    Z = relief(X, Y) + LAYER_Z + np.array(dz)
    rest = np.stack([X, Y, Z], axis=1)
    me = C.mesh_from_data("colour_layer", rest, faces, uvs=rest[:, :2] + 7.3)
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    rgba = np.concatenate([np.array(cols), np.ones((len(cols), 1))], axis=1).astype(np.float32)
    attr.data.foreach_set("color", rgba.ravel())
    lay = paper("layer", (1, 1, 1, 1), color_attr="Col", seed=1.0, translucency=0.1)
    lay_e = paper("layer_edge", (1, 1, 1, 1), color_attr="Col", seed=1.0, edge=True, translucency=0.1)
    me.materials.append(lay); me.materials.append(lay_e)
    for p in me.polygons:
        p.use_smooth = True
    ob = C.new_object("ColourLayer", me, coll)
    C.add_solidify(ob)
    # board
    X, Y, faces = _grid(X0 + 0.07, X1 - 0.07, Y0 + 0.07, Y1 - 0.07, 0.1)
    Z = relief(X, Y) + LAYER_Z - C.T_PAPER - 0.002
    rest = np.stack([X, Y, Z], axis=1)
    me = C.mesh_from_data("board", rest, faces, uvs=rest[:, :2] * 0.5)
    for m in paper_pair("board", PAL["board"], rough=0.9, translucency=0.0, seed=3.0):
        me.materials.append(m)
    board = C.new_object("Board", me, coll)
    C.add_solidify(board, thickness=0.03)
    return ob, board
