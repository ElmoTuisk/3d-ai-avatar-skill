# From character to finished video

```
blender -b talking.blend --python scripts/playblast.py -- clay                                       quick clay film with the voice, to judge the acting
blender -b talking.blend --python scripts/playblast.py -- frames --style full --frames --size 1080    pictures, resumable
python scripts/finish_video.py frames talking.mp4 --wav speech.wav --at 0.8                           steadying, motion blur, finish, sound
```
`--at` is the `--start` that `perform.py` used (0.8 if you did not change it).

**Order:** clay film → five stills at full quality (an A, an M, a U, a blink, the smile) → show them → only then the long render. Run it in the background. One GPU job at a time: two at once are slower than one after the other and can run out of memory.

## Where the time goes
Teele, 1080p, laptop RTX 5060: 11 s per picture at 32 samples, more than 60 s before tuning.

| Did | Effect |
|---|---|
| 32 instead of 40 or more samples, with denoising | not visible after `finish_video.py` |
| motion blur afterwards instead of in 3D | about 10 times faster with strand hair |
| steadying: neighbouring pictures averaged along the movement | 60 % less shimmer in skin and hair |
| limit bounces for the hair fibres only | saves time without changing the skin |
| fewer light-tree or total bounces | don't: the skin loses its warmth |
| render again only pictures whose curves changed, or only a band around the eyes | minutes instead of hours; first check that all other curves are the same |

## Things that went wrong
- Hair bound to the skin must keep its resting pose. Changing that pose afterwards moves all the hair.
- A pose set by hand jumps back while an action is attached. Detach the action for stills.
- Flicker in the eyes was a random catchlight. One small lamp fixed it.
- Check objects at the size they have in the picture: a hand 15 cm nearer to the lens looked like a giant's hand and had to be scaled to 0.74.
- Sending by chat app: many cut at 25 MB. H.264, yuv420p, about 6 Mbit/s for a minute at 1080p.
