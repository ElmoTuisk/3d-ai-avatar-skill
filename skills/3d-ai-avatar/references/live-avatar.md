# The live avatar in a browser

The end of the workflow: a page where the avatar looks at you, listens, answers in about a second and moves its lips with its own voice.

## Idea
A real-time shader never quite looks like the Cycles render. So the page does not render skin at all. Blender renders the finished face in ten states, and the browser lays
those pictures over the moving shape of the head. Between the states it blends: the closer the present mouth is to a rendered state, the more of its picture is used, separately for the mouth
half and the eye half of the face. Skin, light and hair stay exactly as rendered, and the graphics card only moves about 14,000 points.

```
export_live.py   pictures of 10 faces + 6 mouths + eyes, hair, clothes, body; the shape; how every slider moves it
pack_live.py     -> avatar.json, avatar.bin, *.webp   (about 7–10 MB)
assets/live/     the page: renderer, behaviour, voice, call, server
```

## Steps
1. **Export**, in the background, 4–8 minutes on a laptop GPU. Look at one picture first:
   ```
   blender -b out/Mira.blend --python scripts/export_live.py -- live_work --density 3 --samples 48 --only truth_rest,truth_talk
   blender -b out/Mira.blend --python scripts/export_live.py -- live_work_full
   ```
   Pictures that already exist are kept, so an interrupted run goes on where it stopped. Delete a picture, or take a new folder, after a change to character, light or `--density`.
   `--light avatar` (default) is a large soft light near the lens with a point of light in both eyes. `--light file` uses your own. `--density` is pixels per millimetre: 5 is right for a face that fills a laptop screen.
   Arms that stick out in the rest pose are lowered for the picture (`--arms keep` leaves them; tried on Rigify only, look at `body.png` with other rigs).
2. **Page:** copy the whole folder `assets/live` into the user's project, then
   `python scripts/pack_live.py live_work_full my-page/avatar --background evening_city.jpg`
3. **Confirm:** `deno run --allow-net --allow-read=. server.js` in the page's folder, open `http://localhost:8790/check.html`. It shows page, render and difference in three poses. Mean difference on head and neck should be below about 4 of 255 at rest and in the blink, 5 while talking (the example presenter: 1.8, 2.7, 4.8),
   and the difference picture may show thin outlines but no patches. This is the confirmation step of the page: without it you judge from memory.
4. **Practice call:** open `http://localhost:8790`, press Start talking or write something. A practice agent with a robot voice answers without any account. Its letter times are exact, so what you see is the lips' best case.
   Add `?think=700` in `page.js` after `/practice` to feel a real delay.
5. **Real voice:** the user presses *Connect ElevenLabs* and types agent ID and key themselves. Never ask for the key in chat and never write it to a file. Each call costs the user's credits: ask before every test call.
6. Go through `target.md` line by line.

[Deno](https://deno.com) is one program without installation of packages. Ask before installing it. The page also works from any other web server on `localhost`, but then without practice agent and without a private key.

In `page.js` set `LANGUAGE`: `'en'`, or `'phonetic'` for languages written as they sound. Colours and layout are in `page.css`; redesign them freely for the user, but don't cover the face.

## Settings of the ElevenLabs agent
From real calls with Teele:
- Input PCM 16 kHz, output any PCM rate. Model: a quick one for the language. For Estonian, Eleven v4, v4 Turbo and v3 spoke it; Flash v2.5 and Multilingual v2 did not. Languages change, check the current list.
- Letter times (`alignment`) come only over the **WebSocket** connection, not over WebRTC. Without them there is no lip sync.
- With v4 the letters run on their own clock and drift from the sound. `conversation.js` counts both and corrects.
- Short answers. "One or two sentences" in the prompt saves more time than any code.
- *Turn after silence* −1, or the agent asks "Are you still there?" while someone is thinking.
- One call at a time on small plans: others get `queue_status`. The page shows it.

## Where the second goes
End of speech is recognised after about 0.5 s of silence, then speech recognition, language model, first sound. Teele: 0.75 s typed, 1.15 s spoken. What helped on the page's side: open the line while the microphone question is still on screen, send
sound in 20 ms pieces, play the first piece at once with 45 ms head start (the lips need that lead), stop within one frame when the user cuts in, and lower the voice as soon as they begin.

## Behaviour while nobody speaks
What makes it seem present is the waiting. `behaviour.js` knows idle, listening, you are talking, thinking, talking: eyes on you and small nods while you talk, a look aside while thinking, a blink when it begins, a mild smile after greeting and after its last sentence.

## Heads from elsewhere
A head with the 52 ARKit shape keys (FaceBuilder, Character Creator, most scans with a rig) works too:
`export_live.py -- work --skin HeadMesh --eyes EyeL,EyeR --mouth Teeth,Tongue --hair Hair --head Armature --mm 1000 --camera Cam`. `--mm` is how many millimetres one unit of the file is.

## When it looks wrong
| On the page | Reason, fix |
|---|---|
| dark or light seams | a picture ran out at the edge: higher `--density`, or look which state in `check.html` |
| light flaps or skin colour inside the open mouth | you look past teeth and cheek at the still body picture behind. `pack_live.py` paints darkness there and darkens inner lip rows no picture showed |
| the iris is cut off or the white cuts into it when the eyes turn | points of the ball that wrongly count as hidden. Draw the seen and unseen points before you change anything: the depth test must be loose on a steep ball, and only the outer shell may be kept |
| eyes go dark at the edge when they turn | the ball needs its own light: `eyes_free.png` is the eye without a face, `eyes_shade` the lid shadow that stays in place |
| hair slides over the forehead | head turns more than about 12°: reduce it in `behaviour.js` |
| face blurred on a large screen | more `--density` |
| lashes too dark or too thick | the colour is measured from `lashes.png`; set `face.lashColour` in `page.js` to override |
| you cannot tell which layer is wrong | set `face.layer.skin.count = 0` (or `mouth`, `eyes`) and `face.X.body = null` one at a time and draw the same pose. Two wrong repairs were made here before someone did this |
| jerky | the page lowers its own resolution below 40 pictures per second; close other 3D programs |
| lips ahead or behind | measure first (`perform.py` report with the same voice), then the 45 ms in `conversation.js` |
| black page | WebGL 2 is missing or the browser runs without graphics card |

Limits: the head turns about ±12° and the light is fixed. For a person who walks around, use a game engine and accept another look.

## Putting it on the internet
The page with the practice voice needs the server. A public page with a real agent needs a small server of the user's own for the signed call address, a limit per visitor, and a clear label that this is an AI. Never put the API key into the page. Publishing is the user's decision.
