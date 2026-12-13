"""Small lives in the world: a folded boat, a flock cut from the sheet, ripples,
lanterns lowered on threads, and a paper sun, moon and stars for the dusk."""
import math
import random

import bpy
import numpy as np
from mathutils import Euler, Vector

from . import core as C
from . import ground as G
from .layout import RIVER, Polyline, catmull, relief1, river_half_width
from .lighting import kelvin
from .materials import PAL, hexcol, paper, paper_pair
from .village import net_mats, panel


def water_z(x, y, s=None):
    return relief1(x, y) + G.LAYER_Z - 0.006


# ------------------------------------------------------------------ boat
BOAT_S = [(19.3, 0.42), (30.2, 0.615), (36.0, 0.78), (45.0, 0.88)]   # (time, fraction of river)


def boat_s(t):
    ts = [a for a, _ in BOAT_S]
    ss = [b for _, b in BOAT_S]
    # smooth monotone time->distance
    return RIVER.length * float(np.interp(t, ts, ss))


def build_boat(coll, t_fold=18.7):
    root = C.empty("Boat", coll)
    hull_m = net_mats("boat_hull", PAL["cream"], inner_hex=PAL["cream"])
    sail_m = net_mats("boat_sail", PAL["sail"], inner_hex=PAL["sail"])
    side = [(-0.045, 0), (0.045, 0), (0.075, 0.034), (-0.075, 0.034)]
    sides = []
    for k, yaw in enumerate((0.0, math.pi)):
        p = panel(f"BoatSide{k}", coll, side, hull_m, parent=root, rot=(0, 0, yaw), seed=300 + k)
        tk = t_fold + 0.1 * k
        C.animate(p, "rotation_euler", lambda t, tk=tk: math.radians(64) * C.spring((t - tk) / 0.6, 6, 10),
                  tk - 0.05, tk + 1.0, index=0, jitter=math.radians(0.3), seed=k)
        sides.append(p)
    sail = panel("BoatSail", coll, [(-0.032, 0), (0.036, 0), (0.004, 0.068)], sail_m, parent=root,
                 loc=(0, 0, 0.001), seed=310)
    ts = t_fold + 0.45
    C.animate(sail, "rotation_euler", lambda t: (math.pi / 2) * C.spring((t - ts) / 0.6, 6, 10),
              ts - 0.05, ts + 1.0, index=0)

    def loc(t):
        p, d = RIVER.at(boat_s(t))
        n = Vector((-d.y, d.x, 0))
        p = p + n * 0.02 * math.sin(t * 0.5)
        return (p.x, p.y, water_z(p.x, p.y) + 0.002 + 0.002 * math.sin(t * 5.0))

    def rot(t):
        s = boat_s(t)
        _, d = RIVER.at(s + 0.08)
        return (0.05 * math.sin(t * 3.1), 0.03 * math.sin(t * 2.3 + 1), math.atan2(d.y, d.x))

    C.animate(root, "location", loc, 0.0, C.DURATION)
    C.animate(root, "rotation_euler", rot, 0.0, C.DURATION)
    for ob in sides + [sail]:
        C.visible_between(ob, 9.6)
    return root


# ------------------------------------------------------------------ ripples
def build_ripples(coll, flap_open_time, n=34, seed=11):
    rng = random.Random(seed)
    m = paper_pair("ripple", "#8db4cf", seed=5.0)
    out = []
    for i in range(n):
        s = rng.uniform(0.05, 0.97) * RIVER.length
        p, d = RIVER.at(s)
        hw = river_half_width(s)
        nrm = Vector((-d.y, d.x, 0))
        p = p + nrm * rng.uniform(-0.55, 0.55) * hw
        L = rng.uniform(0.04, 0.09)
        a = np.linspace(0, math.pi, 9)
        outer = [(L / 2 * math.cos(x), 0.012 * math.sin(x)) for x in a]
        inner = [(L / 2 * 0.85 * math.cos(x), 0.005 * math.sin(x)) for x in a[::-1]]
        ob = panel(f"Ripple{i}", coll, outer + inner[1:-1], m, seed=400 + i)
        ob.location = (p.x, p.y, water_z(p.x, p.y) + 0.0004)
        yaw = math.atan2(d.y, d.x)
        ph = rng.uniform(0, 6.28)
        C.animate(ob, "rotation_euler", lambda t, ph=ph, yaw=yaw: (0.25 * max(0, math.sin(t * 2.2 + ph)), 0, yaw),
                  0.0, C.DURATION, step=4)
        C.visible_between(ob, flap_open_time(s) + 0.5)
        out.append(ob)
    return out


