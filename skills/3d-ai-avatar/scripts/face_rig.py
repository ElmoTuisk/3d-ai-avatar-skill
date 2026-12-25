"""Face sliders for an MPFB character: expressions, jaw, gaze, head, live wrinkles.

blender -b char.blend --python face_rig.py -- out.blend [--demo] [--strength 1.0]

The sliders are custom properties of the rig object (Object Properties > Custom Properties), so
they can be keyframed: rig.keyframe_insert('["smile"]', frame=12). They drive shape keys made from
MakeHuman's expression targets, the jaw, eye and head bones, and the wrinkle values that skin.py
reads. --demo keys a ten second acting test that exercises every slider.
"""
import argparse
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_common as ph  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--demo", action="store_true")
ap.add_argument("--strength", type=float, default=1.0, help="scale of every expression shape")
a = ap.parse_args(ph.script_args())

SLIDERS = {  # name: (min, what it does); every maximum is 1
    "smile": (0, "mouth corners up, cheeks tighten the eyes"), "frown": (0, "mouth corners down"),
    "jaw_open": (0, "opens the jaw"), "jaw_side": (-1, "+ is the character's left"),
    "purse": (0, "lips forward and narrow"), "lips_part": (0, "lips open, teeth stay closed"), "sneer": (0, "nose wrinkles up"),
    "lips_press": (0, "lips pressed together: M, B, P"), "lips_stretch": (0, "corners back: I, E"), "lips_funnel": (0, "open and forward: O, SH"),
    "lip_up": (0, "upper lip up: F, V"), "tongue_up": (0, "tongue tip behind the upper teeth: T, L, N"),
    "blink": (0, "both eyes"), "blink_L": (0, "left eye"), "blink_R": (0, "right eye"),
    "squint": (0, "narrowed eyes"), "eyes_wide": (0, "lids up"),
    "gaze_x": (-1, "+ is the character's left"), "gaze_y": (-1, "+ is up"),
    "brow_lift": (0, "both brows up"), "brow_knit": (0, "brows together and down"), "brow_sad": (0, "inner ends up"),
    "brow_L": (-1, "left brow up or down"), "brow_R": (-1, "right brow up or down"),
    "head_turn": (-1, "+ is the character's left"), "head_nod": (-1, "+ is up"), "head_tilt": (-1, "+ is the left shoulder"),
}
SHAPES = {}   # target: expression over slider names, simple enough to run without script permission
for s, S_ in (("left", "L"), ("right", "R")):
    SHAPES.update({
        f"eye-{s}-closure": f"min(1, blink + blink_{S_})",
        f"eye-{s}-slit": f"min(1, squint + 0.15 * smile) * (1 - min(1, blink + blink_{S_}))",
        f"eye-{s}-opened-up": f"eyes_wide * (1 - min(1, blink + blink_{S_}))",
        f"eyebrows-{s}-up": f"min(1, brow_lift + max(0, brow_{S_}))",
        f"eyebrows-{s}-down": f"min(1, 0.8 * brow_knit + max(0, -brow_{S_}))",
        f"eyebrows-{s}-inner-up": "brow_sad",
        f"nose-{s}-elevation": "sneer",
    })
SHAPES.update({"mouth-corner-puller": "smile", "mouth-depression": "frown", "mouth-pursing": "purse",
               "mouth-part-later": "lips_part", "nose-compression": "0.4 * sneer", "mouth-compression": "lips_press",
               "mouth-retraction": "lips_stretch", "mouth-protusion": "lips_funnel", "mouth-elevation": "lip_up"})
WRINKLES = {"ph_wr_brow": "min(1, brow_lift + 0.6 * brow_sad + 0.3 * max(0, brow_L) + 0.3 * max(0, brow_R))",
            "ph_wr_frown": "min(1, brow_knit + 0.4 * brow_sad)",
            "ph_wr_squint": "min(1, squint + 0.7 * smile + 0.2 * blink)"}

body = ph.body_object()
rigs = ph.tagged("rig")
if not rigs:
    ph.fail("no rig: run finish_rig.py first, or build without --scan-fit-pending")
rig = rigs[0]
if body.data.shape_keys and any(k.name.startswith("PH ") for k in body.data.shape_keys.key_blocks):
    ph.fail("this character already has face sliders")
S = ph.mpfb_services()
T = S["TargetService"]
units = os.path.join(S["LocationService"].get_mpfb_data("targets"), "expression", "units", body.get("ph_race", "caucasian"))
if not os.path.isdir(units):
    ph.fail(f"expression targets missing: {units}")

