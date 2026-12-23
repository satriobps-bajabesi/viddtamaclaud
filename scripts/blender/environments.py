"""4 rich, enclosed, atmospheric Indonesian 3D diorama environments (NO blank backgrounds!)."""
import math
from pathlib import Path
import bpy
from .compat import make_empty, point_at, set_bsdf_input
from .materials import (
    make_pbr,
    make_tile_mat,
    make_checker_tile_mat,
    make_emissive,
    make_image_mat,
)
from .props import make_box, make_cyl, make_sphere, make_uv_card, build_rice_cooker


def set_world_color(scene, color=(0.35, 0.42, 0.56), strength=0.65):
    world = bpy.data.worlds.new("SceneWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*color, 1.0)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def set_world_sky_gradient(scene, horizon_col=(0.98, 0.90, 0.76), zenith_col=(0.24, 0.54, 0.90), strength=1.15):
    world = bpy.data.worlds.new("SkyWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*horizon_col, 1.0)
    ramp.color_ramp.elements[1].position = 0.48
    ramp.color_ramp.elements[1].color = (*zenith_col, 1.0)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_light(name, ltype, loc, energy, color=(1, 1, 1), size=1.0, target=None, rot=(0, 0, 0), col=None):
    ldata = bpy.data.lights.new(name=name, type=ltype)
    ldata.energy = energy
    ldata.color = color
    if ltype == "AREA" and hasattr(ldata, "size"):
        ldata.size = size
    elif ltype == "POINT" and hasattr(ldata, "shadow_soft_size"):
        ldata.shadow_soft_size = size
    elif ltype == "SUN" and hasattr(ldata, "angle"):
        ldata.angle = math.radians(size)
    obj = bpy.data.objects.new(name, ldata)
    obj.location = loc
    obj.rotation_euler = rot
    (col or bpy.context.scene.collection).objects.link(obj)
    if target is not None:
        point_at(obj, target)
    return obj


def build_kitchen_env(scene, tex_dir: Path, warm_morning=False, col=None):
    """
    Full enclosed Indonesian kitchen diorama at early dawn (05:30) or warmer morning (Scene 6).
    Center cooking stage on floor: (0.0, 0.35, 0.0) so scooter+kuali+Restu frame cleanly in 9:16!
    """
    root = make_empty("Env_Kitchen", col=col)
    if warm_morning:
        set_world_color(scene, (0.58, 0.56, 0.52), strength=0.72)
    else:
        set_world_color(scene, (0.28, 0.36, 0.54), strength=0.58)

    m_floor = make_checker_tile_mat("KitchenFloor", (0.86, 0.83, 0.74), (0.64, 0.74, 0.66), scale=2.8, roughness=0.28)
    m_tile_wall = make_tile_mat("KitchenBacksplash", (0.88, 0.91, 0.86), (0.76, 0.85, 0.79), grout=(0.56, 0.60, 0.56), scale=4.2, roughness=0.20)
    m_wall_cream = make_pbr("KitchenPlaster", color=(0.94, 0.90, 0.79), roughness=0.76, noise_scale=8, noise_bump=0.04)
    m_wall_mint = make_pbr("KitchenMintWall", color=(0.76, 0.86, 0.78), roughness=0.76, noise_scale=8, noise_bump=0.03)
    m_wood = make_pbr("KitchenWood", color=(0.50, 0.30, 0.16), roughness=0.52, noise_scale=12, noise_bump=0.05)
    m_wood_dark = make_pbr("KitchenWoodDark", color=(0.32, 0.18, 0.10), roughness=0.56)
    m_granite = make_pbr("CounterGranite", color=(0.32, 0.34, 0.35), roughness=0.26, coat=0.45, noise_scale=32, noise_bump=0.04)
    m_steel = make_pbr("KitchenSteel", color=(0.78, 0.80, 0.82), roughness=0.22, metallic=0.92)
    m_ceil = make_pbr("KitchenCeiling", color=(0.95, 0.94, 0.90), roughness=0.88)
    m_fridge = make_pbr("FridgeMint", color=(0.68, 0.84, 0.80), roughness=0.24, coat=0.75)

    # Room shell (enclosed on all sides so zero void!)
    make_box("K_Floor", (8.4, 7.6, 0.1), m_floor, loc=(0, -0.3, -0.05), parent=root, col=col)
    make_box("K_Ceiling", (8.4, 7.6, 0.1), m_ceil, loc=(0, -0.3, 3.35), parent=root, col=col)
    # Back wall (split backsplash + plaster)
    make_box("K_BackLow", (7.4, 0.14, 1.55), m_tile_wall, loc=(0, 2.55, 0.775), parent=root, col=col)
    make_box("K_BackHigh", (7.4, 0.14, 1.85), m_wall_cream, loc=(0, 2.55, 2.45), parent=root, col=col)
    # Right wall + doorway opening illusion
    make_box("K_RightWall", (0.14, 7.2, 3.4), m_wall_cream, loc=(3.05, -0.3, 1.7), parent=root, col=col)
    make_box("K_DoorFrame", (0.18, 1.15, 2.25), m_wood_dark, loc=(2.95, 1.15, 1.12), parent=root, col=col)
    make_box("K_DoorVoid", (0.06, 0.98, 2.12), make_pbr("HallDark", (0.14, 0.16, 0.22), 0.9), loc=(2.98, 1.15, 1.06), parent=root, col=col)
    # Left wall with real framed dawn window
    make_box("K_LeftWallBack", (0.14, 2.0, 3.4), m_wall_mint, loc=(-2.95, 2.0, 1.7), parent=root, col=col)
    make_box("K_LeftWallFront", (0.14, 3.4, 3.4), m_wall_mint, loc=(-2.95, -2.0, 1.7), parent=root, col=col)
    make_box("K_LeftWallBot", (0.14, 1.6, 1.15), m_wall_mint, loc=(-2.95, 0.3, 0.575), parent=root, col=col)
    make_box("K_LeftWallTop", (0.14, 1.6, 0.95), m_wall_mint, loc=(-2.95, 0.3, 2.85), parent=root, col=col)
    # Window frame + cross mullions
    make_box("K_WinSill", (0.28, 1.65, 0.08), m_wood, loc=(-2.90, 0.3, 1.14), parent=root, col=col, bevel=0.01)
    make_box("K_WinMullionV", (0.06, 0.06, 1.25), m_wood_dark, loc=(-2.96, 0.3, 1.76), parent=root, col=col)
    make_box("K_WinMullionH", (0.06, 1.50, 0.06), m_wood_dark, loc=(-2.96, 0.3, 1.76), parent=root, col=col)
    # Dawn sky plane outside window (+X normal -> rot_z = +90 deg)
    sky_p = tex_dir / "sky_dawn.png"
    if sky_p.exists():
        make_uv_card("K_WindowSky", 3.4, 2.2, sky_p, loc=(-3.65, 0.35, 1.78), rot=(0, 0, math.pi * 0.5), parent=root, col=col, emission=1.15 if not warm_morning else 1.55)
    # Front bounce wall behind camera
    make_box("K_BounceFront", (8.0, 0.14, 3.4), m_wall_cream, loc=(0, -4.1, 1.7), parent=root, col=col)

    # Back kitchen counter & cabinets (Y = 2.02)
    make_box("K_LowerCab", (4.5, 0.72, 0.82), m_wood, loc=(-0.15, 2.08, 0.41), parent=root, col=col, bevel=0.02)
    make_box("K_CounterTop", (4.65, 0.80, 0.07), m_granite, loc=(-0.15, 2.08, 0.855), parent=root, col=col, bevel=0.015)
    # Cabinet door grooves + silver handles
    for cx in (-1.85, -1.0, -0.15, 0.70, 1.55):
        make_box(f"K_CabDoor_{cx:.2f}", (0.76, 0.04, 0.68), m_wood_dark, loc=(cx, 1.71, 0.41), parent=root, col=col, bevel=0.01)
        make_box(f"K_CabPull_{cx:.2f}", (0.14, 0.03, 0.022), m_steel, loc=(cx, 1.675, 0.60), parent=root, col=col)

    # Upper cabinets
    make_box("K_UpperCabL", (1.55, 0.44, 0.72), m_wood, loc=(-1.35, 2.26, 2.24), parent=root, col=col, bevel=0.02)
    make_box("K_UpperCabR", (1.40, 0.44, 0.72), m_wood, loc=(1.32, 2.26, 2.24), parent=root, col=col, bevel=0.02)

    # Sink & faucet on left counter
    make_box("K_SinkBasin", (0.68, 0.48, 0.05), m_steel, loc=(-1.35, 2.02, 0.885), parent=root, col=col, bevel=0.01)
    make_cyl("K_Faucet", 0.022, 0.022, 0.28, m_steel, loc=(-1.35, 2.25, 1.02), parent=root, col=col)
    make_box("K_FaucetSpout", (0.04, 0.16, 0.03), m_steel, loc=(-1.35, 2.18, 1.15), parent=root, col=col)

    # Rice cooker right on counter (prominent for Scene 2 gag!)
    rc = build_rice_cooker("K_RiceCooker", loc=(1.05, 1.98, 0.89), col=col)
    rc.parent = root

    # Spice jars & mugs & hanging rack on backsplash
    make_box("K_HangRail", (1.45, 0.035, 0.035), m_steel, loc=(-0.05, 2.43, 1.48), parent=root, col=col)
    for i, hx in enumerate((-0.55, -0.25, 0.08, 0.36)):
        make_cyl(f"K_HangItem_{i}", 0.012, 0.012, 0.28, m_steel, loc=(hx, 2.42, 1.32), parent=root, col=col)
        make_sphere(f"K_HangBowl_{i}", 0.055 if i % 2 == 0 else 0.04, 0.025, 0.06, m_steel if i < 2 else m_wood, loc=(hx, 2.41, 1.17), parent=root, col=col)
    for i, (jx, jc) in enumerate([(-0.48, (0.94, 0.72, 0.14)), (-0.26, (0.86, 0.22, 0.18)), (-0.06, (0.28, 0.62, 0.34))]):
        make_cyl(f"K_SpiceJar_{i}", 0.055, 0.055, 0.14, make_pbr(f"Spice_{i}", jc, 0.32), loc=(jx, 2.26, 0.96), parent=root, col=col)

    # Pastel retro fridge on back-right corner
    make_box("K_Fridge", (0.78, 0.74, 1.92), m_fridge, loc=(2.48, 2.08, 0.96), parent=root, col=col, bevel=0.05)
    make_box("K_FridgeHandleTop", (0.04, 0.06, 0.32), m_steel, loc=(2.18, 1.69, 1.42), parent=root, col=col)
    make_box("K_FridgeHandleBot", (0.04, 0.06, 0.38), m_steel, loc=(2.18, 1.69, 0.90), parent=root, col=col)

    # Wall clock showing 05:30 centered prominent on backsplash/upper wall!
    clk_p = tex_dir / "clock_0530.png"
    if clk_p.exists():
        make_uv_card("K_WallClock", 0.64, 0.64, clk_p, loc=(-0.05, 2.44, 2.30), parent=root, col=col, alpha_blend=True, emission=0.22)

    # Shift schedule poster on right plaster near doorway
    note_p = tex_dir / "poster_jadwal.png"
    if note_p.exists():
        make_uv_card("K_JadwalPoster", 0.56, 0.70, note_p, loc=(1.88, 2.44, 1.56), parent=root, col=col, emission=0.14)

    # Wooden pendant lamp hanging over kuali stage
    make_cyl("K_LampCord", 0.012, 0.012, 0.85, m_wood_dark, loc=(0.0, 0.35, 2.92), parent=root, col=col)
    make_cyl("K_LampShade", 0.28, 0.12, 0.20, make_pbr("LampShadeAmber", (0.92, 0.72, 0.34), 0.32, metallic=0.25), loc=(0.0, 0.35, 2.45), parent=root, col=col)
    make_sphere("K_LampBulb", 0.07, 0.07, 0.07, make_emissive("WarmBulb", (1.0, 0.90, 0.64), 7.0), loc=(0.0, 0.35, 2.35), parent=root, col=col)

    # Small potted herb plant on windowsill
    make_cyl("K_Pot", 0.09, 0.07, 0.14, make_pbr("Terracotta", (0.76, 0.38, 0.22), 0.72), loc=(-2.80, 0.15, 1.25), parent=root, col=col)
    make_sphere("K_Plant", 0.13, 0.14, 0.12, make_pbr("HerbGreen", (0.24, 0.56, 0.26), 0.65), loc=(-2.78, 0.15, 1.40), parent=root, col=col)

    # Foreground wooden stool/side accent (subtle depth parallax)
    make_cyl("K_StoolTop", 0.22, 0.22, 0.05, m_wood, loc=(-2.05, -0.55, 0.52), parent=root, col=col)
    for lx in (-0.12, 0.12):
        for ly in (-0.12, 0.12):
            make_cyl(f"K_StoolLeg_{lx:.2f}_{ly:.2f}", 0.022, 0.018, 0.52, m_wood_dark, loc=(-2.05 + lx, -0.55 + ly, 0.26), parent=root, col=col)

    # Balanced warm-vs-cool cinematic lighting
    key_col = (1.0, 0.92, 0.76) if not warm_morning else (1.0, 0.95, 0.84)
    add_light("K_KeyOverhead", "AREA", (0.2, -0.1, 2.55), energy=220 if warm_morning else 175, color=key_col, size=1.4, target=(0.0, 0.4, 0.7), col=col)
    add_light("K_FillFront", "AREA", (0.8, -2.6, 1.75), energy=120 if warm_morning else 95, color=(0.94, 0.96, 1.0), size=2.2, target=(0.0, 0.5, 0.9), col=col)
    add_light("K_WindowRim", "AREA", (-2.6, 0.3, 1.85), energy=145 if warm_morning else 115, color=(0.70, 0.84, 1.0) if not warm_morning else (1.0, 0.88, 0.68), size=1.5, target=(0.2, 0.4, 0.85), col=col)
    # Practical burner blue-orange underlight (animated in scenes.py!)
    stove_light = add_light("K_StoveGlow", "POINT", (0.0, 0.25, 0.26), energy=55, color=(0.30, 0.72, 1.0), size=0.35, col=col)
    return {"root": root, "rice_cooker": rc, "stove_light": stove_light}


def build_garage_env(scene, tex_dir: Path, col=None):
    """Chilly foggy dawn carport/garage with metal rolling gate, brick pillar, shelf, and drifting mist planes."""
    root = make_empty("Env_Garage", col=col)
    set_world_color(scene, (0.22, 0.30, 0.46), strength=0.68)

    m_conc = make_pbr("GarageConcrete", (0.42, 0.44, 0.46), roughness=0.64, noise_scale=9, noise_bump=0.06)
    m_wall = make_pbr("GaragePlaster", (0.64, 0.67, 0.68), roughness=0.82, noise_scale=7, noise_bump=0.05)
    m_brick = make_tile_mat("GarageBrick", (0.66, 0.34, 0.24), (0.58, 0.28, 0.20), grout=(0.56, 0.54, 0.50), scale=6.0, roughness=0.78, mortar=0.04)
    m_iron = make_pbr("GarageIron", (0.16, 0.19, 0.22), roughness=0.45, metallic=0.72)
    m_roof = make_pbr("GarageRoof", (0.34, 0.38, 0.42), roughness=0.55, metallic=0.55)
    m_shelf = make_pbr("GarageShelf", (0.32, 0.36, 0.40), roughness=0.48, metallic=0.65)
    m_hose = make_pbr("GardenHose", (0.16, 0.58, 0.26), roughness=0.42)
    m_card = make_pbr("Cardboard", (0.64, 0.48, 0.30), roughness=0.84)
    m_helm = make_pbr("HelmetYellow", (0.92, 0.72, 0.16), roughness=0.22, coat=0.85)
    m_mist = make_emissive("DawnMist", (0.76, 0.85, 0.96), strength=0.85, alpha=0.16)

    make_box("G_Floor", (9.0, 9.0, 0.1), m_conc, loc=(0, 0.2, -0.05), parent=root, col=col)
    make_box("G_Roof", (8.8, 7.6, 0.12), m_roof, loc=(0, -0.2, 3.15), parent=root, col=col)
    make_box("G_LeftWall", (0.16, 7.4, 3.2), m_wall, loc=(-2.85, -0.2, 1.6), parent=root, col=col)
    make_box("G_BrickPillarL", (0.48, 0.48, 3.2), m_brick, loc=(-2.55, 2.55, 1.6), parent=root, col=col)
    make_box("G_BrickPillarR", (0.48, 0.48, 3.2), m_brick, loc=(2.55, 2.55, 1.6), parent=root, col=col)
    make_box("G_RightWall", (0.16, 7.4, 3.2), m_wall, loc=(2.85, -0.2, 1.6), parent=root, col=col)
    make_box("G_BounceFront", (8.0, 0.16, 3.2), m_wall, loc=(0, -4.1, 1.6), parent=root, col=col)

    # Steel bar pagar/gate across back (open gap revealing foggy street & dawn sky!)
    make_box("G_GateRailTop", (5.2, 0.08, 0.08), m_iron, loc=(0, 2.55, 2.05), parent=root, col=col)
    make_box("G_GateRailMid", (5.2, 0.08, 0.06), m_iron, loc=(0, 2.55, 0.95), parent=root, col=col)
    make_box("G_GateRailBot", (5.2, 0.08, 0.12), m_iron, loc=(0, 2.55, 0.18), parent=root, col=col)
    for gx in [i * 0.28 for i in range(-9, 10)]:
        make_cyl(f"G_Bar_{gx:.2f}", 0.022, 0.022, 2.0, m_iron, loc=(gx, 2.55, 1.12), parent=root, col=col, segs=10)

    # Misty outdoor street beyond gate
    make_box("G_Street", (16.0, 6.0, 0.08), make_pbr("WetAsphalt", (0.18, 0.20, 0.24), 0.35), loc=(0, 5.4, -0.08), parent=root, col=col)
    make_box("G_NeighborHouse", (4.2, 2.4, 2.8), make_pbr("NeighBlue", (0.42, 0.48, 0.56), 0.85), loc=(-1.4, 7.6, 1.4), parent=root, col=col)
    make_box("G_NeighborRoof", (4.6, 2.8, 0.6), make_pbr("NeighRoof", (0.44, 0.24, 0.18), 0.80), loc=(-1.4, 7.6, 2.95), parent=root, col=col)
    # Sodium streetlamp outside glowing warmly against blue fog
    make_cyl("G_LampPole", 0.06, 0.05, 3.6, m_iron, loc=(2.0, 4.8, 1.8), parent=root, col=col)
    make_sphere("G_StreetLamp", 0.18, 0.18, 0.12, make_emissive("SodiumLamp", (1.0, 0.72, 0.32), 6.0), loc=(1.7, 4.7, 3.45), parent=root, col=col)
    # Dawn sky card behind neighborhood
    sky_p = tex_dir / "sky_dawn.png"
    if sky_p.exists():
        make_uv_card("G_SkyCard", 16.0, 7.5, sky_p, loc=(0, 10.2, 2.8), parent=root, col=col, emission=0.88)

    # Metal shelving rack on left wall with spare helmet, boxes & bucket
    make_box("G_ShelfFrame", (0.58, 1.35, 1.85), m_shelf, loc=(-2.42, 1.0, 0.92), parent=root, col=col)
    make_box("G_Box1", (0.44, 0.44, 0.34), m_card, loc=(-2.34, 0.65, 1.98), parent=root, col=col, bevel=0.015)
    make_sphere("G_Helmet", 0.17, 0.19, 0.17, m_helm, loc=(-2.32, 1.35, 1.98), parent=root, col=col)
    make_cyl("G_Bucket", 0.18, 0.14, 0.34, make_pbr("BucketBlue", (0.20, 0.46, 0.78), 0.38), loc=(-2.22, -0.15, 0.17), parent=root, col=col)
    make_cyl("G_HoseCoil", 0.24, 0.24, 0.08, m_hose, loc=(-2.58, -0.65, 0.72), rot=(0, math.pi * 0.5, 0), parent=root, col=col)

    # Soft drifting dawn fog layers
    fog_planes = []
    for i, (fx, fy, fz, fw) in enumerate([(-0.6, 1.8, 0.45, 5.2), (0.8, 3.2, 0.65, 6.2), (0.0, 0.9, 0.25, 4.4)]):
        p = make_box(f"G_FogSheet_{i}", (fw, 0.04, 0.85), m_mist, loc=(fx, fy, fz), parent=root, col=col)
        fog_planes.append(p)

    # Overhead cool fluorescent tube
    make_box("G_FluoroFix", (1.25, 0.12, 0.06), make_emissive("FluoroWhite", (0.88, 0.95, 1.0), 5.0), loc=(0, 0.35, 3.04), parent=root, col=col)

    add_light("G_KeyCool", "AREA", (0.2, -0.6, 2.75), energy=155, color=(0.82, 0.90, 1.0), size=1.8, target=(0, 0.35, 0.7), col=col)
    add_light("G_FillFront", "AREA", (0.6, -2.5, 1.7), energy=90, color=(0.88, 0.92, 1.0), size=2.2, target=(0, 0.4, 0.9), col=col)
    add_light("G_SodiumRim", "POINT", (1.6, 4.2, 3.1), energy=160, color=(1.0, 0.70, 0.30), size=0.6, col=col)
    return {"root": root, "fog_planes": fog_planes}


def build_village_road_env(scene, tex_dir: Path, col=None):
    """Sunny bright morning Indonesian jalan kampung with pastel houses, terracotta roofs, trees, utility poles & wires."""
    root = make_empty("Env_VillageRoad", col=col)
    set_world_sky_gradient(scene, horizon_col=(0.98, 0.90, 0.74), zenith_col=(0.24, 0.56, 0.92), strength=1.18)

    m_asphalt = make_pbr("RoadAsphalt", (0.22, 0.23, 0.25), roughness=0.78, noise_scale=16, noise_bump=0.05)
    m_line = make_pbr("RoadYellow", (0.94, 0.78, 0.22), roughness=0.65)
    m_curb = make_pbr("RoadCurb", (0.74, 0.74, 0.72), roughness=0.75)
    m_grass = make_pbr("VillageGrass", (0.28, 0.56, 0.22), roughness=0.86, noise_scale=10, noise_bump=0.04)
    m_roof = make_pbr("TerracottaRoof", (0.74, 0.30, 0.16), roughness=0.62, noise_scale=14, noise_bump=0.08)
    m_wood = make_pbr("PoleWood", (0.38, 0.26, 0.18), roughness=0.78)
    m_fence = make_pbr("FenceWhite", (0.90, 0.89, 0.85), roughness=0.68)
    m_leaf = make_pbr("BananaLeaf", (0.22, 0.58, 0.20), roughness=0.46)
    m_trunk = make_pbr("TreeTrunk", (0.42, 0.34, 0.22), roughness=0.82)
    m_cloud = make_emissive("SunnyCloud", (1.0, 0.99, 0.96), strength=1.05)

    # Road & curbs running along X
    make_box("R_Asphalt", (28.0, 4.6, 0.1), m_asphalt, loc=(0, 0.0, -0.05), parent=root, col=col)
    for dx in range(-12, 13, 3):
        make_box(f"R_Dash_{dx}", (1.35, 0.14, 0.015), m_line, loc=(dx, 0.0, 0.005), parent=root, col=col)
    make_box("R_SidewalkBack", (28.0, 1.4, 0.14), m_curb, loc=(0, 2.95, 0.07), parent=root, col=col)
    make_box("R_GroundBack", (32.0, 16.0, 0.1), m_grass, loc=(0, 11.2, -0.02), parent=root, col=col)
    make_box("R_GroundFront", (32.0, 6.0, 0.1), m_grass, loc=(0, -5.2, -0.02), parent=root, col=col)

    # 4 colorful Indonesian kampung houses behind sidewalk
    houses = [
        (-7.5, (0.94, 0.88, 0.72), 3.6, 2.9),
        (-2.6, (0.76, 0.88, 0.78), 3.8, 3.2),
        (2.5, (0.96, 0.80, 0.70), 3.6, 2.8),
        (7.4, (0.95, 0.90, 0.66), 3.8, 3.1),
    ]
    for i, (hx, hcol, hw, hh) in enumerate(houses):
        mh = make_pbr(f"House_{i}", hcol, 0.78)
        make_box(f"H_Body_{i}", (hw, 3.0, hh), mh, loc=(hx, 6.2, hh * 0.5), parent=root, col=col, bevel=0.04)
        # Pitched terracotta roof slabs
        make_box(f"H_RoofF_{i}", (hw + 0.5, 2.0, 0.16), m_roof, loc=(hx, 5.45, hh + 0.42), rot=(math.radians(24), 0, 0), parent=root, col=col)
        make_box(f"H_RoofB_{i}", (hw + 0.5, 2.0, 0.16), m_roof, loc=(hx, 6.95, hh + 0.42), rot=(math.radians(-24), 0, 0), parent=root, col=col)
        # Door + warm window
        make_box(f"H_Door_{i}", (0.75, 0.08, 1.85), m_wood, loc=(hx - 0.6, 4.68, 0.92), parent=root, col=col)
        make_box(f"H_Win_{i}", (0.92, 0.08, 0.92), make_pbr(f"WinGlass_{i}", (0.34, 0.56, 0.72), 0.15, coat=0.9), loc=(hx + 0.8, 4.68, 1.48), parent=root, col=col)
        make_box(f"H_Awning_{i}", (1.15, 0.45, 0.08), m_roof, loc=(hx + 0.8, 4.48, 2.02), rot=(math.radians(18), 0, 0), parent=root, col=col)
        # Low front fence
        make_box(f"H_Fence_{i}", (hw - 0.2, 0.18, 0.92), m_fence, loc=(hx, 3.85, 0.46), parent=root, col=col)

    # Stylized banana / kampung trees
    for i, tx in enumerate((-5.2, 0.0, 5.0)):
        make_cyl(f"Tree_Trunk_{i}", 0.14, 0.09, 2.4, m_trunk, loc=(tx, 4.15, 1.2), parent=root, col=col)
        for la in range(5):
            ang = math.tau * la / 5.0
            make_sphere(f"Tree_Leaf_{i}_{la}", 0.68, 0.22, 0.12, m_leaf, loc=(tx + math.cos(ang) * 0.45, 4.15 + math.sin(ang) * 0.35, 2.55), rot=(0, math.radians(-22), ang), parent=root, col=col)

    # Utility poles & overhead wires
    for px in (-6.0, 6.0):
        make_cyl(f"Pole_{px:.0f}", 0.11, 0.08, 5.2, m_wood, loc=(px, 3.55, 2.6), parent=root, col=col)
        make_box(f"PoleBar_{px:.0f}", (0.14, 1.1, 0.12), m_wood, loc=(px, 3.55, 4.85), parent=root, col=col)
    for wy in (3.15, 3.95):
        curve = bpy.data.curves.new(f"Wire_{wy:.2f}", "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = 0.02
        sp = curve.splines.new("BEZIER")
        pts = [(-6.0, wy, 4.85), (0.0, wy, 4.35), (6.0, wy, 4.85)]
        sp.bezier_points.add(len(pts) - 1)
        for k, co in enumerate(pts):
            sp.bezier_points[k].co = co
            sp.bezier_points[k].handle_left_type = "AUTO"
            sp.bezier_points[k].handle_right_type = "AUTO"
        wobj = bpy.data.objects.new(f"Wire_{wy:.2f}", curve)
        wobj.data.materials.append(make_pbr("WireBlack", (0.06, 0.06, 0.07), 0.7))
        (col or bpy.context.scene.collection).objects.link(wobj)

    # Distant rolling green hills + puffy morning clouds
    for i, (cx, cz, sx) in enumerate([(-6, 15, 8), (3, 16, 10), (11, 15, 7)]):
        make_sphere(f"Hill_{i}", sx, 3.5, 3.8, make_pbr(f"HillG_{i}", (0.34, 0.62, 0.34), 0.85), loc=(cx, 15.5, 1.2), parent=root, col=col)
    for i, (cx, cy, cz) in enumerate([(-5.5, 13.0, 6.2), (1.8, 14.0, 6.8), (7.0, 12.5, 5.9)]):
        make_sphere(f"Cloud_{i}a", 1.35, 0.6, 0.62, m_cloud, loc=(cx, cy, cz), parent=root, col=col)
        make_sphere(f"Cloud_{i}b", 0.95, 0.55, 0.52, m_cloud, loc=(cx + 0.95, cy, cz - 0.12), parent=root, col=col)

    add_light("R_Sun", "SUN", (5.0, -6.0, 9.0), energy=3.2, color=(1.0, 0.95, 0.82), size=2.5, target=(0, 0.5, 0.5), col=col)
    add_light("R_FillSky", "AREA", (0.0, -4.5, 3.8), energy=180, color=(0.82, 0.91, 1.0), size=4.0, target=(0, 0.5, 0.9), col=col)
    return {"root": root}


def build_workshop_env(scene, tex_dir: Path, col=None):
    """
    Bright official Indonesian motorcycle service bay (bengkel resmi).
    Hydraulic lift center: (-0.25, 0.35, 0.0), lift top Z=0.26m!
    Waiting bench (for Restu): (1.58, 1.35, 0.0).
    """
    root = make_empty("Env_Workshop", col=col)
    set_world_color(scene, (0.52, 0.56, 0.62), strength=0.65)

    m_floor = make_pbr("EpoxyFloor", (0.64, 0.69, 0.72), roughness=0.22, coat=0.65, noise_scale=10, noise_bump=0.02)
    m_yellow = make_pbr("BayYellow", (0.94, 0.78, 0.14), roughness=0.35)
    m_wall_w = make_pbr("ShopWhiteWall", (0.93, 0.94, 0.95), roughness=0.72)
    m_wall_b = make_pbr("ShopBlueStripe", (0.09, 0.28, 0.58), roughness=0.45)
    m_wall_r = make_pbr("ShopRedStripe", (0.82, 0.15, 0.16), roughness=0.45)
    m_red_cab = make_pbr("ToolCabRed", (0.80, 0.12, 0.14), roughness=0.28, coat=0.75)
    m_steel = make_pbr("ShopSteel", (0.76, 0.79, 0.82), roughness=0.24, metallic=0.90)
    m_dark = make_pbr("ShopRubber", (0.12, 0.13, 0.15), roughness=0.68)
    m_bench = make_pbr("BenchVinyl", (0.16, 0.28, 0.48), roughness=0.42)
    m_led = make_emissive("ShopLED", (0.96, 0.98, 1.0), strength=6.0)

    # Room shell
    make_box("W_Floor", (10.0, 9.0, 0.1), m_floor, loc=(0, -0.3, -0.05), parent=root, col=col)
    make_box("W_Ceiling", (10.0, 9.0, 0.1), m_wall_w, loc=(0, -0.3, 3.55), parent=root, col=col)
    make_box("W_BackWall", (9.6, 0.16, 3.6), m_wall_w, loc=(0, 2.75, 1.8), parent=root, col=col)
    make_box("W_BackBlue", (9.6, 0.18, 0.85), m_wall_b, loc=(0, 2.73, 0.42), parent=root, col=col)
    make_box("W_BackRed", (9.6, 0.19, 0.16), m_wall_r, loc=(0, 2.72, 0.92), parent=root, col=col)
    make_box("W_LeftWall", (0.16, 8.6, 3.6), m_wall_w, loc=(-3.35, -0.3, 1.8), parent=root, col=col)
    make_box("W_RightWall", (0.16, 8.6, 3.6), m_wall_w, loc=(3.35, -0.3, 1.8), parent=root, col=col)
    make_box("W_BounceFront", (9.6, 0.16, 3.6), m_wall_w, loc=(0, -4.4, 1.8), parent=root, col=col)

    # Yellow service bay floor outline
    for x0, y0, sx, sy in [
        (-0.25, -0.78, 2.4, 0.08),
        (-0.25, 1.48, 2.4, 0.08),
        (-1.42, 0.35, 0.08, 2.3),
        (0.92, 0.35, 0.08, 2.3),
    ]:
        make_box(f"W_Line_{x0:.2f}_{y0:.2f}", (sx, sy, 0.012), m_yellow, loc=(x0, y0, 0.006), parent=root, col=col)

    # Hydraulic lift platform (top Z = 0.26m)
    make_box("W_LiftBase", (1.85, 0.86, 0.05), m_dark, loc=(-0.25, 0.35, 0.025), parent=root, col=col)
    make_box("W_LiftScissor1", (0.95, 0.10, 0.06), m_wall_r, loc=(-0.25, 0.12, 0.13), rot=(0, math.radians(14), 0), parent=root, col=col)
    make_box("W_LiftScissor2", (0.95, 0.10, 0.06), m_wall_r, loc=(-0.25, 0.58, 0.13), rot=(0, math.radians(-14), 0), parent=root, col=col)
    make_box("W_LiftDeck", (2.05, 0.92, 0.06), m_dark, loc=(-0.25, 0.35, 0.23), parent=root, col=col, bevel=0.015)
    make_box("W_LiftTrim", (2.07, 0.94, 0.025), m_wall_r, loc=(-0.25, 0.35, 0.21), parent=root, col=col)

    # Big official signboard "SERVIS RESMI MOTOR"
    sign_p = tex_dir / "sign_bengkel.png"
    if sign_p.exists():
        make_uv_card("W_SignBoard", 2.60, 0.816, sign_p, loc=(-0.15, 2.63, 2.55), parent=root, col=col, emission=0.22)
    poster_p = tex_dir / "poster_oli.png"
    if poster_p.exists():
        make_uv_card("W_PosterOli", 0.78, 0.98, poster_p, loc=(2.05, 2.63, 1.72), parent=root, col=col, emission=0.14)

    # Wall pegboard + hanging metallic wrenches
    make_box("W_Pegboard", (1.45, 0.04, 0.72), make_pbr("PegGrey", (0.28, 0.32, 0.36), 0.58), loc=(-1.65, 2.64, 1.56), parent=root, col=col)
    for i, wx in enumerate((-2.1, -1.9, -1.7, -1.5, -1.3, -1.1)):
        make_box(f"W_PegWrench_{i}", (0.045, 0.02, 0.22 + (i % 3) * 0.06), m_steel, loc=(wx, 2.60, 1.56), parent=root, col=col)

    # Red rolling tool cabinet on left side
    make_box("W_ToolCab", (0.86, 0.54, 1.05), m_red_cab, loc=(-2.38, 1.55, 0.525), parent=root, col=col, bevel=0.025)
    for dz in (0.25, 0.45, 0.65, 0.85):
        make_box(f"W_DrawerPull_{dz:.2f}", (0.64, 0.04, 0.03), m_steel, loc=(-2.38, 1.26, dz), parent=root, col=col)

    # Stacked spare tires back-left corner
    for ti in range(3):
        make_cyl(f"W_SpareTire_{ti}", 0.28, 0.28, 0.16, m_dark, loc=(-2.65, 2.28, 0.08 + ti * 0.165), parent=root, col=col)

    # Oil display shelf
    make_box("W_OilShelf", (0.95, 0.32, 1.25), m_steel, loc=(-0.15, 2.48, 0.625), parent=root, col=col)
    for sz in (0.48, 0.88, 1.28):
        for sx, col_b in [(-0.42, (0.92, 0.72, 0.14)), (-0.18, (0.14, 0.42, 0.86)), (0.06, (0.82, 0.16, 0.16)), (0.28, (0.22, 0.64, 0.30))]:
            make_cyl(f"W_OilCan_{sz:.2f}_{sx:.2f}", 0.055, 0.048, 0.20, make_pbr(f"OilCan_{sx:.2f}_{sz:.2f}", col_b, 0.3), loc=(sx, 2.45, sz + 0.10), parent=root, col=col)

    # Customer waiting bench (right side back, framed nicely for Restu's ending zoom!)
    make_box("W_BenchSeat", (1.35, 0.56, 0.10), m_bench, loc=(1.78, 1.48, 0.48), parent=root, col=col, bevel=0.025)
    make_box("W_BenchBack", (1.35, 0.09, 0.52), m_bench, loc=(1.78, 1.74, 0.76), parent=root, col=col, bevel=0.02)
    for bx in (1.22, 2.34):
        make_cyl(f"W_BenchLeg_{bx:.2f}", 0.03, 0.03, 0.48, m_steel, loc=(bx, 1.48, 0.24), parent=root, col=col)

    # Overhead bright dual LED strips
    for lx in (-1.2, 1.1):
        make_box(f"W_LED_{lx:.1f}", (1.85, 0.22, 0.06), m_led, loc=(lx, 0.4, 3.45), parent=root, col=col)

    add_light("W_KeyMain", "AREA", (-0.3, -0.8, 3.1), energy=260, color=(1.0, 0.99, 0.96), size=2.4, target=(-0.2, 0.4, 0.55), col=col)
    add_light("W_FillFront", "AREA", (1.1, -2.8, 1.8), energy=155, color=(0.94, 0.96, 1.0), size=2.6, target=(0.2, 0.6, 0.9), col=col)
    add_light("W_RimBack", "AREA", (1.5, 2.2, 2.6), energy=120, color=(1.0, 0.95, 0.86), size=1.8, target=(1.6, 1.4, 1.1), col=col)
    return {"root": root, "lift_z": 0.26}
