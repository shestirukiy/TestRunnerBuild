"""Build Spine 3.8.75 anatomical skeleton + weighted geodesic meshes + athletic running
animations for all 3 policeman variants (stage1_fat, stage2_fit, stage3_marathon).

Outputs:
1. Standalone Spine asset:
     Полицейский/spine_export/policeman.{json,atlas,png}
   (animations: `police_1_fat`, `police_2_fit`, `police_3_marathon`, `police_all_3`)
2. Integrated directly into Kep's viewer:
     Кеп/spine_export/cap_all_poses.{json,atlas} + policeman.png
   (adds `police_1_fat`, `police_2_fit`, `police_3_marathon` directly alongside Kep clips!)
3. Bone placement QA sheet:
     Полицейский/bone_placement_policeman.png
"""
import copy
import json
import math
import os
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

POL_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = POL_DIR.parent
KEP_DIR = PROJECT_ROOT / "Кеп"
PARTS_DIR = POL_DIR / "parts"
EXPORT_DIR = POL_DIR / "spine_export"
KEP_EXPORT_DIR = KEP_DIR / "spine_export"

sys.path.insert(0, str(KEP_DIR))
import build_kep_anatomical as bka  # noqa: E402
import kep_animations as ka        # noqa: E402

TEX_SCALE = 0.642  # Matches policeman height (~790-810 px) cleanly to Kep (756 px)

STAGE_CONFIGS = [
    {
        "stage": "stage1_fat",
        "rig": "pol_fat",
        "anim": "police_1_fat",
        "T": 0.70,
        "leg_amp": 25.0,
        "knee_amp": 20.0,
        "hop_scale": 0.85,
        "contact": 0.28,
        "squash": 0.080,
        "stretch": 0.040,
        "pelvis_rot": 2.4,
        "chest_rot": 4.2,
        "chest_lean": -5.0,
        "head_nod": 1.6,
        "arm_near_center": -105.0,
        "arm_near_amp": 40.0,
        "arm_far_back_drop": 108.0,
    },
    {
        "stage": "stage2_fit",
        "rig": "pol_fit",
        "anim": "police_2_fit",
        "T": 0.65,
        "leg_amp": 28.0,
        "knee_amp": 23.0,
        "hop_scale": 1.02,
        "contact": 0.25,
        "squash": 0.065,
        "stretch": 0.045,
        "pelvis_rot": 2.6,
        "chest_rot": 4.6,
        "chest_lean": -6.5,
        "head_nod": 1.8,
        "arm_near_center": -104.0,
        "arm_near_amp": 41.0,
        "arm_far_back_drop": 112.0,
    },
    {
        "stage": "stage3_marathon",
        "rig": "pol_marathon",
        "anim": "police_3_marathon",
        "T": 0.61,
        "leg_amp": 30.0,
        "knee_amp": 25.0,
        "hop_scale": 1.12,
        "contact": 0.23,
        "squash": 0.055,
        "stretch": 0.048,
        "pelvis_rot": 2.5,
        "chest_rot": 4.5,
        "chest_lean": -7.5,
        "head_nod": 1.6,
        "arm_near_center": -108.0,
        "arm_near_amp": 42.0,
        "arm_far_back_drop": 116.0,
    },
]

PART_NAMES = [
    "head",
    "torso",
    "arm_near",
    "arm_far",
    "leg_near_front",
    "leg_far_back",
    "leg_near_back",
    "leg_far_front",
]


def _scale_im(im: Image.Image, scale: float) -> Image.Image:
    w, h = im.size
    nw = max(4, int(round(w * scale)))
    nh = max(4, int(round(h * scale)))
    return im.resize((nw, nh), Image.Resampling.LANCZOS)


def pack_policeman_atlas():
    """Scale and shelf-pack all 24 policeman parts into `policeman.png` + `.atlas`."""
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    sprites = {}
    items = []
    for cfg in STAGE_CONFIGS:
        st = cfg["stage"]
        sdir = PARTS_DIR / st
        for pname in PART_NAMES:
            att_name = f"{cfg['rig']}_{pname}"
            im_raw = Image.open(sdir / f"{pname}.png").convert("RGBA")
            im_sc = _scale_im(im_raw, TEX_SCALE)
            sprites[att_name] = im_sc
            items.append((att_name, im_sc))

    max_w = 2048
    pad = 4
    x, y, row_h = pad, pad, 0
    placements = {}
    # Tallest first for compact shelf packing
    for att_name, im in sorted(items, key=lambda kv: -kv[1].height):
        w, h = im.size
        if x + w + pad > max_w:
            x = pad
            y += row_h + pad
            row_h = 0
        placements[att_name] = (x, y, w, h)
        x += w + pad
        row_h = max(row_h, h)

    atlas_w = max_w
    atlas_h = ((y + row_h + pad + 3) // 4) * 4
    atlas_im = Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0))
    for att_name, (px, py, _, _) in placements.items():
        atlas_im.paste(sprites[att_name], (px, py))

    png_path = EXPORT_DIR / "policeman.png"
    atlas_path = EXPORT_DIR / "policeman.atlas"
    atlas_im.save(png_path)

    atlas_block = [
        "policeman.png",
        f"size: {atlas_w},{atlas_h}",
        "format: RGBA8888",
        "filter: Linear,Linear",
        "repeat: none",
    ]
    for att_name, (px, py, w, h) in placements.items():
        atlas_block.extend([
            att_name,
            "  rotate: false",
            f"  xy: {px}, {py}",
            f"  size: {w}, {h}",
            f"  orig: {w}, {h}",
            "  offset: 0, 0",
            "  index: -1",
        ])

    with open(atlas_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(atlas_block) + "\n")

    print(f"Packed policeman atlas: {atlas_w}x{atlas_h} ({len(placements)} sprites) -> {png_path}")
    return sprites, atlas_block


def _find_lowest_foot_y(layout, sprites, rig):
    """Find canvas pixel Y of the bottommost foot pixel in Phase 1."""
    max_y = 0
    for pname in ("leg_near_front", "leg_far_back"):
        info = layout["parts"][pname]
        im = Image.open(PARTS_DIR / layout["stage"] / info["file"]).convert("RGBA")
        arr = np.array(im)
        ys = np.where(arr[:, :, 3] > 20)[0]
        if len(ys):
            max_y = max(max_y, info["xy"][1] + int(ys.max()))
    return float(max_y)


