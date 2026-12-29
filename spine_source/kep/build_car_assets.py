"""Build layered car-getaway collage sprites for Kep (Gopnik Runner) from existing project art.

Sources:
- High-res red Lada 2109 profile: `../../Assets/514346bb-f6d3-49a0-8cd8-d552a8dfe70a.png`
- New Spine Kep parts: `parts/named/head_blank.png`, `face_grin.png`, `torso_jacket_stand.png`, `arm_run_bent.png`

Outputs (saved to `parts/named/` + preview sheet `car_collage_preview.png`):
- `car_body.png`       : Red Lada 2109 facing right, ground shadow removed, wheels removed, driver window rolled down
- `car_wheel.png`      : Centered circular wheel sprite for wobble-free rotation (x2)
- `car_door_front.png` : Front door sill + side mirror overlay (sandwiches Kep's torso inside the cabin)
- `car_shadow.png`     : Separate soft contact shadow on the road
- `car_kep_torso.png`  : Tracksuit shoulder/collar sitting neatly inside the cabin (clipped above door sill)
- `car_kep_arm.png`    : Bent tracksuit arm resting casually on the open window sill
- `fx_exhaust_1.png`   : Cartoon exhaust puff variant 1
- `fx_exhaust_2.png`   : Cartoon exhaust puff variant 2
"""
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

KEP_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(KEP_DIR)
NAMED_DIR = os.path.join(KEP_DIR, "parts", "named")
CAR_SRC = os.path.join(PROJECT_DIR, "Assets", "514346bb-f6d3-49a0-8cd8-d552a8dfe70a.png")
PREVIEW_OUT = os.path.join(KEP_DIR, "car_collage_preview.png")

TARGET_W = 1200


def _clean_ground_shadow(arr):
    """Remove all faint grey ground shadow underneath the car & around tire bases."""
    h, w = arr.shape[:2]
    out = arr.copy()
    lum = 0.299 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.114 * out[:, :, 2]
    yy, xx = np.mgrid[0:h, 0:w]

    # Anything below y=402 that isn't dark solid tire/mudflap is ground shadow!
    # Keep mudflaps at x in [102..148] and [905..940], and wheels near (232,364) & (1026,364)
    d_rear = np.hypot(xx - 232.0, yy - 364.0)
    d_front = np.hypot(xx - 1026.0, yy - 364.0)
    in_tire = (d_rear <= 85.0) | (d_front <= 85.0)

    # Clear all pixels below y=406 that are outside the two wheel circles
    out[(yy >= 406) & (~in_tire), 3] = 0
    # Also clear bright/semi-transparent ground shadow bleeding anywhere below y=410
    out[(yy >= 410) & ((lum > 115) | (out[:, :, 3] < 200)), 3] = 0
    return out


def _open_driver_window(arr):
    """Roll down the front driver window: replace the bright blue glass with dark cabin interior
    (keeping the outer black window frame, steering wheel silhouette, and A-pillar)."""
    out = arr.copy()
    h, w = out.shape[:2]

    glass_poly = np.array([
        [562, 39],
        [701, 43],
        [787, 134],
        [777, 152],
        [565, 153],
    ], dtype=np.int32)

    mask = np.zeros((h, w), dtype=np.uint8)
    cv2.fillPoly(mask, [glass_poly], 255)

    r = out[:, :, 0].astype(float)
    g = out[:, :, 1].astype(float)
    b = out[:, :, 2].astype(float)
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    yy = np.linspace(0.0, 1.0, h)[:, None]
    cabin_r = 24.0 + 18.0 * np.clip((yy - 0.08) / 0.26, 0.0, 1.0)
    cabin_g = 26.0 + 20.0 * np.clip((yy - 0.08) / 0.26, 0.0, 1.0)
    cabin_b = 34.0 + 24.0 * np.clip((yy - 0.08) / 0.26, 0.0, 1.0)

    is_glass = (mask > 0) & (lum > 62.0)
    glass_f = cv2.GaussianBlur(is_glass.astype(np.float32), (5, 5), 1.0)
    glass_f = np.clip(glass_f * (mask > 0).astype(np.float32), 0.0, 1.0)

    out[:, :, 0] = np.clip(r * (1.0 - glass_f) + cabin_r * glass_f, 0, 255).astype(np.uint8)
    out[:, :, 1] = np.clip(g * (1.0 - glass_f) + cabin_g * glass_f, 0, 255).astype(np.uint8)
    out[:, :, 2] = np.clip(b * (1.0 - glass_f) + cabin_b * glass_f, 0, 255).astype(np.uint8)
    return out