for n, (lo, tip) in SLIDERS.items():
    rig[n] = 0.0
    rig.id_properties_ui(n).update(min=lo, max=1.0, soft_min=lo, soft_max=1.0, default=0.0, description=tip)


def drive(fcurve, expr):
    d = fcurve.driver
    d.type = "SCRIPTED"
    import re
    for n in sorted(set(re.findall(r"[a-z_]+(?:_[LR])?\b", expr)) & set(SLIDERS)):
        v = d.variables.new()
        v.name = n
        v.targets[0].id = rig
        v.targets[0].data_path = f'["{n}"]'
    d.expression = expr


# shape keys --------------------------------------------------------------------
before = ph.shape_coords(body, world=False)
for t, expr in SHAPES.items():
    p = os.path.join(units, t + ".target.gz")
    if not os.path.isfile(p):
        ph.fail(f"missing {p}")
    T.load_target(body, p, weight=0.0, name="PH " + t)
keys = body.data.shape_keys.key_blocks
for t, expr in SHAPES.items():
    kb = keys["PH " + t]
    kb.slider_max = 1.5
    drive(kb.driver_add("value"), expr if a.strength == 1 else f"{a.strength} * ({expr})")
moved = np.abs(ph.shape_coords(body, world=False) - before).max()
if moved > 1e-5:
    ph.fail(f"the neutral face moved by {moved * 1000:.2f} mm")
for n, expr in WRINKLES.items():
    if n not in body:
        body[n] = 0.0
    drive(body.driver_add(f'["{n}"]'), expr)


# bones ---------------------------------------------------------------------------
def bone(*names):
    for n in names:
        for b in rig.pose.bones:
            if b.name == n or b.name.split(":")[-1] == n:
                return b
    return None


def rotate(pb, world_axis, degrees, expr):
    """Drive the local rotation channel that matches a world axis best."""
    if pb is None:
        return False
    pb.rotation_mode = "XYZ"
    v = pb.bone.matrix_local.to_3x3().inverted() @ Vector(world_axis)
    i = max(range(3), key=lambda k: abs(v[k]))
    drive(pb.driver_add("rotation_euler", i), f"{ph.deg(degrees) * (1 if v[i] > 0 else -1):.5f} * {expr}")
    return True


got = []
head = bone("head", "Head")
if rotate(head, (0, 0, 1), 55, "head_turn") and rotate(head, (-1, 0, 0), 28, "head_nod") and rotate(head, (0, 1, 0), 24, "head_tilt"):
    got.append(head.name)
jaw = bone("jaw_master", "jaw", "Jaw")
if rotate(jaw, (1, 0, 0), 20, "jaw_open") and rotate(jaw, (0, 0, 1), 5, "jaw_side"):
    got.append(jaw.name)
else:   # rigs without a jaw bone: fall back to the painted shape, teeth stay put
    T.load_target(body, os.path.join(units, "mouth-open.target.gz"), weight=0.0, name="PH mouth-open")
    drive(keys["PH mouth-open"].driver_add("value"), "jaw_open")
common = bone("eye_common")
if common:
    eyes = [b for b in rig.pose.bones if b.name in ("ORG-eye.L", "ORG-eye.R")]
    dist = abs(common.bone.head_local.y - eyes[0].bone.head_local.y)
    for expr, axis, ang in (("gaze_x", (1, 0, 0), 32), ("gaze_y", (0, 0, 1), 24)):
        v = common.bone.matrix_local.to_3x3().inverted() @ Vector(axis)
        i = max(range(3), key=lambda k: abs(v[k]))
        drive(common.driver_add("location", i), f"{dist * np.tan(ph.deg(ang)) * (1 if v[i] > 0 else -1):.5f} * {expr}")
    if "parent_switch" in common:       # the look-at target must travel with the head
        names = common.id_properties_ui("parent_switch").as_dict().get("items") or []
        opt = [it[4] if len(it) > 4 else i for i, it in enumerate(names) if str(it[1]).lower() == "head"]
        if opt:
            common["parent_switch"] = opt[0]
        ph.say(f"eye target follows: {[str(it[1]) for it in names]} -> {common['parent_switch']}")
    got.append(common.name)
else:
    for s in "LR":
        e = bone(f"eye.{s}", f"eye_{s.lower()}", "LeftEye" if s == "L" else "RightEye")
        if rotate(e, (0, 0, 1), 32, "gaze_x") and rotate(e, (-1, 0, 0), 24, "gaze_y"):
            got.append(e.name)

