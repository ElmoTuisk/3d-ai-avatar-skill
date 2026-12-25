"""Rendered pictures -> finished video with sound. Ordinary Python with numpy, opencv-python and ffmpeg.

python finish_video.py framesdir out.mp4 [--fps 25] [--wav speech.wav --at 0.8] [--first 1 --last 285]
       [--shutter 0.45]   motion blur: share of the frame time the camera is open, 0 = none
       [--steady 1]       how strongly to calm shimmer in skin and hair, 0 = off
       [--sharpen 0.8] [--grain 0.006]    camera finish, 0 = off
       [--crf 15] [--workers 4]

framesdir holds 0001.png, 0002.png ... Three things are done to them that are slow or impossible inside the renderer:
fine noise that boils from frame to frame is averaged along the movement, moving lips and lashes get the blur of a real shutter
(3D motion blur made hair renders ten times slower), and edges, hair and lashes get the crispness and grain of a camera.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

import cv2 as cv
import numpy as np


def read(p):
    return cv.imdecode(np.fromfile(p, np.uint8), cv.IMREAD_COLOR)


def steady(x, prev, nxt, amount, shutter):
    """Average with the neighbours moved into place, only where they really show the same thing. Then blur what moves."""
    grey = lambda i: cv.cvtColor(i, cv.COLOR_BGR2GRAY)  # noqa: E731
    h, w = x.shape[:2]
    X, Y = np.meshgrid(np.arange(w, dtype="f4"), np.arange(h, dtype="f4"))
    here = x.astype("f4")
    total, weight, flow = here.copy(), np.ones((h, w, 1), "f4"), {}
    dis = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_MEDIUM)
    for k, other in ((-1, prev), (1, nxt)):
        if other is None:
            continue
        f = flow[k] = dis.calc(grey(x), grey(other), None)
        if amount > 0:
            q = cv.remap(other, X + f[..., 0], Y + f[..., 1], cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE).astype("f4")
            off = cv.GaussianBlur(np.abs(q - here).max(2), (0, 0), 1.2)
            a = amount * np.exp(-(off / 11) ** 2)[..., None]
            total += a * q
            weight += a
    y = np.clip(total / weight, 0, 255)
    if shutter > 0 and flow:
        for k in (-1, 1):
            flow.setdefault(k, None)
            if flow[k] is None:
                flow[k] = -flow[-k]
        flow = {k: cv.GaussianBlur(f, (0, 0), 1.6 * w / 1920) for k, f in flow.items()}
        light, add = np.power(y / 255, 2.2).astype("f4"), 0                  # light adds up linearly, pixel values don't
        steps = np.linspace(-shutter / 2, shutter / 2, 9)
        for s in steps:
            f = flow[1 if s > 0 else -1] * np.float32(abs(s))
            add = add + cv.remap(light, X - f[..., 0], Y - f[..., 1], cv.INTER_LINEAR if abs(s) > 1e-6 else cv.INTER_NEAREST, borderMode=cv.BORDER_REPLICATE)
        blurred = np.power(np.clip(add / len(steps), 0, 1), 1 / 2.2) * 255
        speed = np.maximum(np.hypot(flow[1][..., 0], flow[1][..., 1]), np.hypot(flow[-1][..., 0], flow[-1][..., 1])) * shutter
        m = np.clip((speed - .35) / .6, 0, 1)[..., None]                     # what stands still keeps its full sharpness
        y = y * (1 - m) + blurred * m
    return y.astype("f4")


def camera(im, sharpen, grain, seed, radius):
    """Unsharp mask on lightness with limited overshoot. Skin pores are left out: sharpening them ages the face."""
    x = im / 255
    L = x @ np.array([.114, .587, .299], "f4")
    d = np.zeros_like(L)
    if sharpen:
        d = L - cv.GaussianBlur(L, (0, 0), radius)
        edge = np.clip((np.sqrt(cv.GaussianBlur(d * d, (0, 0), 2.6 * radius)) - .0075) / .009, 0, 1)
        red = cv.GaussianBlur(cv.cvtColor(x, cv.COLOR_BGR2LAB)[..., 1], (0, 0), 2.2 * radius)
        skin = np.clip((red - 9) / 4, 0, 1) * (1 - np.clip((red - 21) / 3.5, 0, 1))
        d = .055 * np.tanh(sharpen * d * (1 - skin * (1 - edge)) / .055)
    if grain:
        g = cv.GaussianBlur(np.random.default_rng(seed).normal(size=L.shape).astype("f4"), (0, 0), .6)
        d = d + grain * g / g.std() * (.35 + 1.3 * np.sqrt(np.clip(L, 0, 1) * np.clip(1 - L, 0, 1)))
    return np.clip(x + d[..., None], 0, 1) * 255


def one(job):
    f, src, dst, first, last, o = job
    cv.setNumThreads(2)
    at = lambda k: read(os.path.join(src, f"{k:04d}.png")) if first <= k <= last else None  # noqa: E731
    x = at(f)
    y = steady(x, at(f - 1), at(f + 1), o.steady, o.shutter) if o.steady > 0 or o.shutter > 0 else x.astype("f4")
    y = camera(y, o.sharpen, o.grain, f, .9 * 1.2 * x.shape[1] / 1920)
    cv.imencode(".png", (y + .5).astype(np.uint8), [cv.IMWRITE_PNG_COMPRESSION, 1])[1].tofile(os.path.join(dst, f"{f:04d}.png"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("frames")
    ap.add_argument("out")
    ap.add_argument("--wav")
    for n, d in (("--fps", 25.0), ("--at", 0.0), ("--shutter", .45), ("--steady", 1.0), ("--sharpen", .8), ("--grain", .006)):
        ap.add_argument(n, type=float, default=d)
    for n, d in (("--first", None), ("--last", None), ("--crf", 15), ("--workers", 4)):
        ap.add_argument(n, type=int, default=d)
    o = ap.parse_args()
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on the PATH")
    have = sorted(int(f[:4]) for f in os.listdir(o.frames) if re.fullmatch(r"\d{4}\.png", f))
    if not have:
        sys.exit(f"no pictures like 0001.png in {o.frames}")
    first, last = o.first or have[0], o.last or have[-1]
    gone = sorted(set(range(first, last + 1)) - set(have))
    if gone:
        sys.exit(f"{len(gone)} pictures missing, first {gone[:8]}: render them before finishing")
    even = "crop=trunc(iw/2)*2:trunc(ih/2)*2,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(o.out))) as tmp:
        with ProcessPoolExecutor(o.workers) as pool:
            list(pool.map(one, [(f, o.frames, tmp, first, last, o) for f in range(first, last + 1)], chunksize=4))
        cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", f"{o.fps:g}", "-start_number", str(first), "-i", os.path.join(tmp, "%04d.png")]
        if o.wav:
            late = o.at - (first - 1) / o.fps
            cmd += (["-ss", f"{-late:.3f}"] if late < 0 else []) + ["-i", o.wav, "-filter_complex", f"[1:a]adelay={max(0, round(1000 * late))}:all=1,aresample=48000,apad[a]",
                                                                  "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
        cmd += ["-t", f"{(last - first + 1) / o.fps:.4f}", "-vf", even, "-c:v", "libx264", "-preset", "slow", "-crf", str(o.crf), "-colorspace", "bt709",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-movflags", "+faststart", o.out]
        subprocess.run(cmd, check=True)
    print(f"{o.out}: {last - first + 1} frames, {(last - first + 1) / o.fps:.1f} s, {os.path.getsize(o.out) // 1024} KB")


if __name__ == "__main__":
    main()