# ------------------------------------------------------------------ birds
BIRD_OUTLINE = [(0.05, 0), (0.02, 0.008), (-0.01, 0.075), (-0.02, 0.008), (-0.046, 0.013), (-0.038, 0),
                (-0.046, -0.013), (-0.02, -0.008), (-0.01, -0.075), (0.02, -0.008)]


def build_birds(coll, home=(0.48, -1.62), n=7, t0=25.6, seed=21):
    rng = random.Random(seed)
    m = paper_pair("sheet", PAL["sheet"])
    out = []
    spots = []
    tries = 0
    while len(spots) < n and tries < 2000:
        tries += 1
        x, y = home[0] + rng.uniform(-0.3, 0.3), home[1] + rng.uniform(-0.2, 0.2)
        if G.free(x, y, 0.085):
            spots.append((x, y))
            G.OCCUPIED.append((x, y, 0.08))
    for i, (x, y) in enumerate(spots):
        yaw = math.radians(150 + rng.uniform(-25, 25))
        c, s = math.cos(yaw), math.sin(yaw)
        world = [(x + px * c - py * s, y + px * s + py * c) for px, py in BIRD_OUTLINE]
        G.register_cut(world, None, "main")
        z0 = relief1(x, y)
        body_pts = [(0.05, 0), (0.02, 0.008), (-0.02, 0.008), (-0.046, 0.013), (-0.038, 0), (-0.046, -0.013),
                    (-0.02, -0.008), (0.02, -0.008)]
        root = C.empty(f"Bird{i}", coll)
        body = panel(f"Bird{i}Body", coll, body_pts, m, parent=root, seed=500 + i)
        wings = []
        for k, (wy, wyaw) in enumerate(((0.008, 0.0), (-0.008, math.pi))):
            shape = [(-0.02, 0), (0.02, 0), (-0.01, 0.067)] if k == 0 else [(-0.02, 0), (0.02, 0), (0.01, 0.067)]
            w = panel(f"Bird{i}Wing{k}", coll, shape, m, parent=body, loc=(0, wy, 0), rot=(0, 0, wyaw),
                      seed=510 + i * 2 + k)
            wings.append(w)
        tl = t0 + i * 0.22 + rng.uniform(0, 0.15)
        # flight path: lift, swing over the river toward camera-left, climb into the dark
        p0 = Vector((x, y, z0))
        ox, oy, oz = rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), rng.uniform(-0.05, 0.08)
        ctrl = [p0, p0 + Vector((-0.05, 0.03, 0.12)), Vector((0.05 + ox, -1.15 + oy, 0.42 + oz)),
                Vector((-0.6 + ox, -1.45 + oy, 0.55 + oz)), Vector((-1.6 + ox, -0.9 + oy, 0.9 + oz)),
                Vector((-3.4 + ox, 0.4 + oy, 1.9 + oz))]
        pts = catmull([(v.x, v.y) for v in ctrl], 30)
        zs = np.interp(np.linspace(0, 1, len(pts)), np.linspace(0, 1, len(ctrl)), [v.z for v in ctrl])
        path3 = [Vector((p.x, p.y, z)) for p, z in zip(pts, zs)]
        cum = np.concatenate([[0], np.cumsum([(b - a).length for a, b in zip(path3, path3[1:])])])
        dur = 6.5

        def at(t, tl=tl, path3=path3, cum=cum, dur=dur):
            u = C.clamp01((t - tl) / dur)
            u = u * u * (3 - 2 * u) * 0.35 + u * 0.65
            sd = u * cum[-1]
            j = min(len(path3) - 2, int(np.searchsorted(cum, sd) - 1) if sd > 0 else 0)
            j = max(j, 0)
            f = (sd - cum[j]) / max(1e-9, cum[j + 1] - cum[j])
            p = path3[j].lerp(path3[j + 1], f)
            d = (path3[j + 1] - path3[j]).normalized()
            return p, d

        def loc(t, at=at, tl=tl):
            p, d = at(t)
            return tuple(p)

        def rot(t, at=at, tl=tl, yaw=yaw):
            if t < tl:
                return (0, 0, yaw)
            p, d = at(t)
            hd = math.atan2(d.y, d.x)
            k = C.smooth(C.lin(t, tl, tl + 0.5))
            hd = yaw + (((hd - yaw + math.pi) % (2 * math.pi)) - math.pi) * k
            climb = math.asin(max(-1, min(1, d.z)))
            return (0.25 * math.sin((t - tl) * 1.7), -climb * k, hd)

        C.animate(root, "location", loc, 0.0, C.DURATION)
        C.animate(root, "rotation_euler", rot, 0.0, C.DURATION)
        for w in wings:
            C.animate(w, "rotation_euler",
                      lambda t, tl=tl, ph=rng.uniform(0, 1): (
                          (0.25 + 0.75 * math.sin((t - tl) * 2 * math.pi * 3.2 + ph)) * C.smooth(C.lin(t, tl - 0.3, tl))
                          if t > tl - 0.3 else 0.0), 0.0, C.DURATION, index=0)
        for ob in [body] + wings:
            C.visible_between(ob, 9.6, tl + dur)
        out.append(root)
    return out


