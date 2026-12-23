"""Rich stylized 3D props: Indonesian matic scooter, giant kuali, gas stove, LPG 3kg melon, rice cooker, oil stream, tools, steam."""
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector
from .compat import make_empty, make_mesh_obj, add_bevel, smooth_shade
from .materials import (
    make_pbr,
    make_emissive,
    make_golden_oil_mat,
    make_image_mat,
    make_steam_mat,
    make_aroma_steam_mat,
)


def _box_bm(sx, sy, sz, center=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    return bm


def _cyl_bm(r1, r2, depth, segs=24, center=(0, 0, 0), rot_x=0.0, rot_y=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    if rot_x:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(rot_x, 3, "X"), verts=bm.verts)
    if rot_y:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(rot_y, 3, "Y"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    return bm


def _sphere_bm(rx, ry=None, rz=None, segs=20, rings=12, center=(0, 0, 0)):
    if ry is None:
        ry = rx
    if rz is None:
        rz = rx
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    bmesh.ops.scale(bm, vec=(rx, ry, rz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    return bm


def _lathe_bm(profile, steps=32):
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0.0, z)) for r, z in profile]
    edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0.0, 0.0, 0.0), axis=(0.0, 0.0, 1.0), angle=math.tau, steps=steps)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _torus_bm(major_r, minor_r, maj_seg=28, min_seg=14):
    bm = bmesh.new()
    rings = []
    for i in range(maj_seg):
        a = math.tau * i / maj_seg
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(min_seg):
            b = math.tau * j / min_seg
            r = major_r + minor_r * math.cos(b)
            x = r * ca
            z = r * sa
            y = minor_r * math.sin(b)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for i in range(maj_seg):
        inext = (i + 1) % maj_seg
        for j in range(min_seg):
            jnext = (j + 1) % min_seg
            bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _uv_quad_bm(w, h, face_minus_y=True):
    """Vertical UV quad facing -Y (front) with proper right-side-up Pillow mapping."""
    bm = bmesh.new()
    hw, hh = w * 0.5, h * 0.5
    if face_minus_y:
        v0 = bm.verts.new((-hw, 0.0, -hh))
        v1 = bm.verts.new((hw, 0.0, -hh))
        v2 = bm.verts.new((hw, 0.0, hh))
        v3 = bm.verts.new((-hw, 0.0, hh))
    else:
        v0 = bm.verts.new((hw, 0.0, -hh))
        v1 = bm.verts.new((-hw, 0.0, -hh))
        v2 = bm.verts.new((-hw, 0.0, hh))
        v3 = bm.verts.new((hw, 0.0, hh))
    f = bm.faces.new((v0, v1, v2, v3))
    uv_layer = bm.loops.layers.uv.verify()
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(f.loops, uvs):
        loop[uv_layer].uv = uv
    return bm


def make_box(name, size, mat, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None, bevel=0.0):
    obj = make_mesh_obj(name, _box_bm(*size), mat, loc, rot, parent, col, smooth=(bevel > 0))
    if bevel > 0:
        add_bevel(obj, bevel, 2)
    return obj


def make_cyl(name, r1, r2, depth, mat, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None, segs=24):
    return make_mesh_obj(name, _cyl_bm(r1, r2, depth, segs=segs), mat, loc, rot, parent, col, smooth=True)


def make_sphere(name, rx, ry, rz, mat, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None, segs=18, rings=12):
    return make_mesh_obj(name, _sphere_bm(rx, ry, rz, segs, rings), mat, loc, rot, parent, col, smooth=True)


def make_uv_card(name, w, h, img_path, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None, alpha_blend=False, emission=0.25):
    mat = make_image_mat(f"Img_{Path(img_path).stem}", str(img_path), alpha_blend=alpha_blend, emission_strength=emission)
    return make_mesh_obj(name, _uv_quad_bm(w, h, True), mat, loc, rot, parent, col, smooth=False)


