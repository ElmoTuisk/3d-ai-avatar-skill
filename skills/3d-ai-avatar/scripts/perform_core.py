"""Speech and living behaviour as plain curves. No Blender in here: perform.py puts the curves on a character.

Everything is computed from three things: timed letters, the loudness of the voice, and a random seed.
The numbers come from an avatar that was tuned against blind comparisons, see references/speech-and-behaviour.md.
"""
import json
import math
import re

import numpy as np

HZ = 200                      # internal rate, sampled down to video frames at the very end
VOWELS = "AÄEIOÕÖUÜ"

# goal and strength of every sound for every movement. Neighbouring sounds share the time between them by strength, so a short
# sound still reaches its shape, rounding starts before O and U, and sounds that don't care (K, T, L) take the shape of the vowel
# beside them. "_" is rest, "~" a short pause. jaw: 1 = 34 mm between the front teeth.
_R = {"A": (0, 3.6), "Ä": (0, 3.6), "E": (0, .8), "I": (0, 1), "Õ": (0, .5), "F": (0, .4), "M": (0, .2), "S": (0, .25), "_": (0, .6)}
GOALS = {   # movement: (goals, reach before, reach after [s], smoothing [ms])
    "jaw": ({"A": (.312, 1), "Ä": (.290, 1), "Õ": (.200, .8), "E": (.200, .85), "Ö": (.170, 1), "I": (.112, 1.1), "Ü": (.095, 1.2), "O": (.200, 1),
             "U": (.105, 1.2), "H": (.150, .12), "K": (.145, .28), "R": (.118, 1), "L": (.165, .6), "N": (.122, 1.1), "T": (.095, 1.6), "S": (.076, 3),
             "Š": (.080, 3), "F": (.070, 2.2), "M": (.100, .6), "_": (0, .9), "~": (.045, .6)}, .034, .034, 15),
    "pucker": ({**_R, "U": (.80, 1.4), "Ü": (.78, 1.4), "O": (.54, 2), "Ö": (.50, 1.9), "Š": (.34, 1.6)}, .054, .056, 18),
    "funnel": ({**_R, "U": (.12, 1.4), "Ü": (.10, 1.4), "O": (.30, 2), "Ö": (.26, 1.9), "Š": (.26, 1.6)}, .054, .056, 18),
    "together": ({"U": (.066, 1.2), "Ü": (.062, 1.2), "O": (.085, 1.2), "Ö": (.070, 1.2), "I": (.012, .8), "S": (0, 1), "Š": (0, 1), "A": (0, .8),
                  "Ä": (0, .8), "E": (0, .8), "Õ": (0, .8), "F": (0, 1), "_": (0, .8)}, .045, .045, 18),
    "stretch": ({"I": (.56, 1.2), "E": (.30, .9), "Ä": (.40, 1), "S": (.24, .7), "Õ": (.10, .6), "A": (.34, 1), "O": (0, 1), "U": (0, 1), "Ö": (0, 1),
                 "Ü": (0, 1), "Š": (0, 1), "F": (.08, .4), "T": (.08, .2), "N": (.08, .2), "L": (.08, .2), "R": (.06, .2), "K": (.05, .12),
                 "M": (.03, .3), "_": (0, .6)}, .045, .045, 16),
    "corners": ({"I": (.22, 1.2), "E": (.15, .9), "Ä": (.13, .9), "S": (.06, .6), "A": (.11, .9), "O": (0, 1), "U": (0, 1), "Ö": (0, 1), "Ü": (0, 1),
                 "Š": (0, .8), "F": (0, .4), "Õ": (0, .5), "M": (0, .3), "_": (0, .6)}, .045, .045, 16),
    "lower_lip": ({"A": (.05, .7), "Ä": (.08, .8), "E": (.11, .9), "I": (.11, .9), "Õ": (.08, .7), "O": (0, 1), "U": (0, 1), "Ö": (.01, 1), "Ü": (.01, 1),
                   "S": (.15, 1), "Š": (.10, 1), "F": (0, 1.4), "T": (.10, .6), "N": (.07, .5), "L": (.08, .5), "K": (.06, .25), "R": (.08, .4),
                   "M": (0, .6), "_": (0, .6), "~": (.03, .6)}, .034, .034, 13),
    "upper_lip": ({"A": (.09, .7), "Ä": (.11, .8), "E": (.10, .9), "I": (.09, .9), "Õ": (.06, .7), "O": (.02, 1), "U": (0, 1), "Ö": (.03, 1), "Ü": (.02, 1),
                   "S": (.10, 1), "Š": (.08, 1), "F": (.13, 1.4), "T": (.05, .5), "N": (.04, .5), "L": (.05, .5), "K": (.04, .25), "R": (.05, .4),
                   "M": (0, .6), "_": (0, .6)}, .034, .034, 13),
    "bite": ({"F": (.42, 1.6)}, .040, .036, 12),                      # F and V: the lower lip goes up to the upper teeth
    "tongue_tip": ({**{v: (0, .9) for v in VOWELS}, "T": (1, 1), "N": (1, 1), "L": (1, 1), "R": (1, 1.2), "S": (.22, 1), "Š": (.12, 1), "K": (0, .6),
                    "F": (0, .4), "M": (.1, .3), "_": (0, .7)}, .026, .018, 8),
}


