"""Precision v3 asset builder for the `car` getaway animation + 3 rotating taunts:
1. `car_body.png`        : Precision inner-gasket flood-fill transparent driver's window cutout (A=0!)
                           so `car_interior_bg`, `car_kep_arm_r`, and `car_kep_torso_v2` sit cleanly INSIDE the cabin!
2. `car_interior_bg.png` : Generated Lada 2109 interior (far passenger window + seat + headrest + steering wheel)
                           extracted from `car_interior_gen.png` and registered 1:1 behind the open driver window!
3. `car_kep_torso_v2.png`: Generated complete hole-free armless torso with shaded neck from `car_kep_torso_gen.png`!
4. `car_kep_arm_l_wave.png`: Generated spotless 2-stripe 4-finger waving left arm from `car_kep_arm_l_wave_gen.png`!
5. Precision-cleaned `car_kep_arm_r`, `car_kep_arm_l_hang`, `car_kep_arm_l_kiss`, `car_kep_arm_l_gun`,
   and all 4 heads (`troll`, `kiss`, `tongue`, `gun`) with rounded shoulder caps & razor-clean alpha edges!
"""
import json
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw

KEP_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(KEP_DIR)
NAMED_DIR = os.path.join(KEP_DIR, "parts", "named")
SCRATCH_DIR = r"C:\Users\Shestirukiy\.gemini\antigravity\brain\5b56a5a0-095d-4f32-8ae2-9a5821734684\scratch"
CAR_SRC = os.path.join(PROJECT_DIR, "Assets", "514346bb-f6d3-49a0-8cd8-d552a8dfe70a.png")
LAYOUT_OUT = os.path.join(KEP_DIR, "car_parts_v2_layout.json")
VERIFY_OUT = os.path.join(KEP_DIR, "car_parts_v3_verify.png")

TARGET_W = 1200
BASE_SCALE = 0.46
BASE_ORIGIN_PX = (300.0, 560.0)
BASE_ORIGIN_SP = (-44.0, 248.0)


def px_to_sp(px, py, sc=BASE_SCALE):
    return (
        BASE_ORIGIN_SP[0] + (px - BASE_ORIGIN_PX[0]) * sc,
        BASE_ORIGIN_SP[1] + (BASE_ORIGIN_PX[1] - py) * sc,
    )


def chroma_cut(src_path, ignore_top_right_px=(180, 90)):
    """Cleanly key pure chroma green #00FF00 (ignoring Gemini's tiny top-right UI overlay & rounded corners)."""
    im = Image.open(src_path).convert("RGB")
    arr = np.array(im, dtype=np.float32)
    h, w = arr.shape[:2]
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    rb_max = np.maximum(r, b)
    greenness = g - rb_max

    is_green = (greenness > 28) & (g > 95)
    # Mask out Gemini screenshot's top-right 'Изменить' button & 18px rounded-corner artifacts
    ui_w, ui_h = ignore_top_right_px
    is_green[:ui_h, w - ui_w:] = True
    is_green[:16, :16] = True
    is_green[h - 16:, :16] = True
    is_green[h - 16:, w - 16:] = True

    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    near_bg = cv2.dilate(is_green.astype(np.uint8), k3) > 0

    alpha = np.where(is_green, 0.0, 255.0).astype(np.float32)
    edge_spill = near_bg & (~is_green) & (greenness > 10)
    alpha = np.where(edge_spill, 255.0 * (1.0 - np.clip((greenness - 10.0) / 52.0, 0.0, 1.0)), alpha)

    out_g = np.where(near_bg & (g > rb_max), np.minimum(g, rb_max), g)
    semi = (alpha > 0) & (alpha < 245) & near_bg
    out_r = np.where(semi, np.minimum(r, 38.0), r)
    out_g = np.where(semi, np.minimum(out_g, 34.0), out_g)
    out_b = np.where(semi, np.minimum(b, 32.0), b)

    rgba = np.stack([
        np.clip(out_r, 0, 255).astype(np.uint8),
        np.clip(out_g, 0, 255).astype(np.uint8),
        np.clip(out_b, 0, 255).astype(np.uint8),
        np.clip(alpha, 0, 255).astype(np.uint8),
    ], axis=-1)

    # Keep only the main character/part connected component
    bin_m = (rgba[:, :, 3] > 20).astype(np.uint8)
    n_cc, labels = cv2.connectedComponents(bin_m)
    if n_cc > 2:
        areas = [(labels == i).sum() for i in range(1, n_cc)]
        best = 1 + int(np.argmax(areas))
        rgba[labels != best, 3] = 0
    return rgba


def poly_mask(shape_hw, pts):
    m = np.zeros(shape_hw, dtype=np.uint8)
    cv2.fillPoly(m, [np.array(pts, dtype=np.int32)], 255)
    return m


def cut_poly_rgba(arr, pts, feather=1, keep_largest_cc=True):
    m = poly_mask(arr.shape[:2], pts)
    if feather > 0:
        mf = cv2.GaussianBlur(m.astype(np.float32) / 255.0, (feather * 2 + 1, feather * 2 + 1), 0.75)
    else:
        mf = m.astype(np.float32) / 255.0
    out = arr.copy()
    out[:, :, 3] = np.clip(out[:, :, 3].astype(np.float32) * mf, 0, 255).astype(np.uint8)
    if keep_largest_cc:
        bin_m = (out[:, :, 3] > 18).astype(np.uint8)
        n_cc, labels = cv2.connectedComponents(bin_m)
        if n_cc > 2:
            areas = [(labels == i).sum() for i in range(1, n_cc)]
            best = 1 + int(np.argmax(areas))
            out[labels != best, 3] = 0
    return out


def tight_crop_with_center(arr, pad=4):
    ys, xs = np.where(arr[:, :, 3] > 12)
    h, w = arr.shape[:2]
    x0 = max(0, int(xs.min()) - pad)
    y0 = max(0, int(ys.min()) - pad)
    x1 = min(w, int(xs.max()) + 1 + pad)
    y1 = min(h, int(ys.max()) + 1 + pad)
    crop = Image.fromarray(arr[y0:y1, x0:x1], "RGBA")
    return crop, ((x0 + x1) * 0.5, (y0 + y1) * 0.5), (x0, y0, x1, y1)


def scale_im(im, sc):
    return im.resize((max(4, int(round(im.size[0] * sc))), max(4, int(round(im.size[1] * sc)))), Image.Resampling.LANCZOS)