def build_scooter(name="Scooter", loc=(0, 0, 0), rot_z=0.0, body_color=(0.74, 0.12, 0.14), tex_dir=None, col=None):
    """
    Canonical Indonesian matic scooter facing -X (front wheel at X=-0.62, rear wheel at X=+0.62, bottom tires at Z=0.0).
    Camera at -Y sees left profile (CVT, air filter, kickstarter, drain bolt). Exhaust on +Y side & visible tip.
    """
    root = make_empty(name, loc=loc, rot=(0, 0, rot_z), col=col)
    m_paint = make_pbr("ScooterPaint", color=body_color, roughness=0.22, metallic=0.28, coat=0.95)
    m_dark = make_pbr("ScooterDarkPlastic", color=(0.08, 0.09, 0.11), roughness=0.48, noise_scale=24, noise_bump=0.04)
    m_tire = make_pbr("ScooterTire", color=(0.06, 0.06, 0.07), roughness=0.78)
    m_alloy = make_pbr("ScooterAlloy", color=(0.76, 0.78, 0.82), roughness=0.24, metallic=0.88)
    m_chrome = make_pbr("ScooterChrome", color=(0.88, 0.90, 0.92), roughness=0.14, metallic=0.96)
    m_seat = make_pbr("ScooterSeat", color=(0.11, 0.10, 0.11), roughness=0.56, noise_scale=30, noise_bump=0.05)
    m_red = make_pbr("ScooterShockRed", color=(0.88, 0.12, 0.12), roughness=0.3, metallic=0.35)
    m_head_off = make_emissive("HeadlightGlow", (1.0, 0.97, 0.84), strength=1.4)
    m_tail = make_emissive("TaillightGlow", (0.95, 0.12, 0.12), strength=1.8)

    wheels = []
    for label, wx in (("Front", -0.58), ("Rear", 0.56)):
        w_empty = make_empty(f"{name}_Wheel_{label}", loc=(wx, 0.0, 0.23), parent=root, col=col)
        # Tire (torus centered in XZ plane -> spins cleanly around Y)
        tire = make_mesh_obj(f"{name}_Tire_{label}", _torus_bm(0.175, 0.060, 28, 12), m_tire, parent=w_empty, col=col)
        # Rim hub & 5 spokes
        make_cyl(f"{name}_Hub_{label}", 0.052, 0.052, 0.10, m_alloy, rot=(math.pi * 0.5, 0, 0), parent=w_empty, col=col, segs=18)
        make_mesh_obj(f"{name}_RimRing_{label}", _torus_bm(0.132, 0.015, 24, 10), m_alloy, parent=w_empty, col=col)
        for sp in range(5):
            a = math.tau * sp / 5.0
            spoke = make_box(f"{name}_Spoke_{label}_{sp}", (0.125, 0.022, 0.018), m_alloy, loc=(math.cos(a) * 0.072, 0.0, math.sin(a) * 0.072), rot=(0, -a, 0), parent=w_empty, col=col)
        wheels.append(w_empty)

    # Front fork tubes + fender
    for sy in (-0.085, 0.085):
        make_cyl(f"{name}_Fork_{sy:.2f}", 0.020, 0.022, 0.54, m_alloy, loc=(-0.50, sy, 0.45), rot=(0, math.radians(-18), 0), parent=root, col=col)
    fender = make_sphere(f"{name}_FrontFender", 0.24, 0.10, 0.08, m_paint, loc=(-0.58, 0.0, 0.43), rot=(0, math.radians(-12), 0), parent=root, col=col)

    # Front body apron / cowl
    make_box(f"{name}_FrontApron", (0.26, 0.34, 0.56), m_paint, loc=(-0.40, 0.0, 0.66), rot=(0, math.radians(-18), 0), parent=root, col=col, bevel=0.05)
    make_box(f"{name}_InnerShield", (0.12, 0.30, 0.48), m_dark, loc=(-0.31, 0.0, 0.62), rot=(0, math.radians(-14), 0), parent=root, col=col, bevel=0.02)
    # Headlight fairing & glowing lens
    make_box(f"{name}_HeadCowl", (0.24, 0.30, 0.19), m_paint, loc=(-0.34, 0.0, 0.99), rot=(0, math.radians(-8), 0), parent=root, col=col, bevel=0.04)
    headlight = make_sphere(f"{name}_Headlight", 0.05, 0.11, 0.06, m_head_off, loc=(-0.47, 0.0, 0.98), parent=root, col=col)
    # Dark sporty mini windshield visor
    make_box(f"{name}_Visor", (0.04, 0.22, 0.18), m_dark, loc=(-0.39, 0.0, 1.11), rot=(0, math.radians(-28), 0), parent=root, col=col, bevel=0.01)

    # Handlebars, rubber grips & mirrors
    make_cyl(f"{name}_HandleBar", 0.018, 0.018, 0.66, m_dark, loc=(-0.27, 0.0, 1.03), rot=(math.pi * 0.5, 0, 0), parent=root, col=col)
    for sy in (-0.30, 0.30):
        make_cyl(f"{name}_Grip_{sy:.2f}", 0.023, 0.023, 0.13, m_tire, loc=(-0.26, sy, 1.03), rot=(math.pi * 0.5, 0, 0), parent=root, col=col)
        make_cyl(f"{name}_MirrorStem_{sy:.2f}", 0.008, 0.008, 0.19, m_dark, loc=(-0.28, sy * 0.72, 1.14), rot=(math.radians(18 if sy > 0 else -18), math.radians(-10), 0), parent=root, col=col)
        make_box(f"{name}_Mirror_{sy:.2f}", (0.03, 0.11, 0.075), m_dark, loc=(-0.30, sy * 0.85, 1.24), parent=root, col=col, bevel=0.015)

    # Flat footboard & lower frame skirt
    make_box(f"{name}_Floorboard", (0.48, 0.34, 0.08), m_dark, loc=(-0.05, 0.0, 0.28), parent=root, col=col, bevel=0.02)
    make_box(f"{name}_LowerBelly", (0.50, 0.30, 0.10), m_paint, loc=(-0.04, 0.0, 0.22), parent=root, col=col, bevel=0.02)

    # Mid-rear painted body panels & tail
    make_box(f"{name}_MidBody", (0.64, 0.35, 0.30), m_paint, loc=(0.35, 0.0, 0.58), rot=(0, math.radians(-8), 0), parent=root, col=col, bevel=0.06)
    make_box(f"{name}_RearTail", (0.34, 0.26, 0.16), m_paint, loc=(0.66, 0.0, 0.67), rot=(0, math.radians(-14), 0), parent=root, col=col, bevel=0.04)
    make_sphere(f"{name}_Taillight", 0.04, 0.095, 0.05, m_tail, loc=(0.82, 0.0, 0.66), parent=root, col=col)

    # Contoured seat + silver pillion grab rail
    make_box(f"{name}_Seat", (0.62, 0.29, 0.13), m_seat, loc=(0.34, 0.0, 0.76), rot=(0, math.radians(-6), 0), parent=root, col=col, bevel=0.045)
    make_box(f"{name}_GrabRail", (0.18, 0.26, 0.035), m_alloy, loc=(0.69, 0.0, 0.80), rot=(0, math.radians(-12), 0), parent=root, col=col, bevel=0.01)

    # Rear fender + license plate "B 5824 RST"
    make_box(f"{name}_RearFender", (0.06, 0.16, 0.26), m_dark, loc=(0.79, 0.0, 0.49), rot=(0, math.radians(24), 0), parent=root, col=col, bevel=0.01)
    if tex_dir and (Path(tex_dir) / "plate_b5824rst.png").exists():
        make_uv_card(f"{name}_Plate", 0.22, 0.09, Path(tex_dir) / "plate_b5824rst.png", loc=(0.84, 0.0, 0.50), rot=(math.radians(24), 0, math.pi * 0.5), parent=root, col=col, emission=0.1)

    # Left-side engine details (-Y side, visible to camera!): CVT housing, air filter box, shock spring, drain bolt
    make_box(f"{name}_CVT", (0.48, 0.10, 0.17), m_alloy, loc=(0.34, -0.145, 0.28), rot=(0, math.radians(4), 0), parent=root, col=col, bevel=0.03)
    make_box(f"{name}_AirFilterBox", (0.28, 0.10, 0.15), m_dark, loc=(0.38, -0.155, 0.44), parent=root, col=col, bevel=0.02)
    make_cyl(f"{name}_ShockSpring", 0.036, 0.036, 0.28, m_red, loc=(0.56, -0.135, 0.40), rot=(0, math.radians(-18), 0), parent=root, col=col)
    # Oil sump + drain bolt on lower belly/left side for super clear workshop reveal!
    make_box(f"{name}_EngineSump", (0.24, 0.20, 0.14), m_alloy, loc=(0.18, -0.05, 0.24), parent=root, col=col, bevel=0.02)
    drain_bolt = make_cyl(f"{name}_DrainBolt", 0.022, 0.022, 0.04, m_chrome, loc=(0.20, -0.15, 0.19), rot=(math.pi * 0.5, 0, 0), parent=root, col=col, segs=6)

    # Exhaust pipe on +Y side (and visible rear tip)
    make_cyl(f"{name}_Exhaust", 0.048, 0.042, 0.56, m_dark, loc=(0.52, 0.18, 0.28), rot=(0, math.radians(78), 0), parent=root, col=col)
    make_cyl(f"{name}_ExhaustTip", 0.036, 0.030, 0.08, m_chrome, loc=(0.81, 0.18, 0.34), rot=(0, math.radians(78), 0), parent=root, col=col)
    make_cyl(f"{name}_SideStand", 0.012, 0.012, 0.24, m_dark, loc=(0.06, -0.19, 0.12), rot=(math.radians(24), math.radians(15), 0), parent=root, col=col)

    return {
        "root": root,
        "wheels": wheels,
        "headlight": headlight,
        "drain_bolt": drain_bolt,
        "exhaust_tip_world_offset": Vector((0.85, 0.18, 0.35)),
    }


