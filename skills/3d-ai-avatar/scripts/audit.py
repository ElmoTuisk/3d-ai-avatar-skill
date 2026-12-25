"""Check a character file before calling it finished. Exit code 1 when something FAILs.

blender -b char.blend --python audit.py [-- --report audit.json]

Works on MPFB characters and on imported ones. Changes nothing.
"""
import argparse
import json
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
ap.add_argument("--report")
a = ap.parse_args(ph.script_args())
rows = []
sc = bpy.context.scene


def check(name, ok, detail="", warn=False):
    state = "ok" if ok else ("WARN" if warn else "FAIL")
    rows.append({"check": name, "state": state, "detail": detail})
    ph.say(f"{state:4} {name}" + (f": {detail}" if detail else ""))


body = ph.body_object()
co = ph.shape_coords(body)              # not the evaluated mesh: clothes hide the legs from it
if "body" in body.vertex_groups:
    co = co[ph.group_weights(body, "body") > 0]
h = float(np.ptp(co[:, 2]))
check("real-world height", 0.45 < h < 2.3, f"{h:.2f} m (subsurface and hair are set in metres)")
bad = [o.name for o in sc.objects if o.type == "MESH" and not o.hide_render and not o.name.startswith("WGT-")
       and max(abs(s - 1) for s in o.matrix_world.to_scale()) > 0.01]
check("object scale", not bad, ", ".join(bad[:5]), warn=True)

# images
used = {n.image for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}
gone = [i.name for i in used if i.source == "FILE" and not i.packed_file and not os.path.isfile(bpy.path.abspath(i.filepath, library=i.library))]
check("images present", not gone, ", ".join(gone[:6]))


def upstream(sock):
    out, stack = [], [l.from_node for l in sock.links]
    seen = set()
    while stack:
        n = stack.pop()
        if n.as_pointer() in seen:
            continue
        seen.add(n.as_pointer())
        out.append(n)
        stack += [l.from_node for i in n.inputs for l in i.links]
    return out


wrong, sss = [], []
visible = {s.material for o in sc.objects if not o.hide_render for s in o.material_slots if s.material}
for m in visible:
    if not m.node_tree:
        continue
    for n in m.node_tree.nodes:
        if n.type == "NORMAL_MAP":
            wrong += [f"{t.image.name} (normal)" for t in upstream(n.inputs["Color"]) if t.type == "TEX_IMAGE" and t.image
                      and t.image.colorspace_settings.name == "sRGB"]
        if n.type == "BSDF_PRINCIPLED":
            w, r = n.inputs["Subsurface Weight"], n.inputs["Subsurface Radius"]
            if w.is_linked or w.default_value > 0.01:
                mm = n.inputs["Subsurface Scale"].default_value * max(r.default_value) * 1000
                sss.append((m.name, mm))
check("normal maps are Non-Color", not wrong, ", ".join(sorted(set(wrong))[:5]))
wax = [f"{n} {v:.1f} mm" for n, v in sss if v > 12]
check("subsurface radius", not wax, ", ".join(wax[:5]) + (" is waxy, skin is about 3.7 mm" if wax else ", ".join(f"{n} {v:.1f} mm" for n, v in sss[:4])))
check("skin has subsurface", bool(sss), "" if sss else "no visible material scatters light")

# rig
arm = next((m.object for m in body.modifiers if m.type == "ARMATURE" and m.object), None)
check("body follows a rig", arm is not None, arm.name if arm else "no armature modifier")
if arm:
    deform = {b.name for b in arm.data.bones if b.use_deform}
    gi = {g.index for g in body.vertex_groups if g.name in deform}
    hidden = np.zeros(len(body.data.vertices), bool)
    if "body" in body.vertex_groups:
        hidden = ph.group_weights(body, "body") <= 0
    loose = [v.index for v in body.data.vertices if not hidden[v.index] and not any(g.group in gi and g.weight > 0 for g in v.groups)]
    check("every skin vertex has a bone", not loose, f"{len(loose)} without" if loose else "")
drv = [(o, f) for o in list(sc.objects) + [body.data.shape_keys] if o and o.animation_data for f in o.animation_data.drivers]
broken = [f"{o.name}: {f.data_path}" for o, f in drv if not f.driver.is_valid]
check("drivers", not broken, ", ".join(broken[:4]) or f"{len(drv)} working")

# hair
strands = [o for o in sc.objects if o.type == "CURVES" and str(o.get("ph_role", "")).startswith("strands")]


def root_gap():
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    hid = [m for m in body.modifiers if m.type == "SUBSURF" and m.show_viewport]
    for m in hid:
        m.show_viewport = False
    dg.update()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    tree = BVHTree.FromPolygons([tuple(v.co) for v in me.vertices], [p.vertices[:] for p in me.polygons])
    worst = {}
    for o in strands:
        cu = o.evaluated_get(dg).data
        p = np.empty(len(cu.points) * 3, np.float32)
        cu.attributes["position"].data.foreach_get("vector", p)
        roots = p.reshape(-1, 3)[[c.first_point_index for c in cu.curves]]
        pick = roots[np.linspace(0, len(roots) - 1, 250).astype(int)]
        d = [tree.find_nearest(Vector(q))[3] for q in pick]
        d = [9 if v is None else v for v in d]        # 0.0 is a perfect root, not a missing one
        worst[o.name] = float(np.percentile(d, 95)) * 1000
    ev.to_mesh_clear()
    for m in hid:
        m.show_viewport = True
    return worst


if strands:
    g = root_gap()
    check("hair sits on the skin", max(g.values()) < 1.5, ", ".join(f"{k} {v:.2f} mm" for k, v in g.items()))
    if arm and "jaw_open" in arm and "head_turn" in arm:
        pose = {"jaw_open": 1, "smile": 1, "blink": 1, "head_turn": 0.8, "brow_lift": 1}
        act = arm.animation_data.action if arm.animation_data else None
        if act:
            arm.animation_data.action = None
        old = {k: arm[k] for k in pose}
        before = ph.evaluated_coords(body)
        for k, v in pose.items():
            arm[k] = float(v)
        arm.update_tag()
        g2 = root_gap()
        moved = float(np.abs(ph.evaluated_coords(body) - before).max()) * 1000
        for k, v in old.items():
            arm[k] = v
        arm.update_tag()
        if act:
            arm.animation_data.action = act
        check("face sliders move the face", moved > 5, f"{moved:.0f} mm at most")
        check("hair follows an extreme pose", max(g2.values()) < 1.5, ", ".join(f"{k} {v:.2f} mm" for k, v in g2.items()))
cards = [o for o in sc.objects if o.get("ph_role") == "hair_cards" and not o.hide_render]
if cards:
    check("transparent bounces", sc.cycles.transparent_max_bounces >= 32, str(sc.cycles.transparent_max_bounces))
eyes = [o for o in sc.objects if o.get("ph_role") in ("eyes", "eyeball") and not o.hide_render]
if body.get("ph_role") == "body":
    check("eyes", len(eyes) >= 1, f"{len(eyes)} objects")
fails = sum(r["state"] == "FAIL" for r in rows)
if a.report:
    with open(a.report, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=1)
ph.say(f"{len(rows)} checks, {fails} failed, {sum(r['state'] == 'WARN' for r in rows)} warnings")
sys.stdout.flush()
os._exit(1 if fails else 0)
