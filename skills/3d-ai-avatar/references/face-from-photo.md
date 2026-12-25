# A face from photos or a scan

Contents: which photos · 1 make a head mesh · 2 fit the character · 3 after the fit · MetaHuman variant · texture merge by hand · limits

Likeness needs consent. Ask who the person is and whether they agreed before starting on a real private person.
Uploading a photo to Meshy or another web service sends that face to a third party: say so, and let the user do it.

## Which photos

- Neutral face, mouth closed, eyes open, hair off the forehead and ears, no glasses.
- Even, soft, shadowless light: overcast or a shaded doorway. Shadows and shine in the photo end up painted on the skin.
- Step back and zoom in (85 mm equivalent or longer). A close phone selfie swells the nose and hides the ears.
- For FaceBuilder: 5–7 ordinary phone photos. Both three-quarter views, both profiles, front, slightly high, slightly low.
- For image-to-3D: one frontal photo in which both sides of the face are visible, background removed or plain white.

## 1. Make a head mesh

Any of these gives the same kind of input. Best likeness first:

**FaceBuilder for Blender** (KeenTools add-on, 15-day trial, then paid; the user installs it and signs in).
Demonstrated in the source video from 0:45 to 4:40:
1. Create New Head, add all photos. FaceBuilder reads the lens data.
2. Start with a three-quarter view, then the other one, then profiles, front, high, low. In each: Auto Align,
   delete pins in doubtful places (right click), add a few confident ones on ears, mouth, eyes, nose, jaw.
3. First a rough pass over every view. Then a second pass, zoomed in: eyelid line, nostrils, lip line, ear outline.
   Few well-placed pins beat many. Tab hides the wireframe so you can compare with the photo.
4. Texture panel: all photos ticked, 2048 or 4096, Angle strictness 10, Expand edges 0.10. Tick Equalize
   brightness and Equalize color if the photos differ. UV layout **mh** only for the MetaHuman route, otherwise any.
5. Create Texture, then export the head as FBX or GLB, and the texture as PNG if it isn't embedded.

**Phone scan** (photogrammetry or LiDAR apps): export GLB or OBJ with texture.

**Image-to-3D** (Meshy and similar): fastest, least exact, because the back and sides are guessed. Settings shown
in the source video at 1:50: model type Standard, newest model, Auto split off, Multi-view off (on if there are
several photos), Pose off, Image enhancement on, licence private, download GLB. The video skips the texture, but
for this route generate it: `photo_texture.py` uses it.

## 2. Fit the character

Write a spec for the person's build, age, hair and eye colour. The fit replaces only the face shape, so ears, skull,
neck and body still come from the spec. Then:

```
blender -b --python scripts/scan_views.py -- head.glb views
```

Open `views/front.png`. The face must look straight at you, upright. If it doesn't, repeat with `--rotate X,Y,Z`
in degrees (typical: `0,0,180` when you see the back of the head, `90,0,0` when it lies down).

Read six pixel positions off the yellow grid (y counts down) and save them as `lm.json`:

```json
{"eye_l": [575, 404], "eye_r": [431, 406], "nose_tip": [500, 486],
 "mouth_l": [558, 573], "mouth_r": [440, 569], "chin": [500, 635]}
```

`_l` and `_r` are the character's own left and right, so **`eye_l` is on the right side of the picture**. Eye = pupil,
mouth = lip corners, chin = its most forward point. Being 5 pixels off is fine. Then:

```
python scripts/make.py person.json out --views views --landmarks lm.json --demo
```

What it does: aligns and scales the scan, pulls the face onto it from coarse to fine while keeping lips closed and
eyeballs round, refits eyes, teeth, lashes, clothes and rig, bakes the photo colour and small forms, blends them into
the full-body skin map, builds the control rig, then runs the normal skin, hair and face stages.

Read the output:
- `landmark distance after alignment`: up to about 15 mm is normal between different faces. Over 25 mm stops with an
  error. Usual causes: left/right swapped, wrong rotation.
- `distance to the scan`: the median should fall well below 0.5 mm. If the 95 % value stays above 2 mm, the scan has
  hair, a beard or an open mouth in the way.

## 3. After the fit

- In `skin_look` use redness 0.2, mottling 0.2, beard_shadow 0: the photo already has them.
- Compare with the photo at the **same angle and focal length**. Ears, hairline, brow shape, and eye and hair colour
  carry much of the likeness, and they come from the spec, not from the scan.
- Photo shading still visible on the skin? `photo_texture.py … --delight 0.8`. Photo too strong or patchy? `--amount 0.5`.
  Better still: cross-polarised photos (polariser on both light and lens), which contain no shine at all.
- `--strength 0.6` on `fit_head_to_scan.py` gives a relative rather than a copy.
- To rerun single stages by hand, use the script order in `make.py`: build --scan-fit-pending, fit, photo, rig, skin, groom, face.

## MetaHuman variant (Unreal)

Same mesh, other destination. Video sources: MetaHuman video 3:50–7:50 and the FaceBuilder video 4:45–11:20.
1. Unreal 5.6+ with **MetaHuman Core Data** ticked in the installer. Enable the MetaHuman plugins, restart.
2. Import the head FBX and texture. Make a material from the texture if it isn't applied.
3. MetaHuman Identity: Components from Mesh, unlit view, camera FOV 20, face centred. Promote Frame, Track Markers,
   correct the eyelid and lip curves, Identity Solve. For the ears, add a left and a right frame and track only that
   ear, then solve again. Compare with the wipe view.
4. MetaHuman Character: start from the preset closest to the person, then Head > Conform > From Identity with
   **Use Eye Meshes and Use Teeth Mesh unticked**.
5. Match skin tone and Face Texture Index (150+ choices). MetaHuman smooths the shape: restore folds with small sculpt strokes.
6. Continue in `metahuman.md`.

## Texture merge by hand

What `photo_texture.py` automates, for other bases or an image editor (FaceBuilder video, 12:00–16:45):
1. Put the photo texture over the character's own texture, both in the same UV layout. Flatten it with Shadows/Highlights.
2. Duplicate it. Lower copy: Gaussian blur = **colour**. Upper copy: Apply Image, Subtract the blurred copy = **details**,
   blend mode **Linear Light**.
3. Mask the details: remove ears, hair, eyelashes, nostrils and clothes.
4. Blur the character's own texture where the photo details will sit, so there are no double pores.
5. Match Color of the character's texture to the masked photo face, and put it under the details. Bring back some of the
   photo colour with a soft mask on cheeks, nose and mouth.
6. Export PNG and use it as base colour. In Unreal: baked base colour, Mip Gen Settings NoMipmaps.

## Limits

Tested here with a synthetic stand-in: another generated head, re-meshed, rescaled and textured, fitted to 0.04 mm median.
Not tested with a real photo, Meshy or FaceBuilder file, because those need accounts. Expect real scans to need more care
at the hairline, beard and eyelids.