def build_kuali(name="GiantKuali", loc=(0, 0, 0), radius=0.92, height=0.28, with_oil=True, col=None):
    """Lathe-revolved giant Indonesian cast-iron wok (kuali) with riveted handles and golden cooking oil."""
    root = make_empty(name, loc=loc, col=col)
    m_iron = make_pbr("CastIronKuali", color=(0.11, 0.11, 0.12), roughness=0.34, metallic=0.82, noise_scale=18, noise_bump=0.06)
    m_rim = make_pbr("KualiRimSteel", color=(0.46, 0.48, 0.50), roughness=0.28, metallic=0.92)

    # Outer + inner thick lathe bowl profile
    profile = [(0.02, 0.0)]
    for i in range(1, 10):
        t = i / 9.0
        r = 0.02 + radius * math.sin(t * math.pi * 0.5)
        z = height * (1.0 - math.cos(t * math.pi * 0.5))
        profile.append((r, z))
    # Rolled rim lip
    profile.append((radius + 0.045, height + 0.015))
    profile.append((radius + 0.045, height + 0.040))
    profile.append((radius - 0.02, height + 0.022))
    # Inner bottom
    for i in range(8, -1, -1):
        t = i / 9.0
        r = max(0.02, (radius - 0.04) * math.sin(t * math.pi * 0.5))
        z = 0.032 + (height - 0.02) * (1.0 - math.cos(t * math.pi * 0.5))
        profile.append((r, z))

    bowl = make_mesh_obj(f"{name}_Bowl", _lathe_bm(profile, steps=36), m_iron, parent=root, col=col, smooth=True)

    # Ear handles left & right
    for sx in (-1.0, 1.0):
        handle = make_mesh_obj(f"{name}_Handle_{sx:.0f}", _torus_bm(0.11, 0.022, 18, 10), m_rim, loc=(sx * (radius + 0.06), 0.0, height + 0.02), rot=(math.radians(60), math.radians(90 * sx), 0), parent=root, col=col)

    oil_obj = None
    if with_oil:
        m_oil = make_golden_oil_mat()
        oil_obj = make_cyl(f"{name}_OilPool", radius * 0.72, radius * 0.72, 0.018, m_oil, loc=(0.0, 0.0, 0.095), parent=root, col=col, segs=32)

    return {"root": root, "bowl": bowl, "oil": oil_obj}


