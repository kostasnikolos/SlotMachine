"""
leviathan_pass.py - a pre-rendered "Leviathan swims past the glass" clip, built in Blender.

Assembles the creature from the same parts the game uses (head, four body sections, tail in
slot_engine/static/canvas/assets), bends it along a swim path, lights it with one cyan key in
fog, and renders a PNG sequence. scripts/blender/pack_clip.sh turns the frames into WebM/MP4.

Run (from the repo root):
  /Applications/Blender.app/Contents/MacOS/Blender -b --python scripts/blender/leviathan_pass.py -- --still 60
  /Applications/Blender.app/Contents/MacOS/Blender -b --python scripts/blender/leviathan_pass.py -- --render

Options after "--":
  --still N[,N..]  render only these frames to generated/blender/leviathan_pass/still_N.png
  --render         render the whole sequence to generated/blender/leviathan_pass/frames/
  --frames N       clip length in frames (default 144 at 24 fps)
  --size WxH       default 1280x720
  --samples N      EEVEE samples (default 48)
  --save           also save the .blend next to the frames (open it in Blender to keep working by hand or over MCP)
"""
import base64
import json
import math
import os
import sys

import bpy
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ASSETS = os.path.join(ROOT, "slot_engine", "static", "canvas", "assets")
OUT = os.path.join(ROOT, "generated", "blender", "leviathan_pass")

# the same files index.html's levUrls() names
PARTS = {
    "head": dict(geo="100d5105ba6e96ab54aca5fbe184faa2.json", base="4f814afe606eee99697f9cd7fee85f18.jpg",
                 normal="7547ad7a3dfef8377b839044d631335e.jpg", mr="be0cae683d9ca45a5f1cc05cdd97dc5b.jpg",
                 emissive="0113ddc559c3995dd6158c96a0b64174.jpg"),
    "body": dict(geo="21dd5801039742292a30699d0100e31c.json", base="af1e3206710d6cd605c96847eca8787e.jpg",
                 normal="a21806563808d2a8e70005605746e1aa.jpg", mr="d461d072a19df5986dbbc445ff8f7e2f.jpg",
                 emissive="5a969403979dc6c9c0188637d13c3a89.jpg"),
    "tail": dict(geo="b2ac6177d14560140fa96efdd0fc5dc5.json", base="b5faacba7a479dfee926a91041fea045.jpg",
                 normal="3fd83e2fb44a53632126a532418b7b83.jpg", mr="78fd80a79c667cabe34b320d96e3dc97.jpg",
                 emissive="0d2a49d1f488a06f75b052067c478f81.jpg"),
}

# rig: creature space is x along the spine (snout at -x), y dorsal, z side, in body radii
N_BODY = 4
HEAD_SCALE = 0.85
NECK_INSET = 1.3          # how far the first body section starts inside the skull
NECK_RADIUS = 0.7         # the first body section narrows to this fraction where it meets the skull
BODY_OVERLAP = 0.12       # sections butt with a small overlap
RADIUS = [1.5, 1.5, 1.42, 1.32, 1.2]   # body radius at the five section boundaries; each section blends between its two
TAIL_MATCH = 0.76         # the tail mesh is taller than the body where they meet: squeeze its height to this at the joint
TAIL_BLEND = 3.2          # ...and release the squeeze over this many radii

# swim path (Blender world, Z up, camera looks along +Y): out of the far dark, an S-bend, then across the glass
# The base arc is smoothed, then a sideways and a vertical sine are laid on it. Every point of the body follows the same
# wavy line, which is how a serpent actually moves, so the swim needs no bones.
PATH = [(-70, 62, -10), (-50, 46, -7), (-30, 30, -4), (-14, 17, -1), (0, 10, 0.6),
        (14, 7, 0.4), (26, 4, -0.2), (36, -2, 0.5), (48, -12, 3), (64, -26, 6)]
WAVE_SIDE, WAVE_UP, WAVE_LEN = 1.6, 1.9, 23.0
HEAD_START, HEAD_END = 50.0, 128.0     # distance of the snout along the path at the first and last frame

