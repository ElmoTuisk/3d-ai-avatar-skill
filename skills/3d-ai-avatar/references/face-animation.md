# Face rig and performance

## Sliders (custom properties on the rig object, 0…1, or −1…1 where marked ±)
smile · frown · jaw_open · jaw_side± · purse · lips_part · lips_press · lips_stretch · lips_funnel · lip_up · tongue_up · sneer · blink · blink_L · blink_R · squint · eyes_wide · gaze_x± · gaze_y± ·
brow_lift · brow_knit · brow_sad · brow_L± · brow_R± · head_turn± · head_nod± · head_tilt±

L and R are the character's own. + means their left, or up. Combine them:

| Emotion | Sliders |
|---|---|
| real smile | smile 0.8, squint 0.15, lips_part 0.2 |
| polite smile | smile 0.5, nothing at the eyes |
| surprise | brow_lift 1, eyes_wide 0.9, jaw_open 0.7 |
| anger | brow_knit 1, squint 0.45, sneer 0.4, frown 0.4 |
| sadness | brow_sad 0.9, frown 0.6, gaze_y −0.4, head_nod −0.2 |
| doubt | brow_L 0.7, brow_R −0.3, purse 0.3, head_tilt 0.3 |

```python
rig = next(o for o in bpy.data.objects if o.get("ph_role") == "rig")
for frame, pose in ((1, {}), (14, {"smile": .8, "squint": .15}), (60, {})):
    for n in ("smile", "squint"):
        rig[n] = pose.get(n, 0.0)
        rig.keyframe_insert(f'["{n}"]', frame=frame)
```

What makes it feel alive: a blink every 2–6 s and on most head turns, eyes that move first with the head 2–4 frames later, slightly offset left and
right, 6–10 frames into an expression and longer out, and never a perfectly held pose. The sliders drive the head, jaw and eye-target bones. To
animate one of those bones by hand, delete its driver first.

For speech don't set mouth sliders by hand: `perform.py` does it from the letter times of the voice, see `speech-and-behaviour.md`. It also works on MetaHuman, FaceBuilder and CC heads with ARKit shapes.

## Blender performance as reference for an AI video model

From the Seedance video (sponsored by its host platform). The idea is good: act in Blender, let the video model supply the look.

1. Animate the sliders. Fixed camera, neutral first frame, whole head in frame, 5–10 s at 24 fps.
2. `blender -b char.blend --python scripts/playblast.py -- ref --style clay` writes `performance_clay.mp4` and `first_frame.png`. Plain grey is better
   than a textured head: the model then takes only motion from the clip.
3. Make one still portrait with the **same angle, framing and neutral expression** as `first_frame.png`: a Cycles render of this character, or a
   generated original person.
4. Give the model both: the portrait for appearance, the clip for motion. In the prompt say which is which, and describe each expression with its time
   ("from 3.2 s the brows shoot up and the mouth opens"). `make.py --demo` prints such a timeline.
5. Wrong acting? Change the Blender keys and send it again, rather than arguing with the prompt. The same clip works for other characters.

The result is generated video, not retargeting: timing drifts, small gaze changes get lost, and nothing comes back into Blender. Uploading, paying and
signing in are the user's steps. Don't use a real person's portrait without their consent.
