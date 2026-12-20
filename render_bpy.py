import json
import math
import os
import shutil
import sys

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector


# ============================================================
# HELPER KOMPATIBILITAS BLENDER 3.x / 4.x / 5.x
# ============================================================

def enable_nodes(datablock):
    if bpy.app.version < (5, 0, 0) or getattr(datablock, "node_tree", None) is None:
        datablock.use_nodes = True


def find_active_line(lines: list, t: float) -> dict:
    if t < lines[0]["start"]:
        return lines[0]
    for ln in lines:
        if ln["start"] <= t < ln["slot_end"]:
            return ln
    for ln in reversed(lines):
        if t >= ln["start"]:
            return ln
    return lines[0]


def set_tree_hidden(obj, hidden: bool):
    obj.hide_render = hidden
    obj.hide_viewport = hidden
    for ch_o in obj.children_recursive:
        ch_o.hide_render = hidden
        ch_o.hide_viewport = hidden


def hex_to_rgba(hx: str, alpha: float = 1.0) -> tuple:
    hx = hx.lstrip("#")
    r = int(hx[0:2], 16) / 255.0
    g = int(hx[2:4], 16) / 255.0
    b = int(hx[4:6], 16) / 255.0
    return (pow(r, 2.2), pow(g, 2.2), pow(b, 2.2), alpha)


def set_bsdf_input(bsdf, names, value):
    for n in names:
        if n in bsdf.inputs:
            bsdf.inputs[n].default_value = value
            return


def make_mat(name: str, color_hex: str, roughness=0.45, metallic=0.0, emit_hex=None, emit_strength=0.0, alpha=1.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    enable_nodes(mat)
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf_input(bsdf, ["Base Color"], hex_to_rgba(color_hex, 1.0))
    set_bsdf_input(bsdf, ["Roughness"], roughness)
    set_bsdf_input(bsdf, ["Metallic"], metallic)
    set_bsdf_input(bsdf, ["Alpha"], alpha)
    if emit_hex and emit_strength > 0:
        set_bsdf_input(bsdf, ["Emission Color", "Emission"], hex_to_rgba(emit_hex, 1.0))
        set_bsdf_input(bsdf, ["Emission Strength"], emit_strength)
    return mat


def make_image_mat(name: str, img_path: str, emit_strength: float = 1.4):
    mat = bpy.data.materials.new(name=name)
    enable_nodes(mat)
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.abspath(img_path), check_existing=True)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    elif "Emission" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission"])
    set_bsdf_input(bsdf, ["Emission Strength"], emit_strength)
    set_bsdf_input(bsdf, ["Roughness"], 0.35)
    return mat


def ensure_smooth(obj):
    if obj.type == "MESH" and obj.data and hasattr(obj.data, "polygons"):
        for p in obj.data.polygons:
            p.use_smooth = True


