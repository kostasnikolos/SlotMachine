"""
lure_shot.py - the Leviathan's lure as a still, rendered on black for a screen blend over the reels.

A stand-in until the painted `lev_lure` exists (prompt: scripts/ai/prompts/p3_leviathan_hero.json, job lev_lure; the
Gemini API key has no image quota, so the painting comes from the Gemini app). Same file name, same framing: the bulb
sits at BULB_Y of the height, the stalk runs out of the top edge, the lower third is black.

  blender -b --python scripts/blender/lure_shot.py            -> generated/blender/lure/lure.png  (900x1400)
  ffmpeg -y -i generated/blender/lure/lure.png -q:v 3 slot_engine/static/canvas/assets/hero/lev_lure.jpg
"""
import math
import os
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import leviathan_pass as LP  # noqa: E402

OUT = os.path.join(LP.ROOT, "generated", "blender", "lure")
CYAN = (0.25, 0.88, 0.82)          # Biolume #3FE0D0


def emit_mat(name, color, strength, rough=0.4):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Emission Color"].default_value = (*color, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def bulb_material():
    """A translucent sac lit from inside: bright core, darker veins, a wet skin."""
    m = bpy.data.materials.new("lure_bulb"); m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.02, 0.10, 0.10, 1); b.inputs["Roughness"].default_value = 0.18
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.feature = "DISTANCE_TO_EDGE"; vor.inputs["Scale"].default_value = 3.6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.0, 0.03, 0.035, 1)      # the veins
    ramp.color_ramp.elements[1].position = 0.34; ramp.color_ramp.elements[1].color = (0.10, 0.55, 0.52, 1)
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35                     # brighter facing the eye
    mix = nt.nodes.new("ShaderNodeMixRGB"); mix.blend_type = "MULTIPLY"; mix.inputs[0].default_value = 0.8
    inv = nt.nodes.new("ShaderNodeInvert")
    nt.links.new(lw.outputs["Facing"], inv.inputs["Color"])
    nt.links.new(ramp.outputs["Color"], mix.inputs[1]); nt.links.new(inv.outputs["Color"], mix.inputs[2])
    nt.links.new(mix.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 2.6
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.5
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def tube_along(bm, pts, r0, r1, seg=8):
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        ra = r0 + (r1 - r0) * i / (len(pts) - 1); rb = r0 + (r1 - r0) * (i + 1) / (len(pts) - 1)
        d = b - a
        m = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=ra, radius2=rb, depth=d.length, matrix=m)
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rb, matrix=Matrix.Translation(b))