def _extract_wheel(arr, cx, cy, radius):
    """Extract a crisp, centered circular wheel sprite with zero ground-shadow halo."""
    pad = 3
    size = radius * 2 + pad * 2
    h, w = arr.shape[:2]

    yy, xx = np.mgrid[0:size, 0:size]
    dx = xx - (radius + pad)
    dy = yy - (radius + pad)
    dist = np.hypot(dx, dy)

    sx = np.clip(cx + dx, 0, w - 1)
    sy = np.clip(cy + dy, 0, h - 1)
    sampled = arr[sy, sx].copy()

    # Tight circular alpha mask (trims 1.5px off bottom shadow rim)
    r_eff = radius - 1.5
    alpha_mask = np.clip((r_eff - dist) / 2.0, 0.0, 1.0)
    sampled[:, :, 3] = np.clip(sampled[:, :, 3].astype(float) * alpha_mask, 0, 255).astype(np.uint8)

    lum = 0.299 * sampled[:, :, 0] + 0.587 * sampled[:, :, 1] + 0.114 * sampled[:, :, 2]
    rim_shadow = (dist > r_eff - 7.0) & (lum > 105.0)
    sampled[rim_shadow, 3] = 0

    return Image.fromarray(sampled, "RGBA")


def _remove_wheels_from_body(arr, wheel_centers, radius):
    """Erase both wheels cleanly below the fender arches + any leftover shadow triangles."""
    out = arr.copy()
    h, w = out.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]

    for cx, cy in wheel_centers:
        dist = np.hypot(xx - cx, yy - cy)
        # Clear inside the wheel cavity (below upper arch curve) + everything below y=396 near wheel
        arch_cut = (dist <= radius + 6.0) & (yy >= cy - radius * 0.72)
        base_cut = (np.abs(xx - cx) <= radius + 24.0) & (yy >= 398)
        extra_rear = (cx < 400) & (xx >= 295) & (xx <= 355) & (yy >= 376)
        out[arch_cut | base_cut | extra_rear, 3] = 0

    return out


def _make_door_sill_overlay(body_arr):
    """Extract the front door panel + sill + side mirror (x=548..858, y=126..300)
    so Kep's torso is completely tucked INSIDE the cabin behind the red door."""
    x0, y0, x1, y1 = 548, 126, 858, 300
    crop = body_arr[y0:y1, x0:x1].copy()
    ch, cw = crop.shape[:2]

    keep = np.zeros((ch, cw), dtype=np.float32)
    # Full door panel from window sill (y_global=153 -> y_local=27) down to y=300
    keep[27:, :] = 1.0
    # Side mirror (protrudes above sill at x_global=766..846, y_global=126..176)
    mirror_poly = np.array([
        [766 - x0, 126 - y0],
        [846 - x0, 126 - y0],
        [856 - x0, 178 - y0],
        [762 - x0, 178 - y0],
    ], dtype=np.int32)
    cv2.fillPoly(keep, [mirror_poly], 1.0)

    # Soft bottom & side feathering so it blends seamlessly with `car_body`
    keep[-16:, :] *= np.linspace(1.0, 0.0, 16)[:, None]
    keep[:, :8] *= np.linspace(0.0, 1.0, 8)[None, :]
    keep[:, -8:] *= np.linspace(1.0, 0.0, 8)[None, :]

    crop[:, :, 3] = np.clip(crop[:, :, 3].astype(np.float32) * keep, 0, 255).astype(np.uint8)
    return Image.fromarray(crop, "RGBA"), (x0, y0, x1, y1)


def _make_mirror_cap(body_arr):
    """Small front-most side-mirror + A-pillar cap so the shoulder seam of Kep's arm
    tucks cleanly behind the side mirror."""
    x0, y0, x1, y1 = 762, 118, 856, 184
    crop = body_arr[y0:y1, x0:x1].copy()
    ch, cw = crop.shape[:2]
    # Keep dark mirror housing & lower A-pillar corner (lum < 145)
    lum = 0.299 * crop[:, :, 0] + 0.587 * crop[:, :, 1] + 0.114 * crop[:, :, 2]
    mask = ((lum < 145) & (crop[:, :, 3] > 20)).astype(np.uint8)
    # Keep largest connected component (the mirror + pillar junction)
    n_cc, labels = cv2.connectedComponents(mask)
    if n_cc > 1:
        areas = [(labels == i).sum() for i in range(1, n_cc)]
        best = 1 + int(np.argmax(areas))
        mask = (labels == best).astype(np.uint8)
    mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    crop[:, :, 3] = np.where(mask > 0, crop[:, :, 3], 0)
    return Image.fromarray(crop, "RGBA"), (x0, y0, x1, y1)