CAM_POS, CAM_AIM, CAM_LENS = (0.0, -13.0, 0.3), (0.5, 10.0, 0.4), 26.0
KEY_COLOR = (0.30, 0.92, 1.0)          # the art bible's single cyan key
FOG_COLOR = (0.010, 0.050, 0.066)
FOG_DENSITY = 0.013

# the Hadal trench: basalt spires and a broken floor, kept as near-black shapes that the key only grazes.
# (x, y, z of the base, radius, height, seed) - none of them cross the swim line
SPIRES = [(9, 62, -16, 11.0, 36, 6), (-44, 52, -16, 10.0, 34, 7), (44, 50, -16, 9.0, 31, 4)]
FLOOR_Z = -15.5


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = dict(still=None, render=False, frames=144, size=(1280, 720), samples=48, save=False, debug=None, layer="full")
    i = 0
    while i < len(a):
        if a[i] == "--still": o["still"] = [int(v) for v in a[i + 1].split(",")]; i += 2
        elif a[i] == "--render": o["render"] = True; i += 1
        elif a[i] == "--frames": o["frames"] = int(a[i + 1]); i += 2
        elif a[i] == "--size": o["size"] = tuple(int(v) for v in a[i + 1].split("x")); i += 2
        elif a[i] == "--samples": o["samples"] = int(a[i + 1]); i += 2
        elif a[i] == "--save": o["save"] = True; i += 1
        elif a[i] == "--layer": o["layer"] = a[i + 1]; i += 2      # full | plate (no creature) | creature (no rocks, for a screen blend)
        elif a[i] == "--debug": o["debug"] = a[i + 1]; i += 2      # rest: side view of the unbent rig; path: the pass without fog
        else: raise SystemExit("unknown option " + a[i])
    return o


def load_part(name):
    g = json.load(open(os.path.join(ASSETS, PARTS[name]["geo"])))
    dec = lambda k, t: np.frombuffer(base64.b64decode(g[k]), dtype=t)
    pos = dec("pos", np.float32).reshape(-1, 3).astype(np.float64)
    nrm = dec("nrm", np.int8).reshape(-1, 3).astype(np.float64) / 127.0
    uv = dec("uv", np.uint16).reshape(-1, 2).astype(np.float64) / 65535.0
    idx = dec("idx", np.uint32 if g.get("idx32") else np.uint16).reshape(-1, 3).astype(np.int64)
    return pos, nrm, uv, idx, float(g["max"][0])


def to_blender(p):
    # creature (x spine, y dorsal, z side) -> Blender (X forward = snout, Y side, Z up); a proper rotation, winding kept
    return np.stack([-p[:, 0], p[:, 2], p[:, 1]], axis=1)