def build_precision_car_and_interior():
    """Cut a razor-clean transparent driver's window opening in `car_body.png` along the exact
    inner black rubber gasket, and extract `car_interior_bg.png` from `car_interior_gen.png`."""
    raw_im = Image.open(CAR_SRC).convert("RGBA").transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    raw_arr = np.array(raw_im)
    ys, xs = np.where(raw_arr[:, :, 3] > 20)
    tight_im = raw_im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    arr = np.array(tight_im)
    th, tw = arr.shape[:2]  # 454 x 1287

    # 1. Clean ground shadow & PRECISION wheel-arch cutouts (follows exact inner black arch lip,
    #    preserving 100% of red fender flares, mudflaps, and bumpers — zero chopped top tire slice!)
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    yy, xx = np.mgrid[0:th, 0:tw]
    rear_c, front_c, wheel_r = (232, 364), (1026, 364), 85
    in_tire = (np.hypot(xx - rear_c[0], yy - rear_c[1]) <= wheel_r) | (np.hypot(xx - front_c[0], yy - front_c[1]) <= wheel_r)
    arr[(yy >= 406) & (~in_tire), 3] = 0
    arr[(yy >= 410) & ((lum > 115) | (arr[:, :, 3] < 200)), 3] = 0

    # Exact inner arch polygons measured directly off `zoom_wheel_arches.png` (2x grid on 1287x454):
    rear_arch_poly = [
        (132, 454), (132, 396), (144, 384), (144, 336), (150, 300),
        (170, 282), (206, 272), (246, 271), (288, 280), (318, 304),
        (335, 342), (340, 386), (362, 405), (362, 454),
    ]
    front_arch_poly = [
        (926, 454), (926, 396), (936, 384), (936, 340), (946, 304),
        (970, 278), (1006, 263), (1048, 263), (1084, 276), (1110, 298),
        (1118, 338), (1120, 386), (1135, 405), (1135, 454),
    ]
    arch_cut_mask = (poly_mask((th, tw), rear_arch_poly) > 0) | (poly_mask((th, tw), front_arch_poly) > 0)
    arch_cut_soft = cv2.GaussianBlur(arch_cut_mask.astype(np.float32), (3, 3), 0.7)
    arr[:, :, 3] = np.clip(arr[:, :, 3].astype(np.float32) * (1.0 - arch_cut_soft), 0, 255).astype(np.uint8)

    # 1B. Build dark shaded mechanical UNDERBODY & WHEEL WELLS (`car_underbody.png`, drawn BEHIND wheels!)
    #     Ensures wheels NEVER float in empty space even at maximum nose-up gas surge!
    ub_hi = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ud = ImageDraw.Draw(ub_hi)

    # Dark wheel-well cavities (slightly overlapping up behind the red fender lip so ZERO gap,
    # tucked cleanly above the rocker panel and mudflap bottoms so nothing peeks out below!)
    rear_well_poly = [
        (144, 372), (144, 326), (150, 292), (170, 272), (206, 262),
        (250, 262), (294, 272), (324, 298), (336, 340), (336, 372),
    ]
    front_well_poly = [
        (938, 372), (938, 330), (946, 294), (968, 268), (1006, 254),
        (1050, 254), (1088, 268), (1114, 292), (1118, 336), (1118, 372),
    ]
    ud.polygon(rear_well_poly, fill=(18, 17, 21, 255))
    ud.polygon(front_well_poly, fill=(18, 17, 21, 255))

    # Inner dark shaded arch liner curves (subtle depth contour)
    ud.arc((154, 274, 324, 442), start=185, end=355, fill=(34, 33, 40, 255), width=7)
    ud.arc((946, 266, 1108, 440), start=185, end=355, fill=(34, 33, 40, 255), width=7)

    # Dark mechanical undercarriage frame rail tucked cleanly behind rocker panel (no duplicate tailpipe!)
    ud.polygon([(144, 360), (336, 360), (336, 374), (144, 374)], fill=(22, 21, 26, 255))
    ud.polygon([(332, 374), (942, 374), (942, 386), (332, 386)], fill=(20, 19, 24, 255))
    ud.polygon([(938, 360), (1118, 360), (1118, 374), (938, 374)], fill=(22, 21, 26, 255))

    # Mechanical suspension struts, coil springs & control arms inside BOTH wheel wells!
    for wcx, wtop in [(232, 274), (1026, 266)]:
        # Upper shock tower mount
        ud.rectangle((wcx - 18, wtop, wcx + 18, wtop + 20), fill=(36, 35, 42, 255), outline=(14, 11, 10, 255), width=2)
        # Main vertical shock absorber tube down to axle hub
        ud.rectangle((wcx - 10, wtop + 14, wcx + 10, 366), fill=(44, 43, 52, 255), outline=(14, 11, 10, 255), width=3)
        # Shaded coil spring coils wrapping the strut
        for cy_s in range(wtop + 22, 340, 15):
            ud.line([(wcx - 17, cy_s), (wcx + 17, cy_s + 7)], fill=(58, 56, 66, 255), width=5)
            ud.line([(wcx - 17, cy_s + 3), (wcx + 17, cy_s + 10)], fill=(14, 11, 10, 255), width=2)
        # Lower control arm / suspension wishbone tying hub cleanly to chassis
        ud.polygon([(wcx - 60, 370), (wcx + 60, 370), (wcx + 38, 350), (wcx - 38, 350)], fill=(28, 27, 33, 255), outline=(14, 11, 10, 255), width=3)
        # Dark brake drum / axle hub backing
        ud.ellipse((wcx - 26, 336, wcx + 26, 376), fill=(32, 31, 38, 255), outline=(14, 11, 10, 255), width=3)

    sc = TARGET_W / float(tw)
    bw, bh = int(round(tw * sc)), int(round(th * sc))
    ub_im = ub_hi.resize((bw, bh), Image.Resampling.LANCZOS)
    ub_crop, ub_c_px, _ = tight_crop_with_center(np.array(ub_im), pad=2)
    ub_crop.save(os.path.join(NAMED_DIR, "car_underbody.png"))
    tire_bot_y = (front_c[1] + wheel_r - 1.5) * sc
    ub_cx_sp = ub_c_px[0] - bw * 0.5
    ub_cy_sp = tire_bot_y - ub_c_px[1]
    print(f"Saved car_underbody.png {ub_crop.size} Spine center=({ub_cx_sp:.2f}, {ub_cy_sp:.2f})")

    # 2. PRECISION WINDOW CUTOUT along the exact inner black rubber gasket!
    # Constrain search strictly inside the front window outer boundary (never leaking outside frame!)
    win_outer = poly_mask((th, tw), [
        (555, 34), (705, 38), (802, 134), (790, 158), (558, 158)
    ]) > 0
    # Pixels inside the window frame that are bright/blue glass (NOT dark rubber gasket lum < 64)
    # Flood-fill from center of glass (645, 95)
    lum2 = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    passable = (win_outer & (lum2 > 64)).astype(np.uint8)
    ff = passable.copy()
    mask_ff = np.zeros((th + 2, tw + 2), np.uint8)
    cv2.floodFill(ff, mask_ff, (645, 95), 2)
    glass_mask = (ff == 2)

    # Also include the dark steering wheel & dark rear seat pillar INSIDE the inner window contour
    # by taking the convex/morphological closing of `glass_mask` inside `win_outer`!
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (35, 35))
    win_hole = cv2.morphologyEx(glass_mask.astype(np.uint8) * 255, cv2.MORPH_CLOSE, k_close) > 127
    # Intersect strictly with pixels inside the inner gasket (keep 2px of solid dark rubber gasket!)
    inner_clip = poly_mask((th, tw), [
        (563, 41), (700, 45), (784, 133), (770, 156), (566, 156)
    ]) > 0
    win_hole = (win_hole | glass_mask) & inner_clip
    # Slight 1px soft anti-aliased edge on the cutout so zero jagged staircase pixels!
    win_soft = cv2.GaussianBlur(win_hole.astype(np.float32), (3, 3), 0.7)
    arr[:, :, 3] = np.clip(arr[:, :, 3].astype(np.float32) * (1.0 - win_soft), 0, 255).astype(np.uint8)

    # Scale `car_body` to TARGET_W = 1200
    sc = TARGET_W / float(tw)
    bw, bh = int(round(tw * sc)), int(round(th * sc))
    body_im = Image.fromarray(arr, "RGBA").resize((bw, bh), Image.Resampling.LANCZOS)
    body_im.save(os.path.join(NAMED_DIR, "car_body.png"))
    print(f"Saved precision car_body.png {body_im.size} (transparent driver window!)")

    # 2B. Extract `car_door_sill.png` from `car_body.png` — ONLY the bottom door sill & upper door panel
    #     below the driver's window! This allows `car_s_kep_torso` to render IN FRONT of `car_body`'s
    #     B-pillar (so his left shoulder sticks OUT of the window with ZERO clipping!), while his lower
    #     waist/chest tucks cleanly INSIDE the door behind `car_door_sill`!
    body_arr = np.array(body_im)
    sill_mask = np.zeros((bh, bw), dtype=bool)
    # Below window rubber sill (y >= 145) across the window opening (x >= 522..760),
    # and below the red door line (y >= 158) slightly left of B-pillar (x = 480..522) so lower waist hides cleanly
    # while upper-left shoulder (y < 158, x < 522) protrudes freely in front of the B-pillar!
    sill_mask[145:230, 522:760] = True
    sill_mask[158:230, 480:522] = True
    sill_rgba = body_arr.copy()
    sill_rgba[:, :, 3] = np.where(sill_mask, sill_rgba[:, :, 3], 0).astype(np.uint8)
    sill_crop, sill_c_px, _ = tight_crop_with_center(sill_rgba, pad=2)
    sill_crop.save(os.path.join(NAMED_DIR, "car_door_sill.png"))
    tire_bot_y = (front_c[1] + wheel_r - 1.5) * sc
    sill_cx_sp = sill_c_px[0] - bw * 0.5
    sill_cy_sp = tire_bot_y - sill_c_px[1]
    print(f"Saved car_door_sill.png {sill_crop.size} Spine center=({sill_cx_sp:.2f}, {sill_cy_sp:.2f})")

    # 3. Extract `car_interior_bg.png` from `car_interior_gen.png` registered 1:1 behind the open window,
    #    with SEMI-TRANSPARENT far passenger window glass (so game background shows through!)
    int_src = Image.open(os.path.join(SCRATCH_DIR, "car_interior_gen.png")).convert("RGBA")
    i_arr = np.array(int_src)
    ih, iw = i_arr.shape[:2]
    ilum = 0.299 * i_arr[:, :, 0] + 0.587 * i_arr[:, :, 1] + 0.114 * i_arr[:, :, 2]
    strong = ilum < 200
    strong[:90, :] = False
    sy, sx = np.where(strong)
    # Crop exact car bbox from `car_interior_gen.png` and resize to exact (bw, bh) = (1200, 423)!
    int_car_crop = int_src.crop((int(sx.min()), int(sy.min()), int(sx.max()) + 1, int(sy.max()) + 1))
    int_car_aligned = int_car_crop.resize((bw, bh), Image.Resampling.LANCZOS)

    # Mask `car_interior_bg` to the dilated window opening (+16px margin behind the solid black gasket of `car_body`!)
    win_scaled = cv2.resize((win_hole.astype(np.uint8) * 255), (bw, bh), interpolation=cv2.INTER_LINEAR) > 64
    k_dil = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (33, 33))
    bg_mask = cv2.dilate(win_scaled.astype(np.uint8) * 255, k_dil)
    # Clip strictly inside outer roofline & door sill so `car_interior_bg` NEVER peeks outside the car!
    car_alpha_bin = (np.array(body_im)[:, :, 3] > 20) | win_scaled
    bg_mask = (bg_mask > 127) & car_alpha_bin

    int_rgba = np.array(int_car_aligned).copy()
    # Identify far passenger window glass panes (bright blue-tinted glass; keeps dark seat/headrest/pillars/wheel 100% opaque!)
    ir, ig, ib = int_rgba[:, :, 0].astype(np.float32), int_rgba[:, :, 1].astype(np.float32), int_rgba[:, :, 2].astype(np.float32)
    ilum_a = 0.299 * ir + 0.587 * ig + 0.114 * ib
    is_far_glass = bg_mask & (ilum_a > 108.0) & ((ib - ir) > 4.0)
    # Keep only sizable connected glass regions (main right pane + narrow left pane behind headrest)
    n_cc, cc_lbl, cc_stats, _ = cv2.connectedComponentsWithStats(is_far_glass.astype(np.uint8), connectivity=8)
    glass_clean = np.zeros_like(is_far_glass)
    for cid in range(1, n_cc):
        if cc_stats[cid, cv2.CC_STAT_AREA] >= 60:
            glass_clean |= (cc_lbl == cid)
    # Smooth 1px edge so glass blends softly into the dark interior window frame
    glass_f = cv2.GaussianBlur(glass_clean.astype(np.float32), (3, 3), 0.7)
    # Base tinted glass ~36% opaque (alpha=92), diagonal specular reflection glare ~54% opaque (alpha=138)
    glare_f = np.clip((ilum_a - 175.0) / 45.0, 0.0, 1.0)
    glass_target_a = 92.0 + 46.0 * glare_f
    int_alpha = np.where(bg_mask, 255.0 * (1.0 - glass_f) + glass_target_a * glass_f, 0.0)
    int_rgba[:, :, 3] = np.clip(int_alpha, 0, 255).astype(np.uint8)
    int_crop, int_c_px, _ = tight_crop_with_center(int_rgba, pad=2)
    int_crop.save(os.path.join(NAMED_DIR, "car_interior_bg.png"))

    int_cx_sp = int_c_px[0] - bw * 0.5
    int_cy_sp = tire_bot_y - int_c_px[1]
    print(f"Saved car_interior_bg.png {int_crop.size} (semi-transparent far glass!) Spine center=({int_cx_sp:.2f}, {int_cy_sp:.2f})")
    return body_im, int_crop, (int_cx_sp, int_cy_sp), ub_crop, (ub_cx_sp, ub_cy_sp), sill_crop, (sill_cx_sp, sill_cy_sp)


