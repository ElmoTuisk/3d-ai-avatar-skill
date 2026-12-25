"""Check MPFB and its MakeHuman system assets; optionally unpack the asset zip.

blender -b --python setup_mpfb.py -- [--pack makehuman_system_assets_cc0.zip]
"""
import argparse
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_common as ph  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--pack", help="asset pack zip to unpack into MPFB's user data folder")
a = ap.parse_args(ph.script_args())

name, mod = ph.mpfb_module()
if not name:
    ph.fail("MPFB is not installed. See SKILL.md, 'Setup'.")
S = ph.mpfb_services()
data = S["LocationService"].get_user_data()
if a.pack:
    err = S["AssetService"].check_asset_pack_zip(a.pack) or \
        S["AssetService"].fix_and_extract_asset_pack_zip(a.pack, data)
    if err:
        ph.fail(f"asset pack rejected: {err}")
    ph.say(f"unpacked into {data}")


def listing(sub):
    roots = S["AssetService"].get_asset_roots(sub)
    return sorted({d for r in roots if os.path.isdir(r) for d in os.listdir(r)
                   if os.path.isdir(os.path.join(r, d))})


ph.say(f"MPFB module {name}")
for sub in ("skins", "eyes", "eyebrows", "eyelashes", "teeth", "tongue", "hair", "clothes"):
    ph.say(f"{sub}: {', '.join(listing(sub)) or 'MISSING'}")
if not listing("skins"):
    ph.fail("no skins found: the MakeHuman system assets pack is not unpacked yet")