# ------------------------------------------------------------------ lanterns
LANTERNS = [  # x, y, hang height above ground, time
    (-0.45, -0.95, 0.30, 32.4), (0.15, -0.98, 0.26, 32.7), (0.7, -1.02, 0.28, 33.0),
    (1.3, -1.32, 0.33, 33.3), (1.85, -1.38, 0.36, 33.55), (2.32, -1.35, 0.31, 33.8),
    (1.7, -0.86, 0.3, 34.0), (2.55, -0.82, 0.27, 34.2), (-1.05, -0.75, 0.28, 34.4),
]


def lantern_mesh(name, r=0.016, h=0.03, sides=14, pleats=6):
    verts, faces, uvs = [], [], []
    rings = pleats * 2 + 1
    for j in range(rings):
        z = -h / 2 + h * j / (rings - 1)
        rr = r * (0.82 if j % 2 else 1.0) * (0.75 + 0.25 * math.sin(math.pi * j / (rings - 1)))
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append((rr * math.cos(a), rr * math.sin(a), z))
            uvs.append((k / sides * 0.3, z * 3))
    for j in range(rings - 1):
        for k in range(sides):
            a = j * sides + k
            b = j * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    return C.mesh_from_data(name, verts, faces, uvs=uvs)


def build_lanterns(coll, lights_coll):
    glow_col = kelvin(2000)
    m = paper("lantern", hexcol(PAL["lantern"]), translucency=0.5, emission_prop="glow",
              emission_color=(1.0, 0.55, 0.22, 1))
    thread = bpy.data.materials.new("thread")
    thread.diffuse_color = (0.02, 0.02, 0.02, 1)
    out = []
    for i, (x, y, hz, t0) in enumerate(LANTERNS):
        z = relief1(x, y) + hz
        me = lantern_mesh(f"lantern{i}")
        me.materials.append(m)
        for p in me.polygons:
            p.use_smooth = True
        ob = C.new_object(f"Lantern{i}", me, coll)
        ob["glow"] = 0.0
        ld = bpy.data.lights.new(f"LanternLight{i}", "POINT")
        ld.color = glow_col
        ld.shadow_soft_size = 0.012
        ld.energy = 0
        lo = bpy.data.objects.new(f"LanternLight{i}", ld)
        lights_coll.objects.link(lo)
        lo.parent = ob
        # thread to the dark
        cm = bpy.data.meshes.new(f"thread{i}")
        cv = [(0.0007 * math.cos(a), 0.0007 * math.sin(a), zz) for zz in (0.015, 4.0)
              for a in np.linspace(0, 2 * math.pi, 6, endpoint=False)]
        cf = [(k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k) for k in range(6)]
        cm.from_pydata(cv, [], cf)
        cm.materials.append(thread)
        th = C.new_object(f"Thread{i}", cm, coll)
        th.parent = ob
        ph = i * 1.7
        dur = 1.8

        def loc(t, x=x, y=y, z=z, t0=t0, ph=ph, dur=dur):
            k = C.ease_out(C.lin(t, t0, t0 + dur), 3)
            zz = z + 3.2 * (1 - k)
            sway = 0.012 * math.sin(t * 1.3 + ph) * (0.4 + 0.6 * k)
            return (x + sway, y + 0.6 * sway, zz)

        def rot(t, ph=ph, t0=t0):
            return (0.12 * math.sin(t * 1.3 + ph) * 0.3, 0.06 * math.sin(t * 1.1 + ph), t * 0.15 + ph)

        C.animate(ob, "location", loc, t0 - 0.1, C.DURATION)
        C.animate(ob, "rotation_euler", rot, t0 - 0.1, C.DURATION)
        on = t0 + dur * 0.6
        C.animate(ob, '["glow"]', lambda t, on=on: C.smooth(C.lin(t, on, on + 0.25)) *
                  (0.85 + 0.15 * math.sin(t * 17 + on)), on - 0.1, C.DURATION)
        C.animate(ld, "energy", lambda t, on=on: 3.0 * C.smooth(C.lin(t, on, on + 0.25)) *
                  (0.85 + 0.15 * math.sin(t * 17 + on)), on - 0.1, C.DURATION)
        C.visible_between(ob, t0 - 0.2)
        C.visible_between(th, t0 - 0.2)
        out.append(ob)
    return out