def _layer_from_layout(att_name, im_sc, xy_px, center_x_px, foot_y_px, scale=TEX_SCALE):
    """Create a Kep-compatible layer dict at scaled Spine coordinates (y up, sole ~ 0)."""
    x_px, y_px = xy_px
    # Unscaled center in original canvas
    orig_w = im_sc.width / scale
    orig_h = im_sc.height / scale
    cx = x_px + orig_w * 0.5
    cy = y_px + orig_h * 0.5
    tx = (cx - center_x_px) * scale
    ty = (foot_y_px - cy) * scale
    return {
        "att": att_name,
        "im": im_sc,
        "tx": float(tx),
        "ty": float(ty),
        "rot": 0.0,
        "sx": 1.0,
        "sy": 1.0,
        "x0": float(tx - im_sc.width * 0.5),
        "x1": float(tx + im_sc.width * 0.5),
        "y0": float(ty - im_sc.height * 0.5),
        "y1": float(ty + im_sc.height * 0.5),
    }


def _to_spine(px_pt, center_x_px, foot_y_px, scale=TEX_SCALE):
    return np.array([
        (px_pt[0] - center_x_px) * scale,
        (foot_y_px - px_pt[1]) * scale,
    ], dtype=float)


def build_stage_anatomy(cfg, sprites):
    """Trace smooth multi-bone limbs and build Spine core/limb segments for one policeman stage."""
    st = cfg["stage"]
    rig = cfg["rig"]
    layout = json.loads((PARTS_DIR / st / "layout.json").read_text(encoding="utf-8"))
    piv_px = layout["pivots_px"]
    foot_y_px = _find_lowest_foot_y(layout, sprites, rig)
    center_x_px = float(piv_px["body"][0])

    layers = {}
    for pname in PART_NAMES:
        att_name = f"{rig}_{pname}"
        pinfo = layout["parts"][pname]
        layers[pname] = _layer_from_layout(att_name, sprites[att_name], pinfo["xy"], center_x_px, foot_y_px)

    body_p = _to_spine(piv_px["body"], center_x_px, foot_y_px)
    chest_p = _to_spine(piv_px["chest"], center_x_px, foot_y_px)
    head_p = _to_spine(piv_px["head"], center_x_px, foot_y_px)
    head_tip = np.array([head_p[0], layers["head"]["y1"] - 14.0], dtype=float)

    arm_n_sh = _to_spine(piv_px["arm_near"], center_x_px, foot_y_px)
    arm_f_sh = _to_spine(piv_px["arm_far"], center_x_px, foot_y_px)
    leg_n_hp = _to_spine(piv_px["leg_near"], center_x_px, foot_y_px)
    leg_f_hp = _to_spine(piv_px["leg_far"], center_x_px, foot_y_px)

    def trace_chain(layer, anchor_sp, is_leg=True, style="noodle"):
        mask = np.array(layer["im"])[:, :, 3] > 20
        anchor_px = bka.spine_to_local_px(layer, anchor_sp[0], anchor_sp[1])
        pts_px = bka.trace_limb_chain(mask, anchor_px, is_leg=is_leg, style=style)
        return [bka.local_px_to_spine(layer, qx, qy) for qx, qy in pts_px]

    chains = {
        "arm_near": trace_chain(layers["arm_near"], arm_n_sh, is_leg=False, style="noodle"),
        "arm_far": trace_chain(layers["arm_far"], arm_f_sh, is_leg=False, style="noodle"),
        "p1_leg_near": trace_chain(layers["leg_near_front"], leg_n_hp, is_leg=True, style="noodle"),
        "p1_leg_far": trace_chain(layers["leg_far_back"], leg_f_hp, is_leg=True, style="noodle"),
        "p2_leg_near": trace_chain(layers["leg_near_back"], leg_n_hp, is_leg=True, style="noodle"),
        "p2_leg_far": trace_chain(layers["leg_far_front"], leg_f_hp, is_leg=True, style="noodle"),
    }

    # Verify trace starts near root and goes to extremity (auto-reverse if arm_far traced fist->shoulder)
    for cname, sh_pt in (("arm_near", arm_n_sh), ("arm_far", arm_f_sh)):
        pts = chains[cname]
        if np.linalg.norm(pts[-1] - sh_pt) < np.linalg.norm(pts[0] - sh_pt):
            chains[cname] = list(reversed(pts))

    for cname, hp_pt in (
        ("p1_leg_near", leg_n_hp), ("p1_leg_far", leg_f_hp),
        ("p2_leg_near", leg_n_hp), ("p2_leg_far", leg_f_hp),
    ):
        pts = chains[cname]
        if np.linalg.norm(pts[-1] - hp_pt) < np.linalg.norm(pts[0] - hp_pt):
            chains[cname] = list(reversed(pts))

    chain_segments = {}
    for cname, pts in chains.items():
        sffx = bka.chain_suffixes(cname, len(pts) - 1)
        chain_segments[cname] = [
            (f"{cname}{sf}", pts[i], pts[i + 1]) for i, sf in enumerate(sffx)
        ]

    core_segments = [
        ("body", None, body_p, chest_p),
        ("chest", "body", chest_p, head_p),
        ("head", "chest", head_p, head_tip),
    ]

    return {
        "cfg": cfg,
        "rig": rig,
        "layout": layout,
        "foot_y_px": foot_y_px,
        "center_x_px": center_x_px,
        "layers": layers,
        "pivots": {"body": body_p, "chest": chest_p, "head": head_p},
        "core_segments": core_segments,
        "chains": chains,
        "chain_segments": chain_segments,
    }