def material(name):
    P = PARTS[name]
    m = bpy.data.materials.new("lev_" + name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def tex(key, srgb):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(ASSETS, P[key]))
        n.image.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
        return n

    base = tex("base", True)
    # the game multiplies the painted base toward navy/teal; do the same so it sits in the art bible's palette
    grade = nt.nodes.new("ShaderNodeMixRGB"); grade.blend_type = "MULTIPLY"; grade.inputs[0].default_value = 1.0
    grade.inputs[2].default_value = (0.62, 0.86, 0.95, 1)
    nt.links.new(base.outputs["Color"], grade.inputs[1])
    nt.links.new(grade.outputs[0], bsdf.inputs["Base Color"])

    mr = tex("mr", False)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(mr.outputs["Color"], sep.inputs[0])
    # wet skin: pull the roughness down a little so the key light leaves a sheen
    rough = nt.nodes.new("ShaderNodeMath"); rough.operation = "MULTIPLY"; rough.inputs[1].default_value = 0.72
    nt.links.new(sep.outputs[1], rough.inputs[0])
    nt.links.new(rough.outputs[0], bsdf.inputs["Roughness"])
    metal = nt.nodes.new("ShaderNodeMath"); metal.operation = "MULTIPLY"; metal.inputs[1].default_value = 0.35
    nt.links.new(sep.outputs[2], metal.inputs[0])
    nt.links.new(metal.outputs[0], bsdf.inputs["Metallic"])

    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.2
    nt.links.new(tex("normal", False).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    em = tex("emissive", True)
    nt.links.new(em.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 2.2
    return m


def build_creature():
    """One mesh, snout at +X, tail trailing toward -X, three material slots."""
    V, N, UV, F, MAT = [], [], [], [], []
    base = 0

    def smooth(u):
        u = np.clip(u, 0, 1); return u * u * (3 - 2 * u)

    def add(name, slot, shift, length, r0, r1, shape=None):
        """length scales the part along the spine; its radius runs r0 -> r1 from front to back; shape(x, pos) reshapes first."""
        nonlocal base
        pos, nrm, uv, idx, plen = load_part(name)
        pos = pos.copy()
        if shape:
            shape(pos, plen)
        u = np.clip(pos[:, 0] / plen, 0, 1)
        pos[:, 1:] *= (r0 + (r1 - r0) * u)[:, None]
        pos[:, 0] = pos[:, 0] * length + shift
        p = to_blender(pos)
        V.append(p); N.append(to_blender(nrm)); UV.append(np.stack([uv[:, 0], 1.0 - uv[:, 1]], axis=1))
        F.append(idx + base); MAT.append(np.full(len(idx), slot)); base += len(p)

    def neck(pos, plen):          # thin behind the skull, full radius by the end of the first section
        pos[:, 1:] *= (NECK_RADIUS + (1 - NECK_RADIUS) * smooth(pos[:, 0] / plen))[:, None]

    def tail_root(pos, plen):     # bring the tail's taller root down to the body's cross-section so the joint is one skin
        pos[:, 1] *= (TAIL_MATCH + (1 - TAIL_MATCH) * smooth(pos[:, 0] / TAIL_BLEND))

    add("head", 0, 0.0, HEAD_SCALE, HEAD_SCALE, HEAD_SCALE)
    _, _, _, _, head_len = load_part("head")
    _, _, _, _, body_len = load_part("body")
    s = head_len * HEAD_SCALE - NECK_INSET
    for i in range(N_BODY):
        ln = 0.5 * (RADIUS[i] + RADIUS[i + 1])
        add("body", 1, s, ln, RADIUS[i], RADIUS[i + 1], shape=neck if i == 0 else None)
        s += body_len * ln * (1.0 - BODY_OVERLAP)
    add("tail", 2, s, RADIUS[-1], RADIUS[-1], RADIUS[-1], shape=tail_root)

    V, N, UV, F, MAT = (np.concatenate(a) for a in (V, N, UV, F, MAT))
    me = bpy.data.meshes.new("leviathan")
    me.from_pydata(V.tolist(), [], F.tolist())
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    loop_v = np.zeros(len(me.loops), dtype=np.int64); me.loops.foreach_get("vertex_index", loop_v)
    uvl.data.foreach_set("uv", UV[loop_v].ravel())
    me.polygons.foreach_set("material_index", MAT.astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    nn = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)
    try:
        me.normals_split_custom_set_from_vertices(nn.tolist())
    except Exception as e:           # custom normals are a nicety; smooth shading still works without them
        print("custom normals skipped:", e)
    for n in ("head", "body", "tail"):
        me.materials.append(material(n))
    ob = bpy.data.objects.new("Leviathan", me)
    bpy.context.collection.objects.link(ob)
    snout = float(V[:, 0].max()); length = snout - float(V[:, 0].min())
    return ob, snout, length


def swim_line():
    p = np.array(PATH, dtype=float)
    for _ in range(4):                                  # Chaikin corner cutting: a smooth arc through the key points
        q = np.empty((2 * len(p) - 2, 3))
        q[0::2] = 0.75 * p[:-1] + 0.25 * p[1:]
        q[1::2] = 0.25 * p[:-1] + 0.75 * p[1:]
        p = np.vstack([p[:1], q, p[-1:]])
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = int(s[-1] / 1.5)
    t = np.linspace(0, s[-1], n)
    p = np.stack([np.interp(t, s, p[:, k]) for k in range(3)], axis=1)
    tan = np.gradient(p, axis=0); tan[:, 2] = 0
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-6)
    side = np.stack([-tan[:, 1], tan[:, 0], np.zeros(n)], axis=1)
    ph = 2 * math.pi * t / WAVE_LEN
    p = p + side * (WAVE_SIDE * np.sin(ph))[:, None]
    p[:, 2] += WAVE_UP * np.sin(ph + 1.0)
    return p


def build_path():
    pts = swim_line()
    cu = bpy.data.curves.new("swim_path", "CURVE")
    cu.dimensions = "3D"; cu.twist_mode = "Z_UP"; cu.resolution_u = 6
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (*c, 1.0); p.radius = 1.0; p.tilt = 0.0
    cu.use_radius = False; cu.use_stretch = False; cu.use_deform_bounds = False
    sp.use_endpoint_u = True; sp.order_u = 4
    ob = bpy.data.objects.new("SwimPath", cu)
    bpy.context.collection.objects.link(ob)
    return ob


def marine_snow(count=380, seed=7):
    rng = np.random.default_rng(seed)
    c = np.stack([rng.uniform(-22, 22, count), rng.uniform(-8, 34, count), rng.uniform(-9, 9, count)], axis=1)
    r = rng.uniform(0.008, 0.028, count)
    o = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], dtype=float)
    f = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]])
    V = (c[:, None, :] + o[None] * r[:, None, None]).reshape(-1, 3)
    F = (f[None] + (np.arange(count) * 6)[:, None, None]).reshape(-1, 3)
    me = bpy.data.meshes.new("marine_snow"); me.from_pydata(V.tolist(), [], F.tolist()); me.update()
    m = bpy.data.materials.new("snow"); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.5, 0.8, 0.85, 1)
    b.inputs["Emission Color"].default_value = (0.45, 0.85, 0.9, 1); b.inputs["Emission Strength"].default_value = 0.12
    me.materials.append(m)
    ob = bpy.data.objects.new("MarineSnow", me); bpy.context.collection.objects.link(ob)
    return ob


