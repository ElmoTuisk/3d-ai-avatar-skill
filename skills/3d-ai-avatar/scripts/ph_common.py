"""Shared helpers for the photoreal-human Blender scripts (Blender 4.5+ / 5.x)."""
import json
import math
import os
import sys

import bpy
import numpy as np


def script_args():
    """Arguments after the `--` on Blender's command line."""
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def fail(msg):
    print("PH_ERROR: " + msg, flush=True)
    sys.stdout.flush()
    os._exit(1)


def say(msg):
    print("PH: " + str(msg), flush=True)


def load_json(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


# --- MPFB ------------------------------------------------------------------

def mpfb_module():
    """Import MPFB whatever extension repository it was installed into."""
    import importlib
    names = [a.module for a in bpy.context.preferences.addons if a.module.split(".")[-1] == "mpfb"]
    for name in names + ["bl_ext.blender_org.mpfb", "bl_ext.user_default.mpfb"]:
        try:
            mod = importlib.import_module(name)
            importlib.import_module(name + ".services.humanservice")
            return name, mod
        except Exception:  # not installed under this name
            continue
    return None, None


def mpfb_services():
    import importlib
    name, _ = mpfb_module()
    if not name:
        fail("MPFB is not installed or not enabled. Run scripts/setup_mpfb.py first.")
    out = {}
    for mod, cls in (("humanservice", "HumanService"), ("targetservice", "TargetService"),
                     ("assetservice", "AssetService"), ("locationservice", "LocationService"),
                     ("rigservice", "RigService"), ("objectservice", "ObjectService")):
        out[cls] = getattr(importlib.import_module(f"{name}.services.{mod}"), cls)
    return out


# --- scene -----------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=False)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


def activate(obj):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def tagged(role):
    """Objects this skill created or adopted, by role: body, eye, brows, lashes, hair..."""
    return [o for o in bpy.context.scene.objects if o.get("ph_role") == role]


def body_object():
    hit = tagged("body")
    if hit:
        return hit[0]
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render]
    # imported characters: the skinned mesh with the most vertices is the body
    skinned = [o for o in meshes if any(m.type == "ARMATURE" for m in o.modifiers)] or meshes
    if not skinned:
        fail("No mesh in the scene.")
    return max(skinned, key=lambda o: len(o.data.vertices))