tongue = (ph.tagged("tongue") or [None])[0]
if tongue is not None:                  # the front half bends up like a dome, the root stays
    c = ph.shape_coords(tongue, world=False)
    if not tongue.data.shape_keys:
        tongue.shape_key_add(name="Basis", from_mix=False)
    kb = tongue.shape_key_add(name="PH tip up", from_mix=False)
    f = (c[:, 1].max() - c[:, 1]) / max(np.ptp(c[:, 1]), 1e-6)        # 0 at the root, 1 at the tip
    mid = 1 - 0.35 * np.clip(np.abs(c[:, 0] - c[:, 0].mean()) / (np.ptp(c[:, 0]) / 2), 0, 1) ** 2
    up = ph.smoothstep(f, 0.35, 0.95) * mid
    q = c.copy()
    q[:, 2] += 0.009 * up
    q[:, 1] += 0.002 * up
    kb.data.foreach_set("co", q.astype(np.float32).ravel())
    kb.slider_max = 2
    drive(kb.driver_add("value"), "tongue_up * (0.5 + 2 * jaw_open)")      # the further the jaw is down, the longer the way up


def seat_teeth():
    """MPFB hides the upper teeth behind the lip and lets the lower ones look over it, so a talking mouth shows the wrong row.

    In people the upper front teeth end 2 to 3 mm below the lip line at rest and the lower ones stay behind the lower lip."""
    mesh = (ph.tagged("teeth") or [None])[0]
    if mesh is None:
        return
    off = [m for o in (body, mesh) for m in o.modifiers if m.type in ("SUBSURF", "MASK") and m.show_viewport]
    for m in off:
        m.show_viewport = False

    def both(jaw_value):
        rig["jaw_open"] = float(jaw_value)
        rig.update_tag()
        bpy.context.view_layer.update()
        return ph.evaluated_coords(body) * 1000, ph.evaluated_coords(mesh) * 1000
    (b0, t0), (b1, t1) = both(0), both(1)
    both(0)
    for m in off:
        m.show_viewport = True
    P, moved = ph.lip_pairs(b0, b1), np.linalg.norm(t1 - t0, axis=1)
    if not len(P) or moved.max() < 5 or len(t0) != len(mesh.data.vertices):
        ph.say("WARN teeth left where they are: they don't follow a jaw bone")
        return
    line, cx = b0[P[:, 0], 2].mean(), b0[P[:, 0], 0].mean()
    lower = moved > .5 * moved.max()
    shift, told = np.zeros(len(t0)), []
    for part, below in ((~lower, 2.8), (lower, 3.2)):
        c = t0[part & (np.abs(t0[:, 0] - cx) < 9)]
        c = c[c[:, 1] < c[:, 1].min() + 6, 2]
        edge = (c.max() if part is lower else c.min()) - line
        shift[part] = max(0, edge + below)
        told.append(f"{edge:+.1f} -> {edge - max(0, edge + below):+.1f}")
    down = np.array(mesh.matrix_world.to_3x3().inverted() @ Vector((0, 0, -.001)))
    for block in [mesh.data.vertices] + ([k.data for k in mesh.data.shape_keys.key_blocks] if mesh.data.shape_keys else []):
        q = np.empty(len(t0) * 3, np.float32)
        block.foreach_get("co", q)
        block.foreach_set("co", (q.reshape(-1, 3) + shift[:, None] * down).astype(np.float32).ravel())
    mesh.data.update()
    ph.say(f"front teeth against the lip line in mm: upper {told[0]}, lower {told[1]}")


