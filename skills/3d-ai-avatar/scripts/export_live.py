"""Character -> pictures and moving shape for a live page in the browser, in the quality of the Cycles render.

blender -b char.blend --python export_live.py -- workdir [--camera NAME] [--light avatar|studio|file] [--samples 96] [--density 5]
then   python pack_live.py workdir ../my-page/avatar        (ordinary Python with numpy and opencv-python)

A browser cannot trace light through skin and hair 60 times a second, but it does not have to: about ten faces are rendered here once, and the page
lays them over the moving shape and blends between them. Skin, eyes, inside of the mouth, hair and clothes are separate layers, so the eyes can turn
behind the lids and the tongue behind the teeth. Finished pictures are skipped, so an interrupted run continues where it stopped. The .blend is not changed.

--camera     look through this camera; it decides the point of view, not the picture size. Default: straight in front at 1.5 m, as in playblast.py
--light      avatar: large soft light near the lens with a point of light in both eyes (default). studio: moodier, from the side. file: lights, world and colours of the file
--density    picture points per millimetre at the face. 5 is sharp on a 1440p screen; 3 for a quick try
--below      millimetres of body shown under the chin, default 260
--arms       relax (default: let the arms hang) or keep (as they are in the file)
--only       comma list of pictures to render, for example rest,A,hair. Default: all
ARKit heads and imported characters without our ph_role tags also need
--skin NAME  --eyes A,B  --mouth A,B,C (teeth, gums, tongue)  --hair A,B  --lashes A,B  --head OBJECT that turns the head  --mm 1000 (millimetres per unit)
Eyes that are part of the skin mesh must first be separated by material.
"""
import argparse
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perform_core as pc  # noqa: E402
import ph_common as ph  # noqa: E402
from live_states import INSIDE, STATES, TRUTH, full  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("out")
for n in ("--camera", "--skin", "--eyes", "--mouth", "--hair", "--lashes", "--head", "--only"):
    ap.add_argument(n)
ap.add_argument("--light", choices=("avatar", "studio", "file"), default="avatar")
ap.add_argument("--samples", type=int, default=96)
ap.add_argument("--density", type=float, default=5)
ap.add_argument("--below", type=float, default=260)
ap.add_argument("--arms", choices=("relax", "keep"), default="relax")
ap.add_argument("--mm", type=float, default=1000)
a = ap.parse_args(ph.script_args())
sc, dg = bpy.context.scene, bpy.context.evaluated_depsgraph_get
os.makedirs(a.out, exist_ok=True)
sc.frame_set(1)

# ---- which object is what ---------------------------------------------------------------------------------------------
shown = [o for o in sc.objects if o.type in ("MESH", "CURVES", "CURVE") and not o.hide_render and not o.name.startswith("WGT-")]
role = {o.name: str(o.get("ph_role") or "") for o in shown}


def named(arg, *roles):
    if arg:
        got = [bpy.data.objects.get(x.strip()) for x in arg.split(",")]
        if None in got:
            ph.fail(f"no object for one of: {arg}")
        return got
    return [o for o in shown if role[o.name] in roles]


SKIN = bpy.data.objects.get(a.skin) if a.skin else ph.body_object()
EYES, MOUTH = named(a.eyes, "eyes", "eyeball"), named(a.mouth, "teeth", "tongue")
LASHES, HAIR = named(a.lashes, "strands_lashes"), named(a.hair, "strands_scalp", "hair_cards")
if SKIN is None or not EYES:
    ph.fail("skin or eyes not found: give --skin and --eyes")
ON_SKIN = [o for o in shown if role[o.name] in ("strands_brows", "strands_fuzz", "strands_beard", "brow_cards") and o not in HAIR]
CLOTHES = [o for o in shown if o not in [SKIN, *EYES, *MOUTH, *LASHES, *HAIR, *ON_SKIN] and role[o.name] != "lash_cards"]
ph.say(f"skin {SKIN.name}; eyes {[o.name for o in EYES]}; mouth {[o.name for o in MOUTH]}; hair {[o.name for o in HAIR]}; other {[o.name for o in CLOTHES]}")

