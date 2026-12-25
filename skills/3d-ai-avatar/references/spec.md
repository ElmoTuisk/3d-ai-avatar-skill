# Spec reference

Contents: body · targets · parts · skin_look · groom · recipes

## body (0…1, 0.5 = average)

| key | meaning |
|---|---|
| gender | 0 female, 1 male. 0.1 or 0.9 reads less like a stock model, but stay at 0 for older or heavier women: age and weight already make the face more masculine |
| age | 0.5 = 25 years, 0.62 = about 40, 0.75 = about 57, 1.0 = 90. Below 0.5 gets younger fast: 0.19 is a child |
| muscle, weight, height, proportions | proportions 1 = idealised. 0.4–0.65 looks like a person you could meet |
| cupsize, firmness | only matter for low gender values |
| race | weights for caucasian, african, asian, normalised. Mixed values give less generic faces |

Match `skin` to age and race: `young_`, `middleage_`, `old_` + `african`, `asian`, `caucasian` + `_female`,
`_male`. The old skins carry painted wrinkles, which do more for age than any shape setting. With a `middleage_`
skin people look 30–45 whatever `age` says, so use `old_` from about 55.

## targets (0…1, start at 0.2–0.4)

Names are files in MPFB's `data/targets`. Paired ones need both sides: `l-…` and `r-…`. Three to six deliberate
choices make a face. Twenty make a caricature.

- **head-** age, fat, square, round, oval, rectangular, triangular, diamond, scale-horiz/vert/depth (-incr/-decr where paired)
- **forehead-** nubian, temple, scale-vert, trans-forward/backward
- **eyebrows-** angle-up (inner ends rise: sadder, more tired; at most 0.1 for a kind face), angle-down (sterner), trans-up/down/forward
- **l-eye- / r-eye-** scale, height1/2/3-incr/decr (how far the lids are open: inner, middle, outer), bag, bag-height, epicanthus-in/out, eyefold-up/down/concave/convex, corner1/corner2-up/down, trans-in/out, push1/2
- **nose-** hump, scale-horiz/vert/depth, point-up/down, point-width, width1/2/3 (bridge to base), curve-concave/convex, flaring, nostrils-width, greek, volume, base-up/down
- **l-cheek- / r-cheek-** bones, volume, inner
- **mouth-** scale-horiz, upperlip-volume/height, lowerlip-volume/height, cupidsbow, angles-up/down, laugh-lines-in/out, dimples-in/out, philtrum-volume
- **chin-** width, height, prominent, prognathism, cleft, bones, jaw-drop, triangle
- **l-ear- / r-ear-** scale, wing (sticking out), lobe, rot, shape-round/square/pointed/triangle
- **neck-** scale-horiz, double, scale-vert

Leave laugh lines and nasolabial folds weak at rest. A strong fold on a neutral face is the most common way a
portrait turns uncanny. Let the expression make it.

`asymmetry` (0.2–0.5) adds small random left/right differences, fixed by `seed`. Change the seed to get a
sibling with the same settings.

## parts

`eyebrows` eyebrow001…012 (the card only gives the shape, real strands replace it), `eyelashes`
eyelashes01…04, `teeth` teeth_base or teeth_shape01…05, `hair` a MakeHuman card hairstyle (afro01, bob01, bob02,
braid01, long01, ponytail01, short01…04), which is hidden when `groom.scalp` is on. Cards look
like a game asset up close: use them (with `"scalp": null`) only for braids and ponytails, which the strand groomer
can't do, or for distant shots.
`setup_mpfb.py` lists everything, including clothes.

Clothes that work in a portrait: `male_casualsuit01` dark blue shirt, `male_casualsuit03` striped shirt, `male_casualsuit05` jacket over it, `male_elegantsuit01` dark suit with tie, `female_elegantsuit01` striped
blouse and skirt. The other `casualsuit`s and the sports suit are T-shirts with the MakeHuman logo, bright blue or white. To recolour one, do it by putting a Hue/Saturation or
Mix node between the clothing texture and Base Color, raise Roughness to 0.8 for cloth, and add a fine weave as a Bump. There are no
trade-specific outfits (fishing, uniforms, armour). `male_worksuit01` is a dungaree that also fits women. Anything more needs a modelled or
bought garment.

## skin_look