def add_rounded_shoulder_cap(arr, cap_center, cap_rx, cap_ry):
    """Add a clean solid dark-navy rounded shoulder overlap cap behind an arm slice
    (no harsh inner ring outline!) so the navy sleeve melts seamlessly into the navy torso."""
    h, w = arr.shape[:2]
    cap = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(cap)
    cx, cy = cap_center
    d.ellipse((cx - cap_rx, cy - cap_ry, cx + cap_rx, cy + cap_ry), fill=(44, 45, 55, 255))
    cap.alpha_composite(Image.fromarray(arr, "RGBA"))
    return np.array(cap)


def _draw_cartoon_sleeve(
    pw, ph, p0, r0, p1, r1,
    stripes=False,
    stripe_side=-1.0,
    stripe_offsets=(-0.56, -0.18),
    stripe_half_w=0.115,
    bulge=0.08,
    stroke_px=2.5,
    skip_zones=(),
    ss=4,
):
    """Render a 4x-supersampled, razor-clean cartoon tracksuit sleeve capsule matching Kep's exact
    navy palette, cel+soft shading, continuous 2 off-white Adidas stripes (when `stripes=True`),
    and crisp #0E0B0A outer ink outline with selective skip zones (zero spikes, zero neuroslop!)."""
    sw, sh = pw * ss, ph * ss
    x0, y0 = float(p0[0]) * ss, float(p0[1]) * ss
    x1, y1 = float(p1[0]) * ss, float(p1[1]) * ss
    R0, R1 = float(r0) * ss, float(r1) * ss
    st_px = float(stroke_px) * ss

    dx, dy = x1 - x0, y1 - y0
    L = max(1e-4, float(np.hypot(dx, dy)))
    ux, uy = dx / L, dy / L
    # Unit normal pointing to the LEFT of p0->p1 in screen coords (or flipped via stripe_side)
    nx, ny = -uy, ux

    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    px, py = xx - x0, yy - y0
    proj = px * ux + py * uy
    t_raw = proj / L
    t = np.clip(t_raw, 0.0, 1.0)
    cx = x0 + t * dx
    cy = y0 + t * dy
    dist = np.hypot(xx - cx, yy - cy)

    # Slight organic tracksuit sleeve fullness in the middle of the segment
    rad = (R0 * (1.0 - t) + R1 * t) * (1.0 + bulge * np.sin(np.pi * t))
    signed_lat = ((xx - cx) * nx + (yy - cy) * ny) / np.maximum(rad, 1.0)
    # Orient `s` so s < 0 is the outer/lit/stripe side and s > 0 is the inner/shadow side
    s = signed_lat * float(stripe_side)

    # Anti-aliased fill mask & outer ink outline mask
    aa = 1.4
    fill_a = np.clip((rad + aa * 0.5 - dist) / aa, 0.0, 1.0)
    out_a = np.clip((rad + st_px + aa * 0.5 - dist) / aa, 0.0, 1.0)

    # Selective outline suppression zones (e.g. torso shoulder socket or inner-elbow blend wedge)
    keep_out = np.ones((sh, sw), dtype=np.float32)
    for z in skip_zones:
        if z[0] == "circle":
            _, zx, zy, zr = z
            d_z = np.hypot(xx - zx * ss, yy - zy * ss)
            keep_out *= np.clip((d_z - (zr - 4.5) * ss) / (9.0 * ss), 0.0, 1.0)
        elif z[0] == "wedge":
            _, zx, zy, vx, vy, r_max, cos_thr = z
            rx, ry = xx - zx * ss, yy - zy * ss
            d_z = np.hypot(rx, ry)
            dot = (rx * vx + ry * vy) / np.maximum(d_z, 1e-4)
            # Smooth transition on both angle and radius
            ang_w = np.clip((dot - cos_thr) / 0.24, 0.0, 1.0)
            rad_w = np.clip(((r_max + 2.5) * ss - d_z) / (6.0 * ss), 0.0, 1.0)
            keep_out *= (1.0 - ang_w * rad_w)

    # Exact Kep tracksuit navy palette (sampled from car_kep_cringe_v1_airkiss & car_kep_arm_l_gun_fore)
    # Soft cylindrical shading + subtle cartoon cel-shadow band on inner side (s > 0.28)
    cel_sh = np.clip((s - 0.24) / 0.16, 0.0, 1.0)
    soft_lit = np.clip((-s + 0.55) / 1.25, 0.0, 1.0)
    end_sh = np.clip((t - 0.72) / 0.28, 0.0, 1.0) * 0.35

    col_lit = np.array([50.0, 49.0, 58.0], dtype=np.float32)
    col_mid = np.array([44.0, 43.0, 52.0], dtype=np.float32)
    col_shd = np.array([31.0, 30.0, 38.0], dtype=np.float32)

    rgb = np.empty((sh, sw, 3), dtype=np.float32)
    for ch in range(3):
        base_c = col_mid[ch] * (1.0 - soft_lit) + col_lit[ch] * soft_lit
        base_c = base_c * (1.0 - cel_sh) + col_shd[ch] * cel_sh
        base_c = base_c * (1.0 - end_sh) + col_shd[ch] * end_sh
        rgb[:, :, ch] = base_c

    if stripes:
        # Two continuous crisp off-white Adidas stripes flowing smoothly from shoulder (t=0) to elbow (t=1)
        # Slight cylindrical perspective curve near the rounded elbow end
        s_curve = s + 0.06 * (t ** 2)
        # Also trim smoothly right past the sleeve silhouette (inside fill_a)
        stripe_col_hi = np.array([243.0, 230.0, 215.0], dtype=np.float32)
        stripe_col_lo = np.array([224.0, 210.0, 195.0], dtype=np.float32)
        seam_col = np.array([20.0, 18.0, 22.0], dtype=np.float32)
        seam_w = 0.036

        for so in stripe_offsets:
            ds = np.abs(s_curve - so)
            # Crisp dark seam border flanking each stripe (authentic hand-inked look)
            seam_m = np.clip((stripe_half_w + seam_w - ds) / 0.022, 0.0, 1.0)
            st_m = np.clip((stripe_half_w - ds) / 0.022, 0.0, 1.0)
            for ch in range(3):
                sc_val = stripe_col_hi[ch] * (1.0 - end_sh * 1.4) + stripe_col_lo[ch] * (end_sh * 1.4)
                rgb[:, :, ch] = rgb[:, :, ch] * (1.0 - seam_m * 0.72) + seam_col[ch] * (seam_m * 0.72)
                rgb[:, :, ch] = rgb[:, :, ch] * (1.0 - st_m) + sc_val * st_m

    # Composite crisp #0E0B0A outer outline BEHIND the fill
    outline_rgb = np.array([14.0, 11.0, 10.0], dtype=np.float32)
    eff_out_a = np.maximum(fill_a, out_a * keep_out)
    # Where fill_a < 1 and eff_out_a > 0, blend outline color -> fill color cleanly
    final_rgb = np.empty((sh, sw, 3), dtype=np.float32)
    for ch in range(3):
        final_rgb[:, :, ch] = outline_rgb[ch] * (1.0 - fill_a) + rgb[:, :, ch] * fill_a

    rgba_hi = np.zeros((sh, sw, 4), dtype=np.uint8)
    rgba_hi[:, :, :3] = np.clip(final_rgb, 0, 255).astype(np.uint8)
    rgba_hi[:, :, 3] = np.clip(eff_out_a * 255.0, 0, 255).astype(np.uint8)

    im_lo = Image.fromarray(rgba_hi, "RGBA").resize((pw, ph), Image.Resampling.LANCZOS)
    return np.array(im_lo)