def build_policeman_skeleton(anatomies, setup_x_map):
    """Build Spine 3.8.75 bones, slots, and weighted meshes for all 3 policeman stages."""
    bones = []
    bind = {}
    world_angle = {}
    slots = []
    skin_attachments = {}
    rig_slots = {}

    for rig, ana in anatomies.items():
        bones.append({
            "name": rig,
            "parent": "root",
            "x": float(setup_x_map[rig]),
            "y": 0.0,
            "color": "6eb5ffff",
        })
        bind[rig] = bka.mat(0, 0, 0)
        rig_slots[rig] = []

        world_pos = {}
        for role, parent, p, target in ana["core_segments"]:
            pa = world_angle[(rig, parent)] if parent else 0.0
            ppos = world_pos[(rig, parent)] if parent else np.zeros(2)
            q = p - ppos
            q = np.array([[math.cos(pa), math.sin(pa)], [-math.sin(pa), math.cos(pa)]]) @ q
            ang = math.atan2((target - p)[1], (target - p)[0])
            world_pos[(rig, role)] = p
            world_angle[(rig, role)] = ang
            bname = f"{rig}_{role}"
            bdict = {
                "name": bname,
                "parent": f"{rig}_{parent}" if parent else rig,
                "x": round(float(q[0]), 4),
                "y": round(float(q[1]), 4),
                "rotation": round(math.degrees(ang - pa), 4),
                "length": round(float(np.linalg.norm(target - p)), 4),
            }
            if role == "head":
                bdict["transform"] = "noScale"
            bones.append(bdict)
            bind[bname] = bka.mat_rad(p[0], p[1], ang)

        for cname, segs in ana["chain_segments"].items():
            parent_role = "body" if "_leg_" in cname else "chest"
            prev_role = parent_role
            prev_name = f"{rig}_{parent_role}"
            for brole, p0, p1 in segs:
                ang = math.atan2((p1 - p0)[1], (p1 - p0)[0])
                q = (np.linalg.inv(bind[prev_name]) @ np.r_[p0, 1.0])[:2]
                bname = f"{rig}_{brole}"
                bones.append({
                    "name": bname,
                    "parent": prev_name,
                    "x": round(float(q[0]), 4),
                    "y": round(float(q[1]), 4),
                    "rotation": round(math.degrees(ang - world_angle[(rig, prev_role)]), 4),
                    "length": round(float(np.linalg.norm(p1 - p0)), 4),
                })
                bind[bname] = bka.mat_rad(p0[0], p0[1], ang)
                world_angle[(rig, brole)] = ang
                prev_role = brole
                prev_name = bname

    # Compute exact bone indices matching final bone array [`root` + police bones]
    all_bones_with_root = [{"name": "root"}] + bones
    bone_index = {b["name"]: idx for idx, b in enumerate(all_bones_with_root)}

    # Draw order per stage: arm_far -> far legs -> near legs -> torso -> head -> arm_near
    SLOT_SPEC = [
        ("arm_far", "arm_far"),
        ("leg_far_back", "p1_leg_far"),
        ("leg_far_front", "p2_leg_far"),
        ("leg_near_back", "p2_leg_near"),
        ("leg_near_front", "p1_leg_near"),
        ("torso", "core"),
        ("head", "head"),
        ("arm_near", "arm_near"),
    ]

    for rig, ana in anatomies.items():
        layers = ana["layers"]
        for pname, kind in SLOT_SPEC:
            layer = layers[pname]
            att_key = layer["att"]
            sname = f"{rig}_s_{pname}"
            if kind == "head":
                bname = f"{rig}_head"
                att_data = bka.build_region_attachment(layer, bind[bname], math.degrees(world_angle[(rig, "head")]))
            elif kind == "core":
                bname = f"{rig}_body"
                torso_segs = [(r, p0, p1) for r, _pr, p0, p1 in ana["core_segments"] if not r.startswith("head")]
                att_data = bka.build_segments_weighted_mesh(rig, layer, torso_segs, bind, bone_index)
            else:
                bname = f"{rig}_{kind}"
                att_data = bka.build_weighted_mesh(
                    rig, layer, [kind], ana, bind, bone_index,
                    extra_anchor_role=None, crotch_anchor_role=None,
                )
            slots.append({"name": sname, "bone": bname, "attachment": att_key})
            skin_attachments[sname] = {att_key: att_data}
            rig_slots[rig].append((sname, att_key))

    return {
        "bones": bones,
        "bind": bind,
        "bone_index": bone_index,
        "world_angle": world_angle,
        "slots": slots,
        "skin_attachments": skin_attachments,
        "rig_slots": rig_slots,
    }


