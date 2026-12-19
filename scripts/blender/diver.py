"""
diver.py - a scuba diver built from code: one organic body (Skin + Subdivision modifiers over a stick skeleton)
posed with shape keys, plus rigid kit (mask, hood seal, tank, BCD, regulator, hoses, weight belt, helmet lamp).

The body is a single skin, so shoulders, elbows and knees flow into each other instead of reading as tubes. Poses are
shape keys on the skeleton, so the figure can be animated without an armature and the script stays headless.

Check it on its own:
  blender -b --python scripts/blender/diver.py -- --pose rest,thrown,crouch
  -> generated/blender/diver/diver_<pose>.png
"""
import math
import os
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

# skeleton, metres, Z up, facing -Y. name: (position, (radius x, radius y)). L side is -X; R is mirrored.
CORE = {
    "pelvis": ((0, 0.00, 0.96), (0.155, 0.115)),
    "waist": ((0, 0.00, 1.12), (0.135, 0.100)),
    "chest": ((0, -0.01, 1.34), (0.180, 0.125)),
    "collar": ((0, 0.00, 1.47), (0.120, 0.090)),
    "neck": ((0, 0.00, 1.555), (0.064, 0.066)),
    "head": ((0, -0.005, 1.675), (0.118, 0.128)),
    "crown": ((0, 0.00, 1.775), (0.098, 0.108)),
}
SIDE = {   # for the left side; x is mirrored for the right
    "shoulder": ((-0.205, 0.00, 1.45), (0.068, 0.066)),
    "elbow": ((-0.275, -0.20, 1.27), (0.054, 0.054)),
    "wrist": ((-0.245, -0.47, 1.40), (0.042, 0.040)),
    "hand": ((-0.245, -0.56, 1.46), (0.046, 0.026)),
    "hip": ((-0.095, 0.00, 0.92), (0.098, 0.100)),
    "knee": ((-0.110, -0.04, 0.50), (0.074, 0.076)),
    "ankle": ((-0.115, 0.02, 0.10), (0.052, 0.054)),
    "foot": ((-0.115, -0.16, 0.035), (0.050, 0.030)),
    "fin": ((-0.125, -0.52, 0.02), (0.105, 0.016)),
    "fintip": ((-0.140, -0.82, 0.02), (0.135, 0.010)),
}
BONES = [("pelvis", "waist"), ("waist", "chest"), ("chest", "collar"), ("collar", "neck"), ("neck", "head"), ("head", "crown")]
SIDE_BONES = [("collar", "shoulder"), ("shoulder", "elbow"), ("elbow", "wrist"), ("wrist", "hand"),
              ("pelvis", "hip"), ("hip", "knee"), ("knee", "ankle"), ("ankle", "foot"), ("foot", "fin"), ("fin", "fintip")]

# poses: only the joints that move, for the left side ("_L") and right side ("_R"); the trunk and head never move, so
# the rigid kit stays attached
POSES = {
    # the floor has gone: arms flung up and out, legs trailing, fins dragging
    "thrown": {
        "elbow_L": (-0.42, -0.10, 1.58), "wrist_L": (-0.52, -0.22, 1.84), "hand_L": (-0.54, -0.27, 1.93),
        "elbow_R": (0.36, -0.22, 1.50), "wrist_R": (0.30, -0.44, 1.72), "hand_R": (0.29, -0.50, 1.80),
        "knee_L": (-0.16, -0.20, 0.56), "ankle_L": (-0.18, 0.08, 0.24), "foot_L": (-0.19, 0.02, 0.10), "fin_L": (-0.21, -0.10, -0.24), "fintip_L": (-0.23, -0.14, -0.55),
        "knee_R": (0.13, -0.10, 0.50), "ankle_R": (0.17, 0.22, 0.20), "foot_R": (0.18, 0.20, 0.06), "fin_R": (0.20, 0.14, -0.28), "fintip_R": (0.22, 0.12, -0.6),
    },
    # after the landing: down on the knees, one hand on the bars, one on the floor
    "crouch": {
        "elbow_L": (-0.30, -0.24, 1.22), "wrist_L": (-0.26, -0.50, 1.26), "hand_L": (-0.26, -0.58, 1.3),
        "elbow_R": (0.30, -0.12, 1.16), "wrist_R": (0.33, -0.24, 0.92), "hand_R": (0.33, -0.28, 0.84),
        "knee_L": (-0.14, -0.38, 0.70), "ankle_L": (-0.13, -0.10, 0.36), "foot_L": (-0.13, 0.06, 0.30), "fin_L": (-0.14, 0.36, 0.3), "fintip_L": (-0.15, 0.62, 0.34),
        "knee_R": (0.14, -0.34, 0.62), "ankle_R": (0.13, -0.04, 0.34), "foot_R": (0.13, 0.12, 0.30), "fin_R": (0.14, 0.42, 0.3), "fintip_R": (0.15, 0.68, 0.36),
    },
}