# ---- sliders -------------------------------------------------------------------------------------------------------------
rig = next((o for o in ph.tagged("rig") + [o for o in sc.objects if o.type == "ARMATURE"] if "lips_press" in o), None)
keys = SKIN.data.shape_keys
ark = {} if rig else {k.name.lower().replace("_l", "left").replace("_r", "right"): k.name for k in (keys.key_blocks if keys else [])}
if not rig and "jawopen" not in ark:
    ph.fail("no speech sliders: run make.py ... --from face, or use a head with ARKit shape keys")
for idb in (rig, keys, bpy.data.objects.get(a.head or "")):
    if idb and idb.animation_data and idb.animation_data.action:
        idb.animation_data.action = None
HEAD = bpy.data.objects.get(a.head) if a.head else None
turn0 = None
if HEAD:
    HEAD.rotation_mode, turn0 = "XYZ", list(HEAD.rotation_euler)
if ark:
    for k in keys.key_blocks:
        k.slider_max = max(k.slider_max, 2)


def relax_arms():
    """Rigs rest with the arms held out. On the page that looks like a doll, so let them hang. The .blend is not saved, nothing changes in the file."""
    arm = next((m.object for m in SKIN.modifiers if m.type == "ARMATURE" and m.object), None)
    for side, sg in (("L", 1), ("R", -1)):
        names = ("upper_arm_fk." + side, "upperarm01." + side, "upperarm_" + side.lower(), "mixamorig:" + ("Left" if sg > 0 else "Right") + "Arm", "upper_arm." + side)
        b = next((arm.pose.bones[n] for n in names if n in arm.pose.bones), None) if arm else None
        if b is None:
            return ph.say("arms: no arm bones known here, they stay as they are")
        sw = arm.pose.bones.get("upper_arm_parent." + side)
        if sw and "IK_FK" in sw:
            sw["IK_FK"] = 1.0
            arm.update_tag()
            bpy.context.view_layer.update()
        M = (arm.matrix_world @ b.matrix).copy()
        now = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
        want = Vector((math.copysign(0.20, now.x), 0.04, -1)).normalized()
        if now.angle(want) > 0.05:
            turn = now.rotation_difference(want).to_matrix().to_4x4()
            b.matrix = arm.matrix_world.inverted() @ Matrix.Translation(M.translation) @ turn @ Matrix.Translation(-M.translation) @ M
            bpy.context.view_layer.update()


if a.arms == "relax":
    relax_arms()


def put(K):
    for k, v in K.items():
        if k in ("head_nod", "head_roll", "head_yaw") and not rig:
            if HEAD:
                i = ("head_nod", "head_roll", "head_yaw").index(k)
                HEAD.rotation_euler[i] = turn0[i] + math.radians(v)
        elif rig:
            rig[k] = float(v)
        elif k in ark:
            keys.key_blocks[ark[k]].value = v
    if rig:
        rig.update_tag()
    bpy.context.view_layer.update()


Z = {k: np.zeros(1) for k in full({})}
NAMES = list(pc.sliders(Z, np.zeros(1), np.zeros(1), 1)) if rig else [k for k in pc.arkit(Z, np.zeros(1), np.zeros(1), 1) if k in ark] + (["head_yaw", "head_nod", "head_roll"] if HEAD else [])
OTHER = [k for k in ("jaw_side", "blink_L", "blink_R", "frown", "sneer", "eyes_wide", "brow_knit", "brow_sad", "brow_L", "brow_R") if rig and k in rig]
put({**{k: 0 for k in NAMES + OTHER}, **{k: 0 for k in ark if k.startswith(("eye", "mouth", "jaw", "brow", "cheek", "nose"))}})


