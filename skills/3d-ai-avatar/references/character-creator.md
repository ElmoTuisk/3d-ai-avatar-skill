# Character Creator 4/5 to Blender

From the CC5 video. Not run here (commercial software). The user works in CC. You take over after the import.

## In Character Creator
- **Shape** (5:05–6:40): grey material and SubD 0 while mixing with ActorMixer or Head morphs. References always on screen,
  "otherwise you will just create something uncanny". HD morphs last.
- **Skin** (7:00): first a neutral 4K full-body HD skin, then a scanned head skin on top.
- **Eyes, teeth** (7:50): HD eyes. **Expression Wrinkles** on at 4K, with opacity per region. 8K and displacement are heavy.
- **SkinGen layers** (9:00): body veins, micro normal, eyelid and ear detail, blemishes, a little sweat with the big drops off.
- **Old CC3+ figures** (11:20): subdivide twice, delete the old eye occlusion and tear line, new eyes, HD facial profile.
- **Export** (12:09): Blender preset, no motion, SubD 2. Motions go in a separate motion-only FBX.

## In Blender
1. Import with Reallusion's free **CC/iC Blender Tools** add-on, Wrinkles on, and choose Cycles or EEVEE materials.
2. Fix what the video fixes (13:00):
   - **Eyelashes glow red:** subsurface scale of the lash material to 0.1 or lower. The same for any reddish hair object.
   - **Double lashes:** delete the old `Std_Eyelash` faces on the body mesh.
   - Subdivision on the hair objects.
3. **Rig** (13:50): the add-on's Rigging tab > Rigify, with the CC5 HD expression rig. Import the motion FBX, Preview Retarget, Bake Retarget.
4. **Peach fuzz** (15:07) as in `hair.md`: vertex-group mask on the face, lighter on the nose, a second shorter system for nose and ears.
5. Skin still waxy? Check its subsurface radius (`audit.py`), or rebuild it with `skin.py --object … --material …`.
6. Clothes: MetaTailor or Marvelous Designer. Lenses in the video: 120–180 mm.
