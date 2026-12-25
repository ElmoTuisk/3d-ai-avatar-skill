# Daz / Genesis to Blender

From the Daz video. The Daz side was not run here. `skin.py` recognises Daz file names, tested on names and on a stand-in mesh.

1. **Install** (0:30–4:10): Daz Studio with a Genesis 9 figure. Get Diffeomorphic (import_daz) from its official repository.
   Copy its Daz Studio folders into the content library's Scripts folder and run Setup Menus. Install the zip in Blender, then
   Global Settings > load root paths.
2. **Choose** a figure whose thumbnail is a character, since bare shapes have no skin. Save the `.duf`, then File > Export to Blender.
3. **Easy Import Daz** (5:35): Mesh fitting **DBZ File**, material method **BSDF (Cycles only)**, **Merge Materials off**, face
   expressions/FACS and body morphs on.
4. **Rebuild the skin.** Imported Daz skin usually looks like wax. Three maps matter: `_D` diffuse, `_NM` normal, `_R` roughness,
   plus `_SO` specular if there is one.
   ```
   blender -b daz.blend --python scripts/skin.py -- daz_skin.blend --object "Genesis 9" --material Head
   ```
   Repeat for Body, Arms and Legs with the same settings, or the neck shows a seam.
5. **What the video does by hand** (7:00–11:40), if you prefer nodes: subsurface weight 1, Brightness/Contrast −0.03 / 0.04, Multiply
   0.293 with a dark red, blue channel reversed through a ramp (black stop 0.18–0.21) into Subsurface Weight so lips, ears and nose
   scatter more, `_SO` reversed through a ramp into Specular IOR Level.
   Two differences in our script, on purpose: the scattering **radius** is a measured 3.7 mm instead of the 5 cm default, which is
   what makes skin waxy at metre scale. And roughness is read as Non-Color. The video sets it to sRGB, which only darkens the map
   and makes the skin shinier. If you like that look, lower `roughness`.
6. **Lashes and brows** (11:41): lash mask ramp with white lowered to grey. Brows with Principled Hair and a higher roughness.
7. **Expressions:** the Daz Runtime tab has the FACS sliders (13:25). For wrinkles that follow the expression, see the tension map note in
   `skin-and-eyes.md`.
