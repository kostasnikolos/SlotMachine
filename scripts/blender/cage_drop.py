"""
cage_drop.py - a pre-rendered "the chain snaps" clip, built in Blender.

A diver stands in a shark cage hanging from a chain in the light shaft. The chain jolts, then parts above the bridle;
the cage falls down a cliff of columnar basalt with the camera following, hits the trench floor among older cages in a
cloud of silt, and as the diver gets up on the helmet lamp alone, the Leviathan passes in the dark behind.
Everything is built from code (no model files), so it is ours by authorship. The trench is the slot's own backdrop:
basalt columns, steel wreckage, one cyan light.

  blender -b --python scripts/blender/cage_drop.py -- --still 20,58,100,142,150,200
  blender -b --python scripts/blender/cage_drop.py -- --render --save
  python3 scripts/blender/cage_drop_audio.py && scripts/blender/pack_clip.sh cage_drop

Options after "--": --still N[,N..]  --render  --size WxH  --samples N  --save  --debug (flat light, no fog)
The beat times below are shared with cage_drop_audio.py through generated/blender/cage_drop/beats.json.
"""
import json
import math
import os
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import leviathan_pass as LP  # noqa: E402  (rocks, columns, the creature, look_at)
import diver as DV          # noqa: E402

OUT = os.path.join(LP.ROOT, "generated", "blender", "cage_drop")
FPS = 24
FRAMES = 222                    # 9.25 s
F_JOLT = 30                     # the chain takes a first hit: the cage drops a hand's width and rings
F_SNAP = 54                     # the link parts
DEPTH = 40.0                    # how far the cage falls before the trench floor stops it
FALL_ACC, FALL_VMAX = 7.5, 15.0     # units/s^2 and units/s: heavy steel in water, not free fall
_T1 = FALL_VMAX / FALL_ACC
T_FALL = _T1 + (DEPTH - 0.5 * FALL_ACC * _T1 * _T1) / FALL_VMAX
F_IMPACT = F_SNAP + int(round(T_FALL * FPS))
F_LEV = F_IMPACT - 10           # the Leviathan starts across the background as the cage comes down, so the landing looks up at it
BEATS = dict(fps=FPS, frames=FRAMES, jolt=F_JOLT / FPS, snap=F_SNAP / FPS, impact=F_IMPACT / FPS, lev=F_LEV / FPS, dur=FRAMES / FPS,
             under=(F_SNAP + 56) / FPS)      # the moment the Leviathan is closest as it goes by under the falling cage

# cage: 2.0 x 2.0 footprint, 2.7 tall, origin at its centre
CW, CH = 1.0, 1.35
KEY_COLOR = (0.30, 0.92, 1.0)       # the art bible's single cyan key
LAMP_COLOR = (1.0, 0.86, 0.62)      # Bone, warmed: the only human light in the frame


# ---------------------------------------------------------------- small mesh helpers ----------------------------------
def tube(bm, a, b, r1, r2=None, seg=10, ball=True):
    """A capped cylinder from a to b, with a sphere at each end so joints read as rounded."""
    a, b = Vector(a), Vector(b)
    r2 = r1 if r2 is None else r2
    d = b - a
    m = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=d.length, matrix=m)
    if ball:
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r1, matrix=Matrix.Translation(a))
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r2, matrix=Matrix.Translation(b))


def ball(bm, c, r, scale=(1, 1, 1), sub=3):
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*scale, 1)))


def box(bm, c, size, rot=(0, 0, 0)):
    m = Matrix.Translation(c) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*size, 1))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)


def finish(bm, name, mat, smooth=True, parent=None, loc=(0, 0, 0)):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    ob.location = loc
    if parent:
        ob.parent = parent
    return ob


