"""The confirmation loop: is the new version really better? Ordinary Python with numpy and opencv-python.

python compare.py init loop.json                       write an example configuration
python compare.py grid loop.json                       reference pictures with a pixel grid, to read off the regions
python compare.py measure loop.json v02                colour and detail against the photos, per region
python compare.py pairs loop.json v01 v02              blind A/B sheets for two judges, with hidden control pairs
python compare.py singles loop.json v02                photo or render? one unlabelled picture at a time
python compare.py goal loop.json v02                   the new avatar blind beside the finish line in assets/target (parts: face eyes mouth hair)
python compare.py decode loop.json TESTID "01A2 02=0 ..." ["01B1 ..."]     answers of judge 1 (and 2) -> result

Renders lie in  renders/<version>/<view>.png  beside loop.json, always from the same cameras, light and samples.
Photos are optional. Without them you still get `pairs`, just not `measure` and `singles`.
The key of every test is kept in keys/, away from the pictures: never show it, or the version names, to a judge.
"""
import collections
import csv
import json
import math
import os
import random
import re
import sys

import cv2
import numpy as np

EXAMPLE = {
    "size": 700,
    "baseline": "v01",
    "views": {
        # the views of  render_stages.py -- renders/v02 --loop. Its camera follows the eyes, so these regions fit nearly every head
        "front": {"photo": None, "face": "face",
                  "regions": {"face": [120, 90, 440, 520], "eyes": [180, 235, 400, 325], "mouth": [205, 365, 355, 445], "hair": [120, 80, 440, 260]}},
        "turned": {"photo": None, "regions": {"face": [170, 80, 510, 520], "eyes": [180, 235, 370, 325]}},
        "closed": {"photo": None, "regions": {"eyes": [180, 235, 400, 325]}},
        "open": {"photo": None, "regions": {"face": [120, 90, 440, 520], "mouth": [205, 365, 355, 465]}},
        "light": {"photo": None, "regions": {"face": [120, 90, 440, 520], "hair": [120, 80, 440, 260]}},
    },
}
BANDS = ((0, .8), (.8, 1.6), (1.6, 3.2), (3.2, 6.4))


def stop(msg):
    sys.exit("compare: " + msg)


def read(p):
    if not os.path.isfile(p):
        stop(f"missing picture {p}")
    im = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)     # fromfile: also works with non-English paths on Windows
    return im if im is not None else stop(f"cannot read {p}")


def write(p, im):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    cv2.imencode(os.path.splitext(p)[1], im)[1].tofile(p)