def evaluated_coords(obj, world=True):
    """Vertex positions with shape keys and modifiers that keep the vertex count."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    ev.to_mesh_clear()
    return transform(co, obj.matrix_world) if world else co


def shape_coords(obj, world=True):
    """Vertex positions from the shape-key mix only (all vertices, no modifiers)."""
    me = obj.data
    n = len(me.vertices)
    buf = np.empty(n * 3, dtype=np.float32)
    if me.shape_keys:
        kbs = me.shape_keys.key_blocks
        kbs[0].data.foreach_get("co", buf)
        base = buf.reshape(-1, 3).astype(np.float64).copy()
        out = base.copy()
        for kb in kbs[1:]:
            if kb.mute or abs(kb.value) < 1e-6:
                continue
            b = np.empty(n * 3, dtype=np.float32)
            kb.data.foreach_get("co", b)
            r = base
            if kb.relative_key != kbs[0]:
                rb = np.empty(n * 3, dtype=np.float32)
                kb.relative_key.data.foreach_get("co", rb)
                r = rb.reshape(-1, 3)
            d = (b.reshape(-1, 3) - r) * kb.value
            if kb.vertex_group and kb.vertex_group in obj.vertex_groups:
                d *= group_weights(obj, kb.vertex_group)[:, None]
            out += d
    else:
        me.vertices.foreach_get("co", buf)
        out = buf.reshape(-1, 3).astype(np.float64)
    return transform(out, obj.matrix_world) if world else out


def transform(co, mat):
    m = np.array(mat, dtype=np.float64)
    return co @ m[:3, :3].T + m[:3, 3]


def group_weights(obj, name):
    w = np.zeros(len(obj.data.vertices))
    vg = obj.vertex_groups.get(name)
    if vg is None:
        return w
    gi = vg.index
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group == gi:
                w[v.index] = g.weight
                break
    return w


def set_group(obj, name, weights):
    vg = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
    vg.remove(range(len(obj.data.vertices)))
    w = np.clip(weights, 0, 1)
    q = np.round(w, 3)
    for val in np.unique(q):
        if val <= 0:
            continue
        vg.add(np.nonzero(q == val)[0].tolist(), float(val), "REPLACE")
    return vg


def set_attribute(obj, name, values):
    """Point float attribute, readable from shaders with an Attribute node."""
    me = obj.data
    at = me.attributes.get(name)
    if at:
        me.attributes.remove(at)
    at = me.attributes.new(name, "FLOAT", "POINT")
    at.data.foreach_set("value", np.asarray(values, dtype=np.float32))
    return at


# EEVEE refuses materials with more than about 15 mesh attributes, so the shader reads the masks
# three at a time from vectors. The single attributes stay: scripts and artists use those.
SKIN_MASKS = ("lips", "ears", "nose", "cheeks", "forehead", "lids", "glabella", "crow", "beard", "pores", "wet",
              "scalp", "photo", "socket")


def pack_masks(obj):
    """Call after changing any ph_<mask> attribute."""
    me = obj.data
    n = len(me.vertices)
    vals = np.zeros((len(SKIN_MASKS) + 2, n), np.float32)
    for i, m in enumerate(SKIN_MASKS):
        at = me.attributes.get("ph_" + m)
        if at:
            at.data.foreach_get("value", vals[i])
    for k in range(0, len(SKIN_MASKS), 3):
        name = f"ph_pack{k // 3}"
        at = me.attributes.get(name) or me.attributes.new(name, "FLOAT_VECTOR", "POINT")
        at.data.foreach_set("vector", vals[k:k + 3].T.ravel())


def packed_masks(nt, x=0, y=0):
    """Shader side of pack_masks: {mask name: socket}."""
    out = {}
    for k in range(0, len(SKIN_MASKS), 3):
        a_ = new_node(nt, "ShaderNodeAttribute", x, y - 60 * k, " ".join(SKIN_MASKS[k:k + 3]), attribute_name=f"ph_pack{k // 3}")
        s_ = new_node(nt, "ShaderNodeSeparateXYZ", x + 200, y - 60 * k)
        nt.links.new(a_.outputs["Vector"], s_.inputs[0])
        for i, m in enumerate(SKIN_MASKS[k:k + 3]):
            out[m] = s_.outputs[i]
    return out


LIGHTS = {     # azimuth, elevation, distance in m, size in m, watt, colour
    "studio": ((48, 38, 1.6, .55, 34, (1, .94, .87)), (-55, 8, 2.4, 1.6, 5, (.86, .93, 1)), (-140, 18, 2.2, .9, 11, (.9, .95, 1))),
    "avatar": ((38, 34, 1.5, .62, 34, (1, .945, .88)), (-42, 4, 1.9, 1.5, 6.5, (.90, .95, 1)), (8, 16, 1.3, .20, 1.6, (1, .98, .95)), (-150, 26, 2.1, .7, 5, (.92, .96, 1)), (148, 22, 2.1, .6, 7, (1, .90, .78))),
}


def studio(sc, at, mm=1000, kind="studio"):
    """studio: the moody portrait light of render_stages.py. avatar: for someone who looks at you and talks. Large soft key near the lens, so that
    eyes and mouth are not in shadow, and one small lamp just above the lens that puts a point of light into both eyes. `at`: middle of the face."""
    k = 1000 / mm
    wd = sc.world = bpy.data.worlds.new("ph_world")
    if wd.node_tree is None:
        wd.use_nodes = True
    for nd in wd.node_tree.nodes:
        if nd.type == "BACKGROUND":
            nd.inputs["Color"].default_value, nd.inputs["Strength"].default_value = (0.037, 0.039, 0.043, 1), 1
    for az, el, dist, size, power, col in LIGHTS[kind]:
        ld = bpy.data.lights.new("ph_light", "AREA")
        ld.shape, ld.size, ld.energy, ld.color = "DISK", size * k, power * k * k, col
        o = bpy.data.objects.new("ph_light", ld)
        sc.collection.objects.link(o)
        r, e = np.radians(az), np.radians(el)
        o.location = at + type(at)((np.sin(r) * np.cos(e), -np.cos(r) * np.cos(e), np.sin(e))) * dist * k
        o.rotation_euler = (at - o.location).to_track_quat("-Z", "Y").to_euler()
    sc.view_settings.view_transform = "AgX"
    looks = [i.identifier for i in type(sc.view_settings).bl_rna.properties["look"].enum_items]
    sc.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in looks else "None"


def lip_pairs(rest, opened, xs=(-12, -6, 0, 6, 12)):
    """Pairs (upper, lower) of vertices on the visible lip line: they touch at rest and part when the jaw opens.

    rest, opened: vertex positions in millimetres with the jaw slider at 0 and 1, face towards -Y. Empty when the jaw does nothing."""
    move = np.linalg.norm(opened - rest, axis=1)
    if move.max() < 5:
        return np.empty((0, 2), int)
    low = np.where(move > .55 * move.max())[0]
    cx, front = np.median(rest[low, 0]), rest[low, 1].min()
    near = np.where((np.abs(rest[:, 0] - cx) < 20) & (rest[:, 1] < front + 45))[0]
    lo, up = near[move[near] > .5 * move.max()], near[move[near] < .12 * move.max()]
    out = []
    for x in xs:
        L, U = lo[np.abs(rest[lo, 0] - cx - x) < 4], up[np.abs(rest[up, 0] - cx - x) < 4]
        if len(L) and len(U):
            d = np.linalg.norm(rest[U][:, None] - rest[L][None], axis=2)
            i, j = np.where(d < d.min() + 1.5)            # several nearly touching pairs: the frontmost one is the visible lip line
            k = np.argmin(rest[U[i], 1] + rest[L[j], 1])
            out.append((U[i[k]], L[j[k]]))
    return np.array(out, int).reshape(-1, 2)


def reset_studio(sc):
    """Drop our own camera and lights from an earlier save, hide everyone else's."""
    for o in list(sc.objects):
        if o.name.startswith(("ph_cam", "ph_light", "ph_playcam")):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.type == "LIGHT":
            o.hide_render = True


