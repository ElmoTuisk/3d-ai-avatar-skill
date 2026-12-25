# Speech, gaze, blinks, smile

`perform.py` does all of this for a video, `assets/live/*.js` for the browser. Same rules, same numbers (`test.js` checks that). Read on when something looks wrong,
or when you want to change the rules in `perform_core.py`. After changing the tables there, write them for the page too: `python perform_core.py > ../assets/live/goals.js`.

```
blender -b char.blend --python scripts/perform.py -- talking.blend --speech speech.json --wav speech.wav --language en --smile "0:0.12,6:0.35"
```

## Where the timing comes from
| Source | File |
|---|---|
| ElevenLabs text to speech "with timestamps" | the JSON answer as it is |
| ElevenLabs agent over WebSocket | `chars`, `char_start_times_ms`, `char_durations_ms` |
| Any recording | Whisper with word timestamps (`words` or `segments`) |
| By hand | text file, one sound per line: `start_ms length_ms SOUND`. Sounds: A Ä E I O Õ Ö U Ü, F H K L M N R S Š T. Others go to the one that looks the same on the lips: B P → M, D → T, G → K, V → F |

`--language phonetic` reads letter by letter, right for Estonian, Finnish, Italian, Spanish. `en` has rules for English spelling. They are rough, and rough is enough for lips.
Listen once and compare with the sound list in the `.json` that `perform.py` writes: a missed syllable is more visible than a badly shaped one.
Cloning a real person's voice needs that person's permission.

## Mouth
Every sound has a goal and a strength for eleven movements, and neighbours share the time between them. So a short sound still reaches its shape and unimportant ones borrow
from the vowel beside them. What matters most to a viewer, in this order:

1. **M, B, P close completely.** Computed last, after all other shapes: measure how far apart they leave the lips and take exactly that away.
2. **Mouth width stays almost constant.** A, E, I keep it within a millimetre of rest. Only O and U pull the corners in. Opening the jaw narrows most face rigs by 3 mm, which looks like
   pursed lips. Compensate with stretch.
3. **Lips lead.** The mouth is 10–20 ms ahead of the voice. Late lips are noticed far sooner than early ones. Jaw slower than lips; rounding begins before O and U, but not during an open vowel before them.
4. **Upper teeth show, lower ones hardly.** MakeHuman puts them the other way round; `face_rig.py` moves them. For S and T the rows are nearly closed.
5. **Tongue tip** behind the upper teeth on T, L, N. A dome, not a board. Low in A.
6. F and V: lower lip to the upper teeth. U is a small oval. Corners taper to a point.

Limits: closing no faster than about 300 mm per second, or it snaps. Louder syllables open a few per cent more, never much.

## Eyes
- **Look at the lens, exactly.** Two degrees off already reads as "staring into space". The eyes are aimed again in every frame, against the movement of the head.
- They never rest: jumps between the viewer's two eyes and the mouth, 1.2–1.6 a second, a tremor inside each stop, now and then a short look away that comes back with a blink. A jump lasts 21 ms plus
  2.2 ms per degree. Slower, and the eyes swim.
- Blinks: 160–280 ms, all different, faster down than up, in pauses and after long looks, about 16–25 a minute. Closed lids need **skin** on them: check a closed eye at full size.
- Tired eyes were not the eyes. Several shadows (lash, lid, brow, make-up) had been multiplied. Shadow goes to brown, not to black. A limbal ring and one small catchlight help more than a brighter white.

## Smile
The part that turned "inhuman" fastest. Mouth width divided by the distance between the inner eye corners: 1.62 at rest, 2.13 looked frightening, **1.86–1.88 is a good friendly smile**. Among 78 women the widest
closed smile averaged 1.80, spread 0.20 ([study](https://www.mdpi.com/2077-0383/11/24/7257)).
Cheeks and lower lids join in, one side a few per cent more, and it takes about a second to arrive. A smile at the end of a sentence: 0.35–0.4 of the slider. Above 0.45 look twice.

## Skin that follows
A wide open mouth on unmoved cheeks looks like a mask. Jaw and cheek skin follow the bone, fine lines appear at the eyes with a smile or a squint. `face_rig.py` drives those wrinkles.

## Head and breath
Slow drift of about a degree, a nod of 1–2° on stressed syllables, the head follows a look aside a little and late, breath lifts everything about a millimetre. Never frozen, never faster than about 40° a second.
