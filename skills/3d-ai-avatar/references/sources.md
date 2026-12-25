# Sources and what was tested

| Video | Used for |
|---|---|
| Photoreal Metahumans In Blender, Extra 3d (youtu.be/kaDtwG3JimM) | MetaHuman route, card shader, head from one photo |
| How To Create Photorealistic Humans In Blender with CC5, Extra 3d (youtu.be/0ocpAFUhWbg) | Character Creator route, peach fuzz numbers |
| I Turned Blender Animations Into REAL Humans With Seedance 2.6, Smart Poly (youtu.be/rj-DupVeHb4), sponsored | slider set, performance as motion reference |
| INSANELY Realistic 3D Humans, Blender x Daz3D, ArtSyndrom3 (youtu.be/Z0ea1XBzIx0) | Daz route, thickness from the blue channel |
| Perfecting a lie, Blender Conference 2025 (youtu.be/IP9fcPd5Q-I) | common mistakes, hair thickness, white hair, test order |
| How to Create a MetaHuman from Photos, KeenTools (youtu.be/w31MXNH1H7o) | FaceBuilder, texture merge by frequency separation |
| Creating Realistic Portraits, HUMAN course trailer, CG Cookie (youtu.be/EjooUzJEiuY) | order of work only, it is a trailer |

Speech, behaviour, judging and the live page do not come from videos but from making Teele, and from these:

- judging by pairs is more reliable than by grades: [Mantiuk et al. 2012](https://www.cl.cam.ac.uk/~rkm38/pdfs/mantiuk12cfms.pdf). AI judges have habits, such as a favourite side: [2402.04788](https://arxiv.org/pdf/2402.04788), [2505.15249](https://arxiv.org/pdf/2505.15249)
- which part of a face gives it away: [eyes and mouth](https://pmc.ncbi.nlm.nih.gov/articles/PMC4264966), [recognising made-up faces](https://link.springer.com/10.1186/s41235-022-00445-y)
- how far a smile moves the mouth: [measurements](https://www.mdpi.com/2077-0383/11/24/7257)
- the voice connection: [ElevenLabs client events](https://elevenlabs.io/docs/eleven-agents/customization/events/client-events.md), [signed address](https://elevenlabs.io/docs/api-reference/conversations/get-signed-url.md), [languages](https://elevenlabs.io/docs/help-center/other/what-languages-do-you-support)

**Run and checked** on Windows, RTX 5060 Laptop, Blender 5.2.3 LTS with MPFB 2.0.18:

- the parametric route with eight people (ages about 25–65, light to dark skin, straight, curly, coiled, slicked-back and grey hair, full beard; the rigify, default, game_engine and mixamo rigs), the scan route with a synthetic stand-in head, sliders and demo performance, Cycles and EEVEE, skin on an imported mesh, card shader and binding with stand-in cards, audit including planted faults
- `perform.py` in Estonian on a rig from this skill and on a head with ARKit shapes (Blender 5.3): lips closed on every M, B and P, best match with the sound 15 ms early. In English on two people from this skill, with letter times made up at an even pace and no voice: 17 of 17 closings
- the skill itself: a fresh Claude that knew nothing got the task "museum guide" and only this folder. It built, changed and tested a man without a crash and reported twelve unclear or wrong places, which were then fixed
- `compare.py decode` with planted answers: a clear winner, a judge who always says A, wins no stronger than between identical pictures, one judge with a missing answer
- export, pack and page with two people from this skill, page against render in three poses, practice calls in a browser at 142–144 pictures a second
- the ElevenLabs connection on Teele's page: a real call, first sound 0.75 s after a typed and 1.15 s after a spoken question. `assets/live` uses the same conversation code but has itself only been called with the practice agent

**Not tried:** installing through `/plugin marketplace add` (copying the folder was), the live page with other rigs than Rigify, hair colours `auburn`, `red` and `white` with the newest groom.

**Only from the videos, not run:** everything inside Unreal, Character Creator, Daz Studio, FaceBuilder, Meshy and Seedance. Menus and prices there change:
check the current version when a step doesn't match. macOS, Linux and other graphics cards should work but were not tried.

The numbers in the scripts that differ from the videos were changed on purpose. The reasons are in `daz.md` (scattering radius, roughness) and
`metahuman.md` (card binding).
