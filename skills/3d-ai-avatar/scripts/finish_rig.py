"""Turn the hidden Rigify metarig into the control rig (after fit_head_to_scan.py).

blender -b char.blend --python finish_rig.py -- out.blend
"""
import os
import sys

import addon_utils
import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_common as ph  # noqa: E402

out = ph.script_args()[0]
meta = ph.tagged("metarig")
if not meta:
    ph.fail("no metarig in this file")
if ph.tagged("rig"):
    ph.fail("this file already has a generated rig")
addon_utils.enable("rigify", default_set=True)   # session only; preferences are not saved
S = ph.mpfb_services()
body = ph.body_object()
meta[0].hide_set(False)
meta[0].hide_viewport = False
gen = S["RigService"].generate_rigify_rig(meta[0], name=f"RIG-{body.name}", meta_rig_action="hide")
if gen is None:
    ph.fail("Rigify rejected the metarig")
gen["ph_role"] = "rig"
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), compress=True)
ph.say(f"control rig {gen.name}, {len(gen.pose.bones)} bones, saved {out}")
