# Skin and eyes

## What `skin.py` builds, and why
- **Scattering:** Random Walk (Skin), radius 3.67 / 1.37 / 0.68 mm for red, green, blue. This only works at real-world scale. Weight
  comes from the reversed blue channel of the colour map, adapted to the skin tone by percentiles, so lips, ears and nose scatter
  more on dark skin as well.
- **Relief in millimetres:** pores, fine creases, lip lines and slow bumps in one Bump node (distance 1 mm). It uses the resting shape
  as coordinates (`ph_rest`), so nothing swims when the face moves. A normal map from a scan or from Daz goes underneath.
- **Colour:** the map, plus blood flow at nose, cheeks and ears, thin violet lids, pink wet lid margins, mottling, moles, freckles,
  shaved-beard shadow. All masks are mesh attributes (`ph_nose`, `ph_lips` …): paint them and call `ph_common.pack_masks`.
- **Shine:** varies from place to place. Oily forehead and nose, wet lips, matte eyelids, pores break up the highlight.
- **Live wrinkles:** `ph_wr_brow`, `ph_wr_frown`, `ph_wr_squint` on the body object, driven by the face sliders.
- **Eyes:** a new eyeball with a concave iris disc, limbal ring, off-white veined sclera, and a separate bulging cornea with a mirror
  highlight. Lids are pushed clear of the cornea.

## Imported characters
```
blender -b char.blend --python scripts/skin.py -- out.blend --object Body --material Head [--diffuse d.png --normal n.png --rough r.png --spec-map so.png]
```
Maps are found by file name (`_D`, `_NM`, `_R`, `_SO`, `Diffuse`, `BaseColor` …). There are no face masks in this mode, so nose, lips and
cheeks behave like the rest of the skin. Paint the `ph_…` attributes if a close-up needs them. The eyes are left alone: check that they
have a separate glossy cornea and a sclera that isn't white.

## Going further by hand
- **Delighting:** skin colour maps must not contain shine or shadow. Cross-polarised photos are cleanest. Otherwise paint highlights out,
  or use a delight filter (conference talk, 8:20).
- **Micro detail:** layered tileable skin normals, a different one per region (9:25).
- **Sculpt in layers:** pores, wrinkles and scars on separate layers, so each has its own strength. The free "Sculpt Layers for Multires"
  extension does this (7:45).
- **Test in the right order** (12:05): plain lights first to set relief strength and true skin colour, an HDRI only afterwards for reflections.
- **Tension map:** a Geometry Nodes setup that measures stretch and compression drives extra wrinkles and redness on any mesh (Daz video, 14:20).
- **From scratch** (CG Cookie course outline): sculpt big forms, then features, retopologise, transfer detail, pores last. Skin = hand-painted colour
  base + geometry bakes (cavity, thickness) + procedural layers.
