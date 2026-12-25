"""Give an MPFB character the head shape of a scan or an image-to-3D mesh.

blender -b base.blend --python fit_head_to_scan.py -- out.blend --views outdir --landmarks lm.json
        [--strength 1.0]

base.blend comes from build_human.py --scan-fit-pending, outdir from scan_views.py. lm.json holds
pixel positions in front.png. L and R are the character's own, so eye_l is on the right of the image:
  {"eye_l": [x, y], "eye_r": [x, y], "nose_tip": [x, y], "mouth_l": [x, y], "mouth_r": [x, y], "chin": [x, y]}
eye = pupil, mouth = lip corners, chin = the most forward point of the chin.
Hair, ears, eyeballs and the inside of the mouth are never copied from the scan.
"""
import argparse
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_common as ph  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--views", required=True)
ap.add_argument("--landmarks", required=True)
ap.add_argument("--strength", type=float, default=1.0)
a = ap.parse_args(ph.script_args())
V = ph.load_json(os.path.join(a.views, "views.json"))
LM = ph.load_json(a.landmarks)
NAMES = ["eye_l", "eye_r", "nose_tip", "mouth_l", "mouth_r", "chin"]
if set(NAMES) - set(LM):
    ph.fail(f"landmarks missing: {sorted(set(NAMES) - set(LM))}")
if ph.tagged("rig"):
    ph.fail("the control rig already exists: build with --scan-fit-pending, then finish_rig.py after this")

S = ph.mpfb_services()
body = ph.body_object()
if body.data.shape_keys:
    ph.fail("the body still has shape keys, fit right after build_human.py")
co = ph.shape_coords(body, world=False)
base0 = co.copy()
on = ph.group_weights(body, "body") > 0
lips = ph.group_weights(body, "lips")
ears = ph.smooth_field(body.data, ph.group_weights(body, "ears"), 3)
scalp = ph.group_weights(body, "scalp")

# --- landmarks on both sides ---------------------------------------------------------------
eyes = ph.tagged("eyes")
if not eyes:
    ph.fail("the base has no eyes object")
ec = ph.shape_coords(eyes[0], world=False)
lipv = np.nonzero(lips > 0)[0]
mz = co[lipv, 2].mean()
B = {}
for s, k in ((1, "l"), (-1, "r")):
    e = ec[ec[:, 0] * s > 0]
    B["eye_" + k] = e[e[:, 1].argmin()]
    q = co[lipv]
    B["mouth_" + k] = q[(q[:, 0] * s).argmax()]
mid = np.nonzero(on & (np.abs(co[:, 0]) < 0.012))[0]
q = co[mid]
up = q[(q[:, 2] > mz + 0.012) & (q[:, 2] < B["eye_l"][2])]
B["nose_tip"] = up[up[:, 1].argmin()]
dn = q[(q[:, 2] < mz - 0.026) & (q[:, 2] > mz - 0.055)]
B["chin"] = dn[dn[:, 1].argmin()]

scan = ph.import_mesh(V["scan"])
scan.name = "PH_scan"
scan["ph_role"] = "scan"
scan.data.transform(Matrix.Translation(-Vector(V["center"])) @ Euler([ph.deg(v) for v in V["rotate"]]).to_matrix().to_4x4())
sco, stv, _ = ph.mesh_arrays(scan)
tree = BVHTree.FromPolygons([tuple(p) for p in sco], stv.tolist())
P, Q = [], []
for n in NAMES:
    x, z = (LM[n][0] / 1000 - 0.5) * V["size"], (0.5 - LM[n][1] / 1000) * V["size"]
    hit, _, _, _ = tree.ray_cast(Vector((x, -V["size"] * 3, z)), Vector((0, 1, 0)))
    if hit is None:
        ph.fail(f"landmark {n} at {LM[n]} misses the scan")
    P.append(hit)
    Q.append(B[n])
P, Q = np.array(P), np.array(Q)
w = np.array([1, 1, 1, 1, 1, 0.4])


def similarity(P, Q, w):
    w = w / w.sum()
    mp, mq = w @ P, w @ Q
    U, D, Vt = np.linalg.svd(((Q - mq) * w[:, None]).T @ (P - mp))
    d = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = U @ d @ Vt
    s = (D * np.diag(d)).sum() / (w @ ((P - mp) ** 2).sum(1))
    return s, R, mq - s * R @ mp