def mat(name, color, rough, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def key(ob, frame, loc=None, rot=None, scale=None):
    if loc is not None:
        ob.location = loc; ob.keyframe_insert("location", frame=frame)
    if rot is not None:
        ob.rotation_euler = rot; ob.keyframe_insert("rotation_euler", frame=frame)
    if scale is not None:
        ob.scale = (scale,) * 3 if np.isscalar(scale) else scale; ob.keyframe_insert("scale", frame=frame)


# ---------------------------------------------------------------- the pieces -------------------------------------------
def build_cage(steel):
    bm = bmesh.new()
    W, H = CW, CH
    for z in (-H, 0.0, H):                                   # three hoops; the top and bottom ones are the heavy frame
        r = 0.055 if z else 0.035
        c = [(-W, -W, z), (W, -W, z), (W, W, z), (-W, W, z)]
        for i in range(4):
            tube(bm, c[i], c[(i + 1) % 4], r)
    n = 7
    for i in range(n + 1):                                   # vertical bars on all four sides
        t = -W + 2 * W * i / n
        for a in ((t, -W), (t, W), (-W, t), (W, t)):
            tube(bm, (a[0], a[1], -H), (a[0], a[1], H), 0.05 if abs(abs(t) - W) < 1e-6 else 0.026, ball=False)
    for i in range(1, 6):                                    # roof and floor grating
        t = -W + 2 * W * i / 6
        for z in (-H, H):
            tube(bm, (t, -W, z), (t, W, z), 0.022, ball=False)
            tube(bm, (-W, t, z), (W, t, z), 0.022, ball=False)
    for sx in (-1, 1):                                       # the bridle: four legs up to the lifting ring
        for sy in (-1, 1):
            tube(bm, (sx * W, sy * W, H), (0, 0, H + 1.05), 0.03)
    bmesh.ops.create_cone(bm, cap_ends=False, segments=16, radius1=0.16, radius2=0.16, depth=0.05,
                          matrix=Matrix.Translation((0, 0, H + 1.12)) @ Euler((math.pi / 2, 0, 0)).to_matrix().to_4x4())
    return finish(bm, "Cage", steel, smooth=False)


def link_mesh(bm, z, turn):
    """One chain link: a stretched torus, every other one turned a quarter."""
    R, r, seg, ring = 0.105, 0.03, 14, 6
    rot = Euler((math.pi / 2, 0, turn)).to_matrix()
    verts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        row = []
        for j in range(ring):
            b = 2 * math.pi * j / ring
            p = Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a) * 1.45, r * math.sin(b)))
            row.append(bm.verts.new(rot @ p + Vector((0, 0, z))))
        verts.append(row)
    for i in range(seg):
        for j in range(ring):
            bm.faces.new((verts[i][j], verts[(i + 1) % seg][j], verts[(i + 1) % seg][(j + 1) % ring], verts[i][(j + 1) % ring]))


def build_chain(steel, z0, z1, name, parent=None, origin_z=0.0):
    bm = bmesh.new()
    pitch, i, z = 0.215, 0, z0
    while z < z1:
        link_mesh(bm, z - origin_z, (i % 2) * math.pi / 2)
        z += pitch; i += 1
    return finish(bm, name, steel, parent=parent, loc=(0, 0, origin_z))


# ---------------------------------------------------------------- motion ------------------------------------------------
def fall_z(t):
    """Depth lost t seconds after the snap: constant pull until the water holds it at a terminal speed; the floor stops it."""
    z = 0.5 * FALL_ACC * t * t if t < _T1 else 0.5 * FALL_ACC * _T1 * _T1 + FALL_VMAX * (t - _T1)
    return min(z, DEPTH)


def smooth(u):
    u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)


REST_ROT = Vector((0.30, -0.13, 1.05))          # how the cage comes to rest, leaning on the rubble


