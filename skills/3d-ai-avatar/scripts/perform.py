"""Make a character speak and look alive: lip sync, gaze, blinks, head, smile, all from one voice recording.

blender -b char.blend --python perform.py -- out.blend --speech speech.json [--wav speech.wav] [options]

--speech     timed letters or words: ElevenLabs timestamps, Whisper words, {"sounds": [[start, end, "A"], ...]}, or a text file
             with lines "start_ms length_ms SOUND". See references/speech-and-behaviour.md.
--wav        16-bit PCM wav of the same voice: loud syllables get nods and a slightly wider jaw, finish_video.py adds it to the film
--language   phonetic (one letter, one sound: Estonian, Finnish, Italian, Spanish ...) or en
--start 0.8  second at which the voice begins       --tail 1.6  seconds after the last sound
--smile      "0:0.12,4:0.4" smile strength from that second on. Above 0.45 it soon looks inhuman
--seed 1     another number gives another take       --energy 1  size of head movement
--camera     name of the camera the eyes look at. Default: straight in front, 1.5 m, as in playblast.py
--mm         millimetres per scene unit, default 1000. For ARKit heads modelled in another scale
--head       ARKit heads only: object that turns the head
--no-check   skip measuring the lips on the finished character

Works on characters from this skill (sliders of face_rig.py) and on any mesh with ARKit shape keys (jawOpen, mouthPucker ...).
Replaces earlier keys of the same sliders. Writes out.blend, and out.json with the curves and measurements.
"""
import argparse
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perform_core as pc  # noqa: E402
import ph_common as ph  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("out")
ap.add_argument("--speech", required=True)
ap.add_argument("--wav")
ap.add_argument("--language", choices=("phonetic", "en"), default="phonetic")
ap.add_argument("--start", type=float, default=.8)
ap.add_argument("--tail", type=float, default=1.6)
ap.add_argument("--smile", default="0:0.12")
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--energy", type=float, default=1)
ap.add_argument("--fps", type=int, default=25)
ap.add_argument("--camera")
ap.add_argument("--mm", type=float, default=1000)
ap.add_argument("--head")
ap.add_argument("--no-check", action="store_true")
a = ap.parse_args(ph.script_args())

sc = bpy.context.scene
rig = next((o for o in ph.tagged("rig") + [o for o in sc.objects if o.type == "ARMATURE"] if "jaw_open" in o), None)
arkit = {}
if rig:
    face = ph.body_object()
    if "lips_press" not in rig:
        ph.fail("this character has the older sliders without speech shapes: run make.py ... --from face")
else:
    face = next((o for o in sc.objects if o.type == "MESH" and o.data.shape_keys and "jawopen" in {k.name.lower() for k in o.data.shape_keys.key_blocks}), None)
    if face is None:
        ph.fail("no face sliders and no ARKit shape keys (jawOpen ...) in this file")
    arkit = {k.name.lower().replace("_l", "left").replace("_r", "right"): k.name for k in face.data.shape_keys.key_blocks}

try:
    sounds = pc.read_sounds(a.speech, a.language)
except (ValueError, KeyError, OSError) as e:
    ph.fail(f"{a.speech}: {e}")
if not sounds:
    ph.fail("the speech file has no sounds in it")
sounds = [[s + a.start, e + a.start, p] for s, e, p in sounds]
length = sounds[-1][1] + a.tail
t = np.arange(0, length + .5, 1 / pc.HZ)
if a.wav:
    try:
        loud, wav_s = pc.loudness(a.wav, t, a.start)
    except (ValueError, OSError, EOFError) as e:
        ph.fail(str(e))
    if abs(wav_s - (sounds[-1][1] - a.start)) > 2:
        ph.say(f"WARN the voice is {wav_s:.1f} s long, the letters end at {sounds[-1][1] - a.start:.1f} s: same recording?")
    length = max(length, a.start + wav_s + .3)
    t = np.arange(0, length + .5, 1 / pc.HZ)
    loud, _ = pc.loudness(a.wav, t, a.start)