# ------------------------------------------------------------------ sky: sun, moon, stars
def hanging(coll, name, outline, mats, path_fn, t0, t1, holes=(), glow=0.0, seed=0):
    ob = panel(name, coll, outline, mats, holes=holes, seed=seed)
    thread = bpy.data.materials.get("thread")
    cm = bpy.data.meshes.new(name + "_thread")
    top = max(p[1] for p in outline)
    cv = [(0.0009 * math.cos(a), top, 0.0009 * math.sin(a) + zz) for zz in (0.0,)
          for a in np.linspace(0, 2 * math.pi, 6, endpoint=False)]
    cv = [(0.0009 * math.cos(a), top + yy, 0.0009 * math.sin(a))
          for yy in (0.0, 6.0) for a in np.linspace(0, 2 * math.pi, 6, endpoint=False)]
    cf = [(k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k) for k in range(6)]
    cm.from_pydata(cv, [], cf)
    if thread:
        cm.materials.append(thread)
    th = C.new_object(name + "Thread", cm, coll)
    th.parent = ob
    C.animate(ob, "location", lambda t: path_fn(t)[:3], t0, t1)
    C.animate(ob, "rotation_euler", lambda t: (math.pi / 2, 0, path_fn(t)[3]), t0, t1)
    C.visible_between(ob, t0)
    C.visible_between(th, t0)
    return ob