# ---- timed letters --------------------------------------------------------------

LETTERS = {**dict(zip("aäeijyoõöuühkgcqxrlntdszšžfvwmbp", "AÄEIIÜOÕÖUÜHKKKKKRLNTTSSŠŠFFFMMM")),
           "á": "A", "à": "A", "â": "A", "ã": "A", "å": "O", "ą": "O", "é": "E", "è": "E", "ê": "E", "ë": "E", "ę": "E", "í": "I", "ì": "I", "î": "I", "ï": "I",
           "ó": "O", "ò": "O", "ô": "O", "ø": "Ö", "œ": "Ö", "æ": "Ä", "ú": "U", "ù": "U", "û": "U", "ů": "U", "ű": "Ü", "ő": "Ö", "ñ": "N", "ń": "N", "ç": "S",
           "ł": "L", "ř": "R", "č": "Š", "ś": "Š", "ć": "Š", "ß": "S", "þ": "T", "ð": "T"}
SOUNDS = [k for k in GOALS["jaw"][0] if k not in "_~"]                         # every sound the mouth knows; P and B look like M, G like K, D like T, V like F
# spelling that is not one letter, one sound: longest match first. English is only roughly right, which is enough for lips at normal size.
ENGLISH = {"tion": "ŠN", "ough": "O", "augh": "O", "eigh": "EI", "igh": "AI", "tch": "Š", "sch": "ŠK", "sh": "Š", "ch": "Š", "ph": "F", "th": "T", "wh": "U",
           "qu": "KU", "ck": "K", "ng": "NK", "gh": "", "kn": "N", "wr": "R", "ee": "I", "ea": "I", "oo": "U", "ou": "AU", "ow": "OU", "oa": "OU", "oi": "OI",
           "oy": "OI", "ai": "EI", "ay": "EI", "au": "O", "aw": "O", "ew": "U", "ey": "I", "w": "U", "j": "Š", "y": "I", "u": "A"}


def sound(p):
    """One sound as a file names it. Other letters (G, D, P, small ones) go to the sound that looks the same on the lips."""
    q = str(p).strip()
    if q.upper() in SOUNDS or q in ("_", "~"):
        return q.upper()
    if len(q) == 1 and q.lower() in LETTERS and len(LETTERS[q.lower()]) == 1:
        return LETTERS[q.lower()]
    raise SystemExit(f"unknown sound '{p}'. Use one letter for each sound: {' '.join(SOUNDS)}")


