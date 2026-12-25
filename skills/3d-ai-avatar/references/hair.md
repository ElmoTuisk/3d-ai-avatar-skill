# Hair

`groom.py` makes strand hair (Curves objects) pinned to the skin with "Deform Curves on Surface", so it follows rig and expressions.

## What sells it
- **Thickness gradient** (conference talk, 10:20): real hair is 50–100 microns and gets finer towards the hairline. Thinning only the *density*
  gives the wig look.
- **Direction first:** know the flow before adding strands (9:58): whorl at the crown, forward and down in front, away from the parting. Brows
  start upright at the nose and lie down outwards.
- **Scalp under hair is darker.** Bright skin glowing through reads as a cap. The script tints it.
- **Layers and locks:** strands at different heights, clumped twice (big locks, then small).
- **Peach fuzz** is what makes a face soft against the light. Keep it barely visible.
- **White and grey** hair is colourless. Pure white looks like plastic: mix Principled Hair with a slightly metallic, transmissive Principled
  BSDF (11:20). The script does.

## Numbers
Principled Hair, Chiang, melanin parametrisation. IOR 1.55, roughness 0.28, radial roughness 0.3, random colour 0.12.
Melanin: black 0.985, dark brown 0.94, brown 0.80, light brown 0.62, dark blond 0.40, blond 0.20. Redness near 0 unless the hair is red.
Peach fuzz by hand (CC5 video, 15:07–16:41): length 2 mm, interpolated children 50, masked with less on the nose, combed down, melanin 0.1, redness 1.0,
roughness 0.3, coat 0.3. A second, shorter and denser system for nose and ears.

## Problems
| Looks like | Do |
|---|---|
| helmet | `volume` 1.3, `lift` 1.1, more difference between top_mm and side_mm |
| wig | lower `count` a little, check the hairline in close-up, add fuzz |
| too red | lower-redness colour, or darkbrown. Warm light reddens brown hair |
| smeared, blurry | more samples and resolution. The denoiser melts strands thinner than a pixel |
| white crown | rim light too strong or too high |
| fat, coarse strands, white wire | that is EEVEE. Render hair in Cycles |
| curls look like frizz or crimp | `curl_mm` too small for the length, or too much `frizz`. Ringlets form from curl_mm 4 up, with pitch about 3–4 times the curl |
| braids, ponytail | outside this groomer: groom by hand, or MakeHuman cards for distant shots. Curls, coils and afros work: see the recipes in `spec.md` |
| grey hair turns out blond | pigment and white strands must be mixed per strand: `"color": "grey"` or `white_share`, not a pale melanin value |
| through the clothes | hair avoids skin, not clothes. Comb by hand in Curves sculpt mode, or shorten |
| hair floats above the forehead | hairline strands must lie flat on the skin, in small locks. `lift` down, look from the side |
| brown tint in thin places | that is the skin showing, not the hair: change the scalp colour |
| grey sides on slicked-back hair | the rim light glances along the strands: weaker or further behind |
| stiff in motion | it follows the head but doesn't swing. Long hair in fast motion needs simulation |

Order when grooming by hand (course outline): vellus, facial hair, scalp. Cards from other apps: `hair_cards.py`, see `metahuman.md`.

Hair of an existing person or from reference pictures: `matching-photos.md`.
