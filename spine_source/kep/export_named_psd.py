"""Создаёт чистый PSD-файл Кеп/Cap_Parts_Named.psd со всеми 73 нарезанными элементами
и уникальными логичными именами слоёв (плюс дублирует PNG с теми же именами в Кеп/parts/named/).
"""
import json
import os
import numpy as np
from PIL import Image
import psd_tools
import pytoshop
from pytoshop.user import nested_layers

KEP_DIR = os.path.dirname(os.path.abspath(__file__))
PARTS_ALL_DIR = os.path.join(KEP_DIR, "parts", "all")
NAMED_DIR = os.path.join(KEP_DIR, "parts", "named")
OUT_PSD = os.path.join(KEP_DIR, "Cap_Parts_Named.psd")
os.makedirs(NAMED_DIR, exist_ok=True)

# Логичные уникальные имена для всех 73 элементов
RENAME_MAP = {
    "01_sloy_123": "leg_run_bent_1",
    "02_sloy_135": "arm_bent_fist",
    "03_sloy_135_kopiya": "arm_straight_fist",
    "04_sloy_163_kopiya_10": "legs_jump",
    "05_sloy_173_kopiya": "legs_crouch_side",
    "06_sloy_42": "jacket_sleeve_bent",
    "07_sloy_115": "legs_wide_stand",
    "08_sloy_116": "arm_muscle_left",
    "09_sloy_117": "torso_jacket_open",
    "10_sloy_118": "arm_muscle_right",
    "11_sloy_163_kopiya_9": "shadow_ground",
    "12_sloy_48": "arm_seeds_eat",
    "13_sloy_49": "hand_seeds_eat",
    "14_sloy_50": "cone_seeds_open",
    "15_sloy_112": "torso_jacket_vertical",
    "16_sloy_23_kopiya_4": "jacket_glide_dome",
    "17_sloy_125": "jacket_glide_inner",
    "18_sloy_114": "arm_c_curve_fist",
    "19_sloy_113": "arm_seeds_hold_full",
    "20_sloy_47": "leg_vertical_front",
    "21_sloy_45": "torso_jacket_jump",
    "22_sloy_139": "shirt_tilted",
    "23_sloy_138": "legs_djump_kick",
    "24_sloy_137": "torso_jacket_fly",
    "25_sloy_140": "jacket_hood_tail",
    "26_sloy_136": "arm_jump_chest",
    "27_sloy_36_kopiya": "arm_straight_down",
    "28_sloy_163_kopiya_4": "legs_stand_straight",
    "29_sloy_67_kopiya": "face_whistle_angry",
    "30_gruppa_5": "head_full_roar",
    "31_sloy_11_kopiya_28": "head_full_smile",
    "32_gruppa_8": "head_full_wow",
    "34_capstandsiga1_alpha": "ref_stand_siga",
    "35_sloy_30": "legs_stand_alt",
    "36_sloy_37": "shoe_stand_left",
    "37_sloy_30_kopiya": "legs_stand",
    "38_sloy_32": "shirt_stand",
    "39_sloy_32_kopiya": "shirt_wide",
    "40_sloy_29_kopiya": "arm_stand_siga",
    "41_sloy_28": "torso_jacket_stand",
    "42_sloy_26": "face_look_back",
    "43_sloy_24": "face_smirk",
    "44_sloy_19": "mouth_line",
    "45_sloy_84_kopiya_6": "face_neutral",
    "46_gruppa_7": "eyes_squint",
    "47_gruppa_3": "face_smile_open",
    "48_gruppa_6": "face_scream_wink",
    "49_gruppa_4": "face_grin",
    "50_gruppa_2": "face_pain_grit",
    "51_sloy_2_kopiya": "face_skeptic",
    "52_sloy_29": "jacket_lapel_stand",
    "53_sloy_2_kopiya_3": "head_blank",
    "54_sloy_36": "leg_run_front",
    "55_sloy_124": "leg_run_back",
    "56_sloy_35": "leg_run_fast",
    "57_sloy_40": "arm_run_back",
    "58_sloy_39": "torso_jacket_run",
    "59_sloy_41": "arm_run_bent",
    "60_sloy_41_kopiya": "arm_run_front",
    "61_sloy_43": "hand_run_fist",
    "62_sloy_112_kopiya_4": "arm_bag_hold",
    "63_sloy_138_kopiya_3": "bag_tilted",
    "64_sloy_138_kopiya_2": "bag_straight",
    "65_sloy_119": "hand_thumb",
    "66_sloy_120": "jacket_edge_bag",
    "67_sloy_121": "arm_bag_tuck",
    "68_sloy_122": "torso_jacket_flap",
    "69_sloy_36_kopiya_6": "arm_crouch_fist",
    "70_sloy_44_kopiya": "collar_patch",
    "71_sloy_31": "leg_run_stride",
    "72_sloy_134": "leg_jump_bent_r",
    "73_gruppa_9": "leg_jump_bent_l",
    "hat_cap": "hat_cap",
}


def main():
    manifest = json.load(open(os.path.join(PARTS_ALL_DIR, "manifest.json"), encoding="utf-8"))
    # Проверка уникальности имён
    names = list(RENAME_MAP.values())
    assert len(names) == len(set(names)), "Duplicate names in RENAME_MAP!"

    psd_layers = []
    # Обратный порядок для pytoshop (снизу вверх)
    for item in manifest:
        stem = os.path.splitext(item["file"])[0]
        new_name = RENAME_MAP[stem]
        im = Image.open(os.path.join(PARTS_ALL_DIR, item["file"])).convert("RGBA")
        im.save(os.path.join(NAMED_DIR, f"{new_name}.png"))

        x1, y1, x2, y2 = item["psd_bbox"]
        # Кепку кладём аккуратно над head_blank (head_blank ~ 589, 864)
        if stem == "hat_cap":
            x1, y1 = 580, 710
            x2, y2 = x1 + im.width, y1 + im.height

        arr = np.array(im)  # (H, W, 4) RGBA
        channels = {
            0: arr[:, :, 0],  # R
            1: arr[:, :, 1],  # G
            2: arr[:, :, 2],  # B
            -1: arr[:, :, 3], # A
        }
        layer = nested_layers.Image(
            name=new_name,
            visible=(new_name != "ref_stand_siga"),
            opacity=255,
            top=int(y1),
            left=int(x1),
            bottom=int(y2),
            right=int(x2),
            channels=channels,
            color_mode=pytoshop.enums.ColorMode.rgb,
        )
        psd_layers.append(layer)

    psd = nested_layers.nested_layers_to_psd(
        psd_layers,
        color_mode=pytoshop.enums.ColorMode.rgb,
        size=(3683, 3857),
    )
    with open(OUT_PSD, "wb") as f:
        psd.write(f)

    # Проверка чтения через psd_tools
    check = psd_tools.PSDImage.open(OUT_PSD)
    print(f"Created {OUT_PSD}: {check.width}x{check.height}, layers={len(check)}")
    print(f"Named PNGs saved to {NAMED_DIR}: {len(os.listdir(NAMED_DIR))}")


if __name__ == "__main__":
    main()