def cage_state(f):
    """(location, rotation) of the cage at frame f."""
    t = f / FPS
    sway = Vector((0.05 * math.sin(t * 1.3), 0.03 * math.sin(t * 0.9 + 1), 0.0))
    rot = Vector((0.018 * math.sin(t * 1.1 + 0.5), 0.022 * math.sin(t * 1.4), 0.03 * math.sin(t * 0.5)))
    z = 0.0
    if f >= F_JOLT:                                          # the first hit: a short drop, then it rings on the chain
        u = (f - F_JOLT) / FPS
        z -= 0.16 * (1 - math.exp(-u * 30)) - 0.07 * math.exp(-u * 5) * math.sin(u * 28)
        rot += Vector((0.05, -0.035, 0)) * math.exp(-u * 4) * math.sin(u * 22)
    if f >= F_SNAP:
        u = (f - F_SNAP) / FPS
        z -= fall_z(u)
        k = 1 - math.exp(-u * 1.6)                           # it rolls onto a corner and keeps turning slowly
        uf = min(u, T_FALL)
        fall_rot = Vector((0.42 * k + 0.05 * uf, -0.3 * k, 0.5 * k + 0.12 * uf))
        sway = sway * (1 - k) + Vector((0.5 * k, 0.25 * k, 0))
        if f >= F_IMPACT:                                    # the floor: one hard bounce, then it settles against the rock
            v = (f - F_IMPACT) / FPS
            z += 0.55 * math.exp(-v * 4.2) * abs(math.sin(v * 7.5))
            s = smooth(v / 0.55)
            fall_rot = fall_rot * (1 - s) + REST_ROT * s + Vector((0.12, 0.08, 0)) * math.exp(-v * 3.5) * math.sin(v * 13)
            rot *= 0.0
        rot += fall_rot
    return sway + Vector((0, 0, z)), rot