def _apply_athletic_legs(anim, skel, rig, T, leg_amp=28.0, knee_amp=23.0, n_steps=12):
    """Compact athletic 2-phase meet-halfway stride:
    - Phase 1 (`p1_leg_*`, visible [0, T/2)): `leg_near` FORWARD, `leg_far` BACKWARD (swapped at t=0, T/2).
    - Phase 2 (`p2_leg_*`, visible [T/2, T)):  `leg_far` FORWARD, `leg_near` BACKWARD.
    Uses smaller, disciplined athletic leg arcs (`leg_amp ~ 25-30 deg` vs Kep's 64 deg sprawl).
    """
    half = T * 0.5
    bones = {b["name"]: b for b in skel["bones"]}

    def chain_roles(prefix):
        cur = f"{rig}_{prefix}"
        out = []
        by_parent = {}
        for b in skel["bones"]:
            by_parent.setdefault(b.get("parent"), []).append(b["name"])
        while cur in bones:
            out.append(cur[len(rig) + 1:])
            children = [c for c in by_parent.get(cur, []) if c.startswith(f"{rig}_{prefix}")]
            if not children:
                break
            cur = children[0]
        return out

    ch_map = {
        "p1": {"leg_near": chain_roles("p1_leg_near"), "leg_far": chain_roles("p1_leg_far")},
        "p2": {"leg_near": chain_roles("p2_leg_near"), "leg_far": chain_roles("p2_leg_far")},
    }

    body_rot = bones[f"{rig}_body"].get("rotation", 0.0)
    def world_to_body_local(wx, wy):
        pa = math.radians(body_rot)
        ca, sa = math.cos(pa), math.sin(pa)
        return (ca * wx + sa * wy, -sa * wx + ca * wy)

    def base_window(phase, u):
        c = 0.5 * (1.0 + math.cos(2.0 * math.pi * u))
        w0 = ka._smoothstep(1.0 - u / 0.5) if u < 0.5 else 0.0
        w1 = ka._smoothstep((u - 0.5) / 0.5) if u > 0.5 else 0.0
        fold_first = math.sin(math.pi * (u / 0.5)) if u < 0.5 else 0.0
        fold_second = math.sin(math.pi * ((u - 0.5) / 0.5)) if u > 0.5 else 0.0
        d = {}
        tr_near = world_to_body_local(-10.0 * c, 0.0)
        tr_far = world_to_body_local(8.0 * c, 2.0 * c)

        if phase == "p1":
            # Native p1 art at u=0.5: leg_near is FORWARD, leg_far is BACKWARD.
            # On [0..0.5) (w0): leg_near swings UP/FWD to forward reach; leg_far pushes BACK (stance).
            # On (0.5..1] (w1): leg_near plants DOWN into stance; leg_far folds UP into forward swing.
            swing_near, stance_near = w0, w1
            swing_far, stance_far = w1, w0
            d[ch_map["p1"]["leg_far"][0]] = {"rotate": +leg_amp * c + 14.0 * swing_far - 4.0 * stance_far, "translate": tr_far}
            d[ch_map["p1"]["leg_near"][0]] = {"rotate": -leg_amp * c + 14.0 * swing_near - 4.0 * stance_near, "translate": tr_near}
            f_near, f_far = fold_first, fold_second
        else:
            # Native p2 art at u=0.5: leg_far is FORWARD, leg_near is BACKWARD.
            swing_far, stance_far = w0, w1
            swing_near, stance_near = w1, w0
            d[ch_map["p2"]["leg_far"][0]] = {"rotate": -leg_amp * c + 14.0 * swing_far - 4.0 * stance_far, "translate": tr_far}
            d[ch_map["p2"]["leg_near"][0]] = {"rotate": +leg_amp * c + 14.0 * swing_near - 4.0 * stance_near, "translate": tr_near}
            f_far, f_near = fold_first, fold_second

        for base_leg, fold, sw, st in (
            ("leg_far", f_far, swing_far, stance_far),
            ("leg_near", f_near, swing_near, stance_near),
        ):
            ch = ch_map[phase][base_leg]
            if len(ch) >= 2:
                d[ch[1]] = {"rotate": -knee_amp * 0.45 * fold - 30.0 * sw + 10.0 * st}
            if len(ch) >= 3:
                d[ch[2]] = {"rotate": -knee_amp * 0.50 * fold - 24.0 * sw + 14.0 * st}
        return d

    def fk_phase(phase, deltas):
        Wd = {rig: ka._mat2d(0.0, 0.0, 0.0)}
        body_b = bones[f"{rig}_body"]
        Wd[f"{rig}_body"] = Wd[rig] @ ka._mat2d(body_b.get("x", 0.0), body_b.get("y", 0.0), body_b.get("rotation", 0.0))
        for base_leg in ("leg_far", "leg_near"):
            for role in ch_map[phase][base_leg]:
                bname = f"{rig}_{role}"
                b = bones[bname]
                dd = deltas.get(role, {})
                tx, ty = dd.get("translate", (0.0, 0.0))
                rot = dd.get("rotate", 0.0)
                Wd[bname] = Wd[b["parent"]] @ ka._mat2d(
                    b.get("x", 0.0) + tx, b.get("y", 0.0) + ty, b.get("rotation", 0.0) + rot
                )
        return Wd

    def solve_swap(pa, ua, pb, ub):
        da, db = base_window(pa, ua), base_window(pb, ub)
        Wa, Wb = fk_phase(pa, da), fk_phase(pb, db)
        ca, cb = {}, {}
        for base_leg in ("leg_far", "leg_near"):
            chain_a = ch_map[pa][base_leg]
            chain_b = ch_map[pb][base_leg]
            target_parent = {}
            for role_a, role_b in zip(chain_a, chain_b):
                Ma = Wa[f"{rig}_{role_a}"]
                Mb = Wb[f"{rig}_{role_b}"]
                P = (ka._mat_pos(Ma) + ka._mat_pos(Mb)) * 0.5
                A = ka._circ_mean_deg(ka._mat_angle(Ma), ka._mat_angle(Mb))
                for ph, role, Wx, dx, out in (
                    (pa, role_a, Wa, da, ca),
                    (pb, role_b, Wb, db, cb),
                ):
                    bname = f"{rig}_{role}"
                    b = bones[bname]
                    parent = b["parent"]
                    pw = target_parent.get((ph, parent), Wx[parent])
                    cur = dx.get(role, {})
                    cur_t = cur.get("translate", (0.0, 0.0))
                    cur_r = cur.get("rotate", 0.0)
                    local_p = np.linalg.inv(pw) @ np.array([P[0], P[1], 1.0])
                    out[role] = {
                        "translate": (
                            float(local_p[0] - b.get("x", 0.0) - cur_t[0]),
                            float(local_p[1] - b.get("y", 0.0) - cur_t[1]),
                        ),
                        "rotate": float(ka._wrap_deg(A - ka._mat_angle(pw) - b.get("rotation", 0.0) - cur_r)),
                    }
                    target_parent[(ph, bname)] = ka._mat2d(P[0], P[1], A)
        return ca, cb

    # At t = T/2: p1(1) <-> p2(0); at t = 0/T: p2(1) <-> p1(0)
    s1_a, s1_b = solve_swap("p1", 1.0, "p2", 0.0)
    s2_b, s2_a = solve_swap("p2", 1.0, "p1", 0.0)
    corr_map = {"p1": (s2_a, s1_a), "p2": (s1_b, s2_b)}

    def eval_corrected(ph, u):
        d = {k: dict(v) for k, v in base_window(ph, u).items()}
        c0, c1 = corr_map[ph]
        ws = ka._smoothstep(1.0 - u / 0.5) if u < 0.5 else 0.0
        we = ka._smoothstep((u - 0.5) / 0.5) if u > 0.5 else 0.0
        for c, w in ((c0, ws), (c1, we)):
            if w <= 0.0:
                continue
            for role, kinds in c.items():
                dd = d.setdefault(role, {})
                if "rotate" in kinds:
                    dd["rotate"] = dd.get("rotate", 0.0) + w * kinds["rotate"]
                if "translate" in kinds:
                    t0 = dd.get("translate", (0.0, 0.0))
                    tv = kinds["translate"]
                    dd["translate"] = (t0[0] + w * tv[0], t0[1] + w * tv[1])
        return d

    for k, ph in enumerate(("p1", "p2")):
        t0 = k * half
        samples = [(i / n_steps, eval_corrected(ph, i / n_steps)) for i in range(n_steps + 1)]
        all_roles = ch_map[ph]["leg_far"] + ch_map[ph]["leg_near"]
        for role in all_roles:
            bname = f"{rig}_{role}"
            rot_keys, tr_keys = [], []
            for u, d in samples:
                t = round(t0 + u * half, 4)
                dd = d.get(role, {})
                rot_keys.append({"time": t, "angle": round(float(dd.get("rotate", 0.0)), 3)})
                tx, ty = dd.get("translate", (0.0, 0.0))
                tr_keys.append({"time": t, "x": round(float(tx), 3), "y": round(float(ty), 3)})
            if k == 0:
                rot_keys.append(dict(rot_keys[0], time=round(T, 4)))
                tr_keys.append(dict(tr_keys[0], time=round(T, 4)))
            else:
                rot_keys.insert(0, dict(rot_keys[-1], time=0.0))
                tr_keys.insert(0, dict(tr_keys[-1], time=0.0))
            btl = anim["bones"].setdefault(bname, {})
            btl["rotate"] = rot_keys
            btl["translate"] = tr_keys