def _draw_tapered_capsule(pw, ph, p0, r0, p1, r1, fill_outer=(42, 43, 52), fill_inner=(28, 29, 36)):
    """Draw a smooth, subtly shaded full-width tracksuit sleeve capsule between p0 (radius r0) and p1 (radius r1).
    Returns RGBA numpy array (ph, pw, 4) with NO artificial interior ring outline."""
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])
    dx, dy = x1 - x0, y1 - y0
    L = max(1e-4, float(np.hypot(dx, dy)))
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux

    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
    px, py = xx - x0, yy - y0
    t = np.clip((px * ux + py * uy) / L, 0.0, 1.0)
    cx = x0 + t * dx
    cy = y0 + t * dy
    dist = np.hypot(xx - cx, yy - cy)
    rad = r0 * (1.0 - t) + r1 * t

    # Crisp 1.2px anti-aliased alpha edge
    alpha = np.clip((rad + 0.6 - dist) / 1.2, 0.0, 1.0)
    # Subtle cylindrical shading across sleeve width
    side = np.clip((px * nx + py * ny) / np.maximum(rad, 1.0) * 0.5 + 0.5, 0.0, 1.0)
    out = np.zeros((ph, pw, 4), dtype=np.uint8)
    for ch in range(3):
        out[:, :, ch] = np.clip(fill_inner[ch] * (1.0 - side) + fill_outer[ch] * side, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return out


def _add_selective_outline(rgba_arr, stroke_px=3, skip_zones=()):
    """Add a crisp #0E0B0A cartoon outline around the OUTER silhouette of `rgba_arr`,
    skipping specified soft-blend zones (like the shoulder socket or the inner elbow overlap arc
    where `fore` blends into `upper` with ZERO artificial black circle across the sleeve!)."""
    ph, pw = rgba_arr.shape[:2]
    a = rgba_arr[:, :, 3]
    mask = (a > 120).astype(np.uint8)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (stroke_px * 2 + 1, stroke_px * 2 + 1))
    dil = cv2.dilate(mask, k)
    ring = (dil > 0) & (mask == 0)

    # Exclude skip_zones: list of ("circle", cx, cy, r) or ("halfplane", cx, cy, vx, vy, min_dot)
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
    keep = np.ones((ph, pw), dtype=np.float32)
    for z in skip_zones:
        if z[0] == "circle":
            _, zx, zy, zr = z
            d = np.hypot(xx - zx, yy - zy)
            keep *= np.clip((d - (zr - 2.0)) / 4.0, 0.0, 1.0)
        elif z[0] == "wedge":
            # Suppress outline on the inner-elbow cap arc pointing along unit vector (vx, vy)
            _, zx, zy, vx, vy, r_max, cos_thr = z
            rx, ry = xx - zx, yy - zy
            d = np.hypot(rx, ry)
            dot = (rx * vx + ry * vy) / np.maximum(d, 1e-4)
            in_wedge = (d <= r_max) & (dot >= cos_thr)
            wf = cv2.GaussianBlur(in_wedge.astype(np.float32), (5, 5), 1.2)
            keep *= (1.0 - wf)

    ring_f = cv2.GaussianBlur(ring.astype(np.float32), (3, 3), 0.5) * keep
    out_layer = np.zeros((ph, pw, 4), dtype=np.uint8)
    out_layer[:, :, 0] = 14
    out_layer[:, :, 1] = 11
    out_layer[:, :, 2] = 10
    out_layer[:, :, 3] = np.clip(ring_f * 255.0, 0, 255).astype(np.uint8)

    base = Image.fromarray(out_layer, "RGBA")
    base.alpha_composite(Image.fromarray(rgba_arr, "RGBA"))
    return np.array(base)


def split_arm_at_elbow(
    arm_im, arm_center_sp, elbow_px, cap_r, upper_poly, fore_poly,
    sh_px, sh_r, wr_px, wr_r,
    cap_fill_outer=(44, 45, 55), cap_fill_inner=(28, 29, 36),
):
    """Split a bent arm sprite at the elbow into two COMPLETE full-cylinder overlapping pieces:
      - `upper` (shoulder -> elbow, drawn BEHIND `fore`): completes missing inner-bicep volume hidden in
        the bent source pose + crisp #0E0B0A outer silhouette (borderless at shoulder socket).
      - `fore`  (elbow -> wrist -> hand, drawn IN FRONT of `upper`): completes missing inner-forearm volume
        into a smooth rounded elbow cap + crisp #0E0B0A outer silhouette ONLY on the outer edges
        (ZERO black ring cutting across the sleeve!).
    Result stays 100% solid, full-width, and cartoon-clean across extreme angles (-35 to +55 deg)!"""
    w, h = arm_im.size
    pad = 28
    pw, ph = w + pad * 2, h + pad * 2
    arr = np.array(arm_im)

    ex, ey = elbow_px[0] + pad, elbow_px[1] + pad
    sx, sy = sh_px[0] + pad, sh_px[1] + pad
    wx, wy = wr_px[0] + pad, wr_px[1] + pad
    u_poly_p = [(x + pad, y + pad) for x, y in upper_poly]
    f_poly_p = [(x + pad, y + pad) for x, y in fore_poly]

    src_pad = np.zeros((ph, pw, 4), dtype=np.uint8)
    src_pad[pad:pad + h, pad:pad + w] = arr

    def _build_piece(poly_p, p_other, r_other, is_fore=False):
        m = poly_mask((ph, pw), poly_p) > 0
        # Smooth feather along cut edge so hand-drawn outer sleeve melts invisibly into completed inner sleeve!
        mf = cv2.GaussianBlur(m.astype(np.float32), (9, 9) if not is_fore else (5, 5), 2.2 if not is_fore else 1.0)
        piece = src_pad.copy()
        piece[:, :, 3] = np.clip(piece[:, :, 3].astype(np.float32) * mf, 0, 255).astype(np.uint8)

        # 1) Complete full-width sleeve capsule BEHIND the hand-drawn pixels
        cap_arr = _draw_tapered_capsule(pw, ph, p_other, r_other, (ex, ey), cap_r, cap_fill_outer, cap_fill_inner)

        # 2) Outline ONLY the capsule silhouette (preserving 100% original crisp lineart weight on hand/cuff/sleeve!):
        #    - On `upper`: skip shoulder socket so it plugs seamlessly into navy torso
        #    - On `fore`:  skip inner-elbow overlap wedge pointing toward shoulder AND cuff end (already outlined!)
        if not is_fore:
            skips = [("circle", sx, sy, sh_r + 6.0)]
        else:
            vx, vy = sx - ex, sy - ey
            vl = max(1e-4, float(np.hypot(vx, vy)))
            vx, vy = vx / vl, vy / vl
            skips = [
                ("wedge", ex, ey, vx, vy, cap_r + 7.0, 0.25),
                ("circle", wx, wy, wr_r + 4.0),
            ]
        cap_outlined = _add_selective_outline(cap_arr, stroke_px=2, skip_zones=skips)
        comp = Image.fromarray(cap_outlined, "RGBA")
        comp.alpha_composite(Image.fromarray(piece, "RGBA"))
        return tight_crop_with_center(np.array(comp), pad=2)

    u_crop, u_c, _ = _build_piece(u_poly_p, (sx, sy), sh_r, is_fore=False)
    f_crop, f_c, _ = _build_piece(f_poly_p, (wx, wy), wr_r, is_fore=True)

    ax, ay = arm_center_sp
    def _pad_px_to_sp(qx, qy):
        return (ax + ((qx - pad) - w * 0.5), ay + (h * 0.5 - (qy - pad)))

    return u_crop, _pad_px_to_sp(u_c[0], u_c[1]), f_crop, _pad_px_to_sp(f_c[0], f_c[1]), _pad_px_to_sp(ex, ey)


