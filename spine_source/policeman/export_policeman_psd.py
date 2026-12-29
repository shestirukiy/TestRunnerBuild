"""Создаёт чистый структурированный PSD-файл `Полицейский/Policeman_Parts_Named.psd`
с 6 группами слоёв (3 стадии x 2 фазы бега: Phase 1 вверху, Phase 2 внизу).

Внутри каждой группы слои расположены в точном Z-порядке (сверху вниз):
  arm_near -> head -> torso -> leg_near -> leg_far -> arm_far -> [ref_full (скрыт)]
чтобы удобно редактировать текстуры и двигать детали для показа ключевых поз.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
import psd_tools
import pytoshop
from pytoshop.user import nested_layers

POL_DIR = Path(__file__).resolve().parent
PARTS_DIR = POL_DIR / "parts"
OUT_PSD = POL_DIR / "Policeman_Parts_Named.psd"
QA_PNG = Path(r"C:\Users\Shestirukiy\.gemini\antigravity\brain\50aa3096-4d6a-43cb-8255-df138c209b95\scratch\psd_composite_qa.png")

CANVAS_W = 3000
CANVAS_H = 2680

STAGE_COLS = [
    ("stage1_fat", "Stage1_Fat", 60),
    ("stage2_fit", "Stage2_Fit", 1060),
    ("stage3_marathon", "Stage3_Marathon", 2040),
]

ROW_Y = {
    1: 60,
    2: 1380,
}


def make_layer(name: str, im: Image.Image, left: int, top: int, visible: bool = True):
    im_rgba = im.convert("RGBA")
    arr = np.array(im_rgba)
    channels = {
        0: arr[:, :, 0],
        1: arr[:, :, 1],
        2: arr[:, :, 2],
        -1: arr[:, :, 3],
    }
    return nested_layers.Image(
        name=name,
        visible=visible,
        opacity=255,
        top=int(top),
        left=int(left),
        bottom=int(top + im_rgba.height),
        right=int(left + im_rgba.width),
        channels=channels,
        color_mode=pytoshop.enums.ColorMode.rgb,
    )


def main():
    groups = []

    # Top row = Phase 1 groups, Second row = Phase 2 groups (top-most groups first in Photoshop panel)
    for phase in (1, 2):
        oy = ROW_Y[phase]
        for st_folder, st_label, ox in STAGE_COLS:
            sdir = PARTS_DIR / st_folder
            layout = json.loads((sdir / "layout.json").read_text(encoding="utf-8"))
            parts = layout["parts"]
            dx_al, dy_al = layout["p2_align_offset"]

            if phase == 1:
                leg_near_key = "leg_near_front"
                leg_far_key = "leg_far_back"
                ref_file = "full_phase1.png"
                ref_ox, ref_oy = ox, oy
                # Phase 1 & 2 upper body coordinates stay consistent
                upper_off = (0, 0)
            else:
                leg_near_key = "leg_near_back"
                leg_far_key = "leg_far_front"
                ref_file = "full_phase2.png"
                ref_ox, ref_oy = ox + dx_al, oy + dy_al
                upper_off = (0, 0)

            ordered_specs = [
                ("arm_near", upper_off),
                ("head", upper_off),
                ("torso", upper_off),
                (leg_near_key, (0, 0)),
                (leg_far_key, (0, 0)),
                ("arm_far", upper_off),
            ]

            grp_layers = []
            short_prefix = st_label.split("_")[0].lower()  # stage1 / stage2 / stage3
            for pkey, (ex, ey) in ordered_specs:
                pinfo = parts[pkey]
                im = Image.open(sdir / pinfo["file"]).convert("RGBA")
                px_x, px_y = pinfo["xy"]
                layer_name = f"{short_prefix}_p{phase}_{pkey}"
                grp_layers.append(make_layer(layer_name, im, ox + px_x + ex, oy + px_y + ey, visible=True))

            # Hidden unsplit full reference image aligned right under the parts for comparison
            ref_im = Image.open(sdir / ref_file).convert("RGBA")
            grp_layers.append(
                make_layer(f"ref_{short_prefix}_p{phase}_full", ref_im, ref_ox, ref_oy, visible=False)
            )

            groups.append(
                nested_layers.Group(
                    name=f"{st_label}_Phase{phase}",
                    layers=grp_layers,
                    closed=False,
                    visible=True,
                )
            )

    # Bottom optional cream background (hidden by default so transparent PNG export stays clean)
    bg_im = Image.new("RGBA", (CANVAS_W, CANVAS_H), (248, 235, 203, 255))
    groups.append(make_layer("Background_Cream", bg_im, 0, 0, visible=False))

    psd = nested_layers.nested_layers_to_psd(
        groups,
        color_mode=pytoshop.enums.ColorMode.rgb,
        size=(CANVAS_W, CANVAS_H),
    )
    with open(OUT_PSD, "wb") as f:
        psd.write(f)

    # Verify with psd_tools and save visual composite check
    check = psd_tools.PSDImage.open(OUT_PSD)
    comp = check.composite(force=True)
    comp.resize((comp.width // 2, comp.height // 2), Image.Resampling.LANCZOS).save(QA_PNG)
    print(f"Created {OUT_PSD}: {check.width}x{check.height}, top-level items={len(check)}")
    for item in check:
        if item.is_group():
            print(f"  Group {item.name!r}: {[c.name for c in item]}")
        else:
            print(f"  Layer {item.name!r} vis={item.visible}")
    print(f"Saved PSD composite QA: {QA_PNG}")


if __name__ == "__main__":
    main()