class Loop:
    def __init__(self, path):
        self.root = os.path.dirname(os.path.abspath(path))
        with open(path, encoding="utf-8-sig") as fh:
            self.cfg = json.load(fh)
        self.n = int(self.cfg.get("size", 700))
        self.views = self.cfg["views"]

    def p(self, *a):
        return os.path.join(self.root, *a)

    def has(self, ver, view):
        return os.path.isfile(self.p("renders", ver, view + ".png"))

    def photo(self, view):
        f = self.views[view].get("photo")
        if not f:
            return None
        im = read(self.p(f))
        k = self.n / im.shape[0]
        return cv2.resize(im, (round(im.shape[1] * k), self.n), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)

    def crop(self, im, view, region):
        x0, y0, x1, y1 = self.views[view]["regions"][region]
        return im[max(0, y0):y1, max(0, x0):x1]

    def warp(self, view):
        """Photo pixel -> render pixel, found once from the baseline and reused, so that every version is cut identically."""
        f = self.p("align", view + ".json")
        base = read(self.p("renders", self.cfg["baseline"], view + ".png"))
        if os.path.isfile(f):
            with open(f) as fh:
                return np.array(json.load(fh)["matrix"], "f4"), base.shape
        ref = self.photo(view)
        if ref is None:                                   # no photo: only scale to the working size
            return np.array([[base.shape[0] / self.n, 0, 0], [0, base.shape[0] / self.n, 0]], "f4"), base.shape
        v = self.views[view]
        x0, y0, x1, y1 = v["regions"][v.get("face", "face")]
        r, g = (cv2.cvtColor(i, cv2.COLOR_BGR2GRAY).astype("f4") for i in (ref, base))
        soft = lambda i: cv2.GaussianBlur(i, (0, 0), 1.6)  # noqa: E731
        T, best = soft(r)[y0:y1, x0:x1], None
        for s in np.geomspace(.45, 2.6, 44):              # how many render pixels one photo pixel covers, times the plain ratio
            S = g.shape[0] / self.n * s
            small = cv2.resize(g, (max(8, int(g.shape[1] / S)), max(8, int(g.shape[0] / S))), interpolation=cv2.INTER_AREA)
            if small.shape[0] < T.shape[0] or small.shape[1] < T.shape[1]:
                continue
            _, mx, _, loc = cv2.minMaxLoc(cv2.matchTemplate(soft(small), T, cv2.TM_CCOEFF_NORMED))
            if best is None or mx > best[0]:
                best = (mx, S, loc)
        if best is None:
            stop(f"{view}: the face region does not fit into the render")
        mx, S, loc = best
        small = cv2.resize(g, (int(g.shape[1] / S), int(g.shape[0] / S)), interpolation=cv2.INTER_AREA)
        kx, ky = g.shape[1] / small.shape[1], g.shape[0] / small.shape[0]
        M = np.array([[1, 0, loc[0]], [0, 1, loc[1]]], "f4")
        cc = mx
        try:
            cc, M = cv2.findTransformECC(T / 255, soft(small) / 255, M, cv2.MOTION_AFFINE, (3, 400, 1e-7))
        except cv2.error:
            print(f"{view}: fine alignment failed, using the coarse one")
        M = M.copy()
        M[:, 2] -= M[:, :2] @ np.array([x0, y0], "f4")
        W = (np.diag([kx, ky]) @ M).astype("f4")
        os.makedirs(self.p("align"), exist_ok=True)
        with open(f, "w") as fh:
            json.dump({"matrix": W.tolist(), "match": round(float(cc), 3)}, fh)
        print(f"{view}: aligned to the photo, match {cc:.2f}" + ("  LOW: look at align/" + view + ".jpg before you trust any number" if cc < .6 else ""))
        a = self.aligned(view, self.cfg["baseline"])
        h, w = ref.shape[:2]
        write(self.p("align", view + ".jpg"), np.hstack([ref, a, cv2.addWeighted(ref, .5, a, .5, 0)]))
        return W, base.shape

    def aligned(self, view, ver, scale=1):
        W, base = self.warp(view)
        im = read(self.p("renders", ver, view + ".png"))
        W = W * (im.shape[0] / base[0])
        W[:, :2] /= scale
        s = math.sqrt(abs(np.linalg.det(W[:, :2])))
        if s > 1.05:                                      # take away the detail that the smaller picture cannot hold
            im = cv2.GaussianBlur(im, (0, 0), .42 * math.sqrt(s * s - 1))
        ph = self.photo(view)
        w = ph.shape[1] if ph is not None else round(base[1] / base[0] * self.n)
        return cv2.warpAffine(im, W, (int(w * scale), int(self.n * scale)), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


def lab(im):
    return cv2.cvtColor(im.astype("f4") / 255, cv2.COLOR_BGR2LAB)


def bands(im):
    g = lab(im)[..., 0]
    return np.array([np.std((cv2.GaussianBlur(g, (0, 0), a) if a else g) - cv2.GaussianBlur(g, (0, 0), b)) for a, b in BANDS]) + 1e-6


def measure(L, ver):
    rows = []
    for v in L.views:
        ref = L.photo(v)
        if ref is None or not L.has(ver, v):
            continue
        im = L.aligned(v, ver)
        for k in L.views[v]["regions"]:
            A, B = L.crop(im, v, k), L.crop(ref, v, k)
            la, lb = (cv2.GaussianBlur(lab(z), (0, 0), 4) for z in (A, B))
            d = (la - lb).mean((0, 1))
            rows.append([ver, v, k, float(np.linalg.norm(la - lb, axis=2).mean()), *map(float, d), *(20 * np.log10(bands(A) / bands(B))).tolist()])
    if not rows:
        stop("nothing to measure: a view needs both a photo and a render")
    print("version view region | colour difference | mean lightness, red, yellow against the photo | detail in dB, fine -> coarse (0 = same as the photo)")
    for q in rows:
        print("%-8s %-12s %-8s | %5.1f | %+5.1f %+5.1f %+5.1f | %+5.1f %+5.1f %+5.1f %+5.1f" % tuple(q))
    f = L.p("measured.csv")
    new = not os.path.isfile(f)
    with open(f, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow("version view region dE dL da db fine mid coarse broad".split())
        w.writerows([[*q[:3], *(round(x, 2) for x in q[3:])] for q in rows])


def sheet(ims, labels, h):
    out = []
    for im, t in zip(ims, labels):
        z = cv2.resize(im, (round(im.shape[1] * h / im.shape[0]), h), interpolation=cv2.INTER_CUBIC)
        z = cv2.copyMakeBorder(z, 44, 6, 6, 6, cv2.BORDER_CONSTANT, value=(30, 30, 30))
        cv2.putText(z, t, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, .9, (255, 255, 255), 2, cv2.LINE_AA)
        out.append(z)
    return np.hstack(out)


PAIR_TASK = """You are judge {j}. Each numbered picture shows {what}.
Ask of every picture: which of A and B looks more like a real person{photo}? Look at it at full size and decide every one on its own.
Answer on one line, for example:  01A2 02B1 03=0
number, then A or B (or = when you truly see no difference), then how sure you are: 1 slightly, 2 clearly, 3 obviously.
Some pairs may be identical. Do not look for file names, dates or other files, and do not guess which one is newer. After the line, add one short sentence per picture on what decided it.
"""
SINGLE_TASK = """You are judge {j}. Each numbered picture is either a photograph of a person or a computer render.
Answer on one line, for example:  01r90 02p75     number, r = render or p = photo, how sure you are from 50 to 100.
Judge every picture on its own. Do not look for file names, dates or other files. After the line, add one short sentence per picture on what gave it away.
"""


GOAL_TASK = """You are judge {j}. Each numbered picture shows the same part of two different people, A and B.
They are different people on purpose: do not judge beauty, age, sex or likeness. Ask only: which of the two looks more like a real, living person? Look at skin, eyes, hair, mouth, light. Look at full size.
Answer on one line, for example:  01A2 02B1 03=0
number, then A or B (or = when you truly see no difference), then how sure you are: 1 slightly, 2 clearly, 3 obviously.
Some pairs may be identical. Do not look for file names, dates or other files. After the line, add one short sentence per picture on what looked least real in the loser.
"""


def new_test(L):
    tid = "%06x" % random.randrange(16 ** 6)
    return tid, L.p("blind", tid)


def save_key(L, tid, key):
    os.makedirs(L.p("keys"), exist_ok=True)
    with open(L.p("keys", tid + ".json"), "w", encoding="utf-8") as fh:
        json.dump(key, fh, indent=0)


def pair_test(L, q, look, task, controls=2):
    """q: (view, part, version, version). look(view, part, version) -> picture. Two folders, sides swapped, some identical pairs hidden in between."""
    for i, (v, k, a, b) in enumerate(random.sample(q, min(controls, len(q)))):
        q.append((v, k, *((a, a) if i % 2 else (b, b))))
    sides = [random.random() < .5 for _ in q]
    tid, base = new_test(L)
    key = []
    for j in (1, 2):
        order = random.sample(range(len(q)), len(q))
        for n, i in enumerate(order, 1):
            v, k, x, y = q[i]
            if sides[i] ^ (j == 2):                       # the second judge sees every pair the other way round
                x, y = y, x
            ph = look(v, k, "photo")
            ims = [z for z in (ph, look(v, k, x), look(v, k, y)) if z is not None]
            h = min(620, max(330, 2 * ims[0].shape[0]))
            write(f"{base}/judge{j}/{n:02d}.png", sheet(ims, (["PHOTO"] if ph is not None else []) + ["A", "B"], h))
            key.append({"judge": j, "item": f"{n:02d}", "view": v, "part": k, "A": x, "B": y})
        with open(f"{base}/judge{j}/TASK.txt", "w", encoding="utf-8") as fh:
            fh.write(task.format(j=j))
    save_key(L, tid, key)
    print(f"TEST {tid}: {len(q)} pairs per judge, {sum(1 for x in q if x[2] == x[3])} of them identical. Give each judge only its own folder:\n  {base}/judge1\n  {base}/judge2")


def pairs(L, a, b, only=None):
    q = [(v, k, a, b) for v in L.views if L.has(a, v) and L.has(b, v) for k in L.views[v]["regions"]
         if not only or v in only or k in only]
    if not q:
        stop(f"no view has renders of both {a} and {b}")
    ph = any(L.views[v].get("photo") for v, *_ in q)

    def look(v, k, ver):
        if ver == "photo":
            return L.crop(L.photo(v), v, k) if L.views[v].get("photo") else None
        return L.crop(L.aligned(v, ver), v, k)
    pair_test(L, q, look, PAIR_TASK.replace("{what}", "two versions, A and B" + (", most of them beside a real PHOTO" if ph else "")).replace("{photo}", " and closer to the PHOTO where there is one" if ph else ""))


def goal(L, ver, target=None):
    """The new avatar beside the finish line. Another person, so only the realism of each part can be compared, not the likeness."""
    target = target or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "target")
    with open(os.path.join(target, "target.json"), encoding="utf-8") as fh:
        T = json.load(fh)
    q = []
    for part, c in T["parts"].items():
        v = next((v for v in ([c["view"]] if c["view"] in L.views else []) + list(L.views) if L.has(ver, v) and part in L.views[v]["regions"]), None)
        if v:
            q.append((v, part, "TARGET", ver))
        else:
            print(f"no region called {part} in a view that {ver} has: left out")
    if not q:
        stop(f"goal needs regions with these names in loop.json: {', '.join(T['parts'])}")

    def look(v, k, x):
        if x == "photo":
            return None
        c = T["parts"][k]
        x0, y0, x1, y1 = c["box"]
        t = read(os.path.join(target, c["file"]))[y0:y1, x0:x1]
        o = L.crop(L.aligned(v, ver), v, k)
        s = min(1, o.shape[0] / t.shape[0], o.shape[1] / t.shape[1]), min(1, t.shape[0] / o.shape[0], t.shape[1] / o.shape[1])
        im, f = (t, s[0]) if x == "TARGET" else (o, s[1])     # both as sharp and as large as the poorer one, otherwise the size decides
        im = cv2.resize(im, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else im
        h, w = (min(a, b) for a, b in zip([round(z * s[0]) for z in t.shape[:2]], [round(z * s[1]) for z in o.shape[:2]]))
        y, z = (im.shape[0] - h) // 2, (im.shape[1] - w) // 2
        return im[y:y + h, z:z + w]
    pair_test(L, q, look, GOAL_TASK)
    print("Answers for this test say how far the avatar is from the finish line: every part that both judges give to TARGET is the next thing to work on.")


def singles(L, ver):
    q = [(v, k, w) for v in L.views if L.views[v].get("photo") and L.has(ver, v) for k in L.views[v]["regions"] for w in ("photo", ver)]
    if not q:
        stop("singles needs views with a photo: without real photos in the mix the answers mean nothing")
    tid, base = new_test(L)
    key = []
    for j in (1, 2):
        random.shuffle(q)
        for n, (v, k, w) in enumerate(q, 1):
            z = L.crop(L.photo(v) if w == "photo" else L.aligned(v, ver), v, k)
            h = min(620, max(380, 2 * z.shape[0]))
            write(f"{base}/judge{j}/{n:02d}.png", cv2.resize(z, (round(z.shape[1] * h / z.shape[0]), h), interpolation=cv2.INTER_CUBIC))
            key.append({"judge": j, "item": f"{n:02d}", "view": v, "part": k, "what": w})
        with open(f"{base}/judge{j}/TASK.txt", "w", encoding="utf-8") as fh:
            fh.write(SINGLE_TASK.format(j=j))
    save_key(L, tid, key)
    print(f"TEST {tid}: {len(q)} pictures per judge, half of them photos. Give each judge only its own folder:\n  {base}/judge1\n  {base}/judge2")


def decode(L, tid, *answers):
    f = L.p("keys", tid + ".json")
    if not os.path.isfile(f):
        stop(f"no such test: {tid}")
    with open(f, encoding="utf-8") as fh:
        key = {(k["judge"], k["item"]): k for k in json.load(fh)}
    total = {j: sum(1 for q in key if q[0] == j) for j in (1, 2)}
    if "what" in next(iter(key.values())):
        R = collections.defaultdict(list)
        for j, s in enumerate(answers, 1):
            got = re.findall(r"\b(\d\d)([rp])(\d+)\b", s)
            if len(got) != total[j]:
                print(f"judge {j} answered {len(got)} of {total[j]}")
            for n, w, p in got:
                k = key[(j, n)]
                R[(k["part"], "photo" if k["what"] == "photo" else "render")].append(int(p) if w == "r" else 100 - int(p))
        print("part | how sure the judges are that it is a render, 0-100")
        mean = lambda x: f"{sum(x) / len(x):.0f}" if x else "-"  # noqa: E731
        for part in sorted({k[0] for k in R}):
            print(f"{part:10s} render {mean(R[(part, 'render')]):>3}   photo {mean(R[(part, 'photo')]):>3}")
        print("It passes only when both numbers are close to each other. A render at 90 beside photos at 10 is still recognised every time.")
        return
    R = collections.defaultdict(dict)
    for j, s in enumerate(answers, 1):
        got = re.findall(r"\b(\d\d)([AB=])(\d)\b", s)
        if len(got) != total[j]:
            print(f"judge {j} answered {len(got)} of {total[j]}")
        for n, w, p in got:
            k = key[(j, n)]
            same = k["A"] == k["B"]
            R[(same, k["view"], k["part"], k["A"] if same else "")][j] = (w if same else ("=" if w == "=" else k[w]), int(p))
    noise = max([x[1] for q, d in R.items() if q[0] for x in d.values() if x[0] != "="], default=0)
    tot = collections.Counter()
    for (same, v, p, _), d in sorted(R.items()):
        got = [d[j] for j in sorted(d)]
        if same:
            print(f"{v:12s} {p:10s} IDENTICAL PAIR   {got}")
            continue
        if len(got) < len(answers):
            res = "answer missing"
        elif len({x[0] for x in got}) > 1:
            res = "judges disagree"
        elif got[0][0] != "=" and min(x[1] for x in got) <= noise:
            res = "within noise"
        else:
            res = "no difference" if got[0][0] == "=" else got[0][0]
        tot[res] += 1
        print(f"{v:12s} {p:10s} {res:16s} {got}")
    print("TOTAL", dict(tot))
    if noise:
        print(f"A judge saw a difference of strength {noise} between identical pictures, so wins of strength {noise} or less do not count.")
    if len(answers) < 2:
        print("Only one judge. Get a second one before you decide anything.")
    names = sorted({x for k in key.values() for x in (k["A"], k["B"])})
    if "TARGET" in names:                                          # the finish line is not a version one could keep: say what to work on instead
        S_ = {p: min(x[1] for x in d.values()) for (same, v, p, _), d in R.items() if not same and {x[0] for x in d.values()} == {"TARGET"}}
        rest = sorted({p for (same, v, p, _) in R if not same} - set(S_))
        print("Still recognisably below the finish line, largest gap first: " + (", ".join(f"{p} ({'slightly clearly obviously'.split()[n - 1]})" for p, n in sorted(S_.items(), key=lambda q: -q[1])) or "nothing"))
        print("As real as the finish line to at least one judge: " + (", ".join(rest) or "nothing yet"))
    elif len(names) == 2:
        a, b = names
        n, m = tot[a] + tot[b], max(tot[a], tot[b])
        if n:
            chance = min(1, 2 * sum(math.comb(n, i) for i in range(m, n + 1)) / 2 ** n)
            print(f"{a} {tot[a]} : {tot[b]} {b}, counting pairs where the judges clearly agree. A coin would give a result this clear {chance:.1%} of the time" + ("." if chance < .1 else ": not decided, keep the old version or test more views."))


def grid(L):
    for v in L.views:
        im = L.photo(v)
        if im is None:
            im = L.aligned(v, L.cfg["baseline"])
        im = im.copy()
        for x in range(0, im.shape[1], 50):
            cv2.line(im, (x, 0), (x, im.shape[0]), (0, 255, 255) if x % 100 == 0 else (90, 90, 90), 1)
            cv2.putText(im, str(x), (x + 2, 12), cv2.FONT_HERSHEY_SIMPLEX, .38, (0, 255, 255), 1, cv2.LINE_AA)
        for y in range(0, im.shape[0], 50):
            cv2.line(im, (0, y), (im.shape[1], y), (0, 255, 255) if y % 100 == 0 else (90, 90, 90), 1)
            cv2.putText(im, str(y), (2, y + 12), cv2.FONT_HERSHEY_SIMPLEX, .38, (0, 255, 255), 1, cv2.LINE_AA)
        for k, (x0, y0, x1, y1) in L.views[v]["regions"].items():
            cv2.rectangle(im, (x0, y0), (x1, y1), (80, 80, 255), 2)
            cv2.putText(im, k, (x0 + 4, y0 + 18), cv2.FONT_HERSHEY_SIMPLEX, .55, (80, 80, 255), 2, cv2.LINE_AA)
        write(L.p("grid", v + ".png"), im)
        print("grid/" + v + ".png")


def main(a):
    if len(a) < 2 or a[0] not in ("init", "grid", "measure", "pairs", "singles", "goal", "decode"):
        sys.exit(__doc__)
    if a[0] == "init":
        if os.path.exists(a[1]):
            stop(f"{a[1]} exists already")
        with open(a[1], "w", encoding="utf-8") as fh:
            json.dump(EXAMPLE, fh, indent=1)
        print(f"wrote {a[1]}: it fits the five pictures of  render_stages.py -- renders/v01 --loop. For other views change it, run grid and correct the regions [left, top, right, bottom]")
        return
    L = Loop(a[1])
    if a[0] == "pairs":
        only = next((x.split("=", 1)[1].split(",") for x in a if x.startswith("--only=")), None)
        a = [x for x in a if not x.startswith("--")]
        pairs(L, a[2], a[3], only)
    else:
        {"grid": grid, "measure": measure, "singles": singles, "goal": goal, "decode": decode}[a[0]](L, *a[2:])


if __name__ == "__main__":
    main(sys.argv[1:])
