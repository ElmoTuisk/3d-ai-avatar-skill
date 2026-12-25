"""Blend the scan's photo texture into the character's skin map (after fit_head_to_scan.py).

blender -b fitted.blend --python photo_texture.py -- out.blend [--texture photo.png] [--amount 0.85]
        [--delight 0.5] [--size 2048] [--no-normal]

Frequency separation, as retouchers do it: the photo's fine detail goes straight on, its broad colour
is mixed in with the lighting flattened, and the whole body map is recoloured to match so the neck has
no seam. Ears, eyelids, hair and everything the scan does not cover keep the original map. A normal map
with the scan's small forms is baked as well. skin.py picks both up by name.
"""
import argparse
import os
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_common as ph  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--texture", help="photo texture, when it is not part of the scan file")
ap.add_argument("--amount", type=float, default=0.85)
ap.add_argument("--delight", type=float, default=0.5, help="0 keeps the photo's shading, 1 removes it")
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--no-normal", action="store_true")
a = ap.parse_args(ph.script_args())
sc = bpy.context.scene
body = ph.body_object()
scans = ph.tagged("scan")
if not scans or "ph_photo" not in body.data.attributes:
    ph.fail("run fit_head_to_scan.py first")
scan = scans[0]
N = a.size


def pixels(im):
    w, h = im.size
    b = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(b)
    return b.reshape(h, w, 4)[..., :3].astype(np.float32)