def smooth_field(me, w, n, amount=0.5):
    """Relax per-vertex values (scalars or vectors) along the mesh edges, n times."""
    ed = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ed)
    i, j = ed.reshape(-1, 2).T
    nv = len(me.vertices)
    cnt = np.maximum(np.bincount(np.concatenate([i, j]), minlength=nv), 1).astype(float)
    flat = w.reshape(nv, -1).astype(float)
    for _ in range(n):
        s = np.stack([np.bincount(i, flat[j, c], nv) + np.bincount(j, flat[i, c], nv) for c in range(flat.shape[1])], 1)
        flat = (1 - amount) * flat + amount * s / cnt[:, None]
    return flat.reshape(w.shape)


def smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# --- shader node helpers -----------------------------------------------------

def sock(node, *names):
    """Input socket by the first name that exists (names shift between versions)."""
    for n in names:
        s = node.inputs.get(n)
        if s is not None:
            return s
    raise KeyError(f"{node.bl_idname} has none of {names}: {[i.name for i in node.inputs]}")


def new_node(nt, kind, x=0, y=0, label=None, **props):
    n = nt.nodes.new(kind)
    n.location = (x, y)
    if label:
        n.label = label
    for k, v in props.items():
        setattr(n, k, v)
    return n


def mix_color(nt, a, b, fac, blend="MIX", x=0, y=0, label=None):
    """Color mix; a, b, fac may be sockets or constants. Returns the output socket."""
    n = new_node(nt, "ShaderNodeMix", x, y, label, data_type="RGBA", blend_type=blend)
    col = [s for s in n.inputs if s.type == "RGBA"]
    f = next(s for s in n.inputs if s.type == "VALUE" and s.name == "Factor")
    for s, v in ((f, fac), (col[0], a), (col[1], b)):
        if hasattr(v, "is_output"):
            nt.links.new(v, s)
        else:
            s.default_value = v
    return next(o for o in n.outputs if o.type == "RGBA")