def _heavy_run(anim, skel, T, rel_x, lineup=False):
    """Two heavy contacts per loop. Keep the leg artwork aligned at each swap."""
    rig = "pol_fat"
    _apply_athletic_legs(anim, skel, rig, T, leg_amp=38, knee_amp=40, n_steps=16)
    tracks = anim["bones"]
    bind = {b["name"]: b.get("rotation", 0) for b in skel["bones"]}
    tracks[rig] = {}

    def key(role, channel, *values):
        name = rig + ("_" + role if role else "")
        data = {"time": t}
        for field, value in zip(("angle",) if channel == "rotate" else ("x", "y"), values):
            data[field] = round(value, 4)
        tracks.setdefault(name, {}).setdefault(channel, []).append(data)

    # Art is painted at full stride. Lift the leading thigh, then let the
    # shin unfold slightly later. Counter-rotate both hips against the lean.
    for name, channels in tracks.items():
        if "_leg_" not in name:
            continue
        lead = "_p1_leg_near" in name or "_p2_leg_far" in name
        for k in channels["rotate"]:
            u = k["time"] / T
            reach = math.sin(2 * math.pi * u) ** 2
            if name.endswith("_foot"):
                delta = (6 if lead else -4) * reach
            elif name.endswith("_lower"):
                delta = (-6 if lead else 1) * reach
            else:
                delta = 4 + 5 * math.cos(4 * math.pi * u) + (15 if lead else -6) * reach
            k["angle"] = round(k["angle"] + delta, 3)

        # The second set of painted boots has a deeper sole at the swap.
        if name.endswith("_p2_leg_near"):
            for k in channels["translate"]:
                u = k["time"] / T
                if u > .9 or u == 0:
                    k["x"] += round(20 * max(0, 1 - (1-u if u else 0) * 13), 3)

    # Heights from deepest compression through toe-off, flight and landing.
    lift = [54, 57, 57, 67, 93, 120, 144, 159, 164, 159, 144, 120, 91, 61, 39, 51]
    for i in range(33):
        t = round(T * i / 32, 4)
        w = math.pi * i / 8
        load = math.cos(w)
        lag = math.cos(w - .48)
        swing = -math.sin(w / 2)
        elbow = -math.sin(w / 2 - .25)
        key("", "translate", rel_x, lift[i % 16])
        key("body", "rotate", -4 - 5 * load)
        key("body", "translate", 8 * math.sin(w - .4), 0)
        key("chest", "rotate", -5 - 8 * lag + 2 * swing)
        key("chest", "scale", 1 - .105 * lag, 1 + .055 * lag)
        spine = bind[rig+"_body"] + bind[rig+"_chest"] - 9 - 5 * load - 8 * lag + 2 * swing
        nod = math.cos(w - .94)
        key("head", "rotate", 87 - 7 * nod - spine - bind[rig+"_head"])
        key("head", "translate", -10 * nod, -5 * math.sin(w))
        for side, sign in (("near", 1), ("far", -1)):
            arm = "arm_" + side
            f = .5 + .5 * sign * swing
            bend = .5 + .5 * sign * elbow
            if side == "near":
                key(arm, "scale", 1 + .13 * f, 1)
                angle = -151 + 111 * f
                dx, dy = -9 + 80 * f, 4 - 9 * f
                lower, hand = -9 + 17 * bend, -6 + 12 * bend
            else:
                angle = -174 + 192 * f
                dx, dy = -202 * (1-f), -14 * (1-f)
                lower, hand = -18 + 22 * bend, -11 + 12 * bend
                key(arm, "scale", 1 + .39 * (1-f), 1)
            a = math.radians(spine)
            key(arm, "translate", dx * math.cos(a) + dy * math.sin(a), dy * math.cos(a) - dx * math.sin(a))
            key(arm, "rotate", angle - spine - bind[rig+"_"+arm])
            key(arm+"_lower", "rotate", lower)
            key(arm+"_hand", "rotate", hand)
    # Viewer frames the whole lineup from t=0. Start at maximum reach
    # so the rear boot and fist fit the camera throughout the stride.
    if lineup:
        offset = T / 4
        for group in (anim["bones"], anim["slots"]):
            for channels in group.values():
                for kind, keys in channels.items():
                    first = max((k for k in keys if k["time"] <= offset), key=lambda k: k["time"])
                    shifted = [dict(first, time=0.0)]
                    for k in keys:
                        if k["time"] == T or k["time"] == offset:
                            continue
                        shifted.append(dict(k, time=round((k["time"] - offset) % T, 4)))
                    channels[kind] = sorted(shifted, key=lambda k: k["time"]) + [dict(first, time=T)]
    return anim


