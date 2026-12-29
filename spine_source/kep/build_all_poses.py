"""Автосборка всех 20 ключевых поз Кепа в Spine 3.8 из нарезанных PNG (Кеп/parts/all/)
с E2E-тестом сравнения силуэтов (IoU) против референсов из Кеп эскиз4.psd (Кеп/refs/).
"""
import json
import math
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw

KEP_DIR = os.path.dirname(os.path.abspath(__file__))
PARTS_DIR = os.path.join(KEP_DIR, "parts", "all")
REFS_DIR = os.path.join(KEP_DIR, "refs")
OUT_DIR = os.path.join(KEP_DIR, "spine_export")
os.makedirs(OUT_DIR, exist_ok=True)

# Рецепты ключевых поз: порядок слоёв от заднего к переднему (drawOrder).
# Каждая запись: (slot_name, part_filename_without_ext)
POSE_RECIPES = {
    "stand": [
        ("legs_far", "36_sloy_37"),
        ("legs", "37_sloy_30_kopiya"),
        ("torso", "41_sloy_28"),
        ("arm_near", "40_sloy_29_kopiya"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "45_sloy_84_kopiya_6"),
    ],
    "crouch": [
        ("legs", "05_sloy_173_kopiya"),
        ("shirt", "39_sloy_32_kopiya"),
        ("torso", "69_sloy_36_kopiya_6"),
        ("arm_near", "70_sloy_44_kopiya"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "45_sloy_84_kopiya_6"),
    ],
    "run": [
        ("legs_far", "55_sloy_124"),
        ("legs", "54_sloy_36"),
        ("torso", "58_sloy_39"),
        ("arm_near", "59_sloy_41"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "45_sloy_84_kopiya_6"),
    ],
    "damage": [
        ("legs_far", "55_sloy_124"),
        ("legs", "54_sloy_36"),
        ("torso", "58_sloy_39"),
        ("arm_near", "59_sloy_41"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "50_gruppa_2"),
    ],
    "run_fast": [
        ("legs_far", "71_sloy_31"),
        ("legs", "56_sloy_35"),
        ("torso", "58_sloy_39"),
        ("arm_far", "60_sloy_41_kopiya"),
        ("arm_near", "61_sloy_43"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "47_gruppa_3"),
    ],
    "run_police": [
        ("legs_far", "55_sloy_124"),
        ("legs", "54_sloy_36"),
        ("torso", "58_sloy_39"),
        ("arm_near", "59_sloy_41"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "42_sloy_26"),
    ],
    "seeds_1": [
        ("legs", "35_sloy_30"),
        ("torso", "09_sloy_117"),
        ("arm_near", "19_sloy_113"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "49_gruppa_4"),
    ],
    "seeds_2": [
        ("legs", "35_sloy_30"),
        ("torso", "09_sloy_117"),
        ("prop", "14_sloy_50"),
        ("arm_near", "12_sloy_48"),
        ("arm_far", "13_sloy_49"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "48_gruppa_6"),
    ],
    "seeds_3": [
        ("legs", "35_sloy_30"),
        ("torso", "09_sloy_117"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "29_sloy_67_kopiya"),
    ],
    "muscle": [
        ("prop", "11_sloy_163_kopiya_9"),
        ("legs", "07_sloy_115"),
        ("arm_far", "10_sloy_118"),
        ("torso", "09_sloy_117"),
        ("arm_near", "08_sloy_116"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "47_gruppa_3"),
    ],
    "bag_1": [
        ("legs", "35_sloy_30"),
        ("torso", "09_sloy_117"),
        ("arm_near", "62_sloy_112_kopiya_4"),
        ("prop", "64_sloy_138_kopiya_2"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "49_gruppa_4"),
    ],
    "bag_2": [
        ("legs", "35_sloy_30"),
        ("torso", "68_sloy_122"),
        ("arm_far", "66_sloy_120"),
        ("prop", "63_sloy_138_kopiya_3"),
        ("arm_near", "67_sloy_121"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "49_gruppa_4"),
    ],
    "bag_3": [
        ("legs", "35_sloy_30"),
        ("torso", "41_sloy_28"),
        ("arm_near", "67_sloy_121"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "49_gruppa_4"),
    ],
    "jump": [
        ("legs", "04_sloy_163_kopiya_10"),
        ("torso", "21_sloy_45"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "45_sloy_84_kopiya_6"),
    ],
    "djump_p1_a": [
        ("legs", "04_sloy_163_kopiya_10"),
        ("torso", "21_sloy_45"),
        ("arm_near", "18_sloy_114"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "45_sloy_84_kopiya_6"),
    ],
    "djump_p1_b": [
        ("legs", "05_sloy_173_kopiya"),
        ("torso", "69_sloy_36_kopiya_6"),
        ("head", "30_gruppa_5"),
    ],
    "djump_p2_a": [
        ("legs_far", "72_sloy_134"),
        ("legs", "73_gruppa_9"),
        ("torso", "26_sloy_136"),
        ("arm_near", "24_sloy_137"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "45_sloy_84_kopiya_6"),
    ],
    "djump_p2_b": [
        ("legs", "28_sloy_163_kopiya_4"),
        ("legs_far", "20_sloy_47"),
        ("torso", "15_sloy_112"),
        ("arm_near", "27_sloy_36_kopiya"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "45_sloy_84_kopiya_6"),
    ],
    "djump_p2_c": [
        ("legs", "23_sloy_138"),
        ("shirt", "22_sloy_139"),
        ("torso", "24_sloy_137"),
        ("arm_near", "25_sloy_140"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "29_sloy_67_kopiya"),
    ],
    "glide": [
        ("torso", "16_sloy_23_kopiya_4"),
        ("shirt", "22_sloy_139"),
        ("legs_far", "72_sloy_134"),
        ("legs", "73_gruppa_9"),
        ("head", "53_sloy_2_kopiya_3"),
        ("face", "29_sloy_67_kopiya"),
    ],
}