def build_stove_and_gas(name="StoveSetup", loc=(0, 0, 0), col=None):
    """Low heavy-duty gas stove burner stand + blue-orange gas flame + LPG 3kg green melon cylinder + hose."""
    root = make_empty(name, loc=loc, col=col)
    m_steel = make_pbr("StoveSteel", color=(0.56, 0.58, 0.62), roughness=0.32, metallic=0.86)
    m_grate = make_pbr("StoveGrate", color=(0.09, 0.09, 0.10), roughness=0.58, metallic=0.6)
    m_knob = make_pbr("StoveKnob", color=(0.82, 0.22, 0.18), roughness=0.35)
    m_lpg = make_pbr("LPGMelonGreen", color=(0.24, 0.56, 0.24), roughness=0.28, metallic=0.18, coat=0.55)
    m_red_reg = make_pbr("RegulatorRed", color=(0.86, 0.14, 0.14), roughness=0.34)
    m_hose = make_pbr("GasHose", color=(0.14, 0.14, 0.16), roughness=0.65)
    m_flame_blue = make_emissive("GasFlameBlue", (0.16, 0.66, 1.0), strength=5.5)
    m_flame_orange = make_emissive("GasFlameOrange", (1.0, 0.52, 0.10), strength=4.2)

    # Low stove stand frame (top at Z=0.18 so kuali sits cleanly on top)
    make_box(f"{name}_Base", (1.16, 0.86, 0.13), m_steel, loc=(0.0, 0.0, 0.075), parent=root, col=col, bevel=0.02)
    for sx in (-0.52, 0.52):
        for sy in (-0.36, 0.36):
            make_cyl(f"{name}_Foot_{sx:.2f}_{sy:.2f}", 0.035, 0.035, 0.04, m_grate, loc=(sx, sy, 0.02), parent=root, col=col)
    # Grate arms supporting kuali
    for a_deg in (0, 60, 120, 180, 240, 300):
        a = math.radians(a_deg)
        make_box(f"{name}_Grate_{a_deg}", (0.48, 0.035, 0.05), m_grate, loc=(math.cos(a) * 0.28, math.sin(a) * 0.28, 0.165), rot=(0, 0, a), parent=root, col=col)
    # Burner ring
    make_mesh_obj(f"{name}_BurnerRing", _torus_bm(0.24, 0.028, 28, 10), m_grate, loc=(0.0, 0.0, 0.148), rot=(math.pi * 0.5, 0, 0), parent=root, col=col)
    # Rotatable stove knob on front (-Y)
    knob = make_box(f"{name}_Knob", (0.09, 0.05, 0.035), m_knob, loc=(0.38, -0.445, 0.085), parent=root, col=col, bevel=0.008)

    # Ring of animated flame tongues
    flames_root = make_empty(f"{name}_Flames", loc=(0.0, 0.0, 0.165), parent=root, col=col)
    for i in range(14):
        a = math.tau * i / 14.0
        r = 0.245
        mat = m_flame_blue if i % 3 != 0 else m_flame_orange
        make_cyl(f"{name}_Flame_{i}", 0.036, 0.004, 0.12 if i % 3 != 0 else 0.15, mat, loc=(math.cos(a) * r, math.sin(a) * r, 0.055), rot=(math.sin(a) * 0.35, -math.cos(a) * 0.35, 0), parent=flames_root, col=col, segs=10)

    # LPG 3kg green melon gas cylinder beside stove at (-1.12, 0.15, 0.0)
    lpg_root = make_empty(f"{name}_LPG3kg", loc=(-1.12, 0.15, 0.0), parent=root, col=col)
    lpg_prof = [
        (0.11, 0.0), (0.14, 0.04), (0.16, 0.14), (0.175, 0.24),
        (0.16, 0.34), (0.11, 0.41), (0.055, 0.44), (0.055, 0.47), (0.02, 0.47)
    ]
    make_mesh_obj(f"{name}_LPG_Body", _lathe_bm(lpg_prof, 28), m_lpg, parent=lpg_root, col=col)
    make_mesh_obj(f"{name}_LPG_Collar", _torus_bm(0.105, 0.015, 22, 8), m_lpg, loc=(0, 0, 0.50), rot=(math.pi * 0.5, 0, 0), parent=lpg_root, col=col)
    make_cyl(f"{name}_LPG_Valve", 0.032, 0.032, 0.06, m_steel, loc=(0, 0, 0.49), parent=lpg_root, col=col)
    make_box(f"{name}_LPG_Reg", (0.09, 0.09, 0.06), m_red_reg, loc=(0.01, 0.0, 0.525), parent=lpg_root, col=col, bevel=0.01)

    # Curved gas hose connecting LPG regulator to stove side
    curve_data = bpy.data.curves.new(f"{name}_HoseCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.014
    curve_data.bevel_resolution = 4
    sp = curve_data.splines.new("BEZIER")
    pts = [(-1.05, 0.15, 0.52), (-0.82, 0.18, 0.18), (-0.64, 0.12, 0.08), (-0.54, 0.05, 0.09)]
    sp.bezier_points.add(len(pts) - 1)
    for i, co in enumerate(pts):
        bp = sp.bezier_points[i]
        bp.co = co
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    hose_obj = bpy.data.objects.new(f"{name}_Hose", curve_data)
    hose_obj.data.materials.append(m_hose)
    hose_obj.parent = root
    (col or bpy.context.scene.collection).objects.link(hose_obj)

    return {"root": root, "flames": flames_root, "knob": knob, "lpg": lpg_root}


def build_rice_cooker(name="RiceCooker", loc=(1.15, 1.85, 0.86), col=None):
    root = make_empty(name, loc=loc, col=col)
    m_body = make_pbr("RCBody", color=(0.94, 0.92, 0.88), roughness=0.26, coat=0.6)
    m_trim = make_pbr("RCTrim", color=(0.76, 0.24, 0.30), roughness=0.32)
    m_steel = make_pbr("RCSteel", color=(0.82, 0.84, 0.86), roughness=0.22, metallic=0.88)
    m_led = make_emissive("RCWarmLED", (1.0, 0.42, 0.12), strength=3.8)
    make_cyl(f"{name}_Body", 0.19, 0.18, 0.24, m_body, loc=(0, 0, 0.12), parent=root, col=col)
    make_cyl(f"{name}_Band", 0.192, 0.192, 0.05, m_trim, loc=(0, 0, 0.18), parent=root, col=col)
    make_sphere(f"{name}_Lid", 0.185, 0.185, 0.075, m_steel, loc=(0, 0, 0.24), parent=root, col=col)
    make_box(f"{name}_Handle", (0.14, 0.04, 0.04), m_body, loc=(0, 0, 0.32), parent=root, col=col, bevel=0.01)
    # Keyhole-like front switch panel
    make_box(f"{name}_Panel", (0.10, 0.03, 0.09), m_trim, loc=(0, -0.18, 0.10), parent=root, col=col, bevel=0.008)
    make_sphere(f"{name}_LED", 0.014, 0.01, 0.014, m_led, loc=(0, -0.198, 0.125), parent=root, col=col)
    return root


def build_key(name="ScooterKey", loc=(0, 0, 0), parent=None, col=None):
    root = make_empty(name, loc=loc, parent=parent, col=col)
    m_fob = make_pbr("KeyFob", color=(0.12, 0.14, 0.18), roughness=0.4)
    m_metal = make_pbr("KeyMetal", color=(0.86, 0.86, 0.88), roughness=0.18, metallic=0.95)
    m_tag = make_pbr("KeyTag", color=(0.94, 0.72, 0.14), roughness=0.35)
    make_box(f"{name}_Fob", (0.045, 0.018, 0.065), m_fob, parent=root, col=col, bevel=0.006)
    make_box(f"{name}_Blade", (0.012, 0.005, 0.068), m_metal, loc=(0, 0, -0.062), parent=root, col=col)
    make_sphere(f"{name}_Tag", 0.025, 0.008, 0.03, m_tag, loc=(0.03, 0, 0.055), parent=root, col=col)
    return root


def build_sutil(name="Sutil", loc=(0, 0, 0), parent=None, col=None):
    root = make_empty(name, loc=loc, parent=parent, col=col)
    m_wood = make_pbr("SutilWood", color=(0.56, 0.34, 0.16), roughness=0.58)
    m_steel = make_pbr("SutilSteel", color=(0.82, 0.84, 0.86), roughness=0.20, metallic=0.94)
    make_cyl(f"{name}_Handle", 0.018, 0.016, 0.24, m_wood, loc=(0, 0, 0.12), parent=root, col=col)
    make_cyl(f"{name}_Shaft", 0.009, 0.009, 0.24, m_steel, loc=(0, 0, 0.34), parent=root, col=col)
    make_box(f"{name}_Blade", (0.11, 0.008, 0.13), m_steel, loc=(0, -0.015, 0.50), rot=(math.radians(18), 0, 0), parent=root, col=col, bevel=0.003)
    return root


def build_oil_bottle(name="OilBottle", loc=(0, 0, 0), parent=None, col=None):
    root = make_empty(name, loc=loc, parent=parent, col=col)
    m_oil = make_golden_oil_mat("BottleOil")
    m_cap = make_pbr("BottleCap", color=(0.86, 0.20, 0.16), roughness=0.32)
    m_lbl = make_pbr("BottleLabel", color=(0.98, 0.90, 0.52), roughness=0.45)
    make_cyl(f"{name}_Body", 0.072, 0.070, 0.22, m_oil, loc=(0, 0, 0.11), parent=root, col=col)
    make_cyl(f"{name}_Neck", 0.068, 0.025, 0.08, m_oil, loc=(0, 0, 0.26), parent=root, col=col)
    make_cyl(f"{name}_Cap", 0.028, 0.028, 0.036, m_cap, loc=(0, 0, 0.315), parent=root, col=col)
    make_cyl(f"{name}_Label", 0.073, 0.073, 0.09, m_lbl, loc=(0, 0, 0.11), parent=root, col=col)
    return root


def build_wrench(name="Wrench", loc=(0, 0, 0), parent=None, col=None):
    root = make_empty(name, loc=loc, parent=parent, col=col)
    m_steel = make_pbr("WrenchSteel", color=(0.76, 0.79, 0.84), roughness=0.22, metallic=0.92)
    make_box(f"{name}_Shaft", (0.28, 0.012, 0.032), m_steel, parent=root, col=col, bevel=0.004)
    make_mesh_obj(f"{name}_Jaw", _torus_bm(0.036, 0.012, 18, 8), m_steel, loc=(0.145, 0.0, 0.0), rot=(0, 0, 0), parent=root, col=col)
    return root


def build_drain_pan(name="DrainPan", loc=(0, 0, 0), col=None):
    """Wide mechanic oil drain pan filled with shimmering golden-brown oil & animated pour stream."""
    root = make_empty(name, loc=loc, col=col)
    m_pan = make_pbr("DrainPanPlastic", color=(0.14, 0.16, 0.20), roughness=0.42)
    m_oil = make_golden_oil_mat("DrainGoldenOil")
    prof = [(0.02, 0.0), (0.24, 0.0), (0.31, 0.13), (0.33, 0.14), (0.29, 0.14), (0.22, 0.025), (0.02, 0.025)]
    make_mesh_obj(f"{name}_Bowl", _lathe_bm(prof, 28), m_pan, parent=root, col=col)
    pool = make_cyl(f"{name}_Pool", 0.26, 0.26, 0.02, m_oil, loc=(0, 0, 0.045), parent=root, col=col)
    stream = make_cyl(f"{name}_Stream", 0.018, 0.026, 0.34, m_oil, loc=(0, 0, 0.23), parent=root, col=col)
    return {"root": root, "pool": pool, "stream": stream}


def build_crispy_filter(name="CrispyFilter", loc=(0, 0, 0), tex_dir=None, col=None):
    root = make_empty(name, loc=loc, col=col)
    m_frame = make_pbr("FilterFrame", color=(0.16, 0.14, 0.12), roughness=0.55)
    m_core = make_pbr("CrispyFilterFallback", color=(0.74, 0.44, 0.12), roughness=0.72)
    make_box(f"{name}_Outer", (0.28, 0.055, 0.19), m_frame, loc=(0, 0, 0.095), parent=root, col=col, bevel=0.012)
    make_box(f"{name}_Pleats", (0.23, 0.060, 0.14), m_core, loc=(0, 0, 0.095), parent=root, col=col)
    img_p = Path(tex_dir) / "filter_crispy.png" if tex_dir else None
    if img_p and img_p.exists():
        make_uv_card(f"{name}_FaceF", 0.23, 0.14, img_p, loc=(0, -0.033, 0.095), rot=(0, 0, 0), parent=root, col=col, emission=0.14)
        make_uv_card(f"{name}_FaceB", 0.23, 0.14, img_p, loc=(0, 0.033, 0.095), rot=(0, 0, math.pi), parent=root, col=col, emission=0.14)
    return root


def build_lightbulb(name="IdeaBulb", loc=(0, 0, 0), col=None):
    root = make_empty(name, loc=loc, col=col)
    m_glass = make_emissive("BulbGlow", (1.0, 0.90, 0.38), strength=6.5)
    m_base = make_pbr("BulbBase", color=(0.56, 0.58, 0.62), roughness=0.3, metallic=0.88)
    make_sphere(f"{name}_Glass", 0.105, 0.105, 0.115, m_glass, loc=(0, 0, 0.12), parent=root, col=col)
    make_cyl(f"{name}_Base", 0.048, 0.055, 0.06, m_base, loc=(0, 0, 0.0), parent=root, col=col)
    # Cute radiating rays
    for a_deg in (-65, -25, 15, 55, 95, 135, 175):
        a = math.radians(a_deg)
        make_box(f"{name}_Ray_{a_deg}", (0.08, 0.016, 0.016), m_glass, loc=(math.cos(a) * 0.19, 0, 0.12 + math.sin(a) * 0.19), rot=(0, -a, 0), parent=root, col=col)
    return root


def build_steam_cluster(name="Steam", loc=(0, 0, 0), count=8, spread=0.55, aroma=False, col=None):
    root = make_empty(name, loc=loc, col=col)
    mat = make_aroma_steam_mat() if aroma else make_steam_mat()
    puffs = []
    for i in range(count):
        ang = i * 2.399
        r = (0.12 + (i % 4) * 0.12) * spread
        px = math.cos(ang) * r
        py = math.sin(ang) * r * 0.7
        pz = i * 0.14
        rad = 0.055 + (i % 3) * 0.022
        p = make_sphere(f"{name}_Puff_{i}", rad, rad * 0.85, rad * 0.9, mat, loc=(px, py, pz), parent=root, col=col, segs=12, rings=8)
        puffs.append((p, px, py, pz, rad))
    return puffs


def animate_steam_cluster(puffs, frame_start, frame_end, rise=0.85, phase_speed=0.06):
    """Smooth continuous rising puffy steam loop across frame range."""
    step = 1  # tiap frame: asap tidak "meluncur balik" saat loop
    for idx, (obj, bx, by, bz, base_r) in enumerate(puffs):
        for f in range(frame_start, frame_end + 1, step):
            cyc = ((f * phase_speed) + idx * 0.27) % 1.0
            obj.location = (
                bx + math.sin(f * 0.08 + idx) * 0.07,
                by + math.cos(f * 0.07 + idx) * 0.05,
                bz + cyc * rise,
            )
            sc = max(0.001, math.sin(cyc * math.pi) * 1.3)  # muncul & hilang halus
            obj.scale = (sc, sc, sc)
            obj.keyframe_insert("location", frame=f)
            obj.keyframe_insert("scale", frame=f)