s, R, t = similarity(P, Q, w)
res = np.linalg.norm(P @ (s * R).T + t - Q, axis=1) * 1000
ph.say("landmark distance after alignment, mm: " + ", ".join(f"{n} {r:.1f}" for n, r in zip(NAMES, res)))
if res[:5].max() > 25:
    ph.fail("landmarks do not match a face: check left/right, the pixel values and --rotate")
M = Matrix((*[(*(s * R)[i], t[i]) for i in range(3)], (0, 0, 0, 1)))
scan.data.transform(M)
sco, stv, _ = ph.mesh_arrays(scan)
tree = BVHTree.FromPolygons([tuple(p) for p in sco], stv.tolist())
L = P @ (s * R).T + t

# --- where the scan is trusted ----------------------------------------------------------------
me = body.data
ez = (B["eye_l"][2] + B["eye_r"][2]) / 2
x, y, z = co.T
ear_y = co[ears > 0.5][:, 1].min()
trust = on * ph.smoothstep(z, mz - 0.075, mz - 0.050) * ph.smoothstep(y, ear_y + 0.015, ear_y - 0.012)
trust *= (1 - np.clip(ph.smooth_field(me, scalp, 2) * 1.3, 0, 1)) * (1 - np.clip(ears * 2, 0, 1))
skin_only = np.ones(len(co))                       # texture never comes from the lids: scans paint eyeballs there
for k in ("eye_l", "eye_r"):                       # lids move with the landmark, not with painted eyeballs
    d = np.linalg.norm((co - B[k]) * (1, 0.6, 1.4), axis=1)
    trust *= 0.12 + 0.88 * ph.smoothstep(d, 0.013, 0.022)
    skin_only *= ph.smoothstep(d, 0.016, 0.024)
fade = ph.smoothstep(z, mz - 0.115, mz - 0.060)     # neck and body stay

# --- landmarks first (smooth warp), then closest points from coarse to fine -------------------------
onv = np.nonzero(on)[0]
track = []                                        # vertices that carry each landmark
for n in NAMES:
    d = np.linalg.norm(co[onv] - B[n], axis=1)
    k = onv[np.argsort(d)[:24 if n.startswith("eye") else 1]]
    track.append((k, np.full(len(k), 1 / len(k))))


def to_landmarks(p, radius):
    """Smooth warp that brings the landmarks home. Closest-point pulls alone never slide a mouth
    corner sideways along the lips."""
    now = Q + np.array([ww @ (p[k] - base0[k]) for k, ww in track])
    phi = lambda r: np.exp(-(r / radius) ** 2)  # noqa: E731
    K = phi(np.linalg.norm(now[:, None] - now[None], axis=2)) + 0.03 * np.eye(len(now))
    off = (L - now) * np.array([1, 1, 1, 1, 1, 0.5])[:, None]
    return p + phi(np.linalg.norm(p[:, None] - now[None], axis=2)) @ np.linalg.solve(K, off) * (fade * on)[:, None]


cur = co.copy()
poly = np.empty(len(me.loops), np.int64)
me.loops.foreach_get("vertex_index", poly)
me.calc_loop_triangles()
tv = np.empty(len(me.loop_triangles) * 3, np.int64)
me.loop_triangles.foreach_get("vertices", tv)
tv = tv.reshape(-1, 3)
idx = np.nonzero(trust > 0.01)[0]


