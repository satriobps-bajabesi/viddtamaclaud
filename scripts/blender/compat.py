"""Blender 3.6 - 4.5 compatibility helpers for safe headless rendering."""
import math
import bpy
import bmesh


def blender_version():
    return bpy.app.version


def set_bsdf_input(bsdf, names, value):
    """Safely assign a Principled BSDF input across Blender 3.x and 4.x socket renames."""
    if isinstance(names, str):
        names = (names,)
    for nm in names:
        sock = bsdf.inputs.get(nm)
        if sock is None:
            continue
        try:
            # Handle float vs RGBA mismatches (e.g. Specular Tint in 3.x vs 4.x)
            if hasattr(sock, "type") and sock.type == "RGBA" and isinstance(value, (int, float)):
                sock.default_value = (float(value), float(value), float(value), 1.0)
            elif hasattr(sock, "type") and sock.type == "RGBA" and len(value) == 3:
                sock.default_value = (float(value[0]), float(value[1]), float(value[2]), 1.0)
            elif hasattr(sock, "type") and sock.type == "VALUE" and isinstance(value, (tuple, list)):
                sock.default_value = float(value[0])
            else:
                sock.default_value = value
            return True
        except Exception:
            continue
    return False


def smooth_shade(obj):
    if obj is None or obj.type != "MESH" or obj.data is None:
        return
    mesh = obj.data
    try:
        vals = [True] * len(mesh.polygons)
        if vals:
            mesh.polygons.foreach_set("use_smooth", vals)
            mesh.update()
    except Exception:
        for p in mesh.polygons:
            p.use_smooth = True


def add_bevel(obj, width=0.015, segments=1):
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = 1
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(32.0)
    mod.harden_normals = False
    return mod


def set_mat_alpha_mode(mat, mode="BLEND"):
    """Support transparency cleanly on both Blender 3.6-4.1 and 4.2+ EEVEE_NEXT."""
    if hasattr(mat, "blend_method"):
        try:
            mat.blend_method = mode
        except Exception:
            pass
    if hasattr(mat, "shadow_method"):
        try:
            mat.shadow_method = "NONE" if mode != "OPAQUE" else "OPAQUE"
        except Exception:
            pass
    if hasattr(mat, "surface_render_method"):
        try:
            mat.surface_render_method = "BLENDED" if mode == "BLEND" else "DITHERED"
        except Exception:
            pass


def link_to_collection(obj, col=None):
    target = col or bpy.context.scene.collection
    if obj.name not in target.objects:
        target.objects.link(obj)
    # Remove from any other collection to keep hierarchy tidy
    for c in list(obj.users_collection):
        if c != target:
            c.objects.unlink(obj)
    return obj


def make_empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None):
    em = bpy.data.objects.new(name, None)
    em.location = loc
    em.rotation_euler = rot
    if parent is not None:
        em.parent = parent
    return link_to_collection(em, col)


def make_mesh_obj(name, bm, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None, smooth=True):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    link_to_collection(obj, col)
    if smooth:
        smooth_shade(obj)
    return obj


def set_linear_or_bezier(obj, mode="BEZIER"):
    """Safely tweak action fcurves across Blender 3.6 - 4.5 (handles slotted actions gracefully)."""
    try:
        ad = obj.animation_data
        if ad and ad.action and hasattr(ad.action, "fcurves"):
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = mode
    except Exception:
        pass


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    return scene


def pick_engine(requested="auto"):
    available = list(bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys())
    if requested == "cycles":
        return "CYCLES"
    if requested == "eevee":
        if "BLENDER_EEVEE_NEXT" in available:
            return "BLENDER_EEVEE_NEXT"
        if "BLENDER_EEVEE" in available:
            return "BLENDER_EEVEE"
        return "CYCLES"
    # auto: prefer BLENDER_EEVEE (3.6-4.1) or BLENDER_EEVEE_NEXT (4.2+)
    if "BLENDER_EEVEE" in available:
        return "BLENDER_EEVEE"
    if "BLENDER_EEVEE_NEXT" in available:
        return "BLENDER_EEVEE_NEXT"
    return "CYCLES"


def configure_render(scene, width=720, height=1280, fps=24, engine="auto", samples=16):
    chosen = pick_engine(engine)
    scene.render.engine = chosen
    scene.render.resolution_x = int(width)
    scene.render.resolution_y = int(height)
    scene.render.resolution_percentage = 100
    scene.render.fps = int(fps)
    scene.render.fps_base = 1.0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 0
    scene.render.use_motion_blur = False
    scene.render.film_transparent = False
    scene.render.use_persistent_data = True
    scene.render.threads_mode = "AUTO"

    if chosen in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        ev = scene.eevee
        for prop, val in [
            ("taa_render_samples", max(4, min(int(samples), 12))),
            ("taa_samples", 4),
            ("use_soft_shadows", False),
            ("use_gtao", False),
            ("use_bloom", False),
            ("use_ssr", False),
            ("use_motion_blur", False),
            ("use_shadow_high_bitdepth", False),
            ("use_raytracing", False),
            ("shadow_ray_count", 1),
            ("shadow_step_count", 2),
            ("shadow_cube_size", "512"),
            ("shadow_cascade_size", "512"),
            ("shadow_resolution_scale", 0.5),
            ("use_overscan", False),
            ("use_volumetric_lights", False),
            ("use_volumetric_shadows", False),
        ]:
            if hasattr(ev, prop):
                try:
                    setattr(ev, prop, val)
                except Exception:
                    pass
    else:
        cy = scene.cycles
        cy.device = "CPU"
        cy.samples = max(4, int(samples))
        cy.use_adaptive_sampling = True
        if hasattr(cy, "adaptive_threshold"):
            cy.adaptive_threshold = 0.12
        cy.max_bounces = 1
        cy.diffuse_bounces = 1
        cy.glossy_bounces = 0
        cy.transmission_bounces = 0
        cy.transparent_max_bounces = 2
        cy.volume_bounces = 0
        if hasattr(cy, "sample_clamp_direct"):
            cy.sample_clamp_direct = 8.0
        if hasattr(cy, "sample_clamp_indirect"):
            cy.sample_clamp_indirect = 2.0
        cy.use_denoising = False
        scene.render.threads_mode = "AUTO"

    # Bright vivid color management (AgX in 4.0+, Filmic in 3.x)
    vs = scene.view_settings
    for vt in ("AgX", "Filmic", "Standard"):
        try:
            vs.view_transform = vt
            break
        except Exception:
            continue
    for lk in ("AgX - Medium High Contrast", "Medium High Contrast", "None"):
        try:
            vs.look = lk
            break
        except Exception:
            continue
    vs.exposure = 0.15
    vs.gamma = 1.0
    return chosen


def point_at(obj, target):
    """Rotate camera or light so its local -Z aims cleanly at target (Blender standard)."""
    from mathutils import Vector
    direction = Vector(target) - obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    obj.rotation_euler = rot_quat.to_euler()
