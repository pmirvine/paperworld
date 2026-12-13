"""Procedural paper materials: fibre bump, pulp mottling, sheen and translucency."""
import bpy

_cache = {}


def _srgb(c):
    def f(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return tuple(f(v) for v in c[:3]) + (1.0,)


def hexcol(h):
    h = h.lstrip("#")
    return _srgb(tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)))


class NB:
    """Tiny node-tree builder."""

    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.x = 0

    def n(self, kind, ins=None, **inputs):
        node = self.nt.nodes.new(kind)
        node.location = (self.x, 0)
        self.x += 200
        items = [(k, v) for k, v in inputs.items() if k.startswith("_")]
        for k, v in items:
            setattr(node, k[1:], v)
        rest = [(k, v) for k, v in inputs.items() if not k.startswith("_")] + list((ins or {}).items())
        for k, v in rest:
            if isinstance(v, bpy.types.NodeSocket):
                self.nt.links.new(v, node.inputs[k])
            else:
                node.inputs[k].default_value = v
        return node

    def link(self, a, b):
        self.nt.links.new(a, b)


def paper(name, color, rough=0.82, translucency=0.22, fibre=1.0, edge=False,
          color_attr=None, emission_prop=None, emission_color=None, seed=0.0):
    """A sheet of paper. `color_attr` reads per-vertex colour, `emission_prop` reads an
    object custom property (0..1) to make the paper glow from within (lanterns, windows)."""
    key = (name,)
    if key in _cache:
        return _cache[key]
    mat = bpy.data.materials.new(name)
    b = NB(mat)
    uv = b.n("ShaderNodeTexCoord")
    # Uv in sheet units; offset per material so sheets don't share identical grain.
    vec = b.n("ShaderNodeVectorMath", _operation="ADD", ins={0: uv.outputs["UV"]})
    vec.inputs[1].default_value = (seed * 13.1, seed * 7.7, seed * 3.3)
    v = vec.outputs[0]

    # fine pulp grain
    grain = b.n("ShaderNodeTexNoise", Vector=v, Scale=900.0, Detail=4.0, Roughness=0.55)
    # long fibres: stretch coordinates in one direction
    stretch = b.n("ShaderNodeVectorMath", _operation="MULTIPLY", ins={0: v})
    stretch.inputs[1].default_value = (1.0, 0.08, 1.0)
    fib = b.n("ShaderNodeTexNoise", Vector=stretch.outputs[0], Scale=260.0, Detail=3.0, Roughness=0.6)
    fibr = b.n("ShaderNodeMapRange", Value=fib.outputs["Fac"], **{"From Min": 0.55, "From Max": 0.75})
    # cross fibres
    stretch2 = b.n("ShaderNodeVectorMath", _operation="MULTIPLY", ins={0: v})
    stretch2.inputs[1].default_value = (0.1, 1.0, 1.0)
    fib2 = b.n("ShaderNodeTexNoise", Vector=stretch2.outputs[0], Scale=210.0, Detail=3.0, Roughness=0.6)
    fibr2 = b.n("ShaderNodeMapRange", Value=fib2.outputs["Fac"], **{"From Min": 0.58, "From Max": 0.78})
    h1 = b.n("ShaderNodeMath", _operation="MULTIPLY_ADD", ins={0: fibr.outputs[0], 1: 0.6, 2: grain.outputs["Fac"]})
    h2 = b.n("ShaderNodeMath", _operation="MULTIPLY_ADD", ins={0: fibr2.outputs[0], 1: 0.4, 2: h1.outputs[0]})
    bump = b.n("ShaderNodeBump", Height=h2.outputs[0], Strength=0.18 * fibre, Distance=0.0006)

    # low-frequency mottling of the pulp (cloudiness), +/- a few percent
    cloud = b.n("ShaderNodeTexNoise", Vector=v, Scale=9.0, Detail=5.0, Roughness=0.6)
    cl = b.n("ShaderNodeMapRange", Value=cloud.outputs["Fac"], **{"From Min": 0.3, "From Max": 0.7, "To Min": 0.93, "To Max": 1.03})
    fibtint = b.n("ShaderNodeMapRange", Value=fibr.outputs[0], **{"To Min": 1.0, "To Max": 0.965})
    tint = b.n("ShaderNodeMath", _operation="MULTIPLY", ins={0: cl.outputs[0], 1: fibtint.outputs[0]})

    if color_attr:
        base = b.n("ShaderNodeAttribute", _attribute_name=color_attr).outputs["Color"]
    else:
        rgb = b.n("ShaderNodeRGB")
        rgb.outputs[0].default_value = color
        base = rgb.outputs[0]
    if edge:  # cut edges: compressed fibres read a touch darker/greyer
        dark = b.n("ShaderNodeMix", _data_type="RGBA", _blend_type="MULTIPLY", ins={0: 1.0, 6: base, 7: (0.78, 0.76, 0.74, 1)})
        base = dark.outputs[2]
    col = b.n("ShaderNodeMix", _data_type="RGBA", _blend_type="MULTIPLY", ins={0: 1.0, 6: base})
    b.link(tint.outputs[0], col.inputs[7])
    colout = col.outputs[2]

    bsdf = b.n("ShaderNodeBsdfPrincipled", **{"Base Color": colout, "Roughness": rough,
                                              "Specular IOR Level": 0.28, "Sheen Weight": 0.35,
                                              "Sheen Roughness": 0.45, "Normal": bump.outputs[0]})
    trans = b.n("ShaderNodeBsdfTranslucent", Color=colout, Normal=bump.outputs[0])
    shader = b.n("ShaderNodeMixShader", ins={0: translucency, 1: bsdf.outputs[0], 2: trans.outputs[0]})
    out_sh = shader.outputs[0]
    if emission_prop:
        prop = b.n("ShaderNodeAttribute", _attribute_type="OBJECT", _attribute_name=f'["{emission_prop}"]')
        strength = b.n("ShaderNodeMath", _operation="MULTIPLY", ins={0: prop.outputs["Fac"], 1: 6.0})
        em = b.n("ShaderNodeEmission", Color=emission_color or color, Strength=strength.outputs[0])
        add = b.n("ShaderNodeAddShader", ins={0: out_sh, 1: em.outputs[0]})
        out_sh = add.outputs[0]
    out = b.n("ShaderNodeOutputMaterial", Surface=out_sh)
    try:
        mat.thickness_mode = "SLAB"
    except Exception:
        pass
    mat.use_backface_culling = False
    _cache[key] = mat
    return mat


