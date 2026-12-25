"""Shade imported hair cards (MetaHuman, Character Creator, game assets) and pin them to the face.

blender -b char.blend --python hair_cards.py -- out.blend --cards "Hair*,Beard*" --atlas Attribute.png
        [--color "#9F7165"] [--face FaceMesh] [--opacity red] [--shade green] [--cut 0.178]

The atlas is the groom's *CardsAtlas_Attribute* texture: one channel holds opacity, another a per-strand
grey value that varies the colour. Channel use differs between exports, so look at the atlas first.
"""
import argparse
import fnmatch
import os
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_common as ph  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--cards", required=True, help="object names, * allowed, comma separated")
ap.add_argument("--atlas", required=True)
ap.add_argument("--color", default="#9F7165")
ap.add_argument("--face", help="skinned mesh the cards should follow; omit if they have their own rig weights")
ap.add_argument("--opacity", choices=("red", "green", "blue", "alpha"), default="red")
ap.add_argument("--shade", choices=("red", "green", "blue"), default="green")
ap.add_argument("--cut", type=float, default=0.178)
a = ap.parse_args(ph.script_args())
pats = [p.strip() for p in a.cards.split(",")]
cards = [o for o in bpy.context.scene.objects if o.type == "MESH" and any(fnmatch.fnmatch(o.name, p) for p in pats)]
if not cards:
    ph.fail(f"no mesh matches {pats}: {[o.name for o in bpy.context.scene.objects if o.type == 'MESH']}")
c = a.color.lstrip("#")
srgb = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
col = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in srgb]

m = ph.new_material("PH_HairCards")
nt = m.node_tree
K = nt.links
tx = ph.new_node(nt, "ShaderNodeTexImage", -900, 0, image=bpy.data.images.load(os.path.abspath(a.atlas), check_existing=True))
se = ph.new_node(nt, "ShaderNodeSeparateColor", -600, 0)
K.new(tx.outputs["Color"], se.inputs[0])
ch = {"red": se.outputs[0], "green": se.outputs[1], "blue": se.outputs[2], "alpha": tx.outputs["Alpha"]}
alpha = ph.ramp(nt, ch[a.opacity], [(0.0, 0.0), (a.cut, 1.0)], -350, -250, "white stop sets strand thickness")
bs = ph.new_node(nt, "ShaderNodeBsdfPrincipled", 100, 0)
K.new(ph.mix_color(nt, ch[a.shade], (*col, 1), 1.0, "MULTIPLY", -200, 150, "hair colour"), bs.inputs["Base Color"])
K.new(alpha, bs.inputs["Alpha"])
bs.inputs["Roughness"].default_value = 1.0       # the card is flat; a lower value shines like a ribbon
K.new(bs.outputs[0], ph.new_node(nt, "ShaderNodeOutputMaterial", 400, 0).inputs["Surface"])
if hasattr(m, "surface_render_method"):
    m.surface_render_method = "DITHERED"

face = bpy.data.objects.get(a.face) if a.face else None
if a.face and face is None:
    ph.fail(f"no object named {a.face}")
follow = None
if face:
    # Binding stores the target's vertex count. Subdivision differs between viewport and render, and
    # then the cards explode, so they follow an unsubdivided twin that shares mesh, shape keys and rig.
    follow = bpy.data.objects.get(face.name + "_follow")
    if follow is None:
        follow = face.copy()
        follow.name = face.name + "_follow"
        for c_ in face.users_collection:
            c_.objects.link(follow)
        for md in list(follow.modifiers):
            if md.type in ("SUBSURF", "MULTIRES"):
                follow.modifiers.remove(md)
        if "ph_role" in follow:
            follow["ph_role"] = "follow"
        follow.hide_render = True
        follow.display_type = "WIRE"
for o in cards:
    o.data.materials.clear()
    o.data.materials.append(m)
    o["ph_role"] = "hair_cards"
    if follow:
        md = o.modifiers.get("Follow face") or o.modifiers.new("Follow face", "SURFACE_DEFORM")
        md.target, md.falloff = follow, 4.0
        ph.activate(o)
        bpy.ops.object.surfacedeform_bind(modifier=md.name)
        if not md.is_bound:
            ph.fail(f"{o.name} could not be bound to {face.name}: the target needs clean geometry "
                    "(no edges with more than two faces, no concave or overlapping faces)")
bpy.context.scene.cycles.transparent_max_bounces = 64       # below that, stacked cards turn black
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=True)
ph.say(f"{len(cards)} card objects shaded{' and bound to ' + face.name if face else ''}, saved {a.out}")