def close_corners():
    """Closed MakeHuman lips leave a small black hole at each corner. Look from the front where one can see in, and bring the lips together there."""
    off = [m for m in body.modifiers if m.type in ("SUBSURF", "MASK") and m.show_viewport]

    def cage(jaw_value=0.0):
        for m in off:
            m.show_viewport = False
        rig["jaw_open"] = float(jaw_value)
        rig.update_tag()
        bpy.context.view_layer.update()
        c = ph.evaluated_coords(body) * 1000
        rig["jaw_open"] = 0.0
        rig.update_tag()
        for m in off:
            m.show_viewport = True
        bpy.context.view_layer.update()
        return c
    P = ph.lip_pairs(cage(), cage(1))
    if not len(P):
        return
    inv, told = np.array(body.matrix_world.to_3x3().inverted()), []
    xs = np.arange(-42, 42.1, .5)
    for step in range(6):
        b = cage()
        line, cx, front = b[P[:, 0], 2].mean(), b[P[:, 0], 0].mean(), b[P[:, 0], 1].min()
        dg = bpy.context.evaluated_depsgraph_get()
        tree, to = BVHTree.FromObject(body, dg), body.matrix_world.inverted()
        d = (to.to_3x3() @ Vector((0, 1, 0))).normalized()
        zs = np.arange(-9, 9.01, .1)
        gap, mid = np.zeros(len(xs)), np.full(len(xs), np.nan)
        for i, x in enumerate(xs):
            y = np.full(len(zs), 1e3)
            for j, z in enumerate(zs):
                hit = tree.ray_cast(to @ Vector(((cx + x) / 1000, front / 1000 - .05, (line + z) / 1000)), d)[0]
                if hit is not None:
                    y[j] = (body.matrix_world @ hit).y * 1000
            lip = np.array([y[max(0, j - 25):j + 26].min() for j in range(len(zs))])
            hole = y > lip + 3.5 + .06 * abs(x)
            hole[:3] = hole[-3:] = False
            if hole.any():
                j = np.where(hole)[0]
                j = j[np.abs(j - j[np.argmin(np.abs(zs[j]))]) <= 25]
                gap[i], mid[i] = zs[j[-1]] - zs[j[0]] + .1, zs[j].mean()
        told.append(gap.max())
        ok = np.isfinite(mid)
        if gap.max() < .15 or not ok.any():
            break
        mid = np.interp(xs, xs[ok], mid[ok])
        g = np.convolve(np.maximum(gap, np.maximum(np.roll(gap, 1), np.roll(gap, -1))), np.ones(3) / 3, "same")
        X, Z = b[:, 0] - cx, b[:, 2] - line
        u, G_ = Z - np.interp(X, xs, mid), np.interp(X, xs, g, 0, 0)
        near = (np.abs(X) < 42) & (np.abs(u) < 9) & (b[:, 1] < front + 32)
        dz = np.where(near, -np.sign(u) * .55 * G_ * np.exp(-(np.maximum(0, np.abs(u) - G_ / 2) / 2.2) ** 2 / 2), 0)
        move = (np.c_[np.zeros((len(dz), 2)), dz / 1000] @ inv.T)
        for block in [body.data.vertices] + ([k.data for k in body.data.shape_keys.key_blocks] if body.data.shape_keys else []):
            q = np.empty(len(dz) * 3, np.float32)
            block.foreach_get("co", q)
            block.foreach_set("co", (q.reshape(-1, 3) + move).astype(np.float32).ravel())
        body.data.update()
    ph.say("hole between the closed lips in mm: " + " -> ".join(f"{t:.1f}" for t in told))


close_corners()
seat_teeth()
ph.say(f"{len(SHAPES)} shape keys, {len(SLIDERS)} sliders, bones driven: {', '.join(got)}")

if a.demo:
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, 240
    # seconds: pose. Everything not named returns to 0. Neutral first frame: video models anchor on it.
    POSES = [(0.0, {}), (0.5, {}), (1.2, {"smile": 0.8, "head_tilt": 0.15}), (2.0, {"smile": 0.85, "lips_part": 0.3, "squint": 0.1}),
             (2.7, {}), (3.2, {"brow_lift": 1, "eyes_wide": 0.9, "jaw_open": 0.75}), (4.0, {"brow_lift": 1, "eyes_wide": 0.9, "jaw_open": 0.7}),
             (4.7, {"brow_knit": 1, "squint": 0.45, "sneer": 0.45, "frown": 0.5, "head_nod": -0.2}), (5.5, {"brow_knit": 1, "squint": 0.45, "sneer": 0.45, "frown": 0.5}),
             (6.1, {"brow_sad": 0.9, "frown": 0.7, "gaze_y": -0.5, "head_nod": -0.3}), (6.9, {"brow_sad": 0.9, "frown": 0.6}),
             (7.4, {"gaze_x": 0.9, "head_turn": 0.4, "brow_L": 0.7}), (8.1, {"gaze_x": -0.9, "head_turn": -0.4, "purse": 0.7}),
             (8.7, {"blink_L": 1, "smile": 0.5, "jaw_side": 0.4}), (9.3, {}), (9.96, {})]
    for t, pose in POSES:
        for n in SLIDERS:
            rig[n] = float(pose.get(n, 0.0))
            rig.keyframe_insert(f'["{n}"]', frame=1 + t * 24)
    for f in (2.35, 5.75, 7.75):         # nobody holds a stare for ten seconds
        for dt, v in ((0, 0), (0.09, 1), (0.13, 1), (0.27, 0)):
            rig["blink"] = float(v)
            rig.keyframe_insert('["blink"]', frame=1 + (f + dt) * 24)
    for n in SLIDERS:
        rig[n] = 0.0
    sc.frame_set(1)
    for t, pose in POSES:
        ph.say(f"  {t:4.1f} s  " + (", ".join(f"{k} {v}" for k, v in pose.items()) or "neutral"))

bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=True)
ph.say(f"saved {a.out}")