def animate(cage, upper, d, cam):
    for f in range(1, FRAMES + 1):
        loc, rot = cage_state(f)
        key(cage, f, loc=loc, rot=Euler(rot))

    # the chain above the break: taut, a shiver on the jolt, then it springs up and swings from far overhead
    for f in range(1, FRAMES + 1):
        loc, _ = cage_state(min(f, F_SNAP - 1))
        if f < F_SNAP:
            key(upper, f, loc=(loc.x, loc.y, upper["z0"] + loc.z), rot=Euler((0, 0, 0)))
        else:
            u = (f - F_SNAP) / FPS
            up = 2.6 * (1 - math.exp(-u * 9)) - 0.5 * (1 - math.exp(-u * 1.2))
            sw = math.exp(-u * 0.9) * math.sin(u * 5.2)
            key(upper, f, loc=(loc.x, loc.y, upper["z0"] + loc.z + up), rot=Euler((0.035 * sw, 0.05 * math.exp(-u * 0.7) * math.sin(u * 4.1 + 1), 0)))

    # the diver: braced; staggers on the jolt; thrown while the cage falls; slammed down at the floor, then gets up to the bars
    root = d["root"]; base = Vector(root.location)
    for f in range(1, FRAMES + 1):
        t = f / FPS
        lift, lean, thrown, crouch, turn = 0.0, 0.0, 0.0, 0.0, 0.0
        if f >= F_JOLT:
            u = (f - F_JOLT) / FPS
            lift += 0.05 * math.exp(-u * 6) * abs(math.sin(u * 14)); lean += 0.1 * math.exp(-u * 3) * math.sin(u * 9)
            thrown += 0.22 * math.exp(-u * 4)
        if f >= F_SNAP:
            u = (f - F_SNAP) / FPS
            thrown = 1 - math.exp(-u * 5.0)
            lift += 0.16 * thrown; lean += -0.16 * thrown + 0.05 * math.sin(u * 6); turn = 0.2 * thrown
        if f >= F_IMPACT:
            v = (f - F_IMPACT) / FPS
            s = smooth(v / 0.22)
            up = smooth((v - 1.5) / 1.3)                     # ...and slowly back up, a hand on the bars
            thrown = (1 - s) * thrown + 0.0
            crouch = s * (1 - 0.72 * up)
            lift = lift * (1 - s) - 0.3 * crouch
            lean = lean * (1 - s) + 0.3 * crouch
            turn = 0.2 * (1 - s) + 0.5 * up                  # the head comes round toward what is passing behind
        key(root, f, loc=base + Vector((0, 0.06 * thrown, lift)), rot=Euler((lean, 0.08 * math.sin(t * 1.7) * (1 - crouch), turn)))
        wob = 0.12 * math.sin(t * 9) * thrown
        d["keys"]["thrown"].value = max(0.0, min(1.0, thrown + wob)); d["keys"]["thrown"].keyframe_insert("value", frame=f)
        d["keys"]["crouch"].value = crouch; d["keys"]["crouch"].keyframe_insert("value", frame=f)
    # the lamp gutters at the snap and dies for a moment at the floor: it is the only light down there
    ld = d["lamp"].data; e0 = ld.energy
    bead_mat = d["bead"].data.materials[0]
    bn = next(n for n in bead_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Strength"]; b0 = bn.default_value
    for f in range(1, FRAMES + 1):
        u = (f - F_SNAP) / FPS; v = (f - F_IMPACT) / FPS
        fl = 1.0
        if 0 <= u < 0.5:
            fl = 0.35 + 0.65 * abs(math.sin(u * 31))
        if 0 <= v < 0.9:
            fl = 0.04 if v < 0.45 else (0.04 + 0.96 * abs(math.sin((v - 0.45) * 26)) * smooth((v - 0.45) / 0.45))
        ld.energy = e0 * fl; ld.keyframe_insert("energy", frame=f)
        bn.default_value = b0 * fl; bn.keyframe_insert("default_value", frame=f)

    # the camera: locked off, kicked by the snap, then going down after the cage (it outruns the camera, which catches
    # up at the floor and settles a little above it)
    rng = np.random.default_rng(3)
    cam0 = Vector(cam.location)
    for f in range(1, FRAMES + 1):
        cloc, _ = cage_state(f)
        u = (f - F_SNAP) / FPS; v = (f - F_IMPACT) / FPS
        pos = cam0 + Vector((0.04 * math.sin(f * 0.05), 0, 0.03 * math.sin(f * 0.07)))
        aim = Vector((0.0, 0.0, 0.25))
        if F_JOLT <= f < F_SNAP:
            pos += Vector(rng.normal(0, 0.05 * math.exp(-(f - F_JOLT) / FPS * 6), 3))
        if u >= 0:
            pos += Vector(rng.normal(0, 0.16 * math.exp(-u * 4.5), 3))
            lag = 5.5 * (1 - math.exp(-u * 1.1))             # how far above the cage the camera trails
            if v >= 0:
                lag = lag * (1 - smooth(v / 1.6)) + 1.3 * smooth(v / 1.6)
                pos += Vector(rng.normal(0, 0.22 * math.exp(-v * 5.0), 3))
            wide = smooth(u / T_FALL)
            pos = Vector((cam0.x + 1.3 * wide, cam0.y - 1.9 * wide, cam0.z + cloc.z + lag)) + (pos - cam0)
            aim = Vector((cloc.x * 0.8 - 0.4 * wide, cloc.y * 0.8 + 3.0 * smooth(v / 2.0) if v > 0 else cloc.y * 0.8, cloc.z + 0.3 + 1.2 * smooth(v / 2.0) if v > 0 else cloc.z + 0.3))
        cam.location = pos; LP.look_at(cam, aim)
        cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)


