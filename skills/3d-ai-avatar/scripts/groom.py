"""Strand hair for an MPFB character: brows, lashes, peach fuzz, stubble/beard, scalp.

blender -b char.blend --python groom.py -- out.blend [--spec spec.json] [--only brows,lashes]

Run after skin.py (needs its masks). Each layer is a Curves object pinned to the skin, so it
follows the rig and every expression. Settings: the spec's "groom" block, see DEFAULTS.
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

DEFAULTS = {
    "color": "brown",
    "white_share": None,   # 0...1 of the strands have no pigment; None = 0.6 for grey, else 0
    "brows": {"count": 620, "length_mm": 8.5, "color": None},
    "lashes": {"upper": 150, "lower": 80, "length_mm": 9.0},
    "fuzz": {"count": 16000, "length_mm": 1.7},
    "beard": None,   # {"length_mm": 0.8, "count": 9000} is stubble; 12-25 mm is a beard
    "scalp": {"count": 90000, "top_mm": 45, "side_mm": 14, "part": "none", "lift": 0.9, "frizz": 0.3, "volume": 1.0,
              "hold": 0.0, "curl_mm": 0.0, "pitch_mm": None, "lock_mm": 9.0, "streaks": 1.0, "flyaways": 1.0},
}
COLORS = {  # melanin, redness
    "black": (0.985, 0.0), "darkbrown": (0.94, 0.0), "brown": (0.80, 0.0), "midbrown": (0.72, 0.0), "lightbrown": (0.62, 0.05),
    "auburn": (0.60, 0.80), "red": (0.38, 1.0), "darkblond": (0.40, 0.15), "blond": (0.20, 0.15),
    "grey": (0.90, 0.0), "white": (0.03, 0.0),
}

FAIR = {"midbrown": (0.078, 0.042, 0.023), "lightbrown": (0.165, 0.098, 0.052), "darkblond": (0.29, 0.195, 0.108), "blond": (0.56, 0.42, 0.26)}      # linear light, the colour of the whole hair in daylight

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--spec")
ap.add_argument("--only", default="brows,lashes,fuzz,beard,scalp")
a = ap.parse_args(ph.script_args())
spec = ph.load_json(a.spec) if a.spec else {}
G = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
for k, v in spec.get("groom", {}).items():
    if k not in G:
        ph.fail(f"unknown groom key '{k}', use {sorted(G)}")
    G[k] = {**(G[k] or {}), **v} if isinstance(v, dict) else v
rng = np.random.default_rng(spec.get("seed", 1))

body = ph.body_object()
if "ph_landmarks" not in body:
    ph.fail("no face landmarks on the body: run skin.py on an MPFB character first")
LM = {k: (np.array(v) if hasattr(v, "__len__") else v) for k, v in body["ph_landmarks"].items()}
EYE_L, EYE_R, NOSE, MOUTH = LM["eye_l"], LM["eye_r"], LM["nose_tip"], LM["mouth"]
EZ = (EYE_L[2] + EYE_R[2]) / 2


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Skin:
    """Triangles of the visible body in rest shape, with a clean UV map for hair roots."""

    def __init__(self):
        me = body.data
        self.co = ph.shape_coords(body, world=False)
        on = ph.group_weights(body, "body") > 0
        me.calc_loop_triangles()
        n = len(me.loop_triangles)
        tv, tl = np.empty(n * 3, np.int64), np.empty(n * 3, np.int64)
        me.loop_triangles.foreach_get("vertices", tv)
        me.loop_triangles.foreach_get("loops", tl)
        tv, tl = tv.reshape(-1, 3), tl.reshape(-1, 3)
        keep = on[tv].all(1)
        self.tv, tl = tv[keep], tl[keep]
        src = next(u for u in me.uv_layers if u.name != "ph_hair")
        uv = np.empty(len(me.loops) * 2, np.float32)
        src.data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        # MakeHuman's hidden helper geometry overlaps the body's UVs. Hair roots are looked up by
        # UV, so a private map moves the helpers out of the way.
        lv = np.empty(len(me.loops), np.int64)
        me.loops.foreach_get("vertex_index", lv)
        pv = np.repeat(np.arange(len(me.polygons)), [p.loop_total for p in me.polygons])
        helper = np.zeros(len(me.polygons), bool)
        np.logical_or.at(helper, pv, ~on[lv])
        uv2 = uv.copy()
        uv2[helper[pv]] += (4.0, 0.0)
        if "ph_hair" not in me.uv_layers:
            act = me.uv_layers.active_index
            me.uv_layers.new(name="ph_hair", do_init=False)
            me.uv_layers.active_index = act
        me.uv_layers["ph_hair"].data.foreach_set("uv", uv2.ravel())
        self.tuv = uv2[tl]
        self.p = self.co[self.tv]
        cr = np.cross(self.p[:, 1] - self.p[:, 0], self.p[:, 2] - self.p[:, 0])
        self.area = np.linalg.norm(cr, axis=1) / 2
        vn = np.zeros_like(self.co)
        for i in range(3):
            np.add.at(vn, self.tv[:, i], cr)
        self.vn = unit(vn)
        self.bvh = BVHTree.FromPolygons([tuple(c) for c in self.co], self.tv.tolist(), epsilon=0)

    def sample(self, count, w):
        """Random roots with density proportional to the per-vertex weight."""
        tw = w[self.tv]
        prob = self.area * tw.mean(1)
        if prob.sum() <= 0:
            ph.fail("empty hair mask")
        t = rng.choice(len(prob), int(count * 1.0), p=prob / prob.sum())
        r1, r2 = np.sqrt(rng.random(len(t))), rng.random(len(t))
        b = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)
        k = (tw[t] * b).sum(1) / np.maximum(tw[t].max(1), 1e-9) > rng.random(len(t)) * 0.9
        return self.at(t[k], b[k])

    def at(self, t, b):
        pos = (self.p[t] * b[..., None]).sum(1)
        nor = unit((self.vn[self.tv[t]] * b[..., None]).sum(1))
        uv = (self.tuv[t] * b[..., None]).sum(1)
        return pos, nor, uv, t, b

    def project(self, pts, only=None):
        """Nearest skin point; `only` limits the search to some triangles."""
        t = np.empty(len(pts), np.int64)
        q = np.empty_like(pts)
        bvh, back = self.bvh, None
        if only is not None:
            back = np.nonzero(only)[0]
            bvh = BVHTree.FromPolygons([tuple(c) for c in self.co], self.tv[back].tolist(), epsilon=0)
        for i, p in enumerate(pts):
            loc, _, fi, _ = bvh.find_nearest(Vector(p))
            t[i], q[i] = fi if back is None else back[fi], loc
        v0, v1, v2 = (self.p[t][:, i] for i in range(3))
        e0, e1, e2 = v1 - v0, v2 - v0, q - v0
        d00, d01, d11 = (e0 * e0).sum(1), (e0 * e1).sum(1), (e1 * e1).sum(1)
        d20, d21 = (e2 * e0).sum(1), (e2 * e1).sum(1)
        den = np.maximum(d00 * d11 - d01 * d01, 1e-20)
        v, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
        return self.at(t, np.clip(np.stack([1 - v - w, v, w], 1), 0, 1))

    def value(self, w, t, b):
        return (w[self.tv[t]] * b).sum(1)


SK = Skin()


def attribute(name):
    at = body.data.attributes.get(name)
    if at is None:
        ph.fail(f"mask {name} missing, run skin.py first")
    v = np.empty(len(body.data.vertices), np.float32)
    at.data.foreach_get("value", v)
    return v.astype(float)


def tangent(vec, nor):
    vec = np.broadcast_to(np.asarray(vec, float), nor.shape)
    return unit(vec - (vec * nor).sum(1, keepdims=True) * nor)


def deform_tree():
    ng = bpy.data.node_groups.get("PH_FollowSkin")
    if ng:
        return ng
    ng = bpy.data.node_groups.new("PH_FollowSkin", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    i, o = ng.nodes.new("NodeGroupInput"), ng.nodes.new("NodeGroupOutput")
    d = ng.nodes.new("GeometryNodeDeformCurvesOnSurface")
    ng.links.new(i.outputs[0], d.inputs[0])
    ng.links.new(d.outputs[0], o.inputs[0])
    return ng


def add_strands(role, pts, rad, uv, mat, tone=None):
    name = "PH_" + role
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    n, k, _ = pts.shape
    cu = bpy.data.hair_curves.new(name)
    cu.add_curves([k] * n)
    cu.attributes["position"].data.foreach_set("vector", pts.astype(np.float32).ravel())
    r = cu.attributes.get("radius") or cu.attributes.new("radius", "FLOAT", "POINT")
    r.data.foreach_set("value", rad.astype(np.float32).ravel())
    u = cu.attributes.new("surface_uv_coordinate", "FLOAT2", "CURVE")
    u.data.foreach_set("vector", uv.astype(np.float32).ravel())
    if tone is not None:
        cu.attributes.new("ph_tone", "FLOAT", "CURVE").data.foreach_set("value", np.asarray(tone, np.float32))
    cu.surface = body
    cu.surface_uv_map = "ph_hair"
    cu.materials.append(mat)
    o = bpy.data.objects.new(name, cu)
    for c in body.users_collection:
        c.objects.link(o)
    o.parent = body
    o["ph_role"] = "strands_" + role
    body.add_rest_position_attribute = True
    o.modifiers.new("Follow skin", "NODES").node_group = deform_tree()
    ph.say(f"{role}: {n} strands x {k} points")
    return o


def taper(n, k, root_um, tip=0.25, power=1.6):
    """Radius in metres from a root *diameter* in microns, one value or one per strand."""
    s = np.linspace(0, 1, k)[None]
    root = np.broadcast_to(np.asarray(root_um, float), (n,))[:, None] * 0.5e-6
    return root * (1 - (1 - tip) * s ** power)


def hair_material(name, color, rough=0.28, coat=0.0, override=None, white=None, tone=False):
    mel, red = COLORS.get(color) or ph.fail(f"hair colour '{color}' unknown, use {sorted(COLORS)}")
    m = ph.new_material(name)
    nt = m.node_tree
    K = nt.links
    hb = ph.new_node(nt, "ShaderNodeBsdfHairPrincipled", 0, 200)
    hb.parametrization = "MELANIN"
    if hasattr(hb, "model"):
        hb.model = "CHIANG"

    def put(k, v):
        if k in hb.inputs:
            hb.inputs[k].default_value = v
    put("Melanin", mel)
    put("Melanin Redness", red)
    fair = FAIR.get(color)
    if fair:                                                        # by pigment, light that goes from strand to strand turns fair hair orange. So fair hair gets the colour it should have as a whole
        hb.parametrization = "COLOR"
        put("Color", (*fair, 1))
    fair_out = None
    if tone:                                                        # locks and single strands differ, as sun and age make them
        at = ph.new_node(nt, "ShaderNodeAttribute", -700, 300, attribute_name="ph_tone")
        if fair:
            sc_ = ph.new_node(nt, "ShaderNodeVectorMath", -300, 300, operation="SCALE")
            sc_.inputs[0].default_value = fair
            K.new(at.outputs["Fac"], sc_.inputs["Scale"])
            K.new(sc_.outputs[0], hb.inputs["Color"])
            fair_out = sc_.outputs[0]
        else:
            K.new(ph.math_node(nt, "DIVIDE", mel, ph.math_node(nt, "POWER", at.outputs["Fac"], 0.35), clamp=True), hb.inputs["Melanin"])
    put("Roughness", rough)
    put("Radial Roughness", 0.3)
    put("Coat", coat)
    put("IOR", 1.55)
    put("Random Color", 0.12)
    put("Random Roughness", 0.15)
    for k, v in (override or {}).items():
        put(k, v)
    out = ph.new_node(nt, "ShaderNodeOutputMaterial", 500, 200)
    out.target = "CYCLES"
    shader = hb.outputs[0]
    pb = ph.new_node(nt, "ShaderNodeBsdfPrincipled", 0, -200)
    dens = -np.log(max(1e-4, 1 - mel))
    base = np.exp(-2.4 * dens * (np.array([0.419, 0.697, 1.37]) * (1 - red) + np.array([0.187, 0.4, 1.05]) * red)) * 0.8
    base = 0.65 * base + 0.35 * base @ np.array([0.21, 0.72, 0.07])     # one bounce: less saturated than the fibre
    pb.inputs["Base Color"].default_value = (*[float(b) for b in base], 1)
    pb.inputs["Roughness"].default_value = 0.6
    pb.inputs["Specular IOR Level"].default_value = 0.12    # EEVEE strands are a pixel wide: full shine bleaches them
    if white is None:
        white = (0.6 if color == "grey" else 0.0) if G["white_share"] is None else float(G["white_share"])
    if color == "white":
        white = 0.0
    elif white > 0:
        # Grey hair is a mix of white and still pigmented strands, not a pale brown on every strand.
        hi = ph.new_node(nt, "ShaderNodeHairInfo", -700, 0)
        lt = ph.new_node(nt, "ShaderNodeMath", -500, 0, "white strands", operation="LESS_THAN")
        K.new(hi.outputs["Random"], lt.inputs[0])
        lt.inputs[1].default_value = white
        if fair:                                                    # the colour mode has no melanin input
            fw = ph.new_node(nt, "ShaderNodeMix", -120, 420, data_type="RGBA")
            ci = [s_ for s_ in fw.inputs if s_.type == "RGBA"]
            ci[0].default_value, ci[1].default_value = (*fair, 1), (0.80, 0.79, 0.76, 1)
            if fair_out:
                K.new(fair_out, ci[0])
            K.new(lt.outputs[0], fw.inputs[0])
            K.new(next(s_ for s_ in fw.outputs if s_.type == "RGBA"), hb.inputs["Color"])
        else:
            mm = ph.new_node(nt, "ShaderNodeMapRange", -300, 100)
            mm.inputs["To Min"].default_value, mm.inputs["To Max"].default_value = mel, 0.02
            K.new(lt.outputs[0], mm.inputs["Value"])
            K.new(mm.outputs[0], hb.inputs["Melanin"])
        mc = ph.new_node(nt, "ShaderNodeMix", -300, -250, data_type="RGBA")
        cs = [s_ for s_ in mc.inputs if s_.type == "RGBA"]
        cs[0].default_value, cs[1].default_value = pb.inputs["Base Color"].default_value, (0.72, 0.71, 0.69, 1)
        K.new(lt.outputs[0], mc.inputs[0])
        K.new(next(s_ for s_ in mc.outputs if s_.type == "RGBA"), pb.inputs["Base Color"])
    if color == "white" or white > 0:
        # White hair is colourless, not white. Doing it honestly needs huge bounce counts, so mix in
        # a slightly metallic, transmissive Principled (Blender Conference talk, 11:50).
        pb.inputs["Metallic"].default_value = 0.35
        pb.inputs["Transmission Weight"].default_value = 0.4
        mx = ph.new_node(nt, "ShaderNodeMixShader", 260, 200)
        mx.inputs[0].default_value = 0.4
        K.new(hb.outputs[0], mx.inputs[1])
        K.new(pb.outputs[0], mx.inputs[2])
        shader = mx.outputs[0]
    K.new(shader, out.inputs["Surface"])
    ee = ph.new_node(nt, "ShaderNodeOutputMaterial", 500, -200)   # EEVEE has no hair BSDF
    ee.target = "EEVEE"
    K.new(pb.outputs[0], ee.inputs["Surface"])
    return m


def short_strands(pos, nor, flow, length, k, angle, bend=0.35, wobble=0.06):
    """Simple bent hairs. angle = radians off the skin at the root, bend = settling towards it."""
    n = len(pos)
    s = np.linspace(0, 1, k)
    pts = np.empty((n, k, 3))
    pts[:, 0] = pos - nor * 0.00012
    side = np.cross(nor, flow)
    cu = rng.normal(0, wobble, (n, 1))
    ang = np.broadcast_to(np.asarray(angle, float), (n,))[:, None]
    for i in range(1, k):
        an = ang * (1 - bend * s[i])
        d = unit(flow * np.cos(an) + nor * np.sin(an) + side * cu * (0.4 + s[i]))
        pts[:, i] = pts[:, i - 1] + d * (length / (k - 1))[:, None]
    return pts


# --- brows: density and shape from the chosen MakeHuman card, hair from us -------------------
def image_alpha(obj):
    for m in obj.data.materials:
        for nd in m.node_tree.nodes:
            if nd.type == "TEX_IMAGE" and nd.image and nd.image.size[0]:
                w, h = nd.image.size
                px = np.empty(w * h * 4, np.float32)
                nd.image.pixels.foreach_get(px)
                return px.reshape(h, w, 4)[..., 3]
    return None


def brows():
    cards = [o for o in ph.tagged("brow_cards")]
    if not cards:
        return ph.say("brows: no eyebrow card to take the shape from, skipped")
    c = cards[0]
    me = c.data
    co = ph.shape_coords(c, world=False)
    al = image_alpha(c)
    me.calc_loop_triangles()
    tv = np.array([t.vertices[:] for t in me.loop_triangles])
    tl = np.array([t.loops[:] for t in me.loop_triangles])
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    tuv = uv.reshape(-1, 2)[tl]
    p = co[tv]
    ar = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    S = G["brows"]
    n = int(S["count"]) * 2 * 14
    t = rng.choice(len(ar), n, p=ar / ar.sum())
    r1, r2 = np.sqrt(rng.random(n)), rng.random(n)
    b = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)[..., None]
    q, quv = (p[t] * b).sum(1), (tuv[t] * b).sum(1)
    if al is not None:
        h, w = al.shape
        op = al[(np.clip(quv[:, 1] % 1, 0, 0.999) * h).astype(int), (np.clip(quv[:, 0] % 1, 0, 0.999) * w).astype(int)]
        q = q[op > 0.25 + 0.6 * rng.random(n)]
    q = q[:int(S["count"]) * 2]
    pos, nor, ruv, _, _ = SK.project(q)
    sx = np.sign(pos[:, 0])
    ax = np.abs(pos[:, 0])
    lo, hi = np.percentile(ax, (1, 99))
    u = np.clip((ax - lo) / (hi - lo), 0, 1)
    # height inside the brow at this point along it
    bins = np.clip((u * 12).astype(int), 0, 11)
    mid = np.array([np.median(pos[bins == i, 2]) if (bins == i).any() else 0 for i in range(12)])
    half = np.array([np.ptp(pos[bins == i, 2]) / 2 + 1e-4 if (bins == i).any() else 1 for i in range(12)])
    v = np.clip((pos[:, 2] - mid[bins]) / half[bins], -1, 1)
    slope = np.gradient(mid, (hi - lo) / 12)[bins]
    along = np.stack([sx, np.zeros_like(sx), slope], 1)
    # nearly upright at the inner end, combed outwards further along, upper hairs lie down
    rise = 1.7 * (1 - u) ** 2.2 - 0.55 * v * ph.smoothstep(u, 0.1, 0.5) + 0.12 + rng.normal(0, 0.12, len(u))
    flow = tangent(along + np.array([0, 0, 1.0]) * rise[:, None], nor)
    ln = S["length_mm"] * 1e-3 * (0.62 + 0.5 * np.sin(np.pi * np.clip(u * 0.85 + 0.12, 0, 1))) * rng.uniform(0.65, 1.1, len(u))
    pts = short_strands(pos, nor, flow, ln, 6, rng.uniform(0.18, 0.42, len(u)), 0.75, 0.10)
    mat = hair_material("PH_Hair_Brows", S["color"] or G["color"], 0.35, white=0.35 if G["color"] == "grey" else 0.0)
    add_strands("brows", pts, taper(len(pts), 6, rng.uniform(55, 85, len(pts)), 0.18), ruv, mat)
    c.hide_render = c.hide_viewport = True


# --- lashes ---------------------------------------------------------------------------------
def lashes():
    cards = [o for o in ph.tagged("lash_cards")]
    if not cards:
        return ph.say("lashes: no eyelash cards to take the lid line from, skipped")
    c = cards[0]
    co = ph.shape_coords(c, world=False)
    S = G["lashes"]
    P, R, U = [], [], []
    for eye, sx in ((EYE_L, 1), (EYE_R, -1)):
        side = co[co[:, 0] * sx > 0]
        near = np.array([SK.bvh.find_nearest(Vector(q))[3] for q in side])
        # root on the outer face of the lid: the rim folds inwards in a blink and would swallow the lashes
        mid = SK.p.mean(1) - eye
        far = np.linalg.norm(mid, axis=1)
        fn = unit(np.cross(SK.p[:, 1] - SK.p[:, 0], SK.p[:, 2] - SK.p[:, 0]))
        outer = (far < 0.035) & ((fn * mid).sum(1) > 0.6 * far)
        for up in (True, False):
            # card vertices touching the lid margin give the root line
            half = side[:, 2] > np.median(side[:, 2])
            sel = (half == up) & (near < np.percentile(near[half == up], 35))
            q = side[sel]
            t = (q[:, 0] - eye[0]) * sx / 0.017
            deg_ = 3
            fz, fy = np.polyfit(t, q[:, 2], deg_), np.polyfit(t, q[:, 1], deg_)
            n = int(S["upper" if up else "lower"])
            lo, hi = np.percentile(t, (3, 98))
            grp = np.linspace(lo, hi, max(6, n // 4))
            tt = np.sort(rng.uniform(lo, hi, n) if n else [])
            near_g = grp[np.abs(tt[:, None] - grp[None]).argmin(1)]
            root = np.stack([eye[0] + sx * 0.017 * tt, np.polyval(fy, tt), np.polyval(fz, tt)], 1)
            pos, nor, ruv, _, _ = SK.project(root, outer)
            f = (tt - lo) / (hi - lo)
            ln = S["length_mm"] * 1e-3 * (1.0 if up else 0.58) * (0.55 + 0.55 * np.sin(np.pi * np.clip(f * 0.8 + 0.18, 0, 1)))
            ln = ln * rng.uniform(0.75, 1.08, n)
            # fan: inner lashes lean to the nose, outer ones to the temple; clump tips in little groups
            fan = (f - 0.42) * 1.5 + (near_g - tt) * 0.9 + rng.normal(0, 0.07, n)
            k = 8
            pts = np.empty((n, k, 3))
            pts[:, 0] = pos
            for i in range(1, k):
                s = i / (k - 1)
                lift = (-0.28 + 1.55 * s) if up else (-0.35 - 0.55 * s + 0.35 * s * s)
                d = np.stack([sx * fan * (0.7 + 0.3 * s), np.full(n, -1.0), np.full(n, lift)], 1)
                pts[:, i] = pts[:, i - 1] + unit(d) * (ln / (k - 1))[:, None]
            P.append(pts)
            R.append(taper(n, k, rng.uniform(70, 100, n) * (1 if up else 0.75), 0.12, 1.2))
            U.append(ruv)
    dark = "black" if G["color"] in ("black", "darkbrown", "brown") else "darkbrown"
    add_strands("lashes", np.concatenate(P), np.concatenate(R), np.concatenate(U),
                hair_material("PH_Hair_Lashes", dark, 0.3))
    c.hide_render = c.hide_viewport = True


# --- peach fuzz -----------------------------------------------------------------------------
def face_flow(pos, nor):
    """Down and outwards from the nose, back towards the ears on the cheeks."""
    out = pos - np.array([0, NOSE[1], NOSE[2] + 0.02])
    v = np.stack([np.sign(pos[:, 0]) * np.clip(np.abs(out[:, 0]) * 22, 0, 0.9), np.clip(np.abs(pos[:, 0]) * 14, 0, 0.8),
                  np.where(pos[:, 2] > EZ + 0.02, 0.5, -0.9)], 1)
    return tangent(v + rng.normal(0, 0.18, v.shape), nor)


def fuzz():
    S = G["fuzz"]
    z, y = SK.co[:, 2], SK.co[:, 1]
    w = ph.smoothstep(z, MOUTH[2] - 0.11, MOUTH[2] - 0.05) * (1 - ph.smoothstep(z, EZ + 0.07, EZ + 0.10))
    w = np.maximum(w * ph.smoothstep(y, LM["ear_y"] + 0.05, LM["ear_y"] + 0.02), attribute("ph_ears") * 0.8)
    lips = attribute("ph_lips")
    w *= np.clip(1 - 6 * lips, 0, 1) * np.clip(1 - 1.15 * attribute("ph_lids"), 0, 1)
    w[ph.group_weights(body, "scalp") > 0] = 0
    nose = attribute("ph_nose")
    # inside of mouth, nostrils and eye sockets faces backwards: keep the outside only
    w *= ph.smoothstep((SK.vn * unit(SK.co - np.array([0, LM["ear_y"] + 0.02, EZ - 0.02]))).sum(1), -0.05, 0.25)
    pos, nor, uv, t, b = SK.sample(S["count"], w * (1 + 0.6 * nose))
    nz = SK.value(nose, t, b)
    ln = S["length_mm"] * 1e-3 * rng.uniform(0.5, 1.25, len(pos)) * (1 - 0.55 * np.clip(nz, 0, 1))
    pts = short_strands(pos, nor, face_flow(pos, nor), ln, 4, rng.uniform(0.35, 0.75, len(pos)), 0.5, 0.12)
    mat = hair_material("PH_Hair_Fuzz", "blond", 0.3, 0.3, {"Melanin": 0.1, "Melanin Redness": 1.0})
    add_strands("fuzz", pts, taper(len(pts), 4, rng.uniform(14, 24, len(pts)), 0.3), uv, mat)


# --- strands that grow, fall and avoid the body ------------------------------------------------
def grow(pos, nor, flow, length, k, lift, gravity, frizz, gap, hold=0.0):
    n = len(pos)
    pts = np.empty((n, k, 3))
    pts[:, 0] = pos - nor * 0.0003
    step = (length / (k - 1))[:, None]
    d = unit(nor * lift[:, None] + flow)
    fq = rng.normal(0, 1, (n, 3))
    down = np.array([0, 0, -1.0])
    for i in range(1, k):
        s = i / (k - 1)
        swirl = np.stack([np.sin(fq[:, 0] * 3 + s * 7), np.sin(fq[:, 1] * 3 + s * 6), np.sin(fq[:, 2] * 3 + s * 8)], 1)
        gone = length * s                                     # stiff near the root, hanging further out
        hang = (1 - np.exp(-gone / 0.075))[:, None] * (1 - hold)
        want = flow * (1 - hang) * (1 - 0.4 * s) + down * (gravity * s * (1 - hold))[:, None] + down * hang * 1.6 + swirl * frizz * 0.22
        d = unit(d * 0.55 + unit(want) * 0.45 + nor * (lift * 0.25 * (1 - s))[:, None])
        q = pts[:, i - 1] + d * step
        for j in range(n):
            loc, no, _, dist = SK.bvh.find_nearest(Vector(q[j]))
            if loc is None:
                continue
            g = gap[j] * min(1.0, 0.35 + s)
            sd = (Vector(q[j]) - loc).dot(no)
            if sd < g:
                q[j] = np.array(loc) + np.array(no) * g
            elif hold:                                        # combed hair follows the skull round
                q[j] -= np.array(no) * (sd - g) * 0.6 * hold
                away = max(0.0, float(d[j] @ np.array(no)))
                d[j] -= np.array(no) * away * hold
        pts[:, i] = q
    return pts


def children(gp, gn, pos, nor, frac, spread):
    """Many strands from few guides: each follows the 3 nearest guides, trimmed to its own length."""
    from mathutils.kdtree import KDTree
    n, k = len(pos), gp.shape[1]
    kd = KDTree(len(gp))
    for i, q in enumerate(gp[:, 0]):
        kd.insert(Vector(q), i)
    kd.balance()
    idx, dist = np.empty((n, 3), np.int64), np.empty((n, 3))
    for i, q in enumerate(pos):
        for j, (_, ix, d) in enumerate(kd.find_n(Vector(q), 3)):
            idx[i, j], dist[i, j] = ix, d
    rel = gp - gp[:, :1]
    # guides on the other side of a parting point elsewhere: listen to the nearest one only
    agree = np.stack([(unit(rel[idx[:, j], k // 2]) * unit(rel[idx[:, 0], k // 2])).sum(1) > 0.8 for j in range(3)], 1)
    w = agree / (dist + 3e-4) ** 2 * rng.uniform(0.3, 1.0, (n, 3))
    w /= w.sum(1, keepdims=True)
    path = (rel[idx] * w[..., None, None]).sum(1)
    s = np.linspace(0, 1, k)[None] * np.clip(frac, 0.05, 1)[:, None] * (k - 1)
    lo = np.minimum(s.astype(int), k - 2)
    f = (s - lo)[..., None]
    row = np.arange(n)[:, None]
    path = path[row, lo] * (1 - f) + path[row, lo + 1] * f
    t = np.linspace(0, 1, k)[None, :, None]
    path = path + rng.normal(0, spread, (n, 1, 3)) * t + nor[:, None] * (np.abs(rng.normal(0, spread, (n, 1, 1))) * np.sqrt(t))
    return pos[:, None] - nor[:, None] * 0.0003 * (1 - t) + path


def clump(pts, amount, per):
    """Pull tips towards a neighbour strand; real hair hangs in locks."""
    n = len(pts)
    from mathutils.kdtree import KDTree
    c = rng.choice(n, max(2, n // per), replace=False)
    kd = KDTree(len(c))
    for i, j in enumerate(c):
        kd.insert(Vector(pts[j, 0]), i)
    kd.balance()
    near = np.array([c[kd.find(Vector(p))[1]] for p in pts[:, 0]])
    s = np.linspace(0, 1, pts.shape[1])[None, :, None] ** 1.4
    off = pts[near] - pts[near][:, :1] + pts[:, :1]      # neighbour's path from my own root
    tgt = 0.35 * off + 0.65 * pts[near]
    am = amount * rng.uniform(0.35, 1.0, (n, 1, 1))
    return pts * (1 - am * s) + tgt * (am * s)


def comb(pts, nor, size, depth, grey):
    """Combed hair lies in locks: every lock gathers, rides a little higher or lower than its neighbour and has its own tone. This is what a smooth cap of hair lacks."""
    from mathutils.kdtree import KDTree
    n, k, _ = pts.shape
    mid = pts[:, k // 3]
    grid = {}                                                       # centres about `size` apart
    for i in rng.permutation(n)[:min(n, 9000)]:
        key = tuple((pts[i, 0] / size).astype(int))
        if key not in grid:
            grid[key] = i
    c = np.array(list(grid.values()))
    kd = KDTree(len(c))
    for i, j in enumerate(c):
        kd.insert(Vector(mid[j]), i)
    kd.balance()
    lock = np.array([kd.find(Vector(p))[1] for p in mid])
    t = np.linspace(0, 1, k)[None, :, None]
    own, lead = pts, pts[c[lock]]
    d = np.linalg.norm(own - lead, axis=2, keepdims=True)
    pull = 0.62 * np.clip(t / 0.35, 0, 1) * np.exp(-(d / (2.2 * size)) ** 2) * rng.uniform(0.3, 1, (n, 1, 1))
    r = np.linalg.norm(mid - mid[c[lock]], axis=1) / size            # 0 in the middle of a lock, about 1 at its edge
    lift = rng.uniform(-1, 1, len(c))[lock] * 0.45 + 0.75 * (1 - np.clip(r, 0, 1.2))
    out = pts * (1 - pull) + lead * pull + nor[:, None] * (lift * depth)[:, None, None] * np.clip(t / 0.25, 0, 1)
    wave = np.sin(mid @ np.array([170.0, 60, 90])) * 0.5 + 0.5
    tone = 0.80 + 0.34 * rng.random(len(c))[lock] + 0.16 * wave + rng.normal(0, 0.11, n) - 0.16 * np.clip(r, 0, 1)
    return out, 1 + (np.clip(tone, 0.55, 1.6) - 1) * grey


def stray(pts, nor, share, far):
    """A few hairs that did not stay where the comb put them."""
    n, k, _ = pts.shape
    i = np.nonzero(rng.random(n) < share)[0]
    t = np.linspace(0, 1, k)[None, :, None]
    side = np.cross(unit(pts[i, -1] - pts[i, 0]), nor[i])
    amp = far * rng.uniform(0.2, 1, (len(i), 1, 1)) ** 2
    pts = pts.copy()
    pts[i] += amp * (nor[i][:, None] * np.sin(np.pi * np.clip(t, 0, .85)) + side[:, None] * rng.normal(0, .8, (len(i), 1, 1)) * t ** 1.5)
    return pts


def coil(pts, radius, pitch, per):
    """Wind the strands around their own path. Neighbours share a phase, which makes ringlets."""
    from mathutils.kdtree import KDTree
    n, k0, _ = pts.shape
    arc = np.linalg.norm(np.diff(pts, axis=1), axis=2).sum(1)
    k = int(np.clip(np.percentile(arc, 90) / pitch * 7, k0, 72))
    s = np.linspace(0, k0 - 1, k)
    lo = np.minimum(s.astype(int), k0 - 2)
    f = (s - lo)[None, :, None]
    p = pts[:, lo] * (1 - f) + pts[:, lo + 1] * f
    c = rng.choice(n, max(2, n // per), replace=False)
    kd = KDTree(len(c))
    for i, j in enumerate(c):
        kd.insert(Vector(pts[j, 0]), i)
    kd.balance()
    lock = np.array([kd.find(Vector(q))[1] for q in pts[:, 0]])
    if radius > 0.003:
        # a ringlet is one thick rope of hair: gather each lock around its centre, leave a few strays
        s_ = np.linspace(0, 1, k)[None, :, None]
        own = p - p[:, :1]
        rope = p[c][lock] - p[c][lock][:, :1]
        off = p[:, :1] - p[c][lock][:, :1]
        keep = np.clip(1 - 0.86 * np.clip(s_ / 0.3, 0, 1) ** 0.8, 0, 1)
        stray = (rng.random(n) < 0.10)[:, None, None]
        p = np.where(stray, p[:, :1] + own, p[c][lock][:, :1] + rope + off * keep)
    tan = unit(np.gradient(p, axis=1))
    # an axis across the plane the lock falls in is never parallel to the strand
    ref = np.cross(tan[c][:, 0], unit(tan[c][:, -1] + np.array([0.13, 0.21, -0.4])))
    ref = unit(ref + 1e-6)[lock][:, None]
    u = unit(ref - (ref * tan).sum(2, keepdims=True) * tan)
    v = np.cross(tan, u)
    run = arc[:, None] * np.linspace(0, 1, k)[None]
    turn = pitch * rng.uniform(0.8, 1.25, len(c))[lock][:, None]
    hand = np.where(rng.random(len(c)) < 0.5, 1.0, -1.0)[lock][:, None]
    phase = rng.uniform(0, 6.28, len(c))[lock][:, None] + rng.normal(0, 0.35 if radius < 0.003 else 0.22, (n, 1)) + hand * 6.283 * run / turn
    r = radius * rng.uniform(0.6, 1.1, (n, 1)) * np.clip(run / (1.2 * turn), 0, 1)
    return p + (r * np.cos(phase))[..., None] * u + (r * np.sin(phase))[..., None] * v


def beard():
    S = G["beard"]
    if not S:
        return
    lm = S["length_mm"] * 1e-3
    w = attribute("ph_beard")
    w = np.where(w > 0.12, w, 0)
    pos, nor, uv, t, b = SK.sample(S.get("count", 9000), w)
    m = SK.value(w, t, b)
    v = np.stack([np.sign(pos[:, 0]) * np.clip(np.abs(pos[:, 0]) * 8, 0, 0.35),
                  np.full(len(pos), 0.05), np.full(len(pos), -1.0)], 1)
    flow = tangent(v + rng.normal(0, 0.14, v.shape), nor)
    ln = lm * rng.uniform(0.6, 1.15, len(pos)) * (0.45 + 0.55 * np.clip(m, 0, 1))
    um = rng.uniform(70, 110, len(pos)) * (0.6 + 0.4 * np.clip(m * 1.3, 0, 1))   # finer at the border
    if lm < 0.004:
        pts = short_strands(pos, nor, flow, ln, 4, rng.uniform(0.5, 1.0, len(pos)), 0.3, 0.12)
    else:
        n = len(pos)
        pts = grow(pos, nor, flow, ln, 8, np.full(n, 0.75), np.full(n, 0.5), 0.9, np.full(n, 0.0012) + rng.random(n) * lm * 0.18)
        pts = clump(pts, 0.35, 14)
    add_strands("beard", pts, taper(len(pts), pts.shape[1], um, 0.45), uv,
                hair_material("PH_Hair_Beard", S.get("color") or G["color"], 0.32))


def scalp():
    S = G["scalp"]
    if not S:
        return
    mask = (ph.group_weights(body, "scalp") > 0).astype(float)
    ed = np.array([e.vertices[:] for e in body.data.edges])
    for _ in range(2):   # soften the mask edge into a hairline
        s, d = np.zeros(len(mask)), np.zeros(len(mask))
        for i, j in (ed.T, ed.T[::-1]):
            np.add.at(s, i, mask[j])
            np.add.at(d, i, 1)
        mask = 0.5 * mask + 0.5 * s / np.maximum(d, 1)
    mask = np.clip((mask - 0.22) / 0.55, 0, 1) * (attribute("ph_ears") < 0.35)
    pos, nor, uv, t, b = SK.sample(S["count"], mask)
    n = len(pos)
    m = np.clip(SK.value(mask, t, b), 0, 1)
    head = SK.co[ph.group_weights(body, "scalp") > 0]
    top, back = head[:, 2].max(), head[:, 1].max()
    front = head[:, 1].min()
    x, y, z = pos.T
    hz = ph.smoothstep(z, EZ + 0.022, EZ + 0.062)              # 0 = sides and nape, 1 = top
    ln = (S["side_mm"] + (S["top_mm"] - S["side_mm"]) * hz) * 1e-3
    patch = 0.5 + 0.5 * np.sin(pos[:, 0] * 170 + 2 * np.sin(pos[:, 1] * 90)) * np.sin(pos[:, 1] * 140 + pos[:, 2] * 60)
    trim = rng.uniform(0.62, 1.0, n) if S["top_mm"] < 90 else rng.uniform(0.75, 1.0, n)
    ln *= (0.82 + 0.3 * patch) * (0.35 + 0.65 * ph.smoothstep(m, 0.05, 0.6))
    whorl = np.array([0.012, back - 0.045, top - 0.012])
    away = tangent(pos - whorl, nor)
    part = S["part"]
    if part == "none":                                        # forwards on top, down at the sides
        want = np.stack([x * 4 + 0.35, np.full(n, -0.8), np.full(n, -0.05)], 1) * hz[:, None] \
            + np.stack([np.zeros(n), np.full(n, 0.35), np.full(n, -1.0)], 1) * (1 - hz)[:, None]
        flow = tangent(0.45 * away + unit(want), nor)
    elif part == "back":
        want = np.stack([x * 3, np.full(n, 1.0), np.full(n, 0.1)], 1)
        want = want * hz[:, None] + np.stack([np.zeros(n), np.full(n, 0.8), np.full(n, -0.8 + 0.5 * float(S["hold"]))], 1) * (1 - hz)[:, None]
        flow = tangent(want, nor)
    elif part in ("left", "right", "center"):
        px = {"left": 0.028, "right": -0.028, "center": 0.0}[part]
        sgn = np.where(x > px, 1.0, -1.0)
        want = np.stack([sgn * (0.35 + 0.65 * hz), 0.25 + 0.2 * (y - front) / (back - front), -0.35 - 0.6 * (1 - hz)], 1)
        flow = tangent(want, nor)
    elif part == "out":                                       # afro: straight out from the head
        flow = tangent(np.array([0, 0, 1.0]), nor)
    else:
        ph.fail("part must be none, back, left, right, center or out")
    # slow variation so neighbours agree and distant areas do not
    q = pos * 34
    drift = np.stack([np.sin(q[:, 1] * 1.3 + q[:, 2]), np.sin(q[:, 0] * 1.1 - q[:, 2] * 0.7), np.sin(q[:, 0] + q[:, 1] * 0.9)], 1)
    flow = tangent(flow + 0.30 * drift + rng.normal(0, 0.10, (n, 3)), nor)
    longest = float(ln.max())
    k = int(np.clip(5 + longest * 1000 / 9, 6, 26))
    lift = np.full(n, float(S["lift"])) * rng.uniform(0.7, 1.3, n) / (1 + longest * 6)
    # locks ride at different heights: volume comes from uneven layers, not from an even shell
    layer = np.clip(0.55 * rng.random(n) + 0.75 * patch * rng.uniform(0.6, 1.0, n), 0, 1.2)
    gap = 0.0008 + float(S["volume"]) * layer * (min(0.026, 0.003 + longest * 0.42) if longest < 0.09 else 0.014) * (0.25 + 0.75 * m) * (0.22 + 0.78 * hz)
    grav = np.clip(ln * 14, 0.05, 2.2)
    curl = float(S["curl_mm"]) * 1e-3
    pitch = float(S["pitch_mm"] or 3.5 * S["curl_mm"] + 3) * 1e-3
    if part == "out":
        mid = np.array([0, (front + back) / 2, EZ + 0.03])
        out = unit(0.45 * nor + 0.55 * unit(pos - mid) + 0.10 * drift + rng.normal(0, 0.06, (n, 3)))
        pts = pos[:, None] + out[:, None] * (ln * trim)[:, None, None] * np.linspace(0, 1, 8)[None, :, None]
    else:
        gap = gap + curl * (0.3 + 0.7 * hz)
        g = rng.permutation(n)[:min(n, max(2500, n // 9))]    # collision-tested guides
        pts = grow(pos[g], nor[g], flow[g], ln[g], k, lift[g], grav[g], float(S["frizz"]), gap[g], float(S["hold"]))
        pts = children(pts, nor[g], pos, nor, trim, 0.0012 + 0.02 * longest * float(S["frizz"]))
    if longest > 0.012 and part != "out":
        pts = clump(pts, 0.55, 70)
        pts = clump(pts, 0.35, 12)
    tone = np.ones(n)
    if part != "out" and longest > 0.03:
        pts, tone = comb(pts, nor, float(S["lock_mm"]) * 1e-3, 0.0011 if S["hold"] > 0.5 else 0.0018, float(S["streaks"]))
    if part != "out" and S["flyaways"] > 0:
        pts = stray(pts, nor, 0.012 * float(S["flyaways"]), min(0.014, 0.25 * longest))
    if curl > 0:
        pts = coil(pts, curl, pitch, 25 if part == "out" else max(40, n // 260))
        k = pts.shape[1]
    # thickness gradient: fine hairs at the hairline are what separates hair from a wig (10:40)
    um = rng.uniform(62, 92, n) * (0.42 + 0.58 * ph.smoothstep(m, 0.05, 0.75))
    mat = hair_material("PH_Hair_Scalp", S.get("color") or G["color"], tone=True)
    add_strands("scalp", pts, taper(n, k, um, 0.35, 2.5), uv, mat, tone)
    # skin glowing through the hair is what makes it look like a lit cap: tint the scalp underneath
    ph.set_attribute(body, "ph_scalp", ph.smoothstep(mask, 0.15, 0.9) * (0.9 if longest > 0.02 else 0.6))
    ph.pack_masks(body)
    mel = COLORS[S.get("color") or G["color"]][0]
    body["ph_hair_color"] = [round(0.20 + 0.65 * (1 - mel) * f, 3) for f in (0.93, 1.0, 1.0)]   # multiplies the skin
    if (S.get("color") or G["color"]) in FAIR:                      # skin that is only darkened turns orange, and thin fair hair shows it as a band along the hairline
        body["ph_hair_color"] = [round(f * float(np.interp(mel, (0.20, 0.40, 0.62, 0.72), (1.35, 1.0, 0.75, 0.55))), 3) for f in (0.30, 0.42, 0.50)]
    for o in ph.tagged("hair_cards"):
        o.hide_render = o.hide_viewport = True


jobs = {"brows": brows, "lashes": lashes, "fuzz": fuzz, "beard": beard, "scalp": scalp}
for nm in a.only.split(","):
    if nm not in jobs:
        ph.fail(f"unknown layer {nm}")
    if G[nm]:
        jobs[nm]()
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=True)
ph.say(f"saved {a.out}")
