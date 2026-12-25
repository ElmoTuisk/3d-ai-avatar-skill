---
name: 3d-ai-avatar
description: Create photoreal 3D AI avatars from start to finish - a rigged human in Blender (from a description, photos, a scan, MetaHuman, Character Creator or Daz), lip-synced speech, living gaze and smile, finished video, and a live web page where the avatar talks with people through an ElevenLabs voice agent. Contains a blind-test confirmation loop that proves whether a new version is really better, and a concrete finish line to measure against. Use this whenever someone wants a realistic person, digital human, digital double, AI presenter, talking head, virtual host, voice agent with a face, avatar, portrait or facial animation in Blender or on a web page, wants lip sync, wants skin, eyes, hair or a smile to stop looking waxy, dead, tired or uncanny, or asks how to judge whether a render looks human, even if they never say "avatar" or "photoreal".
---

# 3D AI avatar: from an idea to a face that talks with you

## 1. The finish line

The work is done when the avatar looks and behaves like **Teele on her page**. Look at `assets/target/teele-rest.jpg`, `teele-talking.jpg` and `teele-details.jpg` now, before anything else.
They were taken from the live page in a browser, not from a render. The new avatar is another person, but it should be as real, as alive and as quick:

- a face that holds up next to her pictures: uneven living skin, single hairs, light in the eyes,
- eyes that look at the viewer and are never still, lids with skin on them, a mild smile,
- lips that close on every M, B and P and move within 40 ms of the voice,
- live in the browser at 60 pictures a second or more, answering in about a second, stopping when you interrupt.

`references/target.md` turns this into a checklist with numbers and how to measure each. Work in rounds until every line is met or you can say exactly which one is not and why. If the user wants less (only a portrait, only a video),
take the lines that apply. The usual mistake is to stop at the first pleasant render, because it is better than the previous one. Compare with the finish line, not with yesterday.

```
 person ──> skin, eyes, hair ──> rig ──> speech and behaviour ──> video
   │              │               │               │        └────> live page with voice agent
   └──────────────┴── confirmation loop after every change ───────┘
```

## 2. Choose the route

| Starting point | Route | Read |
|---|---|---|
| A description ("a friendly presenter, about 35") | **Parametric**: spec file + `make.py` | this file |
| Pictures of a face, a FaceBuilder head, a phone scan, an image-to-3D mesh | **Scan fit**: `scan_views.py`, landmarks, `make.py --views` | `references/face-from-photo.md`, then `matching-photos.md` |
| MetaHuman (Unreal) | export DNA + grooms, finish in Blender | `references/metahuman.md` |
| Character Creator 4/5 | Reallusion's Blender pipeline, then fixes | `references/character-creator.md` |
| Daz / Genesis | Diffeomorphic import, rebuild the skin | `references/daz.md` |
| Any head with ARKit shapes | straight to speech and live page | `references/speech-and-behaviour.md`, `live-avatar.md` |
| Any other textured character | `skin.py --object … --material …`, `hair_cards.py`, `audit.py` | `references/skin-and-eyes.md` |

Default to the parametric or scan route: free, scriptable, no accounts, and you can iterate by yourself. The parametric route gives a convincing person in about a minute. Teele's own level of skin and hair
needs pictures of the (invented) person as reference: say so early if the user expects exactly that, and offer that route. Other routes need commercial apps with a sign-in; the user does those steps while you guide them.
`references/sources.md` says what was tested and what is only known from videos.

**Real people.** Likeness and voice need consent. Before building a recognisable private person or cloning a voice, check that the user is that person or has their permission. Don't build one for deception or for sexual content. For "someone who
looks like X", offer an original person with a few shared traits. A public page should say that it is an AI.

## 3. Setup, once per computer