def _make_shadow(w=1120, h=76):
    """Soft asphalt contact shadow under the Lada."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    draw.ellipse((24, 14, w - 24, h - 14), fill=(18, 20, 26, 150))
    im = im.filter(ImageFilter.GaussianBlur(radius=11))
    core = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(core)
    cdraw.ellipse((80, 22, w - 80, h - 22), fill=(12, 14, 18, 130))
    core = core.filter(ImageFilter.GaussianBlur(radius=7))
    im.alpha_composite(core)
    return im


def _make_exhaust_puff(seed=1, size=(168, 136)):
    """Cartoon comic exhaust smoke puff matching the game's thick ink outline + warm gray fill."""
    w, h = size
    cx, cy = w * 0.5, h * 0.52
    if seed == 1:
        blobs = [
            (cx - 32, cy + 4, 34),
            (cx - 6, cy - 16, 40),
            (cx + 28, cy - 6, 35),
            (cx + 34, cy + 16, 26),
            (cx + 2, cy + 18, 32),
            (cx - 38, cy + 18, 22),
        ]
    else:
        blobs = [
            (cx - 36, cy - 4, 30),
            (cx - 8, cy - 18, 36),
            (cx + 24, cy - 12, 34),
            (cx + 38, cy + 10, 28),
            (cx + 8, cy + 18, 34),
            (cx - 24, cy + 18, 26),
        ]

    ss = 2
    sw, sh = w * ss, h * ss
    mask = np.zeros((sh, sw), dtype=np.uint8)
    for bx, by, br in blobs:
        cv2.circle(mask, (int(bx * ss), int(by * ss)), int(br * ss), 255, -1)

    k_out = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    outer = cv2.dilate(mask, k_out)
    canvas = np.zeros((sh, sw, 4), dtype=np.uint8)
    canvas[outer > 0] = [36, 33, 30, 225]
    canvas[mask > 0] = [194, 192, 186, 225]

    yy = np.linspace(0.0, 1.0, sh)[:, None]
    shade = np.clip((yy - 0.45) / 0.55, 0.0, 1.0)
    inner_m = mask > 0
    for c_i, (hi, lo) in enumerate([(224, 150), (222, 148), (216, 144)]):
        vals = hi * (1.0 - shade) + lo * shade
        canvas[:, :, c_i] = np.where(inner_m, vals.astype(np.uint8), canvas[:, :, c_i])

    im_ss = Image.fromarray(canvas, "RGBA")
    draw = ImageDraw.Draw(im_ss)
    draw.arc((int((cx - 20) * ss), int((cy - 18) * ss), int((cx + 24) * ss), int((cy + 20) * ss)),
             start=200, end=330, fill=(242, 240, 236, 200), width=5)

    return im_ss.resize((w, h), Image.Resampling.LANCZOS)


def _make_kep_car_torso():
    """Collage Kep's upper tracksuit collar & shoulders cleanly trimmed for inside the car window."""
    src = Image.open(os.path.join(NAMED_DIR, "torso_jacket_stand.png")).convert("RGBA")
    flipped = src.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    w, h = flipped.size
    # Keep only upper 34% (collar & shoulders visible above the door sill!)
    crop = flipped.crop((0, 0, w, int(h * 0.34)))
    cw, ch = crop.size
    return crop.resize((int(cw * 0.82), int(ch * 0.82)), Image.Resampling.LANCZOS)


def _make_kep_car_arm():
    """Collage Kep's bent tracksuit arm resting casually over the open car door sill.
    Built from `arm_run_bent.png` (new Spine Kep's exact sleeve + fist)."""
    src = Image.open(os.path.join(NAMED_DIR, "arm_run_bent.png")).convert("RGBA")
    rot = src.rotate(9, resample=Image.Resampling.BICUBIC, expand=True)
    arr = np.array(rot)
    ys, xs = np.where(arr[:, :, 3] > 10)
    tight = rot.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    tw, th = tight.size
    return tight.resize((int(tw * 0.64), int(th * 0.64)), Image.Resampling.LANCZOS)