def _mat(name, color, rough, metal=0.0, emit=None, strength=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        try: b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = 0.12
        except Exception: pass
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def _tube(bm, a, b, r1, r2=None, seg=12):
    a, b = Vector(a), Vector(b); r2 = r1 if r2 is None else r2
    d = b - a
    m = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=d.length, matrix=m)


def _ball(bm, c, r, scale=(1, 1, 1), sub=3):
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*scale, 1)))


def _obj(bm, name, material, parent, smooth=True, bevel=0.0):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool) if smooth else np.zeros(len(me.polygons), dtype=bool))
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); ob.parent = parent
    if bevel:
        mod = ob.modifiers.new("bevel", "BEVEL"); mod.width = bevel; mod.segments = 2
    return ob


def build(parent=None, lamp_color=(1.0, 0.86, 0.62), lamp_energy=520.0):
    """Returns dict(root, body, lamp, bead, keys). Set keys['thrown'].value / keys['crouch'].value (0..1) and keyframe them."""
    root = bpy.data.objects.new("Diver", None); bpy.context.collection.objects.link(root); root.parent = parent

    names, pos, rad = [], [], []
    for n, (p, r) in CORE.items():
        names.append(n); pos.append(p); rad.append(r)
    for sfx, sx in (("_L", 1), ("_R", -1)):
        for n, (p, r) in SIDE.items():
            names.append(n + sfx); pos.append((p[0] * sx, p[1], p[2])); rad.append(r)
    ix = {n: i for i, n in enumerate(names)}
    edges = [(ix[a], ix[b]) for a, b in BONES]
    for sfx in ("_L", "_R"):
        edges += [(ix[a if a in CORE else a + sfx], ix[b + sfx]) for a, b in SIDE_BONES]

    me = bpy.data.meshes.new("diver_skeleton"); me.from_pydata(pos, edges, []); me.update()
    body = bpy.data.objects.new("DiverBody", me); bpy.context.collection.objects.link(body); body.parent = root
    skin = body.modifiers.new("skin", "SKIN"); skin.use_smooth_shade = True; skin.branch_smoothing = 0.6
    if not me.skin_vertices:
        me.skin_vertices.new()
    for i, r in enumerate(rad):
        v = me.skin_vertices[0].data[i]; v.radius = r; v.use_root = (names[i] == "pelvis")
    sub = body.modifiers.new("subsurf", "SUBSURF"); sub.levels = 2; sub.render_levels = 2
    body.shape_key_add(name="rest")
    keys = {}
    for pname, moved in POSES.items():
        k = body.shape_key_add(name=pname); keys[pname] = k
        for jn, p in moved.items():
            k.data[ix[jn]].co = p
    suit = _mat("neoprene", (0.03, 0.034, 0.038), 0.58, coat=0.08)
    me.materials.append(suit)

    steel = _mat("kit_steel", (0.25, 0.25, 0.24), 0.35, metal=1.0)
    yellow = _mat("kit_yellow", (0.55, 0.38, 0.04), 0.45, coat=0.3)
    rubber = _mat("kit_rubber", (0.012, 0.012, 0.014), 0.55)
    glass = _mat("mask_glass", (0.02, 0.05, 0.06), 0.04, metal=0.9)

    bm = bmesh.new()                                           # mask: skirt, frame, lens, strap
    _ball(bm, (0, -0.095, 1.69), 0.075, (1.12, 0.5, 0.72))
    _obj(bm, "MaskSkirt", rubber, root)
    bm = bmesh.new(); _ball(bm, (0, -0.118, 1.692), 0.062, (1.12, 0.32, 0.68)); _obj(bm, "MaskLens", glass, root)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=0.112, radius2=0.112, depth=0.022,
                          matrix=Matrix.Translation((0, 0.0, 1.69)) @ Matrix.Diagonal((0.9, 1.0, 1, 1)))
    _obj(bm, "MaskStrap", rubber, root)

    bm = bmesh.new()                                           # regulator second stage and its two hoses
    _ball(bm, (0, -0.125, 1.615), 0.036, (1.25, 0.8, 0.9)); _tube(bm, (0.03, -0.125, 1.615), (0.075, -0.125, 1.615), 0.016)
    _obj(bm, "Regulator", steel, root)
    bm = bmesh.new()
    hose = [(0.075, -0.125, 1.615), (0.15, -0.08, 1.6), (0.19, 0.04, 1.56), (0.13, 0.17, 1.6), (0.03, 0.2, 1.62)]
    for a, b in zip(hose, hose[1:]):
        _tube(bm, a, b, 0.011, seg=8); _ball(bm, b, 0.011, sub=1)
    oct_ = [(-0.03, 0.2, 1.6), (-0.17, 0.12, 1.5), (-0.22, -0.04, 1.3), (-0.2, -0.12, 1.14)]
    for a, b in zip(oct_, oct_[1:]):
        _tube(bm, a, b, 0.011, seg=8); _ball(bm, b, 0.011, sub=1)
    _obj(bm, "Hoses", rubber, root)

    bm = bmesh.new()                                           # tank, boot, valve and first stage
    _tube(bm, (0, 0.2, 1.0), (0, 0.2, 1.5), 0.088, seg=20); _ball(bm, (0, 0.2, 1.5), 0.088, (1, 1, 0.7))
    _obj(bm, "Tank", yellow, root)
    bm = bmesh.new()
    _tube(bm, (0, 0.2, 0.97), (0, 0.2, 1.03), 0.093, seg=20)
    _tube(bm, (0, 0.2, 1.55), (0, 0.2, 1.62), 0.026); _tube(bm, (-0.05, 0.2, 1.62), (0.06, 0.2, 1.62), 0.024)
    _ball(bm, (0.07, 0.2, 1.62), 0.03)
    for z in (1.12, 1.38):                                     # tank bands
        bmesh.ops.create_cone(bm, cap_ends=False, segments=20, radius1=0.092, radius2=0.092, depth=0.03, matrix=Matrix.Translation((0, 0.2, z)))
    _obj(bm, "TankFittings", steel, root)

    bm = bmesh.new()                                           # BCD: back plate, shoulder straps, chest and waist bands
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0.115, 1.27)) @ Matrix.Diagonal((0.3, 0.05, 0.46, 1)))
    for sx in (-1, 1):
        strap = [(sx * 0.11, 0.1, 1.48), (sx * 0.125, 0.0, 1.525), (sx * 0.13, -0.11, 1.44), (sx * 0.14, -0.135, 1.25), (sx * 0.15, -0.1, 1.1)]
        for a, b in zip(strap, strap[1:]):
            _tube(bm, a, b, 0.021, seg=8); _ball(bm, b, 0.021, sub=1)
    bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=0.158, radius2=0.15, depth=0.05,
                          matrix=Matrix.Translation((0, -0.005, 1.1)) @ Matrix.Diagonal((1.0, 0.8, 1, 1)))
    _obj(bm, "BCD", rubber, root, bevel=0.008)
    bm = bmesh.new()                                           # weight belt
    bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=0.165, radius2=0.165, depth=0.045,
                          matrix=Matrix.Translation((0, 0.0, 1.0)) @ Matrix.Diagonal((1.0, 0.78, 1, 1)))
    for a in (-0.9, -0.3, 0.3, 0.9, 2.3, 3.0, 3.9):
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.17 * math.sin(a), -0.135 * math.cos(a), 1.0)) @ Euler((0, 0, -a * 0.8)).to_matrix().to_4x4() @ Matrix.Diagonal((0.07, 0.035, 0.06, 1)))
    _obj(bm, "WeightBelt", steel, root, smooth=False)

    # helmet lamp: housing on the mask strap, a real light, and a bright bead that survives as a dot in the distance
    bm = bmesh.new(); _tube(bm, (0.0, -0.085, 1.80), (0.0, -0.135, 1.80), 0.03, 0.036); _obj(bm, "LampHousing", steel, root)
    ld = bpy.data.lights.new("HelmetLamp", "SPOT"); ld.color = lamp_color; ld.energy = lamp_energy
    ld.spot_size = math.radians(95); ld.spot_blend = 0.6; ld.shadow_soft_size = 0.04
    lamp = bpy.data.objects.new("HelmetLamp", ld); bpy.context.collection.objects.link(lamp)
    lamp.parent = root; lamp.location = (0.0, -0.15, 1.80); lamp.rotation_euler = Euler((math.radians(78), 0, 0))
    bm = bmesh.new(); _ball(bm, (0, 0, 0), 0.03, sub=2)
    bead = _obj(bm, "LampBead", _mat("lamp_bead", (1, 1, 1), 0.3, emit=lamp_color, strength=900.0), lamp)
    bead.location = (0, 0, 0.012)
    return dict(root=root, body=body, lamp=lamp, bead=bead, keys=keys)