def paper_pair(name, hex_color, **kw):
    """(face, edge) materials for a sheet: solidify puts rims in slot 1."""
    c = hexcol(hex_color)
    return [paper(name, c, **kw), paper(name + "_edge", c, edge=True, **kw)]


def flat(name, rgba, emission=0.0):
    mat = bpy.data.materials.new(name)
    b = NB(mat)
    if emission:
        e = b.n("ShaderNodeEmission", Color=rgba, Strength=emission)
        b.n("ShaderNodeOutputMaterial", Surface=e.outputs[0])
    else:
        p = b.n("ShaderNodeBsdfPrincipled", **{"Base Color": rgba, "Roughness": 0.6})
        b.n("ShaderNodeOutputMaterial", Surface=p.outputs[0])
    return mat


# Palette ------------------------------------------------------------------
PAL = {
    "sheet": "#f3ede1",     # warm white cotton paper
    "stone": "#b9a58a",
    "moss": "#5f7f4a",
    "meadow": "#8fa860",
    "river": "#2f5f86",
    "river_deep": "#244a6e",
    "board": "#2b2724",
    "terracotta": "#b4553a",
    "slate": "#4f6177",
    "mustard": "#d7a23d",
    "rose": "#d9a3a0",
    "ochre": "#c9935a",
    "cream": "#efe0c2",
    "ink": "#2e3440",
    "lantern": "#f2b565",
    "moon": "#f4ecd2",
    "sail": "#c8453a",
}
