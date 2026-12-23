"""Articulated stylized 3D chibi-toy human characters with curved UV-mapped 2D expression face cards."""
import math
from pathlib import Path
import bpy
import bmesh
from .compat import make_empty, make_mesh_obj, add_bevel
from .materials import make_pbr, make_image_mat
from .props import make_box, make_cyl, make_sphere


def _curved_face_bm(radius=0.244, ang_x_deg=44.0, ang_y_deg=38.0, segs_x=14, segs_y=12):
    """Curved spherical UV patch wrapping the front (-Y) side of a stylized toy head."""
    bm = bmesh.new()
    ax = math.radians(ang_x_deg)
    ay = math.radians(ang_y_deg)
    grid = []
    for iy in range(segs_y + 1):
        v = iy / float(segs_y)
        phi = -ay + (2.0 * ay) * v
        row = []
        for ix in range(segs_x + 1):
            u = ix / float(segs_x)
            theta = -ax + (2.0 * ax) * u
            x = radius * math.cos(phi) * math.sin(theta)
            y = -radius * math.cos(phi) * math.cos(theta)
            z = radius * math.sin(phi)
            vert = bm.verts.new((x, y, z))
            row.append((vert, u, v))
        grid.append(row)

    uv_layer = bm.loops.layers.uv.verify()
    for iy in range(segs_y):
        for ix in range(segs_x):
            v00, u00, w00 = grid[iy][ix]
            v10, u10, w10 = grid[iy][ix + 1]
            v11, u11, w11 = grid[iy + 1][ix + 1]
            v01, u01, w01 = grid[iy + 1][ix]
            f = bm.faces.new((v00, v10, v11, v01))
            for loop, uv in zip(f.loops, [(u00, w00), (u10, w10), (u11, w11), (u01, w01)]):
                loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


