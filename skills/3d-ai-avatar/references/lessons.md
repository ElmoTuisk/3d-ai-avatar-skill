# What went wrong with Teele, and what fixed it

A case file: symptom, real cause, fix. Most are things the user saw first.

| What was seen | Real cause | Fix |
|---|---|---|
| one eye and the mouth weirdly dark | light baked into the photo texture plus real light from the side | take the light out of the texture |
| "doesn't look quite human" | several parts at different levels of realism | bring the weakest part up first |
| looks tired | four shadows around the eye multiplied | weaker shadows, brown instead of black |
| eyelid not natural when closed | texture stretched from a sliver | own skin for the closed lid |
| stares into space | eyes aimed straight ahead, not at the lens | aim per frame at the lens |
| skin looks tight when the mouth opens | cheeks and eye area did not follow | skin follows the jaw, creases driven by expression |
| inhuman smile | mouth too wide, came too fast | width 1.86–1.88, one second, cheeks and lids join |
| lips look pursed in ordinary vowels | opening the jaw pulled the corners in by 3.3 mm | measured, compensated with stretch |
| last smile strange | same strength as in a still picture | 40 % of it |
| eyes don't live | perfect stare | jumps, tremor, looks away |
| hand too big | perspective, 15 cm nearer to the lens | judge size in the picture, not in the scene |
| lips late with one voice model | its letter times run on their own clock | `live-avatar.md`, letter clock |
| black seams on the page | texture filtering picked up emptiness | colour runs on outside every edge |
| colour speck between the lips | points seen in no picture | borrow from neighbours, dark inside |
| chat bubbles appeared word by word | live transcript on screen | show the finished sentence, like a chat |
| "Are you still there?" while the user was thinking | silence time-out of the agent | set turn after silence to −1 |
| wrong test counts reported | counted by hand | decode with the tool |
| orange band along the hairline, two hair rounds did not help | it was not hair: the scalp under it is darkened, and darkened skin under thin fair hair is orange | hide the hair and look; the scalp now gets its own tint |
| light brown hair came out rust-red | hair by pigment, light through many strands | give the colour of the whole hair, `spec.md` |
| lips not quite shut on the P of "shop" | the outward shape of the O was still there | rounding steps back while the lips are pressed; `perform.py` measures every closing |
| arms stuck out like a doll on the page | the rig stands in its rest pose | `export_live.py` lowers them (`--arms keep` switches it off) |

## Working habits that paid off
- Never save over the user's file. New version, new name.
- One GPU job at a time. Everything resumable.
- Ask before anything that costs money, uses credits, uploads the user's material or publishes it.
- Work in the background. Don't take over the user's mouse, keyboard or browser tabs.
- Keys and passwords: the user types them. They never go into a file, a log or the chat.
- Test tools with planted faults: a check that has never failed proves nothing.
- Let a fresh agent use the instructions. It finds the unclear places in minutes.