def build_stage_athletic_run(cfg, skel, setup_x=0.0, rig_x=0.0, hop_on_root=True):
    """Build compact athletic running animation for one policeman stage."""
    T = cfg["T"]
    rig = cfg["rig"]
    half = T * 0.5
    anim = {"bones": {}, "slots": {}}

    # Center rig at `(rig_x, 0)` relative to its setup-pose `x = setup_x`
    GROUND_LIFT = 46.0
    rel_x = round(rig_x - setup_x, 2)
    anim["bones"][rig] = {"translate": [{"time": 0.0, "x": rel_x, "y": GROUND_LIFT}]}

    # Upper slots continuously visible; leg slots swap cleanly at t = 0 and t = T/2
    for sname, att in skel["rig_slots"][rig]:
        if "_leg_" not in sname:
            anim["slots"][sname] = {"attachment": [{"time": 0.0, "name": att}]}
        elif sname.endswith("_leg_near_front") or sname.endswith("_leg_far_back"):
            # Phase 1 leg visible [0, half)
            anim["slots"][sname] = {"attachment": [
                {"time": 0.0, "name": att},
                {"time": round(half, 4), "name": None},
                {"time": round(T, 4), "name": att},
            ]}
        else:
            # Phase 2 leg (`_leg_near_back`, `_leg_far_front`) visible [half, T)
            anim["slots"][sname] = {"attachment": [
                {"time": 0.0, "name": None},
                {"time": round(half, 4), "name": att},
                {"time": round(T, 4), "name": None},
            ]}

    if rig == "pol_fat":
        return _heavy_run(anim, skel, T, rel_x, lineup=not hop_on_root)

    # Compact legs + exact meet-halfway FK swap
    _apply_athletic_legs(anim, skel, rig, T, leg_amp=cfg["leg_amp"], knee_amp=cfg["knee_amp"], n_steps=12)

    # Athletic low-amplitude ballistic hop & firm squash/stretch
    ka._apply_boxy_run_hop(
        anim, T, char_px=790.0, com_y=450.0, char_m=1.80,
        hop_scale=cfg["hop_scale"], contact=cfg["contact"],
        squash=cfg["squash"], stretch=cfg["stretch"],
    )
    if not hop_on_root:
        # Transfer hop Y onto `{rig}` so multi-stage lineup anim works independently of `root`
        root_tr = anim["bones"].pop("root", {}).get("translate", [])
        if root_tr:
            anim["bones"][rig] = {
                "translate": [{"time": k["time"], "x": rel_x, "y": round(GROUND_LIFT + k["y"], 3)} for k in root_tr]
            }

    # Disciplined athletic torso lean, subtle pelvis & head stability
    N = 32
    bones_map = {b["name"]: b for b in skel["bones"]}
    bd_bind = bones_map[f"{rig}_body"].get("rotation", 0.0)
    ch_bind = bones_map[f"{rig}_chest"].get("rotation", 0.0)
    hd_bind = bones_map[f"{rig}_head"].get("rotation", 0.0)
    chest_bind_world = bd_bind + ch_bind

    an_bind = bones_map[f"{rig}_arm_near"].get("rotation", 0.0)
    anl_bind = ka._wrap_deg(bones_map[f"{rig}_arm_near_lower"].get("rotation", 0.0))
    anl2_bind = ka._wrap_deg(bones_map[f"{rig}_arm_near_hand"].get("rotation", 0.0))
    af_bind = bones_map[f"{rig}_arm_far"].get("rotation", 0.0)
    afl_bind = ka._wrap_deg(bones_map[f"{rig}_arm_far_lower"].get("rotation", 0.0))
    afl2_bind = ka._wrap_deg(bones_map[f"{rig}_arm_far_hand"].get("rotation", 0.0))

    bd_rot, bd_tr = [], []
    ch_rot, ch_sc = [], []
    hd_rot, hd_tr = [], []
    an_rot, an_tr, anl_rot, anl2_rot = [], [], [], []
    af_rot, af_tr, afl_rot, afl2_rot = [], [], [], []

    prev_an = prev_af = None
    an_c, an_a = cfg["arm_near_center"], cfg["arm_near_amp"]
    af_bind_world = chest_bind_world + af_bind
    af_a = 0.5 * cfg["arm_far_back_drop"]
    af_c = af_bind_world + 8.0 - af_a  # swing=-1 -> chest guard (+20 deg), swing=+1 -> low hip backswing (-82..-90 deg)

    for i in range(N + 1):
        u = i / N
        t = round(u * T, 4)
        w = 4.0 * math.pi * u  # 2 steps per cycle

        b_a = -1.2 - cfg["pelvis_rot"] * ka._eased_cos(w - 0.25, 0.35)
        c_a = cfg["chest_lean"] - cfg["chest_rot"] * ka._eased_cos(w - 0.80, 0.40)
        spine_world = chest_bind_world + b_a + c_a
        head_world = bd_bind + ch_bind + hd_bind + 1.5 - cfg["head_nod"] * math.cos(w - 1.25)
        h_a = head_world - spine_world

        bd_rot.append((t, b_a))
        bd_tr.append((t, 0.0, -4.5 * ka._eased_cos(w - 0.25, 0.35)))
        ch_rot.append((t, c_a))
        c_sq = ka._eased_cos(w - 0.70, 0.40)
        ch_sc.append((t, 1.0 + 0.022 * c_sq, 1.0 - 0.026 * c_sq))
        hd_rot.append((t, h_a))
        hd_tr.append((t, 0.0, -3.0 * math.cos(w - 1.20)))

        # Symmetric athletic two-arm contrapposto matched to v21:
        # At u=0.25: swing=-1 -> arm_near back (-145 deg), arm_far up in front of chest (+20 deg)
        # At u=0.75: swing=+1 -> arm_near forward (-65 deg), arm_far swings clearly down/back past belt (-82 deg, forearm uncoils)
        phi = 2.0 * math.pi * u - 0.5 * math.pi
        swing = -ka._eased_cos(phi, 0.24)
        swing_elbow = -ka._eased_cos(phi - 0.26, 0.24)
        swing_wrist = -ka._eased_cos(phi - 0.40, 0.24)

        an_target = an_c + an_a * swing
        af_target = af_c - af_a * swing

        an_d = ka._wrap_deg(an_target - (spine_world + an_bind))
        af_d = ka._wrap_deg(af_target - (spine_world + af_bind))
        if prev_an is not None:
            an_d = prev_an + ka._wrap_deg(an_d - prev_an)
        if prev_af is not None:
            af_d = prev_af + ka._wrap_deg(af_d - prev_af)
        prev_an, prev_af = an_d, af_d

        # Shoulder protraction & far-shoulder drop so swinging far arm clears torso visibly below belt
        fwd_01 = 0.5 * (swing + 1.0)
        an_tr.append((t, 22.0 * fwd_01, -4.0 * fwd_01))
        af_tr.append((t, 4.0 * fwd_01, -22.0 * fwd_01))

        # Near arm curls forward-up (+42 deg total); far arm uncoils (-48 deg total) when swinging down/back!
        an_rot.append((t, an_d))
        anl_rot.append((t, -6.0 + 28.0 * (0.5 * (1.0 + swing_elbow))))
        anl2_rot.append((t, -6.0 + 20.0 * (0.5 * (1.0 + swing_wrist))))
        af_rot.append((t, af_d))
        afl_rot.append((t, 2.0 - 20.0 * (0.5 * (1.0 + swing_elbow))))
        afl2_rot.append((t, 2.0 - 18.0 * (0.5 * (1.0 + swing_wrist))))

    def put_keys(role, kind, rows):
        bname = f"{rig}_{role}"
        pa = math.radians(bones_map[bname].get("rotation", 0.0)) if kind == "translate" else 0.0
        # parent world angle for translate
        if kind == "translate":
            pname = bones_map[bname]["parent"]
            p_ang = 0.0
            while pname in bones_map:
                p_ang += bones_map[pname].get("rotation", 0.0)
                pname = bones_map[pname]["parent"]
            pa = math.radians(p_ang)
        ca, sa = math.cos(pa), math.sin(pa)
        tl = []
        for row in rows:
            k = {"time": row[0]}
            if kind == "rotate":
                k["angle"] = round(float(row[1]), 3)
            elif kind == "translate":
                wx, wy = float(row[1]), float(row[2])
                k["x"] = round(ca * wx + sa * wy, 3)
                k["y"] = round(-sa * wx + ca * wy, 3)
            elif kind == "scale":
                k["x"] = round(float(row[1]), 4)
                k["y"] = round(float(row[2]), 4)
            tl.append(k)
        anim["bones"].setdefault(bname, {})[kind] = tl

    put_keys("body", "rotate", bd_rot)
    put_keys("body", "translate", bd_tr)
    put_keys("chest", "rotate", ch_rot)
    put_keys("chest", "scale", ch_sc)
    put_keys("head", "rotate", hd_rot)
    put_keys("head", "translate", hd_tr)

    put_keys("arm_near", "rotate", an_rot)
    put_keys("arm_near", "translate", an_tr)
    put_keys("arm_near_hand", "rotate", anl2_rot)
    put_keys("arm_near_lower", "rotate", anl_rot)
    put_keys("arm_far", "rotate", af_rot)
    put_keys("arm_far", "translate", af_tr)
    put_keys("arm_far_hand", "rotate", afl2_rot)
    put_keys("arm_far_lower", "rotate", afl_rot)
    return anim


