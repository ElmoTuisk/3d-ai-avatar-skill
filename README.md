<div align="center">

# 3D AI Avatar

**A Claude skill that builds a photoreal 3D person in Blender, teaches them to speak, and puts them on a web page where they talk with you.**

<img src="docs/teele-live.webp" width="860" alt="Teele, a photoreal 3D presenter, speaking on her web page">

[See Teele's web page](https://github.com/ElmoTuisk/teele-live-avatar) · [What it does](#what-it-does) · [Install](#install) · [The confirmation loop](#the-confirmation-loop)

</div>

The person above is Teele. She doesn't exist. She is a 3D model rendered live in a browser, and **she is the finish line of this skill**: it isn't done when a render looks fine, it is done when the new avatar holds up next to her.

Everything here comes from actually making her: the tools, the order of work, and a long list of things that went wrong first.

## What it does

```mermaid
flowchart LR
  A["Idea, photo or scan"] --> B["Body, face, rig"]
  B --> C["Skin, eyes, hair"]
  C --> D{"Confirmation loop"}
  D -- "not better" --> C
  D -- "better" --> E["Speech, gaze, smile"]
  E --> F["Finished video"]
  E --> G["Live web page"]
  G --> H["Talks with people through ElevenLabs"]
```

Ask in your own words. For example:

> Make me a friendly presenter, about 35, dark curly hair. I want her on a web page where visitors can talk to her.

> Here are three pictures of an invented character. Build them in 3D and let them say this text.

> Something is off with this face. Find out what, and prove that the next version is better.

| Step | What you get |
|---|---|
| **Person** | A rigged human from a description in about a minute, or from photos, a FaceBuilder head, a scan, MetaHuman, Character Creator or Daz |
| **Realism** | Layered skin with pores and blood flow, a wet eye with a real cornea, strand hair in locks with flyaways, lashes, peach fuzz |
| **Speech** | Lips that follow the letters of the voice and close on every M, B and P, plus blinks, nods, breathing and eyes that look at you like a person does |
| **Video** | A steadied, finished clip with sound |
| **Live page** | The avatar on WebGL at 140+ pictures a second, with a small local server that keeps your API key off the page |

<img src="docs/people.jpg" width="860" alt="Six different people made with the skill from short text files">

*Six people, each from one short text file. They are a good start, not yet Teele.*

## The confirmation loop

The most useful part. After hours with one face nobody sees it properly any more, so opinion is replaced with a small experiment: same cameras, same light, unlabelled pairs in random order, two judges who know nothing, and hidden pairs of identical pictures to catch guessing. A new version stays only if both judges prefer it.

<img src="docs/confirmation-loop.jpg" width="860" alt="Teele before and after the confirmation loop beside the AI-made reference picture">

The tool also tells you where you stand against Teele. This is what happened with the example person that comes with the skill:

| Round | Result |
|---|---|
| Version 2 against version 1 | 1 : 1, not decided. But both judges complained about the same things |
| Version 3, those things fixed, against version 1 | **5 : 0** |
| Version 4, only the orange scalp under the hair fixed, against version 3 | **3 : 0**, every pair that shows hair |
| Version 3 against Teele | 0 : 4. Eyes come close, hair, mouth and skin are clearly behind |

So be warned: a person made from a description in a minute does **not** look like Teele. That last stretch takes reference pictures of the invented person and several rounds of the loop. The skill says so too, and shows the way.

## A film render in a browser

<img src="docs/presenter-live.webp" width="560" alt="The example presenter speaking on her live page">

A browser can't compute real skin and hair sixty times a second. So a few faces are rendered once in full quality, laid on the moving 3D shape and blended. The light stays that of a film render while the face moves freely.

<img src="docs/render-vs-page.jpg" width="860" alt="Left the Blender render, middle the live page, right the difference between them">

## Install

You need [Claude Code](https://code.claude.com), [Blender 5.2](https://www.blender.org/download/) and a graphics card that Blender can render with. In Claude Code:

```
/plugin marketplace add ElmoTuisk/3d-ai-avatar-skill
/plugin install 3d-ai-avatar@3d-ai-avatar
```

Or copy the folder `skills/3d-ai-avatar` into `~/.claude/skills/`.

The first time, Claude checks what is missing and asks before it downloads anything: the free Blender add-on MPFB and its people library (together about 330 MB), Python with `numpy` and `opencv-python`, `ffmpeg` for videos and [Deno](https://deno.com) for the live page. An [ElevenLabs](https://elevenlabs.io) account is only needed for real conversations. The page comes with a free practice agent.

## What's inside

```
skills/3d-ai-avatar/
  SKILL.md          the way from idea to web page
  references/       skin, hair, faces from photos, speech, live page, what went wrong and why
  scripts/          make a person, rig, groom, render, compare blind, speak, export
  assets/target/    Teele, the finish line
  assets/live/      the web page, ready to use
  assets/*.json     four people to start from
```

[The workflow](skills/3d-ai-avatar/SKILL.md) · [The loop in detail](skills/3d-ai-avatar/references/confirmation-loop.md) · [What went wrong with Teele, and what fixed it](skills/3d-ai-avatar/references/lessons.md) · [What was tested and what wasn't](skills/3d-ai-avatar/references/sources.md)

## Please

Don't make a copy of a real person without their permission, and tell people when they are talking to an AI. The skill holds to both.

## Thanks to

[MPFB](https://static.makehumancommunity.org/mpfb.html) (GPL-3.0) and the MakeHuman people library (CC0), which are downloaded separately and are not in this repository. [Blender](https://www.blender.org). The makers of the seven tutorial videos the first version was learned from, listed in [sources](skills/3d-ai-avatar/references/sources.md). Built and tested by a person and Claude together, on Windows with an RTX 5060 laptop.
