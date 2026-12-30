"""Build complete 3-stage Policeman Spine 3.8.75 skeleton from Policeman_v02.psd exports:
  Полицейский/spine_export/policeman_3stages_v02.{json,atlas,png}

Architecture (gopnik-character-art SKILL.md):
- 3 independent stage rigs under `root`: `pol_fat`, `pol_fit`, `pol_marathon`.
- Each stage has:
  * Core chain: body -> breath -> chest (noScale) -> neck (noScale) -> head (noScale) -> hat (noScale)
  * Plus `medal` (child of chest, noScale) with secondary swing physics on Stage 3 Marathon
  * Separate `pelvis` (child of body) + `belt_holster_radio` seam hider (child of body/chest)
  * 4-bone smooth noodle chains (upper -> mid -> lower -> foot/hand) with geodesic alpha-contour
    weighted meshes on all 7 limbs: p1_leg_far, p1_leg_near, p2_leg_far, p2_leg_near,
    p1_arm_far, p1_arm_near, p2_arm_near.
  * Meet-Halfway 50/50 transitions on both leg pairs & near arm with rotation-only child segments (0 GAP!).
- Animations:
  * police_1_fat, police_2_fit, police_3_marathon, lineup_all_3
  * pose_1_fat_p1/p2, pose_2_fit_p1/p2, pose_3_marathon_p1/p2
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

POL_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = POL_DIR.parent
KEP_SCRIPTS = PROJECT_ROOT / "Кеп" / "scripts"
PARTS_DIR = POL_DIR / "parts"
EXPORT_DIR = POL_DIR / "spine_export"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(KEP_SCRIPTS))
import build_kep_anatomical as bka  # noqa: E402
import kep_animations as ka        # noqa: E402

TEX_SCALE = 0.642  # Matches policeman height (~790-810 px) cleanly to Kep (756 px)

STAGES = [
    {
        "slug": "stage1_fat",
        "rig": "pol_fat",
        "anim": "police_1_fat",
        "pose_prefix": "pose_1_fat",
        "T": 0.70,
        "bounce": 22.0,
        "lean": -7.0,
        "leg_amp": 26.0,
        "knee_amp": 30.0,
        "arm_sh_amp": 6.5,
        "arm_el_amp": 12.0,
        "setup_x": -520.0,
        "has_medal": False,
    },
    {
        "slug": "stage2_fit",
        "rig": "pol_fit",
        "anim": "police_2_fit",
        "pose_prefix": "pose_2_fit",
        "T": 0.60,
        "bounce": 26.0,
        "lean": -9.0,
        "leg_amp": 30.0,
        "knee_amp": 34.0,
        "arm_sh_amp": 7.5,
        "arm_el_amp": 13.5,
        "setup_x": 0.0,
        "has_medal": False,
    },
    {
        "slug": "stage3_marathon",
        "rig": "pol_marathon",
        "anim": "police_3_marathon",
        "pose_prefix": "pose_3_marathon",
        "T": 0.52,
        "bounce": 30.0,
        "lean": -11.5,
        "leg_amp": 34.0,
        "knee_amp": 38.0,
        "arm_sh_amp": 8.0,
        "arm_el_amp": 15.0,
        "setup_x": 520.0,
        "has_medal": True,
    },
]

# Slot draw order (bottom -> top)
BASE_SLOTS = [
    ("p1_arm_far", "p1_arm_far", "arm_far"),
    ("p1_leg_far", "p1_leg_far", "leg_far"),
    ("p2_leg_far", "p2_leg_far", "leg_far"),
    ("pelvis", "pelvis", "pelvis"),
    ("p1_leg_near", "p1_leg_near", "leg_near"),
    ("p2_leg_near", "p2_leg_near", "leg_near"),
    ("torso", "torso", "torso"),
    ("belt", "belt", "belt_holster_radio"),
    ("medal", "medal", "medal"),
    ("head", "head", "head"),
    ("hat", "hat", "hat"),
    ("p1_arm_near", "p1_arm_near", "arm_near"),
    ("p2_arm_near", "p2_arm_near", "arm_near"),
    ("patch", "patch", "patch"),
]


def _find_patch_mask(im_rgba):
    """Detect the gold/yellow police shield patch on the upper sleeve (excluding skin fist)."""
    import cv2
    from scipy import ndimage

    arr = np.array(im_rgba)
    a = arr[:, :, 3]
    hsv = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2HSV)
    H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    gold_seed = (a > 128) & (H >= 16) & (H <= 35) & (S >= 115) & (V >= 130)
    k_merge = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19))
    merged = cv2.morphologyEx(gold_seed.astype(np.uint8), cv2.MORPH_CLOSE, k_merge)
    merged = ndimage.binary_fill_holes(merged > 0).astype(np.uint8)
    n_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(merged)
    best_lbl, best_area = 0, 0
    for lbl in range(1, n_lbl):
        area = stats[lbl, cv2.CC_STAT_AREA]
        if 2500 <= area <= 32000 and area > best_area:
            best_area = area
            best_lbl = lbl
    if best_lbl == 0:
        return np.zeros(a.shape, dtype=bool)
    shield = labels == best_lbl
    k_border = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    return (cv2.dilate(shield.astype(np.uint8), k_border) > 0) & (a > 20)


def _clean_sleeve_patch(im_rgba):
    """Seamlessly remove the painted-on patch from an arm_near sleeve using local navy cloth color."""
    import cv2

    patch_mask = _find_patch_mask(im_rgba)
    if not patch_mask.any():
        return im_rgba
    arr = np.array(im_rgba).copy()
    a = arr[:, :, 3]
    sil = (a > 20).astype(np.uint8)
    dist = cv2.distanceTransform(sil, cv2.DIST_L2, 5)

    # Sample flat navy sleeve color from a clean ring around the patch (excluding dark outline)
    k_ring = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (29, 29))
    ring = (cv2.dilate(patch_mask.astype(np.uint8), k_ring) > 0) & (~patch_mask) & (dist >= 10.0)
    hsv = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2HSV)
    navy_ring = ring & (hsv[:, :, 2] >= 42) & (hsv[:, :, 2] <= 120) & (hsv[:, :, 0] >= 95) & (hsv[:, :, 0] <= 140)
    if navy_ring.sum() < 20:
        navy_ring = ring & (hsv[:, :, 2] >= 35)
    fill_rgb = np.median(arr[navy_ring, :3], axis=0) if navy_ring.any() else np.array([33.0, 38.0, 68.0])

    # Erase only inside the sleeve (protect outer black contour dist >= 9 px)
    erase = (patch_mask & (dist >= 9.0)).astype(np.float32)
    feather = cv2.GaussianBlur(erase, (9, 9), 2.5)
    feather = np.clip(feather * 1.15, 0.0, 1.0)
    # Keep full opacity inside core of patch
    core = cv2.erode(erase, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    blend = np.maximum(feather, core)
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] * (1.0 - blend) + fill_rgb[c] * blend, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def build_shared_patch_sprite():
    """Extract ONE clean upright police sleeve patch texture shared by all 3 policeman stages."""
    import cv2

    src_path = PARTS_DIR / "stage2_fit" / "phase_2_from_psd" / "arm_near.png"
    src_im = Image.open(src_path).convert("RGBA")
    pm = _find_patch_mask(src_im)
    ys, xs = np.where(pm)
    pad = 4
    x0, x1 = max(0, xs.min() - pad), min(src_im.width, xs.max() + pad + 1)
    y0, y1 = max(0, ys.min() - pad), min(src_im.height, ys.max() + pad + 1)
    crop = np.array(src_im)[y0:y1, x0:x1].copy()
    crop_m = pm[y0:y1, x0:x1]
    soft_a = cv2.GaussianBlur((crop_m.astype(np.float32) * 255.0), (3, 3), 0.7)
    crop[:, :, 3] = np.minimum(crop[:, :, 3], np.clip(soft_a, 0, 255).astype(np.uint8))
    patch_im = Image.fromarray(crop, "RGBA")
    # Rotate CCW by +54.6 deg so the shield's top-to-bottom axis stands upright (top=-Y, tip=+Y)
    patch_upright = patch_im.rotate(-54.6, resample=Image.Resampling.BICUBIC, expand=True)
    bbox = patch_upright.getbbox()
    if bbox:
        patch_upright = patch_upright.crop(bbox)
    nw = max(4, int(round(patch_upright.width * TEX_SCALE)))
    nh = max(4, int(round(patch_upright.height * TEX_SCALE)))
    return patch_upright.resize((nw, nh), Image.Resampling.LANCZOS)


def load_stage_sprites_and_layers(cfg):
    """Load scaled sprites from parts/<slug>/psd_layout.json and align phase_2 to phase_1 torso."""
    slug = cfg["slug"]
    rig = cfg["rig"]
    sdir = PARTS_DIR / slug
    meta = json.loads((sdir / "psd_layout.json").read_text(encoding="utf-8"))
    p1 = meta["phases"]["phase_1"]["layers"]
    p2 = meta["phases"]["phase_2"]["layers"]

    # Align phase_2 to phase_1 using torso center so body/pelvis/head stay rock-solid across swap
    t1_xy, t1_sz = p1["torso"]["xy"], p1["torso"]["size"]
    t2_xy, t2_sz = p2["torso"]["xy"], p2["torso"]["size"]
    dx2 = (t1_xy[0] + t1_sz[0] * 0.5) - (t2_xy[0] + t2_sz[0] * 0.5)
    dy2 = (t1_xy[1] + t1_sz[1] * 0.5) - (t2_xy[1] + t2_sz[1] * 0.5)

    # Compute center_x (torso/pelvis horizontal center) and foot_y (lowest pixel of p1 legs)
    center_x = t1_xy[0] + t1_sz[0] * 0.5
    foot_y = max(
        p1["leg_near"]["xy"][1] + p1["leg_near"]["size"][1],
        p1["leg_far"]["xy"][1] + p1["leg_far"]["size"][1],
    )

    # Parts we extract: shared upper body from phase_1 + phase-specific limbs
    wanted = [
        ("torso", p1, "torso", 0.0, 0.0),
        ("pelvis", p1, "pelvis", 0.0, 0.0),
        ("belt", p1, "belt_holster_radio", 0.0, 0.0),
        ("head", p1, "head", 0.0, 0.0),
        ("hat", p1, "hat", 0.0, 0.0),
        ("p1_arm_far", p1, "arm_far", 0.0, 0.0),
        ("p1_arm_near", p1, "arm_near", 0.0, 0.0),
        ("p1_leg_far", p1, "leg_far", 0.0, 0.0),
        ("p1_leg_near", p1, "leg_near", 0.0, 0.0),
        ("p2_arm_near", p2, "arm_near", dx2, dy2),
        ("p2_leg_far", p2, "leg_far", dx2, dy2),
        ("p2_leg_near", p2, "leg_near", dx2, dy2),
    ]
    if cfg["has_medal"]:
        wanted.append(("medal", p1, "medal", 0.0, 0.0))

    layers = {}
    sprites = {}
    for key, src_map, src_name, ox, oy in wanted:
        info = src_map[src_name]
        # Stage 2 (fit / худой коп): use the slightly wider torso from stage3_marathon (414x456 vs 388x456),
        # aligned by right-top edge so front chest, neck, belt, and limbs stay pixel-exact!
        if slug == "stage2_fit" and key == "torso":
            m_dir = PARTS_DIR / "stage3_marathon"
            m_meta = json.loads((m_dir / "psd_layout.json").read_text(encoding="utf-8"))
            m_info = m_meta["phases"]["phase_1"]["layers"]["torso"]
            im = Image.open(m_dir / m_info["file"]).convert("RGBA")
            x_px = info["xy"][0] + info["size"][0] - m_info["size"][0] + ox
            y_px = info["xy"][1] + oy
            src_w, src_h = m_info["size"]
        else:
            im = Image.open(sdir / info["file"]).convert("RGBA")
            if key in ("p1_arm_near", "p2_arm_near"):
                im = _clean_sleeve_patch(im)
            x_px = info["xy"][0] + ox
            y_px = info["xy"][1] + oy
            src_w, src_h = info["size"]
        nw = max(4, int(round(im.width * TEX_SCALE)))
        nh = max(4, int(round(im.height * TEX_SCALE)))
        im_sc = im.resize((nw, nh), Image.Resampling.LANCZOS)
        att_name = f"{rig}_{key}"
        sprites[att_name] = im_sc

        cx = x_px + src_w * 0.5
        cy = y_px + src_h * 0.5
        tx = (cx - center_x) * TEX_SCALE
        ty = (foot_y - cy) * TEX_SCALE
        layers[key] = {
            "att": att_name,
            "im": im_sc,
            "tx": float(tx),
            "ty": float(ty),
            "rot": 0.0,
            "sx": 1.0,
            "sy": 1.0,
            "x0": float(tx - nw * 0.5),
            "x1": float(tx + nw * 0.5),
            "y0": float(ty - nh * 0.5),
            "y1": float(ty + nh * 0.5),
        }

    return layers, sprites


def resample_polyline(pts, n_segs=4):
    """Resample a polyline into exactly `n_segs` equal-arclength segments (n_segs+1 points)."""
    arr = np.array(pts, dtype=float)
    if len(arr) < 2:
        return [arr[0]] * (n_segs + 1)
    diffs = np.diff(arr, axis=0)
    seg_lens = np.hypot(diffs[:, 0], diffs[:, 1])
    cum = np.concatenate([[0.0], np.cumsum(seg_lens)])
    total = cum[-1]
    if total < 1e-3:
        return [arr[0]] * (n_segs + 1)
    out = []
    for k in range(n_segs + 1):
        d = total * (k / n_segs)
        idx = int(np.searchsorted(cum, d, side="right")) - 1
        idx = max(0, min(len(arr) - 2, idx))
        rem = cum[idx + 1] - cum[idx]
        t = (d - cum[idx]) / rem if rem > 1e-6 else 0.0
        out.append(arr[idx] * (1.0 - t) + arr[idx + 1] * t)
    return out


def pack_atlas(all_sprites, out_name="policeman_3stages_v02"):
    """Shelf-pack all sprites into a single RGBA atlas PNG + Spine .atlas."""
    pad = 4
    items = sorted(all_sprites.items(), key=lambda kv: (-kv[1].height, -kv[1].width))
    # Pick tight atlas width
    atlas_w = 2048
    x, y, row_h = pad, pad, 0
    placements = {}
    for name, im in items:
        w, h = im.size
        if x + w + pad > atlas_w:
            x = pad
            y += row_h + pad
            row_h = 0
        placements[name] = (x, y, w, h)
        x += w + pad
        row_h = max(row_h, h)
    atlas_h = 1
    while atlas_h < y + row_h + pad:
        atlas_h *= 2

    canvas = Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0))
    lines = [
        "",
        f"{out_name}.png",
        f"size: {atlas_w},{atlas_h}",
        "format: RGBA8888",
        "filter: Linear,Linear",
        "repeat: none",
    ]
    for name, (px, py, w, h) in placements.items():
        canvas.paste(all_sprites[name], (px, py))
        lines.extend([
            name,
            "  rotate: false",
            f"  xy: {px}, {py}",
            f"  size: {w}, {h}",
            f"  orig: {w}, {h}",
            "  offset: 0, 0",
            "  index: -1",
        ])

    png_path = EXPORT_DIR / f"{out_name}.png"
    atlas_path = EXPORT_DIR / f"{out_name}.atlas"
    canvas.save(png_path)
    atlas_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return atlas_w, atlas_h


def build_stage_anatomy(cfg, layers):
    """Derive clean anatomical pivots & 4-bone noodle limb chains from exported PSD layers."""
    rig = cfg["rig"]
    t = layers["torso"]
    p = layers["pelvis"]
    h = layers["head"]
    ht = layers["hat"]

    # Core spine pivots (in Spine coords: +Y up, foot_y = 0)
    pelvis_c = np.array([p["tx"], p["y0"] + (p["y1"] - p["y0"]) * 0.55], dtype=float)
    chest_p = np.array([t["tx"] + (t["x1"] - t["x0"]) * 0.02, t["y0"] + (t["y1"] - t["y0"]) * 0.42], dtype=float)
    neck_p = np.array([h["tx"] - (h["x1"] - h["x0"]) * 0.05, t["y1"] - 14.0], dtype=float)
    head_p = np.array([h["tx"] - (h["x1"] - h["x0"]) * 0.04, h["y0"] + (h["y1"] - h["y0"]) * 0.18], dtype=float)
    head_tip = np.array([head_p[0], h["y1"] - 10.0], dtype=float)
    hat_p = np.array([ht["tx"], ht["y0"] + (ht["y1"] - ht["y0"]) * 0.25], dtype=float)
    hat_tip = np.array([ht["tx"], ht["y1"] - 8.0], dtype=float)

    # Limb anchor targets (anatomical shoulder & hip joints)
    arm_n_sh = np.array([t["x0"] + (t["x1"] - t["x0"]) * 0.26, t["y0"] + (t["y1"] - t["y0"]) * 0.72], dtype=float)
    arm_f_sh = np.array([t["x0"] + (t["x1"] - t["x0"]) * 0.78, t["y0"] + (t["y1"] - t["y0"]) * 0.70], dtype=float)
    leg_n_hp = np.array([p["tx"] - (p["x1"] - p["x0"]) * 0.06, p["y0"] + (p["y1"] - p["y0"]) * 0.48], dtype=float)
    leg_f_hp = np.array([p["tx"] + (p["x1"] - p["x0"]) * 0.08, p["y0"] + (p["y1"] - p["y0"]) * 0.48], dtype=float)

    def trace_noodle(layer, anchor_sp, is_leg=True):
        mask = np.array(layer["im"])[:, :, 3] > 20
        anchor_px = bka.spine_to_local_px(layer, anchor_sp[0], anchor_sp[1])
        pts_px = bka.trace_limb_chain(mask, anchor_px, is_leg=is_leg, style="noodle")
        pts_sp = [bka.local_px_to_spine(layer, qx, qy) for qx, qy in pts_px]
        if np.linalg.norm(pts_sp[-1] - anchor_sp) < np.linalg.norm(pts_sp[0] - anchor_sp):
            pts_sp = list(reversed(pts_sp))
        # Resample to exact 4 segments (upper -> mid -> lower -> foot/hand)
        return resample_polyline(pts_sp, n_segs=4)

    chains = {
        "p1_leg_far": trace_noodle(layers["p1_leg_far"], leg_f_hp, is_leg=True),
        "p1_leg_near": trace_noodle(layers["p1_leg_near"], leg_n_hp, is_leg=True),
        "p2_leg_far": trace_noodle(layers["p2_leg_far"], leg_f_hp, is_leg=True),
        "p2_leg_near": trace_noodle(layers["p2_leg_near"], leg_n_hp, is_leg=True),
        "p1_arm_far": trace_noodle(layers["p1_arm_far"], arm_f_sh, is_leg=False),
        "p1_arm_near": trace_noodle(layers["p1_arm_near"], arm_n_sh, is_leg=False),
        "p2_arm_near": trace_noodle(layers["p2_arm_near"], arm_n_sh, is_leg=False),
    }

    suffixes_leg = ["", "_mid", "_lower", "_foot"]
    suffixes_arm = ["", "_mid", "_lower", "_hand"]
    chain_segments = {}
    for cname, pts in chains.items():
        sffx = suffixes_leg if "leg" in cname else suffixes_arm
        chain_segments[cname] = [
            (f"{cname}{sf}", pts[i], pts[i + 1]) for i, sf in enumerate(sffx)
        ]

    medal_seg = None
    if cfg["has_medal"]:
        m = layers["medal"]
        m_top = np.array([m["tx"], m["y1"] - 10.0], dtype=float)
        m_bot = np.array([m["tx"], m["y0"] + 16.0], dtype=float)
        medal_seg = ("medal", "chest", m_top, m_bot)

    return {
        "cfg": cfg,
        "rig": rig,
        "layers": layers,
        "pivots": {
            "body": pelvis_c,
            "chest": chest_p,
            "neck": neck_p,
            "head": head_p,
            "head_tip": head_tip,
            "hat": hat_p,
            "hat_tip": hat_tip,
        },
        "chains": chains,
        "chain_segments": chain_segments,
        "medal_seg": medal_seg,
    }


def add_bone(bones_list, world_map, name, parent, p0, p1, transform=None):
    """Append a Spine bone in parent-local coordinates and record its world matrix."""
    dx, dy = float(p1[0] - p0[0]), float(p1[1] - p0[1])
    length = max(4.0, math.hypot(dx, dy))
    w_ang = math.degrees(math.atan2(dy, dx))
    pm, pw_ang = world_map[parent]
    inv_pm = np.linalg.inv(pm)
    lp = inv_pm @ np.array([p0[0], p0[1], 1.0])
    l_ang = ka._wrap_deg(w_ang - pw_ang)

    b = {
        "name": name,
        "parent": parent,
        "x": round(float(lp[0]), 2),
        "y": round(float(lp[1]), 2),
        "rotation": round(float(l_ang), 2),
        "length": round(float(length), 2),
    }
    if transform:
        b["transform"] = transform
    bones_list.append(b)
    world_map[name] = (ka._mat2d(p0[0], p0[1], w_ang), w_ang)
    return b


def make_mesh_safe(alpha, extra=()):
    """Alpha-contour Delaunay mesh with float32-safe vertex lookup (fixes OpenCV Subdiv2D
    float32 rounding dropping interior triangles and punching polygon holes)."""
    import cv2

    h, w = alpha.shape
    m = (alpha > 8).astype(np.uint8)
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * bka.MESH_MARGIN + 1,) * 2))
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cnts:
        return [(0.0, 0.0), (float(w), 0.0), (float(w), float(h)), (0.0, float(h))], [[0, 1, 2], [0, 2, 3]], 4
    main_cnt = max(cnts, key=cv2.contourArea)
    eps = max(1.8, min(w, h) * 0.012)
    hull_arr = cv2.approxPolyDP(main_cnt, eps, True)[:, 0, :].astype(np.float64)
    hull_arr[:, 0] = np.clip(hull_arr[:, 0], 0, w)
    hull_arr[:, 1] = np.clip(hull_arr[:, 1], 0, h)
    hull = [tuple(p) for i, p in enumerate(hull_arr) if i == 0 or tuple(p) != tuple(hull_arr[i - 1])]
    if len(hull) > 1 and hull[0] == hull[-1]:
        hull.pop()

    poly_mask = np.zeros((h, w), np.uint8)
    cv2.fillPoly(poly_mask, [np.round(np.array(hull)).astype(np.int32)], 1)
    dist = cv2.distanceTransform(poly_mask, cv2.DIST_L2, 5)
    step = float(np.clip(min(w, h) / 4.5, 42, 95))
    inner = [
        (float(round(x * 4.0) / 4.0), float(round(y * 4.0) / 4.0))
        for y in np.arange(step / 2, h, step)
        for x in np.arange(step / 2, w, step)
        if dist[int(y), int(x)] > step * 0.38
    ]
    for qx, qy in extra:
        qx_q = float(round(float(qx) * 4.0) / 4.0)
        qy_q = float(round(float(qy) * 4.0) / 4.0)
        if 0 <= qx_q < w and 0 <= qy_q < h and dist[int(qy_q), int(qx_q)] > 5 and all(math.hypot(qx_q - a, qy_q - b) > 14 for a, b in inner):
            inner.append((qx_q, qy_q))

    poly = np.array(hull, np.float32)
    for _ in range(25):
        pts = hull + inner
        sub = cv2.Subdiv2D((-4, -4, w + 8, h + 8))
        pts_arr = np.array(pts, dtype=np.float64)
        index = {}
        for i, p in enumerate(pts):
            key = (round(float(np.float32(p[0])), 2), round(float(np.float32(p[1])), 2))
            if key in index:
                continue
            index[key] = i
            sub.insert((float(p[0]), float(p[1])))
        tris = []
        for t in sub.getTriangleList():
            ids = []
            ok = True
            for k in (0, 2, 4):
                tx, ty = float(t[k]), float(t[k + 1])
                vid = index.get((round(tx, 2), round(ty, 2)))
                if vid is None:
                    # Fallback nearest vertex within 0.05 px (handles any float32 representation drift)
                    d2 = (pts_arr[:, 0] - tx) ** 2 + (pts_arr[:, 1] - ty) ** 2
                    best = int(np.argmin(d2))
                    if d2[best] <= 0.05 ** 2:
                        vid = best
                if vid is None:
                    ok = False
                    break
                ids.append(vid)
            if not ok or len(set(ids)) < 3:
                continue
            c = ((t[0] + t[2] + t[4]) / 3, (t[1] + t[3] + t[5]) / 3)
            if cv2.pointPolygonTest(poly, (float(c[0]), float(c[1])), False) > 0:
                tris.append(ids)
        edges = {tuple(sorted((a, b))) for a, b, c in tris for a, b in ((a, b), (b, c), (c, a))}
        missing = [i for i in range(len(hull)) if tuple(sorted((i, (i + 1) % len(hull)))) not in edges]
        if not missing:
            return pts, tris, len(hull)
        added = False
        for i in missing:
            p0 = np.array(hull[i])
            p1 = np.array(hull[(i + 1) % len(hull)])
            mid = (p0 + p1) * 0.5
            mp = (float(round(mid[0] * 4.0) / 4.0), float(round(mid[1] * 4.0) / 4.0))
            if all(math.hypot(mp[0] - a, mp[1] - b) > 2.0 for a, b in hull):
                hull.insert(i + 1, mp)
                poly = np.array(hull, np.float32)
                added = True
                break
        if not added:
            return pts, tris, len(hull)
    return pts, tris, len(hull)


def build_anchored_limb_mesh(rig, layer, segs, bind, bone_index,
                             anchor_bone=None, anchor_max=0.0, anchor_zone=0.80):
    """Build geodesic weighted Spine 3.8 MeshAttachment from explicit (role, p0, p1) bone segments,
    optionally blending proximal vertices near the joint (p0) onto `anchor_bone` (chest/body)
    so the shoulder / hip cap stays smoothly anchored to the torso / pelvis.
    """
    im = layer["im"]
    w, h = im.size
    alpha = np.array(im)[:, :, 3]
    names = []
    sources = []
    extra_pts = []

    for brole, p0, p1 in segs:
        q0 = np.asarray(bka.spine_to_local_px(layer, p0[0], p0[1]), float)
        q1 = np.asarray(bka.spine_to_local_px(layer, p1[0], p1[1]), float)
        names.append(f"{rig}_{brole}")
        sources.append([np.array([q0, q1], float)])
        extra_pts.extend([tuple(q0 * (1 - t) + q1 * t) for t in np.linspace(0, 1, 6)])

    points, tris, hull = make_mesh_safe(alpha, extra_pts)
    sil = alpha > 8
    geo = bka.geodesic(sil, sources)

    sigma = max(18.0, min(w, h) * 0.11)
    weights = bka._sample_geodesic_weights(points, geo, sources, sil, w, h, sigma)

    nbr = [set() for _ in points]
    for tri in tris:
        for a, b in zip(tri, tri[1:] + tri[:1]):
            if math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1]) < 45:
                nbr[a].add(b)
                nbr[b].add(a)
    for _ in range(3):
        weights = 0.65 * weights + 0.35 * np.array([
            weights[list(ns)].mean(axis=0) if ns else weights[i]
            for i, ns in enumerate(nbr)
        ])

    # Optional proximal anchor blend (shoulder -> chest, hip -> body/pelvis)
    if anchor_bone and anchor_max > 0.0:
        p0_root = np.asarray(segs[0][1], float)
        p1_root = np.asarray(segs[0][2], float)
        v_seg = p1_root - p0_root
        seg_len = max(1e-3, float(np.linalg.norm(v_seg)))
        u_dir = v_seg / seg_len

        w_anc = np.zeros(len(points), dtype=float)
        for i, (qx, qy) in enumerate(points):
            p = bka.local_px_to_spine(layer, qx, qy)
            t_proj = float(np.dot(p - p0_root, u_dir)) / seg_len
            if t_proj <= 0.05:
                w_anc[i] = anchor_max
            elif t_proj < anchor_zone:
                s = (t_proj - 0.05) / max(1e-3, anchor_zone - 0.05)
                w_anc[i] = anchor_max * (1.0 - ka._smoothstep(s))
            else:
                w_anc[i] = 0.0

        # Smooth anchor weights over mesh neighbors to avoid abrupt seams
        for _ in range(4):
            w_anc = 0.60 * w_anc + 0.40 * np.array([
                w_anc[list(ns)].mean() if ns else w_anc[i]
                for i, ns in enumerate(nbr)
            ])

        names.append(anchor_bone)
        weights = np.hstack([weights * (1.0 - w_anc[:, None]), w_anc[:, None]])

    inv = [np.linalg.inv(bind[n]) for n in names]
    verts = []
    for (qx, qy), ws in zip(points, weights):
        p = bka.local_px_to_spine(layer, qx, qy)
        ids = [i for i in np.argsort(-ws)[:4] if ws[i] >= 0.02]
        if not ids:
            ids = [int(np.argmax(ws))]
        total = float(ws[ids].sum())
        verts.append(len(ids))
        for k in ids:
            q = inv[k] @ np.r_[p, 1.0]
            verts.extend([bone_index[names[k]], round(float(q[0]), 4), round(float(q[1]), 4), round(float(ws[k] / total), 6)])

    return {
        "type": "mesh",
        "path": layer["att"],
        "width": w,
        "height": h,
        "uvs": [round(v, 6) for qx, qy in points for v in (qx / w, qy / h)],
        "triangles": [int(i) for tri in tris for i in tri],
        "vertices": verts,
        "hull": hull,
        "edges": [v for i in range(hull) for v in (2 * i, 2 * ((i + 1) % hull))],
    }


def build_skeleton(anatomies, patch_im):
    bones = [{"name": "root"}]
    slots = []
    skin_default = {}
    world_map = {"root": (ka._mat2d(0.0, 0.0, 0.0), 0.0)}

    for an in anatomies:
        rig = an["rig"]
        cfg = an["cfg"]
        piv = an["pivots"]
        layers = an["layers"]
        ox = cfg["setup_x"]

        # Rig container bone at setup_x (so lineup_all_3 can show all 3 cleanly)
        bones.append({"name": rig, "parent": "root", "x": ox, "y": 0.0})
        world_map[rig] = (ka._mat2d(0.0, 0.0, 0.0), 0.0)

        # Core hierarchy: body -> breath -> chest (noScale) -> neck (noScale) -> head (noScale) -> hat (noScale)
        body_p = piv["body"]
        chest_p = piv["chest"]
        neck_p = piv["neck"]
        head_p = piv["head"]
        head_tip = piv["head_tip"]
        hat_p = piv["hat"]
        hat_tip = piv["hat_tip"]

        add_bone(bones, world_map, f"{rig}_body", rig, body_p, chest_p)
        add_bone(bones, world_map, f"{rig}_breath", f"{rig}_body", body_p, chest_p)
        add_bone(bones, world_map, f"{rig}_chest", f"{rig}_breath", chest_p, neck_p, transform="noScale")
        add_bone(bones, world_map, f"{rig}_neck", f"{rig}_chest", neck_p, head_p, transform="noScale")
        add_bone(bones, world_map, f"{rig}_head", f"{rig}_neck", head_p, head_tip, transform="noScale")
        add_bone(bones, world_map, f"{rig}_hat", f"{rig}_head", hat_p, hat_tip, transform="noScale")

        if an["medal_seg"] is not None:
            _, _, m0, m1 = an["medal_seg"]
            add_bone(bones, world_map, f"{rig}_medal", f"{rig}_chest", m0, m1, transform="noScale")

        # Limb 4-bone noodle chains (all child bones noScale so torso S&S doesn't distort limbs)
        for cname, segs in an["chain_segments"].items():
            parent_root = f"{rig}_chest" if "arm" in cname else f"{rig}_body"
            prev_b = parent_root
            for idx, (role, p0, p1) in enumerate(segs):
                bname = f"{rig}_{role}"
                add_bone(bones, world_map, bname, prev_b, p0, p1, transform="noScale")
                prev_b = bname

        # Dedicated sleeve patch bone (parented to chest, setup at 38% along p1_arm_near[0])
        _, p1_a0, p1_a1 = an["chain_segments"]["p1_arm_near"][0]
        patch_p0 = p1_a0 + 0.38 * (p1_a1 - p1_a0)
        patch_p1 = patch_p0 + 0.35 * (p1_a1 - p1_a0)
        add_bone(bones, world_map, f"{rig}_patch", f"{rig}_chest", patch_p0, patch_p1, transform="noScale")

        # Build bone index & rig-local bind matrices for geodesic mesh skinning
        bone_idx = {b["name"]: i for i, b in enumerate(bones)}
        bind = {bn: bka.mat_rad(float(M[0, 2]), float(M[1, 2]), math.radians(float(ang))) for bn, (M, ang) in world_map.items()}

        def bone_world_pose(bname):
            M, ang = world_map[bname]
            return float(M[0, 2]), float(M[1, 2]), float(ang)

        # Slots & attachments
        for slot_suffix, layer_key, _ in BASE_SLOTS:
            if layer_key == "medal" and not cfg["has_medal"]:
                continue
            sname = f"{rig}_s_{slot_suffix}"
            if layer_key == "patch":
                slot_bone = f"{rig}_patch"
                # ONE shared texture `pol_patch` across all 3 policemen!
                # Shield upright (-Y=top, +Y=tip); rotation=+90 aligns top->tip along bone +X (shoulder->elbow)
                skin_default[sname] = {
                    "pol_patch": {
                        "x": 0.0,
                        "y": 0.0,
                        "rotation": 90.0,
                        "width": patch_im.width,
                        "height": patch_im.height,
                    }
                }
                slots.append({"name": sname, "bone": slot_bone, "attachment": "pol_patch"})
                continue

            lay = layers[layer_key]
            att_name = lay["att"]
            is_limb = layer_key in an["chain_segments"]

            # Initial attachment visibility: show phase_1 + shared body by default
            init_att = att_name if not layer_key.startswith("p2_") else None

            if is_limb:
                segs = an["chain_segments"][layer_key]
                slot_bone = f"{rig}_{segs[0][0]}"
                if "arm_near" in layer_key:
                    # Anchor shoulder cap partially to torso (chest) so shoulder doesn't over-rotate/detach
                    mesh = build_anchored_limb_mesh(
                        rig, lay, segs, bind, bone_idx,
                        anchor_bone=f"{rig}_chest", anchor_max=0.52, anchor_zone=1.05,
                    )
                elif "leg" in layer_key:
                    # Anchor upper hip cap partially to pelvis (body) so thigh stays seated in pelvis
                    mesh = build_anchored_limb_mesh(
                        rig, lay, segs, bind, bone_idx,
                        anchor_bone=f"{rig}_body", anchor_max=0.45, anchor_zone=1.05,
                    )
                else:
                    # p1_arm_far sits behind torso and swings full ~135 deg arc -> keep clean 4-bone weights
                    mesh = build_anchored_limb_mesh(rig, lay, segs, bind, bone_idx)
                skin_default[sname] = {att_name: mesh}
            else:
                if layer_key == "pelvis":
                    slot_bone = f"{rig}_body"
                elif layer_key in ("torso", "belt"):
                    slot_bone = f"{rig}_breath"
                elif layer_key == "medal":
                    slot_bone = f"{rig}_medal"
                elif layer_key == "head":
                    slot_bone = f"{rig}_head"
                elif layer_key == "hat":
                    slot_bone = f"{rig}_hat"
                else:
                    slot_bone = f"{rig}_body"

                bx, by, bang = bone_world_pose(slot_bone)
                inv_b = np.linalg.inv(ka._mat2d(bx, by, bang))
                lp = inv_b @ np.array([lay["tx"], lay["ty"], 1.0])
                lrot = ka._wrap_deg(-bang)
                skin_default[sname] = {
                    att_name: {
                        "x": round(float(lp[0]), 2),
                        "y": round(float(lp[1]), 2),
                        "rotation": round(float(lrot), 2),
                        "width": lay["im"].width,
                        "height": lay["im"].height,
                    }
                }

            sl = {"name": sname, "bone": slot_bone}
            if init_att:
                sl["attachment"] = init_att
            slots.append(sl)

    return {
        "skeleton": {
            "spine": "3.8.75",
            "width": 1600,
            "height": 900,
            "images": "./parts/",
        },
        "bones": bones,
        "slots": slots,
        "skins": [{"name": "default", "attachments": skin_default}],
        "animations": {},
    }


def hide_other_rigs(anim, all_rigs, visible_rigs, skel):
    """Hide all slots of rigs not in `visible_rigs`."""
    for s in skel["slots"]:
        rig = s["name"].split("_s_")[0]
        if rig not in visible_rigs:
            anim["slots"][s["name"]] = {"attachment": [{"time": 0.0, "name": None}]}


def build_stage_run_tracks(anim, skel, an, recenter_to_zero=True):
    """Generate grounded 2-phase run cycle ported from Kep (`kep_animations.py`):
    - Stance vs Swing asymmetry: stance leg straightens, levels its foot parallel to the ground
      for real ground contact & push-off; swing leg folds knee high to clear ground.
    - True world-space FK Meet-Halfway 50/50 solver at both swaps (t=0 and t=T/2) for both
      leg pairs AND near arm (rotation-only on child bones -> 0.000 px GAP, 0.0° swap jump!).
    - Grounded body bounce: drops to ground contact at passing/stance, springs up on push-off.
    """
    rig = an["rig"]
    cfg = an["cfg"]
    T = cfg["T"]
    half = T * 0.5
    n_steps = 16
    bones_by_name = {b["name"]: b for b in skel["bones"]}

    if recenter_to_zero:
        anim["bones"][rig] = {"translate": [{"time": 0.0, "x": round(-cfg["setup_x"], 2), "y": 0.0}]}

    # Slot visibility swaps at t=0 (phase_1) and t=half (phase_2).
    # p1_arm_far stays continuously visible behind torso (just like Kep's run_fast arm_far)!
    p1_slots = [f"{rig}_s_p1_leg_far", f"{rig}_s_p1_leg_near", f"{rig}_s_p1_arm_near"]
    p2_slots = [f"{rig}_s_p2_leg_far", f"{rig}_s_p2_leg_near", f"{rig}_s_p2_arm_near"]
    shared_slots = [f"{rig}_s_p1_arm_far", f"{rig}_s_pelvis", f"{rig}_s_torso", f"{rig}_s_belt", f"{rig}_s_head", f"{rig}_s_hat", f"{rig}_s_patch"]
    if cfg["has_medal"]:
        shared_slots.append(f"{rig}_s_medal")

    slot_att = {s["name"]: list(skel["skins"][0]["attachments"][s["name"]].keys())[0] for s in skel["slots"]}
    for sn in shared_slots:
        anim["slots"][sn] = {"attachment": [{"time": 0.0, "name": slot_att[sn]}]}
    for sn in p1_slots:
        anim["slots"][sn] = {"attachment": [
            {"time": 0.0, "name": slot_att[sn]},
            {"time": round(half, 4), "name": None},
            {"time": round(T, 4), "name": slot_att[sn]},
        ]}
    for sn in p2_slots:
        anim["slots"][sn] = {"attachment": [
            {"time": 0.0, "name": None},
            {"time": round(half, 4), "name": slot_att[sn]},
            {"time": round(T, 4), "name": None},
        ]}

    def chain_names(cname):
        return [f"{rig}_{role}" for role, _, _ in an["chain_segments"][cname]]

    body_rot_bind = bones_by_name[f"{rig}_body"].get("rotation", 0.0)
    def world_to_body_local(wx, wy):
        pa = math.radians(body_rot_bind)
        ca, sa = math.cos(pa), math.sin(pa)
        return (ca * wx + sa * wy, -sa * wx + ca * wy)

    leg_amp = cfg["leg_amp"]
    knee_amp = cfg["knee_amp"]
    arm_sh = cfg["arm_sh_amp"]
    arm_el = cfg["arm_el_amp"]

    # ------------------------------------------------------------------
    # 1. Base stance/swing leg curves (from Kep `_apply_meet_halfway_legs`)
    # ------------------------------------------------------------------
    # Native art at u=0.5:
    #   phase_1: leg_near FORWARD, leg_far BACKWARD
    #   phase_2: leg_far  FORWARD, leg_near BACKWARD
    # At u=0 / u=1 (passing): stance leg plants flat on ground, swing leg folds & lifts.
    ch_legs = {
        "p1": {"leg_far": chain_names("p1_leg_far"), "leg_near": chain_names("p1_leg_near")},
        "p2": {"leg_far": chain_names("p2_leg_far"), "leg_near": chain_names("p2_leg_near")},
    }

    # Precompute bind world angles for foot leveling
    def bind_world_angle(bname):
        ang = 0.0
        cur = bname
        while cur != "root":
            b = bones_by_name[cur]
            ang += b.get("rotation", 0.0)
            cur = b["parent"]
        return ang

    def base_leg_deltas(ph, u):
        c = 0.5 * (1.0 + math.cos(2.0 * math.pi * u))
        w0 = ka._smoothstep(1.0 - u / 0.5) if u < 0.5 else 0.0
        w1 = ka._smoothstep((u - 0.5) / 0.5) if u > 0.5 else 0.0
        fold_first = math.sin(math.pi * (u / 0.5)) if u < 0.5 else 0.0
        fold_second = math.sin(math.pi * ((u - 0.5) / 0.5)) if u > 0.5 else 0.0

        tr_near = world_to_body_local(-4.0 * c, 0.0)
        tr_far = world_to_body_local(3.5 * c, 1.0 * c)
        d = {}

        if ph == "p1":
            # u=0: leg_near SWING (fwd), leg_far STANCE (ground)
            # u=1: leg_near STANCE (ground), leg_far SWING (fwd)
            swing_near, stance_near = w0, w1
            swing_far, stance_far = w1, w0
            d[ch_legs["p1"]["leg_near"][0]] = {"rotate": -leg_amp * 0.72 * c + 9.0 * swing_near - 4.0 * stance_near, "translate": tr_near}
            d[ch_legs["p1"]["leg_far"][0]] = {"rotate": +leg_amp * 0.72 * c + 9.0 * swing_far - 4.0 * stance_far, "translate": tr_far}
            f_near, f_far = fold_first, fold_second
        else:
            # u=0: leg_near STANCE (ground), leg_far SWING (fwd)
            # u=1: leg_near SWING (fwd), leg_far STANCE (ground)
            swing_far, stance_far = w0, w1
            swing_near, stance_near = w1, w0
            d[ch_legs["p2"]["leg_far"][0]] = {"rotate": -leg_amp * 0.72 * c + 9.0 * swing_far - 4.0 * stance_far, "translate": tr_far}
            d[ch_legs["p2"]["leg_near"][0]] = {"rotate": +leg_amp * 0.72 * c + 9.0 * swing_near - 4.0 * stance_near, "translate": tr_near}
            f_far, f_near = fold_first, fold_second

        for base_leg, fold, sw, st in (
            ("leg_far", f_far, swing_far, stance_far),
            ("leg_near", f_near, swing_near, stance_near),
        ):
            ch = ch_legs[ph][base_leg]
            # Drive more of the stride through internal chain bending (_mid/_lower) so hip root stays calm
            r1 = -knee_amp * 0.52 * fold - 24.0 * sw + 15.0 * st
            r2 = -knee_amp * 0.55 * fold - 30.0 * sw + 12.0 * st
            d[ch[1]] = {"rotate": r1}
            d[ch[2]] = {"rotate": r2}
            # Foot leveling: during stance, counter-rotate foot so sole sits PARALLEL to ground (~-12 deg),
            # then roll into push-off as it leaves stance!
            cum_rot = d[ch[0]]["rotate"] + r1 + r2
            cur_foot_world = ka._wrap_deg(bind_world_angle(ch[3]) + cum_rot)
            # Target sole angle: -10 deg (flat on ground facing right) during stance
            level_delta = ka._wrap_deg(-10.0 - cur_foot_world)
            level_delta = max(-42.0, min(42.0, level_delta))
            r3 = level_delta * st + knee_amp * 0.25 * fold * (1.0 - st)
            d[ch[3]] = {"rotate": r3}
        return d

    def fk_chain_set(ph, deltas, root_parent_name=f"{rig}_body", chain_dict=None):
        """Forward kinematics for all chains in `chain_dict[ph]` in rig-local space."""
        Wd = {rig: ka._mat2d(0.0, 0.0, 0.0)}
        # Build path down to root_parent_name
        anc = []
        cur = root_parent_name
        while cur != rig:
            anc.append(cur)
            cur = bones_by_name[cur]["parent"]
        for bn in reversed(anc):
            b = bones_by_name[bn]
            Wd[bn] = Wd[b["parent"]] @ ka._mat2d(b.get("x", 0.0), b.get("y", 0.0), b.get("rotation", 0.0))

        for _, bnames in chain_dict[ph].items():
            for bn in bnames:
                b = bones_by_name[bn]
                dd = deltas.get(bn, {})
                tx, ty = dd.get("translate", (0.0, 0.0))
                rot = dd.get("rotate", 0.0)
                Wd[bn] = Wd[b["parent"]] @ ka._mat2d(
                    b.get("x", 0.0) + tx, b.get("y", 0.0) + ty, b.get("rotation", 0.0) + rot
                )
        return Wd

    def solve_swap_rot_only(pa, ua, pb, ub, base_fn, chain_dict, root_parent_name):
        """True FK Meet-Halfway 50/50:
        - Root bone (idx 0): meets at exact midpoint (P_mid, A) -> 0.00 px & 0.0 deg jump at swap!
          (Shoulder/hip cap stays visually anchored to torso/pelvis via partial chest/body mesh weights.)
        - Child bones (idx 1..3): ROTATION-ONLY to exact circular-mean world angle A -> 0.000 px GAP & 0.0 deg jump!
        """
        da, db = base_fn(pa, ua), base_fn(pb, ub)
        Wa = fk_chain_set(pa, da, root_parent_name, chain_dict)
        Wb = fk_chain_set(pb, db, root_parent_name, chain_dict)
        ca, cb = {}, {}

        for key in chain_dict[pa].keys():
            bnames_a = chain_dict[pa][key]
            bnames_b = chain_dict[pb][key]
            target_parent = {}
            for idx, (bn_a, bn_b) in enumerate(zip(bnames_a, bnames_b)):
                Ma = Wa[bn_a]
                Mb = Wb[bn_b]
                A = ka._circ_mean_deg(ka._mat_angle(Ma), ka._mat_angle(Mb))
                P_mid = (ka._mat_pos(Ma) + ka._mat_pos(Mb)) * 0.5

                for ph, bn, Wx, dx, out in (
                    (pa, bn_a, Wa, da, ca),
                    (pb, bn_b, Wb, db, cb),
                ):
                    b = bones_by_name[bn]
                    parent = b["parent"]
                    pw = target_parent.get((ph, parent), Wx[parent])
                    cur = dx.get(bn, {})
                    cur_t = cur.get("translate", (0.0, 0.0))
                    cur_r = cur.get("rotate", 0.0)
                    rot_corr = float(ka._wrap_deg(A - ka._mat_angle(pw) - b.get("rotation", 0.0) - cur_r))

                    if idx == 0:
                        # Root bone (hip / shoulder): exact 50/50 midpoint so swap has ZERO jump
                        local_p = np.linalg.inv(pw) @ np.array([P_mid[0], P_mid[1], 1.0])
                        tr_corr = (
                            float(local_p[0] - b.get("x", 0.0) - cur_t[0]),
                            float(local_p[1] - b.get("y", 0.0) - cur_t[1]),
                        )
                        out[bn] = {"translate": tr_corr, "rotate": rot_corr}
                        target_parent[(ph, bn)] = ka._mat2d(P_mid[0], P_mid[1], A)
                    else:
                        # Child bones: ROTATION-ONLY to exact midpoint angle A (0.000 px GAP & 0.0 deg jump!)
                        out[bn] = {"rotate": rot_corr}
                        child_w = pw @ ka._mat2d(b.get("x", 0.0), b.get("y", 0.0), b.get("rotation", 0.0) + cur_r + rot_corr)
                        target_parent[(ph, bn)] = child_w
        return ca, cb

    # Solve both leg swaps: t=T/2 (p1(1) <-> p2(0)) and t=0/T (p2(1) <-> p1(0))
    s1_a, s1_b = solve_swap_rot_only("p1", 1.0, "p2", 0.0, base_leg_deltas, ch_legs, f"{rig}_body")
    s2_b, s2_a = solve_swap_rot_only("p2", 1.0, "p1", 0.0, base_leg_deltas, ch_legs, f"{rig}_body")
    leg_corr = {"p1": (s2_a, s1_a), "p2": (s1_b, s2_b)}

    def eval_leg_corrected(ph, u):
        d = {k: dict(v) for k, v in base_leg_deltas(ph, u).items()}
        c0, c1 = leg_corr[ph]
        ws = ka._smoothstep(1.0 - u / 0.5) if u < 0.5 else 0.0
        we = ka._smoothstep((u - 0.5) / 0.5) if u > 0.5 else 0.0
        for c, w in ((c0, ws), (c1, we)):
            if w <= 0.0:
                continue
            for bn, kinds in c.items():
                dd = d.setdefault(bn, {})
                if "rotate" in kinds:
                    dd["rotate"] = dd.get("rotate", 0.0) + w * kinds["rotate"]
                if "translate" in kinds:
                    t0 = dd.get("translate", (0.0, 0.0))
                    tv = kinds["translate"]
                    dd["translate"] = (t0[0] + w * tv[0], t0[1] + w * tv[1])
        return d

    # Sample legs & compute real lowest-foot Y at each time step to ground the body bounce!
    foot_low_y = {}
    for k, ph in enumerate(("p1", "p2")):
        t0 = k * half
        samples = [(i / n_steps, eval_leg_corrected(ph, i / n_steps)) for i in range(n_steps + 1)]
        for u, d in samples:
            t = round(t0 + u * half, 4)
            W = fk_chain_set(ph, d, f"{rig}_body", ch_legs)
            min_y = 1e9
            for base_leg in ("leg_far", "leg_near"):
                fb = ch_legs[ph][base_leg][-1]
                M = W[fb]
                flen = bones_by_name[fb].get("length", 20.0)
                ang_r = math.radians(ka._mat_angle(M))
                y_start = float(M[1, 2])
                y_end = y_start + flen * math.sin(ang_r)
                min_y = min(min_y, y_start, y_end)
            foot_low_y[t] = min_y

        all_bns = ch_legs[ph]["leg_far"] + ch_legs[ph]["leg_near"]
        for bn in all_bns:
            is_root = bn in (ch_legs[ph]["leg_far"][0], ch_legs[ph]["leg_near"][0])
            rot_keys, tr_keys = [], []
            for u, d in samples:
                t = round(t0 + u * half, 4)
                dd = d.get(bn, {})
                rot_keys.append({"time": t, "angle": round(float(dd.get("rotate", 0.0)), 3)})
                if is_root:
                    tx, ty = dd.get("translate", (0.0, 0.0))
                    tr_keys.append({"time": t, "x": round(float(tx), 3), "y": round(float(ty), 3)})
            if k == 0:
                rot_keys.append(dict(rot_keys[0], time=round(T, 4)))
                if is_root:
                    tr_keys.append(dict(tr_keys[0], time=round(T, 4)))
            else:
                rot_keys.insert(0, dict(rot_keys[-1], time=0.0))
                if is_root:
                    tr_keys.insert(0, dict(tr_keys[-1], time=0.0))
            anim["bones"][bn] = {"rotate": rot_keys}
            if is_root:
                anim["bones"][bn]["translate"] = tr_keys

    # ------------------------------------------------------------------
    # 2. Near arm true FK Meet-Halfway 50/50 (p1_arm_near <-> p2_arm_near)
    # ------------------------------------------------------------------
    ch_arms = {
        "p1": {"arm_near": chain_names("p1_arm_near")},
        "p2": {"arm_near": chain_names("p2_arm_near")},
    }

    def base_arm_deltas(ph, u):
        whip = math.sin(2.0 * math.pi * u)
        ch = ch_arms[ph]["arm_near"]
        # Stronger elbow/forearm flexion at max forward reach (phase_2 peak u=0.5, zero at swap u=0/1)
        fwd_flex = (math.sin(math.pi * u) ** 2) if ph == "p2" else 0.0
        # pol_fat p2_arm_near has flatter native bend (+54 deg vs +93 deg on fit/marathon), so boost slightly
        flex_boost = 1.25 if rig == "pol_fat" else 1.0
        return {
            ch[0]: {"rotate": arm_sh * 0.35 * whip + 3.0 * fwd_flex, "translate": (0.0, 0.0)},
            ch[1]: {"rotate": arm_el * 0.45 * whip + 18.0 * fwd_flex * flex_boost},
            ch[2]: {"rotate": arm_el * 0.35 * whip + 22.0 * fwd_flex * flex_boost},
            ch[3]: {"rotate": 6.0 * whip + 12.0 * fwd_flex * flex_boost},
        }

    as1_a, as1_b = solve_swap_rot_only("p1", 1.0, "p2", 0.0, base_arm_deltas, ch_arms, f"{rig}_chest")
    as2_b, as2_a = solve_swap_rot_only("p2", 1.0, "p1", 0.0, base_arm_deltas, ch_arms, f"{rig}_chest")
    arm_corr = {"p1": (as2_a, as1_a), "p2": (as1_b, as2_b)}

    def eval_arm_corrected(ph, u):
        d = {k: dict(v) for k, v in base_arm_deltas(ph, u).items()}
        c0, c1 = arm_corr[ph]
        ws = ka._smoothstep(1.0 - u / 0.5) if u < 0.5 else 0.0
        we = ka._smoothstep((u - 0.5) / 0.5) if u > 0.5 else 0.0
        for c, w in ((c0, ws), (c1, we)):
            if w <= 0.0:
                continue
            for bn, kinds in c.items():
                dd = d.setdefault(bn, {})
                if "rotate" in kinds:
                    dd["rotate"] = dd.get("rotate", 0.0) + w * kinds["rotate"]
                if "translate" in kinds:
                    t0 = dd.get("translate", (0.0, 0.0))
                    tv = kinds["translate"]
                    dd["translate"] = (t0[0] + w * tv[0], t0[1] + w * tv[1])
        return d

    for k, ph in enumerate(("p1", "p2")):
        t0 = k * half
        samples = [(i / n_steps, eval_arm_corrected(ph, i / n_steps)) for i in range(n_steps + 1)]
        bns = ch_arms[ph]["arm_near"]
        for idx, bn in enumerate(bns):
            rot_keys, tr_keys = [], []
            for u, d in samples:
                t = round(t0 + u * half, 4)
                dd = d.get(bn, {})
                rot_keys.append({"time": t, "angle": round(float(dd.get("rotate", 0.0)), 3)})
                if idx == 0:
                    tx, ty = dd.get("translate", (0.0, 0.0))
                    tr_keys.append({"time": t, "x": round(float(tx), 3), "y": round(float(ty), 3)})
            if k == 0:
                rot_keys.append(dict(rot_keys[0], time=round(T, 4)))
                if idx == 0:
                    tr_keys.append(dict(tr_keys[0], time=round(T, 4)))
            else:
                rot_keys.insert(0, dict(rot_keys[-1], time=0.0))
                if idx == 0:
                    tr_keys.insert(0, dict(tr_keys[-1], time=0.0))
            anim["bones"][bn] = {"rotate": rot_keys}
            if idx == 0:
                anim["bones"][bn]["translate"] = tr_keys

    # Dedicated sleeve patch (`{rig}_patch`): follows the active near upper-arm continuously
    # across the entire cycle [0, T] with ZERO swap jump and ONE shared texture!
    patch_bn = f"{rig}_patch"
    pb = bones_by_name[patch_bn]
    pb_x, pb_y, pb_rot = pb.get("x", 0.0), pb.get("y", 0.0), pb.get("rotation", 0.0)
    a1_len = bones_by_name[ch_arms["p1"]["arm_near"][0]].get("length", 68.0)
    a2_len = bones_by_name[ch_arms["p2"]["arm_near"][0]].get("length", 68.0)
    patch_dist = 0.38 * 0.5 * (a1_len + a2_len)

    patch_tr, patch_rot = [], []
    prev_pr = None
    for k, ph in enumerate(("p1", "p2")):
        t0 = k * half
        arm0_bn = ch_arms[ph]["arm_near"][0]
        arm0_b = bones_by_name[arm0_bn]
        ax0, ay0, arot0 = arm0_b.get("x", 0.0), arm0_b.get("y", 0.0), arm0_b.get("rotation", 0.0)
        start_step = 0 if k == 0 else 1
        for step in range(start_step, n_steps + 1):
            u = step / n_steps
            t = round(t0 + u * half, 4)
            dd = eval_arm_corrected(ph, u).get(arm0_bn, {})
            dtx, dty = dd.get("translate", (0.0, 0.0))
            drot = dd.get("rotate", 0.0)
            # Active upper-arm root in chest-local coordinates
            cx_a = ax0 + dtx
            cy_a = ay0 + dty
            ang_a = arot0 + drot
            rad_a = math.radians(ang_a)
            px_l = cx_a + patch_dist * math.cos(rad_a)
            py_l = cy_a + patch_dist * math.sin(rad_a)

            rot_delta = ka._wrap_deg(ang_a - pb_rot)
            if prev_pr is not None:
                rot_delta = prev_pr + ka._wrap_deg(rot_delta - prev_pr)
            prev_pr = rot_delta

            patch_tr.append({"time": t, "x": round(px_l - pb_x, 3), "y": round(py_l - pb_y, 3)})
            patch_rot.append({"time": t, "angle": round(rot_delta, 3)})
    # Ensure exact periodic loop closure at T
    patch_tr[-1] = dict(patch_tr[0], time=round(T, 4))
    patch_rot[-1] = dict(patch_rot[0], time=round(T, 4))
    anim["bones"][patch_bn] = {"translate": patch_tr, "rotate": patch_rot}

    # Far arm (p1_arm_far): stays visible full cycle [0, T] and swings in full contrapposto
    # athletic sprint arc ported from Kep's `run_fast`:
    #   u_full = 0.25 (phase_1 peak: leg_near fwd, arm_near back) -> native FORWARD pump!
    #   u_full = 0.75 (phase_2 peak: leg_far fwd, arm_near fwd)   -> sweeps cleanly BACK behind torso!
    far_bns = chain_names("p1_arm_far")
    chest_bind_w = bind_world_angle(f"{rig}_chest")
    far_bind_w = bind_world_angle(far_bns[0])
    # CW sweep from native forward (-24..-34 deg) down through -90 deg to -168 deg behind back
    far_sweep_deg = -abs(ka._wrap_deg(far_bind_w - (-168.0)))
    # 2.5D shoulder retraction behind torso on back-swing (wider torso on pol_fat needs slightly more -X)
    retract_x = -76.0 if rig == "pol_fat" else -58.0
    retract_y = 14.0
    pa_chest = math.radians(chest_bind_w)
    ca_c, sa_c = math.cos(pa_chest), math.sin(pa_chest)

    n_far = 2 * n_steps
    far_rot_lists = [[] for _ in range(4)]
    far_tr_list = []
    for step in range(n_far + 1):
        u_full = step / n_far
        t = round(u_full * T, 4)
        # phi = 0 at u_full=0.25 (native forward), phi = pi at u_full=0.75 (full back-swing)
        phi = 2.0 * math.pi * u_full - 0.5 * math.pi
        back_sh = 0.5 * (1.0 - ka._eased_cos(phi, 0.22))
        back_mid = 0.5 * (1.0 - ka._eased_cos(phi - 0.22, 0.22))
        back_low = 0.5 * (1.0 - ka._eased_cos(phi - 0.36, 0.22))
        back_hnd = 0.5 * (1.0 - ka._eased_cos(phi - 0.48, 0.22))

        # Root sweeps to -168 deg; elbow/forearm opens on back-swing so arm extends visibly behind back
        far_rot_lists[0].append({"time": t, "angle": round(far_sweep_deg * back_sh, 3)})
        far_rot_lists[1].append({"time": t, "angle": round(-26.0 * back_mid, 3)})
        far_rot_lists[2].append({"time": t, "angle": round(-20.0 * back_low, 3)})
        far_rot_lists[3].append({"time": t, "angle": round(-14.0 * back_hnd, 3)})

        shift_w = back_sh ** 1.15
        wx = retract_x * shift_w
        wy = retract_y * shift_w
        lx = ca_c * wx + sa_c * wy
        ly = -sa_c * wx + ca_c * wy
        far_tr_list.append({"time": t, "x": round(lx, 3), "y": round(ly, 3)})

    for seg_i, bn in enumerate(far_bns):
        anim["bones"][bn] = {"rotate": far_rot_lists[seg_i]}
        if seg_i == 0:
            anim["bones"][bn]["translate"] = far_tr_list

    # ------------------------------------------------------------------
    # 3. Grounded body bounce + squash/stretch + head/hat/medal secondary
    # ------------------------------------------------------------------
    # Ground baseline: at passing (u=0, u=0.5 of full T), lowest foot touches ground y=0;
    # at flight/push-off peak (u=0.25, u=0.75 of full T), body springs upward by cfg["bounce"].
    times = [round(T * i / (2 * n_steps), 4) for i in range(2 * n_steps + 1)]
    pass_y = min(foot_low_y.get(0.0, 0.0), foot_low_y.get(round(half, 4), 0.0))
    body_tr, body_rot = [], []
    breath_sc = []
    chest_rot, neck_rot, head_rot, hat_rot, medal_rot = [], [], [], [], []

    for t in times:
        u = (t / T) % 1.0
        # 2 strides per cycle: lowest at u=0, 0.5 (stance/contact), highest at u=0.25, 0.75 (flight)
        flight = 0.5 * (1.0 - math.cos(4.0 * math.pi * u))  # 0 at contact, 1 at flight peak
        s2 = math.sin(4.0 * math.pi * u)
        c2 = math.cos(4.0 * math.pi * u)
        c1 = math.cos(2.0 * math.pi * u)
        s1 = math.sin(2.0 * math.pi * u)

        # Anchor stance foot on ground line (compensate foot_low_y at contact, spring up in flight)
        fy = foot_low_y.get(t, pass_y)
        ground_corr = -fy * (1.0 - flight) * 0.65
        by = ground_corr + cfg["bounce"] * flight
        bx = 4.0 * s2
        body_tr.append({"time": t, "x": round(bx, 2), "y": round(by, 2)})
        body_rot.append({"time": t, "angle": round(cfg["lean"] + 2.6 * s2, 2)})

        # Squash at contact (c2=+1), stretch at push-off/flight (c2=-1)
        sy = 1.0 - 0.045 * c2
        sx = 1.0 / sy
        breath_sc.append({"time": t, "x": round(sx, 4), "y": round(sy, 4)})

        chest_rot.append({"time": t, "angle": round(2.2 * c1, 2)})
        neck_rot.append({"time": t, "angle": round(-1.8 * s2, 2)})
        head_rot.append({"time": t, "angle": round(-cfg["lean"] * 0.65 - 2.6 * math.sin(4.0 * math.pi * u - 0.45), 2)})
        hat_rot.append({"time": t, "angle": round(-2.8 * math.sin(4.0 * math.pi * u - 0.85), 2)})
        if cfg["has_medal"]:
            medal_rot.append({"time": t, "angle": round(15.0 * math.sin(4.0 * math.pi * u - 0.65) + 4.0 * s1, 2)})

    anim["bones"][f"{rig}_body"] = {"translate": body_tr, "rotate": body_rot}
    anim["bones"][f"{rig}_breath"] = {"scale": breath_sc}
    anim["bones"][f"{rig}_chest"] = {"rotate": chest_rot}
    anim["bones"][f"{rig}_neck"] = {"rotate": neck_rot}
    anim["bones"][f"{rig}_head"] = {"rotate": head_rot}
    anim["bones"][f"{rig}_hat"] = {"rotate": hat_rot}
    if cfg["has_medal"]:
        anim["bones"][f"{rig}_medal"] = {"rotate": medal_rot}


def build_pose_anim(skel, an, phase_num):
    """Static key pose for inspecting exact PSD artwork alignment in Spine Viewer."""
    rig = an["rig"]
    cfg = an["cfg"]
    anim = {"bones": {rig: {"translate": [{"time": 0.0, "x": round(-cfg["setup_x"], 2), "y": 0.0}]}}, "slots": {}}
    all_rigs = [s["rig"] for s in STAGES]
    hide_other_rigs(anim, all_rigs, {rig}, skel)

    slot_att = {s["name"]: list(skel["skins"][0]["attachments"][s["name"]].keys())[0] for s in skel["slots"]}
    for s in skel["slots"]:
        sn = s["name"]
        if not sn.startswith(f"{rig}_s_"):
            continue
        if phase_num == 1:
            vis = not ("_s_p2_" in sn)
        else:
            vis = not ("_s_p1_" in sn)
        anim["slots"][sn] = {"attachment": [{"time": 0.0, "name": slot_att[sn] if vis else None}]}

    # Place shared sleeve patch cleanly onto p2_arm_near in static phase_2 pose
    if phase_num == 2:
        bones_by_name = {b["name"]: b for b in skel["bones"]}
        pb = bones_by_name[f"{rig}_patch"]
        a2 = bones_by_name[f"{rig}_p2_arm_near"]
        rad_a = math.radians(a2.get("rotation", 0.0))
        dist = 0.38 * a2.get("length", 68.0)
        px_l = a2.get("x", 0.0) + dist * math.cos(rad_a)
        py_l = a2.get("y", 0.0) + dist * math.sin(rad_a)
        anim["bones"][f"{rig}_patch"] = {
            "translate": [{"time": 0.0, "x": round(px_l - pb.get("x", 0.0), 3), "y": round(py_l - pb.get("y", 0.0), 3)}],
            "rotate": [{"time": 0.0, "angle": round(ka._wrap_deg(a2.get("rotation", 0.0) - pb.get("rotation", 0.0)), 3)}],
        }
    return anim


def main():
    all_sprites = {}
    patch_im = build_shared_patch_sprite()
    all_sprites["pol_patch"] = patch_im
    anatomies = []
    for cfg in STAGES:
        layers, sprites = load_stage_sprites_and_layers(cfg)
        all_sprites.update(sprites)
        anatomies.append(build_stage_anatomy(cfg, layers))

    out_name = "policeman_3stages_v02"
    aw, ah = pack_atlas(all_sprites, out_name=out_name)
    skel = build_skeleton(anatomies, patch_im)

    all_rigs = [an["rig"] for an in anatomies]
    # Solo stage run animations
    for an in anatomies:
        anim = {"bones": {}, "slots": {}}
        hide_other_rigs(anim, all_rigs, {an["rig"]}, skel)
        build_stage_run_tracks(anim, skel, an, recenter_to_zero=True)
        skel["animations"][an["cfg"]["anim"]] = anim

    # Combined 3-stage side-by-side lineup animation (synced to T=0.60s)
    lineup = {"bones": {}, "slots": {}}
    for an in anatomies:
        an_copy = dict(an, cfg=dict(an["cfg"], T=0.60))
        build_stage_run_tracks(lineup, skel, an_copy, recenter_to_zero=False)
    skel["animations"]["lineup_all_3"] = lineup

    # Static key poses (6 poses: 3 stages x 2 phases)
    for an in anatomies:
        skel["animations"][f"{an['cfg']['pose_prefix']}_p1"] = build_pose_anim(skel, an, 1)
        skel["animations"][f"{an['cfg']['pose_prefix']}_p2"] = build_pose_anim(skel, an, 2)

    json_path = EXPORT_DIR / f"{out_name}.json"
    json_path.write_text(json.dumps(skel, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK Built {json_path.name} ({json_path.stat().st_size / 1e3:.1f} KB)")
    print(f"   Atlas: {aw}x{ah} ({len(all_sprites)} sprites)")
    print(f"   Bones: {len(skel['bones'])}, Slots: {len(skel['slots'])}")
    print(f"   Animations ({len(skel['animations'])}): {', '.join(skel['animations'].keys())}")


if __name__ == "__main__":
    main()
