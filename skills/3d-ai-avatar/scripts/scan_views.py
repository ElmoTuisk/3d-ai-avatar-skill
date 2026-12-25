"""Front view of a scan or image-to-3D head with a pixel grid, for reading face landmarks.

blender -b --python scan_views.py -- scan.glb outdir [--rotate 0,0,180]

Writes front.png (1000 x 1000, y counts down), side.png and views.json. The front view must show
the face looking straight at you; if not, run again with --rotate (degrees around X, Y, Z).
"""
import argparse
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_common as ph  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("scan")
ap.add_argument("outdir")
ap.add_argument("--rotate", default="0,0,0")
a = ap.parse_args(ph.script_args())
os.makedirs(a.outdir, exist_ok=True)
sc = ph.reset_scene()
ob = ph.import_mesh(os.path.abspath(a.scan))
rot = [float(v) for v in a.rotate.split(",")]
ob.data.transform(Euler([ph.deg(v) for v in rot]).to_matrix().to_4x4())
co, _, _ = ph.mesh_arrays(ob)
lo, hi = co.min(0), co.max(0)
size = float(max(hi - lo)) * 1.06
mid = (lo + hi) / 2
ob.data.transform(Matrix.Translation(-Vector(mid)))
has_img = any(n.type == "TEX_IMAGE" and n.image for m in ob.data.materials if m and m.node_tree for n in m.node_tree.nodes)

grid = bpy.data.materials.new("grid")
grid.diffuse_color = (1, 0.85, 0, 1)


def label(txt, loc, rz):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size = txt, size * 0.02
    o = bpy.data.objects.new("t", cu)
    o.location, o.rotation_euler = loc, (np.pi / 2, 0, rz)
    sc.collection.objects.link(o)
    cu.materials.append(grid)
    return o


def line(p, q):
    me = bpy.data.meshes.new("l")
    d = size * 0.0006
    p, q = np.array(p), np.array(q)
    if abs(p[2] - q[2]) < 1e-9:
        v = [p - (0, 0, d), q - (0, 0, d), q + (0, 0, d), p + (0, 0, d)]
    else:
        w = np.array([d, 0, 0]) if abs(p[1] - q[1]) < 1e-9 and FRONT else np.array([0, d, 0])
        v = [p - w, q - w, q + w, p + w]
    me.from_pydata([tuple(x) for x in v], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new("l", me)
    sc.collection.objects.link(o)
    me.materials.append(grid)
    return o


sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light = "STUDIO"
sh.color_type = "TEXTURE" if has_img else "MATERIAL"
sc.render.resolution_x = sc.render.resolution_y = 1000
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
cam.data.type, cam.data.ortho_scale = "ORTHO", size
cam.data.clip_end = size * 10
sc.collection.objects.link(cam)
sc.camera = cam
for name, FRONT in (("front", True), ("side", False)):
    extra = []
    depth = -size * 1.5
    for i in range(1, 10):
        u = (i / 10 - 0.5) * size
        if FRONT:
            extra += [line((u, depth, -size / 2), (u, depth, size / 2)), line((-size / 2, depth, -u), (size / 2, depth, -u))]
            extra += [label(str(i * 100), (u, depth, size * 0.475), 0), label(str(i * 100), (-size * 0.498, depth, -u), 0)]
        else:                                            # seen from the character's left
            extra += [line((-depth, u, -size / 2), (-depth, u, size / 2)), line((-depth, -size / 2, -u), (-depth, size / 2, -u))]
            extra += [label(str(i * 100), (-depth, u, size * 0.475), np.pi / 2), label(str(i * 100), (-depth, -size * 0.498, -u), np.pi / 2)]
    cam.location = (0, -size * 3, 0) if FRONT else (size * 3, 0, 0)
    cam.rotation_euler = (np.pi / 2, 0, 0 if FRONT else np.pi / 2)
    sc.render.filepath = os.path.join(os.path.abspath(a.outdir), name + ".png")
    bpy.ops.render.render(write_still=True)
    for o in extra:
        bpy.data.objects.remove(o, do_unlink=True)
json.dump({"scan": os.path.abspath(a.scan), "rotate": rot, "center": mid.tolist(), "size": size},
          open(os.path.join(a.outdir, "views.json"), "w"))
ph.say(f"{len(co)} vertices, texture: {has_img}. Read landmarks from {a.outdir}/front.png")
