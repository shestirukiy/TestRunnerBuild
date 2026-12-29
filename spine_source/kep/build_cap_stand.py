"""Сборка Spine 3.8 рига cap_stand (Стойка, Кепка, Семечки/Попай, Барсетка) из Cap_Textures.psd и Кеп эскиз4.psd."""
import json
import os
import math
import numpy as np
import psd_tools
from PIL import Image

KEP_DIR = os.path.dirname(os.path.abspath(__file__))
TEX_PSD = os.path.join(KEP_DIR, "Cap_Textures.psd")
SKETCH_PSD = os.path.join(KEP_DIR, "Кеп эскиз4.psd")
PARTS_DIR = os.path.join(KEP_DIR, "parts", "stand")
OUT_DIR = os.path.join(KEP_DIR, "spine_export")

os.makedirs(PARTS_DIR, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)


def crop_rgba(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    arr = np.array(im)
    ys, xs = np.where(arr[:, :, 3] > 8)
    if len(xs) == 0:
        return im.crop((0, 0, 1, 1))
    return im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))


def extract_parts():
    psd = psd_tools.PSDImage.open(TEX_PSD)
    by_name = {l.name: l for l in psd}

    parts = {}

    def save_layer(key, layer_name):
        im = crop_rgba(by_name[layer_name].composite())
        p = os.path.join(PARTS_DIR, f"{key}.png")
        im.save(p)
        parts[key] = im
        return im

    def save_merged(key, layer_names):
        # Объединяем несколько слоёв в общих координатах PSD
        layers = [by_name[n] for n in layer_names]
        x1 = min(l.left for l in layers)
        y1 = min(l.top for l in layers)
        x2 = max(l.right for l in layers)
        y2 = max(l.bottom for l in layers)
        canvas = Image.new("RGBA", (x2 - x1, y2 - y1), (0, 0, 0, 0))
        for l in layers:
            lim = l.composite().convert("RGBA")
            canvas.alpha_composite(lim, (l.left - x1, l.top - y1))
        im = crop_rgba(canvas)
        p = os.path.join(PARTS_DIR, f"{key}.png")
        im.save(p)
        parts[key] = im
        return im

    # Стойка
    save_merged("legs_stand", ["Слой 37", "Слой 30 копия"])
    save_layer("shirt_stand", "Слой 32")
    save_layer("jacket_stand", "Слой 28")
    save_layer("arm_near_siga", "Слой 29 копия")
    save_layer("head_blank", "Слой 2 копия 3")

    # Лица (эмоции)
    save_layer("face_neutral", "Группа 4")
    save_layer("face_smile", "Группа 3")
    save_layer("face_laugh", "Группа 6")
    save_layer("face_roar", "Группа 2")
    save_layer("face_smirk", "Слой 24")
    save_layer("face_serious", "Слой 84 копия 6")
    save_layer("face_angry", "Слой 67 копия")
    save_layer("face_look", "Слой 26")

    # Семечки (Моряк Попай)
    save_layer("arm_near_seeds_hold", "Слой 113")
    save_merged("arm_near_seeds_eat", ["Слой 48", "Слой 49", "Слой 50"])
    save_layer("legs_muscle", "Слой 115")
    save_layer("torso_muscle", "Слой 117")
    save_layer("arm_near_muscle", "Слой 116")
    save_layer("arm_far_muscle", "Слой 118")

    # Барсетка
    save_layer("bag_item", "Слой 138 копия 2")
    save_layer("arm_near_bag", "Слой 112 копия 4")
    save_layer("jacket_flap", "Слой 122")
    save_layer("arm_near_tuck", "Слой 121")

    # Кепка из Кеп эскиз4.psd
    psd4 = psd_tools.PSDImage.open(SKETCH_PSD)
    for l in psd4:
        if l.name == "Слой 11 копия":
            im = crop_rgba(l.composite())
            im.save(os.path.join(PARTS_DIR, "hat.png"))
            parts["hat"] = im
            break

    return parts