def _check():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    poses = a[a.index("--pose") + 1].split(",") if "--pose" in a else ["rest"]
    out = os.path.join(ROOT, "generated", "blender", "diver"); os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try: sc.render.engine = eng; break
        except TypeError: continue
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs["Color"].default_value = (0.03, 0.035, 0.04, 1)
    stage = bpy.data.objects.new("Stage", None); sc.collection.objects.link(stage)
    for i, ang in enumerate((0.0, 0.9, 2.4)):                  # three views of the same pose side by side
        d = build(stage, lamp_energy=0.0)
        d["root"].location = (-1.3 + 1.3 * i, 0, 0); d["root"].rotation_euler = Euler((0, 0, ang))
        d["bead"].hide_render = True
    for nm, kind, loc, e in (("k", "AREA", (-3, -4, 4), 900), ("r", "AREA", (4, 3, 3), 500), ("f", "AREA", (2, -5, 1), 200)):
        ld = bpy.data.lights.new(nm, kind); ld.energy = e; ld.size = 3; ld.color = (0.7, 0.95, 1.0)
        ob = bpy.data.objects.new(nm, ld); sc.collection.objects.link(ob); ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 1.0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 50; cam.location = (0, -6.2, 1.05); cam.rotation_euler = Euler((math.radians(90), 0, 0))
    for p in poses:
        for ob in bpy.data.objects:
            if ob.name.startswith("DiverBody"):
                for k in ob.data.shape_keys.key_blocks[1:]:
                    k.value = 1.0 if k.name == p else 0.0
        sc.render.filepath = os.path.join(out, "diver_%s.png" % p)
        bpy.ops.render.render(write_still=True)
    print("DONE")


if __name__ == "__main__":
    _check()
