"""Rich procedural PBR materials & image-textured materials (Blender 3.6 - 4.5 safe)."""
from pathlib import Path
import bpy
from .compat import set_bsdf_input, set_mat_alpha_mode

_CACHE = {}


def clear_cache():
    _CACHE.clear()


def _new_mat(name):
    if name in _CACHE and _CACHE[name].name in bpy.data.materials:
        return _CACHE[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (450, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (120, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    _CACHE[name] = mat
    return mat


def make_pbr(name, color=(0.8, 0.8, 0.8), roughness=0.5, metallic=0.0, coat=0.0, emission=None, emission_strength=0.0, alpha=1.0, specular=0.5, noise_scale=0.0, noise_bump=0.0):
    if name in _CACHE and _CACHE[name].name in bpy.data.materials:
        return _CACHE[name]
    mat = _new_mat(name)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    set_bsdf_input(bsdf, "Base Color", (*color[:3], 1.0))
    set_bsdf_input(bsdf, "Roughness", roughness)
    set_bsdf_input(bsdf, "Metallic", metallic)
    set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), coat)
    set_bsdf_input(bsdf, ("Coat Roughness", "Clearcoat Roughness"), 0.08)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), specular)
    if emission is not None and emission_strength > 0.0:
        set_bsdf_input(bsdf, ("Emission Color", "Emission"), (*emission[:3], 1.0))
        set_bsdf_input(bsdf, "Emission Strength", emission_strength)
    if alpha < 0.999:
        set_bsdf_input(bsdf, "Alpha", alpha)
        set_mat_alpha_mode(mat, "BLEND")
    if noise_scale > 0.0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-680, 0)
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.location = (-460, 0)
        nz.inputs["Scale"].default_value = noise_scale
        nz.inputs["Detail"].default_value = 2.0
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        # Subtle color breakup
        mix = nt.nodes.new("ShaderNodeMix" if "ShaderNodeMix" in dir(bpy.types) else "ShaderNodeMixRGB")
        mix.location = (-180, 120)
        if mix.bl_idname == "ShaderNodeMix":
            mix.data_type = "RGBA"
            mix.inputs["Factor"].default_value = 0.14
            mix.inputs[6].default_value = (*color[:3], 1.0)
            mix.inputs[7].default_value = (color[0] * 0.78, color[1] * 0.78, color[2] * 0.78, 1.0)
            nt.links.new(nz.outputs["Fac"], mix.inputs["Factor"])
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            mix.inputs["Fac"].default_value = 0.16
            mix.inputs["Color1"].default_value = (*color[:3], 1.0)
            mix.inputs["Color2"].default_value = (color[0] * 0.78, color[1] * 0.78, color[2] * 0.78, 1.0)
            nt.links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])
        if noise_bump > 0.0:
            bump = nt.nodes.new("ShaderNodeBump")
            bump.location = (-160, -180)
            bump.inputs["Strength"].default_value = noise_bump
            nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_tile_mat(name, col_a, col_b, grout=(0.68, 0.70, 0.66), scale=4.0, roughness=0.22, mortar=0.03):
    if name in _CACHE and _CACHE[name].name in bpy.data.materials:
        return _CACHE[name]
    mat = _new_mat(name)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Color1"].default_value = (*col_a, 1.0)
    brick.inputs["Color2"].default_value = (*col_b, 1.0)
    brick.inputs["Mortar"].default_value = (*grout, 1.0)
    brick.inputs["Scale"].default_value = scale
    brick.inputs["Mortar Size"].default_value = mortar
    brick.inputs["Mortar Smooth"].default_value = 0.1
    brick.inputs["Row Height"].default_value = 0.5
    brick.inputs["Brick Width"].default_value = 0.5
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    set_bsdf_input(bsdf, "Roughness", roughness)
    set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), 0.25)
    return mat


def make_checker_tile_mat(name, col_a, col_b, scale=3.2, roughness=0.26):
    if name in _CACHE and _CACHE[name].name in bpy.data.materials:
        return _CACHE[name]
    mat = _new_mat(name)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    chk = nt.nodes.new("ShaderNodeTexChecker")
    chk.inputs["Color1"].default_value = (*col_a, 1.0)
    chk.inputs["Color2"].default_value = (*col_b, 1.0)
    chk.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs["Object"], chk.inputs["Vector"])
    nt.links.new(chk.outputs["Color"], bsdf.inputs["Base Color"])
    set_bsdf_input(bsdf, "Roughness", roughness)
    set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), 0.22)
    return mat


def make_image_mat(name, img_path: str, alpha_blend=False, emission_strength=0.0, roughness=0.45):
    if name in _CACHE and _CACHE[name].name in bpy.data.materials:
        return _CACHE[name]
    mat = _new_mat(name)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-360, 0)
    tex.extension = "CLIP"
    p = Path(img_path)
    if p.exists():
        img = bpy.data.images.load(str(p), check_existing=True)
        img.alpha_mode = "STRAIGHT"
        tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if emission_strength > 0.0:
        for sock_nm in ("Emission Color", "Emission"):
            if sock_nm in bsdf.inputs:
                nt.links.new(tex.outputs["Color"], bsdf.inputs[sock_nm])
                break
        set_bsdf_input(bsdf, "Emission Strength", emission_strength)
    if alpha_blend:
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        set_mat_alpha_mode(mat, "BLEND")
    set_bsdf_input(bsdf, "Roughness", roughness)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.12)
    return mat


def make_emissive(name, color, strength=4.0, alpha=1.0):
    if name in _CACHE and _CACHE[name].name in bpy.data.materials:
        return _CACHE[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color[:3], 1.0)
    em.inputs["Strength"].default_value = strength
    if alpha < 0.999:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mx = nt.nodes.new("ShaderNodeMixShader")
        mx.inputs["Fac"].default_value = alpha
        nt.links.new(tr.outputs["BSDF"], mx.inputs[1])
        nt.links.new(em.outputs["Emission"], mx.inputs[2])
        nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
        set_mat_alpha_mode(mat, "BLEND")
    else:
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    _CACHE[name] = mat
    return mat


def make_golden_oil_mat(name="GoldenOil"):
    return make_pbr(
        name,
        color=(0.86, 0.56, 0.08),
        roughness=0.06,
        metallic=0.05,
        coat=1.0,
        emission=(0.95, 0.60, 0.10),
        emission_strength=0.45,
        specular=0.95,
        noise_scale=9.0,
        noise_bump=0.08,
    )


def make_steam_mat(name="SteamPuff", alpha=0.38):
    return make_emissive(name, (0.97, 0.96, 0.93), strength=1.15, alpha=alpha)


def make_aroma_steam_mat(name="AromaSmoke", alpha=0.44):
    return make_emissive(name, (1.0, 0.94, 0.78), strength=1.25, alpha=alpha)