class CharacterRig:
    """Articulated stylized Indonesian chibi-toy figure facing -Y at rot_z=0, feet at Z=0."""

    def __init__(
        self,
        name: str,
        faces_dir: Path,
        face_prefix: str,
        expressions: list,
        shirt_color=(0.24, 0.42, 0.62),
        pants_color=(0.15, 0.17, 0.22),
        skin_color=(0.88, 0.70, 0.56),
        hair_color=(0.09, 0.08, 0.09),
        loc=(0, 0, 0),
        rot_z=0.0,
        backwards_jacket=False,
        mismatched_shoes=False,
        apron=False,
        mechanic_cap=False,
        hijab_color=None,
        sarung_color=None,
        col=None,
    ):
        self.name = name
        self.col = col
        self.root = make_empty(name, loc=loc, rot=(0, 0, rot_z), col=col)

        m_skin = make_pbr(f"{name}_Skin", color=skin_color, roughness=0.46)
        m_shirt = make_pbr(f"{name}_Shirt", color=shirt_color, roughness=0.68, noise_scale=22, noise_bump=0.03)
        m_pants = make_pbr(f"{name}_Pants", color=pants_color, roughness=0.72, noise_scale=20, noise_bump=0.03)
        m_hair = make_pbr(f"{name}_Hair", color=hair_color, roughness=0.52)
        m_shoe = make_pbr(f"{name}_Shoe", color=(0.08, 0.08, 0.09), roughness=0.35, coat=0.35)
        m_sandal = make_pbr(f"{name}_SandalBlue", color=(0.18, 0.56, 0.88), roughness=0.55)
        m_white = make_pbr(f"{name}_White", color=(0.94, 0.94, 0.92), roughness=0.58)
        m_red = make_pbr(f"{name}_AccentRed", color=(0.78, 0.18, 0.18), roughness=0.55)

        # Pelvis anchor
        self.hips = make_empty(f"{name}_Hips", loc=(0, 0, 0.62), parent=self.root, col=col)
        make_box(f"{name}_Pelvis", (0.36, 0.22, 0.14), m_pants, loc=(0, 0, 0.0), parent=self.hips, col=col, bevel=0.04)

        # Legs & feet (character right=-X, left=+X when facing -Y)
        self.leg_r = make_empty(f"{name}_LegR", loc=(-0.105, 0, -0.04), parent=self.hips, col=col)
        self.leg_l = make_empty(f"{name}_LegL", loc=(0.105, 0, -0.04), parent=self.hips, col=col)
        for leg, side, mat_foot, is_sandal in (
            (self.leg_r, "R", m_shoe, False),
            (self.leg_l, "L", m_sandal if mismatched_shoes else m_shoe, mismatched_shoes),
        ):
            if sarung_color is not None:
                pass
            else:
                make_cyl(f"{name}_Thigh{side}", 0.078, 0.068, 0.46, m_pants, loc=(0, 0, -0.24), parent=leg, col=col)
            if is_sandal:
                # Iconic blue-white Indonesian sandal jepit!
                make_sphere(f"{name}_FootSkin{side}", 0.062, 0.095, 0.042, m_skin, loc=(0, -0.03, -0.49), parent=leg, col=col)
                make_box(f"{name}_SandalSole{side}", (0.125, 0.22, 0.024), m_white, loc=(0, -0.04, -0.535), parent=leg, col=col, bevel=0.008)
                make_box(f"{name}_SandalStrap{side}", (0.11, 0.06, 0.032), m_sandal, loc=(0, -0.055, -0.505), parent=leg, col=col, bevel=0.008)
            else:
                make_box(f"{name}_Shoe{side}", (0.125, 0.22, 0.088), mat_foot, loc=(0, -0.042, -0.51), parent=leg, col=col, bevel=0.028)

        if sarung_color is not None:
            m_sar = make_pbr(f"{name}_Sarung", color=sarung_color, roughness=0.72, noise_scale=14, noise_bump=0.04)
            make_cyl(f"{name}_SarungWrap", 0.20, 0.23, 0.50, m_sar, loc=(0, 0, -0.22), parent=self.hips, col=col)

        # Torso
        self.torso = make_empty(f"{name}_Torso", loc=(0, 0, 0.06), parent=self.hips, col=col)
        make_box(f"{name}_Chest", (0.42, 0.25, 0.44), m_shirt, loc=(0, 0, 0.23), parent=self.torso, col=col, bevel=0.075)
        make_cyl(f"{name}_Collar", 0.085, 0.095, 0.07, m_white, loc=(0, 0, 0.45), parent=self.torso, col=col)

        if backwards_jacket:
            # Backwards jacket gag: hood hangs on CHEST (-Y), white laundry size tag sticks out front collar!
            make_sphere(f"{name}_BackHoodOnFront", 0.145, 0.095, 0.125, m_shirt, loc=(0, -0.155, 0.34), parent=self.torso, col=col)
            make_box(f"{name}_ZipperBack", (0.022, 0.015, 0.38), m_white, loc=(0, 0.132, 0.22), parent=self.torso, col=col)
            make_box(f"{name}_SizeTag", (0.055, 0.01, 0.075), m_white, loc=(0.03, -0.105, 0.455), rot=(math.radians(-22), 0, math.radians(10)), parent=self.torso, col=col)

        if mechanic_cap:
            # Subtle red chest pocket & stripe accent for workshop uniform
            make_box(f"{name}_UniformStripe", (0.43, 0.26, 0.055), m_red, loc=(0, 0, 0.28), parent=self.torso, col=col, bevel=0.01)
            make_box(f"{name}_Pocket", (0.10, 0.02, 0.09), m_red, loc=(-0.11, -0.132, 0.31), parent=self.torso, col=col)

        if apron:
            m_apron = make_pbr(f"{name}_Apron", color=(0.96, 0.90, 0.72), roughness=0.72)
            make_box(f"{name}_ApronBib", (0.31, 0.03, 0.35), m_apron, loc=(0, -0.132, 0.20), parent=self.torso, col=col, bevel=0.012)
            make_box(f"{name}_ApronSkirt", (0.44, 0.04, 0.36), m_apron, loc=(0, -0.132, -0.12), parent=self.torso, col=col, bevel=0.015)
            make_box(f"{name}_ApronBand", (0.45, 0.27, 0.038), m_red, loc=(0, 0, 0.05), parent=self.torso, col=col, bevel=0.008)

        # Arms (right = -X, left = +X)
        self.arm_r = make_empty(f"{name}_ArmR", loc=(-0.255, 0, 0.37), parent=self.torso, col=col)
        self.arm_l = make_empty(f"{name}_ArmL", loc=(0.255, 0, 0.37), parent=self.torso, col=col)
        self.hand_r = make_empty(f"{name}_HandR", loc=(0, 0, -0.37), parent=self.arm_r, col=col)
        self.hand_l = make_empty(f"{name}_HandL", loc=(0, 0, -0.37), parent=self.arm_l, col=col)

        for arm, hand, side in ((self.arm_r, self.hand_r, "R"), (self.arm_l, self.hand_l, "L")):
            make_sphere(f"{name}_Shoulder{side}", 0.072, 0.072, 0.072, m_shirt, parent=arm, col=col)
            make_cyl(f"{name}_Sleeve{side}", 0.068, 0.058, 0.20, m_shirt, loc=(0, 0, -0.10), parent=arm, col=col)
            make_cyl(f"{name}_Forearm{side}", 0.052, 0.046, 0.19, m_skin, loc=(0, 0, -0.26), parent=arm, col=col)
            make_sphere(f"{name}_Palm{side}", 0.054, 0.048, 0.056, m_skin, loc=(0, 0, 0.0), parent=hand, col=col)

        # Neck & Head
        self.head = make_empty(f"{name}_HeadPivot", loc=(0, 0, 0.50), parent=self.torso, col=col)
        make_cyl(f"{name}_Neck", 0.072, 0.076, 0.11, m_skin, loc=(0, 0, 0.0), parent=self.head, col=col)
        make_sphere(f"{name}_HeadBall", 0.24, 0.23, 0.24, m_skin, loc=(0, 0, 0.22), parent=self.head, col=col, segs=28, rings=18)

        # Ears
        for sx in (-0.235, 0.235):
            make_sphere(f"{name}_Ear_{sx:.2f}", 0.042, 0.028, 0.058, m_skin, loc=(sx, 0.01, 0.22), parent=self.head, col=col)

        # Hair / Hijab / Mechanic Cap
        if hijab_color is not None:
            m_hj = make_pbr(f"{name}_Hijab", color=hijab_color, roughness=0.68)
            make_sphere(f"{name}_HijabWrap", 0.258, 0.245, 0.255, m_hj, loc=(0, 0.045, 0.245), parent=self.head, col=col)
            make_sphere(f"{name}_HijabDrape", 0.235, 0.18, 0.18, m_hj, loc=(0, 0.03, 0.04), parent=self.head, col=col)
        elif mechanic_cap:
            m_cap = make_pbr(f"{name}_CapNavy", color=(0.12, 0.20, 0.36), roughness=0.58)
            make_sphere(f"{name}_CapDome", 0.252, 0.245, 0.16, m_cap, loc=(0, 0.015, 0.34), parent=self.head, col=col)
            # Visor facing -Y
            make_box(f"{name}_CapVisor", (0.28, 0.18, 0.024), m_red, loc=(0, -0.20, 0.33), rot=(math.radians(10), 0, 0), parent=self.head, col=col, bevel=0.008)
            make_box(f"{name}_CapLogo", (0.09, 0.02, 0.065), m_white, loc=(0, -0.215, 0.395), parent=self.head, col=col)
            # Hair back sides
            make_sphere(f"{name}_HairBack", 0.232, 0.17, 0.16, m_hair, loc=(0, 0.08, 0.21), parent=self.head, col=col)
        else:
            # Slightly messy sleepy bedhead hair!
            make_sphere(f"{name}_HairTop", 0.255, 0.242, 0.175, m_hair, loc=(0, 0.03, 0.33), parent=self.head, col=col)
            make_sphere(f"{name}_HairBack", 0.242, 0.16, 0.19, m_hair, loc=(0, 0.095, 0.22), parent=self.head, col=col)
            # Messy cowlick tufts for comedy silhouette!
            make_sphere(f"{name}_Tuft1", 0.065, 0.055, 0.095, m_hair, loc=(-0.09, -0.05, 0.46), rot=(math.radians(-18), math.radians(-26), 0), parent=self.head, col=col)
            make_sphere(f"{name}_Tuft2", 0.055, 0.05, 0.085, m_hair, loc=(0.08, -0.04, 0.45), rot=(math.radians(-12), math.radians(32), 0), parent=self.head, col=col)
            make_sphere(f"{name}_Bangs", 0.21, 0.075, 0.062, m_hair, loc=(0, -0.175, 0.375), parent=self.head, col=col)

        # Curved 2D Expression Face Cards (swapped cleanly via keyframed scale!)
        self.face_cards = {}
        for expr in expressions:
            img_p = Path(faces_dir) / f"{face_prefix}_{expr}.png"
            mat = make_image_mat(f"Face_{name}_{expr}", str(img_p), alpha_blend=True, emission_strength=0.14, roughness=0.55)
            card = make_mesh_obj(
                f"{name}_Face_{expr}",
                _curved_face_bm(radius=0.2435, ang_x_deg=44.0, ang_y_deg=36.0),
                mat,
                loc=(0, 0.0, 0.22),
                parent=self.head,
                col=col,
                smooth=True,
            )
            self.face_cards[expr] = card

        # Default hide all except first
        for i, expr in enumerate(expressions):
            sc = (1.0, 1.0, 1.0) if i == 0 else (0.0001, 0.0001, 0.0001)
            self.face_cards[expr].scale = sc

    def set_expression(self, expr: str, frame: int):
        for k, obj in self.face_cards.items():
            sc = (1.0, 1.0, 1.0) if k == expr else (0.0001, 0.0001, 0.0001)
            obj.scale = sc
            obj.keyframe_insert("scale", frame=frame)
            # Make swap instant (CONSTANT) cleanly if possible
            try:
                ad = obj.animation_data
                if ad and ad.action and hasattr(ad.action, "fcurves"):
                    for fc in ad.action.fcurves:
                        for kp in fc.keyframe_points:
                            kp.interpolation = "CONSTANT"
            except Exception:
                pass

    def keyframe_pose(
        self,
        frame: int,
        loc=None,
        rot_z=None,
        hip_z=None,
        torso_rot=None,
        head_rot=None,
        arm_r=None,
        arm_l=None,
        leg_r=None,
        leg_l=None,
    ):
        if loc is not None:
            self.root.location = loc
            self.root.keyframe_insert("location", frame=frame)
        if rot_z is not None:
            self.root.rotation_euler = (0.0, 0.0, rot_z)
            self.root.keyframe_insert("rotation_euler", frame=frame)
        if hip_z is not None:
            self.hips.location = (0.0, 0.0, hip_z)
            self.hips.keyframe_insert("location", frame=frame)
        if torso_rot is not None:
            self.torso.rotation_euler = torso_rot
            self.torso.keyframe_insert("rotation_euler", frame=frame)
        if head_rot is not None:
            self.head.rotation_euler = head_rot
            self.head.keyframe_insert("rotation_euler", frame=frame)
        if arm_r is not None:
            self.arm_r.rotation_euler = arm_r
            self.arm_r.keyframe_insert("rotation_euler", frame=frame)
        if arm_l is not None:
            self.arm_l.rotation_euler = arm_l
            self.arm_l.keyframe_insert("rotation_euler", frame=frame)
        if leg_r is not None:
            self.leg_r.rotation_euler = leg_r
            self.leg_r.keyframe_insert("rotation_euler", frame=frame)
        if leg_l is not None:
            self.leg_l.rotation_euler = leg_l
            self.leg_l.keyframe_insert("rotation_euler", frame=frame)


