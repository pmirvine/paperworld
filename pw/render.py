"""Render settings, compositing and frame output."""
import os
import time

import bpy

from . import core as C


def setup(scene, res, samples):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.fps = C.FPS
    scene.frame_start, scene.frame_end = 1, C.FRAMES
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "16" if res[0] >= 3840 else "8"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15
    e = scene.eevee
    e.taa_render_samples = samples
    e.use_raytracing = True
    e.ray_tracing_method = "SCREEN"
    e.ray_tracing_options.resolution_scale = "1" if res[0] >= 1920 else "2"
    e.ray_tracing_options.use_denoise = True
    e.use_shadows = True
    e.shadow_ray_count = 3
    e.shadow_step_count = 12
    e.shadow_resolution_scale = 1.0
    e.use_fast_gi = True
    e.fast_gi_method = "GLOBAL_ILLUMINATION"
    e.gi_diffuse_bounces = 3
    vs = scene.view_settings
    vs.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Punchy"):
        try:
            vs.look = look
            break
        except TypeError:
            continue
    vs.exposure = 0.0


def frames(scene, frame_list, out):
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    for i, f in enumerate(frame_list):
        scene.frame_set(f)
        scene.render.filepath = os.path.join(out, f"f{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        el = time.time() - t0
        print(f"[render] frame {f} ({i + 1}/{len(frame_list)}) {el / (i + 1):.2f}s/frame", flush=True)


def compositor(scene):
    """Gentle bloom on anything brighter than paper can be (lanterns, windows, moon)."""
    ng = bpy.data.node_groups.new("Comp", "CompositorNodeTree")
    scene.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    gl = ng.nodes.new("CompositorNodeGlare")
    out = ng.nodes.new("NodeGroupOutput")
    for name, val in (("Type", "Bloom"), ("Quality", "High"), ("Threshold", 1.2), ("Smoothness", 0.4),
                      ("Strength", 0.55), ("Size", 0.75), ("Saturation", 1.0)):
        try:
            gl.inputs[name].default_value = val
        except Exception as e:  # menu values differ across versions
            print("[comp] glare", name, e)
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ng.links.new(gl.outputs["Image"], out.inputs[0])
