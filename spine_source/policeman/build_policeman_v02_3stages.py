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
import copy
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
OVERRIDES_JSON = POL_DIR / "rig_overrides.json"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(KEP_SCRIPTS))
import build_kep_anatomical as bka  # noqa: E402
import kep_animations as ka        # noqa: E402

TEX_SCALE = 0.715  # Matches policeman height (~950-965 px) & head size cleanly to Kep run/stand (950-969 px)
BASE_RUN_T = 0.84  # Unified base run cycle matching Kep (`run` / `run_fast` = 0.84s); game controls tempo via timeScale
KEP_GROUND_Y = -8.7  # Exact lowest foot vertex Y of Kep `run_fast` / `chase_kep_vs_fat_hat` in Spine world space

STAGES = [
    {
        "slug": "stage1_fat",
        "rig": "pol_fat",
        "anim": "police_1_fat",
        "pose_prefix": "pose_1_fat",
        "T": BASE_RUN_T,
        "bounce": 39.0,
        "lean": -4.0,
        "leg_amp": 28.0,
        "knee_amp": 32.0,
        "arm_sh_amp": 7.5,
        "arm_el_amp": 13.0,
        "setup_x": -520.0,
        "has_medal": False,
        "height_scale": 1.0,
    },
    {
        "slug": "stage2_fit",
        "rig": "pol_fit",
        "anim": "police_2_fit",
        "pose_prefix": "pose_2_fit",
        "T": BASE_RUN_T,
        "bounce": 39.0,
        "lean": -4.0,
        "leg_amp": 28.0,
        "knee_amp": 32.0,
        "arm_sh_amp": 7.5,
        "arm_el_amp": 13.0,
        "setup_x": 0.0,
        "has_medal": False,
        "height_scale": 1.073,
    },
    {
        "slug": "stage3_marathon",
        "rig": "pol_marathon",
        "anim": "police_3_marathon",
        "pose_prefix": "pose_3_marathon",
        "T": BASE_RUN_T,
        "bounce": 39.0,
        "lean": -4.0,
        "leg_amp": 28.0,
        "knee_amp": 32.0,
        "arm_sh_amp": 7.5,
        "arm_el_amp": 13.0,
        "setup_x": 520.0,
        "has_medal": True,
        "height_scale": 1.030,
    },
]

# Slot draw order (bottom -> top)
# arm_far_hat_back sits behind torso/head/hat; arm_far_hat_front (fingers) sits ABOVE hat!
# Near arm + patch + epaulette sit ABOVE head & hat so the forward-pumping arm passes in front of the face!
BASE_SLOTS = [
    ("p1_arm_far", "p1_arm_far", "arm_far"),
    ("arm_far_hat_back", "arm_far_hat_back", "arm_far_hat_back"),
    ("p1_leg_far", "p1_leg_far", "leg_far"),
    ("p2_leg_far", "p2_leg_far", "leg_far"),
    ("pelvis", "pelvis", "pelvis"),
    ("p1_leg_near", "p1_leg_near", "leg_near"),
    ("p2_leg_near", "p2_leg_near", "leg_near"),
    ("torso", "torso", "torso"),
    ("neck", "neck", "neck"),
    ("pocket_chest", "pocket_chest", "pocket_chest"),
    ("pocket_lower", "pocket_lower", "pocket_lower"),
    ("belt", "belt", "belt_holster_radio"),
    ("radio", "radio", "radio"),
    ("buckle", "buckle", "buckle"),
    ("medal", "medal", "medal"),
    ("head", "head", "head"),
    ("face", "face", "face"),
    ("hat", "hat", "hat"),
    ("arm_far_hat_front", "arm_far_hat_front", "arm_far_hat_front"),
    ("p1_arm_near", "p1_arm_near", "arm_near"),
    ("p2_arm_near", "p2_arm_near", "arm_near"),
    ("patch", "patch", "patch"),
    ("epaulette", "epaulette", "epaulette"),
]


def _extract_epaulette(torso_im):
    """Extract the near-shoulder epaulette (convex hull of gold stripes/button + red piping + black border)."""
    import cv2

    arr = np.array(torso_im)
    h, w = arr.shape[:2]
    a = arr[:, :, 3]
    hsv = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2HSV)
    H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    roi = np.zeros((h, w), dtype=bool)
    roi[:int(h * 0.28), :int(w * 0.50)] = True

    gold = roi & (a > 128) & (H >= 14) & (H <= 36) & (S >= 100) & (V >= 120)
    red = roi & (a > 128) & ((H <= 12) | (H >= 165)) & (S >= 90) & (V >= 70)
    seed = (gold | red)
    ys_s, xs_s = np.where(seed)
    pts = np.column_stack([xs_s, ys_s]).astype(np.int32)
    hull = cv2.convexHull(pts)
    hull_mask = np.zeros((h, w), dtype=np.uint8)
    cv2.fillConvexPoly(hull_mask, hull, 1)

    k_out = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (23, 23))
    ep_full = (cv2.dilate(hull_mask, k_out) > 0) & (a > 20) & roi

    ys, xs = np.where(ep_full)
    pad = 2
    x0, x1 = max(0, int(xs.min()) - pad), min(w, int(xs.max()) + pad + 1)
    y0, y1 = max(0, int(ys.min()) - pad), min(h, int(ys.max()) + pad + 1)
    crop = arr[y0:y1, x0:x1].copy()
    cm = ep_full[y0:y1, x0:x1]
    soft_a = cv2.GaussianBlur((cm.astype(np.float32) * 255.0), (3, 3), 0.7)
    crop[:, :, 3] = np.minimum(crop[:, :, 3], np.clip(soft_a, 0, 255).astype(np.uint8))
    return Image.fromarray(crop, "RGBA"), (x0, y0, x1 - x0, y1 - y0)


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


def _clean_far_arm_patch(im_rgba):
    """Remove the partial yellow/gold sleeve patch remnant on the upper-left edge of arm_far."""
    import cv2

    arr = np.array(im_rgba).copy()
    h, w = arr.shape[:2]
    a = arr[:, :, 3]
    hsv = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2HSV)
    H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    # Restrict search strictly to the upper-left sleeve area (away from the peach fist on the right)
    roi = np.zeros((h, w), dtype=bool)
    roi[:int(h * 0.60), :int(w * 0.45)] = True
    gold = roi & (a > 128) & (H >= 12) & (H <= 40) & (S >= 60) & (V >= 80)
    if not gold.any():
        return im_rgba

    ys, xs = np.where(gold)
    pts = np.column_stack([xs, ys]).astype(np.int32)
    hull = cv2.convexHull(pts)
    hull_mask = np.zeros((h, w), dtype=np.uint8)
    cv2.fillConvexPoly(hull_mask, hull, 1)

    # Dilate enough to cover the dark inner outline around the yellow patch edge
    k_dil = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    patch_mask = (cv2.dilate(hull_mask, k_dil) > 0) & (a > 20) & roi

    sil = (a > 20).astype(np.uint8)
    dist = cv2.distanceTransform(sil, cv2.DIST_L2, 5)

    # Sample local navy sleeve color from clean sleeve pixels just below/around the patch
    k_ring = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (33, 33))
    ring = (cv2.dilate(patch_mask.astype(np.uint8), k_ring) > 0) & (~patch_mask) & (dist >= 10.0) & roi
    navy_ring = ring & (V >= 35) & (V <= 115) & (H >= 95) & (H <= 140)
    if navy_ring.sum() < 20:
        navy_ring = ring & (V >= 30)
    fill_rgb = np.median(arr[navy_ring, :3], axis=0) if navy_ring.any() else np.array([33.0, 38.0, 68.0])

    # Protect the outer black sleeve outline (dist >= 8.5 px)
    erase = (patch_mask & (dist >= 8.5)).astype(np.float32)
    feather = cv2.GaussianBlur(erase, (7, 7), 1.8)
    feather = np.clip(feather * 1.2, 0.0, 1.0)
    core = cv2.erode(erase, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    blend = np.maximum(feather, core)
    # Also suppress any remaining warm/yellow pixels slightly closer to the outline (dist >= 6.5)
    warm_rem = (patch_mask & (dist >= 6.5) & (H >= 10) & (H <= 45) & (S >= 45)).astype(np.float32)
    blend = np.maximum(blend, cv2.GaussianBlur(warm_rem, (5, 5), 1.2))
    blend = np.clip(blend, 0.0, 1.0)

    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] * (1.0 - blend) + fill_rgb[c] * blend, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def _round_neck_capsule(im_rgba):
    """Fill any notches/cutouts on the neck sprite into a smooth rounded capsule (like Kep's neck)
    so when the head tilts/bounces, no missing bite or sharp spur ever peeks out."""
    import cv2

    arr = np.array(im_rgba.convert("RGBA")).copy()
    h, w = arr.shape[:2]
    a = arr[:, :, 3]
    sil = (a > 40).astype(np.uint8)
    ys, xs = np.where(sil > 0)
    if len(xs) < 20:
        return im_rgba

    # Sample main shaded neck skin color from interior (excluding dark black outline)
    hsv = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2HSV)
    skin_px = (a > 200) & (hsv[:, :, 2] >= 90) & (hsv[:, :, 1] >= 45)
    fill_rgb = np.median(arr[skin_px, :3], axis=0) if skin_px.any() else np.array([186.0, 120.0, 86.0])

    # Convex hull closes the left-side bite/notch and bridges spurs into a clean round silhouette
    pts = np.column_stack([xs, ys]).astype(np.int32)
    hull = cv2.convexHull(pts)
    hull_mask = np.zeros((h, w), dtype=np.uint8)
    cv2.fillConvexPoly(hull_mask, hull, 255)
    # Slightly round off any sharp convex corners via morphological open + blur
    k_round = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    smooth_m = cv2.morphologyEx(hull_mask, cv2.MORPH_OPEN, k_round)
    # Keep all original solid pixels inside the smooth capsule too
    capsule = np.maximum(smooth_m, (a > 128).astype(np.uint8) * 255)
    # Close tiny gaps and smooth alpha edge
    capsule = cv2.morphologyEx(capsule, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))

    # Paint newly added pixels (capsule minus original opaque area) with seamless neck skin tone
    added = (capsule > 128) & (a < 220)
    # Also clean any stray black outline speck inside the upper-left notch area (y < 0.65*h, x < 0.35*w)
    notch_speck = (a > 40) & (hsv[:, :, 2] < 55) & (np.arange(h)[:, None] < int(h * 0.60)) & (np.arange(w)[None, :] < int(w * 0.32))
    paint = added | notch_speck
    if paint.any():
        paint_blur = cv2.GaussianBlur(paint.astype(np.float32), (5, 5), 1.2)
        for c in range(3):
            arr[:, :, c] = np.clip(arr[:, :, c] * (1.0 - paint_blur) + fill_rgb[c] * paint_blur, 0, 255).astype(np.uint8)
    soft_a = cv2.GaussianBlur(capsule.astype(np.float32), (3, 3), 0.7)
    arr[:, :, 3] = np.maximum(arr[:, :, 3], np.clip(soft_a, 0, 255).astype(np.uint8))
    return Image.fromarray(arr, "RGBA")


def _extract_and_clean_fat_sweat(im_rgba):
    """Extract 3 crisp comic sweat drop sprites from `stage1_fat/head` and erase all 8 static drops cleanly.
    Returns (cleaned_head_im, {"pol_sweat_big": im, "pol_sweat_small": im, "pol_sweat_fly": im}).
    """
    import cv2

    arr = np.array(im_rgba.convert("RGBA"))
    H, W = arr.shape[:2]
    r = arr[:, :, 0].astype(int)
    g = arr[:, :, 1].astype(int)
    b = arr[:, :, 2].astype(int)
    a = arr[:, :, 3]

    blue = (b > r + 18) & (b > 140) & (g > r + 8) & (a > 100)
    bright = (r > 200) & (g > 205) & (b > 210) & (a > 120)
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    k7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    k9 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    k11 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    k13 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))

    sweat_core = blue | (bright & (cv2.dilate(blue.astype(np.uint8), k5) > 0))
    sweat_core = cv2.morphologyEx(sweat_core.astype(np.uint8), cv2.MORPH_CLOSE, k3) > 0
    n, labels, stats, centroids = cv2.connectedComponentsWithStats(sweat_core.astype(np.uint8))

    lum = 0.299 * r + 0.587 * g + 0.114 * b
    is_skin = (r > b + 28) & (lum > 90) & (a > 120)
    is_hair_brow = (r > b + 15) & (lum > 42) & (a > 140)

    def _extract_drop(comp_id):
        m = (labels == comp_id).astype(np.uint8)
        dil = cv2.dilate(m, k7)
        drop_mask = (m > 0) | ((dil > 0) & (a > 20) & (~is_skin) & (lum < 130))
        _, l2 = cv2.connectedComponents(drop_mask.astype(np.uint8))
        core_lbl = np.unique(l2[m > 0])
        core_lbl = core_lbl[core_lbl > 0]
        final_m = np.isin(l2, core_lbl)
        ys, xs = np.where(final_m)
        pad = 2
        y0, y1 = max(0, ys.min() - pad), min(H, ys.max() + pad + 1)
        x0, x1 = max(0, xs.min() - pad), min(W, xs.max() + pad + 1)
        crop = arr[y0:y1, x0:x1].copy()
        cm = final_m[y0:y1, x0:x1]
        crop[~cm, 3] = 0
        return Image.fromarray(crop, "RGBA")

    comps = [(i, stats[i], centroids[i]) for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= 20]
    drops = {}
    for i, st, c in comps:
        if c[0] < 100 and 200 < c[1] < 260:
            drops["pol_sweat_big"] = _extract_drop(i)
        elif 100 < c[0] < 140 and c[1] < 110:
            drops["pol_sweat_small"] = _extract_drop(i)
        elif c[0] > 290 and 95 < c[1] < 130:
            drops["pol_sweat_fly"] = _extract_drop(i)

    clean = arr.copy()
    bg_dil = cv2.dilate((a < 25).astype(np.uint8), k11) > 0
    head_body = is_skin | is_hair_brow | ((lum > 180) & (~sweat_core) & (a > 200))
    near_head = cv2.dilate(head_body.astype(np.uint8), k7) > 0

    inpaint_mask = np.zeros((H, W), dtype=np.uint8)
    erase_mask = np.zeros((H, W), dtype=np.uint8)
    for i, st, c in comps:
        m = (labels == i).astype(np.uint8)
        if (m & bg_dil).any():
            drop_ext = cv2.dilate(m, k13) > 0
            erase_mask[drop_ext & (~near_head) & (~is_skin)] = 255
            inpaint_mask[cv2.dilate(((m > 0) & near_head).astype(np.uint8), k5) > 0] = 255
        else:
            inpaint_mask[cv2.dilate(m, k9) > 0] = 255

    clean[erase_mask > 0] = 0
    alpha_bin = (clean[:, :, 3] > 20).astype(np.uint8)
    na, la, sa, _ = cv2.connectedComponentsWithStats(alpha_bin)
    if na > 2:
        main_lbl = 1 + int(np.argmax(sa[1:, cv2.CC_STAT_AREA]))
        clean[la != main_lbl] = 0

    inp_valid = (inpaint_mask > 0) & (clean[:, :, 3] > 0)
    if inp_valid.any():
        bgr = clean[:, :, [2, 1, 0]]
        bgr_inp = cv2.inpaint(bgr, inp_valid.astype(np.uint8) * 255, 6, cv2.INPAINT_TELEA)
        clean[:, :, [2, 1, 0]] = bgr_inp

    return Image.fromarray(clean, "RGBA"), drops


# Shared watermelon rind pile matching Cocos `assets/Sprites/WatermelonObstacle.png`
# (upright curved green shells DOWN, red/cream bite marks UP, clustered tightly on the ground!)
# Drawn back -> front: rind2 (back-center), rind3 (top-right), rind4 (right), rind1 (front-left)
WM_CLUSTER_SPECS = [
    # (idx, sprite_name, rest_x, rest_y_world, rest_rot_deg, scale)
    (2, "pol_wm_rind_1",  -20.0, KEP_GROUND_Y + 66.0, -10.0, 0.88),  # big back-center rind
    (3, "pol_wm_rind_3",   56.0, KEP_GROUND_Y + 114.0, -7.0, 0.92),  # small top-center-right rind
    (4, "pol_wm_rind_2",  136.0, KEP_GROUND_Y + 42.0,  11.0, 0.96),  # small far-right rind
    (1, "pol_wm_rind_1",  -92.0, KEP_GROUND_Y + 40.0,  -2.0, 0.92),  # big front-left rind
]


def build_shared_watermelon_sprites():
    """Load Kep's eaten watermelon rind sprites (`wm_rind_1..3`) for unified slip visuals."""
    named_dir = PROJECT_ROOT / "Кеп" / "parts" / "named"
    sprites, sizes = {}, {}
    for idx in (1, 2, 3):
        fp = named_dir / f"wm_rind_{idx}.png"
        if fp.exists():
            im = Image.open(fp).convert("RGBA")
            key = f"pol_wm_rind_{idx}"
            sprites[key] = im
            sizes[key] = (im.width, im.height)
    return sprites, sizes


# Animated sweat drops spec for stage1_fat (`pol_fat`):
# (name, parent_type, sprite, fx_head, fy_head, mode, phase_offset, active_end)
# - Face drips/falls occupy 3 strictly disjoint zones (upper-left temple, lower-left chin, far-right cheek)
#   with staggered relay phases & shorter active windows so they NEVER meet or glide in unison!
# - Flying splashes pop out sequentially in wide parabolic outward arcs.
FAT_SWEAT_SPECS = [
    ("sweat_drip1", "head", "pol_sweat_small", 0.31, 0.66, "drip_forehead", 0.00, 0.56),
    ("sweat_drip2", "head", "pol_sweat_big",   0.16, 0.28, "drip_cheek",    0.52, 0.54),
    ("sweat_fall",  "head", "pol_sweat_small", 0.82, 0.44, "fall_mustache", 0.24, 0.48),
    ("sweat_fly1",  "rig",  "pol_sweat_fly",   0.02, 0.54, "fly_back_up",   0.05, 0.56),
    ("sweat_fly2",  "rig",  "pol_sweat_fly",  -0.02, 0.34, "fly_back_down", 0.44, 0.58),
    ("sweat_fly3",  "rig",  "pol_sweat_fly",   0.96, 0.44, "fly_right",     0.72, 0.52),
]


def build_shared_patch_sprite():
    """Extract ONE clean upright police sleeve patch texture shared by all 3 policeman stages."""
    import cv2

    # Prefer the user-provided clean chevron patch if present
    chevron_path = PARTS_DIR / "shared" / "pol_patch_chevron.png"
    if chevron_path.exists():
        p_im = Image.open(chevron_path).convert("RGBA")
        bb = p_im.getbbox()
        if bb:
            p_im = p_im.crop(bb)
        # Target crisp Spine width ~64 px (height ~82 px) matching original sleeve patch proportions
        target_w = 64
        target_h = max(4, int(round(p_im.height * (target_w / max(1, p_im.width)))))
        return p_im.resize((target_w, target_h), Image.Resampling.LANCZOS)

    # Fallback: modular v15 HD patch
    v15_patch = PARTS_DIR / "stage2_fit" / "phase_2_from_psd" / "patch_v1.png"
    meta_p = PARTS_DIR / "stage1_fat" / "psd_layout.json"
    is_v15 = meta_p.exists() and json.loads(meta_p.read_text(encoding="utf-8")).get("modular_v15", False)
    if is_v15 and v15_patch.exists():
        p_im = Image.open(v15_patch).convert("RGBA")
        bb = p_im.getbbox()
        if bb:
            p_im = p_im.crop(bb)
        sc = TEX_SCALE / 1.102
        nw = max(4, int(round(p_im.width * sc)))
        nh = max(4, int(round(p_im.height * sc)))
        return p_im.resize((nw, nh), Image.Resampling.LANCZOS)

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


def _extract_torso_pocket_mask(arr, x0_f, y0_f, x1_f, y1_f):
    """Find filled silhouette mask of a pocket outline inside normalized ROI on navy torso."""
    import cv2

    h, w = arr.shape[:2]
    rx0, rx1 = int(w * x0_f), int(w * x1_f)
    ry0, ry1 = int(h * y0_f), int(h * y1_f)
    sub = arr[ry0:ry1, rx0:rx1]
    a = sub[:, :, 3]
    gray = cv2.cvtColor(sub[:, :, :3], cv2.COLOR_RGB2GRAY)
    dark = (a > 128) & (gray < 28)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    closed = cv2.morphologyEx(dark.astype(np.uint8), cv2.MORPH_CLOSE, k)
    n_lbl, lbls, stats, _ = cv2.connectedComponentsWithStats(closed)
    full_mask = np.zeros((h, w), dtype=bool)
    if n_lbl <= 1:
        return full_mask
    best_l = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    comp = (lbls == best_l).astype(np.uint8)
    cnts, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    filled = np.zeros_like(comp)
    cv2.drawContours(filled, cnts, -1, 1, thickness=cv2.FILLED)
    filled = cv2.dilate(filled, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0
    full_mask[ry0:ry1, rx0:rx1] = filled
    return full_mask


def _erase_torso_mask(im_rgba, mask_bool):
    """Seamlessly erase a pocket/mark from navy torso using local surrounding navy cloth color."""
    import cv2

    if not mask_bool.any():
        return im_rgba
    arr = np.array(im_rgba).copy()
    a = arr[:, :, 3]
    sil = (a > 20).astype(np.uint8)
    dist = cv2.distanceTransform(sil, cv2.DIST_L2, 5)
    k_ring = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))
    ring = (cv2.dilate(mask_bool.astype(np.uint8), k_ring) > 0) & (~mask_bool) & (dist >= 10.0)
    hsv = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2HSV)
    navy_ring = ring & (hsv[:, :, 2] >= 42) & (hsv[:, :, 2] <= 115) & (hsv[:, :, 0] >= 95) & (hsv[:, :, 0] <= 140)
    if navy_ring.sum() < 20:
        navy_ring = ring & (hsv[:, :, 2] >= 35)
    fill_rgb = np.median(arr[navy_ring, :3], axis=0) if navy_ring.any() else np.array([34.0, 41.0, 74.0])

    erase = (cv2.dilate(mask_bool.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0) & (dist >= 8.0)
    feather = cv2.GaussianBlur(erase.astype(np.float32), (7, 7), 1.8)
    core = cv2.erode(erase.astype(np.float32), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    blend = np.clip(np.maximum(feather * 1.2, core), 0.0, 1.0)
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] * (1.0 - blend) + fill_rgb[c] * blend, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def _clean_torso_pockets(im_rgba, is_fat):
    """Remove baked-in chest & lower pockets from torso so shared movable pocket slots sit cleanly on top."""
    arr = np.array(im_rgba)
    if is_fat:
        m_chest = _extract_torso_pocket_mask(arr, 0.45, 0.38, 0.705, 0.67)
        m_lower = _extract_torso_pocket_mask(arr, 0.36, 0.62, 0.58, 0.85)
    else:
        m_chest = _extract_torso_pocket_mask(arr, 0.34, 0.36, 0.68, 0.56)
        m_lower = _extract_torso_pocket_mask(arr, 0.25, 0.56, 0.50, 0.76)
    out = _erase_torso_mask(im_rgba, m_chest | m_lower)
    return out


def _clean_belt_radio_and_buckle(im_rgba, slug):
    """Clean old radio/pouch and old buckle from stage2_fit / stage3_marathon belts so the shared
    stage1_fat radio and constant-size gold buckle mount cleanly on top with zero protruding edges."""
    import cv2

    if slug == "stage1_fat":
        return im_rgba
    arr = np.array(im_rgba).copy()
    bh, bw = arr.shape[:2]
    a = arr[:, :, 3]
    hsv = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2HSV)
    H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    # Sample brown leather strap color
    brown = (a > 128) & (H >= 4) & (H <= 20) & (S >= 75) & (V >= 45) & (V <= 155)
    strap_rgb = np.median(arr[brown, :3], axis=0) if brown.any() else np.array([105.0, 56.0, 38.0])

    # Erase old pouch/antenna sticking out above/below the strap in radio zone
    if slug == "stage2_fit":
        rx0, rx1 = int(bw * 0.41), int(bw * 0.65)
        strap_y0, strap_y1 = int(bh * 0.37), int(bh * 0.60)
        bk_x0 = int(bw * 0.72)
    else:  # stage3_marathon
        rx0, rx1 = int(bw * 0.45), int(bw * 0.71)
        strap_y0, strap_y1 = int(bh * 0.34), int(bh * 0.57)
        bk_x0 = int(bw * 0.77)

    # Clear antenna & lower pouch outside the strap band in [rx0..rx1]
    arr[:strap_y0, rx0:rx1, 3] = 0
    arr[strap_y1:, rx0:rx1, 3] = 0
    # Fill strap band inside [rx0..rx1] with clean brown strap + dark top/bottom borders
    arr[strap_y0:strap_y1, rx0:rx1, :3] = strap_rgb.astype(np.uint8)
    arr[strap_y0:strap_y1, rx0:rx1, 3] = 255
    arr[strap_y0:strap_y0 + 7, rx0:rx1, :3] = 12
    arr[strap_y1 - 7:strap_y1, rx0:rx1, :3] = 12

    # Trim protruding old buckle edges on right side so constant-size pol_buckle covers cleanly
    gold_old = (a > 20) & (H >= 13) & (H <= 36) & (S >= 75) & (V >= 95)
    gold_old[:, :bk_x0] = False
    if gold_old.any():
        k_bk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
        bk_erase = cv2.dilate(gold_old.astype(np.uint8), k_bk) > 0
        # Above/below strap -> transparent; inside strap -> brown leather
        outside_strap = np.ones((bh, bw), dtype=bool)
        outside_strap[strap_y0:strap_y1 + 10, :] = False
        arr[bk_erase & outside_strap, 3] = 0
        arr[bk_erase & (~outside_strap), :3] = strap_rgb.astype(np.uint8)

    return Image.fromarray(arr, "RGBA")


