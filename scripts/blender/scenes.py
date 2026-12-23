"""11-scene 3D choreography, camera animation, lighting & dynamic timeline sync for Kisah Restu."""
import math
from pathlib import Path
import bpy
from mathutils import Vector
from .compat import make_empty, point_at, set_linear_or_bezier
from .materials import clear_cache, make_emissive, make_pbr
from .props import (
    build_scooter,
    build_kuali,
    build_stove_and_gas,
    build_sutil,
    build_key,
    build_oil_bottle,
    build_wrench,
    build_drain_pan,
    build_crispy_filter,
    build_lightbulb,
    build_steam_cluster,
    animate_steam_cluster,
    make_uv_card,
    make_sphere,
)
from .characters import build_restu, build_mekanik, build_villager
from .environments import (
    build_kitchen_env,
    build_garage_env,
    build_village_road_env,
    build_workshop_env,
)


def make_camera(name="MainCam", loc=(0, -3.2, 1.25), target=(0, 0.35, 1.05), lens=26.0, col=None):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = float(lens)
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 36.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 120.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = loc
    (col or bpy.context.scene.collection).objects.link(cam_obj)
    point_at(cam_obj, target)
    bpy.context.scene.camera = cam_obj
    return cam_obj


def keyframe_cam(cam_obj, frame, loc, target, lens=None):
    cam_obj.location = loc
    point_at(cam_obj, target)
    cam_obj.keyframe_insert("location", frame=frame)
    cam_obj.keyframe_insert("rotation_euler", frame=frame)
    if lens is not None:
        cam_obj.data.lens = float(lens)
        cam_obj.data.keyframe_insert("lens", frame=frame)


def hold_cut_cam(cam_obj, cut_frame, loc_a, target_a, lens_a, loc_b, target_b, lens_b):
    """Hard instant camera cut right on cut_frame without blurry fly-through."""
    keyframe_cam(cam_obj, cut_frame - 1, loc_a, target_a, lens_a)
    keyframe_cam(cam_obj, cut_frame, loc_b, target_b, lens_b)
    try:
        ad = cam_obj.animation_data
        if ad and ad.action and hasattr(ad.action, "fcurves"):
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    if int(round(kp.co[0])) == cut_frame - 1:
                        kp.interpolation = "CONSTANT"
    except Exception:
        pass


def animate_flames(flames_root, stove_light, f0, f1, low_mode=False):
    step = 3
    for f in range(f0, f1 + 1, step):
        wob = 0.86 + 0.24 * math.sin(f * 0.72) + 0.12 * math.cos(f * 1.41)
        sz = (0.58 if low_mode else 1.0) * wob
        flames_root.scale = (1.0 if not low_mode else 0.82, 1.0 if not low_mode else 0.82, sz)
        flames_root.rotation_euler = (0.0, 0.0, math.sin(f * 0.5) * 0.08)
        flames_root.keyframe_insert("scale", frame=f)
        flames_root.keyframe_insert("rotation_euler", frame=f)
        if stove_light:
            stove_light.data.energy = (38 if low_mode else 68) * wob
            stove_light.data.keyframe_insert("energy", frame=f)


