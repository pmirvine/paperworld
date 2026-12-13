"""Light rig: a raking spot on the hanging sheet, then a miniature-set rig whose
sun-key travels from afternoon to sunset and hands over to a cool moon-key."""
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
    ob = bpy.data.objects.new(name, ld)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = aim(ob, loc, target)
    return ob


def aim(ob, loc, target):
    d = Vector(target) - Vector(loc)
    return d.to_track_quat("-Z", "Y").to_euler()


def _aimed(ob, loc, target):
    ob.location = loc
    ob.rotation_euler = aim(ob, loc, target)


def world(scene):
    w = bpy.data.worlds.new("Void")
    scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.0022, 0.0022, 0.0028, 1)
    bg.inputs["Strength"].default_value = 1.0
    return w


def kmix(k0, k1, s):
    a, b = kelvin(k0), kelvin(k1)
    return tuple(x + (y - x) * s for x, y in zip(a, b))


def build(coll, scene):
    world(scene)
    S = C.smooth
    L = C.lin
    rig = {}
    # Act 1: hanging sheet lit by one raking spot from high left.
    # raking almost along the hanging sheet so every fibre and ripple catches light
    hang = light(coll, "HangSpot", "SPOT", (-5.4, 1.2, 3.6), (0.4, 0.2, 2.0), 0, kelvin(4400),
                 size=0.3, spot=70, blend=0.85)
    C.animate_every_frame(hang.data, "energy",
                          lambda t: 4200 * S(L(t, 0.0, 1.6)) * (1 - S(L(t, 7.5, 10.0))))
    front = light(coll, "HangFront", "AREA", (-3.0, -6.0, 4.0), (0, 0.4, 2.0), 0, kelvin(6000), size=2.0)
    C.animate_every_frame(front.data, "energy",
                          lambda t: 260 * S(L(t, 0.3, 2.2)) * (1 - S(L(t, 7.0, 9.5))))
    # sun-key: warm from the front right, lowering and reddening toward sunset
    key = light(coll, "SunKey", "SPOT", (5.0, -5.5, 7.5), (0, 0, 0), 0, kelvin(5200),
                size=0.7, spot=62, blend=0.65)

    def key_pos(t):
        k = S(L(t, 27.0, 37.5))
        return C.mix((5.0, -5.5, 7.5), (6.5, -1.0, 1.6), k)

    C.animate_every_frame(key, "location", key_pos)
    C.animate_every_frame(key, "rotation_euler", lambda t: tuple(aim(key, key_pos(t), (0, 0, 0))))
    C.animate_every_frame(key.data, "energy",
                          lambda t: 3400 * S(L(t, 6.0, 9.5)) * (1 - 0.55 * S(L(t, 31.0, 37.0)))
                          * (1 - S(L(t, 36.0, 39.0))))
    C.animate_every_frame(key.data, "color",
                          lambda t: kmix(5200, 2300, S(L(t, 28.0, 37.0))))
    # cool rim from back left
    rim = light(coll, "Rim", "SPOT", (-4.5, 6.0, 4.5), (0, 0, 0.3), 0, kelvin(8000),
                size=1.2, spot=60, blend=0.8)
    C.animate_every_frame(rim.data, "energy",
                          lambda t: 1000 * S(L(t, 7.0, 10.0)) * (1 - 0.6 * S(L(t, 30.0, 36.0))))
    # sunset glow behind the mountains (shines through the paper)
    glow = light(coll, "SunsetGlow", "AREA", (-1.0, 3.4, 0.5), (0, 0.5, 0.5), 0, kelvin(1900), size=3.0)
    C.animate_every_frame(glow.data, "energy",
                          lambda t: 900 * S(L(t, 30.0, 34.5)) * (1 - S(L(t, 37.0, 40.0))))
    # moon-key: cool, high and from behind right
    moon = light(coll, "MoonKey", "SPOT", (3.0, 5.0, 6.5), (0, -0.5, 0), 0, kelvin(8500),
                 size=0.8, spot=70, blend=0.8)
    C.animate_every_frame(moon.data, "energy", lambda t: 1100 * S(L(t, 35.0, 39.0)))
    # soft fill from the camera side
    fill = light(coll, "Fill", "AREA", (-2.0, -7.0, 3.0), (0, 0, 0), 0, kelvin(6500), size=5.0)
    C.animate_every_frame(fill.data, "energy",
                          lambda t: 160 * S(L(t, 0.0, 10.0)) * (1 - 0.35 * S(L(t, 33.0, 38.0))))
    C.animate_every_frame(fill.data, "color", lambda t: kmix(6500, 12000, S(L(t, 31.0, 38.0))))
    # fade to black at the very end
    # fade to black at the end, plus the faint frame-to-frame exposure flicker of
    # real stop-motion (changes once per pose, never between)
    def exposure(t):
        pose = C.F(C.posed_time(t))
        flick = 0.018 * (((pose * 2654435761) % 1000) / 500.0 - 1.0)
        return -9.0 * C.ease_in(L(t, 43.3, 45.0), 2) + flick
    C.animate_every_frame(scene, "view_settings.exposure", exposure, interp="CONSTANT")
    rig.update(hang=hang, key=key, rim=rim, glow=glow, moon=moon, fill=fill)
    return rig