def build_shared_uniform_props():
    """Extract 4 shared uniform sprites from stage1_fat at constant TEX_SCALE (same design & size across all 3 stages!):
    - pol_pocket_chest: full chest pocket with flap & button
    - pol_pocket_lower: diagonal lower welt pocket
    - pol_radio: fat-stage walkie-talkie with screen, speaker grilles & antenna
    - pol_buckle: constant-size gold belt buckle
    Returns (sprites_dict, fat_centers_dict) where fat_centers are pixel centers in stage1_fat torso/belt coords.
    """
    import cv2

    meta_p = PARTS_DIR / "stage1_fat" / "psd_layout.json"
    is_v15 = meta_p.exists() and json.loads(meta_p.read_text(encoding="utf-8")).get("modular_v15", False)
    shared_dir = PARTS_DIR / "shared"
    if is_v15 and all((shared_dir / f"{k}.png").exists() for k in ("pol_pocket_chest", "pol_pocket_lower", "pol_radio", "pol_buckle")):
        props = {}
        for k in ("pol_pocket_chest", "pol_pocket_lower", "pol_radio", "pol_buckle"):
            im = Image.open(shared_dir / f"{k}.png").convert("RGBA")
            nw = max(4, int(round(im.width * TEX_SCALE)))
            nh = max(4, int(round(im.height * TEX_SCALE)))
            props[k] = im.resize((nw, nh), Image.Resampling.LANCZOS)
        # In v15, each stage already has exact prop layer coordinates in psd_layout.json
        return props, {"v15_direct": True}

    s1 = PARTS_DIR / "stage1_fat" / "phase_1_from_psd"
    fat_t = np.array(Image.open(s1 / "torso.png").convert("RGBA"))
    fat_b = np.array(Image.open(s1 / "belt_holster_radio.png").convert("RGBA"))
    bh, bw = fat_b.shape[:2]

    def crop_masked(arr, mask, pad=3):
        ys, xs = np.where(mask)
        h, w = arr.shape[:2]
        x0, x1 = max(0, int(xs.min()) - pad), min(w, int(xs.max()) + pad + 1)
        y0, y1 = max(0, int(ys.min()) - pad), min(h, int(ys.max()) + pad + 1)
        crop = arr[y0:y1, x0:x1].copy()
        m = cv2.GaussianBlur(mask[y0:y1, x0:x1].astype(np.float32) * 255.0, (3, 3), 0.7)
        crop[:, :, 3] = np.minimum(crop[:, :, 3], np.clip(m, 0, 255).astype(np.uint8))
        im = Image.fromarray(crop, "RGBA")
        nw = max(4, int(round(im.width * TEX_SCALE)))
        nh = max(4, int(round(im.height * TEX_SCALE)))
        return im.resize((nw, nh), Image.Resampling.LANCZOS), ((x0 + x1) * 0.5, (y0 + y1) * 0.5)

    # 1. Chest pocket (tight right edge 0.702 avoids jacket crease lines)
    m_chest = _extract_torso_pocket_mask(fat_t, 0.45, 0.38, 0.702, 0.67)
    im_chest, c_chest = crop_masked(fat_t, m_chest, pad=3)

    # 2. Lower diagonal pocket
    m_lower = _extract_torso_pocket_mask(fat_t, 0.36, 0.62, 0.58, 0.85)
    im_lower, c_lower = crop_masked(fat_t, m_lower, pad=3)

    # 3. Radio (cleanly separated from brown belt & black strap border whiskers)
    hsv_b = cv2.cvtColor(fat_b[:, :, :3], cv2.COLOR_RGB2HSV)
    Hb, Sb, Vb = hsv_b[:, :, 0], hsv_b[:, :, 1], hsv_b[:, :, 2]
    ab = fat_b[:, :, 3]
    r_roi = np.zeros((bh, bw), dtype=bool)
    r_roi[:, int(bw * 0.42):int(bw * 0.63)] = True
    radio_core = r_roi & (ab > 128) & (Sb < 55) & (Vb < 165)
    # Open slightly to strip thin horizontal belt-outline whiskers, then close to keep antenna attached
    radio_clean = cv2.morphologyEx(radio_core.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    radio_clean = cv2.morphologyEx(radio_clean, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    n_lbl, lbls, stats, _ = cv2.connectedComponentsWithStats(radio_clean)
    best_l = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    r_comp = (lbls == best_l).astype(np.uint8)
    cnts, _ = cv2.findContours(r_comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    r_fill = np.zeros((bh, bw), dtype=np.uint8)
    cv2.drawContours(r_fill, cnts, -1, 1, thickness=cv2.FILLED)
    is_brown = (Hb >= 4) & (Hb <= 22) & (Sb >= 65) & (Vb >= 42)
    m_radio = (cv2.dilate(r_fill, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0) & (ab > 20) & (~is_brown)
    im_radio, c_radio = crop_masked(fat_b, m_radio, pad=2)

    # 4. Gold belt buckle (constant size across all 3 stages!)
    bk_roi = np.zeros((bh, bw), dtype=bool)
    bk_roi[:, int(bw * 0.72):int(bw * 0.96)] = True
    gold_bk = bk_roi & (ab > 128) & (Hb >= 14) & (Hb <= 34) & (Sb >= 85) & (Vb >= 110)
    ys_g, xs_g = np.where(gold_bk)
    hull_g = cv2.convexHull(np.column_stack([xs_g, ys_g]).astype(np.int32))
    bk_hull = np.zeros((bh, bw), dtype=np.uint8)
    cv2.fillConvexPoly(bk_hull, hull_g, 1)
    bk_outer = (cv2.dilate(bk_hull, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))) > 0) & (bk_hull == 0)
    m_buckle = ((bk_hull > 0) | (bk_outer & (Vb < 45))) & (ab > 20) & bk_roi
    im_buckle, c_buckle = crop_masked(fat_b, m_buckle, pad=2)

    props = {
        "pol_pocket_chest": im_chest,
        "pol_pocket_lower": im_lower,
        "pol_radio": im_radio,
        "pol_buckle": im_buckle,
    }
    fat_centers = {
        "pocket_chest": c_chest,
        "pocket_lower": c_lower,
        "radio": c_radio,
        "buckle": c_buckle,
    }
    return props, fat_centers


def load_stage_sprites_and_layers(cfg, shared_props=None, fat_prop_centers=None):
    """Load scaled sprites from parts/<slug>/psd_layout.json and align phase_2 to phase_1 torso."""
    slug = cfg["slug"]
    rig = cfg["rig"]
    sdir = PARTS_DIR / slug
    meta = json.loads((sdir / "psd_layout.json").read_text(encoding="utf-8"))
    p1 = meta["phases"]["phase_1"]["layers"]
    p2 = meta["phases"]["phase_2"]["layers"]

    # Align phase_2 to phase_1:
    # In v16_baked PSD, phase_1 origin is x=620 and phase_2 origin is x=1660 (exact canvas shift -1040, 0),
    # so use exact canvas offset instead of unedited duplicate phase_2 torso!
    t1_xy, t1_sz = p1["torso"]["xy"], p1["torso"]["size"]
    if meta.get("v16_baked", False):
        p1_bb = meta["phases"]["phase_1"]["bbox"]
        p2_bb = meta["phases"]["phase_2"]["bbox"]
        dx2 = (p2_bb[0] - 1040.0) - p1_bb[0]
        dy2 = p2_bb[1] - p1_bb[1]
    else:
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
    if "neck" in p1:
        wanted.append(("neck", p1, "neck", 0.0, 0.0))

    is_v15 = bool(meta.get("modular_v15", False))
    is_v16 = bool(meta.get("v16_baked", False))
    # Unified scale across all 3 stages so stature and head level match identically
    sc = TEX_SCALE if (is_v15 or is_v16) else TEX_SCALE * cfg.get("height_scale", 1.0)
    layers = {}
    sprites = {}
    for key, src_map, src_name, ox, oy in wanted:
        info = src_map[src_name]
        sweat_sizes = None
        # Stage 2 (fit / худой коп): in v15 and earlier, use the clean wider torso from stage3_marathon;
        # in v16_baked, stage2_fit already has its own baked wide torso in PSD.
        if slug == "stage2_fit" and key == "torso" and not is_v16:
            m_dir = PARTS_DIR / "stage3_marathon"
            m_meta = json.loads((m_dir / "psd_layout.json").read_text(encoding="utf-8"))
            m_info = m_meta["phases"]["phase_1"]["layers"]["torso"]
            im = Image.open(m_dir / m_info["file"]).convert("RGBA")
            if not is_v15:
                im = _clean_torso_pockets(im, is_fat=False)
            x_px = info["xy"][0] + info["size"][0] - m_info["size"][0] + ox
            y_px = info["xy"][1] + oy
            src_w, src_h = m_info["size"]
        elif slug == "stage3_marathon" and key == "neck" and is_v16:
            # Share the exact masked neck from stage2_fit aligned identically to torso
            f_dir = PARTS_DIR / "stage2_fit"
            f_meta = json.loads((f_dir / "psd_layout.json").read_text(encoding="utf-8"))
            f_p1 = f_meta["phases"]["phase_1"]["layers"]
            f_neck = f_p1["neck"]
            f_torso = f_p1["torso"]
            im = Image.open(f_dir / f_neck["file"]).convert("RGBA")
            x_px = p1["torso"]["xy"][0] + (f_neck["xy"][0] - f_torso["xy"][0]) + ox
            y_px = p1["torso"]["xy"][1] + (f_neck["xy"][1] - f_torso["xy"][1]) + oy
            src_w, src_h = f_neck["size"]
        else:
            im = Image.open(sdir / info["file"]).convert("RGBA")
            orig_patch_xy = None
            if not (is_v15 or is_v16):
                if key == "torso":
                    im = _clean_torso_pockets(im, is_fat=(slug == "stage1_fat"))
                elif key == "belt":
                    im = _clean_belt_radio_and_buckle(im, slug)
                elif key in ("p1_arm_near", "p2_arm_near"):
                    pm = _find_patch_mask(im)
                    if pm.any():
                        pys, pxs = np.where(pm)
                        orig_patch_xy = (float(pxs.mean()), float(pys.mean()))
                    im = _clean_sleeve_patch(im)
                elif key == "p1_arm_far":
                    im = _clean_far_arm_patch(im)
            else:
                if key in ("p1_arm_near", "p2_arm_near") and "patch_v1" in src_map:
                    pi = src_map["patch_v1"]
                    # Center of patch_v1 relative to arm_near's top-left
                    orig_patch_xy = (
                        (pi["xy"][0] + pi["size"][0] * 0.5) - info["xy"][0],
                        (pi["xy"][1] + pi["size"][1] * 0.5) - info["xy"][1],
                    )
                elif key == "p1_arm_far" and not is_v16:
                    im = _clean_far_arm_patch(im)
                elif key == "neck" and not is_v16:
                    im = _round_neck_capsule(im)
            sweat_sizes = None
            if slug == "stage1_fat" and key == "head":
                im, raw_sweat = _extract_and_clean_fat_sweat(im)
                for k in ("pol_sweat_big", "pol_sweat_small", "pol_sweat_fly"):
                    if k not in raw_sweat and (PARTS_DIR / "shared" / f"{k}.png").exists():
                        raw_sweat[k] = Image.open(PARTS_DIR / "shared" / f"{k}.png").convert("RGBA")
                sweat_sizes = {}
                sweat_sc = sc * 2.0  # 2x larger comic sweat drops for clear readability in gameplay
                for s_name, s_im in raw_sweat.items():
                    sw = max(10, int(round(s_im.width * sweat_sc)))
                    sh = max(10, int(round(s_im.height * sweat_sc)))
                    sprites[s_name] = s_im.resize((sw, sh), Image.Resampling.LANCZOS)
                    sweat_sizes[s_name] = (sw, sh)
            x_px = info["xy"][0] + ox
            y_px = info["xy"][1] + oy
            src_w, src_h = info["size"]
            # Modular head_blank + separate face layer (if extracted from PSD)
            if key == "head":
                fl_path = (sdir / info["file"]).parent / "face_layout.json"
                if fl_path.exists():
                    fmeta = json.loads(fl_path.read_text(encoding="utf-8"))
                    hb = fmeta["head_blank"]
                    im = Image.open(sdir / hb["file"]).convert("RGBA")
                    x_px = hb["xy"][0] + ox
                    y_px = hb["xy"][1] + oy
                    src_w, src_h = hb["size"]
                    fd = fmeta["face_default"]
                    f_im = Image.open(sdir / fd["file"]).convert("RGBA")
                    fnw = max(4, int(round(f_im.width * sc)))
                    fnh = max(4, int(round(f_im.height * sc)))
                    f_im_sc = f_im.resize((fnw, fnh), Image.Resampling.LANCZOS)
                    f_att = f"{rig}_face"
                    sprites[f_att] = f_im_sc
                    fcx = fd["xy"][0] + fd["size"][0] * 0.5
                    fcy = fd["xy"][1] + fd["size"][1] * 0.5
                    ftx = (fcx - center_x) * sc
                    fty = (foot_y - fcy) * sc
                    alt_faces = []
                    slip_meta_p = PARTS_DIR / "shared" / "face_slip_layout.json"
                    if slip_meta_p.exists():
                        smeta = json.loads(slip_meta_p.read_text(encoding="utf-8"))
                        pl = smeta["stages"].get(slug)
                        if pl is not None:
                            sw0, sh0 = smeta["size"]
                            fsc = float(pl["scale"])
                            scx = x_px + float(pl["rel_x"]) + sw0 * fsc * 0.5
                            scy = y_px + float(pl["rel_y"]) + sh0 * fsc * 0.5
                            stx = (scx - center_x) * sc
                            sty = (foot_y - scy) * sc
                            alt_faces.append({
                                "att": "pol_face_slip",
                                "tx": float(stx),
                                "ty": float(sty),
                                "sx": float(fsc * (sc / TEX_SCALE)),
                                "sy": float(fsc * (sc / TEX_SCALE)),
                                "w": max(4, int(round(sw0 * TEX_SCALE))),
                                "h": max(4, int(round(sh0 * TEX_SCALE))),
                            })
                    layers["face"] = {
                        "att": f_att,
                        "im": f_im_sc,
                        "tx": float(ftx),
                        "ty": float(fty),
                        "rot": 0.0,
                        "sx": 1.0,
                        "sy": 1.0,
                        "x0": float(ftx - fnw * 0.5),
                        "x1": float(ftx + fnw * 0.5),
                        "y0": float(fty - fnh * 0.5),
                        "y1": float(fty + fnh * 0.5),
                        "alt_faces": alt_faces,
                    }
        nw = max(4, int(round(im.width * sc)))
        nh = max(4, int(round(im.height * sc)))
        im_sc = im.resize((nw, nh), Image.Resampling.LANCZOS)
        att_name = f"{rig}_{key}"
        sprites[att_name] = im_sc

        cx = x_px + src_w * 0.5
        cy = y_px + src_h * 0.5
        tx = (cx - center_x) * sc
        ty = (foot_y - cy) * sc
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
        if sweat_sizes:
            layers[key]["sweat_sizes"] = sweat_sizes
        if key in ("p1_arm_near", "p2_arm_near") and orig_patch_xy is not None:
            px_sp = (x_px + orig_patch_xy[0] - center_x) * sc
            py_sp = (foot_y - (y_px + orig_patch_xy[1])) * sc
            layers[key]["orig_patch_sp"] = np.array([px_sp, py_sp], dtype=float)

        # Extract near-shoulder epaulette from torso (or load directly from PSD in v16_baked)
        if key == "torso":
            if is_v16 and "epaulette" in p1:
                ep_info = p1["epaulette"]
                ep_im = Image.open(sdir / ep_info["file"]).convert("RGBA")
                ecx = ep_info["xy"][0] + ep_info["size"][0] * 0.5
                ecy = ep_info["xy"][1] + ep_info["size"][1] * 0.5
            else:
                ep_im, (ex0, ey0, ew, eh) = _extract_epaulette(im)
                ecx = x_px + ex0 + ew * 0.5
                ecy = y_px + ey0 + eh * 0.5
            enw = max(4, int(round(ep_im.width * sc)))
            enh = max(4, int(round(ep_im.height * sc)))
            ep_sc = ep_im.resize((enw, enh), Image.Resampling.LANCZOS)
            ep_att = f"{rig}_epaulette"
            sprites[ep_att] = ep_sc
            etx = (ecx - center_x) * sc
            ety = (foot_y - ecy) * sc
            layers["epaulette"] = {
                "att": ep_att,
                "im": ep_sc,
                "tx": float(etx),
                "ty": float(ety),
                "rot": 0.0,
                "sx": 1.0,
                "sy": 1.0,
                "x0": float(etx - enw * 0.5),
                "x1": float(etx + enw * 0.5),
                "y0": float(ety - enh * 0.5),
                "y1": float(ety + enh * 0.5),
            }

    # Load shared 2-layer hold-hat far arm sprites (back: behind torso/hat, front: fingers over hat)
    hh_meta_path = PARTS_DIR / "shared" / "arm_far_hat_meta.json"
    if hh_meta_path.exists():
        hh_meta = json.loads(hh_meta_path.read_text(encoding="utf-8"))
        ref_hat_xy = hh_meta["ref_hat_xy"]
        ref_hat_sz = hh_meta["ref_hat_size"]
        ref_hat_cx = ref_hat_xy[0] + ref_hat_sz[0] * 0.5
        ref_hat_cy = ref_hat_xy[1] + ref_hat_sz[1] * 0.5

        st_hat_xy = p1["hat"]["xy"]
        st_hat_sz = p1["hat"]["size"]
        st_hat_cx = st_hat_xy[0] + st_hat_sz[0] * 0.5
        st_hat_cy = st_hat_xy[1] + st_hat_sz[1] * 0.5
        hat_rel_sc = st_hat_sz[0] / max(1.0, float(ref_hat_sz[0]))

        for part_key, layer_key in (("back", "arm_far_hat_back"), ("front", "arm_far_hat_front")):
            pinfo = hh_meta[part_key]
            im_hh = Image.open(PARTS_DIR / "shared" / pinfo["file"]).convert("RGBA")
            px0, py0 = pinfo["xy"]
            pw, ph = pinfo["size"]
            # Map relative to this stage's hat center & scale
            pcx_ref = px0 + pw * 0.5
            pcy_ref = py0 + ph * 0.5
            cx = st_hat_cx + (pcx_ref - ref_hat_cx) * hat_rel_sc
            cy = st_hat_cy + (pcy_ref - ref_hat_cy) * hat_rel_sc
            nw = max(4, int(round(pw * hat_rel_sc * sc)))
            nh = max(4, int(round(ph * hat_rel_sc * sc)))
            im_sc = im_hh.resize((nw, nh), Image.Resampling.LANCZOS)
            att_name = f"{rig}_{layer_key}"
            sprites[att_name] = im_sc
            tx = (cx - center_x) * sc
            ty = (foot_y - cy) * sc
            layers[layer_key] = {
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

    # Mount 4 shared constant-design uniform props (chest pocket, lower pocket, radio, constant-size buckle)
    if shared_props and fat_prop_centers:
        if fat_prop_centers.get("v15_direct"):
            prop_pos = {}
            for lkey in ("pocket_chest", "pocket_lower", "radio", "buckle"):
                pi = p1[lkey]
                cx = pi["xy"][0] + pi["size"][0] * 0.5
                cy = pi["xy"][1] + pi["size"][1] * 0.5
                prop_pos[lkey] = ((cx - center_x) * sc, (foot_y - cy) * sc)
        else:
            t_lay = layers["torso"]
            b_lay = layers["belt"]
            tw_sp, th_sp = t_lay["x1"] - t_lay["x0"], t_lay["y1"] - t_lay["y0"]
            bw_sp, bh_sp = b_lay["x1"] - b_lay["x0"], b_lay["y1"] - b_lay["y0"]

            # Exact vector from lower pocket -> chest pocket on stage1_fat sketch (in Spine px),
            # reused across all 3 stages so pocket spacing is 100% identical in every variation.
            fat_pocket_dx = (fat_prop_centers["pocket_chest"][0] - fat_prop_centers["pocket_lower"][0]) * TEX_SCALE
            fat_pocket_dy = (fat_prop_centers["pocket_lower"][1] - fat_prop_centers["pocket_chest"][1]) * TEX_SCALE

            if slug == "stage1_fat":
                t_info = p1["torso"]
                b_info = p1["belt_holster_radio"]
                def to_sp(base_xy, local_c):
                    return (
                        (base_xy[0] + local_c[0] - center_x) * sc,
                        (foot_y - (base_xy[1] + local_c[1])) * sc,
                    )
                prop_pos = {
                    "pocket_chest": to_sp(t_info["xy"], fat_prop_centers["pocket_chest"]),
                    "pocket_lower": to_sp(t_info["xy"], fat_prop_centers["pocket_lower"]),
                    "radio": to_sp(b_info["xy"], fat_prop_centers["radio"]),
                    "buckle": to_sp(b_info["xy"], fat_prop_centers["buckle"]),
                }
            elif slug == "stage2_fit":
                chest_pos = (t_lay["x0"] + tw_sp * 0.545, t_lay["y0"] + th_sp * 0.545)
                prop_pos = {
                    "pocket_chest": chest_pos,
                    "pocket_lower": (chest_pos[0] - fat_pocket_dx, chest_pos[1] - fat_pocket_dy),
                    "radio": (b_lay["x0"] + bw_sp * 0.53, b_lay["y0"] + bh_sp * 0.54),
                    "buckle": (b_lay["x0"] + bw_sp * 0.84, b_lay["y0"] + bh_sp * 0.49),
                }
            else:  # stage3_marathon
                chest_pos = (t_lay["x0"] + tw_sp * 0.545, t_lay["y0"] + th_sp * 0.545)
                prop_pos = {
                    "pocket_chest": chest_pos,
                    "pocket_lower": (chest_pos[0] - fat_pocket_dx, chest_pos[1] - fat_pocket_dy),
                    "radio": (b_lay["x0"] + bw_sp * 0.58, b_lay["y0"] + bh_sp * 0.55),
                    "buckle": (b_lay["x0"] + bw_sp * 0.89, b_lay["y0"] + bh_sp * 0.51),
                }

        for lkey, att_name in (
            ("pocket_chest", "pol_pocket_chest"),
            ("pocket_lower", "pol_pocket_lower"),
            ("radio", "pol_radio"),
            ("buckle", "pol_buckle"),
        ):
            im_p = shared_props[att_name]
            px, py = prop_pos[lkey]
            pw, ph = im_p.width, im_p.height
            layers[lkey] = {
                "att": att_name,
                "im": im_p,
                "tx": float(px),
                "ty": float(py),
                "rot": 0.0,
                "sx": 1.0,
                "sy": 1.0,
                "x0": float(px - pw * 0.5),
                "x1": float(px + pw * 0.5),
                "y0": float(py - ph * 0.5),
                "y1": float(py + ph * 0.5),
            }

    # Align upper-body part heights (shoulders/epaulette, chin, belt) across all 3 stages to stage1_fat reference
    # (Already baked directly into layer coordinates in v16_baked PSD!)
    if is_v15 and not is_v16:
        upper_keys = (
            "torso", "epaulette", "neck", "belt", "pelvis", "medal",
            "pocket_chest", "pocket_lower", "radio", "buckle",
            "p1_arm_far", "p1_arm_near", "p2_arm_near",
            "arm_far_hat_back", "arm_far_hat_front",
        )
        part_dy = {}
        part_dx = {}
        if slug == "stage2_fit":
            for k in upper_keys:
                part_dy[k] = 15.0
            part_dy["head"] = 16.0
            part_dy["hat"] = 8.0
            for k in ("head", "hat", "neck", "arm_far_hat_back", "arm_far_hat_front"):
                part_dx[k] = -14.0
        elif slug == "stage3_marathon":
            for k in upper_keys:
                if k not in ("belt", "pelvis", "radio", "buckle"):
                    part_dy[k] = -8.0
            part_dy["head"] = 12.0
            part_dy["hat"] = 4.0
            for k in ("head", "hat", "neck", "arm_far_hat_back", "arm_far_hat_front"):
                part_dx[k] = -14.0
        for k, dy in part_dy.items():
            if k in layers:
                layers[k]["ty"] += dy
                layers[k]["y0"] += dy
                layers[k]["y1"] += dy
        for k, dx in part_dx.items():
            if k in layers:
                layers[k]["tx"] += dx
                layers[k]["x0"] += dx
                layers[k]["x1"] += dx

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
    leg_n_hp = np.array([p["tx"] - (p["x1"] - p["x0"]) * 0.14, p["y0"] + (p["y1"] - p["y0"]) * 0.48], dtype=float)
    leg_f_hp = np.array([p["tx"] + (p["x1"] - p["x0"]) * 0.28, p["y0"] + (p["y1"] - p["y0"]) * 0.48], dtype=float)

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

    # Perspective 3/4 hip alignment: ensure BOTH far-leg phases root at the right hip socket (well right of near leg, strictly inside pelvis & p1_leg_far)
    far_hip_x = min(float(layers["p1_leg_far"]["x1"]) - 22.0, max(float(leg_f_hp[0]), float(chains["p2_leg_far"][0][0])))
    far_hip_y = 0.5 * (float(chains["p1_leg_far"][0][1]) + float(chains["p2_leg_far"][0][1]))
    for cname in ("p1_leg_far", "p2_leg_far"):
        pts = list(chains[cname])
        pts[0] = np.array([far_hip_x, far_hip_y], dtype=float)
        chains[cname] = resample_polyline(pts, n_segs=4)

    suffixes_leg = ["", "_mid", "_lower", "_foot"]
    suffixes_arm = ["", "_mid", "_lower", "_hand"]
    chain_segments = {}
    for cname, pts in chains.items():
        sffx = suffixes_leg if "leg" in cname else suffixes_arm
        chain_segments[cname] = [
            (f"{cname}{sf}", pts[i], pts[i + 1]) for i, sf in enumerate(sffx)
        ]

    medal_segs = None
    if cfg["has_medal"]:
        m = layers["medal"]
        mw = m["x1"] - m["x0"]
        mh = m["y1"] - m["y0"]
        m_top = np.array([m["x0"] + 0.46 * mw, m["y1"] - 0.12 * mh], dtype=float)
        m_mid = np.array([m["x0"] + 0.58 * mw, m["y1"] - 0.40 * mh], dtype=float)
        m_clasp = np.array([m["x0"] + 0.68 * mw, m["y1"] - 0.63 * mh], dtype=float)
        m_bot = np.array([m["x0"] + 0.68 * mw, m["y0"] + 0.06 * mh], dtype=float)
        medal_segs = [
            ("medal", m_top, m_mid),
            ("medal_mid", m_mid, m_clasp),
            ("medal_disc", m_clasp, m_bot),
        ]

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
            "arm_f_sh": arm_f_sh,
        },
        "chains": chains,
        "chain_segments": chain_segments,
        "medal_segs": medal_segs,
        "bone_overrides": {},
    }


def apply_rig_overrides(anatomies, overrides_path=OVERRIDES_JSON):
    """Apply manual bone coordinates (rig_local_spine_y_up) from Spine Viewer rig_overrides.json."""
    if not overrides_path.is_file():
        return
    cfg = json.loads(overrides_path.read_text(encoding="utf-8"))
    ref_tex_scale = float(cfg.get("refTexScale", 0.642))
    ov_scale = TEX_SCALE / ref_tex_scale if ref_tex_scale > 0 else 1.0
    rigs_cfg = cfg.get("rigs", {})
    for an in anatomies:
        rig = an["rig"]
        if rig not in rigs_cfg:
            continue
        rig_cfg = rigs_cfg[rig]
        bones_cfg = rig_cfg.get("bones", {})
        if not bones_cfg:
            continue
        changed = set(rig_cfg.get("changedBones", bones_cfg.keys()))

        def get_ov(full_name):
            if full_name not in bones_cfg or full_name not in changed:
                return None
            bd = bones_cfg[full_name]
            if "start" not in bd or "end" not in bd:
                return None
            return (
                np.array(bd["start"], dtype=float) * ov_scale,
                np.array(bd["end"], dtype=float) * ov_scale,
            )

        piv = an["pivots"]
        ov = an.setdefault("bone_overrides", {})

        # Core spine chain
        if (b := get_ov(f"{rig}_body")) is not None:
            piv["body"], piv["chest"] = b[0], b[1]
            ov[f"{rig}_body"] = b
        if (b := get_ov(f"{rig}_breath")) is not None:
            ov[f"{rig}_breath"] = b
        if (b := get_ov(f"{rig}_chest")) is not None:
            piv["chest"], piv["neck"] = b[0], b[1]
            ov[f"{rig}_chest"] = b
        if (b := get_ov(f"{rig}_neck")) is not None:
            piv["neck"], piv["head"] = b[0], b[1]
            ov[f"{rig}_neck"] = b
        if (b := get_ov(f"{rig}_head")) is not None:
            piv["head"], piv["head_tip"] = b[0], b[1]
            ov[f"{rig}_head"] = b
        if (b := get_ov(f"{rig}_hat")) is not None:
            piv["hat"], piv["hat_tip"] = b[0], b[1]
            ov[f"{rig}_hat"] = b

        # 4-bone limb chains
        for cname, segs in list(an["chain_segments"].items()):
            new_segs = []
            any_changed = False
            for role, p0, p1 in segs:
                b = get_ov(f"{rig}_{role}")
                if b is not None:
                    new_segs.append((role, b[0], b[1]))
                    any_changed = True
                else:
                    new_segs.append((role, p0, p1))
            if any_changed:
                an["chain_segments"][cname] = new_segs
                an["chains"][cname] = [s[1] for s in new_segs] + [new_segs[-1][2]]

        # Medal chain (if present)
        if an.get("medal_segs") is not None:
            new_medal = []
            for mrole, m0, m1 in an["medal_segs"]:
                b = get_ov(f"{rig}_{mrole}")
                new_medal.append((mrole, b[0], b[1]) if b is not None else (mrole, m0, m1))
            an["medal_segs"] = new_medal

        # Optional prop / auxiliary bones (only if explicitly in changedBones)
        for aux in ("patch", "pocket_chest", "pocket_lower", "radio", "buckle", "arm_far_hat_mid"):
            b = get_ov(f"{rig}_{aux}")
            if b is not None:
                ov[f"{rig}_{aux}"] = b

        print(f"   Applied rig overrides for {rig}: {len(changed)} changedBones from {overrides_path.name}")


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
    eps = max(1.2, min(w, h) * 0.008)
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
                             anchor_bone=None, anchor_max=0.0, anchor_zone=0.80,
                             butt_anchor=False):
    """Build geodesic weighted Spine 3.8 MeshAttachment from explicit (role, p0, p1) bone segments,
    optionally blending proximal vertices near the joint (p0) onto `anchor_bone` (chest/body)
    so the shoulder / hip cap stays smoothly anchored to the torso / pelvis.
    When `butt_anchor=True`, extra weight is given to the upper-back thigh / buttock zone (-X, +Y from hip).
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

    soft_limb = bool(anchor_bone and anchor_max > 0.0)
    if butt_anchor:
        # Extra-plush geodesic blend on legs prevents sharp inner-knee/ankle pinching on chubby trousers!
        sigma = max(32.0, min(w, h) * 0.28)
    else:
        sigma = max(28.0, min(w, h) * 0.24) if soft_limb else max(18.0, min(w, h) * 0.14)
    weights = bka._sample_geodesic_weights(points, geo, sources, sil, w, h, sigma)

    nbr_dist = 75 if butt_anchor else (70 if soft_limb else 45)
    nbr = [set() for _ in points]
    for tri in tris:
        for a, b in zip(tri, tri[1:] + tri[:1]):
            if math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1]) < nbr_dist:
                nbr[a].add(b)
                nbr[b].add(a)
    n_smooth = 14 if butt_anchor else (10 if soft_limb else 4)
    for _ in range(n_smooth):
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
            if t_proj <= 0.10:
                wa = anchor_max
            elif t_proj < anchor_zone:
                s = (t_proj - 0.10) / max(1e-3, anchor_zone - 0.10)
                wa = anchor_max * (1.0 - ka._smoothstep(s))
            else:
                wa = 0.0
            if butt_anchor and t_proj < 0.62:
                # Upper-back thigh / buttock zone strictly above mid-thigh so knee & shorts hem stay 100% clean
                dy_hip = (p[1] - p0_root[1]) / seg_len
                dx_back = (p0_root[0] - p[0]) / seg_len
                up_f = max(0.0, min(1.0, (dy_hip + 0.35) / 0.80))
                back_f = max(0.0, min(1.0, (dx_back + 0.15) / 0.85))
                along_f = 1.0 - ka._smoothstep(max(0.0, min(1.0, (t_proj + 0.10) / 0.72)))
                butt_w = 0.90 * (0.55 * up_f + 0.45 * back_f) * along_f
                wa = max(wa, butt_w)
            w_anc[i] = wa

        # Smooth anchor weights over mesh neighbors to avoid abrupt seams & spiky shoulder/hip corners
        for _ in range(6):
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


def build_medal_weighted_mesh(rig, layer, medal_segs, bind, bone_index):
    """Build soft-ribbon + rigid-disc weighted Spine 3.8 MeshAttachment for marathon medal:
    - Top collar straps (v_frac <= 0.18): 100% anchored to `{rig}_chest` (torso).
    - Mid V-ribbon (0.18..0.62): smooth fabric bend across `chest -> medal -> medal_mid -> medal_disc`.
    - Round gold medallion disc (v_frac >= 0.63): 100% rigid on `{rig}_medal_disc` (zero warping!).
    """
    im = layer["im"]
    w, h = im.size
    alpha = np.array(im)[:, :, 3]
    extra_pts = []
    for _, p0, p1 in medal_segs:
        q0 = np.asarray(bka.spine_to_local_px(layer, p0[0], p0[1]), float)
        q1 = np.asarray(bka.spine_to_local_px(layer, p1[0], p1[1]), float)
        extra_pts.extend([tuple(q0 * (1 - t) + q1 * t) for t in np.linspace(0, 1, 5)])

    points, tris, hull = make_mesh_safe(alpha, extra_pts)
    names = [f"{rig}_chest", f"{rig}_medal", f"{rig}_medal_mid", f"{rig}_medal_disc"]
    mh = max(1e-3, layer["y1"] - layer["y0"])

    weights = np.zeros((len(points), 4), dtype=float)
    v_fracs = np.zeros(len(points), dtype=float)
    for i, (qx, qy) in enumerate(points):
        p = bka.local_px_to_spine(layer, qx, qy)
        vf = float(np.clip((layer["y1"] - p[1]) / mh, 0.0, 1.0))
        v_fracs[i] = vf
        if vf <= 0.18:
            weights[i] = [1.0, 0.0, 0.0, 0.0]
        elif vf < 0.42:
            t = ka._smoothstep((vf - 0.18) / (0.42 - 0.18))
            weights[i] = [1.0 - t, t, 0.0, 0.0]
        elif vf < 0.56:
            t = ka._smoothstep((vf - 0.42) / (0.56 - 0.42))
            weights[i] = [0.0, 1.0 - t, t, 0.0]
        elif vf < 0.63:
            t = ka._smoothstep((vf - 0.56) / (0.63 - 0.56))
            weights[i] = [0.0, 0.0, 1.0 - t, t]
        else:
            weights[i] = [0.0, 0.0, 0.0, 1.0]

    # Smooth ribbon weights slightly while keeping the gold medallion disc 100% rigid
    nbr = [set() for _ in points]
    for tri in tris:
        for a, b in zip(tri, tri[1:] + tri[:1]):
            if math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1]) < 45:
                nbr[a].add(b)
                nbr[b].add(a)
    for _ in range(2):
        smoothed = 0.65 * weights + 0.35 * np.array([
            weights[list(ns)].mean(axis=0) if ns else weights[i]
            for i, ns in enumerate(nbr)
        ])
        ribbon_mask = v_fracs < 0.62
        weights[ribbon_mask] = smoothed[ribbon_mask]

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


def build_hold_hat_sleeve_mesh(rig, layer, bind, bone_index):
    """Build 2-anchor weighted Spine 3.8 MeshAttachment for `arm_far_hat_back`:
    - Lower shoulder region (v_up <= 0.28): 100% anchored to `{rig}_chest` (never detaches from torso).
    - Mid elbow bend (0.28..0.68): blends through `{rig}_arm_far_hat_mid` (subtle springy elbow flex).
    - Upper wrist & palm seam (v_up >= 0.72): 100% anchored to `{rig}_hat` -> 0.000 px seam gap with
      `arm_far_hat_front` (fingers over hat, also on `{rig}_hat`)!
    """
    im = layer["im"]
    w, h = im.size
    alpha = np.array(im)[:, :, 3]
    points, tris, hull = make_mesh_safe(alpha)
    names = [f"{rig}_chest", f"{rig}_arm_far_hat_mid", f"{rig}_hat"]
    lh = max(1e-3, layer["y1"] - layer["y0"])

    weights = np.zeros((len(points), 3), dtype=float)
    v_ups = np.zeros(len(points), dtype=float)
    for i, (qx, qy) in enumerate(points):
        p = bka.local_px_to_spine(layer, qx, qy)
        # v_up = 0 at bottom (shoulder), 1 at top (wrist/palm seam on hat)
        vu = float(np.clip((p[1] - layer["y0"]) / lh, 0.0, 1.0))
        v_ups[i] = vu
        if vu <= 0.14:
            weights[i] = [1.0, 0.0, 0.0]
        elif vu < 0.50:
            t = ka._smoothstep((vu - 0.14) / (0.50 - 0.14))
            # Soft 3-way blend across the elbow so outer sleeve outline NEVER pinches/notches!
            w_mid = 0.65 * t
            w_hat = 0.15 * t
            weights[i] = [1.0 - w_mid - w_hat, w_mid, w_hat]
        elif vu < 0.80:
            t = ka._smoothstep((vu - 0.50) / (0.80 - 0.50))
            w_chest = 0.20 * (1.0 - t)
            w_mid = 0.65 * (1.0 - t)
            weights[i] = [w_chest, w_mid, 1.0 - w_chest - w_mid]
        else:
            weights[i] = [0.0, 0.0, 1.0]

    nbr = [set() for _ in points]
    for tri in tris:
        for a, b in zip(tri, tri[1:] + tri[:1]):
            if math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1]) < 70:
                nbr[a].add(b)
                nbr[b].add(a)
    for _ in range(8):
        sm = 0.60 * weights + 0.40 * np.array([
            weights[list(ns)].mean(axis=0) if ns else weights[i]
            for i, ns in enumerate(nbr)
        ])
        mid_mask = (v_ups > 0.12) & (v_ups < 0.80)
        weights[mid_mask] = sm[mid_mask]

    inv = [np.linalg.inv(bind[n]) for n in names]
    verts = []
    for (qx, qy), ws in zip(points, weights):
        p = bka.local_px_to_spine(layer, qx, qy)
        ids = [i for i in np.argsort(-ws)[:3] if ws[i] >= 0.02]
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
        ov = an.get("bone_overrides", {})
        body_p, body_end = ov.get(f"{rig}_body", (piv["body"], piv["chest"]))
        breath_p, breath_end = ov.get(f"{rig}_breath", (body_p, body_end))
        chest_p, chest_end = ov.get(f"{rig}_chest", (piv["chest"], piv["neck"]))
        neck_p, neck_end = ov.get(f"{rig}_neck", (piv["neck"], piv["head"]))
        head_p, head_tip = ov.get(f"{rig}_head", (piv["head"], piv["head_tip"]))
        hat_p, hat_tip = ov.get(f"{rig}_hat", (piv["hat"], piv["hat_tip"]))

        add_bone(bones, world_map, f"{rig}_body", rig, body_p, body_end)
        add_bone(bones, world_map, f"{rig}_breath", f"{rig}_body", breath_p, breath_end)
        add_bone(bones, world_map, f"{rig}_chest", f"{rig}_breath", chest_p, chest_end, transform="noScale")
        add_bone(bones, world_map, f"{rig}_neck", f"{rig}_chest", neck_p, neck_end, transform="noScale")
        add_bone(bones, world_map, f"{rig}_head", f"{rig}_neck", head_p, head_tip, transform="noScale")
        add_bone(bones, world_map, f"{rig}_hat", f"{rig}_head", hat_p, hat_tip, transform="noScale")

        if "arm_far_hat_back" in layers:
            hh_b = layers["arm_far_hat_back"]
            el_p = np.array([hh_b["x0"] + (hh_b["x1"] - hh_b["x0"]) * 0.72, hh_b["y0"] + (hh_b["y1"] - hh_b["y0"]) * 0.45], dtype=float)
            wr_p = np.array([hh_b["x0"] + (hh_b["x1"] - hh_b["x0"]) * 0.42, hh_b["y1"] - 18.0], dtype=float)
            el_p, wr_p = ov.get(f"{rig}_arm_far_hat_mid", (el_p, wr_p))
            add_bone(bones, world_map, f"{rig}_arm_far_hat_mid", f"{rig}_chest", el_p, wr_p, transform="noScale")

        if an["medal_segs"] is not None:
            prev_m = f"{rig}_chest"
            for mrole, m0, m1 in an["medal_segs"]:
                mbname = f"{rig}_{mrole}"
                add_bone(bones, world_map, mbname, prev_m, m0, m1, transform="noScale")
                prev_m = mbname

        # Limb 4-bone noodle chains:
        # Root bone (idx 0) uses `noScale` to block torso S&S; child bones (idx 1..3) use `normal`
        # so smooth Meet-Halfway length matching on root (idx 0) scales the whole limb with 0.000 px GAP!
        for cname, segs in an["chain_segments"].items():
            parent_root = f"{rig}_chest" if "arm" in cname else f"{rig}_body"
            prev_b = parent_root
            for idx, (role, p0, p1) in enumerate(segs):
                bname = f"{rig}_{role}"
                b_tr = "noScale" if idx == 0 else "normal"
                add_bone(bones, world_map, bname, prev_b, p0, p1, transform=b_tr)
                prev_b = bname

        # Place shared sleeve patch cleanly on the lateral mid-deltoid/upper-bicep of arm_near
        # (far enough down along arm0 so it NEVER slides underneath the epaulette at any frame!)
        patch_offsets = {}
        for pkey in ("p1_arm_near", "p2_arm_near"):
            _, ap0, ap1 = an["chain_segments"][pkey][0]
            aL = max(1e-3, float(np.linalg.norm(ap1 - ap0)))
            if pkey == "p1_arm_near":
                patch_offsets[pkey] = (0.42 * aL, -16.0)
            else:
                patch_offsets[pkey] = (0.36 * aL, -14.0)
        an["patch_offsets"] = patch_offsets

        # Dedicated sleeve patch bone (parented to chest, setup at exact p1 lateral shoulder spot)
        _, p1_a0, p1_a1 = an["chain_segments"]["p1_arm_near"][0]
        p1_v = p1_a1 - p1_a0
        p1_u = p1_v / max(1e-3, float(np.linalg.norm(p1_v)))
        p1_n = np.array([-p1_u[1], p1_u[0]])
        al1, pe1 = patch_offsets["p1_arm_near"]
        patch_p0 = p1_a0 + al1 * p1_u + pe1 * p1_n
        patch_p1 = patch_p0 + 24.0 * p1_u
        patch_p0, patch_p1 = ov.get(f"{rig}_patch", (patch_p0, patch_p1))
        add_bone(bones, world_map, f"{rig}_patch", f"{rig}_chest", patch_p0, patch_p1, transform="noScale")

        # Dedicated movable bones for shared uniform props (pockets, radio, constant-size buckle)
        for pkey in ("pocket_chest", "pocket_lower", "radio", "buckle"):
            if pkey in layers:
                pl = layers[pkey]
                p0 = np.array([pl["tx"], pl["ty"]], dtype=float)
                p0, p1 = ov.get(f"{rig}_{pkey}", (p0, p0 + np.array([16.0, 0.0])))
                add_bone(bones, world_map, f"{rig}_{pkey}", f"{rig}_breath", p0, p1, transform="noScale")

        # Animated sweat drop bones for stage1_fat (`pol_fat`)
        sweat_sizes = layers.get("head", {}).get("sweat_sizes")
        if rig == "pol_fat" and sweat_sizes:
            hl = layers["head"]
            hw = hl["x1"] - hl["x0"]
            hh = hl["y1"] - hl["y0"]
            for s_key, p_kind, s_att, fx, fy, _mode, _off, _aend in FAT_SWEAT_SPECS:
                if s_att not in sweat_sizes:
                    continue
                parent_bn = f"{rig}_head" if p_kind == "head" else rig
                sp0 = np.array([hl["x0"] + fx * hw, hl["y0"] + fy * hh], dtype=float)
                sp1 = sp0 + np.array([20.0, 0.0], dtype=float)
                add_bone(bones, world_map, f"{rig}_{s_key}", parent_bn, sp0, sp1, transform="noScale")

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
            if layer_key in ("arm_far_hat_back", "arm_far_hat_front", "neck") and layer_key not in layers:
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

            # Initial attachment visibility: show phase_1 + shared body by default (hold-hat hidden by default)
            init_att = att_name if (not layer_key.startswith("p2_") and not layer_key.startswith("arm_far_hat_")) else None

            if layer_key == "arm_far_hat_back":
                slot_bone = f"{rig}_chest"
                mesh = build_hold_hat_sleeve_mesh(rig, lay, bind, bone_idx)
                skin_default[sname] = {att_name: mesh}
                slots.append({"name": sname, "bone": slot_bone})
                continue

            if layer_key == "medal" and an["medal_segs"] is not None:
                slot_bone = f"{rig}_medal"
                mesh = build_medal_weighted_mesh(rig, lay, an["medal_segs"], bind, bone_idx)
                skin_default[sname] = {att_name: mesh}
                slots.append({"name": sname, "bone": slot_bone, "attachment": att_name})
                continue

            if is_limb:
                segs = an["chain_segments"][layer_key]
                slot_bone = f"{rig}_{segs[0][0]}"
                if "arm_near" in layer_key:
                    if rig == "pol_marathon" and layer_key == "p2_arm_near":
                        # Lock the top shoulder cap firmly to `chest` under the epaulette (anchor_max=0.92)
                        # while keeping the fade zone short (anchor_zone=0.44) so the upper-arm/elbow stays
                        # 100% centered on the arm bone AND the shoulder NEVER slides out above the epaulette!
                        mesh = build_anchored_limb_mesh(
                            rig, lay, segs, bind, bone_idx,
                            anchor_bone=f"{rig}_chest", anchor_max=0.92, anchor_zone=0.44,
                        )
                    else:
                        # Smoothly anchor shoulder cap to torso (chest) so upper sleeve rounds cleanly without spiky corners
                        mesh = build_anchored_limb_mesh(
                            rig, lay, segs, bind, bone_idx,
                            anchor_bone=f"{rig}_chest", anchor_max=0.72, anchor_zone=0.90,
                        )
                elif "leg" in layer_key:
                    # Anchor upper hip & rear buttock to pelvis (body), keeping knee & shorts hem completely free
                    mesh = build_anchored_limb_mesh(
                        rig, lay, segs, bind, bone_idx,
                        anchor_bone=f"{rig}_body", anchor_max=0.68, anchor_zone=0.68,
                        butt_anchor=True,
                    )
                else:
                    # p1_arm_far sits behind torso and swings full ~135 deg arc -> keep clean 4-bone weights
                    mesh = build_anchored_limb_mesh(rig, lay, segs, bind, bone_idx)
                skin_default[sname] = {att_name: mesh}
            else:
                if layer_key == "pelvis":
                    slot_bone = f"{rig}_body"
                elif layer_key in ("torso", "belt", "epaulette"):
                    slot_bone = f"{rig}_breath"
                elif layer_key == "neck":
                    slot_bone = f"{rig}_neck"
                elif layer_key in ("pocket_chest", "pocket_lower", "radio", "buckle"):
                    slot_bone = f"{rig}_{layer_key}"
                elif layer_key == "medal":
                    slot_bone = f"{rig}_medal"
                elif layer_key in ("head", "face"):
                    slot_bone = f"{rig}_head"
                elif layer_key in ("hat", "arm_far_hat_front"):
                    slot_bone = f"{rig}_hat"
                else:
                    slot_bone = f"{rig}_body"

                bx, by, bang = bone_world_pose(slot_bone)
                inv_b = np.linalg.inv(ka._mat2d(bx, by, bang))
                lp = inv_b @ np.array([lay["tx"], lay["ty"], 1.0])
                lrot = ka._wrap_deg(-bang)
                att_entry = {
                    "x": round(float(lp[0]), 2),
                    "y": round(float(lp[1]), 2),
                    "rotation": round(float(lrot), 2),
                    "width": lay["im"].width,
                    "height": lay["im"].height,
                }
                skin_default[sname] = {att_name: att_entry}
                for alt in lay.get("alt_faces", []):
                    lp_alt = inv_b @ np.array([alt["tx"], alt["ty"], 1.0])
                    alt_entry = {
                        "x": round(float(lp_alt[0]), 2),
                        "y": round(float(lp_alt[1]), 2),
                        "rotation": round(float(lrot), 2),
                        "width": alt["w"],
                        "height": alt["h"],
                    }
                    if abs(alt["sx"] - 1.0) > 1e-4 or abs(alt["sy"] - 1.0) > 1e-4:
                        alt_entry["scaleX"] = round(float(alt["sx"]), 4)
                        alt_entry["scaleY"] = round(float(alt["sy"]), 4)
                    skin_default[sname][alt["att"]] = alt_entry

            sl = {"name": sname, "bone": slot_bone}
            if init_att:
                sl["attachment"] = init_att
            slots.append(sl)

            # Insert animated sweat drop slots at the VERY TOP of pol_fat (above all layers: head, hat, arms, epaulette)
            if layer_key == "epaulette" and rig == "pol_fat" and sweat_sizes:
                for s_key, _p_kind, s_att, _fx, _fy, _mode, _off, _aend in FAT_SWEAT_SPECS:
                    if s_att not in sweat_sizes:
                        continue
                    sw, sh = sweat_sizes[s_att]
                    s_slot = f"{rig}_s_{s_key}"
                    skin_default[s_slot] = {
                        s_att: {
                            "x": 0.0,
                            "y": 0.0,
                            "rotation": 0.0,
                            "width": sw,
                            "height": sh,
                        }
                    }
                    # Hidden by default in setup pose; animated in running cycles
                    slots.append({"name": s_slot, "bone": f"{rig}_{s_key}"})

        # Add 4 watermelon rind bones & slots under each rig (matching Cocos `WatermelonObstacle.png`!)
        # Hidden in setup pose, run animations, and static poses; shown & scattered in `*_damage`!
        wm_sizes = an.get("wm_sizes")
        if wm_sizes:
            # Order back->front: rind2 (back-center), rind3 (top-right), rind4 (right), rind1 (front-left)
            for ri, w_att, wx0, wy0, wrot0, wsc0 in WM_CLUSTER_SPECS:
                if w_att not in wm_sizes:
                    continue
                ww, wh = wm_sizes[w_att]
                wb_name = f"{rig}_wm_rind{ri}"
                ws_name = f"{rig}_s_wm_rind{ri}"
                # Attach directly to `{rig}` container bone (already in setup coords at setup_x, 0)
                bones.append({
                    "name": wb_name,
                    "parent": rig,
                    "x": round(wx0, 2),
                    "y": round(wy0, 2),
                    "rotation": round(wrot0, 2),
                    "scaleX": round(wsc0, 3),
                    "scaleY": round(wsc0, 3),
                })
                skin_default[ws_name] = {
                    w_att: {
                        "x": 0.0,
                        "y": 0.0,
                        "rotation": 0.0,
                        "width": ww,
                        "height": wh,
                    }
                }
                # Hidden by default in setup pose
                slots.append({"name": ws_name, "bone": wb_name})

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


def build_stage_run_tracks(anim, skel, an, recenter_to_zero=True, hold_hat=False):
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
    # In normal run, p1_arm_far stays continuously visible behind torso; in hold_hat mode,
    # p1_arm_far is hidden and the 2-layer hold-hat arm (back behind torso/hat + front fingers over hat) is shown!
    # For pol_marathon (athletic jogger), p2_arm_near stays continuously visible (always bent forward, compact swing).
    is_jogger = (rig == "pol_marathon")
    p1_slots = [f"{rig}_s_p1_leg_far", f"{rig}_s_p1_leg_near"]
    p2_slots = [f"{rig}_s_p2_leg_far", f"{rig}_s_p2_leg_near"]
    all_slot_names = {s["name"] for s in skel["slots"]}
    shared_slots = [f"{rig}_s_pelvis", f"{rig}_s_torso", f"{rig}_s_pocket_chest", f"{rig}_s_pocket_lower", f"{rig}_s_belt", f"{rig}_s_radio", f"{rig}_s_buckle", f"{rig}_s_epaulette", f"{rig}_s_head", f"{rig}_s_hat", f"{rig}_s_patch"]
    hidden_far_slots = []
    if is_jogger:
        shared_slots.append(f"{rig}_s_p2_arm_near")
        hidden_far_slots.append(f"{rig}_s_p1_arm_near")
    else:
        p1_slots.append(f"{rig}_s_p1_arm_near")
        p2_slots.append(f"{rig}_s_p2_arm_near")
    if f"{rig}_s_neck" in all_slot_names:
        shared_slots.append(f"{rig}_s_neck")
    if f"{rig}_s_face" in all_slot_names:
        shared_slots.append(f"{rig}_s_face")
    if cfg["has_medal"]:
        shared_slots.append(f"{rig}_s_medal")
    has_hh = f"{rig}_s_arm_far_hat_back" in all_slot_names
    if hold_hat and has_hh:
        shared_slots.extend([f"{rig}_s_arm_far_hat_back", f"{rig}_s_arm_far_hat_front"])
        hidden_far_slots.append(f"{rig}_s_p1_arm_far")
    else:
        shared_slots.append(f"{rig}_s_p1_arm_far")
        if has_hh:
            hidden_far_slots.extend([f"{rig}_s_arm_far_hat_back", f"{rig}_s_arm_far_hat_front"])

    slot_att = {s["name"]: list(skel["skins"][0]["attachments"][s["name"]].keys())[0] for s in skel["slots"]}
    for sn in shared_slots:
        anim["slots"][sn] = {"attachment": [{"time": 0.0, "name": slot_att[sn]}]}
    for sn in hidden_far_slots:
        anim["slots"][sn] = {"attachment": [{"time": 0.0, "name": None}]}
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
            # Drive smooth knee arc across _mid and _lower without sharp angular creasing at swap
            r1 = -knee_amp * 0.48 * fold - 19.0 * sw + 14.0 * st
            r2 = -knee_amp * 0.48 * fold - 20.0 * sw + 12.0 * st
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
            # Total chain lengths so Meet-Halfway matches BOTH angles AND foot/hand tip positions!
            L_a = sum(math.hypot(bones_by_name[b].get("x", 0.0), bones_by_name[b].get("y", 0.0)) for b in bnames_a[1:]) + bones_by_name[bnames_a[-1]].get("length", 0.0)
            L_b = sum(math.hypot(bones_by_name[b].get("x", 0.0), bones_by_name[b].get("y", 0.0)) for b in bnames_b[1:]) + bones_by_name[bnames_b[-1]].get("length", 0.0)
            L_mid = 0.5 * (L_a + L_b)
            s_target = {
                pa: max(0.75, min(1.30, L_mid / max(1.0, L_a))),
                pb: max(0.75, min(1.30, L_mid / max(1.0, L_b))),
            }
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
                        # Root bone (hip / shoulder): exact 50/50 midpoint + smooth length-match scale
                        local_p = np.linalg.inv(pw) @ np.array([P_mid[0], P_mid[1], 1.0])
                        tr_corr = (
                            float(local_p[0] - b.get("x", 0.0) - cur_t[0]),
                            float(local_p[1] - b.get("y", 0.0) - cur_t[1]),
                        )
                        out[bn] = {"translate": tr_corr, "rotate": rot_corr, "scale_dx": float(s_target[ph] - 1.0)}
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
                if "scale_dx" in kinds:
                    dd["scale_x"] = dd.get("scale_x", 1.0) + w * kinds["scale_dx"]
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
            rot_keys, tr_keys, sc_keys = [], [], []
            for u, d in samples:
                t = round(t0 + u * half, 4)
                dd = d.get(bn, {})
                rot_keys.append({"time": t, "angle": round(float(dd.get("rotate", 0.0)), 3)})
                if is_root:
                    tx, ty = dd.get("translate", (0.0, 0.0))
                    tr_keys.append({"time": t, "x": round(float(tx), 3), "y": round(float(ty), 3)})
                    sx = float(dd.get("scale_x", 1.0))
                    sc_keys.append({"time": t, "x": round(sx, 4), "y": round(math.sqrt(max(0.1, sx)), 4)})
            if k == 0:
                rot_keys.append(dict(rot_keys[0], time=round(T, 4)))
                if is_root:
                    tr_keys.append(dict(tr_keys[0], time=round(T, 4)))
                    sc_keys.append(dict(sc_keys[0], time=round(T, 4)))
            else:
                rot_keys.insert(0, dict(rot_keys[-1], time=0.0))
                if is_root:
                    tr_keys.insert(0, dict(tr_keys[-1], time=0.0))
                    sc_keys.insert(0, dict(sc_keys[-1], time=0.0))
            anim["bones"][bn] = {"rotate": rot_keys}
            if is_root:
                anim["bones"][bn]["translate"] = tr_keys
                anim["bones"][bn]["scale"] = sc_keys

    # ------------------------------------------------------------------
    # 2. Near arm animation
    # ------------------------------------------------------------------
    ch_arms = {
        "p1": {"arm_near": chain_names("p1_arm_near")},
        "p2": {"arm_near": chain_names("p2_arm_near")},
    }
    patch_bn = f"{rig}_patch"
    pb = bones_by_name[patch_bn]
    pb_x, pb_y, pb_rot = pb.get("x", 0.0), pb.get("y", 0.0), pb.get("rotation", 0.0)
    al1, pe1 = an["patch_offsets"]["p1_arm_near"]
    al2, pe2 = an["patch_offsets"]["p2_arm_near"]

    if is_jogger:
        # Realistic marathon/jogger arm mechanics ("hip to chest"):
        # Upper arm swings compactly around vertical (-90 deg):
        #   - Forward peak (u_full=0.75): upper arm ~ -65 deg (delta -17 deg from -48 deg bind), fist at chest height
        #   - Back peak    (u_full=0.25): upper arm ~ -112 deg (delta -64 deg from -48 deg bind), elbow drives behind ribs, fist at hip/belt
        # Elbow stays bent ~85-95 deg throughout (never straight, never T-Rex stuck in front).
        n_jog = 2 * n_steps
        p2_bns = ch_arms["p2"]["arm_near"]
        jog_rot = [[] for _ in range(4)]
        patch_tr, patch_rot = [], []
        arm0_b = bones_by_name[p2_bns[0]]
        ax0, ay0, arot0 = arm0_b.get("x", 0.0), arm0_b.get("y", 0.0), arm0_b.get("rotation", 0.0)
        prev_pr = None
        for step in range(n_jog + 1):
            u_full = step / n_jog
            t = round(u_full * T, 4)
            # phi = 0 at u_full=0.75 (forward peak: fist at chest), phi = pi at u_full=0.25 (back peak: elbow behind ribs, fist at hip)
            phi = 2.0 * math.pi * u_full - 1.5 * math.pi
            fwd_sh = 0.5 * (1.0 + ka._eased_cos(phi, 0.16))
            fwd_mid = 0.5 * (1.0 + ka._eased_cos(phi - 0.20, 0.16))
            fwd_low = 0.5 * (1.0 + ka._eased_cos(phi - 0.34, 0.16))
            fwd_hnd = 0.5 * (1.0 + ka._eased_cos(phi - 0.45, 0.16))

            sh_ang = -60.0 + 42.0 * fwd_sh        # [-60 deg (elbow back at ribs) .. -18 deg (forward chest height, clears mustache/face!)]
            mid_ang = 6.0 + 6.0 * fwd_mid         # tucked athletic bend without rising into face
            low_ang = 8.0 + 6.0 * fwd_low
            hnd_ang = 4.0 + 3.0 * fwd_hnd

            jog_rot[0].append({"time": t, "angle": round(sh_ang, 3)})
            jog_rot[1].append({"time": t, "angle": round(mid_ang, 3)})
            jog_rot[2].append({"time": t, "angle": round(low_ang, 3)})
            jog_rot[3].append({"time": t, "angle": round(hnd_ang, 3)})

            ang_a = arot0 + sh_ang
            rad_a = math.radians(ang_a)
            ca_a, sa_a = math.cos(rad_a), math.sin(rad_a)
            px_l = ax0 + al2 * ca_a - pe2 * sa_a
            py_l = ay0 + al2 * sa_a + pe2 * ca_a
            rot_delta = ka._wrap_deg(ang_a - pb_rot)
            if prev_pr is not None:
                rot_delta = prev_pr + ka._wrap_deg(rot_delta - prev_pr)
            prev_pr = rot_delta
            patch_tr.append({"time": t, "x": round(px_l - pb_x, 3), "y": round(py_l - pb_y, 3)})
            patch_rot.append({"time": t, "angle": round(rot_delta, 3)})

        for seg_i, bn in enumerate(p2_bns):
            anim["bones"][bn] = {"rotate": jog_rot[seg_i]}
        patch_tr[-1] = dict(patch_tr[0], time=round(T, 4))
        patch_rot[-1] = dict(patch_rot[0], time=round(T, 4))
        anim["bones"][patch_bn] = {"translate": patch_tr, "rotate": patch_rot}
    else:
        # True FK Meet-Halfway 50/50 (p1_arm_near <-> p2_arm_near)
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
                    if "scale_dx" in kinds:
                        dd["scale_x"] = dd.get("scale_x", 1.0) + w * kinds["scale_dx"]
            return d

        for k, ph in enumerate(("p1", "p2")):
            t0 = k * half
            samples = [(i / n_steps, eval_arm_corrected(ph, i / n_steps)) for i in range(n_steps + 1)]
            bns = ch_arms[ph]["arm_near"]
            for idx, bn in enumerate(bns):
                rot_keys, tr_keys, sc_keys = [], [], []
                for u, d in samples:
                    t = round(t0 + u * half, 4)
                    dd = d.get(bn, {})
                    rot_keys.append({"time": t, "angle": round(float(dd.get("rotate", 0.0)), 3)})
                    if idx == 0:
                        tx, ty = dd.get("translate", (0.0, 0.0))
                        tr_keys.append({"time": t, "x": round(float(tx), 3), "y": round(float(ty), 3)})
                        sx = float(dd.get("scale_x", 1.0))
                        sc_keys.append({"time": t, "x": round(sx, 4), "y": round(math.sqrt(max(0.1, sx)), 4)})
                if k == 0:
                    rot_keys.append(dict(rot_keys[0], time=round(T, 4)))
                    if idx == 0:
                        tr_keys.append(dict(tr_keys[0], time=round(T, 4)))
                        sc_keys.append(dict(sc_keys[0], time=round(T, 4)))
                else:
                    rot_keys.insert(0, dict(rot_keys[-1], time=0.0))
                    if idx == 0:
                        tr_keys.insert(0, dict(tr_keys[-1], time=0.0))
                        sc_keys.insert(0, dict(sc_keys[-1], time=0.0))
                anim["bones"][bn] = {"rotate": rot_keys}
                if idx == 0:
                    anim["bones"][bn]["translate"] = tr_keys
                    anim["bones"][bn]["scale"] = sc_keys

        # Dedicated sleeve patch (`{rig}_patch`): glides smoothly along the exact lateral side
        # of the upper shoulder between p1_arm_near's and p2_arm_near's painted shoulder centers,
        # meeting at exact midpoint (al_mid, pe_mid) at BOTH swaps -> 0.000 px jump!
        al_mid = 0.5 * (al1 + al2)
        pe_mid = 0.5 * (pe1 + pe2)

        patch_tr, patch_rot = [], []
        prev_pr = None
        for k, ph in enumerate(("p1", "p2")):
            t0 = k * half
            arm0_bn = ch_arms[ph]["arm_near"][0]
            arm0_b = bones_by_name[arm0_bn]
            ax0, ay0, arot0 = arm0_b.get("x", 0.0), arm0_b.get("y", 0.0), arm0_b.get("rotation", 0.0)
            al_ph, pe_ph = (al1, pe1) if ph == "p1" else (al2, pe2)
            start_step = 0 if k == 0 else 1
            for step in range(start_step, n_steps + 1):
                u = step / n_steps
                t = round(t0 + u * half, 4)
                # w_mid = 1 at swaps (u=0, u=1), 0 at phase peak (u=0.5)
                w_mid = 0.5 * (1.0 + math.cos(2.0 * math.pi * u))
                al_cur = al_ph * (1.0 - w_mid) + al_mid * w_mid
                pe_cur = pe_ph * (1.0 - w_mid) + pe_mid * w_mid

                dd = eval_arm_corrected(ph, u).get(arm0_bn, {})
                dtx, dty = dd.get("translate", (0.0, 0.0))
                drot = dd.get("rotate", 0.0)
                dsx = float(dd.get("scale_x", 1.0))
                cx_a = ax0 + dtx
                cy_a = ay0 + dty
                ang_a = arot0 + drot
                rad_a = math.radians(ang_a)
                ca_a, sa_a = math.cos(rad_a), math.sin(rad_a)
                # Local bone +X = (ca_a, sa_a), +Y (normal, pointing right/inward) = (-sa_a, ca_a)
                px_l = cx_a + (al_cur * dsx) * ca_a - pe_cur * sa_a
                py_l = cy_a + (al_cur * dsx) * sa_a + pe_cur * ca_a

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
    #   u_full = 0.25 (phase_1 peak: leg_near fwd, arm_near back) -> native FORWARD pump!
    #   u_full = 0.75 (phase_2 peak: leg_far fwd, arm_near fwd)   -> back-swing (compact for jogger, full for fat/fit)
    far_bns = chain_names("p1_arm_far")
    chest_bind_w = bind_world_angle(f"{rig}_chest")
    far_bind_w = bind_world_angle(far_bns[0])
    if is_jogger:
        # Athletic jogger far-arm: natural shoulder-height forward pump (matching pol_fit),
        # compact backward drive behind ribs (never dropping into chest/medal!)
        far_fwd_deg = 0.0
        far_sweep_deg = -78.0
        far_mid_base, far_low_base, far_hnd_base = 8.0, 8.0, 4.0
        far_mid_amp, far_low_amp, far_hnd_amp = -12.0, -10.0, -6.0
        retract_x = -56.0
        retract_y = 14.0
    else:
        # CW sweep from native forward (-24..-34 deg) down through -90 deg to -168 deg behind back
        far_fwd_deg = 0.0
        far_sweep_deg = -abs(ka._wrap_deg(far_bind_w - (-168.0)))
        far_mid_base, far_low_base, far_hnd_base = 0.0, 0.0, 0.0
        far_mid_amp, far_low_amp, far_hnd_amp = -26.0, -20.0, -14.0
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
        # phi = 0 at u_full=0.25 (native forward), phi = pi at u_full=0.75 (back-swing)
        phi = 2.0 * math.pi * u_full - 0.5 * math.pi
        back_sh = 0.5 * (1.0 - ka._eased_cos(phi, 0.22))
        back_mid = 0.5 * (1.0 - ka._eased_cos(phi - 0.22, 0.22))
        back_low = 0.5 * (1.0 - ka._eased_cos(phi - 0.36, 0.22))
        back_hnd = 0.5 * (1.0 - ka._eased_cos(phi - 0.48, 0.22))

        far_rot_lists[0].append({"time": t, "angle": round(far_fwd_deg + far_sweep_deg * back_sh, 3)})
        far_rot_lists[1].append({"time": t, "angle": round(far_mid_base + far_mid_amp * back_mid, 3)})
        far_rot_lists[2].append({"time": t, "angle": round(far_low_base + far_low_amp * back_low, 3)})
        far_rot_lists[3].append({"time": t, "angle": round(far_hnd_base + far_hnd_amp * back_hnd, 3)})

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
    # 3. Grounded body bounce + Kep-style Boxy Disney squash/stretch + head/hat/medal secondary
    # ------------------------------------------------------------------
    # Ported from Kep's `_apply_boxy_run_hop` (`kep_animations.py`):
    #   - Cushioned C2 `sin^2` squash at ground contact (u_step around 0, contact=0.28)
    #   - Ballistic parabolic flight arc (`(4f(1-f))^0.85`) with takeoff/landing ramp
    #   - Volume-preserving stretch (`sx = 1/sy`) on push-off + inertial chest/head/hat/prop squash
    # Use 64 samples/cycle (matching Kep's 32/step) so the crisp contact squash is silky C2 smooth!
    times = [round(T * i / 64, 4) for i in range(65)]
    pass_y = min(foot_low_y.get(0.0, 0.0), foot_low_y.get(round(half, 4), 0.0))

    if rig == "pol_fat":
        sq_amp, st_amp, br_amp, h_bounce = 0.068, 0.042, 0.030, 42.0
    elif rig == "pol_fit":
        sq_amp, st_amp, br_amp, h_bounce = 0.060, 0.038, 0.024, 43.0
    else:
        sq_amp, st_amp, br_amp, h_bounce = 0.058, 0.042, 0.022, 45.0
    contact_frac = 0.28

    def _sstep_loc(x):
        x = max(0.0, min(1.0, x))
        return x * x * (3.0 - 2.0 * x)

    def _boxy_hop_eval(u_cycle):
        """Evaluate Kep-style Boxy hop (y_px, sy) at full-cycle phase u_cycle in [0, 1)."""
        u_step = (2.0 * u_cycle) % 1.0
        c = contact_frac * 0.5
        if u_step < c or u_step > 1.0 - c:
            p = ((u_step + c) % 1.0) / (2.0 * c)
            s2_c = math.sin(math.pi * p) ** 2
            return -3.5 * s2_c, 1.0 - sq_amp * s2_c
        f = (u_step - c) / (1.0 - 2.0 * c)
        parab = max(0.0, 4.0 * f * (1.0 - f))
        edge = _sstep_loc(f / 0.14) * _sstep_loc((1.0 - f) / 0.14)
        y_air = h_bounce * (parab ** 0.85) * (0.25 + 0.75 * edge)
        ramp = _sstep_loc(min(f, 1.0 - f) / 0.16)
        sy_air = 1.0 + ramp * (
            st_amp * (1.0 - 2.0 * f) ** 2 if f < 0.5 else 0.45 * st_amp * (2.0 * f - 1.0) ** 2
        )
        return y_air, sy_air

    body_tr, body_rot, body_sc = [], [], []
    breath_sc = []
    chest_rot, neck_rot, head_rot, head_sc, hat_rot, hat_tr, hat_sc = [], [], [], [], [], [], []
    prop_sc = []
    hh_mid_rot = []
    medal_rot, medal_mid_rot, medal_disc_rot = [], [], []

    for t in times:
        u = (t / T) % 1.0
        s2 = math.sin(4.0 * math.pi * u)
        c2 = math.cos(4.0 * math.pi * u)
        c1 = math.cos(2.0 * math.pi * u)
        s1 = math.sin(2.0 * math.pi * u)

        # Kep-style ballistic hop + C2 ground contact squash & push-off stretch
        # NOTE: body/breath/head/hat bones point UPWARD (world_rot ~70..90 deg), so local +X is vertical height
        # and local +Y is horizontal width! Thus vertical squash/stretch puts vert_scale on `x` and `1/vert_scale` on `y`.
        # Pockets/radio/buckle have world_rot ~0 deg (+Y is up), so they put `1/vert_scale` on `x` and `vert_scale` on `y`.
        by, b_sy = _boxy_hop_eval(u)
        bx = 4.0 * s2
        body_tr.append({"time": t, "x": round(bx, 2), "y": round(by, 2)})
        body_rot.append({"time": t, "angle": round(cfg["lean"] + 3.0 * s2, 2)})
        body_sc.append({"time": t, "x": round(b_sy, 4), "y": round(1.0 / b_sy, 4)})

        # Inertial chest/belly squash & stretch with slight phase lag (matching Kep's `run_fast_chest`)
        sy = 1.0 - br_amp * math.cos(4.0 * math.pi * u - 0.35)
        breath_sc.append({"time": t, "x": round(sy, 4), "y": round(1.0 / sy, 4)})

        # Uniform pockets/radio/buckle follow combined torso squash/stretch cleanly (world_rot=0 -> +Y is up)
        p_sy = 1.0 + 0.85 * (b_sy * sy - 1.0)
        prop_sc.append({"time": t, "x": round(1.0 / p_sy, 4), "y": round(p_sy, 4)})

        # Head + modular face inherit softer inertial squash & stretch (local +X is up)
        _, h_raw_sy = _boxy_hop_eval((u - 0.035) % 1.0)
        h_sy = 1.0 + 0.55 * (h_raw_sy - 1.0)
        head_sc.append({"time": t, "x": round(h_sy, 4), "y": round(1.0 / h_sy, 4)})

        # Hat springy squash & stretch (local +X is up; more restrained when held down by hand)
        _, hat_raw_sy = _boxy_hop_eval((u - 0.06) % 1.0)
        hat_sy = 1.0 + (0.32 if hold_hat else 0.48) * (hat_raw_sy - 1.0)
        hat_sc.append({"time": t, "x": round(hat_sy, 4), "y": round(1.0 / hat_sy, 4)})

        chest_rot.append({"time": t, "angle": 0.0})
        neck_rot.append({"time": t, "angle": 0.0})
        head_rot.append({"time": t, "angle": round(-cfg["lean"] * 0.55 - 2.6 * math.sin(4.0 * math.pi * u - 0.45), 2)})
        if hold_hat:
            # Hand actively presses cap down onto head -> 7x less wobble and seated -1.5px lower!
            hat_rot.append({"time": t, "angle": round(-0.65 * math.sin(4.0 * math.pi * u - 0.85), 2)})
            hat_tr.append({"time": t, "x": 0.0, "y": round(-1.5 + 0.35 * math.sin(4.0 * math.pi * u - 0.75), 2)})
            hh_mid_rot.append({"time": t, "angle": round(2.4 * math.sin(4.0 * math.pi * u - 0.30), 2)})
        else:
            # Free cap bounces & wobbles noticeably with each stride
            hat_rot.append({"time": t, "angle": round(-5.2 * math.sin(4.0 * math.pi * u - 0.85), 2)})
            hat_tr.append({"time": t, "x": 0.0, "y": round(3.0 * 0.5 * (1.0 - math.cos(4.0 * math.pi * u - 0.75)), 2)})
        if cfg["has_medal"]:
            # Soft-cloth ribbon + heavy medallion disc coupled pendulum wave with progressive phase lag:
            # top ribbon barely moves (anchored to chest), mid ribbon bends, bottom disc whips freely!
            medal_rot.append({"time": t, "angle": round(5.5 * math.sin(4.0 * math.pi * u - 0.35) + 1.5 * s1, 2)})
            medal_mid_rot.append({"time": t, "angle": round(14.5 * math.sin(4.0 * math.pi * u - 0.90) + 3.5 * math.sin(2.0 * math.pi * u - 0.45), 2)})
            medal_disc_rot.append({"time": t, "angle": round(18.0 * math.sin(4.0 * math.pi * u - 1.45) + 4.5 * math.sin(2.0 * math.pi * u - 0.80), 2)})

    anim["bones"][f"{rig}_body"] = {"translate": body_tr, "rotate": body_rot, "scale": body_sc}
    anim["bones"][f"{rig}_breath"] = {"scale": breath_sc}
    anim["bones"][f"{rig}_chest"] = {"rotate": chest_rot}
    anim["bones"][f"{rig}_neck"] = {"rotate": neck_rot}
    anim["bones"][f"{rig}_head"] = {"rotate": head_rot, "scale": head_sc}
    anim["bones"][f"{rig}_hat"] = {"rotate": hat_rot, "translate": hat_tr, "scale": hat_sc}
    for p_key in ("pocket_chest", "pocket_lower", "radio", "buckle"):
        p_bn = f"{rig}_{p_key}"
        if p_bn in bones_by_name:
            anim["bones"][p_bn] = {"scale": copy.deepcopy(prop_sc)}
    if hold_hat and has_hh:
        anim["bones"][f"{rig}_arm_far_hat_mid"] = {"rotate": hh_mid_rot}
    if cfg["has_medal"]:
        anim["bones"][f"{rig}_medal"] = {"rotate": medal_rot}
        anim["bones"][f"{rig}_medal_mid"] = {"rotate": medal_mid_rot}
        anim["bones"][f"{rig}_medal_disc"] = {"rotate": medal_disc_rot}

    # 4. Exact mesh-based ground alignment: shift `{rig}_body` translate.y so the lowest
    #    actual shoe mesh vertex across the full cycle touches y = +1.0 px (same ground as Kep!).
    def _sample_num_tl(tl, t, key, default=0.0):
        if not tl:
            return default
        if t <= tl[0]["time"]:
            return float(tl[0].get(key, default))
        if t >= tl[-1]["time"]:
            return float(tl[-1].get(key, default))
        for idx in range(len(tl) - 1):
            k0, k1 = tl[idx], tl[idx + 1]
            if k0["time"] <= t <= k1["time"]:
                dt = k1["time"] - k0["time"]
                a = (t - k0["time"]) / dt if dt > 1e-9 else 0.0
                v0, v1 = float(k0.get(key, default)), float(k1.get(key, default))
                if key == "angle":
                    return v0 + ((v1 - v0 + 180.0) % 360.0 - 180.0) * a
                return v0 + (v1 - v0) * a
        return default

    TARGET_HAT_TOP_AVG = round(867.0 * (TEX_SCALE / 0.642), 1)  # Scales with TEX_SCALE (~965.6 px at 0.715, matching Kep run/stand)
    skin_atts = skel["skins"][0]["attachments"]
    rig_leg_slots = [
        s for s in skel["slots"]
        if s["name"].startswith(f"{rig}_s_") and "_leg_" in s["name"]
    ]
    hat_slot = next((s for s in skel["slots"] if s["name"] == f"{rig}_s_hat"), None)
    hat_att = list(skin_atts[hat_slot["name"]].values())[0] if hat_slot else None
    bones_list = skel["bones"]

    def _eval_cycle_bounds():
        min_y = 1e9
        hat_tops = []
        hip_ys = []
        for t in times:
            W_all = {}
            for b in bones_list:
                bn = b["name"]
                if bn != "root" and not bn.startswith(f"{rig}"):
                    continue
                bt = anim["bones"].get(bn, {})
                tx = _sample_num_tl(bt.get("translate"), t, "x", 0.0)
                ty = _sample_num_tl(bt.get("translate"), t, "y", 0.0)
                rot = _sample_num_tl(bt.get("rotate"), t, "angle", 0.0)
                sx = _sample_num_tl(bt.get("scale"), t, "x", 1.0)
                sy = _sample_num_tl(bt.get("scale"), t, "y", 1.0)
                lx, ly = b.get("x", 0.0) + tx, b.get("y", 0.0) + ty
                lr = math.radians(b.get("rotation", 0.0) + rot)
                lsx, lsy = b.get("scaleX", 1.0) * sx, b.get("scaleY", 1.0) * sy
                cr, sr = math.cos(lr), math.sin(lr)
                la, lb, lc, ld = cr * lsx, -sr * lsy, sr * lsx, cr * lsy
                p = b.get("parent")
                if p is None or p not in W_all:
                    W_all[bn] = (la, lb, lc, ld, lx, ly)
                else:
                    pa, pb, pc, pd, pwx, pwy = W_all[p]
                    if b.get("transform") == "noScale":
                        psx = math.hypot(pa, pc) or 1.0
                        psy = math.hypot(pb, pd) or 1.0
                        pa2, pc2 = pa / psx, pc / psx
                        pb2, pd2 = pb / psy, pd / psy
                        W_all[bn] = (
                            pa2 * la + pb2 * lc, pa2 * lb + pb2 * ld,
                            pc2 * la + pd2 * lc, pc2 * lb + pd2 * ld,
                            pa * lx + pb * ly + pwx, pc * lx + pd * ly + pwy,
                        )
                    else:
                        W_all[bn] = (
                            pa * la + pb * lc, pa * lb + pb * ld,
                            pc * la + pd * lc, pc * lb + pd * ld,
                            pa * lx + pb * ly + pwx, pc * lx + pd * ly + pwy,
                        )
            if f"{rig}_body" in W_all:
                hip_ys.append(W_all[f"{rig}_body"][5])
            if hat_slot and hat_att and hat_slot["bone"] in W_all:
                ax, ay = hat_att.get("x", 0.0), hat_att.get("y", 0.0)
                ar = math.radians(hat_att.get("rotation", 0.0))
                aw, ah = hat_att.get("width", 0.0) * 0.5, hat_att.get("height", 0.0) * 0.5
                ca_h, sa_h = math.cos(ar), math.sin(ar)
                _, _, wc_h, wd_h, _, wy_h = W_all[hat_slot["bone"]]
                ht_max = max(
                    wc_h * (ax + ca_h * dx - sa_h * dy) + wd_h * (ay + sa_h * dx + ca_h * dy) + wy_h
                    for dx, dy in ((-aw, -ah), (aw, -ah), (aw, ah), (-aw, ah))
                )
                hat_tops.append(ht_max)
            for s in rig_leg_slots:
                sn = s["name"]
                stl = anim["slots"].get(sn, {}).get("attachment")
                att_name = None
                if stl:
                    for kf in stl:
                        if kf["time"] <= t + 1e-6:
                            att_name = kf.get("name")
                        else:
                            break
                if not att_name:
                    continue
                att = skin_atts.get(sn, {}).get(att_name)
                if not att or att.get("type") != "mesh":
                    continue
                verts, uvs = att["vertices"], att["uvs"]
                if len(verts) == len(uvs):
                    _, _, wc, wd, _, wy = W_all[s["bone"]]
                    for vi in range(0, len(verts), 2):
                        py = wc * verts[vi] + wd * verts[vi + 1] + wy
                        if py < min_y:
                            min_y = py
                else:
                    vi = 0
                    for _ in range(len(uvs) // 2):
                        cnt = int(verts[vi]); vi += 1
                        py = 0.0
                        for _ in range(cnt):
                            bi = int(verts[vi]); vx = verts[vi + 1]; vy = verts[vi + 2]; w = verts[vi + 3]; vi += 4
                            _, _, wc, wd, _, wy = W_all[bones_list[bi]["name"]]
                            py += (wc * vx + wd * vy + wy) * w
                        if py < min_y:
                            min_y = py
        avg_hat = (sum(hat_tops) / len(hat_tops)) if hat_tops else TARGET_HAT_TOP_AVG
        avg_hip = (sum(hip_ys) / len(hip_ys)) if hip_ys else 300.0
        return min_y, avg_hat, avg_hip

    # 4a. Lock identical hat/head height across all 3 stages
    _, cur_hat_avg, _ = _eval_cycle_bounds()
    hat_lift = round(TARGET_HAT_TOP_AVG - cur_hat_avg, 2)
    for kf in anim["bones"][f"{rig}_body"]["translate"]:
        kf["y"] = round(kf["y"] + hat_lift, 2)

    # 4b. Fine-tune leg root scale so lowest shoe vertex touches exact KEP_GROUND_Y while keeping head level fixed
    leg_root_bns = [f"{rig}_{c}" for c in ("p1_leg_far", "p1_leg_near", "p2_leg_far", "p2_leg_near")]
    for _ in range(4):
        actual_min_y, _, avg_hip = _eval_cycle_bounds()
        if actual_min_y >= 1e8 or abs(actual_min_y - KEP_GROUND_Y) < 0.25:
            break
        cur_span = max(40.0, avg_hip - actual_min_y)
        tgt_span = max(40.0, avg_hip - KEP_GROUND_Y)
        factor = max(0.88, min(1.12, tgt_span / cur_span))
        for lbn in leg_root_bns:
            bt = anim["bones"].setdefault(lbn, {})
            if "scale" in bt and bt["scale"]:
                for kf in bt["scale"]:
                    kf["x"] = round(float(kf.get("x", 1.0)) * factor, 4)
                    kf["y"] = round(float(kf.get("y", 1.0)) * factor, 4)
            else:
                bt["scale"] = [{"time": 0.0, "x": round(factor, 4), "y": round(factor, 4)}]

    # 5. Animated sweat drops for stage1_fat (`pol_fat`): dripping, falling, and parabolic splashing!
    if rig == "pol_fat":
        bones_by_name = {b["name"]: b for b in bones_list}
        # Exact setup world rotation of `pol_fat_head` for parent-space translate projection
        head_ang = 0.0
        cur_bn = f"{rig}_head"
        while cur_bn and cur_bn in bones_by_name:
            head_ang += float(bones_by_name[cur_bn].get("rotation", 0.0))
            cur_bn = bones_by_name[cur_bn].get("parent")
        ca_h = math.cos(math.radians(head_ang))
        sa_h = math.sin(math.radians(head_ang))

        for s_key, p_kind, s_att, _fx, _fy, mode, phase_off, active_end in FAT_SWEAT_SPECS:
            s_bn = f"{rig}_{s_key}"
            s_sn = f"{rig}_s_{s_key}"
            if s_bn not in bones_by_name:
                continue

            # Launch bounce height at the moment this drop spawns (for rig-parented flying drops)
            launch_flight = 0.5 * (1.0 - math.cos(4.0 * math.pi * phase_off))
            launch_by = hat_lift + cfg["bounce"] * launch_flight
            mid_reset = 0.5 * (active_end + 1.0)

            tr_list, rot_list, sc_list, col_list = [], [], [], []
            for t in times:
                u = (t / T) % 1.0
                p = (u - phase_off) % 1.0  # local drop phase in [0, 1)

                # Invisible pause/reset zone p in [active_end, 1.0): organic rhythm & glitch-free loop!
                if p >= active_end:
                    if p >= mid_reset:
                        wx, wy, ang = 0.0, (launch_by if p_kind == "rig" else 0.0), 0.0
                    else:
                        wx, wy, ang = (tr_list[-1]["_wx"], tr_list[-1]["_wy"], rot_list[-1]["angle"]) if tr_list else (0.0, 0.0, 0.0)
                    sx, sy, alpha = 0.01, 0.01, 0.0
                else:
                    q = p / active_end  # normalized active progress in [0, 1]
                    fade_in_end = 0.08 if mode == "drip_forehead" else 0.12
                    fade_out_start = 0.82 if mode == "drip_forehead" else 0.76
                    if q < fade_in_end:
                        alpha = q / fade_in_end
                    elif q > fade_out_start:
                        alpha = max(0.0, (1.0 - q) / (1.0 - fade_out_start))
                    else:
                        alpha = 1.0

                    if mode == "drip_forehead":
                        # Curved contour along upper temple -> outer cheekbone (stays cleanly above lower jaw!)
                        swell = min(1.0, q / 0.14)
                        wx = -10.0 * math.sin(math.pi * 0.80 * q)
                        wy = -48.0 * (q ** 1.2)
                        dvx = -10.0 * math.pi * 0.80 * math.cos(math.pi * 0.80 * q)
                        dvy = -48.0 * 1.2 * (max(0.02, q) ** 0.2)
                        ang = max(-20.0, min(20.0, math.degrees(math.atan2(dvx, -dvy)) * 0.65))
                        sx = max(0.05, (0.30 + 0.78 * swell) * (1.0 - 0.14 * q))
                        sy = max(0.05, (0.30 + 0.78 * swell) * (1.0 + 0.20 * q))
                    elif mode == "drip_cheek":
                        # Starts low on outer jawline, curves inward along rounded chin, then detaches & falls below head!
                        if q < 0.46:
                            qf = q / 0.46
                            wx = 14.0 * (qf ** 1.3)
                            wy = -22.0 * (qf ** 1.15)
                            dvx = 14.0 * 1.3 * (max(0.02, qf) ** 0.3)
                            dvy = -22.0 * 1.15 * (max(0.02, qf) ** 0.15)
                            ang = max(-24.0, min(24.0, math.degrees(math.atan2(dvx, -dvy)) * 0.6))
                            sx = 0.26 + 0.82 * min(1.0, qf / 0.28)
                            sy = 0.26 + 0.82 * min(1.0, qf / 0.28)
                        else:
                            qf = (q - 0.46) / 0.54
                            wx = 14.0 - 12.0 * qf
                            wy = -22.0 - 56.0 * (qf ** 1.85)
                            sx = 1.08 * (1.0 - 0.26 * qf)
                            sy = 1.08 * (1.0 + 0.34 * qf)
                            ang = -10.0 * qf
                    elif mode == "fall_mustache":
                        # Curves outward along rounded right cheek/mustache contour, then falls off!
                        if q < 0.40:
                            qf = q / 0.40
                            wx = 12.0 * math.sin(math.pi * 0.75 * qf)
                            wy = -24.0 * (qf ** 1.25)
                            dvx = 12.0 * math.pi * 0.75 * math.cos(math.pi * 0.75 * qf)
                            dvy = -24.0 * 1.25 * (max(0.02, qf) ** 0.25)
                            ang = max(-22.0, min(22.0, math.degrees(math.atan2(dvx, -dvy)) * 0.6))
                            sx = 0.24 + 0.74 * min(1.0, qf / 0.35)
                            sy = 0.24 + 0.74 * min(1.0, qf / 0.35)
                        else:
                            qf = (q - 0.40) / 0.60
                            wx = 12.0 * math.sin(math.pi * 0.75) + 14.0 * qf
                            wy = -24.0 - 58.0 * (qf ** 1.85)
                            sx = 0.98 * (1.0 - 0.26 * qf)
                            sy = 0.98 * (1.0 + 0.32 * qf)
                            ang = 12.0 * qf
                    elif mode == "fly_back_up":
                        # Strong parabolic outward arc to the LEFT-UP then curving down with gravity!
                        wx = -135.0 * q
                        wy = launch_by + 78.0 * q - 118.0 * (q * q)
                        vx = -135.0
                        vy = 78.0 - 236.0 * q
                        ang = math.degrees(math.atan2(vy, vx))
                        if ang < 0:
                            ang += 360.0
                        env = math.sin(math.pi * min(1.0, q * 0.95 + 0.05))
                        sx = max(0.05, 0.34 + 0.90 * env)
                        sy = max(0.05, 0.34 + 0.58 * env)
                    elif mode == "fly_back_down":
                        # Wide lower parabolic arc to the LEFT (pops slightly up, then arcs strongly down-left!)
                        wx = -148.0 * q
                        wy = launch_by + 38.0 * q - 112.0 * (q * q)
                        vx = -148.0
                        vy = 38.0 - 224.0 * q
                        ang = math.degrees(math.atan2(vy, vx))
                        if ang < 0:
                            ang += 360.0
                        env = math.sin(math.pi * min(1.0, q * 0.95 + 0.05))
                        sx = max(0.05, 0.34 + 0.92 * env)
                        sy = max(0.05, 0.34 + 0.56 * env)
                    else:  # fly_right
                        # Pronounced parabolic outward arc to the RIGHT (pops up-right, then curves down-right!)
                        wx = 118.0 * q
                        wy = launch_by + 68.0 * q - 134.0 * (q * q)
                        vx = 118.0
                        vy = 68.0 - 268.0 * q
                        ang = math.degrees(math.atan2(vy, vx))
                        env = math.sin(math.pi * min(1.0, q * 0.95 + 0.05))
                        sx = max(0.05, 0.32 + 0.86 * env)
                        sy = max(0.05, 0.32 + 0.56 * env)

                if p_kind == "head":
                    lx = ca_h * wx + sa_h * wy
                    ly = -sa_h * wx + ca_h * wy
                else:
                    lx, ly = wx, wy

                tr_list.append({"time": t, "x": round(lx, 2), "y": round(ly, 2), "_wx": wx, "_wy": wy})
                rot_list.append({"time": t, "angle": round(ang, 2)})
                sc_list.append({"time": t, "x": round(sx, 3), "y": round(sy, 3)})
                a_hex = f"{int(round(max(0.0, min(1.0, alpha)) * 255)):02x}"
                col_list.append({"time": t, "color": f"ffffff{a_hex}"})

            # Strip helper keys & ensure exact t=0 == t=T loop closure
            for kf in tr_list:
                kf.pop("_wx", None)
                kf.pop("_wy", None)
            if tr_list:
                tr_list[-1]["x"], tr_list[-1]["y"] = tr_list[0]["x"], tr_list[0]["y"]
                rot_list[-1]["angle"] = rot_list[0]["angle"]
                sc_list[-1]["x"], sc_list[-1]["y"] = sc_list[0]["x"], sc_list[0]["y"]
                col_list[-1]["color"] = col_list[0]["color"]

            anim["bones"][s_bn] = {"translate": tr_list, "rotate": rot_list, "scale": sc_list}
            anim["slots"][s_sn] = {
                "attachment": [{"time": 0.0, "name": s_att}],
                "color": col_list,
            }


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
        if "_s_arm_far_hat_" in sn or "_s_sweat_" in sn or "_s_wm_rind" in sn:
            vis = False
        elif phase_num == 1:
            vis = not ("_s_p2_" in sn)
        else:
            vis = not ("_s_p1_" in sn)
        anim["slots"][sn] = {"attachment": [{"time": 0.0, "name": slot_att[sn] if vis else None}]}

    # Place shared sleeve patch cleanly onto p2_arm_near's exact lateral shoulder spot in static phase_2 pose
    if phase_num == 2:
        bones_by_name = {b["name"]: b for b in skel["bones"]}
        pb = bones_by_name[f"{rig}_patch"]
        a2 = bones_by_name[f"{rig}_p2_arm_near"]
        al2, pe2 = an["patch_offsets"]["p2_arm_near"]
        rad_a = math.radians(a2.get("rotation", 0.0))
        ca_a, sa_a = math.cos(rad_a), math.sin(rad_a)
        px_l = a2.get("x", 0.0) + al2 * ca_a - pe2 * sa_a
        py_l = a2.get("y", 0.0) + al2 * sa_a + pe2 * ca_a
        anim["bones"][f"{rig}_patch"] = {
            "translate": [{"time": 0.0, "x": round(px_l - pb.get("x", 0.0), 3), "y": round(py_l - pb.get("y", 0.0), 3)}],
            "rotate": [{"time": 0.0, "angle": round(ka._wrap_deg(a2.get("rotation", 0.0) - pb.get("rotation", 0.0)), 3)}],
        }
    return anim


def build_hold_hat_overlay_anim(skel, an):
    """Spine Track-1 overlay animation for holding the peaked cap:
    Overrides ONLY the far-arm slots (`p1_arm_far` off, `arm_far_hat_back` + `arm_far_hat_front` on),
    damps `{rig}_hat` wobble, and adds subtle springy elbow flex on `{rig}_arm_far_hat_mid`.
    In Cocos: `skeleton.setAnimation(1, '<rig>_hold_hat', true)` over any running animation!
    """
    rig = an["rig"]
    T = an["cfg"]["T"]
    n_steps = 16
    slot_att = {s["name"]: list(skel["skins"][0]["attachments"][s["name"]].keys())[0] for s in skel["slots"]}
    times = [round(T * i / (2 * n_steps), 4) for i in range(2 * n_steps + 1)]
    hat_rot, hat_tr, mid_rot = [], [], []
    for t in times:
        u = (t / T) % 1.0
        hat_rot.append({"time": t, "angle": round(-0.65 * math.sin(4.0 * math.pi * u - 0.85), 2)})
        hat_tr.append({"time": t, "x": 0.0, "y": round(-1.5 + 0.35 * math.sin(4.0 * math.pi * u - 0.75), 2)})
        mid_rot.append({"time": t, "angle": round(2.4 * math.sin(4.0 * math.pi * u - 0.30), 2)})
    return {
        "bones": {
            f"{rig}_hat": {"rotate": hat_rot, "translate": hat_tr},
            f"{rig}_arm_far_hat_mid": {"rotate": mid_rot},
        },
        "slots": {
            f"{rig}_s_p1_arm_far": {"attachment": [{"time": 0.0, "name": None}]},
            f"{rig}_s_arm_far_hat_back": {"attachment": [{"time": 0.0, "name": slot_att[f"{rig}_s_arm_far_hat_back"]}]},
            f"{rig}_s_arm_far_hat_front": {"attachment": [{"time": 0.0, "name": slot_att[f"{rig}_s_arm_far_hat_front"]}]},
        },
    }


def build_stage_slip_damage_anim(skel, an, base_run_anim, hold_hat=False):
    """Build one-shot realistic watermelon-rind slip-to-run animation (`T_slip = 2.5 * T = 2.10 s`).
    - Starts at t=0 and finishes at t=T_slip 100% identically to `base_run_anim(0.0)` (zero-seam run -> slip -> run).
    - Choreography:
      1) Strong backward slip + one-legged hop (`s = 0.04..0.48`):
         Front leg (`p1_leg_near`) shoots FORWARD & UP off the watermelon rind while the 4 rinds
         (exact Cocos `WatermelonObstacle.png` cluster) scatter & bounce under his boots!
         Torso leans strongly BACKWARD (+33° body + 12° chest), back leg (`p1_leg_far`) hops
         twice under him keeping balance, and BOTH arms reach FORWARD (anatomically bent, NO
         reverse elbow bend!) to pull his center of mass forward. Hat pops high up-back.
      2) Strong forward overcorrection + scramble (`s = 0.48..0.86`):
         Drops front leg back down, swaps seamlessly at `s = 0.48` into rapid catch-up steps
         while torso swings through upright into a deep FORWARD lean (-26° body - 10° chest).
         BOTH arms sweep naturally down past the hips and BACK to brake (strictly anatomical elbows!).
      3) Recovery into run (`s = 0.86..1.00`):
         Gentle upright settle, cap lands squarely back on head, rinds fade out cleanly,
         and all bones return identically to `base_run_anim(0.0)`.
    """
    cfg = an["cfg"]
    rig = an["rig"]
    T = cfg["T"]
    T_slip = 1.94   # 1.94 s (independent of run T=0.84s): calm 0.34s stumble steps -> 0.27s crouch -> 0.20s hop -> 0.46s punchy S&S landing & rebound!
    # Half-cycle schedule (4 half-cycles: p1->p2->p1->p2 -> ends at p2(1.0)==run(0.0)!):
    #   h_i 0 (p1): s = 0.0000 -> 0.1742 (0.338s: hit rinds -> natural forward stumble step)
    #   h_i 1 (p2): s = 0.1742 -> 0.3485 (0.338s: catch step pitching forward)
    #   h_i 2 (p1): s = 0.3485 -> 0.5232 (0.338s: transitions through upright into backward slip)
    #   h_i 3 (p2): s = 0.5232 -> 1.0000 (0.925s: 0.27s slip+crouch -> 0.20s low hop -> 0.46s weighty S&S dip & elastic rebound into run(0.0)!)
    HALF_BOUNDS = [0.0000, 0.1742, 0.3485, 0.5232, 1.0000]
    HALF_STEPS = [12, 12, 12, 56]
    N_HALVES = len(HALF_BOUNDS) - 1   # 4 half-cycles = exact p1->p2->p1->p2 -> ends at p2(1.0)==run(0.0)!
    is_jogger = (rig == "pol_marathon")
    bump = ka._stumble_bump
    bones_list = skel["bones"]
    bones_by_name = {b["name"]: b for b in bones_list}
    skin_atts = skel["skins"][0]["attachments"]
    slot_att = {s["name"]: list(skin_atts[s["name"]].keys())[0] for s in skel["slots"]}

    def _sstep(x):
        x = max(0.0, min(1.0, x))
        return x * x * (3.0 - 2.0 * x)

    def _sample_tl(tl, t_val, key, default=0.0):
        if not tl:
            return default
        if t_val <= tl[0]["time"]:
            return float(tl[0].get(key, default))
        if t_val >= tl[-1]["time"]:
            return float(tl[-1].get(key, default))
        for idx in range(len(tl) - 1):
            k0, k1 = tl[idx], tl[idx + 1]
            if k0["time"] <= t_val <= k1["time"]:
                dt = k1["time"] - k0["time"]
                a = (t_val - k0["time"]) / dt if dt > 1e-9 else 0.0
                v0, v1 = float(k0.get(key, default)), float(k1.get(key, default))
                if key == "angle":
                    return v0 + ((v1 - v0 + 180.0) % 360.0 - 180.0) * a
                return v0 + (v1 - v0) * a
        return default

    def _bind_world_angle(bname):
        ang = 0.0
        cur = bname
        while cur and cur != "root":
            b = bones_by_name[cur]
            ang += float(b.get("rotation", 0.0))
            cur = b.get("parent")
        return ang

    def _unwrap_near(angle_deg, ref_deg):
        return ref_deg + ka._wrap_deg(angle_deg - ref_deg)

    def _clamp_arm_flex(bname, delta_deg, min_tot, max_tot):
        """Strict anatomical hinge clamp: prevents forearm/wrist from EVER hyperextending (< min_tot)."""
        bind_r = float(bones_by_name[bname].get("rotation", 0.0))
        tot = max(min_tot, min(max_tot, bind_r + delta_deg))
        return tot - bind_r

    def _w_arm(s):
        if s <= 0.018 or s >= 0.84:
            return 0.0
        if s < 0.092:
            return _sstep((s - 0.018) / 0.074)
        if s <= 0.70:
            return 1.0
        return 1.0 - _sstep((s - 0.70) / 0.14)

    def _snap(s, a, p, b, pw=2.0):
        """Crisp elastic whip bell: sin(pi/2 * u)^pw with pw>=1.8 gives a TIGHT peak turnaround (no flat slow-mo plateau!) and brisk acceleration through tilts."""
        if s <= a or s >= b:
            return 0.0
        if s < p:
            u = (s - a) / max(1e-9, p - a)
        else:
            u = (b - s) / max(1e-9, b - p)
        return (math.sin(0.5 * math.pi * u)) ** pw

    # Signed balance curve: -1 = leaning FORWARD (arms BACK), +1 = leaning BACK (arms FORWARD)
    def _balance_sway(s):
        return (
            -1.0 * _snap(s, 0.009, 0.174, 0.404, 2.0)
            + 1.0 * _snap(s, 0.358, 0.569, 0.752, 2.0)
        )

    # Build keyframe grid with exact swap times at HALF_BOUNDS
    kf_meta = []
    for h_i in range(N_HALVES):
        s0, s1 = HALF_BOUNDS[h_i], HALF_BOUNDS[h_i + 1]
        n_st = HALF_STEPS[h_i]
        start_step = 0 if h_i == 0 else 1
        for st in range(start_step, n_st + 1):
            u_h = st / n_st
            s_k = s0 + (s1 - s0) * u_h
            t_k = round(s_k * T_slip, 4)
            kf_meta.append((h_i, u_h, s_k, t_k))
    kf_meta[0] = (0, 0.0, 0.0, 0.0)
    kf_meta[-1] = (N_HALVES - 1, 1.0, 1.0, T_slip)

    anim = {"bones": {}, "slots": {}}
    base_bones = base_run_anim["bones"]
    base_slots = base_run_anim["slots"]
    if rig in base_bones:
        anim["bones"][rig] = copy.deepcopy(base_bones[rig])
    for sn, stl in base_slots.items():
        if not sn.startswith(f"{rig}_s_"):
            anim["slots"][sn] = copy.deepcopy(stl)

    leg_p1_slots = {f"{rig}_s_p1_leg_far", f"{rig}_s_p1_leg_near"}
    leg_p2_slots = {f"{rig}_s_p2_leg_far", f"{rig}_s_p2_leg_near"}
    arm_p1_slot = f"{rig}_s_p1_arm_near"
    arm_p2_slot = f"{rig}_s_p2_arm_near"
    for sn, stl in base_slots.items():
        if not sn.startswith(f"{rig}_s_"):
            continue
        if sn in leg_p1_slots or sn in leg_p2_slots or sn in (arm_p1_slot, arm_p2_slot):
            continue
        if "_s_sweat_" in sn or "_s_wm_rind" in sn:
            continue
        anim["slots"][sn] = copy.deepcopy(stl)

    # Swap ONLY the separate facial-features slot `{rig}_s_face` to `pol_face_slip` during the slip/hop/impact phases (s = 0.018..0.86),
    # returning to the default face as he springs back up into run(0.0)!
    face_slot = f"{rig}_s_face"
    if "pol_face_slip" in skin_atts.get(face_slot, {}):
        anim["slots"][face_slot] = {"attachment": [
            {"time": 0.0, "name": slot_att[face_slot]},
            {"time": round(0.018 * T_slip, 4), "name": "pol_face_slip"},
            {"time": round(0.86 * T_slip, 4), "name": slot_att[face_slot]},
        ]}

    # Near arm stays continuously on its t=0 attachment so it swings smoothly forward -> down -> back
    if is_jogger:
        anim["slots"][arm_p1_slot] = {"attachment": [{"time": 0.0, "name": None}]}
        anim["slots"][arm_p2_slot] = {"attachment": [{"time": 0.0, "name": slot_att[arm_p2_slot]}]}
    else:
        anim["slots"][arm_p1_slot] = {"attachment": [{"time": 0.0, "name": slot_att[arm_p1_slot]}]}
        anim["slots"][arm_p2_slot] = {"attachment": [{"time": 0.0, "name": None}]}

    # Exact leg attachment swaps at HALF_BOUNDS (0.00, 0.48, 0.60, 0.72, 0.84, 0.92, 1.00)
    p1_att_keys, p2_att_keys = [], []
    for h_i, s_sw in enumerate(HALF_BOUNDS):
        t_sw = round(s_sw * T_slip, 4)
        is_p1 = (h_i % 2 == 0)
        p1_att_keys.append((t_sw, is_p1))
        p2_att_keys.append((t_sw, not is_p1))
    for sn in leg_p1_slots:
        anim["slots"][sn] = {"attachment": [
            {"time": t_sw, "name": (slot_att[sn] if on else None)} for t_sw, on in p1_att_keys
        ]}
    for sn in leg_p2_slots:
        anim["slots"][sn] = {"attachment": [
            {"time": t_sw, "name": (slot_att[sn] if on else None)} for t_sw, on in p2_att_keys
        ]}

    # ------------------------------------------------------------------
    # 2. Forward stumble FIRST -> BIG backward slip on NEAR leg ->
    #    airborne hop -> DIRECT heavy landing on FAR leg (`p2_leg_far`) -> run!
    #    Keep `chest` rigidly locked to `breath` (0.0 deg, just like run) so torso/epaulette
    #    and shoulders (`p1/p2_arm_near`, `p1_arm_far`) NEVER shear or detach at the shoulder!
    # ------------------------------------------------------------------
    def _body_pitch_delta(s):
        return (
            -24.0 * _snap(s, 0.009, 0.174, 0.404, 2.0)   # Beat 1: readable forward stumble whip
            + 26.0 * _snap(s, 0.358, 0.569, 0.752, 2.0)  # Beat 2: balanced backward slip lean over planted near foot
            - 9.5 * _snap(s, 0.735, 0.835, 0.985, 1.5)   # Beat 3: weighty landing catch nod -> elastic rise into run(0.0)
        )

    def _chest_pitch_delta(s):
        return 0.0

    # Mass-realistic ballistic parabola hop off the NEAR leg landing DIRECTLY onto the FAR leg (`s = 0.757..0.766`):
    # Heavier policeman (`pol_fat`) barely clears the ground (heavy stumble-hop); leaner stages hop slightly higher!
    def _parabola(s, a, b):
        if s <= a or s >= b:
            return 0.0
        u = (s - a) / max(1e-9, b - a)
        return 4.0 * u * (1.0 - u)

    hop_amp_by_rig = {"pol_fat": 26.0, "pol_fit": 40.0, "pol_marathon": 54.0}
    hop_win_by_rig = {"pol_fat": (0.656, 0.757), "pol_fit": (0.651, 0.762), "pol_marathon": (0.647, 0.766)}
    hop_amp = hop_amp_by_rig.get(rig, 40.0)
    hop_a, hop_b = hop_win_by_rig.get(rig, (0.651, 0.762))

    def _hop_y(s):
        return (
            hop_amp * _parabola(s, hop_a, hop_b)    # True gravity parabola (explosive takeoff, heavy gravity drop — zero float!)
            - 30.0 * bump(s, 0.523, 0.615, 0.665)   # Coiled crouch dip right before takeoff!
        )

    base_body_tr = base_bones[f"{rig}_body"]["translate"]
    base_body_rot = base_bones[f"{rig}_body"]["rotate"]
    base_body_sc = base_bones[f"{rig}_body"]["scale"]
    base_breath_sc = base_bones[f"{rig}_breath"]["scale"]
    base_head_rot = base_bones[f"{rig}_head"]["rotate"]
    base_head_sc = base_bones[f"{rig}_head"].get("scale")
    base_hat_rot = base_bones[f"{rig}_hat"]["rotate"]
    base_hat_tr = base_bones[f"{rig}_hat"]["translate"]
    base_hat_sc = base_bones[f"{rig}_hat"].get("scale")

    body_y0 = float(base_body_tr[0]["y"])
    body_tr, body_rot, body_sc = [], [], []
    breath_sc = []
    chest_rot, neck_rot, head_rot, head_sc, hat_rot, hat_tr, hat_sc = [], [], [], [], [], [], []
    prop_sc = []
    hh_mid_rot = []
    medal_rot, medal_mid_rot, medal_disc_rot = [], [], []

    body_rot_vals = []
    chest_rot_vals = []
    head_bind_w = _bind_world_angle(f"{rig}_head")
    chest_bind_w = _bind_world_angle(f"{rig}_chest")

    t_run_vals = []
    u_eff_vals = []
    for h_i, u_h, s_k, t_k in kf_meta:
        is_p1 = (h_i % 2 == 0)
        # In extended p2 (`h_i == 3`): advance smoothly past mid-air split straight into the planted-far-leg
        # recovery phase (`u_eff >= 0.72` by s=0.68 -> 1.00 at s=1.00) so landing flows DIRECTLY into run(0.0)
        # without any redundant second airborne leap!
        if h_i == 3:
            # s=0.523..1.000 (u_h=0.00..1.00, 0.925s):
            # - u_h<=0.289 (1.015..1.282s, 0.27s): crouch & brace over planted near leg
            # - u_h=0.289..0.500 (1.282..1.477s, 0.20s): low ballistic hop & reach straight into upright catch pose (u_eff=0.72)
            # - u_h=0.500..1.000 (1.477..1.940s, 0.46s): punchy weighty dip + elastic S&S rebound stretch into run(0.0)!
            if u_h <= 0.289:
                u_eff = 0.14 * (u_h / 0.289)
            elif u_h <= 0.500:
                u_eff = 0.14 + 0.58 * _sstep((u_h - 0.289) / 0.211)
            else:
                u_eff = 0.72 + 0.28 * ((u_h - 0.500) / 0.500)
        else:
            u_eff = u_h
        t_run = (u_eff * 0.5 * T) if is_p1 else ((0.5 + u_eff * 0.5) * T)
        if s_k >= 1.0 - 1e-9:
            t_run = 0.0
            u_eff = 1.0
        t_run_vals.append(t_run)
        u_eff_vals.append(u_eff)
        # Keep underlying `run_bounce` suppressed during landing catch (`s = 0.73..0.97`) so he NEVER does a 2nd ghost jump!
        w_scram = _sstep((s_k - 0.028) / 0.055) * (1.0 - _sstep((s_k - 0.92) / 0.07)) if 0.028 < s_k < 0.99 else 0.0
        hop_env = bump(s_k, 0.514, 0.642, 0.771)

        bx_base = _sample_tl(base_body_tr, t_run, "x", 0.0)
        by_base = _sample_tl(base_body_tr, t_run, "y", body_y0)
        brot_base = _sample_tl(base_body_rot, t_run, "angle", cfg["lean"])
        bsy_base = _sample_tl(base_body_sc, t_run, "x", 1.0)
        brsy_base = _sample_tl(base_breath_sc, t_run, "x", 1.0)

        dp_body = _body_pitch_delta(s_k)
        dp_chest = _chest_pitch_delta(s_k)

        # Horizontal sway: forward stumble, controlled recoil back over planted near foot, gentle settle into run(0.0)
        dx_body = (
            18.0 * _snap(s_k, 0.009, 0.174, 0.404, 2.0)
            - 26.0 * _snap(s_k, 0.358, 0.569, 0.752, 2.0)
            + 7.5 * _snap(s_k, 0.735, 0.835, 0.985, 1.5)
        )
        run_bounce = by_base - body_y0
        patter_bounce = run_bounce * (1.0 - 0.92 * w_scram)
        # Stronger knee-driven landing dip (-38 / -32 / -26 px) -> elastic spring-up into run(0.0)!
        land_drop_amp = -38.0 if rig == "pol_fat" else (-32.0 if rig == "pol_fit" else -26.0)
        crouch_drop = (
            -12.0 * _snap(s_k, 0.018, 0.174, 0.385, 2.0)     # readable crouch during initial forward stumble
            - 40.0 * bump(s_k, 0.532, 0.615, 0.670)          # CLEAR coiled anticipation crouch on planted near leg right before jumping!
            + land_drop_amp * _snap(s_k, 0.745, 0.835, 0.955, 1.55) # weighty knee dip -> punchy lift into rebound!
        )
        bx_cur = bx_base * (1.0 - 0.55 * w_scram) + dx_body
        by_cur = body_y0 + patter_bounce + _hop_y(s_k) + crouch_drop

        brot_cur = brot_base + dp_body
        crot_cur = dp_chest

        # POWERFUL, CLEAN Squash & Stretch (strong vertical squash -> strong rebound stretch,
        # WITH transverse width damping during landing squash so the back NEVER balloons into a hunchback!):
        hop_st = 0.052 if rig == "pol_fat" else (0.066 if rig == "pol_fit" else 0.076)
        land_sq = -0.095 if rig == "pol_fat" else (-0.084 if rig == "pol_fit" else -0.074)
        rebound_st = 0.082 if rig == "pol_fat" else (0.072 if rig == "pol_fit" else 0.064)
        land_sq_env = _snap(s_k, 0.745, 0.835, 0.945, 1.55)
        reb_env = bump(s_k, 0.855, 0.925, 0.996)
        sy_mul = (
            1.0
            - 0.032 * bump(s_k, 0.018, 0.174, 0.385)
            - 0.068 * bump(s_k, 0.532, 0.615, 0.665)         # punchy anticipation crouch squash
            + hop_st * _parabola(s_k, hop_a, hop_b)          # crisp ballistic airborne stretch
            + land_sq * land_sq_env                          # POWERFUL landing impact squash!
            + rebound_st * reb_env                           # POWERFUL elastic rebound stretch springing into run(0.0)!
        )
        sy_cur = bsy_base * sy_mul
        # Extra belly/chest follow-through (punchy yet width-damped so ZERO hunchback behind epaulette!)
        br_extra = (
            (-0.022 if rig == "pol_fat" else -0.014) * bump(s_k, 0.532, 0.615, 0.670)
            + (-0.038 if rig == "pol_fat" else (-0.028 if rig == "pol_fit" else -0.022)) * _snap(s_k, 0.745, 0.840, 0.945, 1.55)
            + (0.032 if rig == "pol_fat" else (0.026 if rig == "pol_fit" else 0.022)) * bump(s_k, 0.865, 0.930, 0.996)
        )
        brsy_cur = brsy_base * (1.0 + br_extra)
        # Damp transverse expansion only during the heavy landing squash (0 at s=0 & s=1 -> exact 0.0000 seam!)
        w_damp = 1.0 - 0.58 * land_sq_env
        body_wy = 1.0 + (1.0 / max(0.5, sy_cur) - 1.0) * w_damp
        breath_wy = 1.0 + (1.0 / max(0.5, brsy_cur) - 1.0) * w_damp
        body_tr.append({"time": t_k, "x": round(bx_cur, 2), "y": round(by_cur, 2)})
        body_rot.append({"time": t_k, "angle": round(brot_cur, 3)})
        body_sc.append({"time": t_k, "x": round(sy_cur, 4), "y": round(body_wy, 4)})
        breath_sc.append({"time": t_k, "x": round(brsy_cur, 4), "y": round(breath_wy, 4)})
        # Keep uniform pockets/radio/buckle + head/hat scale seamless with run(0.0) & punchy landing S&S!
        p_sy_cur = 1.0 + 0.85 * (sy_cur * brsy_cur - 1.0)
        prop_sc.append({"time": t_k, "x": round(1.0 + (1.0 / max(0.5, p_sy_cur) - 1.0) * w_damp, 4), "y": round(p_sy_cur, 4)})
        h_sy_base = _sample_tl(base_head_sc, t_run, "x", 1.0)
        h_sy_cur = h_sy_base * (1.0 + 0.58 * (sy_mul - 1.0))
        head_sc.append({"time": t_k, "x": round(h_sy_cur, 4), "y": round(1.0 / max(0.5, h_sy_cur), 4)})
        hat_sy_base = _sample_tl(base_hat_sc, t_run, "x", 1.0)
        hat_sy_cur = hat_sy_base * (1.0 + (0.40 if hold_hat else 0.50) * (sy_mul - 1.0))
        hat_sc.append({"time": t_k, "x": round(hat_sy_cur, 4), "y": round(1.0 / max(0.5, hat_sy_cur), 4)})
        chest_rot.append({"time": t_k, "angle": round(crot_cur, 3)})
        neck_rot.append({"time": t_k, "angle": 0.0})
        body_rot_vals.append(brot_cur)
        chest_rot_vals.append(crot_cur)

        # Head: counter-stabilizes forward stumble, backward slip, and landing catch!
        h_base = _sample_tl(base_head_rot, t_run, "angle", 0.0)
        h_lag = max(0.0, s_k - 0.014)
        h_delta = (
            16.0 * _snap(h_lag, 0.009, 0.174, 0.404, 2.0)
            - 19.0 * _snap(h_lag, 0.358, 0.569, 0.752, 2.0)
            + 6.5 * _snap(h_lag, 0.735, 0.835, 0.985, 1.5)
        )
        head_rot.append({"time": t_k, "angle": round(h_base + h_delta, 3)})

        # Hat: tips forward on stumble, POPS up-back on backward slip, then bobs on heavy landing + elastic rebound!
        hat_r_base = _sample_tl(base_hat_rot, t_run, "angle", 0.0)
        hat_x_base = _sample_tl(base_hat_tr, t_run, "x", 0.0)
        hat_y_base = _sample_tl(base_hat_tr, t_run, "y", 0.0)
        head_w_cur = math.radians(head_bind_w + brot_cur + crot_cur + (h_base + h_delta))
        ch_w, sh_w = math.cos(head_w_cur), math.sin(head_w_cur)
        if hold_hat:
            hat_r_d = -7.0 * _snap(s_k, 0.018, 0.174, 0.404, 2.0) + 11.0 * _snap(s_k, 0.367, 0.573, 0.752, 2.0) - 4.5 * _snap(s_k, 0.735, 0.835, 0.98, 1.55)
            hat_wx = 3.5 * _snap(s_k, 0.018, 0.174, 0.404, 2.0) - 5.5 * _snap(s_k, 0.367, 0.573, 0.752, 2.0) + 2.5 * _snap(s_k, 0.735, 0.835, 0.98, 1.55)
            hat_wy = 8.0 * _snap(s_k, 0.018, 0.174, 0.404, 2.0) + 13.0 * _snap(s_k, 0.367, 0.573, 0.743, 2.0) - 8.5 * _snap(s_k, 0.745, 0.835, 0.955, 1.55) + 4.5 * reb_env
            hh_base = _sample_tl(base_bones.get(f"{rig}_arm_far_hat_mid", {}).get("rotate"), t_run, "angle", 0.0)
            # Follow head+hat rotation gently (same direction, never fighting hat!) so elbow outline stays 100% smooth
            hh_d = _clamp_arm_flex(
                f"{rig}_arm_far_hat_mid",
                hh_base + 0.35 * (h_delta + hat_r_d),
                -20.0, 20.0,
            ) if f"{rig}_arm_far_hat_mid" in bones_by_name else hh_base
            hh_mid_rot.append({"time": t_k, "angle": round(hh_d, 3)})
        else:
            hat_r_d = (
                -15.0 * _snap(s_k, 0.018, 0.174, 0.404, 2.0)
                + 32.0 * _snap(s_k, 0.367, 0.573, 0.752, 2.0)
                - 12.0 * _snap(s_k, 0.735, 0.835, 0.98, 1.55)
            )
            hat_wx = 10.0 * _snap(s_k, 0.018, 0.174, 0.404, 2.0) - 22.0 * _snap(s_k, 0.367, 0.573, 0.752, 2.0) + 6.5 * _snap(s_k, 0.735, 0.835, 0.98, 1.55)
            hat_wy = (
                22.0 * _snap(s_k, 0.018, 0.174, 0.404, 2.0)
                + 50.0 * _snap(s_k, 0.376, 0.578, 0.743, 2.0)
                - 17.0 * _snap(s_k, 0.745, 0.835, 0.945, 1.55)
                + 11.0 * reb_env
            )
        hat_lx_d = ch_w * hat_wx + sh_w * hat_wy
        hat_ly_d = -sh_w * hat_wx + ch_w * hat_wy
        hat_rot.append({"time": t_k, "angle": round(hat_r_base + hat_r_d, 3)})
        hat_tr.append({"time": t_k, "x": round(hat_x_base + hat_lx_d, 2), "y": round(hat_y_base + hat_ly_d, 2)})

        if cfg["has_medal"]:
            m_lag = max(0.0, s_k - 0.03)
            grav_corr = -(_body_pitch_delta(m_lag) + _chest_pitch_delta(m_lag)) * 0.96
            hop_jolt = 8.0 * hop_env * math.sin(2.0 * math.pi * (s_k - 0.523) / 0.165) if 0.523 <= s_k <= 0.771 else 0.0
            m0 = _sample_tl(base_bones[f"{rig}_medal"]["rotate"], t_run, "angle", 0.0)
            m1 = _sample_tl(base_bones[f"{rig}_medal_mid"]["rotate"], t_run, "angle", 0.0)
            m2 = _sample_tl(base_bones[f"{rig}_medal_disc"]["rotate"], t_run, "angle", 0.0)
            medal_rot.append({"time": t_k, "angle": round(m0 + grav_corr * 0.50 + hop_jolt * 0.4, 3)})
            medal_mid_rot.append({"time": t_k, "angle": round(m1 + grav_corr * 0.45 + hop_jolt * 0.8, 3)})
            medal_disc_rot.append({"time": t_k, "angle": round(m2 + grav_corr * 0.35 + hop_jolt * 1.1, 3)})

    anim["bones"][f"{rig}_body"] = {"translate": body_tr, "rotate": body_rot, "scale": body_sc}
    anim["bones"][f"{rig}_breath"] = {"scale": breath_sc}
    anim["bones"][f"{rig}_chest"] = {"rotate": chest_rot}
    anim["bones"][f"{rig}_neck"] = {"rotate": neck_rot}
    anim["bones"][f"{rig}_head"] = {"rotate": head_rot, "scale": head_sc}
    anim["bones"][f"{rig}_hat"] = {"rotate": hat_rot, "translate": hat_tr, "scale": hat_sc}
    for p_key in ("pocket_chest", "pocket_lower", "radio", "buckle"):
        p_bn = f"{rig}_{p_key}"
        if p_bn in bones_by_name:
            anim["bones"][p_bn] = {"scale": copy.deepcopy(prop_sc)}
    if hold_hat and f"{rig}_arm_far_hat_mid" in base_bones:
        anim["bones"][f"{rig}_arm_far_hat_mid"] = {"rotate": hh_mid_rot}
    if cfg["has_medal"]:
        anim["bones"][f"{rig}_medal"] = {"rotate": medal_rot}
        anim["bones"][f"{rig}_medal_mid"] = {"rotate": medal_mid_rot}
        anim["bones"][f"{rig}_medal_disc"] = {"rotate": medal_disc_rot}

    # ------------------------------------------------------------------
    # 3. Legs: ONE-LEGGED HOP during backward slip (s = 0.00..0.48, p1 continuous!),
    #          then rapid scramble steps during forward catch (s = 0.48..1.00)!
    # ------------------------------------------------------------------
    leg_chains = {
        "p1_leg_near": [f"{rig}_{r}" for r, _, _ in an["chain_segments"]["p1_leg_near"]],
        "p1_leg_far":  [f"{rig}_{r}" for r, _, _ in an["chain_segments"]["p1_leg_far"]],
        "p2_leg_near": [f"{rig}_{r}" for r, _, _ in an["chain_segments"]["p2_leg_near"]],
        "p2_leg_far":  [f"{rig}_{r}" for r, _, _ in an["chain_segments"]["p2_leg_far"]],
    }
    leg_tracks = {}
    for cname, bns in leg_chains.items():
        for idx, bn in enumerate(bns):
            leg_tracks[bn] = {"rotate": []}
            if idx == 0:
                leg_tracks[bn]["translate"] = []
                leg_tracks[bn]["scale"] = []

    for idx_k, (h_i, u_h, s_k, t_k) in enumerate(kf_meta):
        is_p1_half = (h_i % 2 == 0)
        dp_body = _body_pitch_delta(s_k)
        hip_counter = -dp_body * 0.94

        m_mid = math.sin(math.pi * u_h)
        # During h_i == 3: BACKWARD SLIP -> PRE-JUMP CROUCH -> LOW HOP W/ FAR REACH -> WEIGHTY KNEE DIP & ELASTIC REBOUND INTO RUN(0.0)!
        hop_hold = _snap(s_k, 0.495, 0.596, 0.725, 1.8) if h_i == 3 else 0.0
        far_reach = _snap(s_k, 0.642, 0.706, 0.771, 1.6) if h_i == 3 else 0.0
        far_land_coil = _snap(s_k, 0.745, 0.835, 0.955, 1.55) if h_i == 3 else 0.0
        fwd_tip = 0.0
        # Readable stumble tuck during initial forward-lean steps (h_i = 0..2)
        fwd_tuck = (m_mid * bump(s_k, 0.009, 0.174, 0.385)) if h_i <= 2 else 0.0

        u_eff = u_eff_vals[idx_k]
        if is_p1_half:
            t_p1 = u_eff * (T * 0.5)
            t_p2 = (T * 0.5) if u_h > 1e-6 else T
        else:
            t_p2 = (T * 0.5) + u_eff * (T * 0.5)
            t_p1 = 0.0 if u_h > 1e-6 else (T * 0.5)
        if s_k >= 1.0 - 1e-9:
            t_p1, t_p2 = 0.0, T

        for cname, bns in leg_chains.items():
            is_p1 = cname.startswith("p1_")
            t_src = t_p1 if is_p1 else t_p2
            is_fwd_leg = (cname == "p1_leg_near") or (cname == "p2_leg_far")
            is_active = (is_p1_half if is_p1 else not is_p1_half)
            hh = hop_hold if ((not is_p1) and is_active) else 0.0
            ft = fwd_tuck if is_active else 0.0

            root_bn = bns[0]
            bt0 = base_bones[root_bn]
            r0 = _sample_tl(bt0.get("rotate"), t_src, "angle", 0.0)
            tx0 = _sample_tl(bt0.get("translate"), t_src, "x", 0.0)
            ty0 = _sample_tl(bt0.get("translate"), t_src, "y", 0.0)
            sx0 = _sample_tl(bt0.get("scale"), t_src, "x", 1.0)
            sy0 = _sample_tl(bt0.get("scale"), t_src, "y", 1.0)

            if cname == "p2_leg_far":
                # 1) Slips & kicks cleanly forward off the watermelon rind during backward slip (`hh`),
                # 2) Reaches EARLY forward & downward during the hop descent (`far_reach`, s=0.642..0.771, peak 0.706),
                # 3) Weighty knee dip on planted FAR leg (`far_land_coil`: thigh +24°, knee -26°, shin -20°)
                #    so he visibly drops & springs elastically back into run(0.0) without any distortion!
                r0_add = hip_counter + 34.0 * hh + 30.0 * far_reach - 8.0 * ft + 24.0 * far_land_coil
                child_adds = (
                    18.0 * hh + 20.0 * far_reach - 10.0 * ft - 26.0 * far_land_coil,
                    14.0 * hh + 16.0 * far_reach - 8.0 * ft - 20.0 * far_land_coil,
                    14.0 * hh + 8.0 * far_reach + 10.0 * ft,
                )
            elif cname == "p2_leg_near":
                # Supporting NEAR leg:
                #   - Coils into a CLEAR bent-knee anticipation crouch (`knee_coil` s=0.532..0.670, peak 0.615)
                #     over a dead-flat planted boot right under the hips before exploding into the hop!
                #   - Extends cleanly for push-off into the hop (`push_ext` s=0.647..0.757),
                #   - Tucks naturally behind hips during the weighty landing dip & rebound (`far_land_coil`)!
                knee_coil = bump(s_k, 0.532, 0.615, 0.670) if (h_i == 3) else 0.0
                push_ext = bump(s_k, 0.647, 0.702, 0.757) if (h_i == 3) else 0.0
                r0_add = hip_counter - 12.0 * hh + 8.0 * ft + 22.0 * knee_coil - 12.0 * push_ext - 8.0 * far_land_coil - 10.0 * fwd_tip
                child_adds = (
                    6.0 * hh - 10.0 * ft - 26.0 * knee_coil + 12.0 * push_ext - 8.0 * far_land_coil - 6.0 * fwd_tip,
                    4.0 * hh - 8.0 * ft - 16.0 * knee_coil + 10.0 * push_ext - 6.0 * far_land_coil,
                    4.0 * hh - 8.0 * ft - 8.0 * push_ext,
                )
            elif is_fwd_leg:
                r0_add = hip_counter - 10.0 * ft
                child_adds = (-16.0 * ft, -12.0 * ft, 16.0 * ft)
            else:
                r0_add = hip_counter + 10.0 * ft
                child_adds = (-12.0 * ft, -10.0 * ft, -12.0 * ft)

            leg_tracks[root_bn]["rotate"].append({"time": t_k, "angle": round(r0 + r0_add, 3)})
            leg_tracks[root_bn]["translate"].append({"time": t_k, "x": round(tx0, 3), "y": round(ty0, 3)})
            leg_tracks[root_bn]["scale"].append({"time": t_k, "x": round(sx0, 4), "y": round(sy0, 4)})
            for seg_i in (1, 2, 3):
                bn = bns[seg_i]
                rv = _sample_tl(base_bones[bn].get("rotate"), t_src, "angle", 0.0)
                leg_tracks[bn]["rotate"].append({"time": t_k, "angle": round(rv + child_adds[seg_i - 1], 3)})

    for bn, trk in leg_tracks.items():
        anim["bones"][bn] = trk

    # ------------------------------------------------------------------
    # 4. Realistic human counterweight arms with STRICT ANATOMICAL ELBOW CLAMPS!
    #    - Every elbow (`_mid`) clamped strictly to [+10°, +58°] (+CCW ONLY -> ZERO reverse bend!)
    #    - Every lower (`_lower`) clamped to [+6°, +48°], wrist (`_hand`) to [+0°, +28°].
    #    - Leaning BACK (`bal > 0`): BOTH arms reach FORWARD (staggered).
    #    - Leaning FORWARD (`bal < 0`): BOTH arms sweep down past hips & BACK to brake.
    # ------------------------------------------------------------------
    # 4a. Far arm (`p1_arm_far`)
    far_bns = [f"{rig}_{r}" for r, _, _ in an["chain_segments"]["p1_arm_far"]]
    far_bind_local = float(bones_by_name[far_bns[0]].get("rotation", 0.0))
    far_r0_start = _sample_tl(base_bones[far_bns[0]].get("rotate"), 0.0, "angle", 0.0)
    far_tx0_start = _sample_tl(base_bones[far_bns[0]].get("translate"), 0.0, "x", 0.0)
    far_ty0_start = _sample_tl(base_bones[far_bns[0]].get("translate"), 0.0, "y", 0.0)
    far_mid0_start = _sample_tl(base_bones[far_bns[1]].get("rotate"), 0.0, "angle", 0.0)
    far_low0_start = _sample_tl(base_bones[far_bns[2]].get("rotate"), 0.0, "angle", 0.0)
    far_hnd0_start = _sample_tl(base_bones[far_bns[3]].get("rotate"), 0.0, "angle", 0.0)

    far_w_start = _unwrap_near(
        chest_bind_w + body_rot_vals[0] + chest_rot_vals[0] + far_bind_local + far_r0_start,
        -105.0,
    )

    if not hold_hat:
        far_rot_lists = [[] for _ in range(4)]
        far_tr_list = []
        prev_far_r0 = far_r0_start
        for idx_k, (h_i, u_h, s_k, t_k) in enumerate(kf_meta):
            wa = _w_arm(s_k)
            bal_f = _balance_sway(max(0.0, s_k - 0.01))
            cur_chest_w = chest_bind_w + body_rot_vals[idx_k] + chest_rot_vals[idx_k]
            tr_k = t_run_vals[idx_k]

            # Live running arm pose at `t_run` so arms flow directly into full-speed run swing (zero freeze!)
            far_r0_run = _sample_tl(base_bones[far_bns[0]].get("rotate"), tr_k, "angle", far_r0_start)
            far_tx_run = _sample_tl(base_bones[far_bns[0]].get("translate"), tr_k, "x", far_tx0_start)
            far_ty_run = _sample_tl(base_bones[far_bns[0]].get("translate"), tr_k, "y", far_ty0_start)
            far_mid_run = _sample_tl(base_bones[far_bns[1]].get("rotate"), tr_k, "angle", far_mid0_start)
            far_low_run = _sample_tl(base_bones[far_bns[2]].get("rotate"), tr_k, "angle", far_low0_start)
            far_hnd_run = _sample_tl(base_bones[far_bns[3]].get("rotate"), tr_k, "angle", far_hnd0_start)
            far_w_run = _unwrap_near(cur_chest_w + far_bind_local + far_r0_run, -105.0)

            if bal_f >= 0.0:
                target_w = -92.0 + (-12.0 - (-92.0)) * bal_f
                # Anatomical flexion targets (absolute total angle >= +10°!)
                mid_delta = -26.0 * bal_f
                low_delta = -14.0 * bal_f
                hnd_delta = -6.0 * bal_f
            else:
                bf = -bal_f
                target_w = -92.0 + (-128.0 - (-92.0)) * bf
                # Keep gentle forward anatomical bend when swept back!
                mid_delta = -18.0 * bf
                low_delta = -10.0 * bf
                hnd_delta = -4.0 * bf

            blended_w = far_w_run * (1.0 - wa) + target_w * wa
            raw_local = blended_w - cur_chest_w - far_bind_local
            r0_cur = _unwrap_near(raw_local, prev_far_r0)
            prev_far_r0 = r0_cur

            r1_cur = _clamp_arm_flex(far_bns[1], far_mid_run * (1.0 - wa) + mid_delta * wa, 10.0, 75.0)
            r2_cur = _clamp_arm_flex(far_bns[2], far_low_run * (1.0 - wa) + low_delta * wa, 6.0, 68.0)
            r3_cur = _clamp_arm_flex(far_bns[3], far_hnd_run * (1.0 - wa) + hnd_delta * wa, 0.0, 42.0)

            far_rot_lists[0].append({"time": t_k, "angle": round(r0_cur, 3)})
            far_rot_lists[1].append({"time": t_k, "angle": round(r1_cur, 3)})
            far_rot_lists[2].append({"time": t_k, "angle": round(r2_cur, 3)})
            far_rot_lists[3].append({"time": t_k, "angle": round(r3_cur, 3)})

            # Keep far shoulder tucked cleanly inside the chest (NEVER rip shoulder out with artificial reach translate!)
            far_tr_list.append({
                "time": t_k,
                "x": round(far_tx_run * (1.0 - wa), 3),
                "y": round(far_ty_run * (1.0 - wa), 3),
            })
        for seg_i, bn in enumerate(far_bns):
            anim["bones"][bn] = {"rotate": far_rot_lists[seg_i]}
            if seg_i == 0:
                anim["bones"][bn]["translate"] = far_tr_list
    else:
        for seg_i, bn in enumerate(far_bns):
            anim["bones"][bn] = {"rotate": [{"time": 0.0, "angle": round(_sample_tl(base_bones[bn].get("rotate"), 0.0, "angle", 0.0), 3)}]}

    # 4b. Near arm (`p1_arm_near` on fat/fit, `p2_arm_near` on marathon) + glued sleeve chevron (`patch`)
    near_key = "p2_arm_near" if is_jogger else "p1_arm_near"
    near_bns = [f"{rig}_{r}" for r, _, _ in an["chain_segments"][near_key]]
    arm0_bn = near_bns[0]
    arm0_b = bones_by_name[arm0_bn]
    ax0, ay0, arot0 = float(arm0_b.get("x", 0.0)), float(arm0_b.get("y", 0.0)), float(arm0_b.get("rotation", 0.0))

    near_r0_start = _sample_tl(base_bones[near_bns[0]].get("rotate"), 0.0, "angle", 0.0)
    near_tx0_start = _sample_tl(base_bones[near_bns[0]].get("translate"), 0.0, "x", 0.0)
    near_ty0_start = _sample_tl(base_bones[near_bns[0]].get("translate"), 0.0, "y", 0.0)
    near_sx0_start = _sample_tl(base_bones[near_bns[0]].get("scale"), 0.0, "x", 1.0)
    near_sy0_start = _sample_tl(base_bones[near_bns[0]].get("scale"), 0.0, "y", 1.0)
    near_mid0_start = _sample_tl(base_bones[near_bns[1]].get("rotate"), 0.0, "angle", 0.0)
    near_low0_start = _sample_tl(base_bones[near_bns[2]].get("rotate"), 0.0, "angle", 0.0)
    near_hnd0_start = _sample_tl(base_bones[near_bns[3]].get("rotate"), 0.0, "angle", 0.0)

    near_w_start = _unwrap_near(
        chest_bind_w + body_rot_vals[0] + chest_rot_vals[0] + arot0 + near_r0_start,
        -105.0,
    )

    patch_bn = f"{rig}_patch"
    pb = bones_by_name[patch_bn]
    pb_x, pb_y, pb_rot = float(pb.get("x", 0.0)), float(pb.get("y", 0.0)), float(pb.get("rotation", 0.0))
    al1, pe1 = an["patch_offsets"]["p1_arm_near"]
    al2, pe2 = an["patch_offsets"]["p2_arm_near"]
    al_mid, pe_mid = 0.5 * (al1 + al2), 0.5 * (pe1 + pe2)

    near_rot_lists = [[] for _ in range(4)]
    near_tr_list, near_sc_list = [], []
    patch_tr, patch_rot = [], []
    prev_near_r0 = near_r0_start
    prev_pr = None

    for idx_k, (h_i, u_h, s_k, t_k) in enumerate(kf_meta):
        wa = _w_arm(s_k)
        bal_n = _balance_sway(max(0.0, s_k - 0.020))
        cur_chest_w = chest_bind_w + body_rot_vals[idx_k] + chest_rot_vals[idx_k]
        tr_k = t_run_vals[idx_k]
        ue_k = u_eff_vals[idx_k]

        # Live running near-arm swing into run(0.0):
        # - On marathon (`p2_arm_near` spans full 0..T), sample directly at `t_run`.
        # - On fat/fit (`p1_arm_near` spans 0..T/2), continue its opposite-half forward swing during p2 (`h_i == 3`)
        #   so the near arm pumps FORWARD on push-off and sweeps DOWN-BACK at exact running velocity (-344 deg/s) into run(0.0)!
        if is_jogger:
            near_r0_run = _sample_tl(base_bones[near_bns[0]].get("rotate"), tr_k, "angle", near_r0_start)
            near_mid_run = _sample_tl(base_bones[near_bns[1]].get("rotate"), tr_k, "angle", near_mid0_start)
            near_low_run = _sample_tl(base_bones[near_bns[2]].get("rotate"), tr_k, "angle", near_low0_start)
            near_hnd_run = _sample_tl(base_bones[near_bns[3]].get("rotate"), tr_k, "angle", near_hnd0_start)
        elif h_i == 3:
            fwd_pump = math.sin(math.pi * ue_k)
            near_r0_run = near_r0_start + 18.0 * fwd_pump
            near_mid_run = near_mid0_start + 4.0 * fwd_pump
            near_low_run = near_low0_start + 3.0 * fwd_pump
            near_hnd_run = near_hnd0_start
        else:
            near_r0_run = _sample_tl(base_bones[near_bns[0]].get("rotate"), tr_k, "angle", near_r0_start)
            near_mid_run = _sample_tl(base_bones[near_bns[1]].get("rotate"), tr_k, "angle", near_mid0_start)
            near_low_run = _sample_tl(base_bones[near_bns[2]].get("rotate"), tr_k, "angle", near_low0_start)
            near_hnd_run = _sample_tl(base_bones[near_bns[3]].get("rotate"), tr_k, "angle", near_hnd0_start)
        near_w_run = _unwrap_near(cur_chest_w + arot0 + near_r0_run, -105.0)

        if bal_n >= 0.0:
            # Backward slip: pull NEAR arm naturally back & down to counterbalance (sleeve stays 100% locked inside epaulette!)
            target_w = -96.0 + (-142.0 - (-96.0)) * bal_n
            mid_delta = -14.0 * bal_n
            low_delta = -8.0 * bal_n
            hnd_delta = -4.0 * bal_n
        else:
            bf = -bal_n
            # Forward stumble / overbalance: sweep back cleanly without over-rotating out of the shoulder socket!
            target_w = -96.0 + (-152.0 - (-96.0)) * bf
            mid_delta = -18.0 * bf
            low_delta = -10.0 * bf
            hnd_delta = -4.0 * bf

        blended_w = near_w_run * (1.0 - wa) + target_w * wa
        raw_local = blended_w - cur_chest_w - arot0
        r0_cur = _unwrap_near(raw_local, prev_near_r0)
        # Keep near sleeve within safe anatomical socket rotation bounds on fat/fit & marathon
        if not is_jogger:
            r0_cur = max(-22.0, min(78.0, r0_cur))
        else:
            r0_cur = max(-82.0, min(-12.0, r0_cur))
        prev_near_r0 = r0_cur

        r1_cur = _clamp_arm_flex(near_bns[1], near_mid_run * (1.0 - wa) + mid_delta * wa, 12.0, 75.0)
        r2_cur = _clamp_arm_flex(near_bns[2], near_low_run * (1.0 - wa) + low_delta * wa, 6.0, 68.0)
        r3_cur = _clamp_arm_flex(near_bns[3], near_hnd_run * (1.0 - wa) + hnd_delta * wa, 0.0, 42.0)
        # Dynamically match `run`'s exact shoulder-tuck translation as a function of `r0_cur / near_r0_start`
        # so the sleeve cap NEVER bulges out above the epaulette at any rotation!
        tuck_k = max(0.0, min(1.30, r0_cur / max(1.0, near_r0_start))) if not is_jogger else (1.0 - wa)
        tx_cur = near_tx0_start * tuck_k
        ty_cur = near_ty0_start * tuck_k
        sx_cur = 1.0 + (near_sx0_start - 1.0) * tuck_k
        sy_cur = 1.0 + (near_sy0_start - 1.0) * tuck_k

        near_rot_lists[0].append({"time": t_k, "angle": round(r0_cur, 3)})
        near_rot_lists[1].append({"time": t_k, "angle": round(r1_cur, 3)})
        near_rot_lists[2].append({"time": t_k, "angle": round(r2_cur, 3)})
        near_rot_lists[3].append({"time": t_k, "angle": round(r3_cur, 3)})
        near_tr_list.append({"time": t_k, "x": round(tx_cur, 3), "y": round(ty_cur, 3)})
        near_sc_list.append({"time": t_k, "x": round(sx_cur, 4), "y": round(sy_cur, 4)})

        al_cur = al2 if is_jogger else (al_mid * (1.0 - wa) + al1 * wa)
        pe_cur = pe2 if is_jogger else (pe_mid * (1.0 - wa) + pe1 * wa)
        ang_a = arot0 + r0_cur
        rad_a = math.radians(ang_a)
        ca_a, sa_a = math.cos(rad_a), math.sin(rad_a)
        px_l = (ax0 + tx_cur) + (al_cur * sx_cur) * ca_a - pe_cur * sa_a
        py_l = (ay0 + ty_cur) + (al_cur * sx_cur) * sa_a + pe_cur * ca_a
        rot_delta = ka._wrap_deg(ang_a - pb_rot)
        if prev_pr is not None:
            rot_delta = prev_pr + ka._wrap_deg(rot_delta - prev_pr)
        prev_pr = rot_delta
        patch_tr.append({"time": t_k, "x": round(px_l - pb_x, 3), "y": round(py_l - pb_y, 3)})
        patch_rot.append({"time": t_k, "angle": round(rot_delta, 3)})

    patch_tr[-1] = dict(patch_tr[0], time=T_slip)
    patch_rot[-1] = dict(patch_rot[0], time=T_slip)
    for seg_i, bn in enumerate(near_bns):
        anim["bones"][bn] = {"rotate": near_rot_lists[seg_i]}
        if seg_i == 0 and not is_jogger:
            anim["bones"][bn]["translate"] = near_tr_list
            anim["bones"][bn]["scale"] = near_sc_list
    anim["bones"][patch_bn] = {"translate": patch_tr, "rotate": patch_rot}

    other_near_key = "p1_arm_near" if is_jogger else "p2_arm_near"
    for bn in [f"{rig}_{r}" for r, _, _ in an["chain_segments"][other_near_key]]:
        if bn in base_bones:
            anim["bones"][bn] = {"rotate": [{"time": 0.0, "angle": round(_sample_tl(base_bones[bn].get("rotate"), 0.0, "angle", 0.0), 3)}]}

    # ------------------------------------------------------------------
    # 5. Tile pol_fat panic sweat drops 3x faster across T_slip (exact start==end!)
    # ------------------------------------------------------------------
    if rig == "pol_fat":
        n_sweat_tiles = 3
        tile_dur = T_slip / n_sweat_tiles
        for s_key, *_ in FAT_SWEAT_SPECS:
            s_bn = f"{rig}_{s_key}"
            s_sn = f"{rig}_s_{s_key}"
            if s_bn in base_bones:
                tiled_b = {}
                for kind, kfs in base_bones[s_bn].items():
                    out_kfs = []
                    for r in range(n_sweat_tiles):
                        t_off = r * tile_dur
                        for idx, kf in enumerate(kfs):
                            if r > 0 and idx == 0:
                                continue
                            nk = copy.deepcopy(kf)
                            nk["time"] = round(t_off + (float(kf["time"]) / T) * tile_dur, 4)
                            out_kfs.append(nk)
                    if out_kfs:
                        out_kfs[-1] = dict(out_kfs[0], time=T_slip)
                    tiled_b[kind] = out_kfs
                anim["bones"][s_bn] = tiled_b
            if s_sn in base_slots:
                tiled_s = {}
                for kind, kfs in base_slots[s_sn].items():
                    if kind == "attachment":
                        tiled_s[kind] = copy.deepcopy(kfs)
                        continue
                    out_kfs = []
                    for r in range(n_sweat_tiles):
                        t_off = r * tile_dur
                        for idx, kf in enumerate(kfs):
                            if r > 0 and idx == 0:
                                continue
                            nk = copy.deepcopy(kf)
                            nk["time"] = round(t_off + (float(kf["time"]) / T) * tile_dur, 4)
                            out_kfs.append(nk)
                    if out_kfs:
                        out_kfs[-1] = dict(out_kfs[0], time=T_slip)
                    tiled_s[kind] = out_kfs
                anim["slots"][s_sn] = tiled_s

    # ------------------------------------------------------------------
    # 6. Exact per-frame shoe-mesh ground clamp (run BEFORE watermelon rinds so
    #    rinds can stick to the EXACT ground-clamped slipping boots!)
    # ------------------------------------------------------------------
    def _eval_rig_world(t_val):
        W_out = {}
        for b in bones_list:
            bn = b["name"]
            if bn != "root" and not bn.startswith(rig):
                continue
            bt = anim["bones"].get(bn, {})
            tx = _sample_tl(bt.get("translate"), t_val, "x", 0.0)
            ty = _sample_tl(bt.get("translate"), t_val, "y", 0.0)
            rot = _sample_tl(bt.get("rotate"), t_val, "angle", 0.0)
            sx = _sample_tl(bt.get("scale"), t_val, "x", 1.0)
            sy = _sample_tl(bt.get("scale"), t_val, "y", 1.0)
            lx, ly = b.get("x", 0.0) + tx, b.get("y", 0.0) + ty
            lr = math.radians(b.get("rotation", 0.0) + rot)
            lsx, lsy = b.get("scaleX", 1.0) * sx, b.get("scaleY", 1.0) * sy
            cr, sr = math.cos(lr), math.sin(lr)
            la, lb, lc, ld = cr * lsx, -sr * lsy, sr * lsx, cr * lsy
            p = b.get("parent")
            if p is None or p not in W_out:
                W_out[bn] = (la, lb, lc, ld, lx, ly)
            else:
                pa, pb_m, pc, pd, pwx, pwy = W_out[p]
                if b.get("transform") == "noScale":
                    psx = math.hypot(pa, pc) or 1.0
                    psy = math.hypot(pb_m, pd) or 1.0
                    pa2, pc2 = pa / psx, pc / psx
                    pb2, pd2 = pb_m / psy, pd / psy
                    W_out[bn] = (
                        pa2 * la + pb2 * lc, pa2 * lb + pb2 * ld,
                        pc2 * la + pd2 * lc, pc2 * lb + pd2 * ld,
                        pa * lx + pb_m * ly + pwx, pc * lx + pd * ly + pwy,
                    )
                else:
                    W_out[bn] = (
                        pa * la + pb_m * lc, pa * lb + pb_m * ld,
                        pc * la + pd * lc, pc * lb + pd * ld,
                        pa * lx + pb_m * ly + pwx, pc * lx + pd * ly + pwy,
                    )
        return W_out

    rig_leg_slots = [s for s in skel["slots"] if s["name"].startswith(f"{rig}_s_") and "_leg_" in s["name"]]

    # Exact world-space horizontal sole leveling for `p2_leg_near_foot` while planted before takeoff
    # (`s = 0.31..0.54`), smoothly releasing at push-off! Guarantees a DEAD-FLAT horizontal boot on all 3 rigs!
    stand_foot_bn_lvl = f"{rig}_p2_leg_near_foot"
    if stand_foot_bn_lvl in anim["bones"] and "rotate" in anim["bones"][stand_foot_bn_lvl]:
        foot_rot_tl = anim["bones"][stand_foot_bn_lvl]["rotate"]
        for idx_k, (h_i, u_h, s_k, t_k) in enumerate(kf_meta):
            if h_i != 3:
                continue
            # Full flat hold across the anticipation crouch (s=0.550..0.642), releasing smoothly on takeoff (0.642..0.674)
            if s_k <= 0.514 or s_k >= 0.674:
                plant_w = 0.0
            elif s_k < 0.550:
                plant_w = _sstep((s_k - 0.514) / 0.036)
            elif s_k <= 0.642:
                plant_w = 1.0
            else:
                plant_w = 1.0 - _sstep((s_k - 0.642) / 0.032)
            if plant_w <= 1e-4:
                continue
            W_now = _eval_rig_world(t_k)
            fm = W_now[stand_foot_bn_lvl]
            cur_fw = math.degrees(math.atan2(fm[2], fm[0]))
            # Target sole angle: -8 deg (dead flat horizontally on asphalt!)
            delta_lvl = max(-145.0, min(145.0, ka._wrap_deg(-8.0 - cur_fw)))
            foot_rot_tl[idx_k]["angle"] = round(float(foot_rot_tl[idx_k]["angle"]) + delta_lvl * plant_w, 3)

    # Level the LANDING FAR boot (`p2_leg_far_foot`) dead-flat horizontally from touchdown (`s = 0.735`)
    # straight through the weighty knee dip & elastic rebound into run(0.0) (`s = 0.975`)!
    land_foot_bn_lvl = f"{rig}_p2_leg_far_foot"
    if land_foot_bn_lvl in anim["bones"] and "rotate" in anim["bones"][land_foot_bn_lvl]:
        lfoot_rot_tl = anim["bones"][land_foot_bn_lvl]["rotate"]
        for idx_k, (h_i, u_h, s_k, t_k) in enumerate(kf_meta):
            if h_i != 3 or s_k <= 0.735 or s_k >= 0.975:
                continue
            if s_k < 0.770:
                land_w = _sstep((s_k - 0.735) / 0.035)
            elif s_k <= 0.910:
                land_w = 1.0
            else:
                land_w = 1.0 - _sstep((s_k - 0.910) / 0.065)
            if land_w <= 1e-4:
                continue
            W_now = _eval_rig_world(t_k)
            fm = W_now[land_foot_bn_lvl]
            cur_fw = math.degrees(math.atan2(fm[2], fm[0]))
            delta_lvl = max(-145.0, min(145.0, ka._wrap_deg(-8.0 - cur_fw)))
            lfoot_rot_tl[idx_k]["angle"] = round(float(lfoot_rot_tl[idx_k]["angle"]) + delta_lvl * land_w, 3)

    pos_shifts = [0.0] * len(kf_meta)
    neg_shifts = [0.0] * len(kf_meta)
    for idx_k, (h_i, u_h, s_k, t_k) in enumerate(kf_meta):
        if idx_k == 0 or idx_k == len(kf_meta) - 1:
            continue
        W_all = _eval_rig_world(t_k)
        min_y = 1e9
        for s_obj in rig_leg_slots:
            sn = s_obj["name"]
            stl = anim["slots"].get(sn, {}).get("attachment")
            att_name = None
            if stl:
                for kf in stl:
                    if kf["time"] <= t_k + 1e-6:
                        att_name = kf.get("name")
                    else:
                        break
            if not att_name:
                continue
            att = skin_atts.get(sn, {}).get(att_name)
            if not att or att.get("type") != "mesh":
                continue
            verts, uvs = att["vertices"], att["uvs"]
            if len(verts) == len(uvs):
                _, _, wc, wd, _, wy = W_all[s_obj["bone"]]
                for vi in range(0, len(verts), 2):
                    py = wc * verts[vi] + wd * verts[vi + 1] + wy
                    if py < min_y:
                        min_y = py
            else:
                vi = 0
                for _ in range(len(uvs) // 2):
                    cnt = int(verts[vi]); vi += 1
                    py = 0.0
                    for _ in range(cnt):
                        bi = int(verts[vi]); vx = verts[vi + 1]; vy = verts[vi + 2]; w_v = verts[vi + 3]; vi += 4
                        _, _, wc, wd, _, wy = W_all[bones_list[bi]["name"]]
                        py += (wc * vx + wd * vy + wy) * w_v
                    if py < min_y:
                        min_y = py
        if min_y < KEP_GROUND_Y:
            pos_shifts[idx_k] = KEP_GROUND_Y - min_y
        elif 0.762 < s_k < 0.975:
            # Start ground-pull AFTER far_reach sets the boot down (`s = 0.762`), keeping the planted FAR boot
            # smoothly on the asphalt while the knee bends & springs elastically into run(0.0)!
            if s_k < 0.790:
                lw = _sstep((s_k - 0.762) / 0.028)
            elif s_k <= 0.910:
                lw = 1.0
            else:
                lw = 1.0 - _sstep((s_k - 0.910) / 0.065)
            neg_shifts[idx_k] = (KEP_GROUND_Y - min_y) * lw

    smoothed = list(pos_shifts)
    neg_smoothed = list(neg_shifts)
    for _ in range(2):
        nxt = list(smoothed)
        nnxt = list(neg_smoothed)
        for i in range(1, len(smoothed) - 1):
            avg = 0.25 * smoothed[i - 1] + 0.5 * smoothed[i] + 0.25 * smoothed[i + 1]
            nxt[i] = max(pos_shifts[i], avg)
            nnxt[i] = 0.25 * neg_smoothed[i - 1] + 0.5 * neg_smoothed[i] + 0.25 * neg_smoothed[i + 1]
        smoothed = nxt
        neg_smoothed = nnxt
    for i in range(1, len(body_tr) - 1):
        if smoothed[i] > 0.0:
            body_tr[i]["y"] = round(body_tr[i]["y"] + smoothed[i], 2)
        elif neg_smoothed[i] < 0.0:
            body_tr[i]["y"] = round(body_tr[i]["y"] + neg_smoothed[i], 2)

    # ------------------------------------------------------------------
    # 7. Watermelon rinds underneath slipping boots (exact Cocos `WatermelonObstacle.png`!)
    #    - `s = 0.00..0.08`: intact upright pile right under incoming foot.
    #    - `rind1` (big front): STICKS RIGHT UNDER `p1_leg_near_foot` sole throughout the backward
    #      slip & kick (`s = 0.08..0.38`), so it is 100% obvious WHY his leg shoots out!
    #      Then flies off his toe at `s = 0.38`, bounces once, and settles flat ahead (`dx=+205`).
    #    - `rind2` (big back-center): slides RIGHT under his hopping back foot (`s = 0.08..0.42`),
    #      then kicks out back-left (`dx=-170`) as he pushes into the forward catch!
    #    - `rind3` (small top): pops up near his shin (`s = 0.08..0.40`), lands flat right ahead (`+95`).
    #    - `rind4` (small right): skids right under his forward-dive foot (`s = 0.10..0.62`),
    #      giving a clear reason for the second forward stumble before settling flat (`+265`).
    # ------------------------------------------------------------------
    # Sample exact ground-clamped shoe positions for the backward-slip legs (`p2_leg_far_foot` kicking, `p2_leg_near_foot` standing)!
    kick_foot_bn = f"{rig}_p2_leg_far_foot"
    stand_foot_bn = f"{rig}_p2_leg_near_foot"
    foot_kick_pos, foot_kick_ang = [], []
    foot_stand_pos = []
    for h_i, u_h, s_k, t_k in kf_meta:
        W_now = _eval_rig_world(t_k)
        fk_m = W_now[kick_foot_bn]
        fk_len = float(bones_by_name[kick_foot_bn].get("length", 40.0)) * 0.65
        fk_x = fk_m[4] + fk_m[0] * fk_len
        fk_y = fk_m[5] + fk_m[2] * fk_len
        fk_ang = math.degrees(math.atan2(fk_m[2], fk_m[0]))
        foot_kick_pos.append((fk_x, fk_y))
        foot_kick_ang.append(fk_ang)

        fs_m = W_now[stand_foot_bn]
        fs_len = float(bones_by_name[stand_foot_bn].get("length", 40.0)) * 0.55
        fs_x = fs_m[4] + fs_m[0] * fs_len
        fs_y = fs_m[5] + fs_m[2] * fs_len
        foot_stand_pos.append((fs_x, fs_y))

    # Each rind gets KICKED & LAUNCHED BACKWARD-LEFT (-X, +Y arc) with fast tumbling spin
    # one by one as his boots churn underneath him — fading out as they whip off behind him!
    wm_fade = {
        4: (0.239, 0.385),  # small right wedge kicked 1st on forward stumble (step 1)
        3: (0.385, 0.532),  # small top wedge kicked 2nd high backward (step 2)
        2: (0.624, 0.743),  # big rind under hopping near boot kicked 3rd backward (pre-takeoff)
        1: (0.697, 0.807),  # big rind on kicking far boot whipped backward right before landing!
    }

    for ri, w_att, wx0, wy0, wrot0, wsc0 in WM_CLUSTER_SPECS:
        wb_name = f"{rig}_wm_rind{ri}"
        ws_name = f"{rig}_s_wm_rind{ri}"
        if wb_name not in bones_by_name or ws_name not in slot_att:
            continue
        f_start, f_end = wm_fade[ri]
        tr_kfs, rot_kfs, col_kfs = [], [], []
        det_dx, det_dy, det_rot = 0.0, 0.0, 0.0

        for idx_k, (h_i, u_h, s_k, t_k) in enumerate(kf_meta):
            if s_k < 0.02:
                alpha = s_k / 0.02
            elif s_k >= f_end:
                alpha = 0.0
            elif s_k > f_start:
                alpha = max(0.0, (f_end - s_k) / max(1e-6, f_end - f_start))
            else:
                alpha = 1.0
            a_hex = f"{int(round(max(0.0, min(1.0, alpha)) * 255)):02x}"
            col_kfs.append({"time": t_k, "color": f"ffffff{a_hex}"})

            if ri == 1:
                # BIG FRONT RIND:
                #   0.00..0.06: enters fast from right (+65 -> 0) under incoming boot
                #   0.06..0.40: skids underneath boots during forward stumble
                #   0.40..0.64: STICKS under kicking FAR boot (`p2_leg_far_foot`) during big backward slip!
                #   0.64..0.97: WHIPPED HIGH BACK-LEFT (-860 px, +185 px arc, -480° spin!) & vanishes!
                s_skid, s_grab, s_kick = 0.055, 0.422, 0.651
                if s_k <= s_skid:
                    q = s_k / max(1e-6, s_skid)
                    dx = 65.0 * (1.0 - q)
                    dy, drot = 0.0, 0.0
                elif s_k <= s_grab:
                    q = (s_k - s_skid) / max(1e-6, s_grab - s_skid)
                    dx = -42.0 * q
                    dy = 12.0 * math.sin(math.pi * q) * 0.5
                    drot = 4.0 * q
                    det_dx, det_dy, det_rot = dx, dy, drot
                elif s_k <= s_kick:
                    w_lk = _sstep((s_k - s_grab) / 0.07)
                    fx, fy = foot_kick_pos[idx_k]
                    tx_t = fx - wx0 + 8.0
                    ty_t = max(KEP_GROUND_Y + 34.0, fy - 18.0) - wy0
                    ang_t = max(-22.0, min(42.0, foot_kick_ang[idx_k] * 0.55 + 14.0))
                    dx = det_dx * (1.0 - w_lk) + tx_t * w_lk
                    dy = det_dy * (1.0 - w_lk) + ty_t * w_lk
                    drot = det_rot * (1.0 - w_lk) + ang_t * w_lk
                    if s_k >= s_kick - 0.025:
                        det_dx, det_dy, det_rot = dx, dy, drot
                else:
                    q = min(1.0, (s_k - s_kick) / max(1e-6, f_end - s_kick))
                    # Whips straight BACKWARD low under his legs/knees (never crossing his chest/arms!)
                    dx = det_dx - 860.0 * (q ** 0.92)
                    dy = det_dy * (1.0 - min(1.0, q * 1.4)) + 18.0 * math.sin(math.pi * q) * (1.0 - q) - 18.0 * q
                    drot = det_rot - 480.0 * q

            elif ri == 2:
                # BIG BACK-CENTER RIND: stays under standing/hopping NEAR boot (`0.06..0.54`),
                # THEN PUNTED HARD BACK-LEFT (-780 px, +165 px arc, +430° spin!) & vanishes!
                s_start, s_kick = 0.055, 0.560
                if s_k <= s_start:
                    q = s_k / max(1e-6, s_start)
                    dx = 65.0 * (1.0 - q)
                    dy, drot = 0.0, 0.0
                elif s_k <= s_kick:
                    w_lk = _sstep((s_k - s_start) / 0.064)
                    ffx, _ffy = foot_stand_pos[idx_k]
                    slide = max(-52.0, min(52.0, ffx - wx0))
                    hop_wob = 9.0 * math.sin(2.0 * math.pi * (s_k - 0.514) / 0.147) if s_k >= 0.514 else 0.0
                    dx = (slide + hop_wob - 65.0 * max(0.0, s_k - 0.055)) * w_lk
                    dy = (8.0 * abs(math.sin(2.0 * math.pi * s_k / 0.147)) if s_k >= 0.514 else 0.0)
                    drot = (8.0 + 6.0 * math.sin(2.0 * math.pi * s_k / 0.20)) * w_lk
                    det_dx, det_dy, det_rot = dx, dy, drot
                else:
                    q = min(1.0, (s_k - s_kick) / max(1e-6, f_end - s_kick))
                    dx = det_dx - 780.0 * (q ** 0.90)
                    dy = det_dy + 240.0 * q - 260.0 * (q * q)
                    drot = det_rot + 430.0 * q

            elif ri == 3:
                # SMALL TOP WEDGE: kicked 2nd at `s = 0.24` -> HIGH BACKWARD ARC (-740 px, +215 px arc, -520° spin!)
                s_kick = 0.257
                if s_k <= 0.05:
                    q = s_k / 0.05
                    dx = 65.0 * (1.0 - q)
                    dy, drot = 0.0, 0.0
                elif s_k <= s_kick:
                    q = (s_k - 0.05) / max(1e-6, s_kick - 0.05)
                    dx = -55.0 * q
                    dy = -26.0 * q + 22.0 * math.sin(math.pi * q)
                    drot = 25.0 * q
                    det_dx, det_dy, det_rot = dx, dy, drot
                else:
                    q = min(1.0, (s_k - s_kick) / max(1e-6, f_end - s_kick))
                    dx = det_dx - 740.0 * (q ** 0.90)
                    dy = det_dy + 280.0 * q - 310.0 * (q * q)
                    drot = det_rot - 520.0 * q

            else:
                # SMALL RIGHT WEDGE (`ri == 4`): kicked FIRST at `s = 0.10` right off his stumble push-off!
                # Launches straight BACK-LEFT (-760 px, +155 px arc, +460° spin!) & vanishes!
                s_kick = 0.128
                if s_k <= 0.05:
                    q = s_k / 0.05
                    dx = 65.0 * (1.0 - q)
                    dy, drot = 0.0, 0.0
                elif s_k <= s_kick:
                    q = (s_k - 0.05) / max(1e-6, s_kick - 0.05)
                    dx = -28.0 * q
                    dy = 12.0 * math.sin(math.pi * q)
                    drot = 18.0 * q
                    det_dx, det_dy, det_rot = dx, dy, drot
                else:
                    q = min(1.0, (s_k - s_kick) / max(1e-6, f_end - s_kick))
                    dx = det_dx - 760.0 * (q ** 0.90)
                    dy = det_dy + 245.0 * q - 255.0 * (q * q)
                    drot = det_rot + 460.0 * q

            tr_kfs.append({"time": t_k, "x": round(dx, 2), "y": round(dy, 2)})
            rot_kfs.append({"time": t_k, "angle": round(drot, 2)})

        anim["bones"][wb_name] = {"translate": tr_kfs, "rotate": rot_kfs}
        anim["slots"][ws_name] = {
            "attachment": [
                {"time": 0.0, "name": w_att},
                {"time": T_slip, "name": None},
            ],
            "color": col_kfs,
        }

    # Guarantee exact t=0 == t=T_slip match to base_run_anim(0.0) on all character tracks
    # (Skip watermelon rind bones because they settle at their scattered rest position and fade out!)
    for bn, trk in anim["bones"].items():
        if bn == rig or "_wm_rind" in bn:
            continue
        for kind, kfs in trk.items():
            if len(kfs) >= 2 and abs(kfs[-1]["time"] - T_slip) < 1e-4:
                kfs[-1] = dict(kfs[0], time=T_slip)

    return anim


def main():
    all_sprites = {}
    patch_im = build_shared_patch_sprite()
    all_sprites["pol_patch"] = patch_im
    shared_props, fat_prop_centers = build_shared_uniform_props()
    all_sprites.update(shared_props)
    # Also build shared watermelon rind sprites matching Cocos `WatermelonObstacle.png`!
    wm_sprites, wm_sizes = build_shared_watermelon_sprites()
    all_sprites.update(wm_sprites)
    # Shared cutout slip facial-features sprite (single atlas region reused across all 3 stages' `{rig}_s_face` slots!)
    face_slip_path = PARTS_DIR / "shared" / "face_slip.png"
    if face_slip_path.exists():
        fs_im = Image.open(face_slip_path).convert("RGBA")
        all_sprites["pol_face_slip"] = fs_im.resize(
            (max(4, int(round(fs_im.width * TEX_SCALE))), max(4, int(round(fs_im.height * TEX_SCALE)))),
            Image.Resampling.LANCZOS,
        )
    anatomies = []
    for cfg in STAGES:
        layers, sprites = load_stage_sprites_and_layers(cfg, shared_props=shared_props, fat_prop_centers=fat_prop_centers)
        all_sprites.update(sprites)
        an = build_stage_anatomy(cfg, layers)
        an["wm_sizes"] = wm_sizes
        anatomies.append(an)

    apply_rig_overrides(anatomies)

    out_name = "policeman_3stages_v02"
    aw, ah = pack_atlas(all_sprites, out_name=out_name)
    skel = build_skeleton(anatomies, patch_im)

    all_rigs = [an["rig"] for an in anatomies]
    # 4 active run animations + 4 matching watermelon-rind slip damage animations:
    #   1) police_1_fat_hold_hat (+ _damage)
    #   2) police_1_fat          (+ _damage)
    #   3) police_2_fit          (+ _damage)
    #   4) police_3_marathon     (+ _damage)
    for an in anatomies:
        if an["rig"] == "pol_fat":
            anim_hh = {"bones": {}, "slots": {}}
            hide_other_rigs(anim_hh, all_rigs, {an["rig"]}, skel)
            build_stage_run_tracks(anim_hh, skel, an, recenter_to_zero=True, hold_hat=True)
            skel["animations"][f"{an['cfg']['anim']}_hold_hat"] = anim_hh
            skel["animations"][f"{an['cfg']['anim']}_hold_hat_damage"] = build_stage_slip_damage_anim(
                skel, an, anim_hh, hold_hat=True
            )

        anim = {"bones": {}, "slots": {}}
        hide_other_rigs(anim, all_rigs, {an["rig"]}, skel)
        build_stage_run_tracks(anim, skel, an, recenter_to_zero=True, hold_hat=False)
        skel["animations"][an["cfg"]["anim"]] = anim
        skel["animations"][f"{an['cfg']['anim']}_damage"] = build_stage_slip_damage_anim(
            skel, an, anim, hold_hat=False
        )

    # Static key poses (6 poses: 3 stages x 2 phases) for Spine Viewer rig inspection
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
