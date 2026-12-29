"""Slice anatomical layered Spine parts for the `car` getaway animation + 3 rotating taunts:
- Base driving pose (`car_kep_base_v3.png`):
    * `car_kep_torso_v2.png`     : navy tracksuit torso + hood + hidden-surface fill under chin & shoulders
    * `car_kep_arm_r.png`        : viewer-right arm gripping the steering wheel inside the open window
    * `car_kep_arm_l_hang.png`   : relaxed dangling viewer-left arm resting over the red door sill
    * `car_kep_head_troll.png`   : triumphant toothy troll-grin head looking back-left (from V2+V3 base)
- 3 Swappable Taunt Heads & Left Arms (normalized to exact base scale & pivot registration):
    * V1 Air-Kiss    : `car_kep_head_kiss.png`, `car_kep_arm_l_kiss.png`
    * V4 Tongue Wave : `car_kep_head_tongue.png`, `car_kep_arm_l_wave.png`
    * V5 Finger-Gun  : `car_kep_head_gun.png`, `car_kep_arm_l_gun.png`

Also saves `car_parts_v2_layout.json` with exact Spine bind coordinates & bone joint points,
and `car_parts_v2_verify.png` (4 assembled poses in the Lada 2109 + isolated part strip).
"""
import json
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw

KEP_DIR = os.path.dirname(os.path.abspath(__file__))
NAMED_DIR = os.path.join(KEP_DIR, "parts", "named")
LAYOUT_OUT = os.path.join(KEP_DIR, "car_parts_v2_layout.json")
VERIFY_OUT = os.path.join(KEP_DIR, "car_parts_v2_verify.png")

BASE_SCALE = 0.46
BASE_ORIGIN_PX = (300.0, 560.0)
BASE_ORIGIN_SP = (-44.0, 248.0)


def px_to_sp(px, py, sc=BASE_SCALE):
    return (
        BASE_ORIGIN_SP[0] + (px - BASE_ORIGIN_PX[0]) * sc,
        BASE_ORIGIN_SP[1] + (BASE_ORIGIN_PX[1] - py) * sc,
    )


def poly_mask(shape_hw, pts):
    m = np.zeros(shape_hw, dtype=np.uint8)
    cv2.fillPoly(m, [np.array(pts, dtype=np.int32)], 255)
    return m


def cut_poly_rgba(arr, pts, feather=2, keep_largest_cc=False):
    m = poly_mask(arr.shape[:2], pts)
    if feather > 0:
        mf = cv2.GaussianBlur(m.astype(np.float32) / 255.0, (feather * 2 + 1, feather * 2 + 1), 0.9)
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
    cx = (x0 + x1) * 0.5
    cy = (y0 + y1) * 0.5
    return crop, (cx, cy), (x0, y0, x1, y1)


def scale_im(im, sc):
    nw = max(4, int(round(im.size[0] * sc)))
    nh = max(4, int(round(im.size[1] * sc)))
    return im.resize((nw, nh), Image.Resampling.LANCZOS)