def make_col(name: str):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_to_col(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def set_col_visible(col, visible: bool):
    for obj in col.all_objects:
        obj.hide_render = not visible
        obj.hide_viewport = not visible


def make_empty(name: str, col, loc=(0, 0, 0), parent=None):
    emp = bpy.data.objects.new(name, None)
    emp.location = loc
    col.objects.link(emp)
    if parent:
        emp.parent = parent
    return emp


def add_prim(kind: str, name: str, col, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), mat=None, parent=None, smooth=True, **kwargs):
    if kind == "box":
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=kwargs.get("seg", 18), ring_count=kwargs.get("rings", 12), radius=0.5, location=(0, 0, 0))
    elif kind == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(vertices=kwargs.get("verts", 16), radius=0.5, depth=1.0, location=(0, 0, 0))
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=kwargs.get("verts", 16), radius1=kwargs.get("r1", 0.5), radius2=kwargs.get("r2", 0.0), depth=1.0, location=(0, 0, 0))
    elif kind == "plane":
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(major_segments=32, minor_segments=10, major_radius=kwargs.get("maj", 1.0), minor_radius=kwargs.get("min", 0.05), location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    link_to_col(obj, col)
    if parent:
        obj.parent = parent
    obj.location = loc
    obj.scale = scale
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    if smooth:
        ensure_smooth(obj)
    return obj


def make_sign_3d(name: str, col, loc, width: float, height: float, img_path: str, emit_strength: float = 1.4, backing_hex: str = "#111827", depth: float = 0.08):
    """Papan sign 3D dengan muka plane ber-UV penuh menghadap -Y (teks tidak terpotong/miring)."""
    grp = make_empty(name, col, loc=loc)
    m_back = make_mat(f"back_{name}", backing_hex, roughness=0.45, metallic=0.2)
    add_prim("box", f"{name}_frame", col, (0, depth * 0.5, 0), (width + 0.06, depth, height + 0.06), mat=m_back, parent=grp, smooth=False)
    m_face = make_image_mat(f"mat_{name}", img_path, emit_strength)
    add_prim("plane", f"{name}_face", col, (0, -0.005, 0), (width, height, 1.0), rot=(math.pi / 2, 0, 0), mat=m_face, parent=grp, smooth=False)
    return grp


def add_light(name: str, ltype: str, col, loc, energy=200.0, color="#ffffff", rot=(0, 0, 0), size=2.0):
    ld = bpy.data.lights.new(name=name, type=ltype)
    ld.energy = energy
    ld.color = hex_to_rgba(color)[:3]
    if ltype == "AREA":
        ld.size = size
    obj = bpy.data.objects.new(name=name, object_data=ld)
    obj.location = loc
    obj.rotation_euler = rot
    col.objects.link(obj)
    return obj


def aim_camera(cam_obj, pos, target, fov_deg=45.0, roll_rad=0.0):
    cam_obj.location = Vector(pos)
    direction = Vector(target) - cam_obj.location
    q = direction.to_track_quat("-Z", "Y")
    if abs(roll_rad) > 1e-4:
        q = q @ Quaternion((0.0, 0.0, 1.0), roll_rad)
    cam_obj.rotation_euler = q.to_euler()
    cam_obj.data.angle = math.radians(fov_deg)


def set_world_bg(scene, color_hex: str, strength: float):
    nt = scene.world.node_tree
    bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value = hex_to_rgba(color_hex, 1.0)
        bg.inputs[1].default_value = strength


def clamp(v, a, b):
    return max(a, min(b, v))


def lerp(a, b, t):
    return a + (b - a) * clamp(t, 0.0, 1.0)


def ease_out(t):
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 3


def ease_io(t):
    t = clamp(t, 0.0, 1.0)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


# ============================================================
# AUTO-LOADER .GLB + PEMBANGUN KARAKTER 3D ARTIKULASI (Z-UP)
# ============================================================

def try_load_glb_char(key: str, glb_path: str, col, target_height: float = 1.78):
    if not glb_path or not os.path.exists(glb_path):
        return None
    before = set(bpy.data.objects)
    try:
        bpy.ops.import_scene.gltf(filepath=os.path.abspath(glb_path))
    except Exception as exc:
        print(f"[WARN] Gagal import GLB {glb_path}: {exc}")
        return None

    imported = [o for o in bpy.data.objects if o not in before]
    if not imported:
        return None
    meshes = [o for o in imported if o.type == "MESH"]
    if not meshes:
        return None

    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    min_x, max_x = min(p.x for p in pts), max(p.x for p in pts)
    min_y, max_y = min(p.y for p in pts), max(p.y for p in pts)
    min_z, max_z = min(p.z for p in pts), max(p.z for p in pts)
    h = max(0.001, max_z - min_z)
    s = target_height / h

    root = make_empty(f"Char_{key}_GLB", col)
    inner = make_empty(f"Char_{key}_Inner", col, parent=root)
    for o in imported:
        link_to_col(o, col)
    for o in imported:
        if o.parent not in imported:
            o.parent = inner
    inner.scale = (s, s, s)
    inner.location = (-((min_x + max_x) / 2.0) * s, -((min_y + max_y) / 2.0) * s, -min_z * s)
    bpy.context.view_layer.update()

    rig = {
        "root": root, "is_glb": True, "waist": None, "head": None, "l_arm": None, "r_arm": None, "mouth": None,
        "arm": None, "arm_rot": None, "face_z": target_height * 0.93,
    }
    # Pose tulang hanya jika mesh benar-benar ter-skin ke armature (modifier ARMATURE).
    arm_obj = next((o for o in imported if o.type == "ARMATURE"), None)
    skinned = any(m.type == "ARMATURE" for o in meshes for m in o.modifiers)
    if arm_obj is not None and skinned:
        try:
            for pb in arm_obj.pose.bones:
                pb.rotation_mode = "QUATERNION"
            rig["arm"] = arm_obj
            rig["arm_rot"] = arm_obj.matrix_world.to_3x3().normalized()
            hb = arm_obj.pose.bones.get("Head")
            if hb is not None:
                head_w = arm_obj.matrix_world @ hb.bone.head_local
                rig["face_z"] = head_w.z + 0.17 * s
            print(f"[GLB] {key}: armature '{arm_obj.name}' dipakai untuk animasi (face_z={rig['face_z']:.2f})")
        except Exception as exc:
            print(f"[WARN] {key}: setup armature gagal ({exc}); karakter dianimasikan sebagai satu badan")
            rig["arm"] = None
    else:
        print(f"[GLB] {key}: mesh tanpa skin/armature, dianimasikan sebagai satu badan")
    print(f"[GLB] Berhasil memuat karakter kustom: {glb_path} (scale={s:.3f})")
    return rig


def rot3(rx: float = 0.0, ry: float = 0.0, rz: float = 0.0):
    """Rotasi 3x3 dalam frame karakter (urutan Y lalu X lalu Z): X = angguk/angkat lengan ke depan, Y = ayun ke samping, Z = putar kiri/kanan."""
    return Euler((rx, ry, rz), "YXZ").to_matrix()


def bone_pose(rig, name: str, r_char):
    """Putar tulang `name` dengan rotasi `r_char` (frame karakter) tanpa peduli orientasi sumbu tulang hasil import."""
    pb = rig["arm"].pose.bones.get(name)
    if pb is None:
        return
    rb = pb.bone.matrix_local.to_3x3().normalized()
    rf = rig["arm_rot"]
    ra = rf.inverted() @ r_char @ rf
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = (rb.inverted() @ ra @ rb).to_quaternion()


def pose_glb(rig, t: float, talking: float, arm_wave: float, bow: float, phase: float):
    """Idle + gestur bicara untuk karakter GLB (A-pose bawaan: lengan turun ~44 derajat lalu bergerak)."""
    for pb in rig["arm"].pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)

    nod = talking * 0.10 + math.sin(t * 1.9 + phase) * 0.035 + bow * 0.5
    turn = math.sin(t * 1.3 + phase) * 0.10
    bone_pose(rig, "Head", rot3(nod, 0.0, turn))

    g = clamp(arm_wave, 0.0, 1.0)
    hang = 0.77  # 44 derajat: dari A-pose ke lengan menggantung dekat badan
    sway = math.sin(t * 2.0 + phase) * 0.03
    beat = math.sin(t * 5.0 + phase)
    l_fwd = -(g * 0.30) + beat * 0.04 * g
    r_fwd = -(g * 0.95 + talking * 0.35) + beat * 0.12 * g
    bone_pose(rig, "L_Arm", rot3(l_fwd + sway, hang - g * 0.10, 0.0))
    bone_pose(rig, "R_Arm", rot3(r_fwd - sway, -(hang - g * 0.22), 0.0))


