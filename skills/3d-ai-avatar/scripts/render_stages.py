"""Staged look-dev renders: judge shape first, then skin, then reflections.

blender -b char.blend --python render_stages.py -- outdir [--stages clay,neutral,...]
        [--shots face,three_quarter,profile,eyes,body] [--samples 96] [--size 900] [--frame N] [--pose blink=1,smile=0.3]
blender -b char.blend --python render_stages.py -- renders/v02 --loop
        the five views of the confirmation loop: front, turned, closed (eyes), open (mouth), light (a second light)

Stages: clay     grey material, one hard side light: form, wrinkles, displacement
        neutral  white lights only: true skin colour, no coloured reflections
        studio   soft key + rim + gradient world: highlights and speculars
        avatar   large soft light near the lens and a point of light in both eyes, as export_live.py uses for a talking avatar
        rim      strong backlight: ears and nostrils must glow red (subsurface)
Also writes sheet.png with every render side by side. The .blend is left alone, unless --save FILE:
then a copy with the last camera, lights and render settings is written there, ready for F12.
"""
import argparse
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_common as ph  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("outdir")
ap.add_argument("--stages", default="clay,neutral,studio")
ap.add_argument("--shots", default="face,three_quarter")
ap.add_argument("--samples", type=int, default=192)
ap.add_argument("--size", type=int, default=900)
ap.add_argument("--frame", type=int)
ap.add_argument("--pose", default="")
ap.add_argument("--loop", action="store_true")
ap.add_argument("--engine", choices=("cycles", "eevee"), default="cycles")
ap.add_argument("--save")
a = ap.parse_args(ph.script_args())
os.makedirs(a.outdir, exist_ok=True)

sc = bpy.context.scene
if a.frame is not None:
    sc.frame_set(a.frame)