def _letters(data):
    """[(start, end, letter)] in seconds, from any of the usual timing files."""
    if "chars" in data:                                                      # ElevenLabs over WebSocket
        d = data.get("char_durations_ms") or []
        s = [x / 1000 for x in data["char_start_times_ms"]]
        e = [a + b / 1000 for a, b in zip(s, d)] if d else s[1:] + [s[-1] + .1]
        return list(zip(s, e, data["chars"]))
    if "alignment" in data and data["alignment"]:                            # ElevenLabs with-timestamps answer
        return _letters(data["alignment"])
    if "characters" in data:
        return list(zip(data["character_start_times_seconds"], data["character_end_times_seconds"], data["characters"]))
    words = data.get("words") or [w for seg in data.get("segments", []) for w in seg.get("words", [])]
    if words:                                                                # Whisper and other word timings: share the word among its letters
        out = []
        for w in words:
            t = str(w.get("word", w.get("text", ""))).strip()
            s, e = float(w["start"]), float(w["end"])
            cost = [1.6 if LETTERS.get(c.lower(), "") in tuple(VOWELS) else .9 if c.isalpha() else 0 for c in t]
            k = (e - s) / max(sum(cost), .1)
            for c, q in zip(t, cost):
                out.append((s, s + q * k, c))
                s += q * k
            out.append((e, e, " "))
        return out
    raise ValueError("no letter or word times found. Expected chars, characters, words, segments or sounds")


def sounds_from(data, language="phonetic"):
    """[[start, end, sound]] with double letters joined. `sounds` in the file is used as it is."""
    if "sounds" in data:
        return [[float(s), float(e), sound(p)] for s, e, p in data["sounds"]]
    L = _letters(data)
    out = []

    def put(s, e, p):
        if e <= s:
            return
        e = s + min(e - s, .30 if p in VOWELS else .14)
        if out and out[-1][2] == p and s - out[-1][1] < .05:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e, p])
    i = 0
    while i < len(L):
        n, snd = 1, None
        if language == "en":
            rest = "".join(x[2] for x in L[i:i + 4]).lower()
            for k in (4, 3, 2, 1):
                if len(rest) >= k and rest[:k] in ENGLISH:
                    n, snd = k, ENGLISH[rest[:k]]
                    break
            word_end = i + 1 >= len(L) or not L[i + 1][2].isalpha()
            before = "".join(x[2] for x in L[max(0, i - 2):i]).lower()
            if L[i][2].lower() == "e" and word_end and len(before) == 2 and before.isalpha():
                snd = ""                                                     # silent e
        if snd is None:
            snd = LETTERS.get(L[i][2].lower(), "")
        s, e = L[i][0], max(L[i + n - 1][1], L[i][0])
        for q, p in enumerate(snd):
            put(s + (e - s) * q / len(snd), s + (e - s) * (q + 1) / len(snd), p)
        i += n
    return out


def read_sounds(path, language="phonetic"):
    with open(path, encoding="utf-8-sig") as fh:
        if path.lower().endswith(".json"):
            return sounds_from(json.load(fh), language)
        out = []                                                             # text file: start_ms length_ms sound
        for ln in fh:
            if ln.strip() and ln[0] != "#":
                a, b, p = ln.split()
                out.append([int(a) / 1000, (int(a) + int(b)) / 1000, sound(p)])
        return out


def loudness(path, t, at=0.0):
    """0 … 1.15 at the times t, for a voice file that starts at `at`. Also returns the length of the file."""
    import wave
    with wave.open(path) as w:
        n, sr, ch, wd = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    if wd != 2:
        raise ValueError(f"{path}: use a 16-bit PCM wav (ffmpeg -i in.mp3 -c:a pcm_s16le out.wav)")
    a = np.frombuffer(raw, "<i2").reshape(-1, ch).mean(1) / 32768
    c = np.concatenate([[0], np.cumsum(a * a)])
    i0, i1 = (np.clip(((t - at + d) * sr).astype(int), 0, len(a)) for d in (-.02, .02))
    rms = np.sqrt((c[i1] - c[i0]) / (.04 * sr))
    top = np.percentile(rms[rms > 1e-4], 92) if (rms > 1e-4).any() else 1
    return np.clip(rms / top, 0, 1.15), len(a) / sr