def render_bone_qa(anatomies):
    """Render bone overlay QA sheet across all 3 policeman variants."""
    cols = []
    for rig, ana in anatomies.items():
        w, h = 640, 880
        im = Image.new("RGBA", (w, h), (22, 24, 32, 255))
        cx, gy = w // 2, h - 40
        for pname in ("arm_far", "leg_far_back", "leg_near_front", "torso", "head", "arm_near"):
            l = ana["layers"][pname]
            px = int(round(cx + l["tx"] - l["im"].width * 0.5))
            py = int(round(gy - l["ty"] - l["im"].height * 0.5))
            tmp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            tmp.paste(l["im"], (px, py))
            im = Image.alpha_composite(im, tmp)
        d = ImageDraw.Draw(im)
        def sp2px(pt):
            return (cx + float(pt[0]), gy - float(pt[1]))
        for role, _pr, p0, p1 in ana["core_segments"]:
            d.line([sp2px(p0), sp2px(p1)], fill=(80, 225, 255, 255), width=4)
            d.ellipse([sp2px(p0)[0] - 6, sp2px(p0)[1] - 6, sp2px(p0)[0] + 6, sp2px(p0)[1] + 6], fill=(255, 230, 80, 255))
        for cname, segs in ana["chain_segments"].items():
            col = (255, 190, 70, 255) if "arm" in cname else ((100, 255, 150, 255) if "p1" in cname else (220, 120, 255, 255))
            for _br, p0, p1 in segs:
                d.line([sp2px(p0), sp2px(p1)], fill=col, width=3)
                q0, q1 = sp2px(p0), sp2px(p1)
                d.ellipse([q0[0] - 4, q0[1] - 4, q0[0] + 4, q0[1] + 4], fill=col)
                d.ellipse([q1[0] - 4, q1[1] - 4, q1[0] + 4, q1[1] + 4], fill=col)
        d.line([(0, gy), (w, gy)], fill=(255, 255, 255, 120), width=2)
        d.text((16, 14), ana["cfg"]["anim"], fill=(255, 255, 255, 255))
        cols.append(im)

    out = Image.new("RGBA", (sum(c.width for c in cols), max(c.height for c in cols)), (18, 20, 26, 255))
    ox = 0
    for c in cols:
        out.paste(c, (ox, 0))
        ox += c.width
    out.save(POL_DIR / "bone_placement_policeman.png")
    print(f"Saved bone placement QA: {POL_DIR / 'bone_placement_policeman.png'}")


def _remap_attachments_bone_indices(attachments, old_idx_to_name, new_name_to_idx):
    """Remap weighted mesh bone indices cleanly when merging skeletons."""
    remapped = copy.deepcopy(attachments)
    for sname, att_map in remapped.items():
        for att_name, att in att_map.items():
            if att.get("type") != "mesh":
                continue
            verts = att["vertices"]
            uvs = att["uvs"]
            if len(verts) <= len(uvs):
                continue
            k = 0
            while k < len(verts):
                nb = int(verts[k])
                k += 1
                for j in range(nb):
                    old_bi = int(verts[k + 4 * j])
                    bname = old_idx_to_name[old_bi]
                    verts[k + 4 * j] = new_name_to_idx[bname]
                k += 4 * nb
    return remapped


