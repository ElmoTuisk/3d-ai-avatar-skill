"""Build a rigged MakeHuman (MPFB) character from a spec file.

blender -b --python build_human.py -- spec.json out.blend [--scan-fit-pending]

Leaves the rig as a Rigify *metarig* when --scan-fit-pending is given, so
fit_head_to_scan.py can move the face first; finish_rig.py generates the
control rig afterwards. Without the flag the rig is finished here.
"""
import argparse
import os
import random
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_common as ph  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("spec")
ap.add_argument("out")
ap.add_argument("--scan-fit-pending", action="store_true")
a = ap.parse_args(ph.script_args())
spec = ph.load_json(a.spec)
rnd = random.Random(spec.get("seed", 1))

ph.reset_scene()
S = ph.mpfb_services()
Human, Target, Asset, Loc, Rig = (S[k] for k in (
    "HumanService", "TargetService", "AssetService", "LocationService", "RigService"))


def asset(sub, name, ext):
    """First file with this extension in <asset root>/<sub>/<name>/."""
    for root in Asset.get_asset_roots(sub):
        d = os.path.join(root, name)
        if os.path.isdir(d):
            hits = sorted(f for f in os.listdir(d) if f.endswith(ext))
            if hits:
                return os.path.join(d, hits[0])
    ph.fail(f"asset not found: {sub}/{name}. List the choices with setup_mpfb.py.")


# 1. body shape -------------------------------------------------------------
macro = Target.get_default_macro_info_dict()
b = dict(spec.get("body", {}))
race = b.pop("race", {"caucasian": 1.0})
total = sum(race.values()) or 1.0
macro["race"] = {k: race.get(k, 0.0) / total for k in ("asian", "caucasian", "african")}
for k, v in b.items():
    if k not in macro:
        ph.fail(f"unknown body key '{k}', use {sorted(macro)}")
    macro[k] = float(v)
body = Human.create_human(mask_helpers=True, detailed_helpers=True, extra_vertex_groups=True,
                          feet_on_ground=True, scale=0.1, macro_detail_dict=macro)
body.name = body.data.name = spec.get("name", "Human")
body["ph_role"] = "body"
body["ph_race"] = max(macro["race"], key=macro["race"].get)   # picks the matching expression set

# 2. detail targets, plus the small left/right differences every real face has --
targets = dict(spec.get("targets", {}))
asym = float(spec.get("asymmetry", 0.3))
if asym > 0:
    adir = os.path.join(Loc.get_mpfb_data("targets"), "asym")
    pairs = sorted({f[:-len("-l.target.gz")] for f in os.listdir(adir) if f.endswith("-l.target.gz")})
    # breast/trunk asymmetry is a body decision, leave it to the spec
    # (and asym-top, which dents the skull)
    for p in (p for p in pairs if not p.startswith(("asymm-", "asym-top"))):
        targets.setdefault(f"{p}-{rnd.choice('lr')}", round(asym * rnd.uniform(0.1, 1.0), 3))
for t, v in targets.items():
    path = Target.target_full_path(t)
    if not path:
        ph.fail(f"unknown target '{t}'. Names are the files under MPFB's data/targets, without .target.gz")
    Target.load_target(body, path, weight=float(v), name=os.path.basename(path).split(".target")[0])
ph.say(f"{len(targets)} detail targets")

# 3. rig before parts, so parts inherit weights --------------------------------
rig_name = spec.get("rig", "rigify.human")
if rig_name.startswith("rigify."):
    import addon_utils
    addon_utils.enable("rigify", default_set=True)  # session only; preferences are not saved
arm = Human.add_builtin_rig(body, rig_name)
arm["ph_role"] = "metarig" if rig_name.startswith("rigify.") else "rig"

# 4. parts -------------------------------------------------------------------
skin = spec.get("skin")
if skin:
    Human.set_character_skin(asset("skins", skin, ".mhmat"), body, skin_type="MAKESKIN", material_instances=False)
    body["ph_skin"] = skin
parts = {"eyes": "high-poly", "eyebrows": "eyebrow001", "eyelashes": "eyelashes01",
         "teeth": "teeth_base", "tongue": "tongue01", "hair": None}
parts.update({k: spec[k] for k in parts if k in spec})
for sub, nm in parts.items():
    if not nm:
        continue
    o = Human.add_mhclo_asset(asset(sub, nm, ".mhclo"), body, asset_type=sub, subdiv_levels=0 if sub == "hair" else 1)
    o["ph_role"] = {"eyebrows": "brow_cards", "eyelashes": "lash_cards", "hair": "hair_cards"}.get(sub, sub)
if "clothes" not in spec:         # people are dressed unless the spec says otherwise
    spec["clothes"] = ["male_casualsuit04", "shoes01"] if macro["gender"] > 0.5 else ["female_casualsuit01", "shoes01"]
for nm in spec["clothes"]:
    o = Human.add_mhclo_asset(asset("clothes", nm, ".mhclo"), body, asset_type="Clothes", subdiv_levels=1)
    o["ph_role"] = "clothes"
if spec.get("eye_color"):
    for root in Asset.get_asset_roots("eyes"):
        p = os.path.join(root, "materials", spec["eye_color"] + "_eye.png")
        if os.path.isfile(p):
            body["ph_iris"] = p

# 5. bake the shape so only expressions are left as shape keys later ------------
Target.bake_targets(body)
body["ph_metres_tall"] = round(max(v[2] for v in ph.shape_coords(body)[:13380]), 3)
ph.say(f"height {body['ph_metres_tall']} m")

if rig_name.startswith("rigify.") and not a.scan_fit_pending:
    gen = Rig.generate_rigify_rig(arm, name=f"RIG-{body.name}", meta_rig_action="hide")
    if gen is None:
        ph.fail("Rigify rejected the metarig")
    gen["ph_role"] = "rig"

bpy.context.scene.cycles.transparent_max_bounces = 64      # stacked hair cards turn black below this
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=True)
ph.say(f"saved {a.out}")