def basalt():
    """Wet columnar basalt: near-black, mottled, cracked. Object-space noise, so flat prism faces are not flat colour."""
    m = bpy.data.materials.new("basalt"); m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    big = nt.nodes.new("ShaderNodeTexNoise"); big.inputs["Scale"].default_value = 0.55; big.inputs["Detail"].default_value = 10.0
    fine = nt.nodes.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 6.0; fine.inputs["Detail"].default_value = 12.0
    crack = nt.nodes.new("ShaderNodeTexVoronoi"); crack.feature = "DISTANCE_TO_EDGE"; crack.inputs["Scale"].default_value = 1.3
    for n in (big, fine, crack):
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    col = nt.nodes.new("ShaderNodeValToRGB")
    col.color_ramp.elements[0].position = 0.3; col.color_ramp.elements[0].color = (0.004, 0.006, 0.007, 1)
    col.color_ramp.elements[1].position = 0.75; col.color_ramp.elements[1].color = (0.02, 0.028, 0.03, 1)
    nt.links.new(big.outputs[0], col.inputs["Fac"]); nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
    rr = nt.nodes.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.45; rr.inputs["To Max"].default_value = 0.95
    nt.links.new(fine.outputs[0], rr.inputs["Value"]); nt.links.new(rr.outputs[0], b.inputs["Roughness"])      # wet patches
    cr = nt.nodes.new("ShaderNodeMapRange"); cr.inputs["From Max"].default_value = 0.06; cr.inputs["To Min"].default_value = 0.0; cr.inputs["To Max"].default_value = 1.0
    nt.links.new(crack.outputs["Distance"], cr.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMath"); mix.operation = "MULTIPLY"
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"; add.inputs[1].default_value = 0.0
    nt.links.new(fine.outputs[0], add.inputs[0]); nt.links.new(big.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], mix.inputs[0]); nt.links.new(cr.outputs[0], mix.inputs[1])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 1.0; bump.inputs["Distance"].default_value = 0.6
    nt.links.new(mix.outputs[0], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def rock(name, mat, loc, size, seed, strength, columns=0.0, crag=0.0):
    """A displaced icosphere. columns > 0 quantises the sideways displacement into vertical flutes, like columnar basalt."""
    import bmesh
    from mathutils import Vector, noise
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
    off = Vector((seed * 13.7, seed * 5.1, seed * 9.3))
    for v in bm.verts:
        d = v.co.normalized()
        n = noise.fractal(d * 1.6 + off, 1.0, 2.1, 5) * 0.55 + noise.noise(d * 5.0 + off) * 0.18
        if crag:                                          # broken ground: two finer octaves on top
            n += crag * (noise.noise(d * 19.0 + off) + 0.5 * noise.noise(d * 41.0 + off))
        if columns:
            a = math.atan2(d.y, d.x)
            n += columns * (abs(math.sin(a * 7 + seed)) ** 0.35 - 0.6)
        k = 1.0 + strength * n
        pinch = 1.0 - 0.55 * max(d.z, 0.0) ** 1.5          # narrower toward the top: a spire, not a boulder
        v.co = Vector((d.x * k * pinch * size[0], d.y * k * pinch * size[1], d.z * (1.0 + 0.3 * strength * n) * size[2]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); ob.location = loc
    return ob


def hex_columns(name, mat, cols, base_z):
    """Columnar basalt, as in the slot's painted backdrop: six-sided prisms. cols = [(x, y, radius, top_z), ...]."""
    import bmesh
    from mathutils import Euler, Matrix
    bm = bmesh.new()
    for i, (x, y, r, top) in enumerate(cols):
        h = top - base_z
        if h <= 0.2:
            continue
        m = Matrix.Translation((x, y, base_z + h / 2)) @ Euler((0.02 * math.sin(i * 1.7), 0.02 * math.cos(i * 2.3), i * 0.37)).to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=r * 1.04, radius2=r, depth=h, matrix=m)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    return ob


def column_field(rng, x0, x1, y0, y1, r, top_fn, step=1.5):
    """Hex-packed column positions over a rectangle; top_fn(x, y) gives the height, stepped so tops form terraces."""
    cols = []
    dx, dy = r * 1.74, r * 1.5
    j = 0; y = y0
    while y <= y1:
        x = x0 + (dx / 2 if j % 2 else 0)
        while x <= x1:
            top = top_fn(x, y) + rng.normal(0, step)
            cols.append((x + rng.normal(0, r * 0.05), y + rng.normal(0, r * 0.05), r * rng.uniform(0.94, 1.02), round(top / 0.6) * 0.6))
            x += dx
        y += dy; j += 1
    return cols


def build_trench():
    mat = basalt()
    for i, (x, y, z, r, h, seed) in enumerate(SPIRES):
        rock("spire_%d" % i, mat, (x, y, z + h * 0.5), (r, r * 0.9, h * 0.5), seed, 0.55, columns=0.22)
    rock("floor", mat, (0, 28, FLOOR_Z - 7), (95, 70, 7), 21, 0.5, crag=0.16)
    rng = np.random.default_rng(4)
    cols = column_field(rng, 15, 34, 20, 40, 1.5, lambda x, y: -9 + (x - 15) * 0.75 + (y - 20) * 0.35, 2.2)      # right terrace, behind the pass
    cols += column_field(rng, -40, -17, 24, 44, 1.6, lambda x, y: -10 + (-17 - x) * 0.7 + (y - 24) * 0.3, 2.4)   # left terrace
    cols += column_field(rng, -14, 12, -3, 5, 1.1, lambda x, y: -12.5 + abs(x) * 0.12, 0.9)                      # broken stubs along the bottom of frame
    hex_columns("columns", mat, cols, FLOOR_Z - 8)


def look_at(ob, target):
    from mathutils import Vector
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def linear(ob):
    ad = ob.animation_data
    if not ad or not ad.action:
        return
    curves = []
    act = ad.action
    if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
        curves = list(act.fcurves)
    else:                               # layered actions (Blender 4.4+)
        for layer in getattr(act, "layers", []):
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", []):
                    curves += list(bag.fcurves)
    for fc in curves:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"


def build(o):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, o["frames"]
    sc.render.fps = 24
    sc.render.resolution_x, sc.render.resolution_y = o["size"]
    sc.render.resolution_percentage = 100

    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = eng; break
        except TypeError:
            continue
    ee = sc.eevee
    for k, v in dict(taa_render_samples=o["samples"], use_raytracing=True, use_shadows=True, use_volumetric_shadows=True,
                     volumetric_tile_size="4", volumetric_samples=96, volumetric_start=0.5, volumetric_end=120.0,
                     use_gtao=True, use_bloom=True).items():
        try: setattr(ee, k, v)
        except Exception: pass
    sc.render.use_motion_blur = True
    try: sc.render.motion_blur_shutter = 0.35
    except Exception: pass
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try: sc.view_settings.look = look; break
        except Exception: pass

    # water: near-black world, fog that takes the cyan key
    w = bpy.data.worlds.new("abyss"); sc.world = w; w.use_nodes = True
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.0006, 0.0022, 0.0034, 1); bg.inputs["Strength"].default_value = 1.0
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*FOG_COLOR, 1)
    vol.inputs["Density"].default_value = FOG_DENSITY
    vol.inputs["Anisotropy"].default_value = 0.55
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    lev, snout, length = build_creature()
    path = build_path()
    mod = lev.modifiers.new("swim", "CURVE"); mod.object = path; mod.deform_axis = "POS_X"
    # the mesh's X is distance along the path; slide it so the snout travels HEAD_START -> HEAD_END
    lev.location.x = HEAD_START - snout; lev.keyframe_insert("location", index=0, frame=1)
    lev.location.x = HEAD_END - snout; lev.keyframe_insert("location", index=0, frame=o["frames"])
    linear(lev)
    marine_snow()
    if o["layer"] != "creature":
        build_trench()
    if o["layer"] == "plate":
        lev.hide_render = True

    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = CAM_LENS; cam.data.clip_start = 0.1; cam.data.clip_end = 400
    cam.location = CAM_POS; look_at(cam, CAM_AIM); cam.keyframe_insert("location", frame=1)
    cam.location = (CAM_POS[0] + 0.5, CAM_POS[1] + 1.6, CAM_POS[2]); cam.keyframe_insert("location", frame=o["frames"])   # slow push-in

    def light(name, kind, loc, aim, energy, color, **kw):
        d = bpy.data.lights.new(name, kind); d.energy = energy; d.color = color
        for k, v in kw.items(): setattr(d, k, v)
        ob = bpy.data.objects.new(name, d); sc.collection.objects.link(ob); ob.location = loc; look_at(ob, aim)
        return ob

    # the single cyan key: a shaft from above the glass, raking down the pass
    light("Key", "SPOT", (6, 6, 30), (5, 8, 0), 520000, KEY_COLOR, spot_size=math.radians(52), spot_blend=0.8, shadow_soft_size=1.2)
    # a weak cold rim from behind so the silhouette separates from the dark; same hue family, not a second colour
    light("Rim", "SPOT", (-12, 58, 46), (6, 12, 0), 150000, (0.18, 0.55, 0.7), spot_size=math.radians(50), spot_blend=0.7, shadow_soft_size=2.0)
    if o["debug"]:
        vol.inputs["Density"].default_value = 0.0
        bg.inputs["Color"].default_value = (0.05, 0.05, 0.05, 1)
        light("DebugSun", "SUN", (0, -10, 20), (0, 0, 0), 4.0, (1, 1, 1))
        if o["debug"] == "rest":
            lev.modifiers.remove(mod); lev.animation_data_clear(); lev.location = (0, 0, 0)
            cam.animation_data_clear(); cam.data.lens = 35
            cam.location = (snout - length / 2, -34, 3); look_at(cam, (snout - length / 2, 0, 0.5))
        if o["debug"] == "top":         # the whole pass from above and behind the camera, to check the rig follows the path
            cam.animation_data_clear(); cam.data.lens = 20
            cam.location = (10, -30, 70); look_at(cam, (0, 25, 0))
    return sc


def main():
    o = args()
    sc = build(o)
    os.makedirs(OUT, exist_ok=True)
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    if o["save"]:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "leviathan_pass.blend"))
    if o["still"] is not None:
        for f in o["still"]:
            sc.frame_set(f)
            sc.render.filepath = os.path.join(OUT, "still_%03d.png" % f)
            bpy.ops.render.render(write_still=True)
            print("WROTE", sc.render.filepath)
    if o["render"]:
        sc.render.filepath = os.path.join(OUT, "frames" if o["layer"] == "full" else "frames_" + o["layer"], "f_")
        bpy.ops.render.render(animation=True)
        print("WROTE", sc.render.filepath)


if __name__ == "__main__":
    main()
