# MetaHuman to Blender

From the "Photoreal Metahumans In Blender" video. Not run here: it needs an Epic account, Unreal and the Polyhammer add-on,
so the user does steps 1–3. `hair_cards.py` was tested with stand-in cards.

1. **Create the full rig** (video 8:00). MetaHuman Character > Create Full Rig, then download 2K or 4K textures. Needs
   about 10 GB of free memory: close other programs.
2. **Assemble twice** (8:20): "UE Cine (Complete)" for grooms, then "DCC Export" for the body, maps and the `.dna` file.
3. **Export the grooms** (8:42). Content browser > the character's Cinematic folder > Grooms. Search `LOD0`, export the card
   meshes (hair, brows, lashes, beard, fuzz) as FBX. Export each groom's `CardsAtlas_Attribute` texture as PNG.
4. **Import** (9:25–10:20). The "Character DNA" add-on by Polyhammer (free core, account needed) goes in through Preferences >
   Get Extensions > Repositories > add remote repository with its token. Drag the `.dna` file into Blender, then import the
   groom FBX files. Check that the character is about 1.7 units tall. If it is 170, scale by 0.01 and apply.
5. **Cards** (10:55–11:40):
   ```
   blender -b mh.blend --python scripts/hair_cards.py -- mh_hair.blend --cards "Hair*,Eyebrows*,Beard*" --atlas Hair_CardsAtlas_Attribute.png --color "#9F7165" --face <face mesh>
   ```
   It builds the video's shader: one atlas channel multiplied by a hair colour, another through a ramp with its white stop at
   0.178 into Alpha, roughness 1, 64 transparent bounces. Look at the atlas first and swap `--opacity` and `--shade` if hair
   comes out as solid ribbons. Run once per atlas. The video binds the cards straight to the face with Surface Deform
   (interpolation 4). The script binds them to an unsubdivided twin, because a different subdivision level at render time
   makes them explode.
6. **Skin:** `skin.py -- out.blend --object <face mesh> --material <head material>`, or keep the imported material and check
   that its subsurface radius is a few millimetres.
7. **Animate** (11:42): the add-on's Face Board has a pose library, and options for eye aim, eyes follow head and board follows
   head. Animation from Unreal can be imported and baked onto it.
8. `audit.py`, then `render_stages.py`.

Strand hair instead of cards: `groom.py` needs MPFB's face landmarks, so it does not run on a MetaHuman. Use Blender's own hair
curves with the numbers in `hair.md`.