def normals(p):
    n = np.zeros_like(p)
    c = np.cross(p[tv[:, 1]] - p[tv[:, 0]], p[tv[:, 2]] - p[tv[:, 0]])
    for i in range(3):
        np.add.at(n, tv[:, i], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def pull(p, reach):
    n = normals(p)
    d, ok = np.zeros_like(p), np.zeros(len(p))
    for i in idx:
        loc, no, _, dist = tree.find_nearest(Vector(p[i]))
        if loc is None or dist > reach or no.dot(Vector(n[i])) < 0.45:
            continue
        d[i] = np.array(loc) - p[i]
        ok[i] = trust[i]
    return d, ok


# lips that touch in the base must still touch afterwards: move each contact pair as one
nb = normals(base0)
mouth = np.nonzero(on & (ph.smooth_field(me, lips, 3) > 0.02))[0]
kd = KDTree(len(mouth))
for i, v in enumerate(mouth):
    kd.insert(Vector(base0[v]), i)
kd.balance()
pairs = [(v, mouth[j]) for v in mouth for _, j, dd in kd.find_range(Vector(base0[v]), 0.0022)
         if mouth[j] > v and nb[v] @ nb[mouth[j]] < -0.2]
PI, PJ = (np.array(pairs).T if pairs else (np.zeros(0, int), np.zeros(0, int)))
seam = np.zeros(len(co))
seam[PI] = seam[PJ] = 1
seam = np.clip(ph.smooth_field(me, seam, 2) * 1.5, 0, 1)
trust *= 1 - 0.85 * seam


def keep_closed(p):
    d = p - base0
    for _ in range(4):
        s_, c_ = np.zeros_like(d), np.zeros(len(d))
        for i, j in ((PI, PJ), (PJ, PI)):
            np.add.at(s_, i, d[i] + d[j])
            np.add.at(c_, i, 2)
        t_ = c_ > 0
        d[t_] = s_[t_] / c_[t_][:, None]
        soft = ph.smooth_field(me, d, 2)
        k_ = (seam * 0.8)[:, None]
        d = d * (1 - k_) + soft * k_
    return base0 + d


for reach, rounds, blur, radius in ((0.030, 6, 60, 0.045), (0.015, 6, 25, 0.03), (0.010, 6, 8, 0.02), (0.006, 6, 2, None)):
    if radius:
        cur = to_landmarks(cur, radius)
    for _ in range(rounds):
        d, ok = pull(cur, reach)
        num = ph.smooth_field(me, d * ok[:, None], blur)
        den = ph.smooth_field(me, ok, blur)
        cur += num / np.maximum(den, 0.04)[:, None] * np.clip(den * 4, 0, 1)[:, None] * 0.7 * fade[:, None]
    if len(PI):
        cur = keep_closed(cur)
disp = (cur - base0) * a.strength
disp[~on] = 0

# --- carry the hidden helpers along ---------------------------------------------------------------------
near = np.nonzero(on & (z > mz - 0.15))[0]
kd = KDTree(len(near))
for i, v in enumerate(near):
    kd.insert(Vector(base0[v]), i)
kd.balance()
rigid = {}
for k in ("eye_l", "eye_r"):                       # eyeballs move as a whole, so they stay round
    ring = np.linalg.norm(base0 - B[k], axis=1)
    sel = on & (ring < 0.020)
    rigid[k] = (disp[sel] * np.exp(-(ring[sel] / 0.010) ** 2)[:, None]).sum(0) / np.exp(-(ring[sel] / 0.010) ** 2).sum()
for i in np.nonzero(~on & (z > mz - 0.15))[0]:
    k = "eye_l" if base0[i, 0] > 0 else "eye_r"
    c = B[k] + (0, 0.016, 0)
    if np.linalg.norm(base0[i] - c) < 0.021 and abs(base0[i, 0]) > 0.012:
        disp[i] = rigid[k]
        continue
    hits = kd.find_n(Vector(base0[i]), 12)
    ww = np.array([np.exp(-(h[2] / 0.02) ** 2) + 1e-6 for h in hits])
    disp[i] = (disp[near[[h[1] for h in hits]]] * ww[:, None]).sum(0) / ww.sum()
new = base0 + disp
me.vertices.foreach_set("co", new.astype(np.float32).ravel())
me.update()
S["HumanService"].refit(body)

fit = ph.shape_coords(body, world=False)
left = np.linalg.norm(Q + np.array([ww @ (fit[k] - base0[k]) for k, ww in track]) - L, axis=1) * 1000
ph.say("landmark distance after fitting, mm: " + ", ".join(f"{n} {v:.1f}" for n, v in zip(NAMES, left)))
core = [i for i in idx if trust[i] > 0.6]
dist = np.array([tree.find_nearest(Vector(fit[i]))[3] for i in core]) * 1000
was = np.array([tree.find_nearest(Vector(base0[i]))[3] for i in core]) * 1000
ph.say(f"distance to the scan over {len(core)} face points: median {np.median(was):.2f} -> {np.median(dist):.2f} mm, "
       f"95 % within {np.percentile(was, 95):.2f} -> {np.percentile(dist, 95):.2f} mm")
ph.set_attribute(body, "ph_photo", ph.smooth_field(me, trust * skin_only * on, 2) * skin_only)
scan.hide_render = True
scan.hide_set(True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=True)
ph.say(f"saved {a.out}")