def build_scene_by_id(scene, scene_meta: dict, story_meta: dict, assets_dir: Path, fps: int):
    clear_cache()
    col = scene.collection
    faces_dir = assets_dir / "faces"
    tex_dir = assets_dir / "textures"
    sid = scene_meta["id"]
    dur_s = float(scene_meta["duration_s"])
    f_start = 1
    f_end = max(24, int(round(dur_s * fps)))
    scene.frame_start = f_start
    scene.frame_end = f_end

    def fr(ratio_or_s, is_ratio=True):
        if is_ratio:
            return max(f_start, min(f_end, int(round(f_start + (f_end - f_start) * ratio_or_s))))
        return max(f_start, min(f_end, int(round(1 + ratio_or_s * fps))))

    cues = scene_meta.get("cues", {})

    def cue(name):
        return fr(float(cues[name]), is_ratio=False)

    scooter_col = tuple(story_meta.get("scooter_color", [0.74, 0.12, 0.14]))

    # ------------------------------------------------------------------
    # SCENE 1: HOOK — Motor on giant kuali over gas flame + steam + Restu w/ sutil
    # ------------------------------------------------------------------
    if sid == "scene_01_hook":
        env = build_kitchen_env(scene, tex_dir, warm_morning=False, col=col)
        stove = build_stove_and_gas("Stove", loc=(-0.10, 0.35, 0.0), col=col)
        kuali = build_kuali("Kuali", loc=(-0.10, 0.35, 0.18), radius=0.92, height=0.28, with_oil=True, col=col)
        scooter = build_scooter("Scooter", loc=(-0.12, 0.35, 0.28), rot_z=0.0, body_color=scooter_col, tex_dir=tex_dir, col=col)
        steam = build_steam_cluster("KualiSteam", loc=(-0.10, 0.30, 0.34), count=10, spread=0.72, aroma=True, col=col)
        animate_steam_cluster(steam, f_start, f_end, rise=1.05, phase_speed=0.05)
        animate_flames(stove["flames"], env["stove_light"], f_start, f_end, low_mode=False)

        restu = build_restu(faces_dir, loc=(0.82, 0.50, 0.0), rot_z=math.radians(16), backwards_jacket=True, mismatched_shoes=True, col=col)
        sutil = build_sutil("RestuSutil", loc=(0.0, -0.02, 0.02), parent=restu.hand_r, col=col)
        sutil.rotation_euler = (math.radians(-68), 0, math.radians(-22))

        restu.set_expression("zombie", f_start)
        restu.set_expression("blink_drowsy", fr(0.55))
        restu.set_expression("zombie", fr(0.62))
        for f in (f_start, fr(0.5), f_end):
            sw = 0.05 if f == fr(0.5) else -0.02
            restu.keyframe_pose(
                f,
                hip_z=0.61 + (0.015 if f == fr(0.5) else 0.0),
                torso_rot=(0.04, sw, 0),
                head_rot=(0.06, -sw * 1.4, 0),
                arm_r=(math.radians(-58), 0, math.radians(-16)),
                arm_l=(math.radians(-12), 0, math.radians(10)),
            )

        cam = make_camera("Cam", loc=(0.12, -3.55, 1.18), target=(0.06, 0.35, 1.08), lens=26.0, col=col)
        keyframe_cam(cam, f_start, (0.12, -3.55, 1.18), (0.06, 0.35, 1.08), 26.0)
        keyframe_cam(cam, f_end, (0.08, -3.20, 1.12), (0.06, 0.35, 1.06), 27.0)

    # ------------------------------------------------------------------
    # SCENE 2: ZOMBIE 05:30 — Backwards jacket, key in rice cooker, mismatched shoes
    # ------------------------------------------------------------------
    elif sid == "scene_02_zombie":
        env = build_kitchen_env(scene, tex_dir, warm_morning=False, col=col)
        restu = build_restu(faces_dir, loc=(1.55, 1.25, 0.0), rot_z=math.radians(35), backwards_jacket=True, mismatched_shoes=True, col=col)
        key_prop = build_key("RestuKey", loc=(0.0, -0.04, 0.0), parent=restu.hand_r, col=col)
        restu.set_expression("zombie", f_start)

        c1 = cue("cut_cooker")
        c2 = cue("cut_shoes")

        # Beat A: Shambling across kitchen past 05:30 clock
        for step_i, f in enumerate(range(f_start, c1, max(4, (c1 - f_start) // 6))):
            t = (f - f_start) / max(1, c1 - f_start)
            ph = step_i * math.pi
            restu.keyframe_pose(
                f,
                loc=(1.75 - t * 0.95, 1.15 - t * 0.45, 0.0),
                rot_z=math.radians(48 - t * 28),
                hip_z=0.60 + abs(math.sin(ph)) * 0.03,
                torso_rot=(0.14, math.sin(ph) * 0.07, 0),
                head_rot=(0.12, math.cos(ph) * 0.08, 0),
                arm_r=(math.sin(ph) * 0.25, 0, -0.12),
                arm_l=(-math.sin(ph) * 0.25, 0, 0.12),
                leg_r=(math.sin(ph) * 0.38, 0, 0),
                leg_l=(-math.sin(ph) * 0.38, 0, 0),
            )

        # Beat B: Jamming scooter key into rice cooker on countertop!
        restu.keyframe_pose(
            c1,
            loc=(1.02, 1.52, 0.0),
            rot_z=math.radians(180),
            hip_z=0.61,
            torso_rot=(0.08, 0, 0),
            head_rot=(0.05, 0, 0),
            arm_r=(math.radians(-85), 0, 0),
            arm_l=(0.1, 0, 0.15),
            leg_r=(0, 0, 0),
            leg_l=(0, 0, 0),
        )
        restu.keyframe_pose(
            cue("key"),
            loc=(1.02, 1.56, 0.0),
            arm_r=(math.radians(-98), 0, 0),
        )
        restu.keyframe_pose(
            c2 - 1,
            loc=(1.02, 1.52, 0.0),
            arm_r=(math.radians(-82), 0, 0),
        )

        # Beat C: Mismatched shoe (black shoe + blue sandal jepit)
        restu.keyframe_pose(
            c2,
            loc=(0.15, 0.65, 0.0),
            rot_z=math.radians(18),
            torso_rot=(0.08, 0, 0),
            head_rot=(0.1, 0, 0),
            arm_r=(0.12, 0, -0.1),
            arm_l=(0.12, 0, 0.1),
        )

        cam = make_camera("Cam", loc=(0.55, -2.55, 1.48), target=(0.85, 1.25, 1.25), lens=27.0, col=col)
        keyframe_cam(cam, f_start, (0.55, -2.55, 1.48), (0.85, 1.25, 1.25), 27.0)
        keyframe_cam(cam, c1 - 1, (0.35, -2.25, 1.45), (0.55, 1.35, 1.35), 28.0)
        # Cut B: tight angle showing rice cooker + Restu hand poking key
        hold_cut_cam(cam, c1, (0.35, -2.25, 1.45), (0.55, 1.35, 1.35), 28.0, (-0.45, 0.85, 1.55), (1.02, 1.80, 1.10), 34.0)
        keyframe_cam(cam, c2 - 1, (-0.32, 0.94, 1.50), (1.02, 1.82, 1.10), 36.0)
        # Cut C: low close-up on mismatched black office shoe vs blue sandal jepit!
        hold_cut_cam(cam, c2, (-0.32, 0.94, 1.50), (1.02, 1.82, 1.10), 36.0, (0.22, -0.78, 0.28), (0.15, 0.65, 0.24), 40.0)
        keyframe_cam(cam, f_end, (0.18, -0.68, 0.28), (0.15, 0.65, 0.22), 42.0)

    # ------------------------------------------------------------------
    # SCENE 3: PROBLEM — Foggy dawn garage, coughing starter, spinning 2% buffering
    # ------------------------------------------------------------------
    elif sid == "scene_03_problem":
        env = build_garage_env(scene, tex_dir, col=col)
        scooter = build_scooter("Scooter", loc=(-0.15, 0.35, 0.0), rot_z=0.0, body_color=scooter_col, tex_dir=tex_dir, col=col)
        restu = build_restu(faces_dir, loc=(-0.38, -0.22, 0.0), rot_z=math.radians(170), backwards_jacket=True, mismatched_shoes=True, col=col)
        restu.set_expression("zombie", f_start)
        restu.set_expression("blink_drowsy", fr(0.48))
        restu.set_expression("zombie", fr(0.56))

        # 3D Buffering 2% card floating & spinning right above Restu's head
        buf_p = tex_dir / "buffering_2pct.png"
        if buf_p.exists():
            buf_card = make_uv_card("Buffering2Pct", 0.56, 0.56, buf_p, loc=(-0.35, -0.22, 2.22), col=col, alpha_blend=True, emission=1.15)
            for f in range(f_start, f_end + 1, 4):
                buf_card.location = (-0.35, -0.22, 2.22 + math.sin(f * 0.14) * 0.05)
                buf_card.rotation_euler = (0, math.sin(f * 0.08) * 0.12, 0)
                buf_card.keyframe_insert("location", frame=f)
                buf_card.keyframe_insert("rotation_euler", frame=f)

        # Coughing exhaust tiny smoke puffs
        cough = build_steam_cluster("CoughPuffs", loc=(0.75, 0.45, 0.34), count=4, spread=0.25, aroma=False, col=col)
        animate_steam_cluster(cough, f_start, f_end, rise=0.45, phase_speed=0.09)

        # Restu hunched stabbing starter button + scooter shudder
        for f in range(f_start, f_end + 1):
            shud = 0.025 * math.sin(f * 2.2) if any(cue(k) <= f <= cue(k) + fps for k in ("start1", "start2")) else 0.0
            scooter["root"].location = (-0.15 + shud, 0.35, abs(shud) * 0.5)
            scooter["root"].keyframe_insert("location", frame=f)
            restu.keyframe_pose(
                f,
                hip_z=0.60,
                torso_rot=(0.18, 0, 0),
                head_rot=(0.08, 0, 0),
                arm_r=(math.radians(-68) + shud * 4.0, 0, math.radians(-10)),
                arm_l=(math.radians(-58), 0, math.radians(10)),
            )

        # Drift fog sheets gently across dawn garage
        for idx, fp in enumerate(env["fog_planes"]):
            for f in (f_start, f_end):
                dx = 0.65 if (idx % 2 == 0) else -0.55
                fp.location = (fp.location[0] + (dx if f == f_end else 0.0), fp.location[1], fp.location[2])
                fp.keyframe_insert("location", frame=f)

        cam = make_camera("Cam", loc=(0.45, -3.15, 1.28), target=(-0.05, 0.25, 1.10), lens=26.0, col=col)
        keyframe_cam(cam, f_start, (0.45, -3.15, 1.28), (-0.05, 0.25, 1.10), 26.0)
        keyframe_cam(cam, f_end, (0.18, -2.55, 1.22), (-0.12, 0.25, 1.18), 29.0)

    # ------------------------------------------------------------------
    # SCENE 4: IDE SESAT — Flickering bulb -> scooter placed on kuali + ignition whoosh
    # ------------------------------------------------------------------
    elif sid == "scene_04_idea":
        env = build_kitchen_env(scene, tex_dir, warm_morning=False, col=col)
        stove = build_stove_and_gas("Stove", loc=(-0.10, 0.35, 0.0), col=col)
        kuali = build_kuali("Kuali", loc=(-0.10, 0.35, 0.18), radius=0.92, height=0.28, with_oil=True, col=col)
        scooter = build_scooter("Scooter", loc=(-0.12, 0.35, 0.28), rot_z=0.0, body_color=scooter_col, tex_dir=tex_dir, col=col)
        restu = build_restu(faces_dir, loc=(0.86, 0.45, 0.0), rot_z=math.radians(18), backwards_jacket=True, mismatched_shoes=True, col=col)
        bulb = build_lightbulb("IdeaBulb", loc=(0.86, 0.43, 2.02), col=col)

        c1 = cue("cut")
        restu.set_expression("zombie", f_start)
        restu.set_expression("squint_idea", cue("bulb"))
        restu.set_expression("nod_satisfied", c1)

        # Flickering dim lightbulb above Restu during Beat A
        for f in range(f_start, c1 + 1, 3):
            pop = 0.001 if f < cue("bulb") else (1.0 if (f // 3) % 2 == 0 else 0.72)
            bulb.scale = (pop, pop, pop)
            bulb.keyframe_insert("scale", frame=f)
        bulb.scale = (0.001, 0.001, 0.001)
        bulb.keyframe_insert("scale", frame=c1 + 2)

        # Stove flames OFF until Beat B (~0.56), then BOOM ignite blue flame!
        f_ign = cue("ignite")
        stove["flames"].scale = (0.001, 0.001, 0.001)
        stove["flames"].keyframe_insert("scale", frame=f_start)
        stove["flames"].keyframe_insert("scale", frame=f_ign - 1)
        env["stove_light"].data.energy = 0.0
        env["stove_light"].data.keyframe_insert("energy", frame=f_start)
        env["stove_light"].data.keyframe_insert("energy", frame=f_ign - 1)
        animate_flames(stove["flames"], env["stove_light"], f_ign, f_end, low_mode=False)

        # Knob rotation animation
        stove["knob"].rotation_euler = (0, 0, 0)
        stove["knob"].keyframe_insert("rotation_euler", frame=f_ign - 4)
        stove["knob"].rotation_euler = (0, math.radians(-90), 0)
        stove["knob"].keyframe_insert("rotation_euler", frame=f_ign + 2)

        restu.keyframe_pose(f_start, hip_z=0.61, head_rot=(0.06, -0.05, 0), arm_r=(0.15, 0, -0.15))
        restu.keyframe_pose(c1, hip_z=0.52, torso_rot=(0.24, 0, 0), arm_r=(math.radians(-70), 0, math.radians(-22)))

        cam = make_camera("Cam", loc=(0.98, -1.85, 1.56), target=(1.02, 0.42, 1.55), lens=38.0, col=col)
        keyframe_cam(cam, f_start, (0.82, -1.85, 1.56), (0.86, 0.45, 1.55), 38.0)
        keyframe_cam(cam, c1 - 1, (0.82, -1.65, 1.58), (0.86, 0.45, 1.62), 40.0)
        hold_cut_cam(cam, c1, (0.82, -1.65, 1.58), (0.86, 0.45, 1.62), 40.0, (0.05, -2.95, 0.72), (-0.05, 0.35, 0.56), 27.0)
        keyframe_cam(cam, f_end, (-0.02, -2.95, 0.68), (0.0, 0.35, 0.56), 27.0)

    # ------------------------------------------------------------------
    # SCENE 5: MIRACLE — Steam dries spark plug, JRENG headlight flashes, Restu nods satisfied
    # ------------------------------------------------------------------
    elif sid == "scene_05_miracle":
        env = build_kitchen_env(scene, tex_dir, warm_morning=False, col=col)
        stove = build_stove_and_gas("Stove", loc=(-0.10, 0.35, 0.0), col=col)
        kuali = build_kuali("Kuali", loc=(-0.10, 0.35, 0.18), radius=0.92, height=0.28, with_oil=True, col=col)
        scooter = build_scooter("Scooter", loc=(-0.12, 0.35, 0.28), rot_z=0.0, body_color=scooter_col, tex_dir=tex_dir, col=col)
        steam = build_steam_cluster("Steam", loc=(-0.10, 0.30, 0.36), count=10, spread=0.72, aroma=True, col=col)
        exhaust = build_steam_cluster("ExhaustSmoke", loc=(0.76, 0.52, 0.64), count=6, spread=0.35, aroma=True, col=col)
        animate_steam_cluster(steam, f_start, f_end, rise=1.05, phase_speed=0.055)
        animate_steam_cluster(exhaust, cue("jreng"), f_end, rise=0.65, phase_speed=0.09)
        animate_flames(stove["flames"], env["stove_light"], f_start, f_end, low_mode=False)

        # Jreng engine start jump!
        f_jreng = cue("jreng")
        scooter["root"].location = (-0.12, 0.35, 0.28)
        scooter["root"].keyframe_insert("location", frame=f_start)
        scooter["root"].keyframe_insert("location", frame=f_jreng - 1)
        scooter["root"].location = (-0.12, 0.35, 0.34)
        scooter["root"].keyframe_insert("location", frame=f_jreng + 2)
        scooter["root"].location = (-0.12, 0.35, 0.28)
        scooter["root"].keyframe_insert("location", frame=f_jreng + 6)

        restu = build_restu(faces_dir, loc=(0.86, 0.48, 0.0), rot_z=math.radians(18), backwards_jacket=True, mismatched_shoes=True, col=col)
        restu.set_expression("zombie", f_start)
        restu.set_expression("nod_satisfied", cue("jreng") + 2)

        for f, nod in [(f_start, 0.06), (cue("jreng"), -0.05), (cue("nod"), 0.16), (cue("nod") + fps // 3, -0.04), (f_end, 0.10)]:
            restu.keyframe_pose(f, hip_z=0.61, head_rot=(nod, -0.06, 0), arm_r=(math.radians(-42), 0, -0.18), arm_l=(0.1, 0, 0.12))

        cam = make_camera("Cam", loc=(0.18, -3.25, 1.18), target=(0.08, 0.35, 1.05), lens=27.0, col=col)
        keyframe_cam(cam, f_start, (0.18, -3.25, 1.18), (0.08, 0.35, 1.05), 27.0)
        keyframe_cam(cam, f_end, (0.24, -3.05, 1.24), (0.18, 0.38, 1.14), 28.0)

    # ------------------------------------------------------------------
    # SCENE 6: HABIT KITCHEN — Restu in apron pouring cooking oil gently on medium flame
    # ------------------------------------------------------------------
    elif sid == "scene_06_habit_kitchen":
        env = build_kitchen_env(scene, tex_dir, warm_morning=True, col=col)
        stove = build_stove_and_gas("Stove", loc=(-0.10, 0.35, 0.0), col=col)
        kuali = build_kuali("Kuali", loc=(-0.10, 0.35, 0.18), radius=0.92, height=0.28, with_oil=True, col=col)
        scooter = build_scooter("Scooter", loc=(-0.12, 0.35, 0.28), rot_z=0.0, body_color=scooter_col, tex_dir=tex_dir, col=col)
        steam = build_steam_cluster("Steam", loc=(-0.10, 0.30, 0.36), count=9, spread=0.72, aroma=True, col=col)
        animate_steam_cluster(steam, f_start, f_end, rise=0.95, phase_speed=0.05)
        animate_flames(stove["flames"], env["stove_light"], f_start, f_end, low_mode=True)

        restu = build_restu(faces_dir, loc=(0.84, 0.45, 0.0), rot_z=math.radians(24), backwards_jacket=False, mismatched_shoes=True, apron=True, col=col)
        bottle = build_oil_bottle("CookingOil", loc=(-0.02, -0.02, -0.05), parent=restu.hand_r, col=col)
        sutil = build_sutil("ChefSutil", loc=(0.0, -0.02, 0.02), parent=restu.hand_l, col=col)
        sutil.rotation_euler = (math.radians(-62), 0, math.radians(15))
        restu.set_expression("chef_focused", f_start)

        for f, tilt in [(f_start, 0.2), (cue("pour"), 1.45), (fr(0.68), 1.52), (f_end, 0.35)]:
            restu.keyframe_pose(
                f,
                hip_z=0.61,
                torso_rot=(0.08, -0.04, 0),
                head_rot=(0.10, -0.06, 0),
                arm_r=(math.radians(-78), 0, math.radians(-28)),
                arm_l=(math.radians(-48), 0, math.radians(16)),
            )
            bottle.rotation_euler = (0, -tilt, 0)
            bottle.keyframe_insert("rotation_euler", frame=f)

        cam = make_camera("Cam", loc=(0.25, -3.28, 1.24), target=(0.12, 0.35, 1.06), lens=26.0, col=col)
        keyframe_cam(cam, f_start, (0.25, -3.28, 1.24), (0.12, 0.35, 1.06), 26.0)
        keyframe_cam(cam, f_end, (0.12, -3.05, 1.18), (0.10, 0.35, 1.05), 27.0)

    # ------------------------------------------------------------------
    # SCENE 7: VILLAGE ROAD — Restu cruising sunny jalan kampung, villagers sniff aroma!
    # ------------------------------------------------------------------
    elif sid == "scene_07_habit_road":
        build_village_road_env(scene, tex_dir, col=col)
        scooter_root = build_scooter("Scooter", loc=(1.6, 0.0, 0.0), rot_z=0.0, body_color=scooter_col, tex_dir=tex_dir, col=col)
        # Restu seated on scooter facing -X (rot_z = -pi/2)
        restu = build_restu(faces_dir, loc=(0.24, 0.0, 0.48), rot_z=-math.pi * 0.5, backwards_jacket=False, mismatched_shoes=True, apron=True, col=col)
        restu.root.parent = scooter_root["root"]
        restu.set_expression("nod_satisfied", f_start)
        restu.keyframe_pose(
            f_start,
            hip_z=0.48,
            torso_rot=(0.12, 0, 0),
            head_rot=(0.04, 0, 0),
            arm_r=(math.radians(-68), 0, -0.18),
            arm_l=(math.radians(-68), 0, 0.18),
            leg_r=(math.radians(-64), 0, 0),
            leg_l=(math.radians(-64), 0, 0),
        )
        # Aroma smoke trailing behind exhaust
        trail = build_steam_cluster("AromaTrail", loc=(1.15, 0.12, 0.35), count=10, spread=0.45, aroma=True, col=col)
        for p, bx, by, bz, _ in trail:
            p.parent = scooter_root["root"]
        animate_steam_cluster(trail, f_start, f_end, rise=0.82, phase_speed=0.10)

        # Ride from right (+3.4) to left (-3.4) along road with spinning wheels
        scooter_root["root"].location = (1.6, 0.0, 0.0)
        scooter_root["root"].keyframe_insert("location", frame=f_start)
        scooter_root["root"].location = (-1.6, 0.0, 0.0)
        scooter_root["root"].keyframe_insert("location", frame=f_end)
        for w in scooter_root["wheels"]:
            w.rotation_euler = (0, 0, 0)
            w.keyframe_insert("rotation_euler", frame=f_start)
            w.rotation_euler = (0, math.radians(-750), 0)
            w.keyframe_insert("rotation_euler", frame=f_end)

        # 2 Indonesian villagers on sidewalk turning head & sniffing aroma
        ibu = build_villager("IbuWarga", faces_dir, loc=(-0.95, 2.75, 0.14), rot_z=0.0, is_ibu=True, col=col)
        bapak = build_villager("BapakWarga", faces_dir, loc=(1.15, 2.75, 0.14), rot_z=0.0, is_ibu=False, col=col)
        for vig, ang0, ang1 in ((bapak, -0.35, 0.55), (ibu, -0.55, 0.35)):
            vig.keyframe_pose(f_start, head_rot=(-0.06, 0, ang0), hip_z=0.62)
            vig.keyframe_pose(cue("sniff"), head_rot=(-0.16, 0, 0.0), hip_z=0.66)
            vig.keyframe_pose(f_end, head_rot=(-0.14, 0, ang1), hip_z=0.62)

        cam = make_camera("Cam", loc=(0.0, -4.65, 1.52), target=(0.0, 0.65, 1.15), lens=26.0, col=col)
        keyframe_cam(cam, f_start, (0.65, -4.65, 1.52), (0.3, 0.65, 1.15), 26.0)
        keyframe_cam(cam, f_end, (-0.65, -4.35, 1.48), (-0.3, 0.85, 1.15), 27.0)

    # ------------------------------------------------------------------
    # SCENE 8: WORKSHOP INTRO — Sebulan kemudian, bengkel resmi, mekanik crouches w/ wrench
    # ------------------------------------------------------------------
    elif sid == "scene_08_workshop_intro":
        env = build_workshop_env(scene, tex_dir, col=col)
        lz = env["lift_z"]
        scooter = build_scooter("Scooter", loc=(-0.25, 0.35, lz), rot_z=0.0, body_color=scooter_col, tex_dir=tex_dir, col=col)
        pan = build_drain_pan("DrainPan", loc=(-0.05, 0.18, lz), col=col)
        pan["stream"].scale = (0.001, 0.001, 0.001)
        pan["pool"].scale = (0.001, 0.001, 0.001)

        # Restu seated drowsily on customer waiting bench right-background
        restu = build_restu(faces_dir, loc=(1.40, 1.38, 0.0), rot_z=math.radians(20), backwards_jacket=False, mismatched_shoes=True, col=col)
        restu.set_expression("zombie", f_start)
        restu.keyframe_pose(
            f_start,
            hip_z=0.52,
            torso_rot=(0.14, 0.05, 0),
            head_rot=(0.18, -0.06, 0),
            leg_r=(math.radians(-78), 0, 0),
            leg_l=(math.radians(-78), 0, 0),
        )
        restu.keyframe_pose(f_end, head_rot=(0.24, 0.05, 0))

        # Mechanic crouched beside scooter holding wrench
        mek = build_mekanik(faces_dir, loc=(-0.58, -0.42, 0.0), rot_z=math.radians(145), col=col)
        wrench = build_wrench("MekWrench", loc=(0.04, -0.02, 0.0), parent=mek.hand_r, col=col)
        mek.set_expression("focused", f_start)
        mek.keyframe_pose(
            f_start,
            hip_z=0.38,
            torso_rot=(0.22, 0, 0),
            head_rot=(0.18, 0, 0),
            arm_r=(math.radians(-68), 0, -0.2),
            leg_r=(math.radians(-58), 0, 0),
            leg_l=(math.radians(-42), 0, 0),
        )
        mek.keyframe_pose(cue("wrench"), arm_r=(math.radians(-88), 0, -0.08))
        mek.keyframe_pose(f_end, arm_r=(math.radians(-70), 0, -0.16))

        cam = make_camera("Cam", loc=(0.25, -3.65, 1.48), target=(0.28, 0.55, 1.18), lens=26.0, col=col)
        keyframe_cam(cam, f_start, (0.25, -3.65, 1.48), (0.28, 0.55, 1.18), 26.0)
        keyframe_cam(cam, f_end, (0.05, -2.95, 1.28), (0.18, 0.45, 1.05), 29.0)

    # ------------------------------------------------------------------
    # SCENE 9: REVEAL — Golden oil stream, crispy filter, sniff & lick (SILENCE DROP!)
    # ------------------------------------------------------------------
    elif sid == "scene_09_reveal":
        env = build_workshop_env(scene, tex_dir, col=col)
        lz = env["lift_z"]
        scooter = build_scooter("Scooter", loc=(-0.25, 0.35, lz), rot_z=0.0, body_color=scooter_col, tex_dir=tex_dir, col=col)
        pan = build_drain_pan("DrainPan", loc=(-0.05, 0.16, lz), col=col)
        filt = build_crispy_filter("CrispyFilter", loc=(-0.62, 0.04, lz), tex_dir=tex_dir, col=col)
        filt.rotation_euler = (math.radians(-22), 0, math.radians(-18))

        oil_steam = build_steam_cluster("OilSteam", loc=(-0.05, 0.16, lz + 0.08), count=6, spread=0.25, aroma=True, col=col)
        animate_steam_cluster(oil_steam, f_start, f_end, rise=0.55, phase_speed=0.06)

        mek = build_mekanik(faces_dir, loc=(0.45, -0.35, 0.0), rot_z=math.radians(-12), col=col)
        # Keep Restu seated in background
        restu = build_restu(faces_dir, loc=(1.68, 1.38, 0.0), rot_z=math.radians(20), backwards_jacket=False, mismatched_shoes=True, col=col)
        restu.set_expression("zombie", f_start)
        restu.keyframe_pose(f_start, hip_z=0.52, leg_r=(math.radians(-78), 0, 0), leg_l=(math.radians(-78), 0, 0))

        # Golden oil stream grows cleanly into drain pan
        f_pour = cue("pour")
        pan["stream"].scale = (0.001, 0.001, 0.001)
        pan["stream"].keyframe_insert("scale", frame=f_start)
        pan["stream"].scale = (1.0, 1.0, 1.0)
        pan["stream"].keyframe_insert("scale", frame=f_pour)
        pan["pool"].scale = (0.2, 0.2, 1.0)
        pan["pool"].keyframe_insert("scale", frame=f_start)
        pan["pool"].scale = (1.05, 1.05, 1.0)
        pan["pool"].keyframe_insert("scale", frame=fr(0.55))

        # Beat A (0 -> 0.56): close-up golden oil stream + crispy filter
        # Beat B (0.56 -> 0.78): mechanic shocked, dips finger & sniffs
        # Beat C (0.78 -> 1.0): mechanic closes eyes & licks finger (TENG silence!)
        c_sniff = cue("sniff")
        c_lick = cue("teng")
        mek.set_expression("focused", f_start)
        mek.set_expression("shocked_sniff", c_sniff)
        mek.set_expression("lick_taste", c_lick)

        mek.keyframe_pose(f_start, hip_z=0.45, torso_rot=(0.14, 0, 0), arm_r=(math.radians(-42), 0, -0.2), leg_r=(math.radians(-35), 0, 0))
        mek.keyframe_pose(c_sniff, hip_z=0.54, torso_rot=(0.08, 0, 0), head_rot=(0.06, -0.1, 0), arm_r=(math.radians(-98), 0, math.radians(-18)))
        mek.keyframe_pose(c_lick, hip_z=0.56, torso_rot=(0.02, 0, 0), head_rot=(0.04, 0, 0), arm_r=(math.radians(-115), 0, math.radians(-10)))

        # Camera cuts
        cam = make_camera("Cam", loc=(-0.28, -1.75, 0.64), target=(-0.28, 0.14, 0.42), lens=33.0, col=col)
        keyframe_cam(cam, f_start, (-0.28, -1.75, 0.64), (-0.28, 0.14, 0.42), 33.0)
        keyframe_cam(cam, c_sniff - 1, (-0.26, -1.60, 0.60), (-0.26, 0.14, 0.40), 36.0)
        hold_cut_cam(cam, c_sniff, (-0.26, -1.60, 0.60), (-0.26, 0.14, 0.40), 36.0, (0.48, -1.82, 1.38), (0.45, -0.35, 1.30), 40.0)
        keyframe_cam(cam, f_end, (0.46, -1.58, 1.36), (0.45, -0.35, 1.30), 44.0)

    # ------------------------------------------------------------------
    # SCENE 10: PUNCHLINE — Deadpan mechanic staring straight: "Motornya gurih ya, Mas. Bumbunya apa?"
    # ------------------------------------------------------------------
    elif sid == "scene_10_punchline":
        env = build_workshop_env(scene, tex_dir, col=col)
        lz = env["lift_z"]
        scooter = build_scooter("Scooter", loc=(-0.25, 0.35, lz), rot_z=0.0, body_color=scooter_col, tex_dir=tex_dir, col=col)
        pan = build_drain_pan("DrainPan", loc=(-0.05, 0.16, lz), col=col)
        pan["stream"].scale = (0.001, 0.001, 0.001)
        build_crispy_filter("CrispyFilter", loc=(-0.62, 0.04, lz), tex_dir=tex_dir, col=col)

        mek = build_mekanik(faces_dir, loc=(0.45, -0.35, 0.0), rot_z=math.radians(0), col=col)
        mek.set_expression("deadpan_glare", f_start)
        mek.keyframe_pose(
            f_start,
            hip_z=0.58,
            torso_rot=(0.0, 0.0, 0.0),
            head_rot=(-0.02, 0.0, 0.0),
            arm_r=(math.radians(-105), 0, math.radians(-14)),
            arm_l=(0.08, 0, 0.08),
        )
        # Tiny golden oil droplet on mechanic's raised right fingertip!
        make_sphere("GoldenDrop", 0.025, 0.025, 0.032, make_pbr("DropGold", (0.94, 0.62, 0.08), 0.06, coat=1.0, emission=(0.95, 0.65, 0.1), emission_strength=0.6), loc=(0, -0.02, 0.055), parent=mek.hand_r, col=col)

        cam = make_camera("Cam", loc=(0.42, -1.88, 1.38), target=(0.45, -0.35, 1.30), lens=38.0, col=col)
        keyframe_cam(cam, f_start, (0.42, -1.88, 1.38), (0.45, -0.35, 1.30), 38.0)
        keyframe_cam(cam, f_end, (0.44, -1.72, 1.38), (0.45, -0.35, 1.32), 40.0)

    # ------------------------------------------------------------------
    # SCENE 11: ENDING — Snap zoom-in Restu stiff awkward grin, crickets, HARD CUT TO BLACK
    # ------------------------------------------------------------------
    elif sid == "scene_11_ending":
        env = build_workshop_env(scene, tex_dir, col=col)
        lz = env["lift_z"]
        build_scooter("Scooter", loc=(-0.25, 0.35, lz), rot_z=0.0, body_color=scooter_col, tex_dir=tex_dir, col=col)
        restu = build_restu(faces_dir, loc=(1.78, 1.38, 0.0), rot_z=math.radians(0), backwards_jacket=False, mismatched_shoes=True, col=col)
        restu.set_expression("awkward_grin", f_start)
        restu.keyframe_pose(
            f_start,
            hip_z=0.52,
            torso_rot=(0.0, 0.0, 0.0),
            head_rot=(-0.02, 0.0, 0.0),
            arm_r=(0.12, 0, -0.10),
            arm_l=(0.12, 0, 0.10),
            leg_r=(math.radians(-78), 0, 0),
            leg_l=(math.radians(-78), 0, 0),
        )
        # Seated head height: hip_z (0.52) + torso (0.06) + head_pivot (0.50) + ball (0.22) = ~1.30m!
        cam = make_camera("Cam", loc=(1.76, -0.25, 1.32), target=(1.78, 1.38, 1.30), lens=40.0, col=col)
        # Snap comedic zoom in first 0.25s then hold stiffly with subtle nervous shake
        f_snap = fr(0.10)
        keyframe_cam(cam, f_start, (1.76, -0.75, 1.34), (1.78, 1.38, 1.30), 34.0)
        keyframe_cam(cam, f_snap, (1.77, -0.35, 1.31), (1.78, 1.38, 1.30), 43.0)
        keyframe_cam(cam, f_end, (1.78, -0.25, 1.31), (1.78, 1.38, 1.30), 44.0)

    else:
        raise ValueError(f"Unknown scene id: {sid}")