def main():
    assert os.path.isfile(CAR_SRC), f"Missing car source: {CAR_SRC}"
    raw_im = Image.open(CAR_SRC).convert("RGBA").transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    raw_arr = np.array(raw_im)
    ys, xs = np.where(raw_arr[:, :, 3] > 20)
    tight_im = raw_im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    tight_arr = np.array(tight_im)
    tw, th = tight_im.size  # 1287 x 454

    # 1. Clean ground shadow
    clean_arr = _clean_ground_shadow(tight_arr)

    # 2. Extract wheel from clean front wheel (cx=1026, cy=364, r=85) BEFORE removing wheels
    rear_c = (232, 364)
    front_c = (1026, 364)
    wheel_r = 85
    wheel_hi = _extract_wheel(clean_arr, front_c[0], front_c[1], wheel_r)

    # 3. Roll down front driver window
    open_arr = _open_driver_window(clean_arr)

    # 4. Extract front door sill overlay + front mirror cap BEFORE scaling
    door_hi, door_bbox = _make_door_sill_overlay(open_arr)
    mirror_hi, mirror_bbox = _make_mirror_cap(open_arr)

    # 5. Remove wheels from body
    body_arr = _remove_wheels_from_body(open_arr, [rear_c, front_c], wheel_r)
    body_hi = Image.fromarray(body_arr, "RGBA")

    # Scale uniformly to TARGET_W = 1200
    sc = TARGET_W / float(tw)
    bw = int(round(tw * sc))
    bh = int(round(th * sc))
    body_im = body_hi.resize((bw, bh), Image.Resampling.LANCZOS)

    ww = int(round(wheel_hi.size[0] * sc))
    wheel_im = wheel_hi.resize((ww, ww), Image.Resampling.LANCZOS)

    dw = int(round(door_hi.size[0] * sc))
    dh = int(round(door_hi.size[1] * sc))
    door_im = door_hi.resize((dw, dh), Image.Resampling.LANCZOS)

    mw = int(round(mirror_hi.size[0] * sc))
    mh = int(round(mirror_hi.size[1] * sc))
    mirror_im = mirror_hi.resize((mw, mh), Image.Resampling.LANCZOS)

    shadow_im = _make_shadow(w=int(bw * 0.94), h=72)
    torso_im = _make_kep_car_torso()
    arm_im = _make_kep_car_arm()
    puff1_im = _make_exhaust_puff(seed=1, size=(168, 136))
    puff2_im = _make_exhaust_puff(seed=2, size=(168, 136))

    outputs = {
        "car_body": body_im,
        "car_wheel": wheel_im,
        "car_door_front": door_im,
        "car_mirror_front": mirror_im,
        "car_shadow": shadow_im,
        "car_kep_torso": torso_im,
        "car_kep_arm": arm_im,
        "fx_exhaust_1": puff1_im,
        "fx_exhaust_2": puff2_im,
    }
    for name, im in outputs.items():
        p = os.path.join(NAMED_DIR, f"{name}.png")
        im.save(p)
        print(f"Saved {name}.png {im.size}")

    # Exact Spine coordinates (tire bottoms at y=0, car centered at x=0)
    tire_bot_y = (front_c[1] + wheel_r - 1.5) * sc
    body_cx = bw * 0.5
    body_cy_spine = tire_bot_y - bh * 0.5
    rear_x_sp = rear_c[0] * sc - body_cx
    front_x_sp = front_c[0] * sc - body_cx
    wheel_y_sp = tire_bot_y - front_c[1] * sc
    door_cx_sp = ((door_bbox[0] + door_bbox[2]) * 0.5) * sc - body_cx
    door_cy_sp = tire_bot_y - ((door_bbox[1] + door_bbox[3]) * 0.5) * sc
    mirror_cx_sp = ((mirror_bbox[0] + mirror_bbox[2]) * 0.5) * sc - body_cx
    mirror_cy_sp = tire_bot_y - ((mirror_bbox[1] + mirror_bbox[3]) * 0.5) * sc

    print(f"SCALE={sc:.5f}, body=({bw}x{bh}), body_cy_spine={body_cy_spine:.2f}")
    print(f"REAR_WHEEL=({rear_x_sp:.2f}, {wheel_y_sp:.2f}), FRONT_WHEEL=({front_x_sp:.2f}, {wheel_y_sp:.2f})")
    print(f"DOOR_FRONT=({door_cx_sp:.2f}, {door_cy_sp:.2f}) size={door_im.size}")
    print(f"MIRROR_FRONT=({mirror_cx_sp:.2f}, {mirror_cy_sp:.2f}) size={mirror_im.size}")

    # Visual collage preview sheet
    head_im = Image.open(os.path.join(NAMED_DIR, "head_blank.png")).convert("RGBA").transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    face_im = Image.open(os.path.join(NAMED_DIR, "face_grin.png")).convert("RGBA").transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    h_sc = 0.60
    head_s = head_im.resize((int(head_im.size[0] * h_sc), int(head_im.size[1] * h_sc)), Image.Resampling.LANCZOS)
    face_s = face_im.resize((int(face_im.size[0] * h_sc), int(face_im.size[1] * h_sc)), Image.Resampling.LANCZOS)

    sheet = Image.new("RGBA", (1560, 980), (26, 30, 40, 255))
    draw = ImageDraw.Draw(sheet)
    ox, gy = 830, 560

    def paste_sp(im_part, sp_x, sp_y):
        px = int(round(ox + sp_x - im_part.size[0] * 0.5))
        py = int(round(gy - sp_y - im_part.size[1] * 0.5))
        sheet.alpha_composite(im_part, (px, py))

    draw.rectangle((0, gy - 8, 1560, gy + 40), fill=(44, 48, 58, 255))
    draw.line((0, gy - 8, 1560, gy - 8), fill=(85, 92, 110, 255), width=2)

    # Exact Z-order matching Spine slots:
    paste_sp(shadow_im, 0.0, 10.0)
    paste_sp(puff2_im.resize((135, 110), Image.Resampling.LANCZOS), -670.0, 96.0)
    paste_sp(puff1_im.resize((98, 80), Image.Resampling.LANCZOS), -590.0, 72.0)
    paste_sp(wheel_im, rear_x_sp, wheel_y_sp)
    paste_sp(wheel_im, front_x_sp, wheel_y_sp)
    paste_sp(body_im, 0.0, body_cy_spine)
    # Kep torso inside window (cleanly clipped behind red door!)
    paste_sp(torso_im, 30.0, 286.0)
    # Kep head + smug grin looking back-left at policeman
    head_sp_x, head_sp_y = 22.0, 384.0
    paste_sp(head_s, head_sp_x, head_sp_y)
    paste_sp(face_s, head_sp_x - 38.0 * h_sc, head_sp_y - 8.5 * h_sc)
    # Front door sill masks lower torso cleanly
    paste_sp(door_im, door_cx_sp, door_cy_sp)
    # Kep bent arm resting casually over open window sill
    paste_sp(arm_im, 34.0, 252.0)
    # Side mirror in front of arm's right shoulder seam
    paste_sp(mirror_im, mirror_cx_sp, mirror_cy_sp)

    draw.text((24, 18), "COLLAGE PREVIEW v2: Kep getaway in Lada 2109 (assembled from layered Spine sprites)", fill=(235, 240, 250, 255))

    draw.line((0, 625, 1560, 625), fill=(65, 72, 90, 255), width=2)
    draw.text((24, 636), "SEPARATED LAYERS (saved in parts/named/):", fill=(180, 195, 220, 255))

    hf_t = Image.new("RGBA", (head_s.size[0] + 20, head_s.size[1] + 20), (0, 0, 0, 0))
    hf_t.alpha_composite(head_s, (10, 10))
    hf_t.alpha_composite(face_s, (int(10 + head_s.size[0] * 0.5 - 38.0 * h_sc - face_s.size[0] * 0.5),
                                  int(10 + head_s.size[1] * 0.5 + 8.5 * h_sc - face_s.size[1] * 0.5)))

    thumbs = [
        ("car_body", body_im),
        ("car_wheel (x2)", wheel_im),
        ("car_door_front", door_im),
        ("car_kep_torso", torso_im),
        ("car_kep_arm", arm_im),
        ("head+face_grin", hf_t),
        ("fx_exhaust_1/2", puff1_im),
        ("car_shadow", shadow_im),
    ]
    col_w = 190
    for idx, (lbl, tim) in enumerate(thumbs):
        x0 = 18 + idx * col_w
        y0 = 672
        draw.rectangle((x0, y0, x0 + col_w - 12, y0 + 250), fill=(36, 40, 52, 255), outline=(65, 72, 90, 255))
        cp = tim.copy()
        cp.thumbnail((col_w - 24, 215))
        sheet.alpha_composite(cp, (x0 + (col_w - 12 - cp.size[0]) // 2, y0 + (225 - cp.size[1]) // 2))
        draw.text((x0 + 8, y0 + 228), lbl, fill=(220, 226, 240, 255))

    sheet.convert("RGB").save(PREVIEW_OUT)
    print("Saved collage preview:", PREVIEW_OUT)


if __name__ == "__main__":
    main()
