# Matching reference pictures

For a person who exists as pictures: photos with consent, or consistent generated pictures of an invented person. The head itself comes from `face-from-photo.md`. This page is about making skin, light and hair
of the 3D head look like the pictures. It is what separates Teele from a stock character. The scripts for it depend on the head, so they are not included; these are the methods that worked and the reasons.

**An invented person first needs a clean set of pictures:** the same face from the front, 35° to each side, eyes closed, mouth open, soft even light, at least 1500 px. Pictures that disagree with each other cost more time than they save.

## Skin
1. Project the pictures into the skin's UV map, each only where it looks straight at the skin, and merge by frequency: broad colour from one, pores from the sharpest (`photo_texture.py`).
2. **Take the light out.** A photo already contains shadows and shine, and lighting it again doubles them: dark eye sockets, a grey jaw. Fit nine spherical-harmonics terms of brightness against the surface direction
   on plain skin (not lips, brows, eyes) and divide the texture by the result.
3. **Calibrate the colour.** Render the head once with plain light and white skin, divide the photo by that, and you get the skin colour that gives the photo's colour in *your* light.
4. Shine separately: render with and without specular, subtract, compare with the highlight in the photo, set roughness and strength from that.
5. Small faults of the photo are magnified in 3D: a dark spot at the mouth corner, an eyelash on the cheek. Retouch them in the texture.
6. **Eyelids** need their own skin. Open eyes hide it. Lay out the closed-lid shape and texture it, or a blink shows a smooth plastic lid.
7. If the shader has a second colour chain (translucent skin, tint), put every correction into **both**.

A shortcut that won a blind test: about 60 % self-lit photo plus 40 % really lit skin. It keeps the photo's skin and still reacts to light. In a different light the self-lit part needs a factor by direction, otherwise the face glows.

## Light
Solve it instead of guessing: put each lamp in its own light group, render once, then find the strengths by least squares with no negative values against the photo. Check on skin only.
- Lamps for shape without specular avoid orange or white spots on the cheeks.
- Limiting which objects a lamp lights is cheap. Limiting which objects cast its shadows can cost minutes per picture.
- A strong back light burns out the crown and thin hair. Low and wide is safer.
- Each light set-up (studio, evening) gets its own render session. Switching inside one session once left values behind.

## Hair
- Read the direction of the strands from the photo (structure tensor), carry it to 3D through the camera, and take each strand's tone from the photo's brightness.
- Hairline: fine strands that **lie flat**, in small locks, not evenly spread. The front hair ends before the corners of the forehead.
- A wrong tint in thin places is usually the skin below. Fix the scalp, not the hair.
- A few more thicker strands beat random noise on every strand.
- A Blender hair object uses only its first material. Different materials need separate objects.

## Camera finish
Renders are too clean. `finish_video.py` adds what a camera adds: a small unsharp mask on hair, lashes and edges with a limit on overshoot, and very little grain. Not on skin pores, that ages the face.