def coords(o):
    """World positions in millimetres of the finished mesh or of the strand points."""
    ev = o.evaluated_get(dg())
    if o.type == "CURVES":
        p = np.empty(len(ev.data.points) * 3, np.float32)
        ev.data.points.foreach_get("position", p)
        M = np.array(ev.matrix_world)
        return (p.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]) * a.mm
    return ph.evaluated_coords(o) * a.mm


def triangles(o):
    me = o.evaluated_get(dg()).to_mesh()
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    o.evaluated_get(dg()).to_mesh_clear()
    return t.reshape(-1, 3)


# ---- the lens -------------------------------------------------------------------------------------------------------------------
E = np.concatenate([coords(o) for o in EYES])
eye = np.array([np.median(E[:, 0]), E[:, 1].min(), np.median(E[:, 2])])
cam = bpy.data.objects.new("ph_playcam", bpy.data.cameras.new("ph_playcam"))
sc.collection.objects.link(cam)
if a.camera:
    src = bpy.data.objects.get(a.camera) or ph.fail(f"no camera named {a.camera}")
    cam.matrix_world = src.matrix_world
else:
    cam.location, cam.rotation_euler = Vector(eye / a.mm) + Vector((0, -1500 / a.mm, -20 / a.mm)), (math.pi / 2, 0, 0)
bpy.context.view_layer.update()
sc.camera, cam.data.clip_start, cam.data.sensor_width, cam.data.sensor_fit = cam, 10 / a.mm, 36, "HORIZONTAL"
CM = np.array(cam.matrix_world)
CR, CT = CM[:3, :3] / np.linalg.norm(CM[:3, :3], axis=0), CM[:3, 3] * a.mm
to_cam = lambda p: ((p - CT) @ CR) * [1, 1, -1]  # noqa: E731    right, up, distance
dist = float(to_cam(eye[None])[0, 2])
F = a.density * dist                                                     # picture point = F * right / distance
lens_dir = (CT - eye) / np.linalg.norm(CT - eye)


def picture(p):
    q = to_cam(p)
    return F * q[:, :2] / q[:, 2:], q[:, 2]


# ---- jaw and lips of this character ----------------------------------------------------------------------------------------------
subs = [m for o in [SKIN, *MOUTH] for m in o.modifiers if m.type in ("SUBSURF", "MULTIRES")]
masks = [m for m in SKIN.modifiers if m.type == "MASK"]
for m in subs + masks:
    m.show_viewport = False
JAW = "jaw_open" if rig else "jawopen"
rest0 = coords(SKIN)
put({JAW: 1})
pairs = ph.lip_pairs(rest0, coords(SKIN))
put({JAW: 0})
if not len(pairs):
    ph.fail("could not find the lip line: does the jaw slider open the mouth? Wrong scale? See --mm")
gap = lambda c: (c[pairs[:, 0], 2] - c[pairs[:, 1], 2]) - (rest0[pairs[:, 0], 2] - rest0[pairs[:, 1], 2])  # noqa: E731
put({JAW: 1})
k_jaw = float(np.clip(34.3 / max(gap(coords(SKIN)).max(), 1), .4, 2.5))
put({JAW: 0})
gaps = {}
if ark:
    for k in NAMES:
        if not k.startswith("head"):
            put({k: 1})
            gaps[k] = [round(float(x), 3) for x in gap(coords(SKIN))]
            put({k: 0})