Blender 5.2 LTS (tested; 5.3 works for speech and export), a GPU that Cycles supports, about 2 GB of disk, Python with `numpy` and `opencv-python`, `ffmpeg` for videos,
[Deno](https://deno.com) for the live page, and two free asset downloads. Check first, it may all be there:

```
blender -b --python scripts/setup_mpfb.py
```

It lists every skin, eyebrow, hair and clothing asset, or says what is missing. If something is missing, ask
the user before downloading:

1. **MPFB** ("MakeHuman for Blender", GPL-3.0, about 46 MB) from extensions.blender.org. In Blender:
   Preferences > Get Extensions > search MPFB. From a downloaded zip:
   `blender -b --command extension install-file --repo user_default --enable mpfb.zip`
2. **MakeHuman system assets** (CC0, about 280 MB, `makehuman_system_assets_cc0.zip`, linked from MPFB's asset
   pack page). Unpack with `blender -b --python scripts/setup_mpfb.py -- --pack makehuman_system_assets_cc0.zip`

`blender` means the full path to the program when it isn't on the PATH, for example
`"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"`. `make.py` finds it by itself.

## 4. Build the person

Copy `assets/example_presenter.json` or `example_guide.json` (a woman and a man made for talking), `example_man.json` or `example_woman.json` into the user's project, change it, then:

```
python scripts/make.py person.json out --demo
```

About a minute on a laptop GPU. You get `out/<name>.blend` with camera and studio lights in it, `out/sheet.png` and
`out/audit.json`. **Open
`sheet.png` and look at it** before you say anything about quality.

After a change, rerun only what it affects: `--from skin`, `--from groom`, `--from face`, `--from render`. Give every version its own folder, so that you can go back and compare:
`python scripts/make.py person_v02.json v02 --demo --from groom --reuse v01` starts from the stage files of v01 and leaves v01 as it is.

### The spec

```jsonc
{
 "name": "Mira", "seed": 3,                     // seed drives asymmetry and hair scatter
 "body": {"gender": 0.0,                        // 0 female … 1 male
          "age": 0.6,                           // 0.5 = 25 years, 0.75 = about 57, 1.0 = 90
          "muscle": 0.5, "weight": 0.5, "height": 0.5, "proportions": 0.6,
          "race": {"caucasian": 0.6, "african": 0.0, "asian": 0.4}},   // blends the face and body shape
 "targets": {"nose-hump-incr": 0.3},            // face details, 0…1, list in references/spec.md
 "asymmetry": 0.3,                              // never 0: a mirrored face is an instant giveaway
 "skin": "middleage_caucasian_female",          // young_ / middleage_ / old_ + ethnicity + gender
 "eye_color": "green",                          // brown brownlight green blue bluegreen lightblue grey
 "eyebrows": "eyebrow003",
 "clothes": ["female_elegantsuit01", "shoes04"],  // left out: a plain suit and shoes
 "rig": "rigify.human",                         // or game_engine, mixamo, default …
 "skin_look": {"redness": 0.5, "freckles": 0.4},
 "groom": {"color": "auburn",
           "beard": null,                       // {"length_mm": 0.9} stubble, {"length_mm": 18} beard
           "scalp": {"top_mm": 180, "side_mm": 160, "part": "left"}}   // null = shaved. Curls, afro, grey: see references/spec.md
}
```

`references/spec.md` has every key with its range, the useful face targets, and recipes for age, build and
hairstyles. Unknown keys stop the script with the list of valid ones.

### Look, then correct

Judge in this order. Each stage hides the faults of the next one, so a wrong order makes you fix the wrong thing.

1. **clay**: grey material, one hard side light. Is it this person? Is anything symmetrical, balloon-like, or
   dented? Fix `body` and `targets`.
2. **neutral**: white light only. Is the skin colour believable, uneven, redder at nose, cheeks and ears?
   Fix `skin`, `skin_look`.
3. **studio**: key, fill, rim. Do highlights break up into pores? Are the eyes wet with a catchlight?
4. **rim**: strong backlight. The ear rim should glow red. If not, scattering is off.

```
blender -b out/Mira.blend --python scripts/render_stages.py -- checks --stages clay,neutral,studio,rim --shots three_quarter,eyes
```

For someone who will talk, judge the face in `--stages avatar`: the light of the live page, closer to the lens. In `studio` light the eyes lie in shadow. `--pose smile=0.3,blink=1` sets sliders for a picture.

Shots: `face three_quarter profile eyes mouth ear body`. Always look at `eyes` at close range: that is where
viewers look first. Then run through `references/realism-checklist.md`, which maps "looks waxy", "looks like a
wig", "looks dead" and so on to the setting that fixes it. From the second version on, decide with the confirmation loop (section 5).

### Judge the rig too

A neutral portrait proves nothing about the rig. `make.py --demo` keys a ten second acting test, and `audit.py`
puts the face in an extreme pose and measures that all hair stays on the skin. Also look at one expressive frame:

```
blender -b out/Mira.blend --python scripts/render_stages.py -- checks --shots three_quarter,eyes --frame 85
```

## 5. The confirmation loop

After hours with one face nobody sees it properly any more. So don't decide by looking: test. This matters more than any single setting here.

1. Render the same five views of every version: `blender -b v02/Mira.blend --python scripts/render_stages.py -- renders/v02 --loop` (front, turned, eyes closed, mouth open, second light; always the same cameras, samples and size).
2. `python scripts/compare.py measure loop.json v02`: where is it off? (needs photos)
3. `python scripts/compare.py pairs loop.json v01 v02`: blind A/B sheets. Give them to **two fresh agents**, each only its own folder. They must not know which is new, what changed, or what the user said.
4. `python scripts/compare.py decode loop.json <test> "<answers 1>" "<answers 2>"`: only pairs on which both agree count. Say numbers only from this output.
5. Keep the new version only if it wins clearly. Every few rounds run `compare.py goal loop.json v05`, the avatar against the finish line, and work next on the part that loses most.

Start with `compare.py init loop.json`, in the folder that holds `renders/`. How to set it up, how to read results and the traps: `references/confirmation-loop.md`. The user's eye outranks the judges: turn every remark ("she looks tired") into something you can measure, fix that, freeze what they approved.

## 6. Speech and behaviour

```
blender -b out/Mira.blend --python scripts/perform.py -- out/Mira_talks.blend --speech speech.json --wav speech.wav --language en
```

Takes letter times from ElevenLabs, Whisper or a text file and keys mouth, tongue, gaze, blinks, brows, head and breath. It works on this skill's rig and on heads with ARKit shapes, and prints a report: do lips meet on M/B/P, is the mouth on time, are the eyes on the viewer.
Every line should be `ok`. `--language phonetic` for languages written as they sound (Estonian, Finnish, Italian, Spanish). Smile over time: `--smile "0:0.12,6:0.35"`. The rules and their reasons: `references/speech-and-behaviour.md`.

By hand: 27 sliders are custom properties on the rig object (smile, frown, jaw_open, blink, gaze_x, brow_lift, head_turn …): `rig["smile"] = 0.8; rig.keyframe_insert('["smile"]', frame=24)`. They also drive live forehead, frown and crow's-feet wrinkles.
Body: the Rigify control rig `RIG-<name>`. Expressions, and using a performance as motion reference for AI video models: `references/face-animation.md`.

## 7. Video

```
blender -b out/Mira_talks.blend --python scripts/playblast.py -- clay
blender -b out/Mira_talks.blend --python scripts/playblast.py -- frames --style full --frames --size 1080
python scripts/finish_video.py frames Mira.mp4 --wav speech.wav --at 0.8
```

Judge the acting on the quick clay film first (it has sound). Show the user some stills, then start the long render in the background. `finish_video.py` steadies the shimmer, adds motion blur and a camera finish. What costs time and what doesn't: `references/video-rendering.md`.

## 8. The live page

```
blender -b out/Mira.blend --python scripts/export_live.py -- live_work
python scripts/pack_live.py live_work my-page/avatar        (my-page is a copy of assets/live)
cd my-page && deno run --allow-net --allow-read=. server.js
```

`http://localhost:8790/check.html` compares the page with the Cycles render in three poses: do that before you show it. `http://localhost:8790` is the page: a practice agent answers without an account, and *Connect ElevenLabs* takes the user's agent ID and key, typed by them.
The key stays in the memory of the local server. Real calls cost credits, so ask before each test call. Read `references/live-avatar.md` first.

## 9. Scripts

All print `PH: …` lines, stop with `PH_ERROR: …` when something is wrong, and write to a new file, never over their input unless you give the same name.

| Script | Does |
|---|---|
| `make.py` | the whole character, plain Python |
| `setup_mpfb.py` | checks MPFB, unpacks assets, lists choices |
| `build_human.py` | body, face targets, rig, clothes, teeth |
| `scan_views.py`, `fit_head_to_scan.py`, `photo_texture.py`, `finish_rig.py` | face from a scan or photo-made mesh |
| `skin.py` | skin, wet eyes, lids. Also for imported characters |
| `groom.py` | strand brows, lashes, fuzz, beard, scalp. `--only scalp` redoes one layer |
| `hair_cards.py` | shader and face binding for imported hair cards |
| `face_rig.py` | sliders, live wrinkles, teeth and lip corners, `--demo` performance |
| `render_stages.py`, `playblast.py` | stills and video |
| `audit.py` | technical check: scale, scattering radius, maps, weights, drivers, hair attachment |
| `compare.py` | the confirmation loop: measure, blind pairs, goal, decode |
| `perform.py` | speech and behaviour onto the rig, with a report |
| `finish_video.py` | pictures to finished video |
| `export_live.py`, `pack_live.py` | character to browser |

If Blender is open with the user's file, don't write to that same file from the background. Save beside it.

## 10. How to work with the user

- Speak in results they can see. Show one labelled before/after picture per round, not a folder.
- Long renders in the background, one GPU job at a time, everything resumable. Don't take over mouse, keyboard or browser tabs.
- Ask before downloads, before anything that costs money or credits, before uploading their material, and before publishing. Keys and passwords are typed by the user only.
- Old versions stay. New version, new name.
- Something looks wrong and you don't know why? `references/lessons.md` lists what went wrong with Teele, with the real cause. `references/realism-checklist.md` maps "waxy", "wig", "dead eyes" to settings.

## 11. Before you call it done

- `references/target.md` line by line: met, not met, or not checked.
- `blender -b out/Mira.blend --python scripts/audit.py -- --report out/audit.json` shows no FAIL, or you explain the one that remains.
- You looked at eyes, mouth and hairline at full size, at one talking, one smiling and one blinking picture.
- Final portrait: Cycles, 256+ samples, 85–180 mm lens, 1500 px or more, because strands need pixels:
  ```
  blender -b out/Mira.blend --python scripts/render_stages.py -- final --stages studio --shots three_quarter --frame 40 --size 1800 --samples 320
  ```
  EEVEE draws every hair at least a pixel wide: fine for hairless checks, wrong for curly, grey or blond hair.
- The user knows which file to open, how to use it, and what still looks artificial.
