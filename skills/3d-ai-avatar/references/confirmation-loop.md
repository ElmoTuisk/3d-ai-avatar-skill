# The confirmation loop

The most useful thing in this skill. After hours with one face nobody sees it properly any more, neither you nor the user. In the Teele project the maker twice
announced improvements that a blind test did not confirm, and once threw away what judges preferred. The loop replaces opinion with a small experiment.

```
fix the views -> render v01 -> change FEW things -> render v02 -> measure -> blind pairs, two judges -> keep only a real win -> repeat
```

## 1. Fix everything that is not being tested
Same cameras, light, samples, picture size and pose for every version. Five views caught nearly everything: front, 35° to one side, a second light, eyes closed,
mouth open. `render_stages.py -- renders/v02 --loop` makes exactly these. `compare.py init loop.json` writes the setup beside the folder `renders/`, with regions that fit these views.
For other views, name them in `loop.json` and read the regions off `compare.py grid loop.json`. `"photo": null` = no reference photo for this view.

**One theme per round** (skin; or hair and beard; or eyes), otherwise you don't know what won. If several things are wrong, go from large to small: shape, skin, hair, eyes and mouth, light.

Keep the script of every version. You will want to go back.

## 2. Measure first, it is free
`compare.py measure loop.json v02` compares with reference photos, if there are any: colour difference per region (Lab, below 2–3 is hard to see) and detail per size
in decibels (0 = as much as the photo, −6 = half). The tool aligns the render to the photo first and keeps that alignment for later versions. Without it Teele's pictures were
30 pixels off, and the "corrections" made her worse.

Numbers tell you **where** to look. They don't decide. A sharper noise pattern also scores as detail.

## 3. Blind pairs
`compare.py pairs loop.json v01 v02` makes two folders, one per judge: unlabelled A/B sheets in random order, sides swapped for the second judge, with two hidden
pairs in which both pictures are the same. Start two fresh agents. Give each only its own folder and the TASK.txt in it. Judges must not know

- which version is new, or that there is an "old" and a "new",
- what was changed, or what the user complained about (one Teele round was spoiled exactly like this),
- the other judge's answers, or the folder `keys/`.

Decode with the tool, before you say any number: `compare.py decode loop.json <test> "<answers 1>" "<answers 2>"`.

How it counts, and why:
- Only pairs in which **both** judges choose the same version count. AI judges have a strong habit of preferring one side; swapping sides turns that habit into
  disagreement instead of a false result.
- What judges "see" on the two identical pairs is the noise level. Votes no stronger than that don't count.
- Forced choice. "Both good" hides small but real differences.

Keep the new version only if it wins clearly. A draw means: keep the simpler one. Two of Teele's late versions looked better to the maker and lost.

If you have no other agents, make the test for the user, or for yourself after a break, still blind. Say that it was only one judge.

## 4. Against the finish line
Better than before is not good enough. Every few rounds ask the harder question: `compare.py goal loop.json v07` puts the new avatar beside Teele
(`assets/target`) in the same way, and asks which looks more like a real person in skin, eyes, hair, mouth and light. The answers show which part is behind, and that is
the next thing to work on. Stop when it no longer loses clearly, or when three rounds bring nothing new. Then tell the user which parts still lose.

`compare.py singles` asks "photo or render?" one picture at a time, if you have photos. It is hard on you. Teele improved in every paired test and was still recognised here.

## A worked example: the presenter that ships with this skill
Four versions of `assets/example_presenter.json`, two fresh judges each time, six part-pairs plus two identical pairs. Of the sixteen looks at identical pairs, one judge once saw a "slight" difference; that is the noise level.

| Round | Changed | Judges | Decision |
|---|---|---|---|
| v01 → v02 | skin, lips, hair colour, brows | 1 : 1, four times they disagreed | **not decided.** Both named the same faults anyway: dark brows "stamped on" beside fair hair, orange band at the hairline, lip grooves running onto the skin |
| v01 → v03 | exactly those faults: hair colour set as a whole instead of by pigment, locks and flyaways, lip lines that stop before the edge, softer brows | **5 : 0** for v03, once they disagreed (eyes) | keep v03. A coin gives a result this clear 6 % of the time |
| v03 → v04 | one thing: the scalp under the hair, which turned out to be painted orange | **3 : 0**, every pair that shows hair. In the three pairs without hair both saw no difference | keep v04. By the numbers alone too few pairs, but both named the same reason and nothing got worse |
| v03 → finish line | – | 0 : 4 | hair, mouth and face clearly behind Teele, eyes slightly |

Three lessons. An undecided round is not wasted: when two judges who know nothing of each other complain about the same thing, fix that next. And winning against yourself says nothing about
the finish line: a person made from numbers in a minute is a good start, not a Teele. And look for the cause where nobody looks:
two rounds of better hair could not remove the orange hairline, because it was not hair. It showed the moment the hair was hidden. The last stretch needs reference pictures of the invented person (`matching-photos.md`).

## 5. The user decides
The user's eye outranks the judges: "dark eyes", "inhuman smile" and "pursed lips" were each seen by the user before any test found them. Turn every such remark into
something measurable (how dark, how wide), fix that, and add a view that would have caught it.

- Show stills before you start a long render.
- One picture with old and new side by side, labelled, not a folder of files.
- What the user approved is frozen. After every build check that it did not change: Teele's approved face shape was compared point by point, and the difference had to be 0.0.

## Traps we fell into
| Trap | Instead |
|---|---|
| changing skin, light and hair in one round | one theme per round, or you don't know what helped |
| a clue in the picture (a changed coat edge, another size) tells the judge which is new | crop it out, same size for both |
| counting by hand: "12 of 13" was 9 of 12 | `decode` prints the count |
| judging at thumbnail size | full size for eyes, mouth and hairline, and once at the size the viewer will see |
| "slightly better" from one judge | that is noise |
| only testing a neutral face | open mouth, blink and smile fail first |

Research behind it: forced choice between pairs is the most accurate of the usual ways to compare pictures
([Mantiuk 2012](https://www.cl.cam.ac.uk/~rkm38/pdfs/mantiuk12cfms.pdf)); AI judges favour a position ([2402.04788](https://arxiv.org/pdf/2402.04788),
[2505.15249](https://arxiv.org/pdf/2505.15249)); eyes and skin carry most of the impression of a human, and very different levels of realism in one face are what looks eerie
([Diel 2022](https://link.springer.com/10.1186/s41235-022-00445-y), [2014 study](https://pmc.ncbi.nlm.nih.gov/articles/PMC4264966)). So bring the weakest part up before you polish the best one.