def bubbles(cage, d, mat_b):
    """Breath before the snap, the burst at it, and a thinning trail that stays behind as the cage goes."""
    rng = np.random.default_rng(11)
    bm = bmesh.new(); ball(bm, (0, 0, 0), 1.0, sub=2)
    me = bpy.data.meshes.new("bubble"); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool)); me.materials.append(mat_b)
    births = []
    for start in (6, 40):                                     # two exhales
        births += [(start + int(rng.integers(0, 9)), 0.02 + 0.03 * rng.random(), "mouth") for _ in range(16)]
    births += [(F_SNAP + int(rng.integers(0, 5)), 0.018 + 0.05 * rng.random() ** 2, "burst") for _ in range(150)]
    births += [(F_SNAP + 5 + int(rng.integers(0, F_IMPACT - F_SNAP - 5)), 0.02 + 0.05 * rng.random(), "trail") for _ in range(130)]
    births += [(F_IMPACT + int(rng.integers(0, 6)), 0.018 + 0.05 * rng.random() ** 2, "burst") for _ in range(90)]
    births += [(F_IMPACT + 40 + int(rng.integers(0, 60)), 0.02 + 0.025 * rng.random(), "mouth") for _ in range(26)]
    for i, (f0, r, kind) in enumerate(births):
        if f0 >= FRAMES - 2:
            continue
        cloc, crot = cage_state(f0)
        m = Matrix.Translation(cloc) @ Euler(crot).to_matrix().to_4x4()
        if kind == "mouth":
            p = m @ Vector((rng.normal(0, 0.04), -0.05, -CH + 0.05 + 1.85 + rng.normal(0, 0.03)))
        else:
            p = m @ Vector((rng.uniform(-CW, CW), rng.uniform(-CW, CW), rng.uniform(-CH, CH) if kind == "burst" else CH * 0.6))
        ob = bpy.data.objects.new("b%03d" % i, me); bpy.context.collection.objects.link(ob)
        rise = (2.2 + 40 * r) * (1.6 if kind == "burst" else 1.0)          # big bubbles climb faster
        life = FRAMES - f0
        drift = Vector((rng.normal(0, 0.5), rng.normal(0, 0.5), 0))
        if kind == "burst":
            drift += Vector((rng.normal(0, 1.4), rng.normal(0, 1.4), 0))
        key(ob, max(1, f0 - 1), loc=p, scale=0.0)
        key(ob, f0 + 2, loc=p + Vector((0, 0, rise * 2 / FPS)) + drift * (2 / FPS), scale=r)
        key(ob, f0 + life, loc=p + Vector((0, 0, rise * life / FPS)) + drift * (life / FPS) * 0.6, scale=r * 1.5)
        LP.linear(ob)