def build_restu(faces_dir, loc=(0, 0, 0), rot_z=0.0, backwards_jacket=True, mismatched_shoes=True, apron=False, col=None):
    return CharacterRig(
        name="Restu",
        faces_dir=faces_dir,
        face_prefix="restu",
        expressions=["zombie", "blink_drowsy", "squint_idea", "nod_satisfied", "chef_focused", "awkward_grin"],
        shirt_color=(0.20, 0.38, 0.56),   # tired commuter navy-slate jacket
        pants_color=(0.14, 0.15, 0.19),
        skin_color=(0.88, 0.70, 0.56),
        hair_color=(0.08, 0.07, 0.08),
        loc=loc,
        rot_z=rot_z,
        backwards_jacket=backwards_jacket,
        mismatched_shoes=mismatched_shoes,
        apron=apron,
        col=col,
    )


def build_mekanik(faces_dir, loc=(0, 0, 0), rot_z=0.0, col=None):
    return CharacterRig(
        name="Mekanik",
        faces_dir=faces_dir,
        face_prefix="mekanik",
        expressions=["focused", "shocked_sniff", "lick_taste", "deadpan_glare"],
        shirt_color=(0.14, 0.24, 0.44),
        pants_color=(0.12, 0.13, 0.17),
        skin_color=(0.84, 0.64, 0.50),
        hair_color=(0.10, 0.09, 0.09),
        loc=loc,
        rot_z=rot_z,
        mechanic_cap=True,
        col=col,
    )


def build_villager(name, faces_dir, loc=(0, 0, 0), rot_z=0.0, is_ibu=False, col=None):
    return CharacterRig(
        name=name,
        faces_dir=faces_dir,
        face_prefix="villager",
        expressions=["sniff"],
        shirt_color=(0.76, 0.42, 0.52) if is_ibu else (0.28, 0.54, 0.38),
        pants_color=(0.30, 0.22, 0.28) if is_ibu else (0.18, 0.22, 0.24),
        skin_color=(0.86, 0.67, 0.53),
        loc=loc,
        rot_z=rot_z,
        hijab_color=(0.94, 0.78, 0.56) if is_ibu else None,
        sarung_color=None if is_ibu else (0.20, 0.36, 0.30),
        col=col,
    )
