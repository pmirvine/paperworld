"""Light rig: a raking spot on the hanging sheet, then a miniature-set rig whose
key travels from afternoon to dusk."""
import math

import bpy
from mathutils import Vector

from . import core as C


def kelvin(k):
    """Approximate blackbody colour (linear RGB) for k in Kelvin."""
    t = k / 100.0
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = 99.47 * math.log(t) - 161.1 if t <= 66 else 288.1 * (t - 60) ** -0.0755
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5 * math.log(t - 10) - 305.0)
    srgb = [min(max(v, 0), 255) / 255 for v in (r, g, b)]
    return tuple((v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in srgb)


def light(coll, name, kind, loc, target, energy, color=(1, 1, 1), size=0.5, spot=60, blend=0.5):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    ld.use_shadow = True
    if kind in ("SPOT", "POINT"):
        ld.shadow_soft_size = size
    if kind == "SPOT":
        ld.spot_size = math.radians(spot)
        ld.spot_blend = blend
    if kind == "AREA":
        ld.shape = "DISK"
        ld.size = size
    if kind == "SUN":
        ld.angle = math.radians(size)
    ob = bpy.data.objects.new(name, ld)
    coll.objects.link(ob)
    ob.location = loc
    aim(ob, loc, target)
    return ob


def aim(ob, loc, target):
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def world(scene):
    w = bpy.data.worlds.new("Void")
    scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.0025, 0.0023, 0.0026, 1)
    bg.inputs["Strength"].default_value = 1.0
    return w


def build(coll, scene):
    world(scene)
    rig = {}
    # Act 1: hanging sheet lit by one raking spot from high left.
    rig["hang"] = light(coll, "HangSpot", "SPOT", (-3.5, -2.2, 5.0), (0, 0.4, 2.0), 900,
                        kelvin(4300), size=0.35, spot=40, blend=0.6)
    C.animate_every_frame(rig["hang"].data, "energy",
                          lambda t: 900 * C.smooth(C.lin(t, 0.0, 1.6)) * (1 - C.smooth(C.lin(t, 8.0, 10.0))) + 0.0)
    # Set rig: warm key from front-right, cool rim from back-left, soft fill.
    rig["key"] = light(coll, "Key", "SPOT", (5.0, -5.5, 7.5), (0, 0, 0), 0, kelvin(4600),
                       size=0.9, spot=55, blend=0.7)
    C.animate_every_frame(rig["key"].data, "energy", lambda t: 2600 * C.smooth(C.lin(t, 6.5, 9.5)))
    rig["rim"] = light(coll, "Rim", "SPOT", (-4.5, 6.0, 4.5), (0, 0, 0.3), 0, kelvin(7500),
                       size=1.2, spot=60, blend=0.8)
    C.animate_every_frame(rig["rim"].data, "energy", lambda t: 900 * C.smooth(C.lin(t, 7.0, 10.0)))
    rig["fill"] = light(coll, "Fill", "AREA", (-2.0, -7.0, 3.0), (0, 0, 0), 0, kelvin(6500), size=5.0)
    C.animate_every_frame(rig["fill"].data, "energy", lambda t: 120 * C.smooth(C.lin(t, 0.0, 10.0)))
    return rig
