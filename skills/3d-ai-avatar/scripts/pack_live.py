"""Pictures and shape from export_live.py -> a few small files for the browser. Ordinary Python with numpy and opencv-python.

python pack_live.py workdir ../my-page/avatar [--background city.jpg] [--quality 94]

--background   picture behind the character. Default: a soft dark studio backdrop
Writes avatar.json, avatar.bin and the .webp layers. The page only needs these; workdir can be kept for later changes.
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from live_states import INSIDE, STATES, TRUTH  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("work")
ap.add_argument("out")
ap.add_argument("--background")
ap.add_argument("--quality", type=int, default=94)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
J = json.load(open(os.path.join(a.work, "live.json"), encoding="utf-8"))
G = np.load(os.path.join(a.work, "shape.npz"))
F, D, CROPS, NAMES = J["F"], J["density"], J["crops"], J["names"]
EPS = .02                                                          # mm: movements below this are not stored
parts, META, pos = [], {}, 0


def add(name, x, kind):
    """One block of numbers in avatar.bin."""
    global pos
    b = np.ascontiguousarray(x, kind).tobytes()
    META[name] = [pos, int(np.size(x)), np.dtype(kind).name]
    parts.append(b + b"\0" * (-len(b) % 4))
    pos += len(b) + (-len(b)) % 4


def moves(name, ids, keep=None):
    """Sparse movement of the points ids for every slider: straight part and bend, as 16-bit numbers."""
    out = {}
    for i, k in enumerate(NAMES):
        A, B = G[f"{name}|A|{k}"][ids], G[f"{name}|B|{k}"][ids]
        if keep is not None:
            A, B = A * keep(k), B * keep(k)
        j = np.where(np.linalg.norm(A, axis=1) + np.linalg.norm(B, axis=1) > (.002 if k.startswith("head") and J["kind"] == "arkit" else EPS))[0]
        if not len(j):
            continue
        s = float(max(np.abs(A[j]).max(), np.abs(B[j]).max(), 1e-6))
        add(f"{name}{i}i", j, "u4")
        add(f"{name}{i}a", np.round(A[j] / s * 32767), "i2")
        bend = np.abs(B[j]).max() > .15 * EPS
        if bend:
            add(f"{name}{i}b", np.round(B[j] / s * 32767), "i2")
        out[k] = [i, s, int(bend)]
    return out


def picture(q):
    return F * q[:, :2] / q[:, 2:], q[:, 2]


def read(nm):
    p = os.path.join(a.work, nm + ".png")
    im = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED) if os.path.isfile(p) else None
    if im is None:
        sys.exit(f"pack_live: missing picture {p}. Run export_live.py again, it renders only what is missing")
    return im


def smooth(t, lo, hi):
    x = np.clip((t - lo) / (hi - lo), 0, 1)
    return x * x * (3 - 2 * x)


def edges(T):
    return np.unique(np.sort(np.concatenate([T[:, :2], T[:, 1:], T[:, [2, 0]]]), axis=1), axis=0)


BC = np.array([(i / 5, j / 5, 1 - (i + j) / 5) for i in range(6) for j in range(6 - i)])


def seen(q, T, s=None, slack=1.8):
    """Which points does the lens see? A rough depth picture made of sample points on every triangle."""
    s = s or 2.0 / D
    p, d = picture(q)
    lo = p.min(0)
    size = np.minimum(((p.max(0) - lo) * s).astype(int) + 3, 4000)
    P = np.einsum("bk,tkc->tbc", BC, p[T]) - lo
    ix = np.clip(np.round(P * s).astype(int), 0, size - 1)
    z = np.full(size[0] * size[1], np.inf)
    np.minimum.at(z, (ix[..., 1] * size[0] + ix[..., 0]).ravel(), (d[T] @ BC.T).ravel())
    z = cv2.erode(np.where(np.isfinite(z), z, 1e9).reshape(size[1], size[0]).astype(np.float32), np.ones((2, 2)))
    i = np.clip(np.round((p - lo) * s).astype(int), 0, size - 1)
    n = np.cross(q[T[:, 1]] - q[T[:, 0]], q[T[:, 2]] - q[T[:, 0]])
    N = np.stack([sum(np.bincount(T[:, k], n[:, c], len(q)) for k in range(3)) for c in range(3)], 1)
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
    view = -q / np.linalg.norm(q, axis=1)[:, None]
    c = (N * view).sum(1)
    if np.median(c[d <= z[i[:, 1], i[:, 0]] + slack]) < 0:       # right, up, distance is a mirrored system: normals may point the other way
        c = -c
    return p, d <= z[i[:, 1], i[:, 0]] + slack, c


def uv_of(p, crop):
    x0, y0, x1, y1 = CROPS[crop]
    return np.stack([(p[:, 0] - x0) / (x1 - x0), (y1 - p[:, 1]) / (y1 - y0)], 1)


def near_mean(E, f, n):
    """Mean of the neighbours of every point."""
    i, j = np.concatenate([E[:, 0], E[:, 1]]), np.concatenate([E[:, 1], E[:, 0]])
    c = np.maximum(np.bincount(i, minlength=n), 1)
    return np.stack([np.bincount(i, f[j, k], n) for k in range(f.shape[1])], 1) / c[:, None]


# ---- skin -------------------------------------------------------------------------------------------------------------------
S_ = list(STATES)
V, T, w = G["skin|V"], G["skin|T"].astype(int), G["skin|w"]
n, E = len(V), edges(T)
lip, eye = np.array(J["lip"]), np.array(J["eye"])
UV, VI, ANY, REAL = [], [], np.zeros(n, bool), np.zeros(n, bool)
for s in S_:
    p, vis, c = seen(G[f"skin|S|{s}"], T)
    uv = uv_of(p, "skin")
    inside = (np.abs(uv - .5) < .497).all(1)
    ANY |= vis & (c > -.05) & inside
    REAL |= vis & (c > .02) & inside
    v = np.where(vis & inside, smooth(c, .02, .34) * .97 + .03, 0.)[:, None]
    for _ in range(2):                                            # a point next to an unseen one counts less, so pictures fade into each other
        m = v[:, 0].copy()
        np.minimum.at(m, E[:, 0], v[E[:, 1], 0])
        np.minimum.at(m, E[:, 1], v[E[:, 0], 0])
        v = .5 * v + .5 * m[:, None]
        v = .5 * v + .5 * near_mean(E, v, n)
    UV.append(uv)
    VI.append(v[:, 0])
hx, hy = [k for k in NAMES if k in ("head_turn", "head_yaw")], "head_nod"
if hx:                                                             # what a turned or nodding head shows as well
    for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        u, v_ = x * (.12 if hx[0] == "head_turn" else 7), y * (.15 if J["kind"] == "sliders" else 4)
        q = V + G[f"skin|A|{hx[0]}"] * u + G[f"skin|B|{hx[0]}"] * u * u + G[f"skin|A|{hy}"] * v_ + G[f"skin|B|{hy}"] * v_ * v_
        p, vis, c = seen(q, T)
        ANY |= vis & (c > -.05)
UV, VI = np.stack(UV, 1), np.stack(VI, 1)
rest = G["skin|S|rest"]
L_ = rest - lip
cave = (np.abs(L_[:, 0]) < 38) & (np.abs(L_[:, 1]) < 20) & (L_[:, 2] > 1)      # inside of the mouth and never in a picture: dark, not lip-coloured
done = REAL & (VI.sum(1) > .02)                                    # really seen in some picture. The softened weights reach a few rows behind the lip, where the picture shows something else
dark, ring = np.zeros(n), 0
missing = int((ANY & ~done).sum())
for _ in range(80):                                                # points in no picture borrow the place of their nearest seen neighbours
    i, j = np.concatenate([E[:, 0], E[:, 1]]), np.concatenate([E[:, 1], E[:, 0]])
    f = done[j] & ~done[i]
    if not f.any():
        break
    i, j = i[f], j[f]
    W = VI[j] + 1e-6
    sw = np.stack([np.bincount(i, W[:, k], n) for k in range(len(S_))], 1)
    q = np.unique(i)
    for c in (0, 1):
        UV[q, :, c] = np.stack([np.bincount(i, W[:, k] * UV[j, k, c], n) for k in range(len(S_))], 1)[q] / sw[q]
    VI[q] = np.maximum(sw[q] / np.bincount(i, minlength=n)[q][:, None] * .9, 1e-6)
    VI[q] *= np.maximum(1, .03 / VI[q].sum(1))[:, None]
    done[q] = True
    ring += 1
    dark[q[cave[q]]] = min(1, ring / 3)                             # the wet inner edge of the lip keeps its colour, two rows further in it is dark
keep = ANY & (w > .004)
for _ in range(4):
    k = keep.copy()
    np.logical_or.at(k, E[:, 0], keep[E[:, 1]])
    np.logical_or.at(k, E[:, 1], keep[E[:, 0]])
    keep = k
T2 = T[keep[T].all(1)]
ids = np.unique(T2)
m = np.full(n, -1)
m[ids] = np.arange(len(ids))
T2 = m[T2]
half = smooth(rest[ids, 1], lip[1] + .42 * (eye[1] - lip[1]), lip[1] + .78 * (eye[1] - lip[1]))      # 0: mouth half of the face, 1: eye half
fade = smooth(w[ids], .01, .10)                                    # the neck runs out into the still picture of the body
add("skinV", V[ids], "f4")
add("skinT", T2, "u4")
add("skinUV", np.round(np.clip(UV[ids], 0, 1) * 65535), "u2")
add("skinW", np.c_[np.round(VI[ids] * 255), np.round(half * 255), np.round(dark[ids] * 255)], "u1")
add("skinF", np.round(fade * 255), "u1")
SK = moves("skin", ids)

# ---- eyes: one picture without the lids in front --------------------------------------------------------------------------------
Ve, Te = G["eyes|V"], G["eyes|T"].astype(int)
Re = G["eyes|S|rest"]
from scipy.sparse import coo_matrix  # noqa: E402
from scipy.sparse.csgraph import connected_components  # noqa: E402
Ee = edges(Te)
part = connected_components(coo_matrix((np.ones(len(Ee)), (Ee[:, 0], Ee[:, 1])), (len(Ve),) * 2), False)[1]
box_ = {i: (Re[part == i].min(0), Re[part == i].max(0)) for i in np.unique(part)}
for i, (lo, hi) in box_.items():                                   # eyes are often a ball inside a clear shell. The picture already shows both, so only the outer one is kept: the inner would poke through when the eye turns
    if any(q != i and (l2[:2] - 1 < lo[:2]).all() and (h2[:2] + 1 > hi[:2]).all() and (l2[2], -(h2 - l2)[0], q) < (lo[2], -(hi - lo)[0], i) for q, (l2, h2) in box_.items()):
        Te = Te[part[Te[:, 0]] != i]
p, vis, c = seen(Re, Te, slack=1.5)                                # a round ball: the depth test must be loose, or its steep side hides itself
gone = np.setdiff1d(np.arange(len(Ve)), Te)
vis[gone], c[gone] = False, -1
front = vis & (c > .05)
k = front[Te].any(1)
for _ in range(4):                                                 # some rows more than the picture shows, because the eye turns
    e = np.zeros(len(Ve), bool)
    e[Te[k]] = True
    k = e[Te].any(1) & (Re[Te][..., 2].max(1) < np.percentile(Re[front, 2], 99) + 6)
good, rim = np.where(vis & (c > .16))[0], np.where(k[:, None] & True, Te, -1)
rim = np.setdiff1d(np.unique(rim[rim >= 0]), good)
for i in rim:                                                      # the edge of the ball borrows its colour from a little further in: the picture is empty there
    p[i] = p[good[np.argmin(((Re[good] - Re[i]) ** 2).sum(1))]]
Te = Te[k]
ie = np.unique(Te)
m = np.full(len(Ve), -1)
m[ie] = np.arange(len(ie))
add("eyesV", Ve[ie], "f4")
add("eyesT", m[Te], "u4")
add("eyesUV", np.round(np.clip(uv_of(p, "eyes")[ie], 0, 1) * 65535), "u2")
EY = moves("eyes", ie)

# ---- teeth, gums, tongue ----------------------------------------------------------------------------------------------------------------
MO, inside = {}, []
if len(G["mouth|V"]) and os.path.isfile(os.path.join(a.work, f"mouth_{INSIDE[0]}.png")):
    inside = INSIDE
    Vm, Tm = G["mouth|V"], G["mouth|T"].astype(int)
    nm_, Em = len(Vm), edges(Tm)
    U, W, col, cw = [], [], np.zeros((nm_, 3)), np.zeros(nm_)
    for s in INSIDE:
        p, vis, c = seen(G[f"mouth|S|{s}"], Tm, slack=.6)
        uv = uv_of(p, "mouth")
        U.append(uv)
        ok = vis & (np.abs(uv - .5) < .5).all(1)
        v = np.where(ok, smooth(c, .02, .3), 0)
        whole = near_mean(Em, (v > 0)[:, None].astype(float), nm_)[:, 0]
        v = v * whole ** 6                                        # points at the rim of what a picture shows count less
        im = read("mouth_" + s).astype(np.float32)
        px = cv2.remap(im, (uv[:, 0] * im.shape[1] - .5).astype("f4")[:, None], (uv[:, 1] * im.shape[0] - .5).astype("f4")[:, None], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[:, 0]
        k = v * (whole > .99) * (px[:, 3] > 250)
        col += px[:, :3] * k[:, None]
        cw += k
        W.append(v)
    ok = cw > .02
    c0 = np.where(ok[:, None], col / np.maximum(cw, 1e-6)[:, None], 0)
    x, h = c0 * ok[:, None], ok[:, None].astype(float)
    for _ in range(300):
        nx, nh = near_mean(Em, x, nm_), near_mean(Em, h, nm_)
        x, h = np.where(ok[:, None], c0, nx), np.where(ok[:, None], 1., nh)
    c0 = np.where(h > 1e-6, x / np.maximum(h, 1e-6), [14, 10, 24])
    far, k = np.zeros(nm_), ok.astype(float)
    for _ in range(12):                                           # what no picture shows lies in shadow: darker with every row away from the light
        k = np.maximum(k, near_mean(Em, k[:, None], nm_)[:, 0] > 0)
        far += 1 - k
    c0 = c0 * np.where(ok, 1, .72 ** (far + 1))[:, None]
    k = np.stack(W).max(0) > 0
    for _ in range(6):                                            # a few rows more than the pictures show, because jaw and tongue move
        k = k | (near_mean(Em, k[:, None].astype(float), nm_)[:, 0] > 0)
    Tm = Tm[k[Tm].any(1)]
    im_ = np.unique(Tm)
    m = np.full(nm_, -1)
    m[im_] = np.arange(len(im_))
    add("mouthV", Vm[im_], "f4")
    add("mouthT", m[Tm], "u4")
    add("mouthUV", np.round(np.clip(np.stack(U, 1)[im_], 0, 1) * 65535), "u2")
    add("mouthW", np.c_[np.round(np.stack(W, 1)[im_] * 255), np.zeros((len(im_), 2))], "u1")
    add("mouthC", np.c_[np.round(np.clip(c0[im_][:, ::-1], 0, 255)), np.full(len(im_), 255)], "u1")
    MO = moves("mouth", im_)

# ---- lashes: at most six points of every hair -----------------------------------------------------------------------------------------------
LASH = [.05, .036, .03]
LA, nl = {}, 0
if "lashes|len" in G.files:
    ids_, end, st = [], [], 0
    for c in G["lashes|len"]:
        i = np.unique(np.round(np.linspace(0, c - 1, min(c, 6))).astype(int)) + st
        ids_ += i.tolist()
        end += [1] * (len(i) - 1) + [0]
        st += c
    ids_, nl = np.array(ids_), len(ids_)
    add("lashesV", G["lashes|V"][ids_], "f4")
    add("lashesR", np.where(np.array(end), G["lashes|r"][ids_], -1), "f4")
    LA = moves("lashes", ids_)
    if os.path.isfile(os.path.join(a.work, "lashes.png")):         # colour of the hairs as the camera saw them
        im = read("lashes").astype("f4")
        al = im[..., 3] / 255
        LASH = [round(float(x), 3) for x in (im[..., :3] * (al ** 2)[..., None]).sum((0, 1)) / max((al ** 2).sum(), 1e-6) / 255][::-1]

# ---- hair: a net in front of the head that carries the hair picture ------------------------------------------------------------------------------
HA = {}
if "hair" in J["pictures"].values():
    x0, y0, x1, y1 = CROPS["hair"]
    gx, gy = 65, 81
    X, Y = np.meshgrid(np.linspace(x0, x1, gx), np.linspace(y1, y0, gy))
    p, vis, c = seen(rest, T)
    i = np.where(vis & (c > .05))[0]
    P, Z = p[i], rest[i, 2]
    q = np.stack([X.ravel(), Y.ravel()], 1)
    near = np.empty(len(q), int)
    z = np.empty(len(q))
    for j in range(len(q)):
        d = np.hypot(*(P - q[j]).T)
        near[j] = i[np.argmin(d)]
        W = 1 / (d + 3 * D) ** 4
        z[j] = (W * Z).sum() / W.sum()
    z = cv2.GaussianBlur(z.reshape(gy, gx).astype("f4"), (0, 0), 1.2).ravel() - 6
    Vh = np.c_[q[:, 0] * z / F, q[:, 1] * z / F, z]
    t = np.arange(gx * gy).reshape(gy, gx)
    add("hairV", Vh, "f4")
    add("hairT", np.r_[np.stack([t[:-1, :-1], t[1:, :-1], t[:-1, 1:]], 2).reshape(-1, 3), np.stack([t[:-1, 1:], t[1:, :-1], t[1:, 1:]], 2).reshape(-1, 3)], "u4")
    add("hairUV", np.round(np.clip(uv_of(q, "hair"), 0, 1) * 65535), "u2")
    for i_, k in enumerate(NAMES):                                # the net follows the head, not the face under it
        if not k.startswith("head"):
            continue
        s, AB = 0, []
        for ab in "AB":
            f = G[f"skin|{ab}|{k}"][near].reshape(gy, gx, 3).astype("f4")
            AB.append(np.stack([cv2.GaussianBlur(f[..., c], (0, 0), 2.) for c in range(3)], 2).reshape(-1, 3))
        s = float(max(np.abs(AB[0]).max(), np.abs(AB[1]).max(), 1e-6))
        add(f"hair{i_}i", np.arange(gx * gy), "u4")
        add(f"hair{i_}a", np.round(AB[0] / s * 32767), "i2")
        add(f"hair{i_}b", np.round(AB[1] / s * 32767), "i2")
        HA[k] = [i_, s, 1]


# ---- pictures ---------------------------------------------------------------------------------------------------------------------------------------
def spread(im):
    """Colour runs on outside the edge, so that the rim of a moving layer never picks up emptiness."""
    al = im[..., 3].astype("f4") / 255
    ins = cv2.erode((al > .985).astype("f4"), np.ones((3, 3)))
    c = im[..., :3].astype("f4")
    num, res, hole = c * ins[..., None], c.copy(), ins < .5
    for sg in (2, 5, 12, 30, 80):
        W = cv2.GaussianBlur(ins, (0, 0), sg)
        f = cv2.GaussianBlur(num, (0, 0), sg) / np.maximum(W, 1e-6)[..., None]
        u = hole & (W > .02)
        res[u] = f[u]
        hole &= ~u
    return np.clip(res, 0, 255).astype(np.uint8)


def fringe(im):
    """The same for see-through strands: they keep their own colour and get no grey edge."""
    al = im[..., 3].astype("f4") / 255
    c = im[..., :3].astype("f4")
    f = cv2.GaussianBlur(c * al[..., None], (0, 0), 4) / np.maximum(cv2.GaussianBlur(al, (0, 0), 4), 1e-4)[..., None]
    k = np.clip(al * 6, 0, 1)[..., None]
    return np.dstack([np.clip(c * k + f * (1 - k), 0, 255).astype(np.uint8), im[..., 3]])


total = 0


def save(nm, im, q=None):
    global total
    b = cv2.imencode(".webp", im, [cv2.IMWRITE_WEBP_QUALITY, q or a.quality])[1]
    b.tofile(os.path.join(a.out, nm + ".webp"))
    total += len(b)
    return [im.shape[1], im.shape[0]]


size = {}
for s in S_:
    size["skin"] = save("skin_" + s, spread(read("skin_" + s)))
for s in inside:
    im = read("mouth_" + s).astype("f4")
    al = im[..., 3:] / 255
    size["mouth"] = save("mouth_" + s, (im[..., :3] * al + np.array([14, 10, 24]) * (1 - al)).astype(np.uint8))
# The ball is stored as it looks without a face around it. The shadow of the lids is a second picture that stays where it is while the eye turns under it.
free, lit = read("eyes_free"), read("eyes")
size["eyes"] = save("eyes", spread(free))
soft = lambda im: cv2.GaussianBlur(im[..., :3].astype("f4") * (im[..., 3:] / 255), (0, 0), 1.3)
shade = np.clip((soft(lit) + .5) / (soft(free) + .5), 0, 1.6)
seen_ = np.where((shade.mean(2) > .28) & (free[..., 3] > 250), 255, 0)      # behind the lids there is only darkness: carry on the shadow of the edge, for the moment the eye opens wider
size["eyes_shade"] = save("eyes_shade", np.clip(spread(np.dstack([shade * 150, seen_]).astype(np.uint8))[..., :3], 0, 255).astype(np.uint8), 96)
for s in ("body", "front") + (("hair",) if HA else ()):
    im = read(s)
    if s == "body" and MO:                                         # the still picture lies behind everything. Between teeth and cheek one looks past them all: there must be darkness, not chin
        x0, y0, x1, y1 = CROPS["body"]
        (mx, my), mm_ = F * lip[:2] / lip[2], F / lip[2]
        X_, Y_ = np.meshgrid(np.linspace(x0, x1, im.shape[1]), np.linspace(y1, y0, im.shape[0]))
        r_ = np.hypot((X_ - mx) / (40 * mm_), (Y_ - my + 3 * mm_) / (29 * mm_))
        k_ = smooth(r_, .8, 1)[..., None]
        im = np.dstack([im[..., :3] * k_ + np.array([5, 4, 10]) * (1 - k_), im[..., 3]]).astype(np.uint8)
    size[s] = save(s, fringe(im)) if im[..., 3].any() else None
if a.background:
    im = cv2.imdecode(np.fromfile(a.background, np.uint8), cv2.IMREAD_COLOR)
    if im is None:
        sys.exit(f"pack_live: cannot read {a.background}")
else:
    y, x = np.mgrid[0:900, 0:1600].astype("f4")
    g = np.exp(-(((x - 800) / 700) ** 2 + ((y - 380) / 480) ** 2))[..., None]
    im = np.array([30, 27, 25]) + g * np.array([40, 36, 33]) + np.random.default_rng(1).normal(0, 1.2, (900, 1600, 1))
    im = np.clip(im, 0, 255).astype(np.uint8)
size["background"] = save("background", im)
for s in TRUTH:                                                     # kept beside the page for check.html, not loaded by it
    if os.path.isfile(os.path.join(a.work, s + ".png")):
        save(s, read(s), 95)
open(os.path.join(a.out, "avatar.bin"), "wb").write(b"".join(parts))
json.dump({"blocks": META, "kind": J["kind"], "k_jaw": J["k_jaw"], "gaps": J["gaps"], "to": J["to"], "F": F, "distance": J["distance"], "frame": J["frame"], "crops": CROPS, "size": size,
           "states": S_, "inside": inside, "poses": {k: J["poses"][k] for k in [*STATES, *TRUTH]}, "core": J["states"], "lashes": nl, "lash_colour": LASH, "lip": J["lip"], "eye": J["eye"],
           "moves": {"skin": SK, "eyes": EY, "mouth": MO, "lashes": LA, "hair": HA}}, open(os.path.join(a.out, "avatar.json"), "w"), separators=(",", ":"))
print(f"skin {len(ids)} points ({missing} seen only when the head turns), eyes {len(ie)}, mouth {META.get('mouthV', [0, 0])[1] // 3}, lashes {nl}; numbers {pos / 1e6:.1f} MB, pictures {total / 1e6:.1f} MB")