def merge_into_kep_viewer(pol_skel, pol_anims, atlas_block):
    """Idempotently integrate all 3 policeman variants into Кеп/spine_export/cap_all_poses.{json,atlas}."""
    kep_json_path = KEP_EXPORT_DIR / "cap_all_poses.json"
    kep_atlas_path = KEP_EXPORT_DIR / "cap_all_poses.atlas"
    kep_pol_png = KEP_EXPORT_DIR / "policeman.png"

    # One-time safety backup before first policeman merge
    dup_dir = KEP_DIR / "Дубликаты"
    dup_dir.mkdir(parents=True, exist_ok=True)
    for src, bak in (
        (kep_json_path, dup_dir / "cap_all_poses_before_policeman.json"),
        (kep_atlas_path, dup_dir / "cap_all_poses_before_policeman.atlas"),
    ):
        if src.is_file() and not bak.exists():
            shutil.copy2(src, bak)

    shutil.copy2(EXPORT_DIR / "policeman.png", kep_pol_png)

    # 1. Update cap_all_poses.atlas cleanly (strip any previous `policeman.png` page first)
    with open(kep_atlas_path, "r", encoding="utf-8") as f:
        lines = [l.rstrip("\r\n") for l in f]
    clean_lines = []
    for line in lines:
        if line.strip() == "policeman.png":
            break
        clean_lines.append(line)
    while clean_lines and clean_lines[-1] == "":
        clean_lines.pop()
    clean_lines.append("")
    clean_lines.extend(atlas_block)
    with open(kep_atlas_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(clean_lines) + "\n")

    # 2. Merge policeman bones, slots, skins, animations cleanly into cap_all_poses.json
    with open(kep_json_path, "r", encoding="utf-8") as f:
        kep = json.load(f)

    pol_bone_names = {b["name"] for b in pol_skel["bones"]}
    pol_slot_names = {s["name"] for s in pol_skel["slots"]}
    pol_anim_names = {cfg["anim"] for cfg in STAGE_CONFIGS}

    kep["bones"] = [b for b in kep["bones"] if b["name"] not in pol_bone_names]
    kep["bones"].extend(pol_skel["bones"])

    kep["slots"] = [s for s in kep["slots"] if s["name"] not in pol_slot_names]
    kep["slots"].extend(pol_skel["slots"])

    old_idx_to_name = {idx: name for name, idx in pol_skel["bone_index"].items()}
    new_name_to_idx = {b["name"]: idx for idx, b in enumerate(kep["bones"])}
    remapped_att = _remap_attachments_bone_indices(
        pol_skel["skin_attachments"], old_idx_to_name, new_name_to_idx
    )

    kep_att = kep["skins"][0]["attachments"]
    for sname in list(kep_att.keys()):
        if sname in pol_slot_names:
            del kep_att[sname]
    kep_att.update(remapped_att)

    # Hide policeman slots in all Kep animations so Kep animations never show policeman sprites!
    for aname in list(kep["animations"].keys()):
        if aname in pol_anim_names:
            del kep["animations"][aname]
            continue
        slots_tl = kep["animations"][aname].setdefault("slots", {})
        for sname in pol_slot_names:
            slots_tl[sname] = {"attachment": [{"time": 0.0, "name": None}]}

    # Keep only 1st policeman animation (`police_1_fat`) in Kep viewer until all 3 stages are polished/approved
    kep_stages = [cfg for cfg in STAGE_CONFIGS if cfg["stage"] == "stage1_fat"]
    kep_slot_names = [s["name"] for s in kep["slots"] if s["name"] not in pol_slot_names]
    for cfg in kep_stages:
        rig = cfg["rig"]
        aname = cfg["anim"]
        anim_copy = copy.deepcopy(pol_anims[aname])
        slots_tl = anim_copy.setdefault("slots", {})
        for sname in kep_slot_names:
            slots_tl[sname] = {"attachment": [{"time": 0.0, "name": None}]}
        for other_cfg in STAGE_CONFIGS:
            if other_cfg["rig"] == rig:
                continue
            for sname, _att in pol_skel["rig_slots"][other_cfg["rig"]]:
                slots_tl[sname] = {"attachment": [{"time": 0.0, "name": None}]}
        kep["animations"][aname] = anim_copy

    with open(kep_json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(kep, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Merged {len(kep_stages)} policeman animation(s) into Kep viewer: {kep_json_path} (total anims: {len(kep['animations'])})")


def main():
    sprites, atlas_block = pack_policeman_atlas()
    anatomies = {}
    for cfg in STAGE_CONFIGS:
        anatomies[cfg["rig"]] = build_stage_anatomy(cfg, sprites)

    render_bone_qa(anatomies)

    setup_x_map = {"pol_fat": 12000.0, "pol_fit": 12900.0, "pol_marathon": 13800.0}
    pol_skel = build_policeman_skeleton(anatomies, setup_x_map)

    # Build the 3 standalone athletic animations (each centered at x=0)
    animations = {}
    for cfg in STAGE_CONFIGS:
        rig = cfg["rig"]
        aname = cfg["anim"]
        anim = build_stage_athletic_run(cfg, pol_skel, setup_x=setup_x_map[rig], rig_x=0.0, hop_on_root=True)
        # Hide other 2 policeman rigs
        for other_cfg in STAGE_CONFIGS:
            if other_cfg["rig"] != rig:
                for sname, _ in pol_skel["rig_slots"][other_cfg["rig"]]:
                    anim["slots"][sname] = {"attachment": [{"time": 0.0, "name": None}]}
        animations[aname] = anim

    # Combined 3-variant lineup animation in standalone `policeman.json`
    lineup_anim = {"bones": {}, "slots": {}}
    lineup_x = {"pol_fat": -560.0, "pol_fit": 0.0, "pol_marathon": 560.0}
    for cfg in STAGE_CONFIGS:
        rig = cfg["rig"]
        sub = build_stage_athletic_run(cfg, pol_skel, setup_x=setup_x_map[rig], rig_x=lineup_x[rig], hop_on_root=False)
        lineup_anim["bones"].update(sub["bones"])
        lineup_anim["slots"].update(sub["slots"])

    standalone_anims = copy.deepcopy(animations)
    standalone_anims["police_all_3_lineup"] = lineup_anim

    standalone_json = {
        "skeleton": {
            "hash": "policeman_3stages_v1",
            "spine": "3.8.75",
            "x": -350,
            "y": 0,
            "width": 700,
            "height": 900,
            "images": "./parts/",
        },
        "bones": [{"name": "root"}] + pol_skel["bones"],
        "slots": pol_skel["slots"],
        "skins": [{"name": "default", "attachments": pol_skel["skin_attachments"]}],
        "animations": standalone_anims,
    }
    out_json = EXPORT_DIR / "policeman.json"
    with open(out_json, "w", encoding="utf-8", newline="\n") as f:
        json.dump(standalone_json, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Wrote standalone policeman Spine: {out_json} ({len(standalone_anims)} animations)")

    merge_into_kep_viewer(pol_skel, animations, atlas_block)


if __name__ == "__main__":
    main()
