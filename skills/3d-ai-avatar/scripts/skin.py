"""Photoreal skin and eyes.

MPFB character (made by build_human.py):
  blender -b char.blend --python skin.py -- out.blend [--spec spec.json]
Imported character (Daz, Character Creator, MetaHuman, any textured mesh):
  blender -b char.blend --python skin.py -- out.blend --object Body --material Head
        [--diffuse d.png --normal n.png --rough r.png --spec-map so.png]
  Maps left out are found among the material's own image nodes by file name.

Look settings come from the spec's "skin_look" block, see DEFAULTS.
"""
import argparse
import os
import re
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_common as ph  # noqa: E402

DEFAULTS = {
    "redness": 0.5,         # nose, cheeks, ears
    "oil": 0.45,            # shine of forehead and nose
    "pores": 1.0,           # micro relief multiplier
    "mottling": 0.6,        # uneven colour
    "freckles": 0.0,
    "moles": 0.35,
    "beard_shadow": 0.0,    # 0.3-0.5 for shaved men
    "under_eye": 0.35,
    "tone": [1.0, 1.0, 1.0],  # multiplies the colour map
    "brightness": -0.03, "contrast": 0.04,   # values from the Daz video, 8:20
    "roughness": 0.52,
    "sss_floor": 0.75,      # scattering of thick areas; lips/ears/nostrils stay at 1
    "forehead_lines": 0.15, "frown_lines": 0.1, "crows_feet": 0.15,  # at rest
    "pupil_mm": 3.6, "iris": None, "sclera_veins": 0.5,
}
MASKS = ("lips", "ears", "nose", "cheeks", "forehead", "lids", "glabella", "crow", "beard", "pores", "wet", "socket")
IRIS = {  # inner ring, outer ring
    "brown": ((0.15, 0.062, 0.021), (0.055, 0.02, 0.009)),
    "brownlight": ((0.36, 0.17, 0.05), (0.13, 0.05, 0.017)),
    "green": ((0.25, 0.19, 0.055), (0.10, 0.155, 0.065)),
    "blue": ((0.25, 0.25, 0.19), (0.10, 0.155, 0.215)),
    "bluegreen": ((0.24, 0.24, 0.12), (0.07, 0.18, 0.19)),
    "lightblue": ((0.33, 0.37, 0.33), (0.16, 0.28, 0.40)),
    "grey": ((0.25, 0.25, 0.22), (0.13, 0.16, 0.19)),
}

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--spec")
ap.add_argument("--object")
ap.add_argument("--material")
for m in ("diffuse", "normal", "rough", "spec-map"):
    ap.add_argument("--" + m)
a = ap.parse_args(ph.script_args())
spec = ph.load_json(a.spec) if a.spec else {}
L = {**DEFAULTS, **spec.get("skin_look", {})}
unknown = set(L) - set(DEFAULTS)
if unknown:
    ph.fail(f"unknown skin_look keys {sorted(unknown)}")
L["iris"] = L["iris"] or spec.get("eye_color", "brown")

body = bpy.data.objects.get(a.object) if a.object else ph.body_object()
if body is None:
    ph.fail(f"no object named {a.object}")
is_mpfb = "lips" in body.vertex_groups and "joint-l-eye" in body.vertex_groups


# --- where things are on the face --------------------------------------------
smooth = ph.smooth_field