# ---------------------------------------------------------------- scene -------------------------------------------------
def build(o):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.render.fps = FPS
    sc.render.resolution_x, sc.render.resolution_y = o["size"]; sc.render.resolution_percentage = 100
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = eng; break
        except TypeError:
            continue
    for k, v in dict(taa_render_samples=o["samples"], use_raytracing=True, use_shadows=True, use_volumetric_shadows=True,
                     volumetric_tile_size="4", volumetric_samples=96, volumetric_start=0.3, volumetric_end=160.0).items():
        try: setattr(sc.eevee, k, v)
        except Exception: pass
    sc.render.use_motion_blur = True
    try: sc.render.motion_blur_shutter = 0.4
    except Exception: pass
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try: sc.view_settings.look = look; break
        except Exception: pass

    w = bpy.data.worlds.new("abyss"); sc.world = w; w.use_nodes = True
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND"); bg.inputs["Color"].default_value = (0.0006, 0.0022, 0.0034, 1)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.012, 0.055, 0.07, 1); vol.inputs["Density"].default_value = 0.031
    vol.inputs["Anisotropy"].default_value = 0.6
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    # the cage has been down here before it was this cage: dark, pitted, rusted steel, never clean bars
    steel = mat("cage_steel", (0.055, 0.04, 0.03), 0.78, metal=0.7)
    snt_ = steel.node_tree; sb_ = next(n for n in snt_.nodes if n.type == "BSDF_PRINCIPLED")
    nz_ = snt_.nodes.new("ShaderNodeTexNoise"); nz_.inputs["Scale"].default_value = 9.0; nz_.inputs["Detail"].default_value = 8.0
    rp_ = snt_.nodes.new("ShaderNodeValToRGB")
    rp_.color_ramp.elements[0].position = 0.38; rp_.color_ramp.elements[0].color = (0.012, 0.011, 0.01, 1)
    rp_.color_ramp.elements[1].position = 0.7; rp_.color_ramp.elements[1].color = (0.07, 0.026, 0.01, 1)
    snt_.links.new(nz_.outputs[0], rp_.inputs["Fac"]); snt_.links.new(rp_.outputs["Color"], sb_.inputs["Base Color"])
    bp_ = snt_.nodes.new("ShaderNodeBump"); bp_.inputs["Strength"].default_value = 0.7
    snt_.links.new(nz_.outputs[0], bp_.inputs["Height"]); snt_.links.new(bp_.outputs["Normal"], sb_.inputs["Normal"])
    chain_m = mat("chain_steel", (0.2, 0.2, 0.19), 0.5, metal=0.95)
    suit = mat("wetsuit", (0.035, 0.04, 0.046), 0.3)
    glass = mat("mask", (0.01, 0.02, 0.025), 0.06, metal=0.6)
    yellow = mat("kit", (0.5, 0.36, 0.05), 0.5)
    bub = mat("bubble", (0.6, 0.85, 0.9), 0.08, emit=(0.4, 0.85, 0.95), strength=0.18)

    cage = build_cage(steel)
    ring_z = CH + 1.2
    break_z = ring_z + 0.215 * 5                              # five links stay on the cage
    lower = build_chain(chain_m, ring_z, break_z, "ChainLower", parent=cage)
    upper = build_chain(chain_m, break_z, 46.0, "ChainUpper", origin_z=46.0)
    upper["z0"] = 46.0
    d = DV.build(cage, lamp_color=LAMP_COLOR, lamp_energy=520.0)
    d["root"].location = (0.0, 0.12, -CH + 0.05); d["root"].scale = (1.12, 1.12, 1.12)      # feet on the floor grating
    # no bubbles anywhere in this clip (owner, 2026-12-19: "we definitely don't want bubbles"); bubbles() is kept unused

    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 27; cam.data.clip_start = 0.1; cam.data.clip_end = 400
    cam.location = (1.4, -7.8, 0.8)

    def light(name, kind, loc, aim, energy, color, **kw):
        ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = color
        for k, v in kw.items(): setattr(ld, k, v)
        ob = bpy.data.objects.new(name, ld); sc.collection.objects.link(ob); ob.location = loc; LP.look_at(ob, aim)
        return ob

    # the shaft the cage hangs in: the surface is somewhere far above; it barely reaches the floor
    key_l = light("Key", "SPOT", (2.5, 1.5, 30), (0, 0, 0), 520000, KEY_COLOR, spot_size=math.radians(30), spot_blend=0.75, shadow_soft_size=0.8)
    for f, e in ((1, 520000), (F_SNAP + 12, 520000), (F_IMPACT - 30, 90000), (F_IMPACT, 26000), (FRAMES, 20000)):   # the surface light gives out on the way down
        key_l.data.energy = e; key_l.data.keyframe_insert("energy", frame=f)
    light("Rim", "SPOT", (-14, 22, 16), (0, 0, 0), 60000, (0.18, 0.55, 0.7), spot_size=math.radians(40), spot_blend=0.8, shadow_soft_size=2.0)

    # ---- the trench, in the slot's own vocabulary: columnar basalt, steel, one cyan light
    floor_z = -DEPTH - CH - 0.25
    rock = LP.basalt()
    rng = np.random.default_rng(9)
    cols = LP.column_field(rng, -15, -4.6, -3, 17, 0.95, lambda x, y: floor_z + 6 + (-4.6 - x) * 5.2 + max(0, y - 6) * 0.8, 3.5)   # the cliff the cage falls past
    cols += LP.column_field(rng, -6, 16, 10, 22, 1.05, lambda x, y: floor_z + 1.0 + (y - 10) * 0.42 + max(0, x - 6) * 0.4, 0.8)     # low terrace behind the landing
    cols += LP.column_field(rng, 5.2, 15, -3, 8.5, 0.8, lambda x, y: floor_z + 0.4 + (x - 5.2) * 0.55, 0.5)                       # stubs to the right
    cols += LP.column_field(rng, -4.2, 4.6, 3.2, 8.5, 0.7, lambda x, y: floor_z + 0.15 + 0.12 * abs(x), 0.22)                     # rubble it comes to rest against
    LP.hex_columns("columns", rock, cols, floor_z - 4)
    LP.rock("floor", rock, (0, 12, floor_z - 6.6), (70, 60, 6.5), 23, 0.4, crag=0.3)

    # older cages: this has happened here before
    rust = mat("cage_rust", (0.09, 0.05, 0.03), 0.85, metal=0.5)
    for loc, rot in (((4.6, 4.2, floor_z + 0.75), (1.35, 0.25, 0.6)), ((-2.9, 7.4, floor_z + 0.55), (0.55, 1.25, -0.4)), ((8.5, 9.5, floor_z + 1.9), (0.2, -0.5, 1.3))):
        old = build_cage(rust); old.name = "OldCage"; old.location = loc; old.rotation_euler = Euler(rot)

    # the only colour down there besides the lamp: cold bioluminescence from behind the terrace, which is also what
    # shows the Leviathan when it crosses
    light("Biolume", "SPOT", (-6, 44, floor_z + 30), (0, 23, floor_z + 10), 300000, KEY_COLOR, spot_size=math.radians(70), spot_blend=0.9, shadow_soft_size=3.0)
    light("FloorGlow", "POINT", (9, 14, floor_z + 2.5), (0, 0, 0), 500, (0.2, 0.75, 0.85), shadow_soft_size=1.5)

    # silt: a cloud thrown up by the landing that spreads and thins
    bm = bmesh.new(); ball(bm, (0, 0, 0), 1.0, sub=3)
    silt_m = bpy.data.materials.new("silt"); silt_m.use_nodes = True
    snt = silt_m.node_tree
    for n in list(snt.nodes):
        if n.type == "BSDF_PRINCIPLED": snt.nodes.remove(n)
    sv = snt.nodes.new("ShaderNodeVolumePrincipled"); sv.inputs["Color"].default_value = (0.20, 0.19, 0.16, 1); sv.inputs["Density"].default_value = 0.0
    snt.links.new(sv.outputs["Volume"], next(n for n in snt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Volume"])
    silt = finish(bm, "Silt", silt_m); silt.location = (0.5, 0.3, floor_z + 0.6)
    for f, sc_, dens in ((F_IMPACT - 1, (0.4, 0.4, 0.2), 0.0), (F_IMPACT + 4, (2.6, 2.6, 1.1), 7.0), (F_IMPACT + 22, (5.5, 5.0, 2.2), 2.2), (FRAMES, (9.5, 8.5, 3.2), 0.45)):
        key(silt, f, scale=sc_)
        sv.inputs["Density"].default_value = dens; sv.inputs["Density"].keyframe_insert("default_value", frame=f)

    # the Leviathan: the game's own creature, far behind the terrace, crossing right to left once the silt starts to clear
    LP.PATH = [(62, 30, floor_z + 8), (40, 26, floor_z + 10.5), (20, 23.5, floor_z + 9.5), (0, 23, floor_z + 11), (-20, 24, floor_z + 9.5), (-42, 28, floor_z + 11), (-70, 38, floor_z + 9)]
    LP.WAVE_SIDE, LP.WAVE_UP, LP.WAVE_LEN = 1.2, 1.6, 26.0
    lev, snout, length = LP.build_creature()
    path = LP.build_path()
    mod = lev.modifiers.new("swim", "CURVE"); mod.object = path; mod.deform_axis = "POS_X"
    lev.location.x = 44.0 - snout; lev.keyframe_insert("location", index=0, frame=F_LEV)
    lev.location.x = 44.0 - snout + 15.0 * (FRAMES - F_LEV) / FPS; lev.keyframe_insert("location", index=0, frame=FRAMES)
    LP.linear(lev)

    # ...and before that, mid-fall, it goes by underneath: the first sight of it is from above, in the last of the surface light
    LP.PATH = [(-46, 2, -38), (-28, 4, -36), (-12, 5, -34.5), (2, 5.5, -35.5), (16, 5, -34), (32, 4, -36), (52, 2, -38)]
    LP.WAVE_SIDE, LP.WAVE_UP, LP.WAVE_LEN = 1.8, 0.6, 24.0
    lev2, snout2, _ = LP.build_creature()
    path2 = LP.build_path()
    mod2 = lev2.modifiers.new("swim", "CURVE"); mod2.object = path2; mod2.deform_axis = "POS_X"
    f_a, f_b = F_SNAP + 22, F_SNAP + 80
    lev2.location.x = 18.0 - snout2; lev2.keyframe_insert("location", index=0, frame=f_a)
    lev2.location.x = 18.0 - snout2 + 14.0 * (f_b - f_a) / FPS; lev2.keyframe_insert("location", index=0, frame=f_b)
    LP.linear(lev2)
    for f, hide in ((1, True), (f_a, False), (f_b + 1, True)):
        lev2.hide_render = hide; lev2.keyframe_insert("hide_render", frame=f)

    # marine snow through the whole height of the fall: it streaks upward once the camera starts down
    rng = np.random.default_rng(5); n = 1100
    c = np.stack([rng.uniform(-14, 14, n), rng.uniform(-9, 22, n), rng.uniform(floor_z, 12, n)], axis=1)
    bm = bmesh.new()
    for p, r in zip(c, rng.uniform(0.004, 0.012, n)):
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=float(r), matrix=Matrix.Translation(p))
    finish(bm, "Snow", mat("snow", (0.5, 0.8, 0.85), 0.6, emit=(0.45, 0.85, 0.9), strength=0.04), smooth=False)

    animate(cage, upper, d, cam)

    if o["debug"]:
        vol.inputs["Density"].default_value = 0.0
        bg.inputs["Color"].default_value = (0.05, 0.05, 0.05, 1)
        light("DebugSun", "SUN", (0, -10, 20), (0, 0, 0), 4.0, (1, 1, 1))
    return sc


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = dict(still=None, render=False, size=(1280, 720), samples=32, save=False, debug=False)
    i = 0
    while i < len(a):
        if a[i] == "--still": o["still"] = [int(v) for v in a[i + 1].split(",")]; i += 2
        elif a[i] == "--render": o["render"] = True; i += 1
        elif a[i] == "--size": o["size"] = tuple(int(v) for v in a[i + 1].split("x")); i += 2
        elif a[i] == "--samples": o["samples"] = int(a[i + 1]); i += 2
        elif a[i] == "--save": o["save"] = True; i += 1
        elif a[i] == "--debug": o["debug"] = True; i += 1
        else: raise SystemExit("unknown option " + a[i])
    sc = build(o)
    os.makedirs(OUT, exist_ok=True)
    json.dump(BEATS, open(os.path.join(OUT, "beats.json"), "w"), indent=1)
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGB"
    if o["save"]:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "cage_drop.blend"))
    for f in o["still"] or []:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(OUT, "still_%03d.png" % f)
        bpy.ops.render.render(write_still=True)
    if o["render"]:
        sc.render.filepath = os.path.join(OUT, "frames", "f_")
        bpy.ops.render.render(animation=True)
    print("DONE")


if __name__ == "__main__":
    main()