def main():
    base_im = Image.open(os.path.join(KEP_DIR, "car_kep_base_v3.png")).convert("RGBA")
    base_arr = np.array(base_im)
    bh, bw = base_arr.shape[:2]  # 702 x 804

    # 1. BASE HEAD (`car_kep_head_troll`)
    head_base_poly = [
        (160, 0), (470, 0), (470, 270), (376, 274),
        (348, 344), (318, 378), (275, 392), (225, 386),
        (194, 355), (186, 285), (160, 260),
    ]
    head_base_arr = cut_poly_rgba(base_arr, head_base_poly, feather=1, keep_largest_cc=True)
    head_base_crop, head_base_c, _ = tight_crop_with_center(head_base_arr)
    head_base_sp = scale_im(head_base_crop, BASE_SCALE)
    neck_pivot_base_px = (305.0, 368.0)

    # 2. BASE RIGHT ARM on steering wheel (`car_kep_arm_r`)
    # Shorten slightly (scaleX=0.72, scaleY=0.88) and angle gently down (-10 deg) so the 4-fingered fist
    # grips the Lada's steering wheel INSIDE the open driver window (x ~ +105, y ~ +292)!
    arm_r_poly = [
        (392, 345), (460, 340), (804, 280), (804, 520),
        (540, 540), (430, 495), (396, 448), (382, 396),
    ]
    arm_r_arr = cut_poly_rgba(base_arr, arm_r_poly, feather=2, keep_largest_cc=True)
    arm_r_crop, arm_r_c, arm_r_box = tight_crop_with_center(arm_r_arr)
    # Transform `arm_r_crop` cleanly to reach from shoulder (418,392) right to steering wheel inside window!
    arm_r_sx = BASE_SCALE * 0.72
    arm_r_sy = BASE_SCALE * 0.88
    arm_r_sp_raw = arm_r_crop.resize(
        (max(4, int(round(arm_r_crop.size[0] * arm_r_sx))), max(4, int(round(arm_r_crop.size[1] * arm_r_sy)))),
        Image.Resampling.LANCZOS,
    )
    # Rotate slightly clockwise (-12 deg) so forearm slopes cleanly onto top of steering wheel
    arm_r_rot_deg = -12.0
    arm_r_sp = arm_r_sp_raw.rotate(arm_r_rot_deg, resample=Image.Resampling.BICUBIC, expand=True)
    # Compute shoulder, elbow, wrist positions on transformed `arm_r_sp`
    sh_r_sp = px_to_sp(418.0, 392.0)
    def _xform_arm_r(px, py):
        # Offset from shoulder in scaled unrotated coords (Y up)
        dx = (px - 418.0) * arm_r_sx
        dy = (392.0 - py) * arm_r_sy
        rad = np.radians(arm_r_rot_deg)
        rx = dx * np.cos(rad) - dy * np.sin(rad)
        ry = dx * np.sin(rad) + dy * np.cos(rad)
        return (sh_r_sp[0] + rx, sh_r_sp[1] + ry)

    arm_r_sp_pos = _xform_arm_r(arm_r_c[0], arm_r_c[1])
    el_r_sp = _xform_arm_r(555.0, 456.0)
    wr_r_sp = _xform_arm_r(728.0, 384.0)

    # 3. BASE HANGING LEFT ARM (`car_kep_arm_l_hang`)
    arm_l_hang_poly = [
        (158, 354), (206, 378), (208, 425), (164, 488),
        (134, 498), (186, 514), (242, 535), (305, 560),
        (356, 610), (356, 702), (200, 702), (0, 620),
        (0, 460), (88, 380),
    ]
    arm_l_hang_arr = cut_poly_rgba(base_arr, arm_l_hang_poly, feather=1, keep_largest_cc=True)
    arm_l_hang_crop, arm_l_hang_c, _ = tight_crop_with_center(arm_l_hang_arr)
    arm_l_hang_sp = scale_im(arm_l_hang_crop, BASE_SCALE)

    # 4. BASE TORSO (`car_kep_torso_v2`) + hidden-surface fill under chin & shoulders
    torso_arr = base_arr.copy()
    erase_head = poly_mask((bh, bw), [
        (150, 0), (480, 0), (480, 270), (376, 274),
        (344, 342), (314, 372), (274, 384), (225, 378),
        (194, 346), (186, 280), (150, 255),
    ])
    erase_arm_r = poly_mask((bh, bw), [
        (415, 340), (804, 280), (804, 540), (455, 510), (420, 460), (408, 395),
    ])
    erase_arm_l = poly_mask((bh, bw), [
        (0, 340), (176, 355), (192, 405), (172, 485),
        (215, 520), (356, 565), (356, 702), (0, 702),
    ])
    torso_arr[(erase_head > 0) | (erase_arm_r > 0) | (erase_arm_l > 0), 3] = 0

    fill_layer = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    fdraw = ImageDraw.Draw(fill_layer)
    fdraw.ellipse((178, 305, 380, 415), fill=(32, 32, 40, 255), outline=(14, 11, 10, 255), width=5)
    fdraw.polygon([(275, 328), (344, 328), (348, 392), (278, 392)], fill=(201, 129, 86, 255), outline=(14, 11, 10, 255))
    fdraw.ellipse((150, 362, 232, 478), fill=(44, 45, 55, 255), outline=(14, 11, 10, 255), width=5)
    fdraw.ellipse((375, 354, 452, 474), fill=(44, 45, 55, 255), outline=(14, 11, 10, 255), width=5)
    torso_clean = fill_layer.copy()
    torso_clean.alpha_composite(Image.fromarray(torso_arr, "RGBA"))
    tc_arr = np.array(torso_clean)
    tc_arr[566:, :, 3] = 0
    torso_crop, torso_c, _ = tight_crop_with_center(tc_arr)
    torso_sp = scale_im(torso_crop, BASE_SCALE)

    # 5. 3 SWAPPABLE TAUNT HEADS & LEFT ARMS (V1, V4, V5)
    base_head_h = head_base_crop.size[1]
    shoulder_l_base_px = (184.0, 412.0)

    def slice_variant(filename, head_poly, head_neck_px, arm_poly, arm_shoulder_px, arm_extra_scale=1.0, arm_nudge=(0.0, 0.0)):
        vim = Image.open(os.path.join(KEP_DIR, filename)).convert("RGBA")
        varr = np.array(vim)

        h_arr = cut_poly_rgba(varr, head_poly, feather=1, keep_largest_cc=True)
        h_crop, h_c, _ = tight_crop_with_center(h_arr)
        v_scale_to_base = base_head_h / float(h_crop.size[1])
        v_sp_scale = v_scale_to_base * BASE_SCALE

        h_sp = scale_im(h_crop, v_sp_scale)
        h_dx_sp = (h_c[0] - head_neck_px[0]) * v_sp_scale
        h_dy_sp = (head_neck_px[1] - h_c[1]) * v_sp_scale

        a_arr = cut_poly_rgba(varr, arm_poly, feather=1, keep_largest_cc=True)
        a_crop, a_c, _ = tight_crop_with_center(a_arr)
        a_sp_scale = v_sp_scale * arm_extra_scale
        a_sp = scale_im(a_crop, a_sp_scale)
        a_dx_sp = (a_c[0] - arm_shoulder_px[0]) * a_sp_scale + arm_nudge[0]
        a_dy_sp = (arm_shoulder_px[1] - a_c[1]) * a_sp_scale + arm_nudge[1]
        return (h_sp, (h_dx_sp, h_dy_sp)), (a_sp, (a_dx_sp, a_dy_sp)), v_sp_scale

    # V1: Air-Kiss
    v1_head_poly = [
        (250, 0), (655, 0), (655, 370), (536, 375),
        (492, 465), (432, 514), (350, 522), (298, 488),
        (285, 370), (250, 340),
    ]
    v1_arm_poly = [
        (0, 370), (275, 370), (282, 530), (356, 560),
        (376, 625), (345, 725), (270, 845), (145, 865),
        (100, 740), (110, 580), (0, 560),
    ]
    (h_kiss, h_kiss_off), (a_kiss, a_kiss_off), sc_v1 = slice_variant(
        "car_kep_cringe_v1_airkiss.png",
        v1_head_poly, (425.0, 495.0),
        v1_arm_poly, (325.0, 618.0),
        arm_extra_scale=0.92,
        arm_nudge=(-4.0, 8.0),
    )

    # V4: Cross-Eyed Tongue Wave (tight polygon around right ear — zero hood sliver! + keep_largest_cc strips ear tip from arm!)
    v4_head_poly = [
        (195, 0), (605, 0), (605, 358), (528, 392),
        (488, 368), (464, 448), (402, 526), (312, 542),
        (248, 510), (225, 380), (195, 355),
    ]
    v4_arm_poly = [
        (0, 300), (218, 300), (228, 510), (310, 620),
        (405, 550), (438, 635), (420, 745), (310, 815),
        (170, 790), (75, 630), (0, 530),
    ]
    (h_tongue, h_tongue_off), (a_wave, a_wave_off), sc_v4 = slice_variant(
        "car_kep_cringe_v4_tongue_wave.png",
        v4_head_poly, (375.0, 512.0),
        v4_arm_poly, (382.0, 625.0),
        arm_extra_scale=0.90,
        arm_nudge=(-2.0, 10.0),
    )

    # V5: Finger-Gun
    v5_head_poly = [
        (290, 0), (690, 0), (690, 375), (568, 385),
        (532, 472), (465, 522), (382, 528), (332, 495),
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
        arm_nudge=(-2.0, 6.0),
    )

    parts = {
        "car_kep_torso_v2": torso_sp,
        "car_kep_arm_r": arm_r_sp,
        "car_kep_arm_l_hang": arm_l_hang_sp,
        "car_kep_head_troll": head_base_sp,
        "car_kep_head_kiss": h_kiss,
        "car_kep_head_tongue": h_tongue,
        "car_kep_head_gun": h_gun,
        "car_kep_arm_l_kiss": a_kiss,
        "car_kep_arm_l_wave": a_wave,
        "car_kep_arm_l_gun": a_gun,
    }
    for name, im in parts.items():
        p = os.path.join(NAMED_DIR, f"{name}.png")
        im.save(p)
        print(f"Saved {name}.png {im.size}")

    torso_sp_pos = px_to_sp(*torso_c)
    neck_sp_pos = px_to_sp(*neck_pivot_base_px)
    head_base_sp_pos = px_to_sp(*head_base_c)
    head_base_off = (head_base_sp_pos[0] - neck_sp_pos[0], head_base_sp_pos[1] - neck_sp_pos[1])

    sh_l_sp = px_to_sp(*shoulder_l_base_px)
    el_l_sp = px_to_sp(48.0, 524.0)
    wr_l_sp = px_to_sp(246.0, 566.0)
    tip_l_sp = px_to_sp(290.0, 658.0)
    arm_l_hang_sp_pos = px_to_sp(*arm_l_hang_c)

    def rel_pt(origin_v_px, pt_v_px, sc_v, nudge=(0.0, 0.0)):
        return (
            sh_l_sp[0] + (pt_v_px[0] - origin_v_px[0]) * sc_v + nudge[0],
            sh_l_sp[1] + (origin_v_px[1] - pt_v_px[1]) * sc_v + nudge[1],
        )

    layout = {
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
            "car_kep_arm_l_hang": {
                "center": list(arm_l_hang_sp_pos),
                "joints": [list(sh_l_sp), list(el_l_sp), list(wr_l_sp), list(tip_l_sp)],
            },
            "car_kep_arm_l_kiss": {
                "center": [sh_l_sp[0] + a_kiss_off[0], sh_l_sp[1] + a_kiss_off[1]],
                "joints": [
                    list(sh_l_sp),
                    list(rel_pt((325.0, 618.0), (190.0, 800.0), sc_v1 * 0.92, (-4.0, 8.0))),
                    list(rel_pt((325.0, 618.0), (210.0, 565.0), sc_v1 * 0.92, (-4.0, 8.0))),
                    list(rel_pt((325.0, 618.0), (88.0, 458.0), sc_v1 * 0.92, (-4.0, 8.0))),
                ],
            },
            "car_kep_arm_l_wave": {
                "center": [sh_l_sp[0] + a_wave_off[0], sh_l_sp[1] + a_wave_off[1]],
                "joints": [
                    list(sh_l_sp),
                    list(rel_pt((382.0, 625.0), (280.0, 745.0), sc_v4 * 0.90, (-2.0, 10.0))),
                    list(rel_pt((382.0, 625.0), (156.0, 535.0), sc_v4 * 0.90, (-2.0, 10.0))),
                    list(rel_pt((382.0, 625.0), (96.0, 395.0), sc_v4 * 0.90, (-2.0, 10.0))),
                ],
            },
            "car_kep_arm_l_gun": {
                "center": [sh_l_sp[0] + a_gun_off[0], sh_l_sp[1] + a_gun_off[1]],
                "joints": [
                    list(sh_l_sp),
                    list(rel_pt((375.0, 645.0), (298.0, 818.0), sc_v5 * 0.88, (-2.0, 6.0))),
                    list(rel_pt((375.0, 645.0), (206.0, 650.0), sc_v5 * 0.88, (-2.0, 6.0))),
                    list(rel_pt((375.0, 645.0), (68.0, 525.0), sc_v5 * 0.88, (-2.0, 6.0))),
                ],
            },
        },
    }
    with open(LAYOUT_OUT, "w", encoding="utf-8") as f:
        json.dump(layout, f, indent=2)
    print(f"Right hand grip world pos: ({wr_r_sp[0]:.1f}, {wr_r_sp[1]:.1f}) [steering wheel ~ (108, 294)]")

    # 6. Render 4-panel verification sheet
    car_body = Image.open(os.path.join(NAMED_DIR, "car_body.png")).convert("RGBA")
    car_wheel = Image.open(os.path.join(NAMED_DIR, "car_wheel.png")).convert("RGBA")
    car_door = Image.open(os.path.join(NAMED_DIR, "car_door_front.png")).convert("RGBA")
    car_mirror = Image.open(os.path.join(NAMED_DIR, "car_mirror_front.png")).convert("RGBA")
    car_shadow = Image.open(os.path.join(NAMED_DIR, "car_shadow.png")).convert("RGBA")

    pw, ph = 700, 380
    sheet = Image.new("RGB", (pw * 2, ph * 2 + 240), (22, 26, 35))
    draw = ImageDraw.Draw(sheet)

    panels = [
        ("BASE: V3 Hang Arm + Wheel Grip + V2 Troll Grin", "car_kep_head_troll", "car_kep_arm_l_hang"),
        ("TAUNT 1 (V1): Air-Kiss + Wink", "car_kep_head_kiss", "car_kep_arm_l_kiss"),
        ("TAUNT 2 (V4): Cross-Eyed Tongue + Wave", "car_kep_head_tongue", "car_kep_arm_l_wave"),
        ("TAUNT 3 (V5): Finger-Gun Smirk", "car_kep_head_gun", "car_kep_arm_l_gun"),
    ]
    vsc = 0.50
    ox, gy = 360, 315

    for idx, (title, h_name, a_name) in enumerate(panels):
        cv_im = Image.new("RGBA", (pw, ph), (28, 32, 42, 255))
        def paste_sp(im_part, sx, sy):
            nw, nh = int(round(im_part.size[0] * vsc)), int(round(im_part.size[1] * vsc))
            rs = im_part.resize((nw, nh), Image.Resampling.LANCZOS)
            cv_im.alpha_composite(rs, (int(round(ox + sx * vsc - nw * 0.5)), int(round(gy - sy * vsc - nh * 0.5))))

        paste_sp(car_shadow, 0.0, 10.0)
        paste_sp(car_wheel, -383.68, 77.86)
        paste_sp(car_wheel, 356.64, 77.86)
        paste_sp(car_body, 0.0, 205.75)
        paste_sp(arm_r_sp, arm_r_sp_pos[0], arm_r_sp_pos[1])
        paste_sp(torso_sp, torso_sp_pos[0], torso_sp_pos[1])
        paste_sp(car_door, 55.48, 218.65)
        paste_sp(car_mirror, 154.31, 276.46)
        hoff = layout["heads"][h_name]
        paste_sp(parts[h_name], neck_sp_pos[0] + hoff[0], neck_sp_pos[1] + hoff[1])
        ac = layout["arm_l_variants"][a_name]["center"]
        paste_sp(parts[a_name], ac[0], ac[1])

        r_i, c_i = divmod(idx, 2)
        sheet.paste(cv_im.convert("RGB"), (c_i * pw, r_i * ph))
        draw.rectangle((c_i * pw, r_i * ph, (c_i + 1) * pw - 1, (r_i + 1) * ph - 1), outline=(65, 72, 92))
        draw.text((c_i * pw + 14, r_i * ph + 10), title, fill=(240, 244, 252))

    y_bot = ph * 2
    draw.line((0, y_bot, pw * 2, y_bot), fill=(80, 90, 115), width=2)
    cell_w = (pw * 2) // len(parts)
    for idx, (pname, pim) in enumerate(parts.items()):
        x0 = idx * cell_w
        bg = Image.new("RGBA", (cell_w, 240), (34, 38, 48, 255))
        cp = pim.copy()
        cp.thumbnail((cell_w - 14, 195), Image.Resampling.LANCZOS)
        bg.alpha_composite(cp, ((cell_w - cp.size[0]) // 2, (205 - cp.size[1]) // 2))
        sheet.paste(bg.convert("RGB"), (x0, y_bot))
        draw.rectangle((x0, y_bot, x0 + cell_w - 1, y_bot + 239), outline=(58, 66, 84))
        draw.text((x0 + 4, y_bot + 214), pname.replace("car_kep_", ""), fill=(215, 224, 240))

    sheet.save(VERIFY_OUT)
    print("Saved verification sheet:", VERIFY_OUT)


if __name__ == "__main__":
    main()