def write_masks():
    me = body.data
    co = ph.shape_coords(body, world=False)
    rest = me.attributes.get("ph_rest") or me.attributes.new("ph_rest", "FLOAT_VECTOR", "POINT")
    rest.data.foreach_set("vector", co.astype(np.float32).ravel())
    names = MASKS
    if not is_mpfb:
        for n in names:
            ph.set_attribute(body, "ph_" + n, np.full(len(co), 0.6 if n == "pores" else 0.0))
        return
    g = {n: ph.group_weights(body, n) for n in ("lips", "ears", "scalp", "body")}
    el, er = (co[ph.group_weights(body, f"joint-{s}-eye") > 0].mean(0) for s in "lr")
    ez = (el[2] + er[2]) / 2
    ex = (el[0] - er[0]) / 2
    lip = co[g["lips"] > 0]
    mz, my = lip[:, 2].mean(), lip[:, 1].min()
    mw = np.ptp(lip[:, 0]) / 2
    x, y, z = co.T
    ax = np.abs(x)
    on = g["body"] > 0
    mid = on & (ax < 0.012) & (z > mz + 0.012) & (z < ez)
    tip = co[mid][co[mid][:, 1].argmin()]
    ear = co[g["ears"] > 0]
    ear_y, ear_z = ear[:, 1].min(), ear[:, 2].mean()

    def blob(c, r):
        return np.exp(-(((co - np.array(c)) / np.array(r)) ** 2).sum(1))

    front = ph.smoothstep(y, ear_y - 0.005, ear_y - 0.045)
    W = {
        "lips": smooth(me, g["lips"], 1),
        "ears": smooth(me, g["ears"], 2),
        "nose": blob((0, tip[1] + 0.008, tip[2]), (0.021, 0.03, 0.017)),
        "cheeks": sum(blob((s * ex * 1.45, el[1] - 0.005, (ez + mz) / 2 + 0.006), (0.020, 0.05, 0.018)) for s in (1, -1)),
        "forehead": ph.smoothstep(z, ez + 0.026, ez + 0.040) * (1 - ph.smoothstep(z, ez + 0.075, ez + 0.09))
        * front * (1 - ph.smoothstep(ax, 0.035, 0.055)),
        "lids": sum(blob((s * ex, el[1] - 0.012, ez - 0.004), (0.021, 0.04, 0.015)) for s in (1, -1)),
        "glabella": blob((0, tip[1] + 0.018, ez + 0.017), (0.012, 0.03, 0.014)),
        "crow": sum(blob((s * (ex + 0.026), el[1] + 0.004, ez - 0.001), (0.014, 0.03, 0.015)) for s in (1, -1)),
    }
    # beard area: under a line from the mouth corner up to the sideburn, down to the throat
    line = mz + 0.010 + (ear_z - 0.012 - mz) * ph.smoothstep(ax, mw, 0.070)
    beard = (1 - ph.smoothstep(z, line - 0.006, line + 0.004)) * ph.smoothstep(z, mz - 0.075, mz - 0.050)
    beard *= ph.smoothstep(y, ear_y + 0.012, ear_y - 0.004)
    stache = blob((0, my, mz + 0.0155), (mw * 0.95, 0.03, 0.0065))
    W["beard"] = smooth(me, np.clip(np.maximum(beard, stache * 1.2), 0, 1) * (1 - np.clip(W["lips"] * 1.6, 0, 1)), 1)
    # painted shadow around the eyes and beside the nose: orange-brown in the older MakeHuman skins
    W["socket"] = np.clip(sum(blob((s * ex, el[1] - 0.012, ez + 0.002), (0.030, 0.05, 0.025)) for s in (1, -1)) * 1.3
                          + sum(blob((s * 0.017, tip[1] + 0.018, tip[2] + 0.004), (0.010, 0.03, 0.020)) for s in (1, -1)), 0, 1)
    W["pores"] = np.clip(0.45 + 0.65 * W["nose"] + 0.45 * W["cheeks"] + 0.2 * W["forehead"]
                         - 0.8 * W["lips"] - 0.15 * W["lids"], 0.02, 1.2)
    # lid margins: where the skin touches the eyeball it is pink and wet
    eyeball = [o for o in ph.tagged("eyes") + ph.tagged("eyeball")]
    wet = np.zeros(len(co))
    if eyeball:
        from mathutils import Vector
        from mathutils.kdtree import KDTree
        ec = np.concatenate([ph.shape_coords(o, world=False) for o in eyeball])
        kd = KDTree(len(ec))
        for i, p in enumerate(ec):
            kd.insert(Vector(p), i)
        kd.balance()
        for i in np.nonzero(on & (W["lids"] > 0.15))[0]:
            wet[i] = 1 - ph.smoothstep(np.array([kd.find(Vector(co[i]))[2]]), 0.0012, 0.0028)[0]
        for sd in (1, -1):                                         # the inner corner of the eye: a small pink, wet cushion. Without it the stare looks painted
            rim = np.nonzero((wet > 0.4) & (x * sd > 0))[0]
            if len(rim):
                c = co[rim[ax[rim].argmin()]]
                wet = np.maximum(wet, blob(c, (0.0026, 0.006, 0.0022)))
    W["wet"] = wet
    for n in names:
        ph.set_attribute(body, "ph_" + n, W[n] * on)
    ph.set_group(body, "ph_beard", W["beard"] * on)
    body["ph_landmarks"] = {"eye_l": el.tolist(), "eye_r": er.tolist(), "mouth": [0.0, float(my), float(mz)],
                            "nose_tip": tip.tolist(), "ear_y": float(ear_y), "ear_z": float(ear_z),
                            "mouth_half": float(mw)}


# --- maps ------------------------------------------------------------------------
PAT = {  # tokens seen in Daz (…_D_, _NM_, _R_, _SO_), CC (…_Diffuse) and MetaHuman (…_BaseColor) files
    "normal": r"(_nm_|_nm\.|_n_|_n\.|normal|_nrm)",
    "rough": r"(_r_|_r\.|rough)",
    "spec-map": r"(_so_|_so\.|_s_|_s\.|spec|cavity|_srmf)",
    "diffuse": r"(_d_|_d\.|diffuse|basecolor|base_color|albedo|_bc|color)",
}


def find_maps(mat):
    got = {}
    if mat and mat.node_tree:
        stack, seen = [mat.node_tree], set()
        while stack:
            nt = stack.pop()
            if nt.name in seen:
                continue
            seen.add(nt.name)
            for n in nt.nodes:
                if n.type == "GROUP" and n.node_tree:
                    stack.append(n.node_tree)
                if n.type == "TEX_IMAGE" and n.image:
                    nm = (os.path.basename(n.image.filepath) or n.image.name).lower()
                    if not nm.count("."):
                        nm += "."
                    for kind, pat in PAT.items():
                        if kind not in got and re.search(pat, nm):
                            got[kind] = n.image
                            break
        if "diffuse" not in got:
            imgs = [n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image
                    and n.image not in got.values()]
            if imgs:
                got["diffuse"] = imgs[0]
    return got