def build_sky(coll):
    sun_m = net_mats("sun", PAL["mustard"], inner_hex=PAL["mustard"])
    moon_m = [paper("moon", hexcol(PAL["moon"]), translucency=0.4, emission_prop="glow",
                    emission_color=(0.6, 0.7, 0.9, 1))] * 2
    circ = lambda r, n=48, cx=0, cy=0: [(cx + r * math.cos(a), cy + r * math.sin(a))
                                        for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    # sun: a disc with a ring of cut rays, sinking behind the mountains
    rays = []
    for k in range(24):
        a0 = 2 * math.pi * k / 24
        r_in, r_out = 0.25, 0.34 if k % 2 else 0.30
        rays += [(r_in * math.cos(a0 - 0.1), r_in * math.sin(a0 - 0.1) + 0.0),
                 (r_out * math.cos(a0), r_out * math.sin(a0)),
                 (r_in * math.cos(a0 + 0.1), r_in * math.sin(a0 + 0.1))]
    sun_outline = [(x, y + 0.34) for x, y in rays]

    def sun_path(t):
        k = C.smoother(C.lin(t, 29.0, 37.5))
        return (-1.25, 2.75, 2.5 - 2.75 * k, 0.1 * math.sin(t * 0.4))

    sun = hanging(coll, "Sun", sun_outline, sun_m, sun_path, 9.8, C.DURATION, seed=600)
    sun["glow"] = 0.0
    # moon crescent: circle A minus circle B
    cA, RA, cB, RB = (0.0, 0.17), 0.17, (0.085, 0.2), 0.15
    A = [(cA[0] + RA * math.cos(a), cA[1] + RA * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 64, endpoint=False)]
    B = [(cB[0] + RB * math.cos(a), cB[1] + RB * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 64, endpoint=False)]
    a_keep = [p for p in A if math.dist(p, cB) > RB]
    b_keep = [p for p in B if math.dist(p, cA) < RA]
    moon_outline = a_keep + b_keep[::-1]

    def moon_path(t):
        k = C.ease_out(C.lin(t, 33.2, 37.5), 3)
        return (2.0, 2.55, 5.2 - 3.3 * k, 0.15 * math.sin(t * 0.5))

    moon = hanging(coll, "Moon", moon_outline, moon_m, moon_path, 33.0, C.DURATION, seed=610)
    moon["glow"] = 0.0
    C.animate(moon, '["glow"]', lambda t: 0.12 * C.smooth(C.lin(t, 35.0, 38.0)), 34.8, 38.2)
    # stars
    rng = random.Random(9)
    star_m = [paper("star", hexcol("#f6e7b8"), translucency=0.4, emission_prop="glow",
                    emission_color=(1.0, 0.85, 0.5, 1))] * 2
    stars = []
    for i in range(18):
        r = rng.uniform(0.035, 0.06)
        pts = []
        for k in range(10):
            a = math.pi / 2 + k * math.pi / 5
            rr = r if k % 2 == 0 else r * 0.45
            pts.append((rr * math.cos(a), rr * math.sin(a) + r))
        x, y, z = rng.uniform(-2.8, 2.8), rng.uniform(1.9, 3.0), rng.uniform(1.3, 2.9)
        t0 = 35.2 + rng.uniform(0, 3.0)
        ph = rng.uniform(0, 6)

        def path(t, x=x, y=y, z=z, t0=t0, ph=ph):
            k = C.ease_out(C.lin(t, t0, t0 + 1.6), 3)
            return (x, y, z + 4.0 * (1 - k), 0.4 * math.sin(t * 0.9 + ph))

        st = hanging(coll, f"Star{i}", pts, star_m, path, t0 - 0.1, C.DURATION, seed=620 + i)
        st["glow"] = 0.0
        C.animate(st, '["glow"]', lambda t, t0=t0: 0.25 * C.smooth(C.lin(t, t0 + 1.0, t0 + 2.0)),
                  t0, t0 + 2.2)
        stars.append(st)
    return sun, moon, stars