def obj(bm, name, mat, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), smooth)); me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    return ob


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try: sc.render.engine = eng; break
        except TypeError: continue
    sc.render.resolution_x, sc.render.resolution_y = 900, 1400
    for k, v in dict(taa_render_samples=96, use_raytracing=True, use_volumetric_shadows=True, volumetric_tile_size="2",
                     volumetric_samples=128, volumetric_start=0.2, volumetric_end=60.0).items():
        try: setattr(sc.eevee, k, v)
        except Exception: pass
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try: sc.view_settings.look = look; break
        except Exception: pass
    w = bpy.data.worlds.new("black"); sc.world = w; w.use_nodes = True
    nt = w.node_tree
    next(n for n in nt.nodes if n.type == "BACKGROUND").inputs["Color"].default_value = (0, 0, 0, 1)
    vol = nt.nodes.new("ShaderNodeVolumePrincipled"); vol.inputs["Color"].default_value = (0.02, 0.09, 0.09, 1)
    vol.inputs["Density"].default_value = 0.05; vol.inputs["Anisotropy"].default_value = 0.4
    nt.links.new(vol.outputs["Volume"], next(n for n in nt.nodes if n.type == "OUTPUT_WORLD").inputs["Volume"])

    # the bulb: a sac, slightly pear-shaped and uneven
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
    for v in bm.verts:
        d = v.co.normalized()
        k = 1 + 0.07 * noise.noise(d * 2.3) + 0.03 * noise.noise(d * 7.0)
        v.co = Vector((d.x * k * 0.52, d.y * k * 0.52, d.z * k * (0.66 if d.z < 0 else 0.5)))
    bulb = obj(bm, "Bulb", bulb_material())
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.2)                 # the light inside it
    obj(bm, "Core", emit_mat("lure_core", (0.75, 1.0, 0.96), 40.0)).location = (0, -0.36, -0.05)   # close under the skin, so it reads as a hot spot
    ld = bpy.data.lights.new("LureLight", "POINT"); ld.color = CYAN; ld.energy = 900; ld.shadow_soft_size = 0.5
    lo = bpy.data.objects.new("LureLight", ld); sc.collection.objects.link(lo); lo.location = (0, -0.2, 0)

    # the stalk: bony, jointed, coming down out of the dark with a slight S, barbs at the joints
    rng = np.random.default_rng(4)
    pts = [(0.0, 0.0, 0.5)]
    for i in range(1, 15):
        z = 0.5 + i * 0.62
        pts.append((0.32 * math.sin(i * 0.55) + 0.02 * i, 0.5 * (i / 14) ** 2 * 3.0, z))
    bm = bmesh.new(); tube_along(bm, pts, 0.07, 0.16)
    for i in range(1, 14):
        p = Vector(pts[i]); ang = rng.uniform(0, 6.28)
        tip = p + Vector((0.3 * math.cos(ang), 0.1 * math.sin(ang), -0.22))
        tube_along(bm, [p, tip], 0.035, 0.004, seg=5)
    stalk_m = bpy.data.materials.new("stalk"); stalk_m.use_nodes = True
    sb = next(n for n in stalk_m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    sb.inputs["Base Color"].default_value = (0.03, 0.045, 0.045, 1); sb.inputs["Roughness"].default_value = 0.35
    obj(bm, "Stalk", stalk_m)

    # filaments trailing under the bulb: hair-thin, glowing less toward the tip
    bm = bmesh.new()
    for i in range(9):
        a = i / 9 * 6.28 + rng.uniform(-0.2, 0.2); r = rng.uniform(0.08, 0.3)
        x, y, z = r * math.cos(a), r * math.sin(a), -0.55
        f = [(x, y, z)]
        for j in range(1, 9):
            x += rng.normal(0, 0.05) + 0.03 * math.sin(j + i); y += rng.normal(0, 0.03); z -= rng.uniform(0.14, 0.26)
            f.append((x, y, z))
        tube_along(bm, f, 0.014, 0.002, seg=5)
    obj(bm, "Filaments", emit_mat("filament", CYAN, 0.9))

    # the stalk is read by a cold rim from behind and by its own photophores; whatever it hangs from stays in the dark
    rl = bpy.data.lights.new("Rim", "SPOT"); rl.color = (0.2, 0.6, 0.62); rl.energy = 9000; rl.spot_size = math.radians(40); rl.spot_blend = 0.8
    ro = bpy.data.objects.new("Rim", rl); sc.collection.objects.link(ro); ro.location = (-5, 7, 9); LP.look_at(ro, (0, 0, 4))
    bm = bmesh.new()
    for i in range(2, 14):
        p = Vector(pts[i]) + Vector((0, -0.12, 0))
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.03 + 0.012 * (i % 3), matrix=Matrix.Translation(p))
    obj(bm, "Photophores", emit_mat("photophore", CYAN, 14.0))

    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 50; cam.location = (0, -13.5, 1.2); LP.look_at(cam, (0.15, 0, 1.25))
    os.makedirs(OUT, exist_ok=True)
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGB"
    sc.render.filepath = os.path.join(OUT, "lure.png")
    bpy.ops.render.render(write_still=True)
    print("WROTE", sc.render.filepath)


if __name__ == "__main__":
    main()