def build_stylized_char_3d(key: str, col):
    """Karakter 3D artikulasi penuh (menghadap -Y, berdiri di Z=0)."""
    presets = {
        "akbar":  {"skin": "#c98b63", "hair": "#14161d", "shirt": "#15171e", "pants": "#1e293b", "width": 1.0,  "height": 1.0,  "cap": True},
        "rijal":  {"skin": "#d6946b", "hair": "#181a20", "shirt": "#c7b18a", "pants": "#1f2937", "width": 1.06, "height": 0.98, "messy": True},
        "billy":  {"skin": "#c7936e", "hair": "#17181d", "shirt": "#262930", "pants": "#111827", "width": 1.24, "height": 1.0,  "glasses": True, "cup": True},
        "syifa":  {"skin": "#efc4a6", "hair": "#131418", "shirt": "#14161b", "pants": "#1f2937", "width": 0.88, "height": 0.95, "female": True},
        "satrio": {"skin": "#c9956e", "hair": "#1d1816", "shirt": "#134e3a", "inner": "#f2ede4", "pants": "#1e3a5f", "width": 1.02, "height": 1.04, "watch": True, "messy": True},
        "guard":  {"skin": "#d19b77", "hair": "#0f172a", "shirt": "#0f172a", "pants": "#090d14", "width": 1.12, "height": 1.06, "suit": True},
    }
    p = presets.get(key, presets["akbar"])
    w_s, h_s = p["width"], p["height"]

    m_skin = make_mat(f"skin_{key}", p["skin"], roughness=0.58)
    m_hair = make_mat(f"hair_{key}", p["hair"], roughness=0.48)
    m_shirt = make_mat(f"shirt_{key}", p["shirt"], roughness=0.62)
    m_pants = make_mat(f"pants_{key}", p["pants"], roughness=0.72)
    m_shoe = make_mat(f"shoe_{key}", "#0d1016", roughness=0.35, metallic=0.2)
    m_white = make_mat("eye_white", "#f8fafc", roughness=0.18)
    m_dark = make_mat("eye_dark", "#090b10", roughness=0.15)
    m_lip = make_mat(f"lip_{key}", "#d45c56" if p.get("female") else "#5e2a1e", roughness=0.42)

    root = make_empty(f"Char_{key}", col)
    for sx, nm in [(-0.12 * w_s, "L"), (0.12 * w_s, "R")]:
        add_prim("cyl", f"{key}_leg_{nm}", col, (sx, 0, 0.37 * h_s), (0.13 * w_s, 0.13, 0.68 * h_s), mat=m_pants, parent=root)
        add_prim("box", f"{key}_shoe_{nm}", col, (sx, -0.05, 0.055), (0.15 * w_s, 0.27, 0.10), mat=m_shoe, parent=root)

    waist = make_empty(f"{key}_waist", col, (0, 0, 0.71 * h_s), parent=root)
    add_prim("cyl", f"{key}_torso", col, (0, 0, 0.31 * h_s), (0.44 * w_s, 0.27 * w_s, 0.60 * h_s), mat=m_shirt, parent=waist)

    if p.get("inner"):
        m_in = make_mat(f"inner_{key}", p["inner"], roughness=0.65)
        add_prim("box", f"{key}_inner", col, (0, -0.115 * w_s, 0.32 * h_s), (0.18 * w_s, 0.07, 0.54 * h_s), mat=m_in, parent=waist)
    if p.get("suit"):
        add_prim("box", f"{key}_shirt_v", col, (0, -0.13 * w_s, 0.42 * h_s), (0.15 * w_s, 0.05, 0.34 * h_s), mat=m_white, parent=waist)
        add_prim("box", f"{key}_tie", col, (0, -0.155 * w_s, 0.38 * h_s), (0.045, 0.025, 0.32 * h_s), mat=make_mat("tie_red", "#dc2626", 0.35), parent=waist)

    l_arm = make_empty(f"{key}_armL", col, (-0.28 * w_s, 0, 0.54 * h_s), parent=waist)
    add_prim("cyl", f"{key}_sleeveL", col, (0, 0, -0.16 * h_s), (0.125, 0.125, 0.34 * h_s), mat=m_shirt, parent=l_arm)
    add_prim("sphere", f"{key}_handL", col, (0, 0, -0.35 * h_s), (0.11, 0.11, 0.11), mat=m_skin, parent=l_arm)

    r_arm = make_empty(f"{key}_armR", col, (0.28 * w_s, 0, 0.54 * h_s), parent=waist)
    add_prim("cyl", f"{key}_sleeveR", col, (0, 0, -0.16 * h_s), (0.125, 0.125, 0.34 * h_s), mat=m_shirt, parent=r_arm)
    add_prim("sphere", f"{key}_handR", col, (0, 0, -0.35 * h_s), (0.11, 0.11, 0.11), mat=m_skin, parent=r_arm)

    if p.get("watch"):
        m_gold = make_mat("watch_gold", "#f5d061", roughness=0.14, metallic=0.96, emit_hex="#fde68a", emit_strength=0.45)
        add_prim("torus", f"{key}_watch", col, (0, 0, -0.30 * h_s), (0.068, 0.068, 0.068), mat=m_gold, parent=l_arm, maj=1.0, min=0.22)

    if p.get("cup"):
        m_cup = make_mat("ice_cup", "#d6c3a8", roughness=0.22, alpha=0.85)
        m_straw = make_mat("straw_w", "#f1f5f9", roughness=0.35)
        cup = add_prim("cone", "billy_cup", col, (0.0, -0.16, -0.32 * h_s), (0.11, 0.11, 0.19), mat=m_cup, parent=r_arm, r1=0.65, r2=0.85)
        add_prim("cyl", "billy_straw", col, (0.0, 0.0, 0.62), (0.12, 0.12, 0.9), mat=m_straw, parent=cup)

    add_prim("cyl", f"{key}_neck", col, (0, 0, 0.64 * h_s), (0.12, 0.12, 0.14), mat=m_skin, parent=waist)
    head = make_empty(f"{key}_head", col, (0, 0, 0.72 * h_s), parent=waist)
    hx = 0.43 if p.get("glasses") else 0.39
    add_prim("sphere", f"{key}_cranium", col, (0, 0, 0.19), (hx, 0.38, 0.43), mat=m_skin, parent=head, seg=24, rings=16)
    for sx in [-hx * 0.50, hx * 0.50]:
        add_prim("sphere", f"{key}_ear", col, (sx, 0.01, 0.18), (0.075, 0.08, 0.11), mat=m_skin, parent=head)
    add_prim("sphere", f"{key}_nose", col, (0, -0.185, 0.155), (0.065, 0.07, 0.075), mat=m_skin, parent=head)
    for sx in [-0.08, 0.08]:
        add_prim("sphere", f"{key}_eyew", col, (sx, -0.158, 0.215), (0.082, 0.055, 0.082), mat=m_white, parent=head)
        add_prim("sphere", f"{key}_eyep", col, (sx, -0.184, 0.215), (0.048, 0.032, 0.052), mat=m_dark, parent=head)
        add_prim("sphere", f"{key}_eyeg", col, (sx - 0.014, -0.198, 0.228), (0.016, 0.01, 0.016), mat=make_mat("eyeglint", "#ffffff", emit_hex="#ffffff", emit_strength=2.0), parent=head)
        add_prim("box", f"{key}_brow", col, (sx, -0.172, 0.285), (0.095, 0.03, 0.024), mat=m_hair, parent=head)
    mouth = add_prim("box", f"{key}_mouth", col, (0, -0.176, 0.095), (0.115, 0.04, 0.032), mat=m_lip, parent=head)

    add_prim("sphere", f"{key}_hair_cap", col, (0, 0.025, 0.28), (hx * 1.08, 0.40, 0.30), mat=m_hair, parent=head, seg=22, rings=12)
    if p.get("messy"):
        for ox, oy, oz in [(-0.10, -0.12, 0.34), (0.0, -0.15, 0.35), (0.11, -0.11, 0.33)]:
            add_prim("sphere", f"{key}_tuft", col, (ox, oy, oz), (0.13, 0.12, 0.10), mat=m_hair, parent=head)
    if p.get("female"):
        add_prim("box", "syifa_longhair", col, (0, 0.09, -0.02), (0.44, 0.20, 0.56), mat=m_hair, parent=head)
        for sx in [-0.18, 0.18]:
            add_prim("cyl", "syifa_sidehair", col, (sx, -0.01, -0.04), (0.095, 0.10, 0.44), mat=m_hair, parent=head)
    if p.get("cap"):
        m_cap = make_mat("akbar_cap", "#191c24", roughness=0.58)
        add_prim("sphere", "akbar_cap_dome", col, (0, 0.01, 0.31), (0.43, 0.42, 0.26), mat=m_cap, parent=head)
        add_prim("box", "akbar_cap_brim", col, (0, -0.22, 0.285), (0.34, 0.22, 0.028), rot=(0.12, 0, 0), mat=m_cap, parent=head)
    if p.get("glasses"):
        m_gl = make_mat("billy_glasses", "#4a2b18", roughness=0.25, metallic=0.15)
        for sx in [-0.082, 0.082]:
            add_prim("torus", "gl_rim", col, (sx, -0.195, 0.215), (0.056, 0.056, 0.056), rot=(math.pi / 2, 0, 0), mat=m_gl, parent=head, maj=1.0, min=0.16)
        add_prim("box", "gl_bridge", col, (0, -0.195, 0.218), (0.055, 0.018, 0.018), mat=m_gl, parent=head)
    if p.get("suit"):
        m_shades = make_mat("guard_shades", "#030712", roughness=0.08, metallic=0.92)
        add_prim("box", f"{key}_shades", col, (0, -0.192, 0.218), (0.28, 0.05, 0.08), mat=m_shades, parent=head)

    return {"root": root, "is_glb": False, "waist": waist, "head": head, "l_arm": l_arm, "r_arm": r_arm, "mouth": mouth, "arm": None, "face_z": 1.64 * h_s}


