"""The village: a region of the top sheet rolls back like a carpet, uncovering flat
paper nets lying on the meadow that fold up into houses, a windmill and people."""
import math
import random

import bpy
import numpy as np
from mathutils import Vector

from . import core as C
from . import ground as G
from .layout import VILLAGE, relief, relief1
from .lighting import kelvin
from .materials import PAL, hexcol, paper, paper_pair

ROLL = (19.4, 21.5)


def net_mats(name, outer_hex, inner_hex="#efe6d4"):
    """[inner face, cut edge, outer face]: nets are printed on the outside."""
    inner = paper(name + "_in", hexcol(inner_hex), seed=2.0)
    edge = paper(name + "_edge", hexcol(outer_hex), edge=True, seed=2.0)
    outer = paper(name + "_out", hexcol(outer_hex), seed=2.0)
    return [inner, edge, outer]


def panel(name, coll, outline, mats, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), holes=(), seed=0):
    v2, tris = C.triangulate(outline, holes)
    verts = [(x, y, 0.0) for x, y in v2]
    rng = random.Random(seed)
    off = (rng.uniform(0, 50), rng.uniform(0, 50))
    me = C.mesh_from_data(name, verts, tris, uvs=[(x + off[0], y + off[1]) for x, y in v2])
    for m in mats:
        me.materials.append(m)
    ob = C.new_object(name, me, coll, location=loc)
    ob.rotation_euler = rot
    if parent:
        ob.parent = parent
    s = C.add_solidify(ob, thickness=C.T_PAPER * 0.8)
    if len(mats) > 2:
        s.material_offset = 2
    return ob


def floor_z(x, y):
    return relief1(x, y) + G.LAYER_Z


# ------------------------------------------------------------------ roll-back flap
def build_roll(coll):
    x0, x1, y0, y1 = VILLAGE
    origin, yaw = C.hinge_frame((x0, y1), (x1, y1), ((x0 + x1) / 2, y0))
    W, D = x1 - x0, y1 - y0
    us = np.linspace(-W / 2, W / 2, 24)
    vs = np.linspace(0, D, int(D / 0.006) + 1)
    U, V = np.meshgrid(us, vs)
    U, V = U.ravel(), V.ravel()
    c, s = math.cos(yaw), math.sin(yaw)
    WX, WY = origin[0] + U * c - V * s, origin[1] + U * s + V * c
    zb = relief1(origin[0], origin[1])
    Z = relief(WX, WY) - zb
    rest = np.stack([U, V, Z], axis=1)
    nu, nv = len(us), len(vs)
    faces = [(j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i)
             for j in range(nv - 1) for i in range(nu - 1)]
    me = C.mesh_from_data("roll", rest, faces, uvs=np.stack([WX, WY], axis=1))
    for m in paper_pair("sheet", PAL["sheet"]):
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    ob = C.new_object("VillageRoll", me, coll, location=(origin[0], origin[1], zb))
    ob.rotation_euler = (0, 0, yaw)
    C.add_solidify(ob)
    r_in, t_eff = 0.028, C.T_PAPER * 1.5

    def deform(t, rest):
        R = (D - 0.004) * C.smoother(C.lin(t, *ROLL)) ** 1.15
        P = rest.copy()
        if R <= 1e-4:
            return P.astype(np.float32)
        vc = D - R
        r_out = math.sqrt(r_in ** 2 + t_eff * R / math.pi)
        rolled = rest[:, 1] > vc
        ell = rest[rolled, 1] - vc
        order = np.argsort(ell)
        el_sorted = ell[order]
        r_s = np.sqrt(np.maximum(r_in ** 2, r_in ** 2 + t_eff * (R - el_sorted) / math.pi))
        dphi = np.diff(el_sorted, prepend=0.0) / r_s
        phi_s = np.cumsum(dphi)
        phi = np.empty_like(phi_s); phi[order] = phi_s
        r = np.empty_like(r_s); r[order] = r_s
        P[rolled, 1] = vc + r * np.sin(phi)
        P[rolled, 2] = r_out - r * np.cos(phi) + rest[rolled, 2] * 0.2
        # the leading edge curls up a little before the roll starts
        return P.astype(np.float32)

    C.bake_deform(ob, "village_roll", deform, ROLL[0] - 0.2, ROLL[1] + 0.2, rest)
    G.register_cut([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], None, "main")
    return ob