| key | default | use |
|---|---|---|
| redness | 0.5 | nose, cheeks, ears. 0.2–0.3 for dark skin or photo textures |
| oil | 0.45 | shine of forehead, nose, lips. 0.7 hot day, 0.2 powdered |
| pores | 1.0 | relief strength. 1.3–1.6 for older men, 0.7 for the young |
| mottling | 0.6 | uneven colour |
| freckles, moles | 0, 0.35 | |
| beard_shadow | 0 | 0.25–0.5 for shaved men |
| under_eye | 0.35 | thin violet lid skin. 0.7 = tired |
| forehead_lines, frown_lines, crows_feet | 0.15, 0.1, 0.15 | lines at rest. 0.4–0.8 for age. Expressions add to these |
| tone | [1,1,1] | multiplies the skin map, e.g. [1.0, 0.95, 0.9] warmer |
| brightness, contrast | -0.03, 0.04 | small corrections of the map |
| roughness | 0.52 | |
| sss_floor | 0.75 | scattering of thick areas. Lower it if the face glows |
| iris, pupil_mm, sclera_veins | eye_color, 3.6, 0.5 | 2.5 mm in sunlight, 5 mm in a dark room |

## groom

`color`: black darkbrown brown midbrown lightbrown darkblond blond auburn red grey white. `brown` is nearly black in soft light; the brown most people mean is `midbrown`. Each layer may override it.
From `midbrown` to `blond` the colour is given as the whole hair should look (`FAIR` in `groom.py`), the others as pigment: by pigment, light brown and fair hair turn orange as soon as light passes many strands.
`white_share` 0–1 mixes unpigmented strands into any colour (grey uses 0.6): `"brown"` with 0.2 is a man starting to grey.

- **brows** `count` 620 per side, `length_mm` 8.5
- **lashes** `upper` 150, `lower` 80, `length_mm` 9
- **fuzz** `count` 16000, `length_mm` 1.7. Subtle on purpose, it shows as a soft edge against the light
- **beard** null, or `length_mm` + `count` (9000 stubble, 14000+ full beard)
- **scalp** `count` 90000, `top_mm`, `side_mm`, `part` none/back/left/right/center/out, `lift` 0–1.5 (roots standing
  up), `volume` 0–2, `frizz` 0–1.5, `hold` 0–1 (gel: hugs the skull instead of falling), `curl_mm` (radius of a curl,
  0 = straight), `pitch_mm` (length of one turn), `lock_mm` 9 (width of a lock), `streaks` 1 (how much locks and hairs differ in tone, 0 = one colour, 1.5 = sun-bleached), `flyaways` 1 (hairs that escaped the comb). `out` grows straight out from the head, and then the lengths say how far it stands out

## Recipes

- **Man, 55:** age 0.74, head-age-incr 0.4, both eye bags 0.4, both cheek-volume-decr 0.25, skin
  middleage or old, pores 1.4, forehead_lines 0.5, crows_feet 0.5, groom color grey, brows color darkbrown.
- **Friendly man, 45, short beard** (`assets/example_guide.json`): age 0.66, nose-hump-incr 0.2, head-age-incr 0.3, mouth-angles-up 0.45, mouth-scale-horiz-incr 0.15, both eye-height2-incr 0.35 and
  eye-height1-incr 0.2, skin middleage, under_eye 0.2, crows_feet 0.5, forehead_lines 0.3, clothes male_casualsuit01, groom color midbrown, white_share 0.08.
- **Kind at rest, anyone:** mouth-angles-up 0.3–0.45, lids a little higher (eye-height2-incr 0.3), under_eye 0.2, light `avatar`. No inner brows up, that is sad. The rest is done by the small resting smile of `perform.py`.
- **Woman, 30, loose shoulder hair:** age 0.53, skin young, pores 0.8, scalp top 240 side 220, part left, lift 0.4.
- **Buzz cut:** top_mm 5, side_mm 3, count 70000. **Short man's haircut:** top 32, side 9, part none, lift 0.7, volume 0.5, frizz 0.25, count 100000 (from about 40 mm on top it looks like a mop). **Slicked back:** top 95, side 30, part back, hold 0.9, volume 0.3, lift 0.2, frizz 0.1. **Tied back, fair** (the presenter): top 190, side 62, part back, hold 0.9, volume 0.45, lift 0.3, frizz 0.14, streaks 1.5, flyaways 0.7, brows two shades darker than the hair at most.
- **Loose curls:** top 230, side 210, part left, curl_mm 11, pitch_mm 45, frizz 0.3, lift 0.7, count 60000. **Short curly hair:**
  top 120, side 90, curl_mm 9, pitch_mm 27, frizz 0.3, count 60000. **Waves:** curl_mm 6, pitch_mm 60.
- **Short coils:** part out, top 14, side 5, curl_mm 1.2, pitch_mm 4, count 70000. **Afro:** part out, top 55, side 38, curl_mm 1.6, pitch_mm 5, count 50000.
- **Stubble:** length_mm 0.9, count 9000. **Short beard:** length_mm 7, count 18000. **Full beard:** length_mm 18, count 15000, a shade lighter or redder than the hair.