def build_luxury_sedan_3d(name: str, col):
    g = make_empty(name, col)
    m_body = make_mat("car_body", "#0c111d", roughness=0.14, metallic=0.92)
    m_glass = make_mat("car_glass", "#1b2b48", roughness=0.06, metallic=0.88)
    m_chrome = make_mat("car_chrome", "#e2e8f0", roughness=0.1, metallic=0.98)
    m_tire = make_mat("car_tire", "#0a0c10", roughness=0.85)
    m_led = make_mat("car_led", "#e0f2fe", emit_hex="#bae6fd", emit_strength=6.5)
    m_tail = make_mat("car_tail", "#ef4444", emit_hex="#ef4444", emit_strength=4.5)
    m_hz = make_mat("car_hz", "#f59e0b", emit_hex="#f59e0b", emit_strength=5.5)

    add_prim("box", f"{name}_lower", col, (0, 0, 0.62), (2.05, 4.75, 0.68), mat=m_body, parent=g)
    add_prim("box", f"{name}_hood", col, (0, -1.45, 0.96), (1.92, 1.75, 0.26), rot=(0.08, 0, 0), mat=m_body, parent=g)
    add_prim("box", f"{name}_cabin", col, (0, 0.15, 1.28), (1.76, 2.25, 0.68), mat=m_glass, parent=g)
    add_prim("box", f"{name}_roof", col, (0, 0.18, 1.66), (1.80, 2.15, 0.13), mat=m_body, parent=g)
    add_prim("box", f"{name}_grille", col, (0, -2.39, 0.56), (0.88, 0.08, 0.34), mat=m_chrome, parent=g)
    add_prim("sphere", f"{name}_orn", col, (0, -2.26, 1.07), (0.09, 0.09, 0.09), mat=m_chrome, parent=g)
    for sx in [-0.72, 0.72]:
        add_prim("box", f"{name}_hl", col, (sx, -2.39, 0.74), (0.44, 0.08, 0.13), mat=m_led, parent=g)
        add_prim("box", f"{name}_tl", col, (sx, 2.39, 0.74), (0.50, 0.08, 0.13), mat=m_tail, parent=g)
    hazards = []
    for sx in [-0.94, 0.94]:
        hz = add_prim("sphere", f"{name}_hz", col, (sx, -2.38, 0.64), (0.14, 0.12, 0.12), mat=m_hz, parent=g)
        hazards.append(hz)
    wheels = []
    for wx, wy in [(-1.02, -1.5), (1.02, -1.5), (-1.02, 1.5), (1.02, 1.5)]:
        wg = make_empty(f"{name}_wg", col, (wx, wy, 0.38), parent=g)
        add_prim("cyl", f"{name}_tire", col, (0, 0, 0), (0.76, 0.76, 0.28), rot=(0, math.pi / 2, 0), mat=m_tire, parent=wg)
        add_prim("cyl", f"{name}_rim", col, (0, 0, 0), (0.46, 0.46, 0.31), rot=(0, math.pi / 2, 0), mat=m_chrome, parent=wg)
        wheels.append(wg)
    return {"root": g, "wheels": wheels, "hazards": hazards}


def build_motor_3d(name: str, col):
    g = make_empty(name, col)
    m_green = make_mat("ojol_green", "#059669", roughness=0.28, metallic=0.45)
    m_dark = make_mat("motor_dark", "#111827", roughness=0.72)
    m_chrome = make_mat("motor_chrome", "#e2e8f0", roughness=0.18, metallic=0.92)
    add_prim("box", f"{name}_body", col, (0, 0.05, 0.60), (0.58, 1.48, 0.60), mat=m_green, parent=g)
    add_prim("box", f"{name}_seat", col, (0, 0.22, 0.96), (0.52, 0.98, 0.18), mat=m_dark, parent=g)
    add_prim("box", f"{name}_front", col, (0, -0.62, 0.85), (0.64, 0.24, 0.82), rot=(-0.22, 0, 0), mat=m_green, parent=g)
    add_prim("cyl", f"{name}_bar", col, (0, -0.54, 1.30), (0.06, 0.06, 0.92), rot=(0, math.pi / 2, 0), mat=m_chrome, parent=g)
    add_prim("sphere", f"{name}_hl", col, (0, -0.78, 1.05), (0.24, 0.2, 0.24), mat=make_mat("motor_hl", "#fef08a", emit_hex="#fef08a", emit_strength=6.0), parent=g)
    wheels = []
    for wy in [-0.74, 0.74]:
        wg = make_empty(f"{name}_mw", col, (0, wy, 0.34), parent=g)
        add_prim("cyl", f"{name}_mt", col, (0, 0, 0), (0.66, 0.66, 0.16), rot=(0, math.pi / 2, 0), mat=m_dark, parent=wg)
        wheels.append(wg)
    return {"root": g, "wheels": wheels}


# ============================================================
# MAIN: BANGUN DUNIA 3D & RENDER FRAME-BY-FRAME
# ============================================================