# ------------------------------------------------------------------ houses
HOUSES = [  # x, y, yaw(deg), w, d, h, gable, wall, roof, start
    (1.28, -1.56, 4, 0.15, 0.12, 0.10, 0.07, "cream", "terracotta", 21.1),
    (1.78, -1.62, -6, 0.13, 0.11, 0.085, 0.06, "rose", "slate", 21.5),
    (1.55, -1.12, 8, 0.17, 0.12, 0.09, 0.075, "ochre", "terracotta", 21.9),
    (2.08, -1.15, -3, 0.14, 0.12, 0.11, 0.07, "cream", "slate", 22.3),
    (2.55, -1.12, 6, 0.12, 0.10, 0.08, 0.06, "mustard", "terracotta", 22.7),
]


def build_house(coll, i, spec, lights_coll):
    x, y, yaw, w, d, h, g, wall_c, roof_c, t0 = spec
    root = C.empty(f"House{i}", coll, (x, y, floor_z(x, y)))
    root.rotation_euler = (0, 0, math.radians(yaw))
    wm = net_mats(f"wall_{wall_c}", PAL[wall_c])
    rm = net_mats(f"roof_{roof_c}", PAL[roof_c])
    panel(f"House{i}Floor", coll, [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)],
          wm, parent=root, seed=i)
    ls = math.hypot(d / 2, g) + 0.004
    beta = math.pi / 2 - math.atan2(g, d / 2)
    win = lambda cx, cy, ww=0.018, hh=0.024: [(cx - ww / 2, cy - hh / 2), (cx + ww / 2, cy - hh / 2),
                                             (cx + ww / 2, cy + hh / 2), (cx - ww / 2, cy + hh / 2)]
    walls = []
    for k, (wy, wyaw) in enumerate(((d / 2, 0.0), (-d / 2, math.pi))):
        dw, dh = 0.026, h * 0.55
        if k == 1:  # front wall with a door notch
            outline = [(-w / 2, 0), (-dw / 2, 0), (-dw / 2, dh), (dw / 2, dh), (dw / 2, 0), (w / 2, 0),
                       (w / 2, h), (-w / 2, h)]
            holes = [win(-w * 0.3, h * 0.55), win(w * 0.3, h * 0.55)]
        else:
            outline = [(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]
            holes = [win(-w * 0.22, h * 0.55), win(w * 0.22, h * 0.55)]
        loc = (-math.sin(wyaw) * 0 + 0, wy, 0)
        wall = panel(f"House{i}Wall{k}", coll, outline, wm, parent=root, loc=loc, rot=(0, 0, wyaw),
                     holes=holes, seed=i * 10 + k)
        roof = panel(f"House{i}Roof{k}", coll,
                     [(-w / 2 - 0.012, 0), (w / 2 + 0.012, 0), (w / 2 + 0.012, ls), (-w / 2 - 0.012, ls)],
                     rm, parent=wall, loc=(0, h, 0.0), seed=i * 10 + k + 5)
        tw = t0 + 0.18
        C.animate(wall, "rotation_euler", lambda t, tw=tw: C.spring((t - tw) / 0.55, 6, 10) * math.pi / 2,
                  tw - 0.05, tw + 0.9, index=0, jitter=math.radians(0.2), seed=i * 7 + k)
        tr = t0 + 0.62
        C.animate(roof, "rotation_euler", lambda t, tr=tr, b=beta: C.spring((t - tr) / 0.5, 6, 10) * b,
                  tr - 0.05, tr + 0.8, index=0)
        walls.append(wall)
    for k, (wx, wyaw) in enumerate(((w / 2, -math.pi / 2), (-w / 2, math.pi / 2))):
        outline = [(-d / 2, 0), (d / 2, 0), (d / 2, h), (0, h + g), (-d / 2, h)]
        wall = panel(f"House{i}Side{k}", coll, outline, wm, parent=root, loc=(wx, 0, 0), rot=(0, 0, wyaw),
                     holes=[win(0, h * 0.5)], seed=i * 10 + k + 2)
        C.animate(wall, "rotation_euler", lambda t, t0=t0: C.spring((t - t0) / 0.55, 6, 10) * math.pi / 2,
                  t0 - 0.05, t0 + 0.9, index=0, jitter=math.radians(0.2), seed=i * 7 + k + 3)
    # warm lamp inside: windows and translucent walls glow at dusk
    ld = bpy.data.lights.new(f"House{i}Lamp", "POINT")
    ld.color = kelvin(2400)
    ld.shadow_soft_size = 0.01
    ld.energy = 0
    lamp = bpy.data.objects.new(f"House{i}Lamp", ld)
    lights_coll.objects.link(lamp)
    lamp.parent = root
    lamp.location = (0, 0, h * 0.45)
    t_on = 33.0 + i * 0.45
    C.animate(ld, "energy", lambda t, t_on=t_on: 4.5 * C.smooth(C.lin(t, t_on, t_on + 0.12))
              * (1 + 0.05 * math.sin(t * 23)), t_on - 0.1, C.DURATION)
    return root


# ------------------------------------------------------------------ windmill
WINDMILL = (2.42, -1.6, 22.6)


def build_windmill(coll):
    x, y, t0 = WINDMILL
    z = floor_z(x, y)
    root = C.empty("Windmill", coll, (x, y, z))
    root.rotation_euler = (0, 0, math.radians(-20))
    H, r0, r1 = 0.26, 0.055, 0.036
    n = 6
    verts, faces = [], []
    for k in range(n):
        a = 2 * math.pi * k / n
        verts.append((r0 * math.cos(a), 0.0, r0 * math.sin(a) + r0))
    for k in range(n):
        a = 2 * math.pi * k / n
        verts.append((r1 * math.cos(a), H, r1 * math.sin(a) + r0))
    for k in range(n):
        faces.append((k, (k + 1) % n, n + (k + 1) % n, n + k))
    # conical cap
    verts.append((0.0, H + 0.065, r0))
    for k in range(n):
        faces.append((n + k, n + (k + 1) % n, 2 * n))
    # the tower lies collapsed on its side under the roll; the shape key inflates it
    collapsed = [(vx, vy, (vz - r0) * 0.06 + 0.004) for vx, vy, vz in verts]
    uvs = [(vx * 3 + vz * 3, vy * 3) for vx, vy, vz in verts]
    me = C.mesh_from_data("windmill", collapsed, faces, uvs=uvs)
    mats = net_mats("wall_cream", PAL["cream"])
    for m in mats[:2]:
        me.materials.append(m)
    cap_m = net_mats("roof_terracotta", PAL["terracotta"])
    me.materials.append(cap_m[2])
    for f in me.polygons[n:]:
        f.material_index = 2
    tower = C.new_object("WindmillTower", me, coll)
    tower.parent = root
    C.add_solidify(tower, thickness=C.T_PAPER * 0.8, offset=1.0)
    tower.shape_key_add(name="Basis")
    k = tower.shape_key_add(name="fold")
    for i, v in enumerate(verts):
        k.data[i].co = v
    C.animate(tower.data.shape_keys, 'key_blocks["fold"].value',
              lambda t: C.spring((t - t0) / 0.6, 6, 9), t0 - 0.05, t0 + 1.0)
    C.animate(tower, "rotation_euler", lambda t: C.spring((t - t0 - 0.35) / 0.7, 5.5, 9) * math.pi / 2,
              t0 + 0.3, t0 + 1.4, index=0, jitter=math.radians(0.15), seed=5)
    # sails: hub sits at the top front of the tower (tower local: +Y up the axis, -Z is front once stood)
    hub = C.empty("WindmillHub", coll, (0, H * 0.86, r0 + r1 + 0.006))
    hub.parent = tower
    blade = [(-0.011, 0.012), (0.011, 0.012), (0.015, 0.16), (-0.015, 0.16)]
    holes = [[(-0.008, 0.03 + j * 0.032), (0.008, 0.03 + j * 0.032), (0.009, 0.052 + j * 0.032),
              (-0.009, 0.052 + j * 0.032)] for j in range(4)]
    sm = net_mats("sail", PAL["cream"], inner_hex=PAL["cream"])
    for b in range(4):
        arm = C.empty(f"WindmillArm{b}", coll)
        arm.parent = hub
        arm.rotation_euler = (0, 0, b * math.pi / 2)
        sail = panel(f"WindmillSail{b}", coll, blade, sm, parent=arm, holes=holes, seed=40 + b)
        # each sail swings open from lying against the tower
        ts = t0 + 1.2 + b * 0.12
        C.animate(sail, "rotation_euler", lambda t, ts=ts: math.pi / 2 * (1 - C.spring((t - ts) / 0.5, 6, 10)),
                  ts - 0.1, ts + 0.9, index=0)
        C.visible_between(sail, ts - 0.1)
    hub.rotation_mode = "XZY"
    C.animate(hub, "rotation_euler",
              lambda t: -max(0.0, t - (t0 + 2.0)) ** 1.3 * 1.6, t0 + 1.9, C.DURATION, index=2)
    return root


# ------------------------------------------------------------------ people
def person_outline(h, rng):
    """Side-profile paper doll: head, body, arm; facing +X."""
    hr = h * 0.13
    body = [(-0.2 * h, 0.36 * h), (0.16 * h, 0.36 * h), (0.13 * h, 0.72 * h), (0.06 * h, 0.76 * h),
            (-0.07 * h, 0.76 * h), (-0.14 * h, 0.7 * h)]
    head = [(0.0 + hr * math.cos(a), 0.76 * h + hr * 0.9 + hr * math.sin(a))
            for a in np.linspace(-math.pi / 2, 3 * math.pi / 2, 14)]
    # merge head onto the shoulders (outline: body then head arc)
    pts = body[:3] + [(0.05 * h, 0.76 * h)] + head[1:-1] + [(-0.05 * h, 0.76 * h)] + body[5:]
    return pts


PEOPLE = [("ink", 0.085, 0.0, 0.26), ("terracotta", 0.075, 0.3, 0.14), ("mustard", 0.055, 0.6, 0.03)]


def build_people(coll, path_fn, path_len):
    """path_fn(s) -> (Vector position, heading); people stand up in the village then walk."""
    out = []
    for i, (col, h, delay, s0) in enumerate(PEOPLE):
        rng = random.Random(70 + i)
        m = net_mats(f"person_{col}", PAL[col], inner_hex=PAL["sheet"])
        root = C.empty(f"Person{i}", coll)
        body = panel(f"Person{i}Body", coll, person_outline(h, rng), m, parent=root, seed=80 + i)
        legs = []
        for k in range(2):
            leg = panel(f"Person{i}Leg{k}", coll,
                        [(-0.022 * h / 0.08, 0), (0.022 * h / 0.08, 0), (0.018 * h / 0.08, -0.36 * h),
                         (-0.018 * h / 0.08, -0.36 * h)],
                        m, parent=body, loc=(0, 0.36 * h, 0.002 * (k * 2 - 1)), seed=90 + i * 2 + k)
            legs.append(leg)
        t_stand = 25.2 + i * 0.25
        t_walk = 26.0 + delay
        speed = 0.1 + 0.008 * i

        def pos(t, s0=s0, t_walk=t_walk, speed=speed):
            s = s0 + max(0.0, (t - t_walk)) * speed
            return path_fn(min(s, path_len))

        def loc_fn(t, pos=pos, h=h):
            p, hd = pos(t)
            walking = 1.0 if t > t_walk else 0.0
            bob = walking * abs(math.sin((t - t_walk) * math.pi * 2.4)) * 0.05 * h
            return (p.x, p.y, p.z + bob)

        def rot_fn(t, pos=pos):
            p, hd = pos(t)
            return (0.0, 0.0, hd)

        C.animate(root, "location", loc_fn, 0.0, C.DURATION)
        C.animate(root, "rotation_euler", rot_fn, 0.0, C.DURATION)
        # body stands from flat (lying on the meadow) to upright
        C.animate(body, "rotation_euler", lambda t, ts=t_stand: (C.spring((t - ts) / 0.5, 6, 10) * math.pi / 2,
                                                                  0, 0), t_stand - 0.05, t_stand + 0.8)
        for k, leg in enumerate(legs):
            C.animate(leg, "rotation_euler",
                      lambda t, k=k, tw=t_walk: (0, 0, (0.45 * math.sin((t - tw) * math.pi * 2.4 + k * math.pi))
                                                 if t > tw else 0.0), 0.0, C.DURATION)
        p0, hd0 = pos(0.0)
        c, sn = math.cos(hd0), math.sin(hd0)
        outline = person_outline(h, rng)
        lw = 0.025 * h / 0.08
        legs_pts = [(-lw, 0.36 * h), (-lw, 0.0), (lw, 0.0), (lw, 0.36 * h)]
        G.register_cut([(p0.x + x * c - y * sn, p0.y + x * sn + y * c) for x, y in outline[:1] + legs_pts + outline[1:]],
                       (p0.x, p0.y, 0.06), "people")
        out.append(root)
    return out