else:
    loud = pc.smooth(np.maximum.reduce([((t > s) & (t < e)) * (.9 if p in pc.VOWELS else .4) for s, e, p in sounds]), 40)
n = int(round(length * a.fps))
sc.render.fps, sc.render.fps_base = a.fps, 1
sc.frame_start, sc.frame_end = 1, n
C = pc.perform(sounds, loud, t, a.seed, a.smile, a.energy)
F = pc.frames(C, t, a.fps, n)

# ---- lips on the real mesh: pairs of points that touch at rest and part when the jaw opens ------------------------
quiet = [m for o in (face,) for m in o.modifiers if m.type in ("SUBSURF", "MASK", "MULTIRES")]
shown = [m.show_viewport for m in quiet]
for m in quiet:
    m.show_viewport = False


def shape(name, v):
    if rig:
        rig[name] = float(v)
        rig.update_tag()
    else:
        face.data.shape_keys.key_blocks[arkit[name.lower()]].value = v
    bpy.context.view_layer.update()


old = rig if rig else face.data.shape_keys
if old.animation_data and old.animation_data.action:
    old.animation_data.action = None
names = ("smile purse lips_part lips_press lips_stretch lips_funnel lip_up tongue_up jaw_open jaw_side blink blink_L blink_R squint gaze_x gaze_y brow_lift "
         "head_turn head_nod head_tilt frown sneer eyes_wide brow_knit brow_sad brow_L brow_R").split() if rig else [k for k in arkit if k.startswith(("eye", "mouth", "jaw", "brow", "cheek", "nose", "tongue"))]
for k in names:
    shape(k, 0)
rest = ph.evaluated_coords(face) * a.mm
JAW = "jaw_open" if rig else "jawopen"
shape(JAW, 1)
opened = ph.evaluated_coords(face) * a.mm
shape(JAW, 0)
P = ph.lip_pairs(rest, opened)
if not len(P):
    ph.fail("could not find the lip line: does the jaw slider open the mouth? Wrong scale? See --mm")


def gap(c):
    return (c[P[:, 0], 2] - c[P[:, 1], 2]) - (rest[P[:, 0], 2] - rest[P[:, 1], 2])


jaw_mm = float(gap(opened).max())
if jaw_mm < 5:
    ph.fail(f"the jaw slider parts the lips by only {jaw_mm:.1f} mm. Wrong scale? See --mm")
k_jaw = float(np.clip(34.3 / jaw_mm, .4, 2.5))            # the rules think in millimetres, every character has its own full opening
ph.say(f"{'sliders' if rig else 'ARKit shapes'} on {face.name}: jaw 1.0 = {jaw_mm:.0f} mm between the lips, scaled by {k_jaw:.2f}")

# ---- where the eyes must turn to meet the lens, whatever the head does ---------------------------------------------
balls = [o for o in sc.objects if o.get("ph_role") in ("eyes", "eyeball")]
if balls:
    e = np.concatenate([ph.evaluated_coords(o) for o in balls])
    eye = Vector((float(np.median(e[:, 0])), float(e[:, 1].min()), float(np.median(e[:, 2]))))
else:
    eye = Vector((float(rest[P[:, 0], 0].mean()), float(rest[P[:, 0], 1].min()) + 8, float(rest[P[0, 0], 2]) + 65)) / a.mm
if a.camera:
    cam = bpy.data.objects.get(a.camera) or ph.fail(f"no camera named {a.camera}")
    to = (cam.matrix_world.translation - eye).normalized()
else:
    to = Vector((0, -1500, -20)).normalized()
A = np.array([pc.look_angles(to, F["yaw"][i], F["nod_down"][i], F["roll"][i]) for i in range(n)])
ax, ay = A[:, 0] + F["gaze_x"], A[:, 1] + F["gaze_y"]

