"""Fast face-performance video: a review playblast, or the motion reference for a video model.

blender -b char.blend --python playblast.py -- outdir [--style clay|full] [--size 720] [--start 1 --end 240] [--step 1]
        [--engine cycles|eevee] [--samples 24]    for --style full
        [--as-is]                                 use the file's own camera, lights and world
        [--frames]                                numbered pictures instead of a video, for finish_video.py. An interrupted run
                                                  continues where it stopped; delete the pictures that must be rendered again

Fixed camera, whole head in frame, first frame neutral. Also writes first_frame.png, so a still
portrait can be made with exactly the same framing. After perform.py --wav the voice is added (needs ffmpeg). --step 4 renders every 4th frame at the same speed.
"""
import argparse
import os
import shutil
import subprocess
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_common as ph  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("outdir")
ap.add_argument("--style", choices=("clay", "full"), default="clay")
ap.add_argument("--size", type=int, default=720)
ap.add_argument("--engine", choices=("cycles", "eevee"), default="cycles")
ap.add_argument("--samples", type=int, default=24)
ap.add_argument("--as-is", action="store_true")
ap.add_argument("--start", type=int)
ap.add_argument("--end", type=int)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--frames", action="store_true")
a = ap.parse_args(ph.script_args())
os.makedirs(a.outdir, exist_ok=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end, sc.frame_step = a.start or sc.frame_start, a.end or sc.frame_end, a.step
sc.frame_set(sc.frame_start)
body = ph.body_object()
eyes = np.concatenate([ph.evaluated_coords(o) for o in sc.objects if o.get("ph_role") in ("eyes", "eyeball")])
c = Vector((float(np.median(eyes[:, 0])), float(eyes[:, 1].min()), float(np.median(eyes[:, 2])) - 0.02))
if a.as_is and not sc.camera:
    ph.fail("--as-is needs a camera in the file")
if not a.as_is:
    ph.reset_studio(sc)
    cam = bpy.data.objects.new("ph_playcam", bpy.data.cameras.new("ph_playcam"))
    sc.collection.objects.link(cam)
    cam.location, cam.rotation_euler = c + Vector((0, -1.5, 0)), (np.pi / 2, 0, 0)
    cam.data.lens, cam.data.clip_start = 150, 0.01
    sc.camera = cam
r = sc.render
if a.as_is:
    ratio = r.resolution_x / r.resolution_y
    w = a.size * ratio if ratio < 1 else a.size
    r.resolution_x, r.resolution_y, r.resolution_percentage = int(w) // 2 * 2, int(w / ratio) // 2 * 2, 100
else:
    r.resolution_x, r.resolution_y, r.resolution_percentage = (a.size * 4 // 5) // 2 * 2, a.size // 2 * 2, 100
if a.style == "clay":
    r.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.studio_light = "STUDIO", "Default"
    sh.color_type = "OBJECT"
    sh.show_cavity = True
    if sc.world is None:
        sc.world = bpy.data.worlds.new("ph_play")
    sc.world.color = (0.18, 0.18, 0.18)      # a dark head on black loses its outline
    for o in sc.objects:
        for md in o.modifiers:
            if md.type == "SUBSURF":
                md.render_levels = min(md.render_levels, 1)
    for o in sc.objects:
        o.color = (0.62, 0.62, 0.62, 1)
        role = str(o.get("ph_role", ""))
        if role == "strands_scalp" or role == "strands_fuzz" or role == "strands_beard":
            o.hide_render = o.hide_viewport = True
        elif role.startswith("strands"):
            o.color = (0.05, 0.05, 0.05, 1)
        elif role == "eyeball":              # gaze must be readable: dark iris on a light ball, no cornea
            o.color = (0.9, 0.9, 0.9, 1)
            me = o.data
            v = np.empty(len(me.vertices) * 3, np.float32)
            me.attributes["ph_eye"].data.foreach_get("vector", v)
            v = v.reshape(-1, 3)
            iris = bpy.data.materials.new("ph_play_iris")
            iris.diffuse_color = (0.02, 0.02, 0.02, 1)
            white = bpy.data.materials.new("ph_play_white")
            white.diffuse_color = (0.9, 0.9, 0.9, 1)
            keep = [(p.index, 1 if (np.hypot(v[p.vertices[0], 0], v[p.vertices[0], 2]) < 5.6 and v[p.vertices[0], 1] > 0) else 0)
                    for p in me.polygons]
            me.materials[0], me.materials[1] = white, iris
            for i, m in keep:
                me.polygons[i].material_index = m
        elif role in ("teeth",):
            o.color = (0.95, 0.95, 0.95, 1)
    sh.color_type = "MATERIAL"
    for m in bpy.data.materials:
        if not m.name.startswith("ph_play"):
            dark = m.name in ("PH_Hair_Brows", "PH_Hair_Lashes")
            m.diffuse_color = (0.04, 0.04, 0.04, 1) if dark else (0.62, 0.60, 0.58, 1)
else:
    for o in ph.tagged("strands_fuzz"):      # invisible at video size; EEVEE would draw it as white dots
        o.hide_render = True
    if a.engine == "eevee":
        ids = [e.identifier for e in r.bl_rna.properties["engine"].enum_items]
        r.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in ids else "BLENDER_EEVEE_NEXT"
    else:
        ph.use_gpu(sc)
        sc.cycles.samples, sc.cycles.use_denoising = a.samples, True
        sc.cycles.max_bounces, sc.cycles.transparent_max_bounces = 8, 64
        r.use_persistent_data = True
    if not a.as_is:
        sc.view_settings.view_transform = "AgX"
        wd = sc.world = bpy.data.worlds.new("ph_play")
        if wd.node_tree is None:
            wd.use_nodes = True
        for nd in wd.node_tree.nodes:
            if nd.type == "BACKGROUND":
                nd.inputs["Color"].default_value = (0.045, 0.048, 0.055, 1)
    for az, power, size in () if a.as_is else ((45, 34, 0.6), (-50, 9, 1.6), (-150, 18, 0.6)):
        ld = bpy.data.lights.new("ph_l", "AREA")
        ld.energy, ld.size = power, size
        o = bpy.data.objects.new("ph_l", ld)
        sc.collection.objects.link(o)
        o.location = c + Vector((np.sin(ph.deg(az)) * 1.7, -np.cos(ph.deg(az)) * 1.7, 0.9))
        o.rotation_euler = (c - o.location).to_track_quat("-Z", "Y").to_euler()
im = r.image_settings
im.file_format = "PNG"
r.filepath = os.path.join(os.path.abspath(a.outdir), "first_frame.png")
bpy.ops.render.render(write_still=True)
if a.frames:
    done = lambda: [f for f in os.listdir(a.outdir) if len(f) == 8 and f[:4].isdigit()]  # noqa: E731
    before = len(done())
    r.use_overwrite, r.use_placeholder = False, False
    r.filepath = os.path.join(os.path.abspath(a.outdir), "")
    sc.cycles.use_animated_seed = True
    bpy.ops.render.render(animation=True)
    ph.say(f"{len(done())} pictures in {a.outdir}, {before} were there before. Next: finish_video.py")
    sys.stdout.flush()
    os._exit(0)
if hasattr(im, "media_type"):       # Blender 5
    im.media_type = "VIDEO"
im.file_format = "FFMPEG"
r.ffmpeg.format, r.ffmpeg.codec = "MPEG4", "H264"
r.ffmpeg.constant_rate_factor = "HIGH"
r.fps = max(1, r.fps // a.step)
r.filepath = os.path.join(os.path.abspath(a.outdir), f"performance_{a.style}.mp4")
r.use_file_extension = False
bpy.ops.render.render(animation=True)
wav, ff = sc.get("ph_wav"), shutil.which("ffmpeg")
if wav and os.path.isfile(wav) and ff:
    late = sc["ph_wav_at"] - (sc.frame_start - 1) / (r.fps * a.step)
    tmp = r.filepath[:-4] + "_sound.mp4"
    trim = ["-ss", f"{-late:.3f}"] if late < 0 else []
    delay = ["-af", f"adelay={int(1000 * late)}:all=1"] if late > 0 else []
    if subprocess.run([ff, "-v", "error", "-y", "-i", r.filepath, *trim, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", *delay, "-c:a", "aac", "-b:a", "160k", tmp]).returncode == 0:
        os.replace(tmp, r.filepath)
elif wav:
    ph.say("WARN no sound in the video: " + ("ffmpeg is not on the PATH" if not ff else f"{wav} is gone"))
ph.say(f"{r.filepath} ({os.path.getsize(r.filepath) // 1024} KB)")