def emission(name, image=None, attribute=None):
    m = ph.new_material(name)
    nt = m.node_tree
    e = ph.new_node(nt, "ShaderNodeEmission")
    if image:
        t = ph.new_node(nt, "ShaderNodeTexImage", image=image)
        nt.links.new(t.outputs["Color"], e.inputs["Color"])
    if attribute:
        nt.links.new(ph.attr(nt, attribute), e.inputs["Color"])
    nt.links.new(e.outputs[0], ph.new_node(nt, "ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def base_image(mat):
    if not (mat and mat.node_tree):
        return None
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED" and n.inputs["Base Color"].is_linked:
            stack = [n.inputs["Base Color"].links[0].from_node]
            while stack:
                q = stack.pop()
                if q.type == "TEX_IMAGE" and q.image:
                    return q.image
                stack += [l.from_node for i in q.inputs for l in i.links]
    return next((n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image), None)


photo = bpy.data.images.load(os.path.abspath(a.texture)) if a.texture else None
if not scan.data.materials:
    scan.data.materials.append(None)
found = 0
for i, m in enumerate(scan.data.materials):
    im = photo or base_image(m)
    found += im is not None
    scan.data.materials[i] = emission(f"ph_scan_{i}", image=im) if im else emission(f"ph_scan_{i}")
if not found and not a.no_normal:
    ph.say("the scan has no colour texture, baking its normals only")

skin_mat = next(m for m in body.data.materials if m and m.node_tree and base_image(m))
diff_node = next(n for n in skin_mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image == base_image(skin_mat))
slots = list(body.data.materials)
sub = next((m for m in body.modifiers if m.type == "SUBSURF"), None) or body.modifiers.new("ph_bake", "SUBSURF")
sub.levels = sub.render_levels = 2
ph.use_gpu(sc)
sc.cycles.samples = 1
sc.render.bake.margin = 0
uvs = body.data.uv_layers
uvs.active = next(u for u in uvs if u.name != "ph_hair")
scan.hide_set(False)
scan.hide_render = scan.hide_viewport = False


def bake(kind, name, mat, from_scan, non_color=False):
    im = bpy.data.images.new(name, N, N, float_buffer=False, is_data=non_color)
    im.generated_color = (0, 0, 0, 1)
    t = ph.new_node(mat.node_tree, "ShaderNodeTexImage", image=im)
    mat.node_tree.nodes.active = t
    for i in range(len(slots)):
        body.data.materials[i] = mat
    ph.activate(body)
    scan.select_set(from_scan)
    kw = dict(use_selected_to_active=from_scan, cage_extrusion=0.006, max_ray_distance=0.014) if from_scan else {}
    bpy.ops.object.bake(type=kind, use_clear=True, margin=0, **kw)
    mat.node_tree.nodes.remove(t)
    return im


receiver = emission("ph_receiver")
mask_im = bake("EMIT", "ph_mask", emission("ph_maskmat", attribute="ph_photo"), False, True)
mask = pixels(mask_im)[..., 0]
nrm_im = None if a.no_normal else bake("NORMAL", "PH_photo_normal.png", receiver, True, True)
col_im = bake("EMIT", "ph_photo_raw", receiver, True) if found else None
for i, m in enumerate(slots):
    body.data.materials[i] = m
if sub.name == "ph_bake":
    body.modifiers.remove(sub)


def blur(img, r):
    """Three box blurs, close to a Gaussian; wraps nothing."""
    img = img.astype(np.float64)
    for _ in range(3):
        for ax in (0, 1):
            p = np.pad(img, [(r + 1, r) if k == ax else (0, 0) for k in range(img.ndim)], mode="edge")
            c = np.cumsum(p, axis=ax)
            n = img.shape[ax]
            hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax)
            lo = np.take(c, np.arange(0, n), axis=ax)
            img = (hi - lo) / (2 * r + 1)
    return img


def masked_blur(img, m, r):
    return blur(img * m[..., None], r) / np.maximum(blur(m, r), 1e-4)[..., None]


note = []
if found:
    raw = pixels(col_im)
    src = diff_node.image
    if tuple(src.size) != (N, N):
        src = src.copy()
        src.scale(N, N)
    base = pixels(src)
    hit = (raw.max(-1) > 0.01).astype(float)
    m = mask * hit
    m = m * ph.smoothstep(blur(hit, 6), 0.75, 1.0)
    if m.mean() < 0.005:
        ph.fail("the photo texture hardly touches the face: check the fit")
    k = m > 0.6
    r = max(4, N // 170)
    p_low, b_low = masked_blur(raw, hit, r), blur(base, r)
    # recolour the whole body map to the photographed face ("Match Color")
    mp, mb = np.median(raw[k], 0), np.median(base[k], 0)
    gain = np.clip(mp / np.maximum(mb, 0.02), 0.35, 2.5)
    matched, matched_low = base * gain, b_low * gain
    # flatten the light that was baked into the photo: keep hue, take brightness from the clean map
    lw = np.array([0.2126, 0.7152, 0.0722])
    wide = masked_blur(raw, hit, N // 24)
    shade = (wide @ lw) / max(1e-4, float(np.median((wide @ lw)[k])))
    p_low = p_low / np.maximum(shade, 0.25)[..., None] ** a.delight
    detail = raw - masked_blur(raw, hit, r)
    f = np.clip(m * a.amount, 0, 1)[..., None]
    out = np.clip((matched_low * (1 - f) + p_low * f) + ((matched - matched_low) * (1 - f) + detail * f), 0, 1)
    im = bpy.data.images.new("PH_photo_diffuse.png", N, N)
    im.pixels.foreach_set(np.dstack([out, np.ones((N, N))]).astype(np.float32).ravel())
    im.update()
    im.pack()
    diff_node.image = im
    note.append(f"skin map recoloured by {gain.round(2).tolist()}, photo covers {100 * (m > 0.3).mean():.1f} % of the map")
if nrm_im:
    n = pixels(nrm_im)
    f = mask * (n.max(-1) > 0.05)
    f = np.clip(f * ph.smoothstep(blur((n.max(-1) > 0.05).astype(float), 6), 0.75, 1.0), 0, 1)[..., None]
    n = n * f + np.array([0.5, 0.5, 1.0]) * (1 - f)
    nrm_im.pixels.foreach_set(np.dstack([n, np.ones((N, N))]).astype(np.float32).ravel())
    nrm_im.update()
    nrm_im.pack()
    ph.new_node(skin_mat.node_tree, "ShaderNodeTexImage", -900, -600, "scan normals, wired by skin.py", image=nrm_im)
    note.append("normal map baked from the scan")
for im in (mask_im, col_im):
    if im:
        bpy.data.images.remove(im)
scan.hide_render = True
scan.hide_set(True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=True)
ph.say("; ".join(note) + f"; saved {a.out}")