def blue_levels(img):
    """How blue ordinary skin and lips are in this very map, so the thickness ramp adapts to
    dark and light complexions instead of using a fixed 0.2."""
    w, h = img.size
    if not w:
        return 0.02, 0.25, 0.3, (1.4, 0.9, 0.75)
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    c = px.reshape(-1, 4)[:: max(1, w * h // 200000), :3]
    c = c[(c.max(1) > 0.02) & (c[:, 0] > c[:, 2])]
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    lo, hi = np.percentile(lin[:, 2], (3, 45))
    med = np.median(lin, axis=0)
    lum = float(med @ np.array([0.2126, 0.7152, 0.0722]))
    return float(lo), float(max(hi, lo + 0.01)), lum, (med / lum).tolist()


def build_skin(mat_name, maps):
    mat = ph.new_material(mat_name)
    nt = mat.node_tree
    N, K = nt.nodes, nt.links
    out = ph.new_node(nt, "ShaderNodeOutputMaterial", 1500, 0)
    bs = ph.new_node(nt, "ShaderNodeBsdfPrincipled", 1150, 0)
    K.new(bs.outputs[0], out.inputs["Surface"])
    A = ph.packed_masks(nt, -1900, 900)
    rest = ph.new_node(nt, "ShaderNodeAttribute", -1700, -900, "rest position (m)", attribute_name="ph_rest").outputs["Vector"]

    def image(kind, y, non_color):
        im = maps.get(kind)
        if im is None:
            return None
        n = ph.new_node(nt, "ShaderNodeTexImage", -1350, y, kind, image=im, interpolation="Cubic")
        if non_color and im.colorspace_settings.name != "Non-Color":
            im.colorspace_settings.name = "Non-Color"
        return n.outputs["Color"]

    def noise(scale, detail=2.0, rough=0.5, vec=rest, y=0):
        n = ph.new_node(nt, "ShaderNodeTexNoise", -1000, y)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        K.new(vec, n.inputs["Vector"])
        return next(o for o in n.outputs if o.type == "VALUE")

    def scaled(v3):
        n = ph.new_node(nt, "ShaderNodeVectorMath", -1200, -1200, operation="MULTIPLY")
        n.inputs[1].default_value = v3
        K.new(rest, n.inputs[0])
        return n.outputs[0]

    def mul(p, q):
        return ph.math_node(nt, "MULTIPLY", p, q)

    def add(p, q):
        return ph.math_node(nt, "ADD", p, q)

    def prop(name):
        n = ph.new_node(nt, "ShaderNodeAttribute", -1700, -1100, name, attribute_name=name)
        n.attribute_type = "OBJECT"
        return n.outputs["Fac"]

    # ---- micro relief, in millimetres ----
    vo = ph.new_node(nt, "ShaderNodeTexVoronoi", -1000, -900, "pores")
    vo.inputs["Scale"].default_value = 1150.0          # about 0.9 mm between pores
    K.new(rest, vo.inputs["Vector"])
    pit = ph.ramp(nt, vo.outputs["Distance"], [(0.0, 1.0), (0.42, 0.0)], -780, -900, "pore shape")
    big = ph.ramp(nt, noise(260, 1), [(0.35, 0.25), (0.7, 1.0)], -780, -1100, "pore size varies")
    pit = mul(mul(pit, big), A["pores"])
    cr = ph.new_node(nt, "ShaderNodeTexVoronoi", -1000, -1250, "fine creases", feature="DISTANCE_TO_EDGE")
    cr.inputs["Scale"].default_value = 1500.0
    K.new(rest, cr.inputs["Vector"])
    crease = ph.ramp(nt, cr.outputs["Distance"], [(0.0, 1.0), (0.12, 0.0)], -780, -1250)
    not_lip = ph.math_node(nt, "SUBTRACT", 1.0, A["lips"], clamp=True)
    h = mul(pit, -0.16)
    h = add(h, mul(mul(crease, not_lip), -0.02))
    h = add(h, mul(noise(3800, 2), 0.035))
    h = add(h, mul(noise(420, 3), 0.13))
    h = add(h, mul(noise(120, 2), 0.16))
    lipv = ph.new_node(nt, "ShaderNodeTexVoronoi", -1000, -1450, "lip lines", feature="DISTANCE_TO_EDGE")
    lipv.inputs["Scale"].default_value = 640.0
    K.new(scaled((1.0, 0.25, 0.16)), lipv.inputs["Vector"])
    lipl = ph.ramp(nt, lipv.outputs["Distance"], [(0.0, 1.0), (0.22, 0.0)], -780, -1450)
    lip_core = ph.ramp(nt, A["lips"], [(0.55, 0.0), (0.97, 1.0)], -780, -1650, "lines stop before the lip edge")
    h = add(h, mul(mul(lipl, lip_core), -0.085))
    h = mul(h, float(L["pores"]))

    # ---- wrinkles: a resting amount plus the face rig's live values ----
    sep = ph.new_node(nt, "ShaderNodeSeparateXYZ", -1400, -1600)
    K.new(rest, sep.inputs[0])
    X, Z = sep.outputs["X"], sep.outputs["Z"]
    wob = mul(ph.math_node(nt, "SUBTRACT", noise(38, 2), 0.5), 0.016)

    def ridges(coord, period, sharp):
        s = ph.math_node(nt, "SINE", mul(coord, 6.28318 / period))
        s = ph.math_node(nt, "MULTIPLY_ADD", s, 0.5)
        s.node.inputs[2].default_value = 0.5
        return ph.math_node(nt, "POWER", s, sharp)

    patchy = ph.ramp(nt, noise(55, 1), [(0.35, 0.2), (0.65, 1.0)], -780, -1650)
    brow = add(prop("ph_wr_brow"), float(L["forehead_lines"]))
    h = add(h, mul(mul(mul(ridges(add(Z, wob), 0.0098, 7.0), patchy), A["forehead"]), mul(brow, -0.75)))
    ax = ph.math_node(nt, "ABSOLUTE", add(X, mul(wob, 0.25)))
    d = ph.math_node(nt, "SUBTRACT", ax, 0.0085)
    v11 = ph.math_node(nt, "EXPONENT", mul(mul(d, d), -1.0 / (2 * 0.0013 ** 2)))
    frown = add(prop("ph_wr_frown"), float(L["frown_lines"]))
    h = add(h, mul(mul(v11, A["glabella"]), mul(frown, -0.9)))
    if is_mpfb:
        lm = body["ph_landmarks"]
        cx, cz = abs(lm["eye_l"][0]) + 0.006, (lm["eye_l"][2] + lm["eye_r"][2]) / 2
        ang = ph.math_node(nt, "ARCTAN2", ph.math_node(nt, "SUBTRACT", Z, cz),
                           ph.math_node(nt, "SUBTRACT", ph.math_node(nt, "ABSOLUTE", X), cx))
        fan = ridges(add(ang, mul(wob, 9.0)), 0.36, 6.0)
        squint = add(prop("ph_wr_squint"), float(L["crows_feet"]))
        h = add(h, mul(mul(fan, A["crow"]), mul(squint, -0.55)))

    bump = ph.new_node(nt, "ShaderNodeBump", 900, -500, "relief in mm")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.001
    K.new(h, bump.inputs["Height"])
    nm = image("normal", -500, True)
    if nm:
        nn = ph.new_node(nt, "ShaderNodeNormalMap", 650, -650)
        K.new(nm, nn.inputs["Color"])
        K.new(nn.outputs[0], bump.inputs["Normal"])
    K.new(bump.outputs[0], bs.inputs["Normal"])

    # ---- colour ----
    diff = image("diffuse", 500, False)
    if diff is None:
        rgb = ph.new_node(nt, "ShaderNodeRGB", -1350, 500, "no colour map")
        rgb.outputs[0].default_value = (0.50, 0.29, 0.21, 1)
        diff = rgb.outputs[0]
        lo, hi, lum, chroma = 0.05, 0.2, 0.3, (1.4, 0.9, 0.75)
    else:
        lo, hi, lum, chroma = blue_levels(maps["diffuse"])
    # Brightness/Contrast has been renamed and re-implemented across versions; do it with math nodes
    vm = ph.new_node(nt, "ShaderNodeVectorMath", -700, 500, "contrast", operation="MULTIPLY_ADD")
    c = 1.0 + float(L["contrast"])
    # the video's -0.03 was tuned on light skin; as a fixed offset it would crush dark skin to black
    off = (float(L["brightness"]) - float(L["contrast"]) * 0.09) * min(1.0, lum / 0.35)
    vm.inputs[1].default_value = [c * t for t in L["tone"]]
    vm.inputs[2].default_value = [off] * 3
    K.new(diff, vm.inputs[0])
    cl = ph.new_node(nt, "ShaderNodeVectorMath", -600, 500, operation="MAXIMUM")
    cl.inputs[1].default_value = (0.004, 0.004, 0.004)
    K.new(vm.outputs[0], cl.inputs[0])
    col = cl.outputs[0]

    def evened(col, amount, x, label):
        """Same brightness, but the average hue of this skin."""
        bw = ph.new_node(nt, "ShaderNodeRGBToBW", x - 100, 700)
        K.new(col, bw.inputs[0])
        even = ph.new_node(nt, "ShaderNodeVectorMath", x - 50, 700, "same brightness, average hue", operation="SCALE")
        even.inputs[0].default_value = chroma
        K.new(bw.outputs[0], even.inputs["Scale"])
        own = ph.math_node(nt, "SUBTRACT", 1.0, A["photo"], clamp=True)
        return ph.mix_color(nt, col, even.outputs[0], mul(amount, own), "MIX", x, 500, label)

    if is_mpfb and "diffuse" in maps:
        col = evened(col, mul(A["socket"], 0.75), -480, "no painted orange eye sockets")
    red = add(add(mul(A["nose"], 0.8), mul(A["cheeks"], 0.55)), mul(A["ears"], 0.8))
    red = mul(mul(red, ph.ramp(nt, noise(70, 3), [(0.3, 0.45), (0.7, 1.0)], -780, 300)), float(L["redness"]))
    col = ph.mix_color(nt, col, (1.0, 0.70, 0.64, 1), red, "MULTIPLY", -400, 500, "blood flow")
    col = ph.mix_color(nt, col, (0.80, 0.70, 0.76, 1), mul(A["lids"], float(L["under_eye"])), "MULTIPLY", -250, 500, "thin eyelid skin")
    k = min(1.0, 0.25 + 0.75 * lum / 0.3)
    col = ph.mix_color(nt, col, (0.42 * k, 0.17 * k, 0.13 * k, 1), mul(A["wet"], 0.6), "MIX", -180, 500, "lid margin")
    mot = ph.ramp(nt, noise(150, 4, 0.6), [(0.32, (0.86, 0.76, 0.74, 1)), (0.55, (1, 1, 1, 1)), (0.75, (1.0, 0.985, 0.93, 1))], -780, 650)
    col = ph.mix_color(nt, col, mot, float(L["mottling"]), "MULTIPLY", -100, 500, "mottling")
    if is_mpfb and "diffuse" in maps:
        col = evened(col, mul(A["beard"], 0.8), 20, "no painted stubble stains")
    if L["beard_shadow"] > 0:
        dots = ph.ramp(nt, noise(2300, 1), [(0.35, 0.55), (0.62, 1.0)], -780, 850)
        col = ph.mix_color(nt, col, (0.55, 0.57, 0.62, 1), mul(mul(A["beard"], dots), float(L["beard_shadow"])),
                           "MULTIPLY", 50, 500, "shaved beard")

    def spots(scale, keep, size, colour, amount, label):
        nonlocal col
        v = ph.new_node(nt, "ShaderNodeTexVoronoi", -1000, 1000, label)
        v.inputs["Scale"].default_value = scale
        K.new(rest, v.inputs["Vector"])
        s3 = ph.new_node(nt, "ShaderNodeSeparateColor", -780, 1100)
        K.new(v.outputs["Color"], s3.inputs[0])
        chosen = ph.math_node(nt, "LESS_THAN", s3.outputs[0], keep)
        rad = mul(ph.math_node(nt, "MULTIPLY_ADD", s3.outputs[1], 0.7), size)
        rad.node.inputs[0].links[0].from_node.inputs[2].default_value = 0.3
        inside = ph.new_node(nt, "ShaderNodeMapRange", -500, 1000, interpolation_type="SMOOTHSTEP")
        K.new(v.outputs["Distance"], inside.inputs["Value"])
        K.new(rad, inside.inputs["From Max"])
        inside.inputs["To Min"].default_value, inside.inputs["To Max"].default_value = 1.0, 0.0
        f = mul(mul(mul(inside.outputs[0], chosen), not_lip), amount)
        col = ph.mix_color(nt, col, colour, f, "MULTIPLY", 200, 500, label)

    if L["freckles"] > 0:
        spots(420, 0.45, 0.5, (0.62, 0.42, 0.30, 1), float(L["freckles"]), "freckles")
    if L["moles"] > 0:
        spots(62, 0.055, 0.085, (0.30, 0.17, 0.12, 1), min(1.0, float(L["moles"]) * 2), "moles")
    col = ph.mix_color(nt, col, (0.72, 0.52, 0.46, 1), mul(pit, 0.35), "MULTIPLY", 350, 500, "pores hold shadow")
    hc = ph.new_node(nt, "ShaderNodeAttribute", 350, 800, "hair colour, set by groom.py", attribute_name="ph_hair_color")
    hc.attribute_type = "OBJECT"
    col = ph.mix_color(nt, col, hc.outputs["Color"], A["scalp"], "MULTIPLY", 550, 500, "scalp under hair")
    K.new(col, bs.inputs["Base Color"])

    # ---- subsurface: measured skin (3.67 / 1.37 / 0.68 mm), more where the map says thin ----
    sepc = ph.new_node(nt, "ShaderNodeSeparateColor", -700, 150)
    K.new(diff, sepc.inputs[0])
    thin = ph.new_node(nt, "ShaderNodeMapRange", -500, 150, "reversed blue channel = thin skin")
    K.new(sepc.outputs[2], thin.inputs["Value"])
    for k, v in (("From Min", lo), ("From Max", hi), ("To Min", 1.0), ("To Max", float(L["sss_floor"]))):
        thin.inputs[k].default_value = v
    sss = ph.math_node(nt, "MAXIMUM", thin.outputs[0], ph.math_node(nt, "MAXIMUM", A["ears"], mul(A["nose"], 0.95)))
    bs.subsurface_method = "RANDOM_WALK_SKIN"
    K.new(sss, bs.inputs["Subsurface Weight"])
    bs.inputs["Subsurface Radius"].default_value = (1.0, 0.372, 0.186)
    bs.inputs["Subsurface Scale"].default_value = 0.00367
    ph.sock(bs, "Subsurface IOR").default_value = 1.4
    bs.inputs["Subsurface Anisotropy"].default_value = 0.8

    # ---- shine ----
    r = image("rough", 0, True)
    if r is None:
        shine = add(add(mul(A["nose"], 0.8), mul(A["forehead"], 0.6)), mul(A["cheeks"], 0.2))
        r = ph.math_node(nt, "SUBTRACT", float(L["roughness"]), mul(shine, 0.30 * float(L["oil"])))
        r = ph.math_node(nt, "SUBTRACT", r, add(mul(A["lips"], 0.13), mul(A["wet"], 0.3)))
        r = add(r, mul(A["lids"], 0.14))                    # lids are matte; a shiny lid reads as plastic
        r = add(r, mul(ph.math_node(nt, "SUBTRACT", noise(330, 4, 0.65), 0.5), 0.22))
        r = add(r, mul(pit, 0.15))
    K.new(r, bs.inputs["Roughness"])
    so = image("spec-map", -250, True)
    lvl = ph.math_node(nt, "SUBTRACT", 0.46, mul(pit, 0.30))
    if so:
        sv = ph.new_node(nt, "ShaderNodeRGBToBW", -900, -250)
        K.new(so, sv.inputs[0])
        lvl = mul(lvl, ph.math_node(nt, "MULTIPLY_ADD", sv.outputs[0], 0.6))
        lvl.node.inputs[1].links[0].from_node.inputs[2].default_value = 0.6
    K.new(lvl, bs.inputs["Specular IOR Level"])
    bs.inputs["IOR"].default_value = 1.45
    coat = mul(add(mul(A["lips"], 0.35), mul(add(A["nose"], A["forehead"]), 0.16)), float(L["oil"]))
    K.new(coat, bs.inputs["Coat Weight"])
    bs.inputs["Coat Roughness"].default_value = 0.28
    return mat


# --- eyes ---------------------------------------------------------------------------
def eye_materials():
    inner, outer = IRIS.get(L["iris"]) or ph.fail(f"iris '{L['iris']}' unknown, use {sorted(IRIS)}")
    m = ph.new_material("PH_Eyeball")
    nt = m.node_tree
    K = nt.links
    bs = ph.new_node(nt, "ShaderNodeBsdfPrincipled", 900, 0)
    K.new(bs.outputs[0], ph.new_node(nt, "ShaderNodeOutputMaterial", 1200, 0).inputs["Surface"])
    co = ph.new_node(nt, "ShaderNodeAttribute", -1400, 0, "eye space (mm)", attribute_name="ph_eye").outputs["Vector"]
    s = ph.new_node(nt, "ShaderNodeSeparateXYZ", -1200, 0)
    K.new(co, s.inputs[0])
    r2 = ph.math_node(nt, "ADD", ph.math_node(nt, "MULTIPLY", s.outputs[0], s.outputs[0]),
                      ph.math_node(nt, "MULTIPLY", s.outputs[2], s.outputs[2]))
    r = ph.math_node(nt, "SQRT", r2, label="radius from pupil, mm")
    # radial coordinates without a seam: direction (cos, sin) times a scale, plus a little radius
    nrm = ph.new_node(nt, "ShaderNodeCombineXYZ", -900, -200)
    for i, o in ((0, 0), (1, 2)):
        K.new(ph.math_node(nt, "DIVIDE", s.outputs[o], ph.math_node(nt, "MAXIMUM", r, 0.05)), nrm.inputs[i])
    K.new(ph.math_node(nt, "MULTIPLY", r, 0.09), nrm.inputs[2])

    def noise(vec, scale, detail, y):
        n = ph.new_node(nt, "ShaderNodeTexNoise", -700, y)
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        K.new(vec, n.inputs["Vector"])
        return next(o for o in n.outputs if o.type == "VALUE")

    fib = noise(nrm.outputs[0], 11.0, 5.0, -200)
    fib2 = noise(nrm.outputs[0], 3.2, 2.0, -400)
    jag = ph.math_node(nt, "ADD", r, ph.math_node(nt, "MULTIPLY", ph.math_node(nt, "SUBTRACT", fib2, 0.5), 1.6))
    ring = ph.ramp(nt, ph.math_node(nt, "DIVIDE", jag, 6.0), [(0.36, 0.0), (0.62, 1.0)], -300, 200, "collarette")
    iris = ph.mix_color(nt, (*inner, 1), (*outer, 1), ring, x=0, y=200)
    f = ph.ramp(nt, fib, [(0.36, 0.45), (0.5, 1.0), (0.68, 1.9)], -300, -200, "fibres")
    fv = ph.new_node(nt, "ShaderNodeVectorMath", 150, 100, operation="MULTIPLY")
    K.new(iris, fv.inputs[0])
    K.new(f, fv.inputs[1])
    limbal = ph.ramp(nt, ph.math_node(nt, "DIVIDE", r, 8.0), [(0.585, 1.0), (0.72, 0.18)], -300, 450, "limbal ring")
    lv = ph.new_node(nt, "ShaderNodeVectorMath", 300, 100, operation="MULTIPLY")
    K.new(fv.outputs[0], lv.inputs[0])
    K.new(limbal, lv.inputs[1])
    pr = float(L["pupil_mm"]) / 2
    pe = ph.new_node(nt, "ShaderNodeMapRange", 100, -100, "pupil edge")
    K.new(ph.math_node(nt, "ADD", r, ph.math_node(nt, "MULTIPLY", ph.math_node(nt, "SUBTRACT", fib, 0.5), 0.25)), pe.inputs["Value"])
    pe.inputs["From Min"].default_value, pe.inputs["From Max"].default_value = pr - 0.08, pr + 0.12
    col = ph.mix_color(nt, (0.0008, 0.0008, 0.0008, 1), lv.outputs[0], pe.outputs[0], x=450, y=100)
    # sclera: never white. Yellower and veined towards the corners.
    away = ph.ramp(nt, ph.math_node(nt, "DIVIDE", r, 13.0), [(0.5, 0.0), (0.95, 1.0)], -300, 700, "towards the corners")
    ve = ph.new_node(nt, "ShaderNodeTexVoronoi", -700, 700, "veins", feature="DISTANCE_TO_EDGE")
    ve.inputs["Scale"].default_value = 0.42
    wv = ph.new_node(nt, "ShaderNodeTexNoise", -1100, 700)
    wv.inputs["Scale"].default_value, wv.inputs["Detail"].default_value = 0.7, 4.0
    K.new(co, wv.inputs["Vector"])
    wa = ph.new_node(nt, "ShaderNodeVectorMath", -900, 700, operation="MULTIPLY_ADD")
    wa.inputs[1].default_value = (3.2, 3.2, 3.2)
    K.new(wv.outputs["Color"], wa.inputs[0])
    K.new(co, wa.inputs[2])
    K.new(wa.outputs[0], ve.inputs["Vector"])
    vein = ph.ramp(nt, ve.outputs["Distance"], [(0.0, 1.0), (0.035, 0.0)], -500, 700)
    vein = ph.math_node(nt, "MULTIPLY", ph.math_node(nt, "MULTIPLY", vein, away), float(L["sclera_veins"]))
    scl = ph.mix_color(nt, (0.66, 0.60, 0.55, 1), (0.60, 0.44, 0.36, 1), ph.math_node(nt, "MULTIPLY", away, 0.55), x=0, y=700)
    scl = ph.mix_color(nt, scl, (0.55, 0.13, 0.09, 1), vein, x=150, y=700)
    edge = ph.new_node(nt, "ShaderNodeMapRange", 300, 400, "soft limbus", interpolation_type="SMOOTHSTEP")
    K.new(ph.math_node(nt, "ADD", r, ph.math_node(nt, "MULTIPLY", ph.math_node(nt, "SUBTRACT", fib2, 0.5), 0.5)), edge.inputs["Value"])
    edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 5.35, 6.45
    K.new(ph.mix_color(nt, col, scl, edge.outputs[0], x=600, y=200), bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.55
    bs.inputs["Specular IOR Level"].default_value = 0.15   # the cornea carries the highlight
    bs.inputs["Subsurface Weight"].default_value = 0.35
    bs.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.3)
    bs.inputs["Subsurface Scale"].default_value = 0.0015
    bp = ph.new_node(nt, "ShaderNodeBump", 700, -300)
    bp.inputs["Distance"].default_value = 0.00025
    K.new(ph.math_node(nt, "MULTIPLY", fib, ph.math_node(nt, "SUBTRACT", 1.0, edge.outputs[0])), bp.inputs["Height"])
    K.new(bp.outputs[0], bs.inputs["Normal"])

    # cornea and tear film: clear shell with a mirror-sharp Fresnel highlight. A mix instead of
    # real refraction keeps light reaching the iris and renders the same in EEVEE.
    c = ph.new_material("PH_Cornea")
    nt = c.node_tree
    K = nt.links
    fr = ph.new_node(nt, "ShaderNodeFresnel", -400, 200)
    fr.inputs["IOR"].default_value = 1.376
    n = ph.new_node(nt, "ShaderNodeTexNoise", -800, -200)
    n.inputs["Scale"].default_value = 0.55
    tc = ph.new_node(nt, "ShaderNodeAttribute", -1000, -200, attribute_name="ph_eye")
    K.new(tc.outputs["Vector"], n.inputs["Vector"])
    bp = ph.new_node(nt, "ShaderNodeBump", -600, -200, "uneven tear film")
    bp.inputs["Distance"].default_value = 0.00012
    K.new(next(o for o in n.outputs if o.type == "VALUE"), bp.inputs["Height"])
    gl = ph.new_node(nt, "ShaderNodeBsdfAnisotropic", -300, 0)
    gl.inputs["Roughness"].default_value = 0.035
    gl.inputs["Color"].default_value = (1, 1, 1, 1)
    K.new(bp.outputs[0], gl.inputs["Normal"])
    K.new(bp.outputs[0], fr.inputs["Normal"])
    tr = ph.new_node(nt, "ShaderNodeBsdfTransparent", -300, 150)
    mx = ph.new_node(nt, "ShaderNodeMixShader", 0, 100)
    K.new(fr.outputs[0], mx.inputs[0])
    K.new(tr.outputs[0], mx.inputs[1])
    K.new(gl.outputs[0], mx.inputs[2])
    K.new(mx.outputs[0], ph.new_node(nt, "ShaderNodeOutputMaterial", 200, 100).inputs["Surface"])
    if hasattr(c, "surface_render_method"):
        c.surface_render_method = "BLENDED"
    return m, c


def clear_lids(cen, axis, radius):
    """Push lid vertices off the eyeball: a cornea poking through the lid shows as a white patch."""
    me = body.data
    if me.shape_keys:
        return
    co = ph.shape_coords(body, world=False)
    d = co - cen
    r = np.linalg.norm(d, axis=1)
    t = np.arccos(np.clip((d @ axis) / np.maximum(r, 1e-9), -1, 1))
    me.calc_loop_triangles()
    tv = np.array([q.vertices[:] for q in me.loop_triangles])
    c = np.cross(co[tv[:, 1]] - co[tv[:, 0]], co[tv[:, 2]] - co[tv[:, 0]])
    nor = np.zeros_like(co)
    for i in range(3):
        np.add.at(nor, tv[:, i], c)
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
    # only the outer face of the lids; the fold that wraps back into the socket belongs inside
    near = (ph.group_weights(body, "body") > 0) & ((nor * d).sum(1) > 0.35 * r) & (t < 1.3) \
        & (r < radius(t) + 0.006) & (r > radius(t) - 0.003)
    push = np.where(near, np.maximum(0, radius(t) + 0.0009 - r), 0)
    if push.max() <= 1e-5:
        return
    push = np.maximum(push, np.where(near, ph.smooth_field(me, push, 2), 0))
    co += d / np.maximum(r, 1e-9)[:, None] * push[:, None]
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.attributes["ph_rest"].data.foreach_set("vector", co.astype(np.float32).ravel())
    me.update()
    ph.say(f"moved {int((push > 1e-5).sum())} lid points off the eyeball, up to {push.max() * 1000:.1f} mm")


def rebuild_eyes():
    old = [o for o in ph.tagged("eyes")]
    if not old:
        ph.say("no MPFB eyes to rebuild")
        return
    old = old[0]
    co = ph.shape_coords(old, world=False)
    mball, mcornea = eye_materials()
    for side, sign in (("L", 1), ("R", -1)):
        idx = np.nonzero(co[:, 0] * sign > 0)[0]
        c = co[idx]
        back = c[c[:, 1] > np.median(c[:, 1])]      # the part behind the cornea is a clean sphere
        M = np.c_[2 * back, np.ones(len(back))]
        sol = np.linalg.lstsq(M, (back ** 2).sum(1), rcond=None)[0]
        cen = sol[:3]
        R = float(np.sqrt(sol[3] + cen @ cen))
        d = c - cen
        dist = np.linalg.norm(d, axis=1)
        prot = dist - R
        top = prot > prot.max() * 0.6
        axis = (d[top] / dist[top][:, None]).mean(0)
        axis /= np.linalg.norm(axis)
        bulge = float(np.clip(prot.max(), 0.0008, 0.0026))
        # frame: +y' looks out of the eye
        up = np.array([0, 0, 1.0])
        right = np.cross(axis, up)
        right /= np.linalg.norm(right)
        up = np.cross(right, axis)
        ri, seg = 0.0062, 72
        lim = np.arcsin(ri / R)
        th = np.concatenate([np.linspace(lim * 1.02, lim * 1.6, 8), np.linspace(lim * 1.75, np.pi, 26)])
        depth = R * np.cos(lim)
        prof = [(q, depth - 0.0006 - 0.0011 * (1 - q / ri) ** 1.3) for q in np.linspace(1e-6, ri * 0.985, 14)]
        prof += [((R - 0.00012) * np.sin(t), (R - 0.00012) * np.cos(t)) for t in th]
        cth = np.concatenate([np.linspace(1e-6, lim * 1.35, 20), np.linspace(lim * 1.5, np.pi, 26)])
        cprof = []
        for t in cth:
            k = R + bulge * (1 - ph.smoothstep(np.array([t]), lim * 0.35, lim * 1.35)[0]) + 0.00003
            cprof.append((k * np.sin(t), k * np.cos(t)))
        verts, faces, mats = [], [], []
        for mi, pr in enumerate((prof, cprof)):
            base = len(verts)
            for q, f in pr:
                for s in range(seg):
                    an = 2 * np.pi * s / seg
                    verts.append((q * np.cos(an), f, q * np.sin(an)))
            for i in range(len(pr) - 1):
                for s in range(seg):
                    s2 = (s + 1) % seg
                    faces.append((base + i * seg + s, base + i * seg + s2, base + (i + 1) * seg + s2, base + (i + 1) * seg + s))
                    mats.append(mi)
        loc = np.array(verts)
        pts = cen + loc[:, :1] * right + loc[:, 1:2] * axis + loc[:, 2:] * up
        me = bpy.data.meshes.new(f"PH_Eye.{side}")
        me.from_pydata(pts.tolist(), [], faces)
        me.materials.append(mball)
        me.materials.append(mcornea)
        me.polygons.foreach_set("material_index", mats)
        me.polygons.foreach_set("use_smooth", [True] * len(faces))
        at = me.attributes.new("ph_eye", "FLOAT_VECTOR", "POINT")
        at.data.foreach_set("vector", (loc * 1000).astype(np.float32).ravel())
        me.update()
        # face normals must point outwards or Fresnel flips
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(me.name, me)
        for cl in old.users_collection:
            cl.objects.link(o)
        o.parent = old.parent
        o.matrix_parent_inverse = old.matrix_parent_inverse.copy()
        o.matrix_basis = old.matrix_basis.copy()
        tot = {}
        for i in idx:
            for g in old.data.vertices[i].groups:
                tot[g.group] = tot.get(g.group, 0) + g.weight
        s = sum(tot.values()) or 1.0
        for gi, w in tot.items():
            if w / s > 0.02 and old.vertex_groups[gi].name:
                o.vertex_groups.new(name=old.vertex_groups[gi].name).add(range(len(me.vertices)), w / s, "REPLACE")
        for md in old.modifiers:
            if md.type == "ARMATURE":
                nm = o.modifiers.new("Armature", "ARMATURE")
                nm.object = md.object
        o["ph_role"] = "eyeball"
        clear_lids(cen, axis, lambda t: R + bulge * (1 - ph.smoothstep(t, lim * 0.35, lim * 1.35)))
        ph.say(f"eye {side}: radius {R*1000:.1f} mm, cornea +{bulge*1000:.1f} mm, axis {axis.round(3).tolist()}")
    bpy.data.objects.remove(old, do_unlink=True)


# --- run --------------------------------------------------------------------------------
if a.material:
    slots = [i for i, m in enumerate(body.data.materials) if m and m.name == a.material]
    if not slots:
        ph.fail(f"{body.name} has no material '{a.material}': {[m.name for m in body.data.materials if m]}")
else:
    slots = list(range(len(body.data.materials))) if is_mpfb else [max(range(len(body.data.materials)), key=lambda i: sum(
        p.material_index == i for p in body.data.polygons))]
maps = find_maps(body.data.materials[slots[0]])
for kind in ("diffuse", "normal", "rough", "spec-map"):
    p = getattr(a, kind.replace("-", "_"))
    if p:
        maps[kind] = bpy.data.images.load(os.path.abspath(p), check_existing=True)
ph.say("maps: " + (", ".join(f"{k}={v.name}" for k, v in maps.items()) or "none, using a flat tone"))
write_masks()
ph.pack_masks(body)
for k in ("ph_wr_brow", "ph_wr_frown", "ph_wr_squint"):
    if k not in body:
        body[k] = 0.0
mat = build_skin("PH_Skin" if is_mpfb else f"PH_Skin_{a.material or 'main'}", maps)
for i in slots:
    body.data.materials[i] = mat
if is_mpfb:
    for md in body.modifiers:
        if md.type == "SUBSURF":
            break
    else:
        md = body.modifiers.new("Subdivision", "SUBSURF")
        md.levels, md.render_levels = 1, 2
    rebuild_eyes()
    for o in ph.tagged("teeth"):
        for m in o.data.materials:
            for n in m.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    n.inputs["Roughness"].default_value = 0.22
                    n.inputs["Subsurface Weight"].default_value = 0.4
                    n.inputs["Subsurface Scale"].default_value = 0.002
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=True)
ph.say(f"saved {a.out}")
