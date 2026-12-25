# Realism checklist

Look at full-size renders, not thumbnails. Name what is wrong before you change anything. Change one thing per round. Whether a change helped is decided by `confirmation-loop.md`, not by liking it.

| It looks… | Usual cause | Fix |
|---|---|---|
| like wax or a candle | scattering radius far too large, or wrong scale | `audit.py`: height about 1.7 m, radius about 3.7 mm. Lower `sss_floor` |
| like plastic | even shine, no relief in the highlight | `oil` down, `pores` up, a smaller key light |
| like a doll | too smooth, symmetrical, even colour | `asymmetry` 0.35+, `mottling`, `moles`, fuzz on, more ordinary `targets` |
| dead in the eyes | no catchlight, dry, white sclera, staring | a key light in view of the eyes, gaze off camera a little, squint 0.05–0.1 |
| surprised at rest | too much white above or below the iris | squint 0.1, or `l-/r-eye-height2-decr` |
| tired | several shadows around the eye multiplied, lids too low, light from too far aside | one weaker shadow, brown instead of black, a point of light in the eye (`--stages avatar`), `under_eye` 0.2, `l-/r-eye-height2-incr` 0.3 |
| stern, though it should be friendly | flat mouth, low lids, inner brows up reads as sad and not as kind | `mouth-angles-up`, eye height, no `eyebrows-angle-up`; recipe in `spec.md` |
| staring into space | eyes parallel, not on the lens | aim at the lens, `perform.py` does |
| frightening when it smiles | mouth too wide, eyes don't join | width 1.86–1.88 of the inner eye distance, `speech-and-behaviour.md` |
| pursed while talking | the jaw pulls the corners in | stretch against it |
| older than intended | deep folds at rest | remove laugh lines and eye bags. Wrinkles belong to expressions |
| like a skull | cheekbones too sharp, no soft tissue | cheek-bones-decr, cheek-volume-incr (conference talk, 7:20) |
| like a wig | even density and thickness at the hairline | `hair.md` |
| like a game | flat light, wide lens, EEVEE hair | 85–180 mm, key from the side, Cycles |
| like a render, though every part is right | too clean | slight depth of field, a little grain, less saturation, a background with something in it |

## Before showing it to the user
- [ ] height, scale and audit are fine
- [ ] clay view: a believable, asymmetric person
- [ ] ears glow in the rim view
- [ ] eyes: catchlight, wet lid edge, iris not glowing, lashes start on the lid
- [ ] lips: vertical lines, softer edge, no black gap at the corners
- [ ] hairline: single fine hairs, no hard edge
- [ ] one expressive and one blinking frame: no eyeball through the lid, teeth inside the mouth
- [ ] beside the pictures in `assets/target`: which part is furthest behind?
- [ ] a frontal portrait is the hardest view. Three-quarter light and a slight head turn forgive more

## Light and camera that help
Portrait distance 1.3 m or more. Key 40–50° to the side and 30–40° up, a big weak fill, a low wide rim. Warm key, slightly cool rim. For a talking avatar bring the key closer to the lens, or eyes and mouth sit in shadow:
`render_stages.py --stages avatar`; `export_live.py` does it by itself. Exposure so that the brightest skin stays below white. View transform AgX.
