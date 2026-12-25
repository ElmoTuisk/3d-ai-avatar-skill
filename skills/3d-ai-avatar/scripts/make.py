"""Run the whole pipeline with ordinary Python (3.9+), one Blender process per stage.

python make.py spec.json outdir                                  parametric person
python make.py spec.json outdir --views views --landmarks lm.json   face from a scan or image-to-3D mesh
        [--from groom]      reuse the earlier stage files (after changing only hair, for example)
        [--reuse v01]       take those stage files from the folder of an earlier version, so that this one stays as it is
        [--until skin]      stop early (stages: build [fit photo rig] skin groom face audit render)
        [--demo]            key the ten second acting test
        [--shots face,three_quarter,eyes] [--stages studio] [--size 900] [--samples 192]
        [--blender PATH]    otherwise $BLENDER, the PATH, then the newest installed version

Stage files stay in outdir/stages, renders and audit.json in outdir. The finished file is outdir/<name>.blend.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def find_blender():
    for c in (os.environ.get("BLENDER"), shutil.which("blender")):
        if c and os.path.isfile(c):
            return c
    pats = [r"C:\Program Files\Blender Foundation\Blender*\blender.exe",
            "/Applications/Blender*.app/Contents/MacOS/Blender", "/opt/blender*/blender", os.path.expanduser("~/blender*/blender")]
    hits = [h for p in pats for h in glob.glob(p)]
    key = lambda p: [int(x) for x in re.findall(r"\d+", p)]  # noqa: E731
    return max(hits, key=key) if hits else None


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("spec")
ap.add_argument("outdir")
ap.add_argument("--views")
ap.add_argument("--landmarks")
ap.add_argument("--from", dest="start")
ap.add_argument("--reuse")
ap.add_argument("--until")
ap.add_argument("--demo", action="store_true")
ap.add_argument("--shots", default="face,three_quarter,eyes")
ap.add_argument("--stages", default="studio")
ap.add_argument("--size", default="900")
ap.add_argument("--samples", default="192")
ap.add_argument("--blender")
a = ap.parse_args()
blender = a.blender or find_blender()
if not blender:
    sys.exit("Blender not found, pass --blender")
if bool(a.views) != bool(a.landmarks):
    sys.exit("--views and --landmarks go together")
with open(a.spec, encoding="utf-8-sig") as fh:
    spec = json.load(fh)
out = os.path.abspath(a.outdir)
st = os.path.join(out, "stages")
os.makedirs(st, exist_ok=True)
specp = os.path.abspath(a.spec)
f = lambda n: os.path.join(st, n + ".blend")  # noqa: E731
final = os.path.join(out, re.sub(r"[^\w-]+", "_", spec.get("name", "human")) + ".blend")
scan = bool(a.views)
steps = [("build", None, "build_human.py", [specp, f("build")] + (["--scan-fit-pending"] if scan else []))]
if scan:
    steps += [("fit", f("build"), "fit_head_to_scan.py", [f("fit"), "--views", os.path.abspath(a.views), "--landmarks", os.path.abspath(a.landmarks)]),
              ("photo", f("fit"), "photo_texture.py", [f("photo")]),
              ("rig", f("photo"), "finish_rig.py", [f("rig")])]
steps += [("skin", f("rig" if scan else "build"), "skin.py", [f("skin"), "--spec", specp]),
          ("groom", f("skin"), "groom.py", [f("groom"), "--spec", specp]),
          ("face", f("groom"), "face_rig.py", [final] + (["--demo"] if a.demo else [])),
          ("audit", final, "audit.py", ["--report", os.path.join(out, "audit.json")]),
          ("render", final, "render_stages.py", [out, "--stages", a.stages, "--shots", a.shots, "--size", a.size, "--samples", a.samples])]
names = [s[0] for s in steps]
ran_face = False
for n in (a.start, a.until):
    if n and n not in names:
        sys.exit(f"stages are {names}")
i0, i1 = names.index(a.start) if a.start else 0, names.index(a.until) if a.until else len(names) - 1
failed_audit = False
if a.reuse and not a.start:
    sys.exit("--reuse needs --from: which stage should this version start with?")
for name, src, script, args in steps[i0:i1 + 1]:
    if src and a.reuse and name == a.start:
        src = os.path.join(os.path.abspath(a.reuse), os.path.relpath(src, out))
    if src and not os.path.isfile(src):
        sys.exit(f"{src} is missing: run the earlier stages first, or take them from an earlier version with --reuse <its folder>")
    t = time.time()
    ran_face |= name == "face"
    if name == "render" and ran_face:      # fresh file: leave camera and lights in it. Never over a file the user worked in
        args = args + ["--save", final]
    cmd = [blender, "-b"] + ([src] if src else []) + ["--python-exit-code", "1", "--python", os.path.join(HERE, script), "--"] + args
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log = p.stdout.decode("utf-8", "replace")
    with open(os.path.join(st, name + ".log"), "w", encoding="utf-8") as fh:
        fh.write(log)
    lines = [ln for ln in log.splitlines() if ln.startswith("PH")]
    print(f"[{name}] {time.time() - t:.0f} s")
    for ln in lines:
        print("  " + ln)
    if name == "audit":
        failed_audit = p.returncode != 0
    elif p.returncode or any(ln.startswith("PH_ERROR") for ln in lines):
        print("\n".join(log.splitlines()[-25:]))
        sys.exit(f"stage '{name}' failed, full log in {os.path.join(st, name + '.log')}")
if i1 < names.index("face"):
    print(f"stopped after '{names[i1]}' as asked, stage files are in {st}")
    sys.exit(0)
print(f"done: {final}" + ("  BUT the audit failed, see above" if failed_audit else ""))
sys.exit(2 if failed_audit else 0)