lip = rest0[pairs[len(pairs) // 2]].mean(0)
for m in masks + subs:
    m.show_viewport = True
for m in subs:
    if m.type == "SUBSURF":
        m.levels = 1


def pose(c):
    """Core values -> sliders of this character, with the eyes on the lens."""
    c = {k: np.array([v]) for k, v in full(c).items()}
    ax, ay = pc.look_angles(lens_dir, c["yaw"][0], c["nod_down"][0], c["roll"][0])
    ax, ay = ax + c["gaze_x"], ay + c["gaze_y"]
    if rig:
        K = pc.sliders(c, ax, ay, k_jaw)
    else:
        K = pc.arkit(c, ax, ay, k_jaw)
        if "mouthclose" in gaps:
            K["mouthclose"] = pc.close_lips(K, c["seal"], gaps)
        K.update(head_yaw=c["yaw"], head_nod=c["nod_down"], head_roll=c["roll"])
    return {k: float(np.ravel(v)[0]) for k, v in K.items()}


# ---- shape: resting points, and for every slider how each point moves (straight part and bend) -------------------------------------
GEO = {"skin": [SKIN], "eyes": EYES, "mouth": MOUTH, "lashes": LASHES}
SPAN = {"jaw_open": .5, "purse": .7, "lips_funnel": .15, "lips_stretch": .6, "smile": .6, "lips_part": .25, "lip_up": .2, "lips_press": .4, "tongue_up": 1, "blink": 1, "squint": .2,
        "brow_lift": .4, "gaze_x": .3, "gaze_y": .3, "head_turn": .14, "head_nod": .22, "head_tilt": .22,
        "jawopen": .5, "mouthpucker": .85, "mouthclose": 1.2, "head_yaw": 8, "head_roll": 6}
SIGNED = ("gaze_x", "gaze_y", "head_turn", "head_nod", "head_tilt", "head_yaw", "head_roll")
snap = lambda: {g: np.concatenate([coords(o) for o in L]) if L else np.zeros((0, 3)) for g, L in GEO.items()}  # noqa: E731
t0 = time.time()
base = snap()
geo, meta = {}, {}
for g, L in GEO.items():
    geo[g + "|V"] = (base[g] - CT) @ CR * [1, 1, -1]
    if g != "lashes":
        T, n = [], 0
        for o in L:
            T.append(triangles(o) + n)
            n += len(coords(o))
        geo[g + "|T"] = np.concatenate(T) if T else np.zeros((0, 3), int)
for o in LASHES:
    if o.type != "CURVES":
        ph.fail(f"lashes must be hair curves, {o.name} is {o.type}. Leave --lashes away and they stay in the skin picture")
if LASHES:
    ln, rad = [], []
    for o in LASHES:
        d = o.evaluated_get(dg()).data
        r = np.empty(len(d.points), np.float32)
        s = np.array([c.first_point_index for c in d.curves] + [len(d.points)])
        d.points.foreach_get("radius", r)
        ln.append(np.diff(s))
        rad.append(r * a.mm)
    geo["lashes|len"], geo["lashes|r"] = np.concatenate(ln), np.concatenate(rad)
MOVES = {}
for k in NAMES:
    signed = k in SIGNED
    m = 6. if k == "head_nod" and not rig else SPAN.get(k, 1.0)
    put({k: m})
    f = snap()
    put({k: -m if signed else m / 2})
    h = snap()
    put({k: 0})
    MOVES[k] = {}
    for g in GEO:
        x, y = (f[g] - base[g]) @ CR * [1, 1, -1], (h[g] - base[g]) @ CR * [1, 1, -1]
        A, B = ((x - y) / (2 * m), (x + y) / (2 * m * m)) if signed else ((4 * y - x) / m, (2 * x - 4 * y) / (m * m))
        MOVES[k][g] = (A, B)
        geo[f"{g}|A|{k}"], geo[f"{g}|B|{k}"] = A.astype(np.float32), B.astype(np.float32)
poses, off = {}, {}
for nm, c in {**STATES, **TRUTH}.items():                                   # the true shape in every pose, and how far the page's simple sum is from it
    K = poses[nm] = pose(c)
    put(K)
    s = snap()
    for g in GEO:
        q = (s[g] - CT) @ CR * [1, 1, -1]
        if g != "lashes":
            geo[f"{g}|S|{nm}"] = q.astype(np.float32)
        if len(q):
            guess = geo[g + "|V"] + sum(MOVES[k][g][0] * v + MOVES[k][g][1] * v * v for k, v in K.items() if k in MOVES and v)
            off[nm] = max(off.get(nm, 0), float(np.percentile(np.linalg.norm(guess - q, axis=1), 99.9)))
put(poses["rest"])
ph.say(f"shape: {len(base['skin'])} skin points, {len(NAMES)} sliders, {time.time() - t0:.0f} s. Largest error of the simple sum in mm: " + ", ".join(f"{k} {v:.1f}" for k, v in off.items()))

# ---- what is in the picture ------------------------------------------------------------------------------------------------------------
p, d = picture(coords(SKIN))
hair = [picture(coords(o))[0] for o in HAIR if o.type in ("CURVES", "MESH")]
P_lip, P_eye = picture(lip[None])[0][0], picture(eye[None])[0][0]
chin = P_lip[1] - 45 * a.density
top = max([p[:, 1].max()] + [np.percentile(h[:, 1], 99.9) for h in hair]) + 25 * a.density
bottom = chin - a.below * a.density
half = max(abs(np.percentile(p[p[:, 1] > bottom][:, 0], [0, 100]) - P_eye[0]).max() + 20 * a.density, .62 * (top - bottom))
half = min(half, .9 * (top - bottom))
FRAME = [P_eye[0] - half, bottom, P_eye[0] + half, top]
hd = MOVES["head_turn" if rig else "head_yaw"]["skin"][0] if (rig or HEAD) else np.zeros_like(base["skin"])
mv = np.linalg.norm(hd, axis=1)
mv = mv / max(np.percentile(mv, 99), 1e-9) if mv.max() > 0 else (coords(SKIN)[:, 2] > lip[2] - 90).astype(float)
geo["skin|w"] = np.clip(mv, 0, 1).astype(np.float32)                        # 1 on the head, 0 where a turning head no longer moves the skin
box = lambda q, m: [q[:, 0].min() - m, q[:, 1].min() - m, q[:, 0].max() + m, q[:, 1].max() + m]  # noqa: E731
clip = lambda b: [max(b[0], FRAME[0]), max(b[1], FRAME[1]), min(b[2], FRAME[2]), min(b[3], FRAME[3])]  # noqa: E731
D = a.density
CROPS = {"skin": clip(box(p[mv > .02], 6 * D)), "eyes": box(picture(np.concatenate([coords(o) for o in EYES]))[0], 3 * D),
         "mouth": [P_lip[0] - 36 * D, P_lip[1] - 34 * D, P_lip[0] + 36 * D, P_lip[1] + 18 * D], "hair": FRAME, "body": FRAME, "front": FRAME, "all": FRAME}
if HAIR:
    h = np.concatenate(hair)
    CROPS["hair"] = clip([np.percentile(h[:, 0], .05) - 5 * D, np.percentile(h[:, 1], .05) - 5 * D, np.percentile(h[:, 0], 99.95) + 5 * D, h[:, 1].max() + 5 * D])
SCALE = {"skin": 1, "eyes": 1.25, "mouth": 1, "hair": .8, "body": .5, "front": .5, "all": 1}
s_, h_ = CROPS["skin"], CROPS["hair"]
CROPS["all"] = clip([min(s_[0], h_[0]) if HAIR else s_[0], s_[1], max(s_[2], h_[2]) if HAIR else s_[2], max(s_[3], h_[3]) if HAIR else s_[3]])      # the finished render for the check: head and neck at full size

# ---- light -----------------------------------------------------------------------------------------------------------------------------------
if a.light != "file":
    for o in list(sc.objects):
        if o.type == "LIGHT":
            o.hide_render = True
    ph.studio(sc, Vector(eye / a.mm) + Vector((0, 30, -25)) / a.mm, a.mm, a.light)
ph.use_gpu(sc)
cy = sc.cycles
cy.samples, cy.use_denoising, cy.denoiser, cy.denoising_input_passes, cy.denoising_prefilter = a.samples, True, "OPENIMAGEDENOISE", "RGB_ALBEDO_NORMAL", "ACCURATE"
cy.max_bounces, cy.transparent_max_bounces, cy.use_animated_seed, cy.film_transparent_glass = 12, 64, False, False
r = sc.render
r.film_transparent, r.use_persistent_data, r.resolution_percentage, r.use_border = True, True, 100, False
r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = "PNG", "RGBA", "8"
only = set(a.only.split(",")) if a.only else None
was = {o.name: o.visible_camera for o in shown}


def see(objs, cut=()):
    """Only these reach the lens; the rest still throws light and shadow. `cut` is stamped out of the picture."""
    for o in shown:
        o.visible_camera = was[o.name] and (o in objs or o in cut)
        o.is_holdout = o in cut


pics = {}


def shoot(nm, crop, zoom=None):
    x0, y0, x1, y1 = CROPS[crop]
    z = zoom or SCALE[crop]
    w, h = int(math.ceil((x1 - x0) * z / 2)) * 2, int(math.ceil((y1 - y0) * z / 2)) * 2
    CROPS[crop] = [x0, y0, x0 + w / z, y0 + h / z]
    x1, y1 = CROPS[crop][2:]
    pics[nm] = crop
    f = os.path.join(os.path.abspath(a.out), nm + ".png")
    if os.path.exists(f) or (only and nm not in only):
        return
    r.resolution_x, r.resolution_y = w, h
    cam.data.lens = 36 * F / (x1 - x0)
    cam.data.shift_x, cam.data.shift_y = (x0 + x1) / 2 / (x1 - x0), (y0 + y1) / 2 / (x1 - x0)
    t = time.time()
    r.filepath = os.path.join(os.path.abspath(a.out), "_part.png")
    bpy.ops.render.render(write_still=True)
    os.replace(r.filepath, f)
    ph.say(f"picture {nm} {w}x{h}, {time.time() - t:.0f} s")


everything = [o for o in shown]
put(poses["rest"])
see([SKIN, *ON_SKIN, *CLOTHES], cut=())
shoot("body", "body")
see(CLOTHES, cut=[SKIN])
shoot("front", "front")
if HAIR:
    see(HAIR, cut=[SKIN, *CLOTHES])
    shoot("hair", "hair")
see(EYES)
shoot("eyes", "eyes")
hidden = [(o, o.hide_render) for o in shown if o not in EYES]      # once more without a face around them: light on the whole ball. The first picture divided by this one is the shadow of the lids
for o, _ in hidden:
    o.hide_render = True
shoot("eyes_free", "eyes")
for o, h in hidden:
    o.hide_render = h
if LASHES:                                                         # only to measure how light the lashes really look, the page draws them hair by hair
    see(LASHES, cut=[SKIN, *EYES])
    shoot("lashes", "eyes")
extra = [] if LASHES else [o for o in shown if role[o.name] == "lash_cards"]
for nm in STATES:
    put(poses[nm])
    see([SKIN, *ON_SKIN, *EYES, *MOUTH, *extra])
    shoot("skin_" + nm, "skin")
if MOUTH:
    for nm in INSIDE:
        put(poses[nm])
        see(MOUTH)
        shoot("mouth_" + nm, "mouth")
for nm in TRUTH:
    put(poses[nm])
    see(everything)
    shoot(nm, "all")
np.savez(os.path.join(a.out, "shape.npz"), **geo)
json.dump({"kind": "sliders" if rig else "arkit", "k_jaw": k_jaw, "gaps": gaps, "names": NAMES, "poses": poses, "states": {k: full(v) for k, v in {**STATES, **TRUTH}.items()}, "F": F, "distance": dist,
           "density": D, "to": lens_dir.tolist(), "frame": FRAME, "crops": CROPS, "pictures": pics, "lip": to_cam(lip[None])[0].tolist(), "eye": to_cam(eye[None])[0].tolist(),
           "error_mm": off}, open(os.path.join(a.out, "live.json"), "w", encoding="utf-8"), indent=1)
ph.say(f"done: {a.out}. Next: python pack_live.py {a.out} <page>/avatar")