def main():
    # Step A: Precision car window & wheel-arch cutouts + semi-transparent interior + underbody + door sill
    car_body_im, car_int_im, car_int_sp, car_ub_im, car_ub_sp, car_sill_im, car_sill_sp = build_precision_car_and_interior()

    # Step B: Load `car_kep_base_v3.png` (804 x 702)
    base_im = Image.open(os.path.join(KEP_DIR, "car_kep_base_v3.png")).convert("RGBA")
    base_arr = np.array(base_im)

    # 1. CLEAN GENERATED TORSO (`car_kep_torso_v2.png`) from `car_kep_torso_gen.png` (ZERO holes behind arms!)
    tor_rgba = chroma_cut(os.path.join(SCRATCH_DIR, "car_kep_torso_gen.png"))
    tor_crop, tor_c_gen, _ = tight_crop_with_center(tor_rgba, pad=4)
    tor_target_w = 172
    tor_sc = tor_target_w / float(tor_crop.size[0])
    torso_sp = scale_im(tor_crop, tor_sc)
    torso_sp.save(os.path.join(NAMED_DIR, "car_kep_torso_v2.png"))
    torso_sp_pos = (-40.0, 246.0 + torso_sp.size[1] * 0.5 - 6.0)
    print(f"Saved generated hole-free car_kep_torso_v2.png {torso_sp.size} at Spine {torso_sp_pos}")

    # 2. PRECISION BASE HEAD (`car_kep_head_troll.png`)
    head_base_poly = [
        (165, 0), (468, 0), (468, 266), (374, 270),
        (345, 342), (316, 376), (274, 390), (225, 384),
        (194, 353), (186, 282), (165, 258),
    ]
    head_base_arr = cut_poly_rgba(base_arr, head_base_poly, feather=1, keep_largest_cc=True)
    head_base_crop, head_base_c, _ = tight_crop_with_center(head_base_arr)
    head_base_sp = scale_im(head_base_crop, BASE_SCALE)
    neck_pivot_base_px = (305.0, 368.0)

    # 3. PRECISION RIGHT ARM lowered to grip the LOWER rim of the steering wheel (`car_kep_arm_r.png`)!
    #    Drawn BEHIND `car_body` so the arm descends smoothly down inside the cabin behind the door sill
    #    with ZERO awkward chopping by the windshield A-pillar!
    arm_r_poly = [
        (394, 348), (460, 342), (804, 280), (804, 520),
        (540, 540), (430, 495), (396, 448), (386, 396),
    ]
    arm_r_arr = cut_poly_rgba(base_arr, arm_r_poly, feather=1, keep_largest_cc=True)
    arm_r_arr = add_rounded_shoulder_cap(arm_r_arr, (414, 400), 28, 36)
    arm_r_crop, arm_r_c, _ = tight_crop_with_center(arm_r_arr)
    arm_r_sx = BASE_SCALE * 0.78
    arm_r_sy = BASE_SCALE * 0.88
    arm_r_rot_deg = -33.0
    arm_r_sp_raw = arm_r_crop.resize(
        (max(4, int(round(arm_r_crop.size[0] * arm_r_sx))), max(4, int(round(arm_r_crop.size[1] * arm_r_sy)))),
        Image.Resampling.LANCZOS,
    )
    arm_r_sp = arm_r_sp_raw.rotate(arm_r_rot_deg, resample=Image.Resampling.BICUBIC, expand=True)
    sh_r_base = px_to_sp(416.0, 396.0)
    sh_r_sp = (sh_r_base[0] - 6.0, sh_r_base[1] - 14.0)
    def _xform_arm_r(px, py):
        dx = (px - 416.0) * arm_r_sx
        dy = (396.0 - py) * arm_r_sy
        rad = np.radians(arm_r_rot_deg)
        return (sh_r_sp[0] + dx * np.cos(rad) - dy * np.sin(rad),
                sh_r_sp[1] + dx * np.sin(rad) + dy * np.cos(rad))
    arm_r_sp_pos = _xform_arm_r(arm_r_c[0], arm_r_c[1])
    el_r_sp = _xform_arm_r(555.0, 456.0)
    wr_r_sp = _xform_arm_r(728.0, 384.0)

    # 4. PRECISION HANGING LEFT ARM (`car_kep_arm_l_hang`) — cleaned & split at elbow!
    arm_l_hang_poly = [
        (162, 356), (208, 382), (208, 428), (166, 488),
        (134, 498), (186, 514), (242, 535), (305, 560),
        (356, 610), (356, 702), (200, 702), (0, 620),
        (0, 460), (88, 380),
    ]
    arm_l_hang_arr = cut_poly_rgba(base_arr, arm_l_hang_poly, feather=1, keep_largest_cc=True)
    arm_l_hang_arr = add_rounded_shoulder_cap(arm_l_hang_arr, (190, 412), 28, 34)
    arm_l_hang_crop, arm_l_hang_c, _ = tight_crop_with_center(arm_l_hang_arr)
    arm_l_hang_sp = scale_im(arm_l_hang_crop, BASE_SCALE)
    # Remove tiny dark door-sill sliver behind the dangling wrist (right of hand knuckles, dark lum < 95)
    h_arr_c = np.array(arm_l_hang_sp).copy()
    hlum = 0.299 * h_arr_c[:, :, 0] + 0.587 * h_arr_c[:, :, 1] + 0.114 * h_arr_c[:, :, 2]
    h_arr_c[84:108, 122:, 3] = np.where(hlum[84:108, 122:] < 95, 0, h_arr_c[84:108, 122:, 3])
    arm_l_hang_sp = Image.fromarray(h_arr_c, "RGBA")
    arm_l_hang_sp_pos = px_to_sp(*arm_l_hang_c)

    shoulder_l_base_px = (184.0, 412.0)
    sh_l_sp = px_to_sp(*shoulder_l_base_px)

    # 5. PRECISION 3 TAUNT HEADS + KISS & GUN ARMS (with rounded shoulder caps!)
    base_head_h = head_base_crop.size[1]

    def slice_variant(filename, head_poly, head_neck_px, arm_poly=None, arm_shoulder_px=None, arm_extra_scale=1.0, arm_nudge=(0.0, 0.0)):
        vim = Image.open(os.path.join(KEP_DIR, filename)).convert("RGBA")
        varr = np.array(vim)

        h_arr = cut_poly_rgba(varr, head_poly, feather=1, keep_largest_cc=True)
        h_crop, h_c, _ = tight_crop_with_center(h_arr)
        v_scale_to_base = base_head_h / float(h_crop.size[1])
        v_sp_scale = v_scale_to_base * BASE_SCALE

        h_sp = scale_im(h_crop, v_sp_scale)
        h_dx_sp = (h_c[0] - head_neck_px[0]) * v_sp_scale
        h_dy_sp = (head_neck_px[1] - h_c[1]) * v_sp_scale

        if arm_poly is None:
            return (h_sp, (h_dx_sp, h_dy_sp)), None, v_sp_scale

        a_arr = cut_poly_rgba(varr, arm_poly, feather=1, keep_largest_cc=True)
        a_arr = add_rounded_shoulder_cap(a_arr, (int(arm_shoulder_px[0]), int(arm_shoulder_px[1])), 36, 46)
        a_crop, a_c, _ = tight_crop_with_center(a_arr)
        a_sp_scale = v_sp_scale * arm_extra_scale
        a_sp = scale_im(a_crop, a_sp_scale)
        a_dx_sp = (a_c[0] - arm_shoulder_px[0]) * a_sp_scale + arm_nudge[0]
        a_dy_sp = (arm_shoulder_px[1] - a_c[1]) * a_sp_scale + arm_nudge[1]
        return (h_sp, (h_dx_sp, h_dy_sp)), (a_sp, (a_dx_sp, a_dy_sp)), v_sp_scale

    # V1: Air-Kiss (precision poly dipping cleanly between right edge of palm/cuff & hood spike — zero box chop!)
    v1_head_poly = [
        (250, 0), (655, 0), (655, 368), (534, 372),
        (490, 465), (432, 514), (350, 522), (298, 488),
        (285, 370), (250, 340),
    ]
    v1_arm_poly = [
        (0, 370), (254, 370), (258, 542), (288, 544), (356, 560),
        (376, 625), (345, 725), (270, 845), (145, 865),
        (100, 740), (110, 580), (0, 560),
    ]
    (h_kiss, h_kiss_off), (a_kiss, a_kiss_off), sc_v1 = slice_variant(
        "car_kep_cringe_v1_airkiss.png",
        v1_head_poly, (425.0, 495.0),
        v1_arm_poly, (325.0, 618.0),
        arm_extra_scale=0.92,
        arm_nudge=(-2.0, 6.0),
    )

    # V4: Cross-Eyed Tongue Head
    v4_head_poly = [
        (195, 0), (605, 0), (605, 355), (528, 390),
        (488, 366), (464, 448), (402, 526), (312, 542),
        (248, 510), (225, 380), (195, 355),
    ]
    (h_tongue, h_tongue_off), _, _ = slice_variant(
        "car_kep_cringe_v4_tongue_wave.png",
        v4_head_poly, (375.0, 512.0),
    )

    # V5: Finger-Gun
    v5_head_poly = [
        (290, 0), (690, 0), (690, 372), (566, 382),
        (530, 472), (465, 522), (382, 528), (332, 495),
        (318, 375), (290, 345),
    ]
    v5_arm_poly = [
        (0, 415), (248, 415), (288, 610), (388, 580),
        (430, 650), (415, 765), (335, 875), (225, 888),
        (135, 745), (0, 665),
    ]
    (h_gun, h_gun_off), (a_gun, a_gun_off), sc_v5 = slice_variant(
        "car_kep_cringe_v5_fingergun.png",
        v5_head_poly, (460.0, 502.0),
        v5_arm_poly, (375.0, 645.0),
        arm_extra_scale=0.88,
        arm_nudge=(0.0, 4.0),
    )

    # 6. SPLIT ALL 4 LEFT ARMS CLEANLY AT THE ELBOW INTO COMPLETE FULL-CYLINDER `upper` + `fore`!
    # 6A. HANG split
    hang_u, hang_u_c, hang_f, hang_f_c, el_l_sp = split_arm_at_elbow(
        arm_l_hang_sp, arm_l_hang_sp_pos,
        elbow_px=(26.0, 78.0), cap_r=17.5,
        upper_poly=[(0, 0), (120, 0), (120, 62), (62, 65), (38, 86), (0, 86)],
        fore_poly=[(0, 62), (48, 62), (82, 74), (151, 84), (151, 158), (0, 158)],
        sh_px=(76.0, 26.0), sh_r=17.0, wr_px=(88.0, 92.0), wr_r=14.0,
    )
    # 6B. KISS split — razor-clean cartoon upper arm (continuous 2 stripes shoulder->elbow, ZERO spike/neuroslop!)
    #     + clean stripe-free forearm sleeve (in palm-up pose stripes are on the unseen far side!) + intact hand & cuff!
    kiss_c_sp = (sh_l_sp[0] + a_kiss_off[0], sh_l_sp[1] + a_kiss_off[1])
    kw, kh = a_kiss.size
    k_pad = 28
    kpw, kph = kw + k_pad * 2, kh + k_pad * 2
    k_ex, k_ey = 66.0 + k_pad, 120.0 + k_pad
    k_sx, k_sy = 96.0 + k_pad, 74.0 + k_pad
    k_wx, k_wy = 58.0 + k_pad, 74.0 + k_pad

    def _k_pad_to_sp(qx, qy):
        return (kiss_c_sp[0] + ((qx - k_pad) - kw * 0.5), kiss_c_sp[1] + (kh * 0.5 - (qy - k_pad)))

    # Upper arm: 4x supersampled clean navy sleeve + 2 continuous off-white Adidas stripes all the way to elbow!
    # Skip outline only on the torso-facing shoulder side so it melts cleanly into `car_kep_torso_v2`
    # while keeping a razor-crisp outer silhouette against the wooden window boards!
    ku_arr = _draw_cartoon_sleeve(
        kpw, kph,
        p0=(k_sx + 2.0, k_sy - 3.0), r0=17.2,
        p1=(k_ex, k_ey), r1=17.5,
        stripes=True, stripe_side=-1.0,
        stripe_offsets=(-0.56, -0.18), stripe_half_w=0.112,
        bulge=0.07, stroke_px=2.5,
        skip_zones=[("circle", k_sx + 8.0, k_sy - 2.0, 18.0)],
    )
    kiss_u, ku_c_px, _ = tight_crop_with_center(ku_arr, pad=2)
    kiss_u_c = _k_pad_to_sp(ku_c_px[0], ku_c_px[1])

    # Forearm: clean stripe-free dark-navy sleeve (matching `gun_f` & `wave_f`!) + 100% intact original hand & ribbed cuff!
    k_vx, k_vy = k_sx - k_ex, k_sy - k_ey
    k_vl = max(1e-4, float(np.hypot(k_vx, k_vy)))
    kf_sleeve = _draw_cartoon_sleeve(
        kpw, kph,
        p0=(k_wx + 1.0, k_wy - 5.0), r0=15.4,
        p1=(k_ex, k_ey), r1=17.5,
        stripes=False, stripe_side=-1.0,
        bulge=0.10, stroke_px=2.5,
        skip_zones=[
            ("wedge", k_ex, k_ey, k_vx / k_vl, k_vy / k_vl, 17.5 + 7.0, 0.24),
            ("circle", k_wx + 1.0, k_wy - 14.0, 13.5),
        ],
    )
    # Extract ONLY the intact crisp hand + ribbed cuff from `a_kiss` (strictly above bottom cuff ink line -> zero stripes!)
    kiss_src_pad = np.zeros((kph, kpw, 4), dtype=np.uint8)
    kiss_src_pad[k_pad:k_pad + kh, k_pad:k_pad + kw] = np.array(a_kiss)
    kiss_hand_cuff_poly = [
        (x + k_pad, y + k_pad) for x, y in [
            (0, 0), (80, 0), (80, 62), (76, 68),
            (70, 71), (60, 73), (50, 71), (42, 66),
            (40, 56), (0, 56),
        ]
    ]
    kiss_hc_arr = cut_poly_rgba(kiss_src_pad, kiss_hand_cuff_poly, feather=1, keep_largest_cc=True)
    kf_comp = Image.fromarray(kf_sleeve, "RGBA")
    kf_comp.alpha_composite(Image.fromarray(kiss_hc_arr, "RGBA"))
    kiss_f, kf_c_px, _ = tight_crop_with_center(np.array(kf_comp), pad=2)
    kiss_f_c = _k_pad_to_sp(kf_c_px[0], kf_c_px[1])
    kiss_el_sp = _k_pad_to_sp(k_ex, k_ey)

    # 6C. GUN split (clean continuous-stripe upper arm matching `kiss_u` + crisp stripe-free `gun_f`!)
    gun_c_sp = (sh_l_sp[0] + a_gun_off[0], sh_l_sp[1] + a_gun_off[1])
    _, _, gun_f, gun_f_c, gun_el_sp = split_arm_at_elbow(
        a_gun, gun_c_sp,
        elbow_px=(95.0, 108.0), cap_r=16.5,
        upper_poly=[(92, 30), (128, 30), (128, 133), (88, 133), (92, 88)],
        fore_poly=[(0, 0), (82, 0), (83, 72), (102, 106), (100, 133), (0, 133)],
        sh_px=(107.0, 56.0), sh_r=16.5, wr_px=(60.0, 68.0), wr_r=15.5,
    )
    gw0, gh0 = a_gun.size
    g_pad = 28
    gpw, gph = gw0 + g_pad * 2, gh0 + g_pad * 2
    g_sx, g_sy = 107.0 + g_pad, 56.0 + g_pad
    g_ex, g_ey = 95.0 + g_pad, 108.0 + g_pad
    gu_arr = _draw_cartoon_sleeve(
        gpw, gph,
        p0=(g_sx + 1.0, g_sy - 2.0), r0=16.5,
        p1=(g_ex, g_ey), r1=16.5,
        stripes=True, stripe_side=-1.0,
        stripe_offsets=(-0.56, -0.18), stripe_half_w=0.112,
        bulge=0.06, stroke_px=2.5,
        skip_zones=[("circle", g_sx + 7.0, g_sy - 2.0, 17.5)],
    )
    gun_u, gu_c_px, _ = tight_crop_with_center(gu_arr, pad=2)
    gun_u_c = (
        gun_c_sp[0] + ((gu_c_px[0] - g_pad) - gw0 * 0.5),
        gun_c_sp[1] + (gh0 * 0.5 - (gu_c_px[1] - g_pad)),
    )

    # 6D. THICK WAVING ARM (`wave_upper` + `wave_fore`) — complete full-cylinder sleeve + 4-finger waving palm!
    wave_rgba = chroma_cut(os.path.join(SCRATCH_DIR, "car_kep_arm_l_wave_gen.png"))
    wave_crop_raw, _, _ = tight_crop_with_center(wave_rgba, pad=4)
    # Extract ONLY the crisp 4-finger open waving hand (strictly skin/palm above original dark cuff line!)
    ww_r, wh_r = wave_crop_raw.size
    wave_hand_poly = [
        (0, 0), (int(ww_r * 0.48), 0), (int(ww_r * 0.48), int(wh_r * 0.34)),
        (int(ww_r * 0.36), int(wh_r * 0.41)), (int(ww_r * 0.22), int(wh_r * 0.44)),
        (0, int(wh_r * 0.44)),
    ]
    wh_arr = cut_poly_rgba(np.array(wave_crop_raw), wave_hand_poly, feather=1, keep_largest_cc=True)
    # Remove any dark navy cuff pixels at bottom of wrist (keep warm peach skin + black outer outline cleanly)
    wh_crop, _, _ = tight_crop_with_center(wh_arr, pad=2)
    wh_sc = 72.0 / float(wh_crop.size[0])
    wave_hand_sp = scale_im(wh_crop, wh_sc)

    # Build thick completed `wave_fore` using the EXACT same capsule-completed forearm sleeve as `gun_fore`!
    gw, gh = a_gun.size
    w_pad_l, w_pad_t = 34, 28
    wf_canvas = Image.new("RGBA", (gw + w_pad_l + 28, gh + w_pad_t + 28), (0, 0, 0, 0))
    # 1) Completed thick forearm sleeve + ribbed cuff (outline ONLY on capsule, leaving cuff lip crisp!)
    gun_sleeve_only_poly = [
        (38, 66), (76, 51), (83, 72), (102, 106), (100, 133), (40, 133), (36, 92),
    ]
    gun_sl_arr = cut_poly_rgba(np.array(a_gun), gun_sleeve_only_poly, feather=1, keep_largest_cc=True)
    sl_cap_arr = _draw_tapered_capsule(gw, gh, (65.0, 76.0), 14.5, (95.0, 108.0), 16.5)
    vx_w, vy_w = 107.0 - 95.0, 56.0 - 108.0
    vl_w = float(np.hypot(vx_w, vy_w))
    sl_cap_outlined = _add_selective_outline(
        sl_cap_arr, stroke_px=2,
        skip_zones=[
            ("wedge", 95.0, 108.0, vx_w / vl_w, vy_w / vl_w, 16.5 + 7.0, 0.25),
            ("circle", 65.0, 76.0, 19.0),
        ],
    )
    sl_comp = Image.fromarray(sl_cap_outlined, "RGBA")
    sl_comp.alpha_composite(Image.fromarray(gun_sl_arr, "RGBA"))
    # 2) Seat open waving hand cleanly behind the ribbed cuff lip
    hand_rot = wave_hand_sp.rotate(-6.0, resample=Image.Resampling.BICUBIC, expand=True)
    hx0 = int(round(58 + w_pad_l - hand_rot.size[0] * 0.58))
    hy0 = int(round(62 + w_pad_t - hand_rot.size[1] * 0.86))
    wf_canvas.alpha_composite(hand_rot, (hx0, hy0))
    wf_canvas.alpha_composite(sl_comp, (w_pad_l, w_pad_t))

    wave_f, wf_c_px, _ = tight_crop_with_center(np.array(wf_canvas), pad=2)
    wave_f_c = (
        gun_c_sp[0] + ((wf_c_px[0] - w_pad_l) - gw * 0.5),
        gun_c_sp[1] + (gh * 0.5 - (wf_c_px[1] - w_pad_t)),
    )
    wave_u, wave_u_c = gun_u.copy(), gun_u_c
    wave_el_sp = gun_el_sp
    wave_wr_sp = (gun_c_sp[0] + (57.0 - gw * 0.5), gun_c_sp[1] + (gh * 0.5 - 59.0))
    wave_tip_sp = (gun_c_sp[0] + (28.0 - gw * 0.5), gun_c_sp[1] + (gh * 0.5 - 14.0))

    parts = {
        "car_kep_torso_v2": torso_sp,
        "car_kep_arm_r": arm_r_sp,
        "car_kep_head_troll": head_base_sp,
        "car_kep_head_kiss": h_kiss,
        "car_kep_head_tongue": h_tongue,
        "car_kep_head_gun": h_gun,
        # 2-piece elbow-split arms (ZERO skinning pinch/webbing across elbow!)
        "car_kep_arm_l_hang_upper": hang_u,
        "car_kep_arm_l_hang_fore": hang_f,
        "car_kep_arm_l_kiss_upper": kiss_u,
        "car_kep_arm_l_kiss_fore": kiss_f,
        "car_kep_arm_l_wave_upper": wave_u,
        "car_kep_arm_l_wave_fore": wave_f,
        "car_kep_arm_l_gun_upper": gun_u,
        "car_kep_arm_l_gun_fore": gun_f,
    }
    for name, im in parts.items():
        im.save(os.path.join(NAMED_DIR, f"{name}.png"))
        print(f"Saved {name}.png {im.size}")

    neck_sp_pos = px_to_sp(*neck_pivot_base_px)
    head_base_sp_pos = px_to_sp(*head_base_c)
    head_base_off = (head_base_sp_pos[0] - neck_sp_pos[0], head_base_sp_pos[1] - neck_sp_pos[1])

    wr_l_sp = px_to_sp(246.0, 566.0)
    tip_l_sp = px_to_sp(290.0, 658.0)

    def rel_pt(origin_v_px, pt_v_px, sc_v, nudge=(0.0, 0.0)):
        return (
            sh_l_sp[0] + (pt_v_px[0] - origin_v_px[0]) * sc_v + nudge[0],
            sh_l_sp[1] + (origin_v_px[1] - pt_v_px[1]) * sc_v + nudge[1],
        )

    layout = {
        "interior_bg_center": list(car_int_sp),
        "underbody_center": list(car_ub_sp),
        "door_sill_center": list(car_sill_sp),
        "torso_center": list(torso_sp_pos),
        "neck_pivot": list(neck_sp_pos),
        "heads": {
            "car_kep_head_troll": list(head_base_off),
            "car_kep_head_kiss": list(h_kiss_off),
            "car_kep_head_tongue": list(h_tongue_off),
            "car_kep_head_gun": list(h_gun_off),
        },
        "arm_r": {
            "center": list(arm_r_sp_pos),
            "shoulder": list(sh_r_sp),
            "elbow": list(el_r_sp),
            "wrist": list(wr_r_sp),
        },
        "arm_l_shoulder": list(sh_l_sp),
        "arm_l_variants": {
            "hang": {
                "upper_att": "car_kep_arm_l_hang_upper",
                "upper_center": list(hang_u_c),
                "fore_att": "car_kep_arm_l_hang_fore",
                "fore_center": list(hang_f_c),
                "joints": [list(sh_l_sp), list(el_l_sp), list(wr_l_sp), list(tip_l_sp)],
            },
            "kiss": {
                "upper_att": "car_kep_arm_l_kiss_upper",
                "upper_center": list(kiss_u_c),
                "fore_att": "car_kep_arm_l_kiss_fore",
                "fore_center": list(kiss_f_c),
                "joints": [
                    list(sh_l_sp),
                    list(kiss_el_sp),
                    list(rel_pt((325.0, 618.0), (210.0, 565.0), sc_v1 * 0.92, (-2.0, 6.0))),
                    list(rel_pt((325.0, 618.0), (88.0, 458.0), sc_v1 * 0.92, (-2.0, 6.0))),
                ],
            },
            "wave": {
                "upper_att": "car_kep_arm_l_wave_upper",
                "upper_center": list(wave_u_c),
                "fore_att": "car_kep_arm_l_wave_fore",
                "fore_center": list(wave_f_c),
                "joints": [list(sh_l_sp), list(wave_el_sp), list(wave_wr_sp), list(wave_tip_sp)],
            },
            "gun": {
                "upper_att": "car_kep_arm_l_gun_upper",
                "upper_center": list(gun_u_c),
                "fore_att": "car_kep_arm_l_gun_fore",
                "fore_center": list(gun_f_c),
                "joints": [
                    list(sh_l_sp),
                    list(gun_el_sp),
                    list(rel_pt((375.0, 645.0), (206.0, 650.0), sc_v5 * 0.88, (0.0, 4.0))),
                    list(rel_pt((375.0, 645.0), (68.0, 525.0), sc_v5 * 0.88, (0.0, 4.0))),
                ],
            },
        },
    }
    with open(LAYOUT_OUT, "w", encoding="utf-8") as f:
        json.dump(layout, f, indent=2)

    # Render zoomed 4-panel verification sheet on a COLORED STRIPED BACKGROUND so we directly prove:
    # 1) Far glass is semi-transparent (stripes show through!)
    # 2) Right arm lowered behind door sill on lower steering wheel (no A-pillar chop!)
    # 3) Left shoulder sticks OUT in front of B-pillar (ZERO clipping!), waist tucked behind door sill!
    # 4) Thick waving arm sleeve matching hang/kiss/gun!
    # 5) Clean 2-piece elbow-split arms!
    car_wheel = Image.open(os.path.join(NAMED_DIR, "car_wheel.png")).convert("RGBA")
    car_shadow = Image.open(os.path.join(NAMED_DIR, "car_shadow.png")).convert("RGBA")

    pw, ph = 720, 400
    sheet = Image.new("RGB", (pw * 2, ph * 2 + 240), (22, 26, 35))
    draw = ImageDraw.Draw(sheet)

    panels = [
        ("BASE: Semi-Trans Glass + Unclipped Shoulder + Lower Arm_R", "car_kep_head_troll", "hang"),
        ("TAUNT 1 (V1): 2-Piece Elbow Split Air-Kiss", "car_kep_head_kiss", "kiss"),
        ("TAUNT 2 (V4): THICK 2-Piece Elbow Split Wave Arm", "car_kep_head_tongue", "wave"),
        ("TAUNT 3 (V5): 2-Piece Elbow Split Finger-Gun", "car_kep_head_gun", "gun"),
    ]
    vsc = 0.78
    ox, gy = 360, 435

    for idx, (title, h_name, tag) in enumerate(panels):
        cv_im = Image.new("RGBA", (pw, ph), (138, 178, 210, 255))
        cd = ImageDraw.Draw(cv_im)
        # Warm sunset/building vertical test stripes behind the car so glass translucency is unmistakable!
        for sx in range(0, pw, 48):
            cd.rectangle((sx, 0, sx + 22, ph), fill=(195, 165, 130, 255))
        cd.rectangle((0, ph - 70, pw, ph), fill=(85, 92, 102, 255))

        def paste_sp(im_part, sx, sy):
            nw, nh = int(round(im_part.size[0] * vsc)), int(round(im_part.size[1] * vsc))
            rs = im_part.resize((nw, nh), Image.Resampling.LANCZOS)
            cv_im.alpha_composite(rs, (int(round(ox + sx * vsc - nw * 0.5)), int(round(gy - sy * vsc - nh * 0.5))))

        paste_sp(car_shadow, 0.0, 10.0)
        paste_sp(car_ub_im, car_ub_sp[0], car_ub_sp[1])
        paste_sp(car_wheel, -383.68, 77.86)
        paste_sp(car_wheel, 356.64, 77.86)
        # 1) FAR WINDOW (SEMI-TRANSPARENT GLASS!)
        paste_sp(car_int_im, car_int_sp[0], car_int_sp[1])
        # 2) FAR RIGHT ARM LOWERED TO BOTTOM OF STEERING WHEEL (BEHIND car_body!)
        paste_sp(arm_r_sp, arm_r_sp_pos[0], arm_r_sp_pos[1])
        # 3) PRECISION-CUT CAR BODY (B-pillar BEHIND torso so left shoulder is UNCLIPPED!)
        paste_sp(car_body_im, 0.0, 205.75)
        # 4) TORSO (IN FRONT of B-pillar -> left shoulder leans freely out of window!)
        paste_sp(torso_sp, torso_sp_pos[0], torso_sp_pos[1])
        # 5) DOOR SILL OVERLAY (tucks lower waist cleanly inside the red door!)
        paste_sp(car_sill_im, car_sill_sp[0], car_sill_sp[1])
        # 6) HEAD LEANING OUT
        hoff = layout["heads"][h_name]
        paste_sp(parts[h_name], neck_sp_pos[0] + hoff[0], neck_sp_pos[1] + hoff[1])
        # 7) 2-PIECE ELBOW-SPLIT NEAR LEFT ARM (upper behind fore!)
        av = layout["arm_l_variants"][tag]
        paste_sp(parts[av["upper_att"]], av["upper_center"][0], av["upper_center"][1])
        paste_sp(parts[av["fore_att"]], av["fore_center"][0], av["fore_center"][1])

        r_i, c_i = divmod(idx, 2)
        sheet.paste(cv_im.convert("RGB"), (c_i * pw, r_i * ph))
        draw.rectangle((c_i * pw, r_i * ph, (c_i + 1) * pw - 1, (r_i + 1) * ph - 1), outline=(45, 52, 68))
        draw.rectangle((c_i * pw + 8, r_i * ph + 6, c_i * pw + 440, r_i * ph + 26), fill=(20, 24, 34))
        draw.text((c_i * pw + 14, r_i * ph + 10), title, fill=(240, 244, 252))

    # Bottom strip: isolated elbow-split arm pieces + semi-transparent interior + door sill
    strip_items = [
        ("int_bg", car_int_im), ("sill", car_sill_im), ("arm_r", arm_r_sp),
        ("hang_u", hang_u), ("hang_f", hang_f),
        ("kiss_u", kiss_u), ("kiss_f", kiss_f),
        ("wave_u", wave_u), ("wave_f", wave_f),
        ("gun_u", gun_u), ("gun_f", gun_f),
    ]
    y_bot = ph * 2
    draw.line((0, y_bot, pw * 2, y_bot), fill=(80, 90, 115), width=2)
    cell_w = (pw * 2) // len(strip_items)
    for idx, (pname, pim) in enumerate(strip_items):
        x0 = idx * cell_w
        bg = Image.new("RGBA", (cell_w, 240), (140, 152, 168, 255))
        cp = pim.copy()
        cp.thumbnail((cell_w - 10, 195), Image.Resampling.LANCZOS)
        bg.alpha_composite(cp, ((cell_w - cp.size[0]) // 2, (205 - cp.size[1]) // 2))
        sheet.paste(bg.convert("RGB"), (x0, y_bot))
        draw.rectangle((x0, y_bot, x0 + cell_w - 1, y_bot + 239), outline=(58, 66, 84))
        draw.text((x0 + 4, y_bot + 214), pname, fill=(15, 20, 30))

    sheet.save(VERIFY_OUT)
    print("Saved zoomed v3 verification:", VERIFY_OUT)


if __name__ == "__main__":
    main()