def math_node(nt, op, a, b=None, x=0, y=0, clamp=False, label=None):
    n = new_node(nt, "ShaderNodeMath", x, y, label, operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if hasattr(v, "is_output"):
            nt.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n.outputs[0]


def attr(nt, name, x=0, y=0):
    n = new_node(nt, "ShaderNodeAttribute", x, y, name, attribute_name=name)
    return n.outputs["Fac"]


def ramp(nt, src, stops, x=0, y=0, label=None):
    n = new_node(nt, "ShaderNodeValToRGB", x, y, label)
    el = n.color_ramp.elements
    while len(el) > len(stops):
        el.remove(el[-1])
    while len(el) < len(stops):
        el.new(1.0)
    for e, (p, v) in zip(el, stops):
        e.position = p
        e.color = (v, v, v, 1) if isinstance(v, (int, float)) else tuple(v)
    nt.links.new(src, n.inputs[0])
    return n.outputs["Color"]


def new_material(name):
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    return m


# --- render ------------------------------------------------------------------

def use_gpu(scene):
    """Cycles on the best available GPU backend; returns the backend name or CPU."""
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
        except TypeError:
            continue
        prefs.get_devices()
        devs = [d for d in prefs.devices if d.type == backend]
        if devs:
            for d in prefs.devices:
                d.use = d.type == backend
            scene.cycles.device = "GPU"
            return backend
    scene.cycles.device = "CPU"
    return "CPU"


def deg(x):
    return x * math.pi / 180.0


# --- scans ---------------------------------------------------------------------

def import_mesh(path):
    """Import GLB/GLTF/FBX/OBJ/PLY/STL and return one joined mesh object with its transform applied."""
    ext = os.path.splitext(path)[1].lower()
    if not os.path.isfile(path):
        fail(f"no such file: {path}")
    before = set(bpy.data.objects)
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=path)
    elif ext == ".stl":
        bpy.ops.wm.stl_import(filepath=path)
    else:
        fail(f"cannot import '{ext}', use glb, gltf, fbx, obj, ply or stl")
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH" and len(o.data.polygons)]
    if not meshes:
        fail(f"no mesh in {path}")
    for o in meshes:                       # clear parents (Alt+P, keep transform)
        m = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = m
        for md in list(o.modifiers):
            o.modifiers.remove(md)
        o.data = o.data.copy()
        o.data.transform(m)
        o.matrix_world.identity()
    for o in new:
        if o not in meshes:
            bpy.data.objects.remove(o, do_unlink=True)
    activate(meshes[0])
    for o in meshes:
        o.select_set(True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    if ob.data.shape_keys:
        ob.shape_key_clear()
    return ob


def mesh_arrays(ob):
    """World-space vertices, triangles and unit triangle normals of a mesh object."""
    me = ob.data
    me.calc_loop_triangles()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = transform(co.reshape(-1, 3), ob.matrix_world)
    tv = np.empty(len(me.loop_triangles) * 3, np.int64)
    me.loop_triangles.foreach_get("vertices", tv)
    tv = tv.reshape(-1, 3)
    n = np.cross(co[tv[:, 1]] - co[tv[:, 0]], co[tv[:, 2]] - co[tv[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return co, tv, n