def pack_atlas(parts, atlas_name="cap_stand"):
    # Простая shelf-упаковка с отступами 4px
    pad = 4
    max_w = 2048
    items = sorted(parts.items(), key=lambda kv: -kv[1].height)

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

    total_h = y + row_h + pad
    # Округлим вверх до кратного 4
    atlas_w = min(max_w, ((used_w + 3) // 4) * 4)
    atlas_h = ((total_h + 3) // 4) * 4

    atlas_im = Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0))
    for name, (px, py, w, h) in placements.items():
        atlas_im.paste(parts[name], (px, py))

    png_path = os.path.join(OUT_DIR, f"{atlas_name}.png")
    atlas_im.save(png_path)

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

    atlas_path = os.path.join(OUT_DIR, f"{atlas_name}.atlas")
    with open(atlas_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    return placements, (atlas_w, atlas_h)


def build_skeleton(parts):
    # Опорный референс CapStandSiga1_alpha: 456 x 1014.
    # Переводим в систему Spine: (0, 0) под стопами, Y вверх.
    # Центр персонажа по X в референсе ~ 228, низ ног ~ y_ref = 1001.
    REF_CX = 228.0
    REF_BOTTOM = 1001.0

    def ref_to_spine(rx, ry, w, h):
        # rx, ry — левый верхний угол детали в координатах референса (Y вниз)
        cx = (rx + w * 0.5) - REF_CX
        cy = REF_BOTTOM - (ry + h * 0.5)
        return round(cx, 2), round(cy, 2)

    # Точные позиции деталей относительно референса (из замера cv2 + подгонка)
    # Ноги: (42, 573)
    # Куртка: (1, 206)
    # Рука с сигаретой: (211, 281)
    # Голова: (179, 1)
    # Лицо нейтральное: (276, 97)
    legs_w, legs_h = parts["legs_stand"].size
    legs_x, legs_y = ref_to_spine(42, 573, legs_w, legs_h)

    jac_w, jac_h = parts["jacket_stand"].size
    jac_x, jac_y = ref_to_spine(1, 206, jac_w, jac_h)

    arm_w, arm_h = parts["arm_near_siga"].size
    arm_x, arm_y = ref_to_spine(211, 281, arm_w, arm_h)

    head_w, head_h = parts["head_blank"].size
    head_x, head_y = ref_to_spine(179, 1, head_w, head_h)

    face_w, face_h = parts["face_neutral"].size
    face_x, face_y = ref_to_spine(276, 97, face_w, face_h)

    hat_w, hat_h = parts["hat"].size
    # Кепка на макушке головы (сидит плотно поверх волос)
    hat_x, hat_y = ref_to_spine(183, -7, hat_w, hat_h)

    # Координаты узлов скелета (абсолютные в Spine)
    HIP_X, HIP_Y = 0.0, 420.0
    TORSO_X, TORSO_Y = -20.0, 460.0
    HEAD_X, HEAD_Y = 55.0, 650.0
    HAT_X, HAT_Y = 95.0, 960.0
    ARM_N_X, ARM_N_Y = 15.0, 620.0
    ARM_F_X, ARM_F_Y = -80.0, 610.0

    bones = [
        {"name": "root"},
        {"name": "hip", "parent": "root", "x": HIP_X, "y": HIP_Y},
        {"name": "legs", "parent": "hip", "x": 0, "y": 0},
        {"name": "torso", "parent": "hip", "x": TORSO_X - HIP_X, "y": TORSO_Y - HIP_Y, "length": 190},
        {"name": "arm_far", "parent": "torso", "x": ARM_F_X - TORSO_X, "y": ARM_F_Y - TORSO_Y, "length": 160},
        {"name": "head", "parent": "torso", "x": HEAD_X - TORSO_X, "y": HEAD_Y - TORSO_Y, "length": 280},
        {"name": "hat", "parent": "head", "x": HAT_X - HEAD_X, "y": HAT_Y - HEAD_Y, "length": 80},
        {"name": "arm_near", "parent": "torso", "x": ARM_N_X - TORSO_X, "y": ARM_N_Y - TORSO_Y, "length": 160},
        {"name": "prop", "parent": "arm_near", "x": 90, "y": -20},
    ]

    slots = [
        {"name": "arm_far", "bone": "arm_far"},
        {"name": "legs", "bone": "legs", "attachment": "legs_stand"},
        {"name": "torso", "bone": "torso", "attachment": "jacket_stand"},
        {"name": "jacket_flap", "bone": "torso"},
        {"name": "prop", "bone": "prop"},
        {"name": "head", "bone": "head", "attachment": "head_blank"},
        {"name": "face", "bone": "head", "attachment": "face_neutral"},
        {"name": "hat", "bone": "hat", "attachment": "hat"},
        {"name": "arm_near", "bone": "arm_near", "attachment": "arm_near_siga"},
    ]

    def att(w, h, x, y, rot=0):
        d = {"x": round(x, 2), "y": round(y, 2), "width": w, "height": h}
        if rot:
            d["rotation"] = rot
        return d

    # Локальные координаты вложений относительно их костей
    skin = {
        "legs": {
            "legs_stand": att(legs_w, legs_h, legs_x - HIP_X, legs_y - HIP_Y),
            "legs_muscle": att(*parts["legs_muscle"].size, -10, -210),
        },
        "torso": {
            "jacket_stand": att(jac_w, jac_h, jac_x - TORSO_X, jac_y - TORSO_Y),
            "torso_muscle": att(*parts["torso_muscle"].size, -5, 25),
        },
        "jacket_flap": {
            "jacket_flap": att(*parts["jacket_flap"].size, 25, 10),
        },
        "head": {
            "head_blank": att(head_w, head_h, head_x - HEAD_X, head_y - HEAD_Y),
        },
        "face": {
            "face_neutral": att(face_w, face_h, face_x - HEAD_X, face_y - HEAD_Y),
            "face_smile": att(*parts["face_smile"].size, face_x - HEAD_X, face_y - HEAD_Y),
            "face_laugh": att(*parts["face_laugh"].size, face_x - HEAD_X, face_y - HEAD_Y),
            "face_roar": att(*parts["face_roar"].size, face_x - HEAD_X, face_y - HEAD_Y),
            "face_smirk": att(*parts["face_smirk"].size, face_x - HEAD_X, face_y - HEAD_Y),
            "face_serious": att(*parts["face_serious"].size, face_x - HEAD_X, face_y - HEAD_Y),
            "face_angry": att(*parts["face_angry"].size, face_x - HEAD_X, face_y - HEAD_Y),
            "face_look": att(*parts["face_look"].size, face_x - HEAD_X, face_y - HEAD_Y),
        },
        "hat": {
            "hat": att(hat_w, hat_h, hat_x - HAT_X, hat_y - HAT_Y),
        },
        "arm_near": {
            "arm_near_siga": att(arm_w, arm_h, arm_x - ARM_N_X, arm_y - ARM_N_Y),
            "arm_near_seeds_hold": att(*parts["arm_near_seeds_hold"].size, 70, -40),
            "arm_near_seeds_eat": att(*parts["arm_near_seeds_eat"].size, 60, -20),
            "arm_near_muscle": att(*parts["arm_near_muscle"].size, 95, 40),
            "arm_near_bag": att(*parts["arm_near_bag"].size, 75, -30),
            "arm_near_tuck": att(*parts["arm_near_tuck"].size, 55, -55),
        },
        "arm_far": {
            "arm_far_muscle": att(*parts["arm_far_muscle"].size, -65, 35),
        },
        "prop": {
            "bag_item": att(*parts["bag_item"].size, 25, 10),
        },
    }

    # Анимации (все зацикленные, 0 == end)
    animations = {
        "stand_idle": {
            "bones": {
                "hip": {
                    "translate": [
                        {"time": 0, "y": 0, "curve": 0.25, "c3": 0.75},
                        {"time": 1.0, "y": -6, "curve": 0.25, "c3": 0.75},
                        {"time": 2.0, "y": 0},
                    ],
                },
                "torso": {
                    "rotate": [
                        {"time": 0, "angle": 0, "curve": 0.25, "c3": 0.75},
                        {"time": 1.0, "angle": -1.8, "curve": 0.25, "c3": 0.75},
                        {"time": 2.0, "angle": 0},
                    ],
                    "scale": [
                        {"time": 0, "x": 1, "y": 1, "curve": 0.25, "c3": 0.75},
                        {"time": 1.0, "x": 1.015, "y": 0.985, "curve": 0.25, "c3": 0.75},
                        {"time": 2.0, "x": 1, "y": 1},
                    ],
                },
                "head": {
                    "rotate": [
                        {"time": 0, "angle": 0, "curve": 0.25, "c3": 0.75},
                        {"time": 1.0, "angle": 2.2, "curve": 0.25, "c3": 0.75},
                        {"time": 2.0, "angle": 0},
                    ],
                },
                "arm_near": {
                    "rotate": [
                        {"time": 0, "angle": 0, "curve": 0.25, "c3": 0.75},
                        {"time": 1.0, "angle": -4.0, "curve": 0.25, "c3": 0.75},
                        {"time": 2.0, "angle": 0},
                    ],
                },
            },
        },
        "hat_off": {
            "bones": {
                "hat": {
                    "translate": [
                        {"time": 0, "x": 0, "y": 0, "curve": 0.15, "c2": 0.6, "c3": 0.5, "c4": 1},
                        {"time": 0.45, "x": -110, "y": 190, "curve": 0.4, "c3": 0.8},
                        {"time": 0.9, "x": -180, "y": -40},
                        {"time": 1.3, "x": -180, "y": -40},
                        {"time": 1.6, "x": 0, "y": 0},
                    ],
                    "rotate": [
                        {"time": 0, "angle": 0},
                        {"time": 0.45, "angle": 28},
                        {"time": 0.9, "angle": 65},
                        {"time": 1.3, "angle": 65},
                        {"time": 1.6, "angle": 0},
                    ],
                },
                "head": {
                    "rotate": [
                        {"time": 0, "angle": 0},
                        {"time": 0.2, "angle": -6},
                        {"time": 0.8, "angle": 3},
                        {"time": 1.6, "angle": 0},
                    ],
                },
            },
            "slots": {
                "face": {
                    "attachment": [
                        {"time": 0, "name": "face_neutral"},
                        {"time": 0.15, "name": "face_look"},
                        {"time": 1.3, "name": "face_neutral"},
                    ],
                },
            },
        },
        "seeds_upgrade": {
            "slots": {
                "arm_near": {
                    "attachment": [
                        {"time": 0, "name": "arm_near_seeds_hold"},
                        {"time": 0.55, "name": "arm_near_seeds_eat"},
                        {"time": 1.15, "name": "arm_near_muscle"},
                        {"time": 2.35, "name": "arm_near_seeds_hold"},
                    ],
                },
                "arm_far": {
                    "attachment": [
                        {"time": 0, "name": None},
                        {"time": 1.15, "name": "arm_far_muscle"},
                        {"time": 2.35, "name": None},
                    ],
                },
                "torso": {
                    "attachment": [
                        {"time": 0, "name": "jacket_stand"},
                        {"time": 1.15, "name": "torso_muscle"},
                        {"time": 2.35, "name": "jacket_stand"},
                    ],
                },
                "legs": {
                    "attachment": [
                        {"time": 0, "name": "legs_stand"},
                        {"time": 1.15, "name": "legs_muscle"},
                        {"time": 2.35, "name": "legs_stand"},
                    ],
                },
                "face": {
                    "attachment": [
                        {"time": 0, "name": "face_smile"},
                        {"time": 0.55, "name": "face_laugh"},
                        {"time": 1.15, "name": "face_angry"},
                        {"time": 2.35, "name": "face_smile"},
                    ],
                },
            },
            "bones": {
                "torso": {
                    "scale": [
                        {"time": 0, "x": 1, "y": 1},
                        {"time": 0.9, "x": 0.95, "y": 0.92},
                        {"time": 1.15, "x": 1.1, "y": 1.08},
                        {"time": 1.55, "x": 1.02, "y": 1.02},
                        {"time": 1.95, "x": 1.07, "y": 1.05},
                        {"time": 2.35, "x": 1, "y": 1},
                        {"time": 2.8, "x": 1, "y": 1},
                    ],
                },
                "head": {
                    "rotate": [
                        {"time": 0, "angle": 0},
                        {"time": 0.55, "angle": 12},
                        {"time": 1.15, "angle": -4},
                        {"time": 2.35, "angle": 0},
                        {"time": 2.8, "angle": 0},
                    ],
                },
                "arm_near": {
                    "rotate": [
                        {"time": 0, "angle": 0},
                        {"time": 0.55, "angle": 10},
                        {"time": 1.15, "angle": 0},
                        {"time": 1.55, "angle": 8},
                        {"time": 1.95, "angle": -4},
                        {"time": 2.35, "angle": 0},
                        {"time": 2.8, "angle": 0},
                    ],
                },
            },
        },
        "bag_pickup": {
            "slots": {
                "arm_near": {
                    "attachment": [
                        {"time": 0, "name": "arm_near_bag"},
                        {"time": 1.0, "name": "arm_near_tuck"},
                        {"time": 1.9, "name": "arm_near_siga"},
                        {"time": 2.4, "name": "arm_near_bag"},
                    ],
                },
                "jacket_flap": {
                    "attachment": [
                        {"time": 0, "name": None},
                        {"time": 0.75, "name": "jacket_flap"},
                        {"time": 1.75, "name": None},
                    ],
                },
                "prop": {
                    "attachment": [
                        {"time": 0, "name": "bag_item"},
                        {"time": 1.4, "name": None},
                        {"time": 2.2, "name": "bag_item"},
                    ],
                },
                "face": {
                    "attachment": [
                        {"time": 0, "name": "face_smile"},
                        {"time": 0.8, "name": "face_smirk"},
                        {"time": 1.8, "name": "face_neutral"},
                        {"time": 2.4, "name": "face_smile"},
                    ],
                },
            },
            "bones": {
                "arm_near": {
                    "rotate": [
                        {"time": 0, "angle": 0},
                        {"time": 0.6, "angle": 8},
                        {"time": 1.1, "angle": -18},
                        {"time": 1.8, "angle": 0},
                        {"time": 2.4, "angle": 0},
                    ],
                },
                "prop": {
                    "translate": [
                        {"time": 0, "x": 0, "y": 0},
                        {"time": 0.7, "x": 15, "y": 15},
                        {"time": 1.35, "x": -105, "y": -20},
                        {"time": 2.2, "x": 0, "y": 0},
                        {"time": 2.4, "x": 0, "y": 0},
                    ],
                },
            },
        },
    }

    skeleton_json = {
        "skeleton": {
            "hash": "kep_stand_v1",
            "spine": "3.8.75",
            "x": -228,
            "y": 0,
            "width": 456,
            "height": 1020,
            "images": "./parts/stand/",
        },
        "bones": bones,
        "slots": slots,
        "skins": [{"name": "default", "attachments": skin}],
        "animations": animations,
    }

    json_path = os.path.join(OUT_DIR, "cap_stand.json")
    with open(json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(skeleton_json, f, ensure_ascii=False, indent=2)
    return json_path


def main():
    parts = extract_parts()
    placements, atlas_size = pack_atlas(parts, "cap_stand")
    json_path = build_skeleton(parts)
    print(f"Extracted {len(parts)} parts, atlas {atlas_size}, wrote {json_path}")


if __name__ == "__main__":
    main()