def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    timeline_path, frames_dir, tex_dir = argv[0], argv[1], argv[2]
    data = json.loads(open(timeline_path, encoding="utf-8").read())

    width = int(data["width"])
    height = int(data["height"])
    fps = int(data["fps"])
    samples = int(data.get("samples", 10))
    jpeg_q = int(data.get("jpeg_quality", 90))
    total_frames = int(data["total_frames"])
    outro_start = float(data["outro_start"])
    render_fps = max(1, int(data.get("render_fps", fps)))
    step = max(1, int(round(fps / render_fps)))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.08
    scene.cycles.use_denoising = False
    if data.get("denoise", True):
        try:
            scene.cycles.use_denoising = True
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
        except Exception as exc:
            print(f"[WARN] Denoise tidak tersedia: {exc}")
            scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 1
    scene.cycles.transparent_max_bounces = 2
    scene.cycles.sample_clamp_indirect = 5.0
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = jpeg_q

    for vt in (data.get("view_transform", "Standard"), "Filmic"):
        try:
            scene.view_settings.view_transform = vt
            break
        except Exception:
            continue

    world = bpy.data.worlds.new("MainWorld")
    scene.world = world
    enable_nodes(world)

    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.clip_start = 0.1
    cam_data.clip_end = 120.0
    cam = bpy.data.objects.new("MainCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    c_cafe = make_col("Scene_Cafe")
    c_pickup = make_col("Scene_Pickup")
    c_chase = make_col("Scene_Chase")
    c_kosan = make_col("Scene_Kosan")
    c_right = make_col("Scene_SplitRight")
    c_outro = make_col("Scene_Outro")
    c_chars = make_col("Characters")
    face_base = float(data.get("face_light", 45.0))
    face_light = add_light("face_light", "AREA", c_chars, (0, -3, 2), energy=face_base, color="#fff1de", size=1.8)
    face_light.hide_render = True

    chars = {}
    for key in ("akbar", "rijal", "billy", "syifa", "satrio"):
        glb_p = data["characters"][key].get("glb", "")
        rig = try_load_glb_char(key, glb_p, c_chars)
        if rig is None:
            rig = build_stylized_char_3d(key, c_chars)
        chars[key] = rig

    # ---- SCENE 1: COFFEE SHOP 3D ----
    m_wood = make_mat("wood", "#5c351e", roughness=0.52)
    m_brick = make_mat("brick", "#45271d", roughness=0.88)
    add_prim("plane", "cafe_floor", c_cafe, (0, 0, 0), (16, 14, 1), mat=m_wood, smooth=False)
    add_prim("box", "cafe_wall", c_cafe, (0, 3.8, 3.6), (14, 0.3, 7.2), mat=m_brick, smooth=False)
    make_sign_3d("cafe_sign", c_cafe, (0.4, 3.55, 3.25), 3.0, 1.05, os.path.join(tex_dir, "sign_kopi.png"), 1.6, "#1c120a")
    add_prim("box", "cafe_table", c_cafe, (0, -0.55, 0.88), (5.8, 1.35, 0.14), mat=make_mat("table_top", "#6b3e24", roughness=0.38), smooth=False)
    for lx in [-2.2, 2.2]:
        add_prim("cyl", "cafe_tleg", c_cafe, (lx, -0.55, 0.44), (0.16, 0.16, 0.88), mat=make_mat("iron_leg", "#1c1917", metallic=0.7), smooth=True)
    m_cup_w = make_mat("cup_w", "#f8fafc", roughness=0.22)
    for cx in [-1.8, -0.6, 0.6, 1.8]:
        add_prim("cyl", "cafe_cup", c_cafe, (cx, -0.55, 1.08), (0.22, 0.22, 0.26), mat=m_cup_w)
    for lx in [-2.1, 0.0, 2.1]:
        add_prim("sphere", "cafe_bulb", c_cafe, (lx, 0.0, 3.65), (0.26, 0.26, 0.26), mat=make_mat("warm_bulb", "#fef08a", emit_hex="#fde68a", emit_strength=6.0))
        add_light(f"cafe_pl_{lx}", "POINT", c_cafe, (lx, -0.4, 3.3), energy=260.0, color="#ffd8a8")
    add_light("cafe_fill", "AREA", c_cafe, (0, -4.5, 3.6), energy=420.0, color="#ffedd5", rot=(1.1, 0, 0), size=4.5)

    # ---- SCENE 2: PICKUP MALAM 3D ----
    m_asph = make_mat("asphalt", "#19202c", roughness=0.34, metallic=0.2)
    add_prim("plane", "pk_road", c_pickup, (0, 6, 0), (14, 36, 1), mat=m_asph, smooth=False)
    for ry in range(-4, 24, 3):
        add_prim("plane", "pk_dash", c_pickup, (0, ry, 0.01), (0.22, 1.4, 1), mat=make_mat("dash_y", "#facc15", emit_hex="#facc15", emit_strength=1.2), smooth=False)
    for i in range(9):
        bh = 7.0 + (i % 4) * 3.5
        add_prim("box", f"pk_bld_{i}", c_pickup, (-10 + i * 2.5, 22 + (i % 3) * 2.5, bh / 2), (2.2, 2.6, bh), mat=make_mat(f"bld_{i}", "#111b2f", roughness=0.4, metallic=0.3), smooth=False)
    pk_motor = build_motor_3d("pk_motor", c_pickup)
    pk_motor["root"].location = (0.35, 0.3, 0)
    pk_motor["root"].rotation_euler = (0, 0, -0.6)
    pk_sedan = build_luxury_sedan_3d("pk_sedan", c_pickup)
    pk_sedan["root"].location = (-1.1, 10.5, 0)
    add_light("pk_key", "AREA", c_pickup, (2.2, -4.2, 4.5), energy=520.0, color="#dbeafe", rot=(1.0, 0, 0.3), size=4.0)
    add_light("pk_rim", "POINT", c_pickup, (-2.5, 2.0, 4.2), energy=360.0, color="#fde68a")

    # ---- SCENE 3: KEJAR-KEJARAN 3D ----
    add_prim("plane", "ch_road", c_chase, (0, 10, 0), (9.5, 50, 1), mat=m_asph, smooth=False)
    m_wall_c = make_mat("gang_wall", "#475569", roughness=0.88)
    for sx in [-4.5, 4.5]:
        add_prim("box", "ch_wall", c_chase, (sx, 10, 2.6), (1.0, 50, 5.2), mat=m_wall_c, smooth=False)
    chase_dashes = []
    m_y = make_mat("ch_dash_y", "#facc15", emit_hex="#facc15", emit_strength=1.5)
    for i in range(10):
        d_obj = add_prim("plane", f"ch_dash_{i}", c_chase, (0, -6 + i * 4.2, 0.015), (0.24, 1.8, 1), mat=m_y, smooth=False)
        chase_dashes.append(d_obj)
    chase_laundry = []
    l_cols = ["#ef4444", "#3b82f6", "#eab308", "#ec4899"]
    for i in range(5):
        lg = make_empty(f"ch_laundry_{i}", c_chase, (0, i * 6.5, 3.8))
        add_prim("cyl", "rope", c_chase, (0, 0, 0), (0.04, 0.04, 8.2), rot=(0, math.pi / 2, 0), mat=make_mat("rope_w", "#cbd5e1"), parent=lg)
        for c_i in range(3):
            add_prim("box", "cloth", c_chase, (-1.8 + c_i * 1.8, 0, -0.45), (0.72, 0.06, 0.90), mat=make_mat(f"cloth_{c_i}", l_cols[(i + c_i) % 4]), parent=lg, smooth=False)
        chase_laundry.append(lg)
    ch_motor = build_motor_3d("ch_motor", c_chase)
    ch_sedan = build_luxury_sedan_3d("ch_sedan", c_chase)
    add_light("ch_key", "AREA", c_chase, (1.5, -5.0, 4.4), energy=650.0, color="#e0f2fe", rot=(1.0, 0, 0.2), size=4.0)
    add_light("ch_rear", "POINT", c_chase, (0, 11.0, 4.5), energy=500.0, color="#fde68a")

    # ---- SCENE 4: KOSAN + KONVOI + 3 PENGAWAL 3D ----
    add_prim("plane", "ks_ground", c_kosan, (0, 0, 0), (26, 26, 1), mat=m_asph, smooth=False)
    add_prim("box", "ks_building", c_kosan, (-2.8, 3.4, 2.2), (3.8, 3.0, 4.4), mat=make_mat("kos_wall", "#64748b", roughness=0.82), smooth=False)
    add_prim("box", "ks_roof", c_kosan, (-2.8, 1.8, 2.75), (4.1, 1.4, 0.16), rot=(-0.22, 0, 0), mat=make_mat("kos_roof", "#334155", metallic=0.6), smooth=False)
    add_prim("box", "ks_door", c_kosan, (-3.4, 1.88, 1.05), (1.05, 0.12, 2.1), mat=make_mat("kos_door", "#4a2c18", roughness=0.72), smooth=False)
    add_prim("box", "ks_win", c_kosan, (-1.9, 1.88, 1.75), (0.95, 0.12, 0.95), mat=make_mat("kos_win", "#fde68a", emit_hex="#fde68a", emit_strength=2.2), smooth=False)
    add_prim("cyl", "ks_bucket", c_kosan, (-1.6, 1.5, 0.24), (0.42, 0.42, 0.48), mat=make_mat("ks_bucket", "#2563eb", roughness=0.32))
    make_sign_3d("ks_sign", c_kosan, (-2.8, 1.80, 3.55), 2.3, 0.80, os.path.join(tex_dir, "sign_kosan.png"), 1.3, "#991b1b")

    ks_sedan = build_luxury_sedan_3d("ks_sedan", c_kosan)
    ks_sedan["root"].location = (2.25, 2.8, 0)
    ks_sedan["root"].rotation_euler = (0, 0, 0.55)

    ks_guards = []
    for gx, gy in [(0.75, 0.95), (1.75, 0.65), (2.75, 0.95)]:
        bg = build_stylized_char_3d("guard", c_kosan)
        bg["root"].location = (gx, gy, 0)
        bg["root"].rotation_euler = (0, 0, 0.18)
        ks_guards.append(bg)

    ks_holo = make_sign_3d("ks_holo", c_kosan, (0.0, 0.6, 3.25), 2.9, 1.02, os.path.join(tex_dir, "sign_empire.png"), 2.4, "#1c1306", 0.06)
    ks_vn = make_sign_3d("ks_vn", c_kosan, (1.05, -0.5, 2.35), 1.55, 0.56, os.path.join(tex_dir, "sign_vn.png"), 2.2, "#052e16", 0.05)
    ks_key = add_light("ks_key", "AREA", c_kosan, (0.5, -4.8, 4.8), energy=720.0, color="#fef3c7", rot=(0.95, 0, 0), size=4.5)
    ks_rim = add_light("ks_rim", "POINT", c_kosan, (-0.2, 2.5, 4.8), energy=480.0, color="#fde047")

    # ---- SCENE 5 RIGHT: SPLIT STUDIO SATRIO + 5 BINTANG 3D ----
    add_prim("plane", "sr_floor", c_right, (0, 0, 0), (16, 16, 1), mat=make_mat("sr_emerald", "#064e3b", roughness=0.22, metallic=0.68), smooth=False)
    sr_stars = make_sign_3d("sr_stars", c_right, (0, 0.15, 2.75), 1.25, 0.46, os.path.join(tex_dir, "sign_stars.png"), 2.2, "#78350f", 0.06)
    sr_car = build_luxury_sedan_3d("sr_car", c_right)
    sr_car["root"].location = (0.3, 3.8, 0)
    sr_car["root"].rotation_euler = (0, 0, 0.55)
    add_light("sr_key", "AREA", c_right, (0, -4.2, 4.2), energy=620.0, color="#a7f3d0", rot=(1.0, 0, 0), size=3.8)
    add_light("sr_rim", "POINT", c_right, (1.5, 2.5, 4.2), energy=420.0, color="#34d399")

    # ---- SCENE 6: OUTRO RING 3D ----
    outro_ring = add_prim("torus", "outro_ring", c_outro, (0, 0, 0.2), (0.75, 0.75, 0.75), mat=make_mat("outro_gold", "#facc15", roughness=0.18, metallic=0.95, emit_hex="#ca8a04", emit_strength=1.5), maj=1.0, min=0.055)
    add_light("outro_key", "AREA", c_outro, (0, -4.5, 3.2), energy=450.0, color="#fef08a", rot=(1.1, 0, 0), size=3.5)

    def hide_all_scenes():
        for c in (c_cafe, c_pickup, c_chase, c_kosan, c_right, c_outro):
            set_col_visible(c, False)
        for rig in chars.values():
            set_tree_hidden(rig["root"], True)
        face_light.hide_render = True

    def show_char(key, loc, yaw=0.0, scale=1.0, talking=0.0, bow=0.0, arm_wave=0.0, t=0.0):
        rig = chars[key]
        root = rig["root"]
        set_tree_hidden(root, False)
        bob = math.sin(t * 2.6 + len(key)) * 0.018 + talking * 0.045
        root.location = (loc[0], loc[1], loc[2] + bob)
        root.rotation_euler = (0.0, 0.0, yaw)
        root.scale = (scale, scale, scale)
        rig["_loc"], rig["_yaw"], rig["_scale"] = loc, yaw, scale
        if rig["is_glb"]:
            if rig.get("arm") is not None:
                try:
                    pose_glb(rig, t, talking, arm_wave, bow, float(len(key)))
                except Exception as exc:
                    print(f"[WARN] Pose GLB {key} gagal ({exc}); lanjut tanpa pose tulang")
                    rig["arm"] = None
            else:
                root.rotation_euler = (math.sin(t * 1.7 + len(key)) * 0.02 + talking * 0.03, 0.0, yaw)
                root.scale = (scale, scale, scale * (1.0 + talking * 0.018))
        if not rig["is_glb"]:
            rig["waist"].rotation_euler = (bow, 0.0, math.sin(t * 2.0) * 0.025)
            rig["head"].rotation_euler = (talking * 0.14 + math.sin(t * 1.9) * 0.04, 0.0, math.sin(t * 1.3) * 0.08)
            rig["l_arm"].rotation_euler = (arm_wave * 0.45, 0.0, 0.08)
            rig["r_arm"].rotation_euler = (-arm_wave * 0.55 - talking * 0.25, 0.0, -0.08)
            rig["mouth"].scale = (0.115 + talking * 0.03, 0.04, 0.03 + talking * 0.09)

    def render_to(filepath: str, res_x: int, res_y: int):
        scene.render.resolution_x = res_x
        scene.render.resolution_y = res_y
        scene.render.filepath = filepath
        bpy.ops.render.render(write_still=True)

    def cam_shot(wide_pos, wide_look, wide_fov, spk, line, rel, roll=0.0, jitter=(0.0, 0.0, 0.0)):
        """Kamera sinematik: 'wide' (default adegan), 'medium', 'close', atau 'wide2close'/'wide2medium' (dorong masuk)."""
        kind = line.get("shot", "wide")
        rig = chars.get(spk)
        pos, look, fov = tuple(wide_pos), tuple(wide_look), wide_fov
        face_on = False
        ratio = 1.0
        if kind != "wide" and rig is not None and rig.get("_loc") is not None and not rig["root"].hide_render:
            loc, yaw, sc = rig["_loc"], rig["_yaw"], rig["_scale"]
            close = kind in ("close", "wide2close")
            fz = loc[2] + rig["face_z"] * sc
            ang = yaw + float(line.get("shot_ang", 0.0)) + lerp(-0.14, 0.14, ease_io(rel))
            dist = (1.75 if close else 3.1) * lerp(1.10, 0.96, ease_io(rel))
            tp = (loc[0] + math.sin(ang) * dist, loc[1] - math.cos(ang) * dist, fz + (0.04 if close else 0.10))
            tl = (loc[0], loc[1], fz - (0.05 if close else 0.42))
            tf = 38.0 if close else 44.0
            b = ease_io(rel / 0.55) if kind.startswith("wide2") else 1.0
            pos = tuple(lerp(a, c, b) for a, c in zip(pos, tp))
            look = tuple(lerp(a, c, b) for a, c in zip(look, tl))
            fov = lerp(fov, tf, b)
            face_on = b > 0.3
            ratio = (dist / 1.75) ** 2
        pos = (pos[0] + jitter[0], pos[1] + jitter[1], pos[2] + jitter[2])
        aim_camera(cam, pos, look, fov_deg=fov, roll_rad=roll)
        face_light.hide_render = not face_on
        if face_on:
            face_light.data.energy = face_base * ratio
            face_light.location = (pos[0], pos[1], pos[2] + 0.5)
            face_light.rotation_euler = (Vector(look) - face_light.location).to_track_quat("-Z", "Y").to_euler()

    lines = data["lines"]
    v_levels = data["voice_levels"]
    b_levels = data["bass_levels"]

    print(f"[BLENDER] Mulai render {total_frames} frame ({width}x{height} @ {fps}fps, {samples} samples Cycles CPU)...")
    last_key, last_f = None, 0
    for f in range(total_frames):
        t = f / fps
        vl = v_levels[min(f, len(v_levels) - 1)]
        bl = b_levels[min(f, len(b_levels) - 1)]

        key_f = "outro" if t >= outro_start else find_active_line(lines, t)["id"]
        if f > 0 and f % step != 0 and key_f == last_key:
            for suf in ("", "_L", "_R"):
                src = os.path.join(frames_dir, f"frame_{last_f:04d}{suf}.jpg")
                if os.path.exists(src):
                    shutil.copyfile(src, os.path.join(frames_dir, f"frame_{f:04d}{suf}.jpg"))
            continue
        last_key, last_f = key_f, f

        hide_all_scenes()
        if t >= outro_start:
            set_col_visible(c_outro, True)
            set_world_bg(scene, "#050811", 0.35)
            outro_ring.rotation_euler = (math.sin(t * 0.9) * 0.35, t * 0.65, t * 0.8)
            aim_camera(cam, (0, -5.2, 0.3), (0, 0, 0.2), fov_deg=44.0)
            render_to(os.path.join(frames_dir, f"frame_{f:04d}.jpg"), width, height)
            continue

        line = find_active_line(lines, t)
        sc = line["scene"]
        rel = clamp((t - line["start"]) / max(0.1, line["slot_end"] - line["start"]), 0.0, 1.0)
        spk = line["speaker"]

        if sc == "cafe":
            set_col_visible(c_cafe, True)
            set_world_bg(scene, "#1c100a", 0.4)
            pos_map = {
                "rijal":  (-1.85, 0.45, 0.0, -0.35),
                "syifa":  (-0.62, 0.55, 0.0, -0.10),
                "billy":  (0.62,  0.52, 0.0,  0.12),
                "akbar":  (1.85,  0.42, 0.0,  0.35),
            }
            for k, (px, py, pz, pyaw) in pos_map.items():
                show_char(k, (px, py, pz), yaw=pyaw, talking=vl if spk == k else 0.0, arm_wave=math.sin(t * 4.5) * 0.35 if spk == k else 0.0, t=t)
            tgt_x = pos_map.get(spk, pos_map["akbar"])[0]
            cam_shot((lerp(tgt_x * 0.3, tgt_x * 0.65, ease_io(rel)), -4.75, 2.05), (tgt_x * 0.72, 0.35, 1.48), 50.0, spk, line, rel)
            render_to(os.path.join(frames_dir, f"frame_{f:04d}.jpg"), width, height)

        elif sc == "pickup":
            set_col_visible(c_pickup, True)
            set_world_bg(scene, "#060c1a", 0.38)
            pk_sedan["root"].location = (-1.1, lerp(13.5, 7.2, ease_out(rel)), 0)
            show_char("satrio", (0.72, -0.25, 0.0), yaw=0.35, talking=vl if spk == "satrio" else 0.0, arm_wave=0.45, t=t)
            show_char("akbar", (-0.95, 0.15, 0.0), yaw=-0.45, t=t)
            cam_shot((lerp(1.4, -0.6, ease_io(rel)), -4.8, 1.75), (0.0, 0.5, 1.35), 52.0, spk, line, rel)
            render_to(os.path.join(frames_dir, f"frame_{f:04d}.jpg"), width, height)

        elif sc == "chase":
            set_col_visible(c_chase, True)
            set_world_bg(scene, "#090d1b", 0.32)
            sway = math.sin(t * 4.2) * 0.45
            bump = math.sin(t * 24) * 0.07 if line["id"] == "l07" else 0.02 * math.sin(t * 14)
            ch_motor["root"].location = (sway, 0.0, max(0.0, bump))
            ch_motor["root"].rotation_euler = (0, math.cos(t * 4.2) * 0.08, 0)
            for w in ch_motor["wheels"]:
                w.rotation_euler = (t * 20.0, 0, 0)
            ch_sedan["root"].location = (sway * 0.55, lerp(8.5, 5.4, ease_out(rel)), 0)
            for w in ch_sedan["wheels"]:
                w.rotation_euler = (t * 18.0, 0, 0)
            for hz in ch_sedan["hazards"]:
                hz.hide_render = (int(t * 5) % 2 == 1)
            for i, d_obj in enumerate(chase_dashes):
                d_obj.location = (0, -6.0 + ((i * 4.2 + t * 20.0) % 42.0), 0.015)
            for i, lg in enumerate(chase_laundry):
                set_tree_hidden(lg, line["id"] == "l07")
                lg.location = (0, -4.0 + ((i * 6.5 + t * 18.0) % 32.0), 3.8)
            show_char("satrio", (sway, -0.18, 0.65 + max(0.0, bump)), yaw=0.0, talking=vl if spk == "satrio" else 0.0, scale=0.88, t=t)
            show_char("akbar", (sway, 0.42, 0.72 + max(0.0, bump)), yaw=0.32, talking=vl if spk == "akbar" else 0.0, arm_wave=0.7 if line["id"] == "l07" else 0.0, scale=0.86, t=t)
            shake = math.sin(t * 45) * (0.14 if line["id"] == "l07" else 0.05) + bl * 0.08
            cam_shot((1.15 + sway * 0.4, -4.6, 2.05), (sway * 0.5, 1.8, 1.38), 56.0 + bl * 4.0, spk, line, rel, jitter=(shake, 0.0, shake))
            render_to(os.path.join(frames_dir, f"frame_{f:04d}.jpg"), width, height)

        elif sc in ("kosan_arrive", "ceo_delulu", "ceo_vn", "twist", "twist_satrio"):
            set_col_visible(c_kosan, True)
            is_delulu = sc in ("ceo_delulu", "ceo_vn")
            is_satrio = sc == "twist_satrio"
            set_world_bg(scene, "#3d2207" if is_delulu else ("#06261d" if is_satrio else "#08101f"), 0.55 if is_delulu else 0.40)
            ks_key.data.color = hex_to_rgba("#fde047" if is_delulu else ("#a7f3d0" if is_satrio else "#dbeafe"))[:3]
            ks_rim.data.color = hex_to_rgba("#f59e0b" if is_delulu else ("#10b981" if is_satrio else "#38bdf8"))[:3]

            bow = ease_out(rel * 2.2) * 1.35 if sc == "kosan_arrive" else (1.35 if is_delulu else (lerp(1.35, 0.25, rel * 2.0) if sc == "twist" else 0.6))
            for bg in ks_guards:
                bg["waist"].rotation_euler = (bow, 0.0, 0.0)
                bg["head"].rotation_euler = (0.18, 0.0, 0.0)

            set_tree_hidden(ks_holo, sc != "ceo_delulu")
            ks_holo.rotation_euler = (0, 0, math.sin(t * 1.4) * 0.22)
            ks_holo.location = (0.0, 0.6, 3.15 + math.sin(t * 2.5) * 0.1)
            set_tree_hidden(ks_vn, sc != "ceo_vn")

            if sc == "kosan_arrive":
                show_char("akbar", (-1.15, -0.35, 0.0), yaw=-0.18, t=t)
                show_char("satrio", (1.85, 1.35, 0.0), yaw=0.25, scale=0.95, t=t)
                cam_shot((lerp(-1.9, 0.35, ease_out(rel)), -6.2, 1.85), (0.35, 0.9, 1.4), 56.0 - bl * 3.0, spk, line, rel)
            elif sc == "ceo_delulu":
                show_char("akbar", (-0.15, -0.45, 0.0), yaw=0.0, scale=1.08, talking=vl, arm_wave=0.45, t=t)
                show_char("satrio", (2.5, 1.45, 0.0), yaw=0.3, scale=0.88, t=t)
                ang = lerp(-0.85, 0.85, ease_io(rel))
                cam_shot((math.sin(ang) * 4.8, -math.cos(ang) * 4.8, 1.75), (-0.1, -0.3, 1.48), 48.0 + bl * 4.0, spk, line, rel)
            elif sc == "ceo_vn":
                show_char("akbar", (-0.15, -0.45, 0.0), yaw=0.05, scale=1.08, talking=vl, arm_wave=0.3, t=t)
                show_char("satrio", (2.5, 1.45, 0.0), yaw=0.3, scale=0.88, t=t)
                cam_shot((0.4, lerp(-4.4, -3.5, rel), 1.85), (0.15, -0.4, 1.55), 46.0, spk, line, rel)
            elif sc == "twist":
                ax = lerp(-0.15, -1.75, ease_out(rel * 1.9))
                show_char("akbar", (ax, -0.25, 0.0), yaw=-0.35, scale=0.95, t=t)
                show_char("satrio", (lerp(1.65, 0.85, ease_out(rel * 1.6)), -0.55, 0.0), yaw=0.1, scale=1.04, t=t)
                cam_shot((lerp(-0.2, 0.9, ease_out(rel)), -5.2, 1.75), (lerp(0.0, 0.8, ease_out(rel)), -0.3, 1.42), 52.0, spk, line, rel, roll=math.sin(t * 50) * max(0.0, 1 - rel * 3.0) * 0.06)
            else:
                show_char("akbar", (-1.85, 0.35, 0.0), yaw=-0.45, scale=0.90, t=t)
                show_char("satrio", (0.75, -0.55, 0.0), yaw=0.0, scale=1.12, talking=vl, arm_wave=0.35, t=t)
                ang = lerp(0.55, -0.45, ease_io(rel))
                cam_shot((0.75 + math.sin(ang) * 4.2, -0.55 - math.cos(ang) * 4.2, 1.45), (0.75, -0.55, 1.48), 45.0 + bl * 3.0, spk, line, rel)
            render_to(os.path.join(frames_dir, f"frame_{f:04d}.jpg"), width, height)

        else:
            # SPLIT SCREEN 2 KAMERA 3D ASLI (KIRI: Akbar, KANAN: Satrio)
            set_col_visible(c_kosan, True)
            set_col_visible(c_right, False)
            set_tree_hidden(ks_holo, True)
            set_tree_hidden(ks_vn, True)
            set_world_bg(scene, "#12161f", 0.35)
            show_char("akbar", (-1.2, -0.35, 0.0), yaw=-0.12, scale=0.95, t=t)
            aim_camera(cam, (-1.2, -5.2, 1.55), (-1.2, -0.35, 1.25), fov_deg=58.0, roll_rad=-0.05)
            render_to(os.path.join(frames_dir, f"frame_{f:04d}_L.jpg"), width // 2, height)

            hide_all_scenes()
            set_col_visible(c_right, True)
            set_world_bg(scene, "#03261d", 0.45)
            sr_stars.rotation_euler = (0.0, math.sin(t * 2.2) * 0.16, 0.0)
            sr_stars.location = (0.0, 0.15, 2.7 + math.sin(t * 2.5) * 0.12)
            show_char("satrio", (0.0, -0.4, 0.0), yaw=0.0, scale=1.08, talking=vl if spk == "satrio" else 0.0, arm_wave=0.35, t=t)
            aim_camera(cam, (math.sin(t * 0.8) * 0.4, -5.6, 1.65), (0.0, -0.4, 1.45), fov_deg=60.0)
            render_to(os.path.join(frames_dir, f"frame_{f:04d}_R.jpg"), width - width // 2, height)

        if f % fps == 0:
            print(f"[BLENDER] Frame {f}/{total_frames} ({t:.1f}s)")

    print("[BLENDER] Semua frame 3D selesai dirender!")


if __name__ == "__main__":
    main()