# ---- small helpers ----------------------------------------------------------------

def smooth(x, ms):
    s = ms * HZ / 1000
    k = np.arange(-int(4 * s) - 1, int(4 * s) + 2)
    g = np.exp(-.5 * (k / s) ** 2)
    return np.convolve(np.pad(x, len(k) // 2, mode="edge"), g / g.sum(), "valid")


def sstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# ---- mouth ----------------------------------------------------------------------------

def mouth(sounds, t, loud):
    """Curves for GOALS, plus `seal` (1 = the lips are pressed shut for M, B, P)."""
    out = {k: np.zeros(len(t)) for k in GOALS}
    seal = np.zeros(len(t))
    if not sounds:
        return {**out, "seal": seal}
    q = [(-9.0, sounds[0][0] - .13, "_")]
    for a, b in zip(sounds, sounds[1:] + [[1e6, 1e6, "_"]]):
        q.append(tuple(a))
        gap = b[0] - a[1]
        if gap > .10:
            q.append((a[1] + .05, max(a[1] + .06, b[0] - .09), "~" if gap < .7 else "_"))
    for k, (goals, r0, r1, ms) in GOALS.items():
        num, den = np.zeros(len(t)), np.full(len(t), 1e-6)
        for s, e, p in q:
            g, w = goals.get(p) or goals.get("_" if p == "~" else p) or (0, .10)
            i = (t > s - .45) & (t < e + .45)
            d = np.maximum(np.maximum((s - t[i]) / r0, (t[i] - e) / r1), 0)
            w = w * np.exp(-d ** 1.5)
            num[i] += w * g
            den[i] += w
        out[k] = smooth(num / den, ms)
    amp = np.clip(.86 + .17 * smooth(loud, 60), .86, 1.04)                    # louder = a little more open, never much
    J = out["jaw"]
    J = np.where(J > .09, .09 + (J - .09) * amp, J)
    out["jaw"] = np.interp(t + .008, t, J)                                    # lips lead the sound slightly, the jaw less
    for k in ("pucker", "funnel"):
        out[k] = np.interp(t + .012, t, out[k])
    for i, (s, e, p) in enumerate(sounds):
        if p != "M":
            continue
        first = i == 0 or s - sounds[i - 1][1] > .10                         # before a phrase the lips are already together
        a, r = (.17, .060) if first else (.047, .066)
        seal = np.maximum(seal, sstep(np.minimum((t - s + a) / r, (e + .018 - t) / .036)))
    out["seal"] = seal
    return out


# ---- eyes, head, breath -----------------------------------------------------------------

LOOK = {   # state: seconds between looks away, their length, how far to the side in degrees, share of looks at the viewer's mouth
    "idle": (4.5, 9, .6, 1.4, 4, 8, .12), "talk": (3, 6.5, .4, .9, 3.5, 6.5, .10)}


def gaze(t, talking, calm, rng):
    """Degrees past the lens (x to the character's left, y up), the part the head follows, and the times of jumps that deserve a blink.

    Living eyes never rest on one point: they jump between the viewer's two eyes and mouth, tremble inside every stop, and now
    and then leave the viewer for a moment."""
    u = rng.uniform
    x = np.zeros((2, len(t)))
    head = np.zeros((2, len(t)))
    a = np.array([-1.5, .5])
    x[:] = a[:, None]
    now, away, eye, side, blinks = .3, False, -1, 1, []
    leave = u(1.2, 3.5)
    away_time = 0.0
    while now < t[-1]:
        i = min(int(now * HZ), len(t) - 1)
        L = LOOK["talk" if talking[i] else "idle"]
        if not away and now > leave and not calm[i]:
            side = -side if u() < .6 else side
            b, hold, away = np.array([side * u(L[4], L[5]), u(-3, 1.6)]), u(L[2], L[3]), True
            leave = now + u(L[0], L[1])
        else:
            away = False
            if u() < L[6]:
                b = np.array([u(-.5, .5), u(-2.9, -2.1)])
            else:
                eye = -eye if u() < .78 else eye
                b = np.array([eye * u(1.35, 2.0), u(.1, .9)])
            hold = u(.35, .75) + (u(.3, .9) if u() < .3 else 0)
        far = float(np.hypot(*(b - a)))
        k = .021 + .0022 * far                                               # a jump lasts 21 ms + 2.2 ms per degree, as in people
        w = np.clip((t - now) / k, 0, 1)
        w = w ** 3 * (10 + w * (6 * w - 15))
        m = t >= now
        x[:, m] = (a[:, None] + (b - a)[:, None] * w)[:, m]
        f = .32 * (1 if np.hypot(*b) > 3.2 else .35)
        head[:, m] = np.array([[b[0] * f], [b[1] * f * .65]])
        if far > 4 and u() < .55:
            blinks.append(now)
        if away:
            away_time += hold
        a, now = b, now + hold
    x[0] += .10 * np.sin(4.1 * t) + .07 * np.sin(9.7 * t + 1)
    x[1] += .08 * np.sin(3.3 * t + 2) + .05 * np.sin(8.3 * t)
    return x, np.stack([smooth(smooth(h, 60), 150) for h in head]), blinks


def blink_curve(t, sounds, extra, rng):
    """0 … 1. Blinks fall into pauses and long looks, last 160–280 ms and close faster than they open."""
    u = rng.uniform
    times = list(extra)
    for a, b in zip(sounds, sounds[1:]):
        if b[0] - a[1] > .22:
            times.append(a[1] + .02)
    if sounds:
        times.append(sounds[-1][1] + .10)
    now = u(.6, 1.8)
    while now < t[-1]:
        times.append(now)
        now += u(2.2, 5.1)
    out, last = np.zeros(len(t)), -9
    for s in sorted(times):
        if s - last < 1.7 or s > t[-1] - .3:
            continue
        c, h, o, k = u(.075, .10), u(.02, .05), u(.15, .22), u(.95, 1)
        out = np.maximum(out, k * sstep(np.minimum((t - s) / c, (s + c + h + o - t) / o)))
        last = s
    on = np.diff(np.concatenate([[0], (out > .12).astype(int), [0]]))         # length as a viewer sees it
    return out, ((np.where(on < 0)[0] - np.where(on > 0)[0]) / HZ).tolist()


def curve(points, t, soft):
    """'0:0.1, 3:0.4' -> a value for every t with soft transitions."""
    p = sorted((float(a), float(b)) for a, b in (q.split(":") for q in points.split(","))) if isinstance(points, str) else points
    v = np.zeros(len(t))
    for a, b in p:
        v[t >= a] = b
    v[t < p[0][0]] = p[0][1]
    return smooth(v, soft * 1000)


def perform(sounds, loud, t, seed=1, smile="0:0.12", energy=1.0):
    """All curves for one take. Angles in degrees, everything else 0 … 1."""
    rng = np.random.default_rng(seed)
    C = mouth(sounds, t, loud)
    talking = np.zeros(len(t), bool)
    for s, e, _ in sounds:
        talking |= (t > s - .25) & (t < e + .25)
    talk = smooth(talking.astype(float), 90)
    sm = curve(smile, t, .42)                                                # a smile takes about a second to arrive
    g, follow, jumps = gaze(t, talking, sm > .3, rng)
    C["blink"], C["blink_spans"] = blink_curve(t, sounds, jumps, rng)
    soft_loud = smooth(loud, 50)
    beat = np.clip((soft_loud - smooth(loud, 220)) * 2.6, 0, 1) * talk       # stressed syllables
    nod, last = np.zeros(len(t)), -9
    for i in range(1, len(t) - 1):
        if beat[i] > .28 and beat[i] >= beat[i - 1] and beat[i] > beat[i + 1] and t[i] - last > .75:
            last = t[i] + rng.uniform(0, .9)
            k, c = rng.uniform(1.0, 1.9), t[i] + .06
            nod += k * np.exp(-.5 * ((t - c) / .13) ** 2) - .4 * k * np.exp(-.5 * ((t - c - .32) / .16) ** 2)
    ph = rng.uniform(0, 6.28, 9)
    si = lambda f, i: np.sin(2 * np.pi * f * t + ph[i])  # noqa: E731
    e = energy
    C["yaw"] = e * (.8 * si(.11, 0) + .45 * si(.23, 1) + .25 * si(.41, 2) + follow[0])
    C["nod_down"] = e * (.5 * si(.13, 3) + .3 * si(.29, 4) - follow[1] + nod + .5 * talk * si(.9, 5) * soft_loud)
    C["roll"] = e * (.6 * si(.09, 6) + .3 * si(.21, 7)) + 1.2 * sm
    C["breath"] = .5 - .5 * np.cos(2 * np.pi * t / 3.9 + ph[8])
    C["gaze_x"], C["gaze_y"] = g
    C["smile"] = sm * (1 - .95 * np.clip(C["pucker"] / .45, 0, 1))           # a rounded mouth can't smile at the same time
    C["cheeks"] = .72 * sm
    C["brows"] = .10 * beat * e + .10 * sm
    quiet = 1 - talk
    C["lip_play"] = quiet * .05 * np.clip(si(.19, 0) + .5 * si(.37, 3), 0, None)     # a silent mouth is not frozen either
    C["talk"] = talk
    return C


def frames(C, t, fps, n):
    """Curves at the video frames 1 … n. Quick closings are caught by looking at the whole frame time."""
    at = np.arange(n) / fps
    out = {k: np.interp(at, t, v) for k, v in C.items() if isinstance(v, np.ndarray)}
    half = .5 / fps
    s = C["seal"]
    for i, x in enumerate(at):                                              # a closing may fall between two frames: move it onto one
        w = s[(t >= x - half) & (t <= x + half)]
        if len(w) and w.max() > .97:
            out["seal"][i] = w.max()
    return out


# ---- curves -> channels of a character. assets/live/channels.js holds the same formulas for the web page ---------------------

def look_angles(to, yaw, nod_down, roll):
    """Degrees the eyes must turn inside the head to meet the lens. `to`: direction from the eyes to the lens (x left, -y front, z up)."""
    a, b, c = math.radians(nod_down), math.radians(roll), math.radians(yaw)
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    R = np.array([[cc * cb, cc * sb * sa - sc * ca, cc * sb * ca + sc * sa], [sc * cb, sc * sb * sa + cc * ca, sc * sb * ca - cc * sa], [-sb, cb * sa, cb * ca]])
    x, y, z = R.T @ np.asarray(to, float)
    return math.degrees(math.atan2(x, -y)), math.degrees(math.atan2(z, math.hypot(x, y)))


def sliders(c, ax, ay, k_jaw):
    """For characters with the sliders of face_rig.py. ax, ay: eye angles from look_angles plus gaze."""
    tan = lambda d, full: np.tan(np.radians(d)) / math.tan(math.radians(full))  # noqa: E731
    seal, jaw = c["seal"], np.clip(c["jaw"] - .3 * c["together"], 0, 1)
    K = {"jaw_open": jaw * k_jaw * (1 - seal) * (1 - np.clip(1.6 * c["bite"], 0, .75)), "purse": .8 * c["pucker"] * (1 - .55 * seal), "lips_funnel": .35 * c["funnel"] * (1 - seal),
         "lips_stretch": c["stretch"], "smile": .5 * c["corners"] + c["smile"], "lips_part": .8 * (c["lower_lip"] + c["upper_lip"]) * (1 - seal),
         "lip_up": .4 * c["bite"], "lips_press": .35 * seal + c["lip_play"], "tongue_up": c["tongue_tip"], "blink": c["blink"],
         "squint": .35 * c["cheeks"], "brow_lift": c["brows"], "gaze_x": tan(ax, 32), "gaze_y": tan(ay, 24) * (1 - .9 * c["blink"] * (ay < 0)),
         "head_turn": c["yaw"] / 55, "head_nod": -c["nod_down"] / 28, "head_tilt": c["roll"] / 24}
    return {k: np.clip(v, -1 if k.startswith(("gaze", "head")) else 0, 1) for k, v in K.items()}


def arkit(c, ax, ay, k_jaw):
    """For heads with ARKit shape keys, names in lower case. The head itself is turned by the caller."""
    seal, jaw = c["seal"], np.clip(c["jaw"] - .3 * c["together"], 0, 1)
    wide = sstep((jaw - .13) / .16) * (1 - np.clip(c["pucker"] / .3, 0, 1))
    K = {"jawopen": jaw * k_jaw, "mouthpucker": c["pucker"], "mouthfunnel": c["funnel"], "mouthclose": c["together"] * (1 - seal),
         "mouthrollupper": .12 * wide + .18 * seal, "mouthrolllower": .08 * wide + .22 * seal + c["bite"], "mouthshruglower": .12 * seal, "browinnerup": c["brows"]}
    for s, o in (("left", 1), ("right", -1)):
        K.update({"mouthstretch" + s: c["stretch"], "mouthsmile" + s: (c["corners"] + c["smile"]) * (1.05 if o > 0 else .95), "mouthlowerdown" + s: c["lower_lip"],
                  "mouthupperup" + s: c["upper_lip"], "mouthpress" + s: c["lip_play"], "cheeksquint" + s: c["cheeks"], "eyesquint" + s: .5 * c["cheeks"],
                  "eyeblink" + s: c["blink"], "browouterup" + s: c["brows"], "eyelookout" + s: np.clip(o * ax / 30, 0, 1), "eyelookin" + s: np.clip(-o * ax / 30, 0, 1),
                  "eyelookup" + s: np.clip(ay / 25, 0, 1), "eyelookdown" + s: np.clip(-ay / 25, 0, 1) * (1 - .9 * c["blink"])})
    return {k: np.clip(v, 0, 1) for k, v in K.items()}


def close_lips(K, seal, gaps):
    """ARKit M, B, P: add up how far apart all other shapes leave the lips and let mouthClose take exactly that away. gaps: {shape: mm per pair of lip points at 1}"""
    apart = sum(np.multiply.outer(K[k], np.asarray(gaps[k])) for k in K if k != "mouthclose" and k in gaps).max(-1)
    need = np.clip((apart + .45) / max(-float(np.mean(gaps["mouthclose"])), .1), 0, 2)
    return K["mouthclose"] * (1 - seal) + seal * need


# ---- checks ---------------------------------------------------------------------------------

def report(C, t, sounds, loud, gap_mm=None, fps=25):
    """Lines (state, text). gap_mm: the measured distance between the lips at every video frame, 0 = as at rest."""
    out = []
    say = lambda ok, s, warn=True: out.append(("ok" if ok else "WARN" if warn else "FAIL", s))  # noqa: E731
    ms = [round(1000 * x) for x in C["blink_spans"]]
    n = len(ms) / (t[-1] / 60)
    lo, hi = (14, 32) if t[-1] > 20 else (6, 40)                              # a short take has too few blinks for a rate
    say(lo <= n <= hi, f"{len(ms)} blinks, {n:.0f} per minute, {min(ms, default=0)}–{max(ms, default=0)} ms")
    at_viewer = float((np.hypot(C["gaze_x"], C["gaze_y"]) < 3.6).mean())
    say((.80 if t[-1] > 20 else .7) <= at_viewer <= .98, f"eyes on the viewer {at_viewer:.0%} of the time")
    H = np.stack([C["yaw"], C["nod_down"], C["roll"]])
    speed = np.abs(np.diff(H, axis=1)).max() * HZ
    still = [np.ptp(H[:, i:i + HZ], axis=1).max() < .12 for i in range(0, H.shape[1] - HZ, HZ // 4)]
    say(speed < 40 and not any(still), f"head at most {speed:.0f} degrees per second, frozen {sum(still) / 4:.1f} s")
    if gap_mm is not None and sounds:
        f = np.arange(len(gap_mm)) / fps
        bad, worst = 0, 0
        closes = [(s, e) for s, e, p in sounds if p == "M"]
        for s, e in closes:
            i = (f >= s - .06) & (f <= e + .03)
            g = gap_mm[i].min() if i.any() else 9
            worst = max(worst, g)
            bad += g > .4
        say(not bad, f"M, B, P: lips meet {len(closes) - bad} times of {len(closes)}, largest gap that should be closed {worst:.1f} mm", False)
        opens = [gap_mm[(f >= s - .02) & (f <= e + .04)].max() for s, e, p in sounds if p in "AÄ" and e - s > .05 and ((f >= s - .02) & (f <= e + .04)).any()]
        if opens:
            say(np.median(opens) > 4, f"A opens {min(opens):.0f}–{max(opens):.0f} mm")
        if loud.max() > 0:
            tt = np.arange(sounds[0][0] - .2, sounds[-1][1] + .2, 1 / HZ)
            g, l_ = np.interp(tt, f, gap_mm), np.interp(tt, t, smooth(loud, 30))
            r, k = max((float(np.corrcoef(g[max(0, k):len(g) + min(0, k)], l_[max(0, -k):len(l_) - max(0, k)])[0, 1]), k) for k in range(-40, 41))
            lag = 1000 * k / HZ
            say(-90 <= lag <= 45, f"mouth and voice match best at {lag:+.0f} ms (minus = the mouth leads), correlation {r:.2f}")
        v = np.abs(np.diff(gap_mm)).max() * fps
        say(5 < v < 320, f"fastest lip movement {v:.0f} mm per second" + (": the mouth does not move at all" if v <= 5 else ""), v > 5)
    return out


if __name__ == "__main__":                                                    # python perform_core.py > ../assets/live/goals.js   after changing GOALS, LETTERS or ENGLISH
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["test"]:                                              # python perform_core.py test > reference.json, then deno run --allow-read assets/live/test.js reference.json
        text = "Hello, I make these photos quickly. Maybe a bumblebee moves by."
        d = {"chars": list(text), "start_ms": [70 * i for i in range(len(text))], "length_ms": [70] * len(text), "at": .5, "language": "en"}
        S = [[a + .5, b + .5, p] for a, b, p in sounds_from({"chars": d["chars"], "char_start_times_ms": d["start_ms"], "char_durations_ms": d["length_ms"]}, "en")]
        t = np.arange(0, S[-1][1] + 1, 1 / HZ)
        L = np.full(len(t), .7)
        C, to = perform(S, L, t), np.array([0, -1500, -20]) / math.hypot(1500, 20)
        i = np.arange(0, len(t), 7)
        c = {k: v[i] for k, v in C.items() if isinstance(v, np.ndarray)}
        A = np.array([look_angles(to, *q) for q in zip(c["yaw"], c["nod_down"], c["roll"])])
        gaps = {"jawopen": [30, 28], "mouthclose": [-20, -19], "mouthpucker": [2, 3], "mouthrolllower": [-1, -2]}
        ark = arkit(c, A[:, 0], A[:, 1], .8)
        ark["mouthclose"] = close_lips(ark, c["seal"], gaps)
        flat = lambda o: {k: [float(x) for x in v] for k, v in o.items()}  # noqa: E731
        print(json.dumps({**d, "sounds": S, "t": t[i].tolist(), "loud": L[i].tolist(), "to": to.tolist(), "gaps": gaps, "mouth": flat({k: c[k] for k in [*GOALS, "seal"]}), "curves": flat(c),
                          "sliders": flat(sliders(c, A[:, 0], A[:, 1], 1.26)), "arkit": flat(ark)}, ensure_ascii=False))
        sys.exit()
    J = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    print("// Written by scripts/perform_core.py, so that the live page speaks by the same rules as the video. Don't edit by hand.")
    print(f"export const GOALS={J(GOALS)};\nexport const LETTERS={J(LETTERS)};\nexport const ENGLISH={J(ENGLISH)};\nexport const VOWELS={J(VOWELS)};")