# ---- curves -> channels of this character --------------------------------------------------------------------------
if rig:
    K = pc.sliders(F, ax, ay, k_jaw)
else:
    K = pc.arkit(F, ax, ay, k_jaw)
    missing = sorted(k for k in K if k not in arkit and K[k].max() > .01)
    if missing:
        ph.say(f"WARN this head has no {', '.join(missing)}")
    K = {k: v for k, v in K.items() if k in arkit}
    if "mouthclose" in K:
        lin = {}
        for k in K:
            shape(k, 1)
            lin[k] = gap(ph.evaluated_coords(face) * a.mm)
            shape(k, 0)
        kb = face.data.shape_keys.key_blocks[arkit["mouthclose"]]
        kb.slider_max = max(kb.slider_max, 2)
        K["mouthclose"] = pc.close_lips(K, F["seal"], lin)

# ---- keys ------------------------------------------------------------------------------------------------------------


def curves_of(idb):
    """Channelbag (Blender 4.4+ layered actions) or the plain action."""
    ad = idb.animation_data
    if hasattr(ad.action, "layers") and getattr(ad, "action_slot", None):
        from bpy_extras import anim_utils
        for f in ("action_ensure_channelbag_for_slot", "action_get_channelbag_for_slot"):
            if hasattr(anim_utils, f):
                return getattr(anim_utils, f)(ad.action, ad.action_slot).fcurves
    return ad.action.fcurves


def write(idb, path, v, index=-1):
    idb.keyframe_insert(path, frame=1, index=index)      # makes the action, the slot and the curve
    fc = curves_of(idb).find(path, index=max(index, 0))
    fc.keyframe_points.clear()
    fc.keyframe_points.add(n)
    fc.keyframe_points.foreach_set("co", np.c_[np.arange(1, n + 1), v].astype(np.float32).ravel())
    fc.update()


for k, v in K.items():
    if rig:
        write(rig, f'["{k}"]', v)
    else:
        write(face.data.shape_keys, f'key_blocks["{bpy.utils.escape_identifier(arkit[k])}"].value', v)
if a.head:
    h = bpy.data.objects.get(a.head) or ph.fail(f"no object named {a.head}")
    h.rotation_mode = "XYZ"
    for i, k in enumerate(("nod_down", "roll", "yaw")):
        write(h, "rotation_euler", h.rotation_euler[i] + np.radians(F[k]), i)
if a.wav:
    sc["ph_wav"], sc["ph_wav_at"] = os.path.abspath(a.wav), a.start
ph.say(f"{len(K)} channels keyed, {n} frames, {n / a.fps:.1f} s")

# ---- check on the finished character -----------------------------------------------------------------------------------
G = None
if not a.no_check:
    hidden = [(m, m.show_viewport) for o in sc.objects if o is not face for m in o.modifiers]
    for m, _ in hidden:                                   # hair and clothes only cost time here
        m.show_viewport = m.type == "ARMATURE" and m.show_viewport
    G = np.empty(n)
    for i in range(n):
        sc.frame_set(i + 1)
        G[i] = gap(ph.evaluated_coords(face) * a.mm).max()
    for m, v in hidden:
        m.show_viewport = v
rows = pc.report(C, t, sounds, loud, G, a.fps)
for s, x in rows:
    ph.say(f"{s:4} {x}")
for m, v in zip(quiet, shown):
    m.show_viewport = v
with open(os.path.splitext(a.out)[0] + ".json", "w", encoding="utf-8") as fh:
    json.dump({"fps": a.fps, "sounds": sounds, "lip_gap_mm": None if G is None else [round(float(x), 2) for x in G],
               "channels": {k: [round(float(x), 4) for x in v] for k, v in K.items()}, "checks": rows}, fh, ensure_ascii=False)
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=True)
ph.say(f"saved {a.out}")
if any(s == "FAIL" for s, _ in rows):
    ph.fail("a check failed, see above. The file is saved so that you can look at it")