backend = ph.use_gpu(sc)
sc.cycles.samples = a.samples
sc.cycles.use_denoising = True
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"   # strands are thinner than a pixel; FAST smears them
sc.cycles.max_bounces = 12
sc.cycles.transparent_max_bounces = 64   # stacked hair cards turn black below this
sc.cycles.volume_bounces = 0
if a.engine == "eevee":
    sc.eevee.taa_render_samples = min(a.samples, 128)
    ids = [e.identifier for e in type(sc.render).bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in ids else "BLENDER_EEVEE_NEXT"
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in \
    [i.identifier for i in type(sc.view_settings).bl_rna.properties["look"].enum_items] else "None"
sc.render.image_settings.file_format = "PNG"

ph.reset_studio(sc)

body = ph.body_object()
co = ph.evaluated_coords(body)
H = co[:, 2].max()
eyes = [o for o in sc.objects if o.get("ph_role") in ("eyes", "eyeball")]
if eyes:
    ec = np.concatenate([ph.evaluated_coords(o) for o in eyes])
    eye = Vector(((ec[:, 0].min() + ec[:, 0].max()) / 2, ec[:, 1].min(), float(np.median(ec[:, 2]))))
else:                                    # imported character: eyes sit ~6.4 % below the crown
    near = co[co[:, 2] > H * 0.9]
    eye = Vector((float(np.median(near[:, 0])), near[:, 1].min(), H * 0.936))
face = eye + Vector((0, 0.03, -0.025))
ph.say(f"backend {backend}, height {H:.2f} m, eyes at {tuple(round(v, 3) for v in eye)}")


def aim(o, target):
    o.rotation_euler = (target - o.location).to_track_quat("-Z", "Y").to_euler()


cam = bpy.data.objects.new("ph_cam", bpy.data.cameras.new("ph_cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.clip_start = 0.01
SHOTS = {  # azimuth (deg, 0 = front, + = character's left), distance, lens, aim point, height, w/h
    "face": (0, 1.35, 120, face + Vector((0, 0, -0.01)), 0.0, 0.8),
    "three_quarter": (35, 1.35, 120, face + Vector((0, 0, -0.01)), 0.02, 0.8),
    "profile": (88, 1.4, 120, face + Vector((0, 0.05, -0.01)), 0.0, 0.8),
    "eyes": (14, 0.70, 180, eye, 0.0, 1.7),
    "mouth": (20, 0.70, 180, eye + Vector((0, 0, -0.07)), 0.0, 1.3),
    "ear": (75, 0.8, 100, face + Vector((0, 0.09, 0.0)), 0.0, 1.0),
    "body": (20, 6.0, 105, Vector((0, 0, H * 0.5)), 0.2, 0.55),
}


def place(shot):
    az, dist, lens, target, up, aspect = SHOTS[shot]
    r = ph.deg(az)
    cam.location = target + Vector((np.sin(r) * dist, -np.cos(r) * dist, up))
    cam.data.lens = lens
    aim(cam, target)
    cam.data.dof.use_dof = shot != "body"
    cam.data.dof.focus_distance = (cam.location - eye).length if shot != "body" else dist
    cam.data.dof.aperture_fstop = 22.0
    sc.render.resolution_x = int(a.size * aspect) if aspect <= 1 else a.size
    sc.render.resolution_y = a.size if aspect <= 1 else int(a.size / aspect)


world = bpy.data.worlds.new("ph_world")
sc.world = world
if world.node_tree is None:
    world.use_nodes = True
lights = []


def set_world(top, bottom, strength):
    nt = world.node_tree
    nt.nodes.clear()
    tc = ph.new_node(nt, "ShaderNodeTexCoord")
    sep = ph.new_node(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    m = ph.math_node(nt, "MULTIPLY_ADD", sep.outputs["Z"], 0.5)
    m.node.inputs[2].default_value = 0.5
    col = ph.mix_color(nt, (*bottom, 1), (*top, 1), m)
    bg = ph.new_node(nt, "ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    nt.links.new(col, bg.inputs["Color"])
    nt.links.new(bg.outputs[0], ph.new_node(nt, "ShaderNodeOutputWorld").inputs["Surface"])


def area(az, el, dist, size, power, color=(1, 1, 1)):
    ld = bpy.data.lights.new("ph_light", "AREA")
    ld.shape, ld.size, ld.energy, ld.color = "DISK", size, power, color
    o = bpy.data.objects.new("ph_light", ld)
    sc.collection.objects.link(o)
    r, e = ph.deg(az), ph.deg(el)
    o.location = face + Vector((np.sin(r) * np.cos(e), -np.cos(r) * np.cos(e), np.sin(e))) * dist
    aim(o, face)
    lights.append(o)


def light(stage):
    while lights:
        bpy.data.objects.remove(lights.pop(), do_unlink=True)
    sc.world = world
    if stage == "clay":
        set_world((0.03,) * 3, (0.02,) * 3, 1.0)
        area(62, 28, 1.6, 0.25, 26)
        area(-60, 5, 2.2, 1.5, 3)
    elif stage == "neutral":
        set_world((0.35,) * 3, (0.25,) * 3, 1.0)
        area(40, 35, 1.8, 0.7, 26)
        area(-45, 10, 2.2, 1.6, 9)
    elif stage == "studio":
        set_world((0.055, 0.06, 0.07), (0.02, 0.018, 0.017), 1.0)
        area(48, 38, 1.6, 0.55, 34, (1.0, 0.94, 0.87))
        area(-55, 8, 2.4, 1.6, 5, (0.86, 0.93, 1.0))
        area(-140, 18, 2.2, 0.9, 11, (0.9, 0.95, 1.0))   # low and wide: a hard high rim bleaches the crown
    elif stage == "avatar":
        before = set(sc.objects)
        ph.studio(sc, face, 1000, "avatar")
        lights.extend(o for o in sc.objects if o not in before)
    elif stage == "rim":
        set_world((0.01,) * 3, (0.01,) * 3, 1.0)
        area(158, 12, 1.5, 0.25, 60)
        area(-30, 10, 2.4, 1.6, 1.5)
    else:
        ph.fail(f"unknown stage {stage}")


clay = ph.new_material("ph_clay")
bs = ph.new_node(clay.node_tree, "ShaderNodeBsdfPrincipled")
bs.inputs["Base Color"].default_value = (0.42, 0.40, 0.38, 1)
bs.inputs["Roughness"].default_value = 0.55
clay.node_tree.links.new(bs.outputs[0], ph.new_node(clay.node_tree, "ShaderNodeOutputMaterial").inputs["Surface"])

rig = next((o for o in sc.objects if o.type == "ARMATURE" and "jaw_open" in o), None)
if (a.pose or a.loop) and rig is None:
    ph.fail("no face sliders in this file: run face_rig.py first")


def pose(values):
    """Set the face sliders for one picture, all others to 0."""
    for k in values:
        if k not in sliders:
            ph.fail(f"no slider '{k}'. There are: {', '.join(sliders)}")
    for k in sliders:
        rig[k] = float(values.get(k, 0.0))
    rig.update_tag()
    bpy.context.view_layer.update()


sliders = {k: rig[k] for k in rig.keys() if isinstance(rig[k], float) and rig.id_properties_ui(k).as_dict().get("max") == 1} if rig else {}
action = rig.animation_data.action if rig and rig.animation_data else None
if a.pose or a.loop:
    if action:
        rig.animation_data.action = None                        # keys would overwrite the pose at every frame
    pose({k: float(v) for k, v in (p.split("=") for p in a.pose.split(",") if p)})
LOOP = [("front", "avatar", "face", {}), ("turned", "avatar", "three_quarter", {}), ("closed", "avatar", "face", {"blink": 1}),
        ("open", "avatar", "face", {"jaw_open": .45, "lips_part": .3}), ("light", "neutral", "face", {})]
jobs = LOOP if a.loop else [(f"{s}_{shot}", s, shot, None) for s in a.stages.split(",") for shot in a.shots.split(",")]
done = []
layer = bpy.context.view_layer
if a.engine == "eevee":              # EEVEE draws hair at least a pixel wide, so 0.02 mm fuzz becomes white dots
    for o in ph.tagged("strands_fuzz"):
        o.hide_render = True
for name, stage, shot, face_pose in jobs:
    light(stage)
    if face_pose is not None:
        pose(face_pose)
    layer.material_override = clay if stage == "clay" else None
    # cards and hair have no meaning without their material
    hidden = [o for o in sc.objects if stage == "clay" and not o.hide_render and
              (o.type == "CURVES" or o.get("ph_role") in ("hair_cards", "brow_cards", "lash_cards", "cornea"))]
    for o in hidden:
        o.hide_render = True
    place(shot)
    p = os.path.join(os.path.abspath(a.outdir), name + ".png")
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    done.append(p)
    for o in hidden:
        o.hide_render = False
layer.material_override = None
if a.pose or a.loop:
    for k, v in sliders.items():
        rig[k] = v
    if action:
        rig.animation_data.action = action
if a.save:
    for o in ph.tagged("strands_fuzz"):
        o.hide_render = False
    ph.use_gpu(sc)
    sc.render.filepath = "//render_"
    if a.frame is not None:
        sc.frame_set(sc.frame_start)
    bpy.data.materials.remove(clay)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.save), compress=True)
    ph.say(f"saved with camera and lights: {a.save}")

imgs = []
for p in done:
    im = bpy.data.images.load(p)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    imgs.append(px.reshape(h, w, 4))
hmax = max(i.shape[0] for i in imgs)
row = [np.pad(i, ((hmax - i.shape[0], 0), (0, 6), (0, 0))) for i in imgs]
per = max(1, min(len(row), 4))
rows = [np.concatenate(row[i:i + per], axis=1) for i in range(0, len(row), per)]
wmax = max(r.shape[1] for r in rows)
sheet = np.concatenate([np.pad(r, ((6, 0), (0, wmax - r.shape[1]), (0, 0))) for r in reversed(rows)], axis=0)
sheet[..., 3] = 1
out = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
out.pixels.foreach_set(sheet.ravel())
out.filepath_raw = os.path.join(os.path.abspath(a.outdir), "sheet.png")
out.file_format = "PNG"
out.save()
ph.say(f"{len(done)} renders, sheet {out.filepath_raw}")
