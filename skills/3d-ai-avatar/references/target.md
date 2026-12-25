# The finish line: Teele on her page

`assets/target/` shows Teele, an original (invented) TV presenter, exactly as she runs live in a browser. That is the quality this workflow
aims for. Not her face: the new avatar is a different person. What it should share is how real, how alive and how quick she is.

Open the pictures before you start, and again before you call anything finished. Without a fixed target every round looks "better than before", and
the work stops at the first pleasant render. That happened several times with Teele herself.

| Picture | Look at |
|---|---|
| `teele-rest.jpg` | uneven living skin, eyes on you, single hairs at the hairline, light that belongs to the place |
| `teele-talking.jpg` | mouth shapes of eight sounds: width almost constant, upper teeth visible, only O and U narrow |
| `teele-details.jpg` | eye, closed lid with skin texture, mouth, hairline at full size |

## Done means all of these

| What | Teele on her page | How to check |
|---|---|---|
| A stranger would prefer or equal it | side by side against her pictures the new avatar no longer loses clearly | `compare.py goal`, two judges, `confirmation-loop.md` |
| Page equals render | same skin, light and hair as the Cycles picture | `check.html`: below 4 of 255 on head and neck (5 while talking), no visible seam in the ×4 difference |
| Smooth | 119–144 pictures per second on a laptop | `face.fps` in the browser console: at least 60 |
| Quick | 0.75 s after a typed, 1.15 s after a spoken sentence, until sound leaves the speakers | the page logs `answer after …`; aim for under 1.5 s with a real agent |
| Lips meet | every M, B and P | `perform.py` report, `test.js` |
| Lips on time | within about ±40 ms of the voice, better slightly early than late | `perform.py` report |
| Eyes | on the viewer 80–97 % of the time, small jumps all the time, 16–30 blinks a minute | report, and look for a minute |
| Smile | mild: mouth width 1.86–1.88 times the distance between the inner eye corners (1.62 at rest) | `speech-and-behaviour.md` |
| Closed eyes | skin on the lids, no eyeball colour, no gap | `truth_blink` picture |
| Interruptible | goes quiet at once when you start to speak, and hears you | talk over it |

Say honestly where the new avatar stands on each line. A line that wasn't checked is "not checked", not "done".

## What even Teele does not reach

Judges who saw one picture at a time, photo or render, still recognised her final studio picture as computer-made with 94 % certainty (real photos got 8–33 %).
Side by side she had beaten every earlier version clearly. So the target is "the best live 3D face we know how to make", not "cannot be told from a person".
Don't promise the second.

## What it takes

Teele's quality did not come from one render setting. In order of effect:

1. Real detail: skin and hair colour taken from matching reference pictures of the (invented) person, with the light removed. A purely generated MakeHuman skin
   stays a step below. If the person is invented, make consistent reference pictures of them first, see `matching-photos.md`.
2. The confirmation loop after every change, `confirmation-loop.md`.
3. Eyes on the viewer, and a mouth that moves by measured rules, `speech-and-behaviour.md`.
4. Pictures from the good renderer on a moving shape in the browser, instead of a real-time shader, `live-avatar.md`.