def load_part(name):
    return Image.open(os.path.join(PARTS_DIR, f"{name}.png")).convert("RGBA")


def match_part_in_ref(ref_rgba, part_rgba, allow_angles=True):
    """Находит (cx, cy, angle_deg, score) детали внутри референса (ускоренный 0.5x поиск)."""
    rh, rw = ref_rgba.shape[:2]
    pad = 80
    ref_pad = cv2.copyMakeBorder(ref_rgba, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    scale = 0.5
    ref_small = cv2.resize(ref_pad, (int(ref_pad.shape[1] * scale), int(ref_pad.shape[0] * scale)), interpolation=cv2.INTER_AREA)

    best = None
    angles = [0] if not allow_angles else [0, -10, 10, -20, 20, -35, 35, -50, 50]
    part_pil = Image.fromarray(part_rgba)

    for ang in angles:
        rot_im = part_pil if ang == 0 else part_pil.rotate(ang, resample=Image.BICUBIC, expand=True)
        pw_orig, ph_orig = rot_im.size
        sw, sh = max(4, int(pw_orig * scale)), max(4, int(ph_orig * scale))
        if sh >= ref_small.shape[0] or sw >= ref_small.shape[1]:
            continue
        p = np.array(rot_im.resize((sw, sh), Image.BILINEAR))
        mask = (p[:, :, 3] > 128).astype(np.uint8) * 255
        if np.count_nonzero(mask) < 10:
            continue
        res = cv2.matchTemplate(ref_small[:, :, :3], p[:, :, :3], cv2.TM_SQDIFF_NORMED, mask=mask)
        min_val, _, min_loc, _ = cv2.minMaxLoc(res)
        if np.isnan(min_val) or np.isinf(min_val):
            continue
        adj = float(min_val) + abs(ang) * 0.0005
        if best is None or adj < best[0]:
            rx = min_loc[0] / scale - pad
            ry = min_loc[1] / scale - pad
            cx = rx + pw_orig * 0.5
            cy = ry + ph_orig * 0.5
            best = (adj, cx, cy, ang, float(min_val))
        if ang == 0 and min_val < 0.08:
            break

    if best is None:
        return rw * 0.5, rh * 0.5, 0.0, 1.0
    _, cx, cy, ang, raw_val = best
    return cx, cy, float(ang), raw_val


def pack_atlas(part_names, atlas_name="cap_all_poses"):
    pad = 4
    max_w = 2048
    loaded = {n: load_part(n) for n in sorted(set(part_names))}
    items = sorted(loaded.items(), key=lambda kv: -kv[1].height)

    x, y, row_h = pad, pad, 0
    placements = {}
    used_w = 0
    for name, im in items:
        w, h = im.size
        if x + w + pad > max_w:
            x = pad
            y += row_h + pad
            row_h = 0
        placements[name] = (x, y, w, h)
        x += w + pad
        row_h = max(row_h, h)
        used_w = max(used_w, x)

    atlas_w = min(max_w, ((used_w + 3) // 4) * 4)
    atlas_h = ((y + row_h + pad + 3) // 4) * 4
    atlas_im = Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0))
    for name, (px, py, w, h) in placements.items():
        atlas_im.paste(loaded[name], (px, py))

    atlas_im.save(os.path.join(OUT_DIR, f"{atlas_name}.png"))
    lines = [
        f"{atlas_name}.png",
        f"size: {atlas_w},{atlas_h}",
        "format: RGBA8888",
        "filter: Linear,Linear",
        "repeat: none",
    ]
    for name, (px, py, w, h) in placements.items():
        lines.extend([
            name,
            "  rotate: false",
            f"  xy: {px}, {py}",
            f"  size: {w}, {h}",
            f"  orig: {w}, {h}",
            "  offset: 0, 0",
            "  index: -1",
        ])
    with open(os.path.join(OUT_DIR, f"{atlas_name}.atlas"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return loaded, (atlas_w, atlas_h)


def build_and_test():
    all_part_names = [p for recipe in POSE_RECIPES.values() for _, p in recipe]
    loaded_parts, atlas_size = pack_atlas(all_part_names, "cap_all_poses")

    # Единый список слотов (максимально покрывающий drawOrder)
    slot_names = ["prop", "arm_far", "legs_far", "legs", "shirt", "torso", "head", "face", "arm_near"]
    bones = [{"name": "root"}]
    for s in slot_names:
        bones.append({"name": f"b_{s}", "parent": "root"})

    slots = [{"name": s, "bone": f"b_{s}"} for s in slot_names]
    skin_attachments = {s: {} for s in slot_names}
    for recipe in POSE_RECIPES.values():
        for s, p in recipe:
            im = loaded_parts[p]
            skin_attachments[s][p] = {"x": 0, "y": 0, "width": im.width, "height": im.height}

    animations = {}
    iou_report = {}
    compare_rows = []

    for pose_name, recipe in POSE_RECIPES.items():
        ref_im = Image.open(os.path.join(REFS_DIR, f"{pose_name}.png")).convert("RGBA")
        ref_arr = np.array(ref_im)
        rh, rw = ref_arr.shape[:2]

        # Центр по X = rw/2, земля y=0 -> rh
        slot_timelines = {s: {"attachment": [{"time": 0, "name": None}]} for s in slot_names}
        bone_timelines = {}

        # Вычисляем позиции деталей относительно референса
        rendered = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        for s, p in recipe:
            part_im = loaded_parts[p]
            part_arr = np.array(part_im)
            cx, cy, ang, score = match_part_in_ref(ref_arr, part_arr, allow_angles=True)

            # В Spine: (0, 0) — центр низа референса
            sx = round(cx - rw * 0.5, 2)
            sy = round(rh - cy, 2)

            slot_timelines[s] = {"attachment": [{"time": 0, "name": p}]}
            bname = f"b_{s}"
            bt = {"translate": [{"time": 0, "x": sx, "y": sy}]}
            if abs(ang) > 0.1:
                bt["rotate"] = [{"time": 0, "angle": round(ang, 2)}]
            bone_timelines[bname] = bt

            # Сразу рисуем в rendered для E2E-проверки
            draw_im = part_im.rotate(ang, resample=Image.BICUBIC, expand=True) if abs(ang) > 0.1 else part_im
            px = int(round(cx - draw_im.width * 0.5))
            py = int(round(cy - draw_im.height * 0.5))
            # Безопасная вставка в границы (rw, rh)
            tmp = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
            tmp.paste(draw_im, (px, py))
            rendered = Image.alpha_composite(rendered, tmp)

        # Вычисляем IoU силуэта
        ref_mask = ref_arr[:, :, 3] > 24
        ren_arr = np.array(rendered)
        ren_mask = ren_arr[:, :, 3] > 24
        inter = np.count_nonzero(ref_mask & ren_mask)
        union = np.count_nonzero(ref_mask | ren_mask)
        iou = (inter / union) if union > 0 else 0.0
        iou_report[pose_name] = round(iou, 3)

        # Карточка сравнения: Ref | Spine | Overlay
        ov = Image.new("RGBA", (rw, rh), (20, 22, 28, 255))
        # Красный = только реф, Зелёный = совпало, Синий = только сборка
        ov_arr = np.array(ov)
        ov_arr[ref_mask & ~ren_mask] = [230, 70, 70, 255]
        ov_arr[~ref_mask & ren_mask] = [70, 140, 255, 255]
        ov_arr[ref_mask & ren_mask] = [80, 210, 120, 255]
        ov = Image.fromarray(ov_arr)

        row_im = Image.new("RGBA", (rw * 3 + 20, rh + 40), (24, 26, 34, 255))
        row_im.paste(ref_im, (0, 36))
        row_im.paste(rendered, (rw + 10, 36))
        row_im.paste(ov, (rw * 2 + 20, 36))
        d = ImageDraw.Draw(row_im)
        d.text((8, 8), f"{pose_name} | IoU: {iou:.1%}", fill=(255, 255, 255, 255))
        compare_rows.append(row_im)

        animations[pose_name] = {
            "slots": slot_timelines,
            "bones": bone_timelines,
        }

    # Сохраняем JSON
    skel_json = {
        "skeleton": {
            "hash": "kep_all_poses_v1",
            "spine": "3.8.75",
            "x": -350,
            "y": 0,
            "width": 700,
            "height": 1100,
            "images": "./parts/all/",
        },
        "bones": bones,
        "slots": slots,
        "skins": [{"name": "default", "attachments": skin_attachments}],
        "animations": animations,
    }
    json_path = os.path.join(OUT_DIR, "cap_all_poses.json")
    with open(json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(skel_json, f, ensure_ascii=False, indent=2)

    # Склеиваем E2E-лист сравнения
    max_w = max(r.width for r in compare_rows)
    total_h = sum(r.height + 10 for r in compare_rows)
    sheet = Image.new("RGBA", (max_w, total_h), (18, 20, 26, 255))
    cy = 0
    for r in compare_rows:
        sheet.paste(r, (0, cy))
        cy += r.height + 10
    # Сохраняем уменьшенную копию (шириной до 1800px) для быстрого просмотра
    scale = min(1.0, 1800.0 / sheet.width)
    if scale < 1.0:
        sheet = sheet.resize((int(sheet.width * scale), int(sheet.height * scale)))
    cmp_path = os.path.join(KEP_DIR, "e2e_compare.png")
    sheet.save(cmp_path)

    print("Atlas:", atlas_size)
    print("Wrote:", json_path)
    print("Compare sheet:", cmp_path)
    for k, v in iou_report.items():
        print(f"  {k:12s}: IoU = {v:.3f}")


if __name__ == "__main__":
    build_and_test()
