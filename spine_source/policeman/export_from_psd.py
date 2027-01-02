"""Автоэкспорт слоёв из последнего версионного PSD (Полицейский/02_PSD/Policeman_vNN.psd)
в Полицейский/parts/<stage>/<phase>/<layer>.png + layout.json для пересборки Spine.

Использование:
    python -X utf8 scripts/export_from_psd.py
    python -X utf8 scripts/export_from_psd.py --psd 02_PSD/Policeman_v02.psd
"""
import argparse
import json
import re
from pathlib import Path
from PIL import Image
import psd_tools

POL_DIR = Path(__file__).resolve().parent.parent
PSD_DIR = POL_DIR / "02_PSD"
PARTS_DIR = POL_DIR / "parts"

STAGE_MAP = {
    "Stage1_Fat": "stage1_fat",
    "Stage2_Fit": "stage2_fit",
    "Stage3_Marathon": "stage3_marathon",
}


def find_latest_psd() -> Path:
    candidates = []
    for p in PSD_DIR.glob("Policeman_v*.psd"):
        m = re.search(r"_v(\d+)(?:_[a-z0-9]+)?\.psd$", p.name, re.IGNORECASE)
        if m:
            candidates.append((int(m.group(1)), p))
    if not candidates:
        raise FileNotFoundError(f"Не найден Policeman_vNN.psd в {PSD_DIR}")
    candidates.sort(key=lambda t: t[0])
    return candidates[-1][1]


def composite_modular_head(pg) -> tuple | None:
    """Composite visible Head_Shapes + visible Face_Expressions into head.png (neck stays separate on torso!)."""
    pw = pg.right - pg.left
    ph = pg.bottom - pg.top
    if pw <= 0 or ph <= 0:
        return None
    canvas = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    found = False
    for layer in pg:
        lname = layer.name.strip(" \x00")
        if layer.is_group() and lname in ("Head_Shapes", "Face_Expressions") and layer.is_visible():
            for sub in layer:
                if not sub.is_group() and sub.is_visible():
                    im = sub.topil()
                    if im is not None:
                        canvas.alpha_composite(im.convert("RGBA"), (int(sub.left - pg.left), int(sub.top - pg.top)))
                        found = True
    if not found:
        return None
    bb = canvas.getbbox()
    if not bb:
        return None
    crop = canvas.crop(bb)
    return crop, [int(bb[0]), int(bb[1])]


def export_psd(psd_path: Path):
    psd = psd_tools.PSDImage.open(psd_path)
    total_exported = 0
    is_modular_v15 = bool(re.search(r"_v(1[5-9]|[2-9]\d)", psd_path.name, re.IGNORECASE))

    # Export Shared_Modular_Props if present
    shared_dir = PARTS_DIR / "shared"
    shared_dir.mkdir(parents=True, exist_ok=True)
    for sg in psd:
        sg_name = sg.name.strip(" \x00")
        if sg.is_group() and sg_name == "Shared_Modular_Props":
            for sub in sg:
                if not sub.is_group():
                    im = sub.topil()
                    if im is not None:
                        sname = sub.name.strip(" \x00")
                        im.save(shared_dir / f"{sname}.png")
                        total_exported += 1

    for sg in psd:
        sg_name = sg.name.strip(" \x00")
        if not sg.is_group() or sg_name not in STAGE_MAP:
            continue
        stage_slug = STAGE_MAP[sg_name]
        stage_meta = {
            "source_psd": psd_path.name,
            "stage": stage_slug,
            "modular_v15": is_modular_v15,
            "phases": {},
        }
        for pg in sg:
            pg_name = pg.name.strip(" \x00")
            if not pg.is_group() or pg_name not in ("phase_1", "phase_2"):
                continue
            out_phase_dir = PARTS_DIR / stage_slug / f"{pg_name}_from_psd"
            out_phase_dir.mkdir(parents=True, exist_ok=True)
            phase_meta = {"bbox": list(pg.bbox), "layers": {}}
            for layer in pg:
                lname = layer.name.strip(" \x00")
                if layer.is_group() or lname in ("ref_full", "hat_v04_backup"):
                    continue
                im = layer.topil()
                if im is None:
                    continue
                out_png = out_phase_dir / f"{lname}.png"
                im.save(out_png)
                phase_meta["layers"][lname] = {
                    "file": f"{pg_name}_from_psd/{lname}.png",
                    "xy": [int(layer.left - pg.left), int(layer.top - pg.top)],
                    "size": [int(im.width), int(im.height)],
                    "visible": bool(layer.visible),
                }
                total_exported += 1

            # Composite modular head (neck + Head_Shapes + Face_Expressions) if no flat `head` layer
            if "head" not in phase_meta["layers"]:
                head_res = composite_modular_head(pg)
                if head_res is not None:
                    head_im, head_xy = head_res
                    head_im.save(out_phase_dir / "head.png")
                    phase_meta["layers"]["head"] = {
                        "file": f"{pg_name}_from_psd/head.png",
                        "xy": head_xy,
                        "size": [int(head_im.width), int(head_im.height)],
                        "visible": True,
                    }
                    total_exported += 1

            stage_meta["phases"][pg_name] = phase_meta

            # Update shared hold-hat arm sprites & meta from Stage1_Fat/phase_1
            if stage_slug == "stage1_fat" and pg_name == "phase_1":
                L = phase_meta["layers"]
                if "arm_far_hat_back" in L and "arm_far_hat_front" in L and "hat" in L and "torso" in L:
                    for key, fn in (("arm_far_hat_back", "arm_far_hat_back.png"), ("arm_far_hat_front", "arm_far_hat_front.png")):
                        src_im = Image.open(out_phase_dir / f"{key}.png")
                        src_im.save(shared_dir / fn)
                    hh_meta = {
                        "source": psd_path.name,
                        "ref_stage": "stage1_fat",
                        "ref_hat_xy": L["hat"]["xy"],
                        "ref_hat_size": L["hat"]["size"],
                        "ref_torso_xy": L["torso"]["xy"],
                        "ref_torso_size": L["torso"]["size"],
                        "back": {
                            "file": "arm_far_hat_back.png",
                            "xy": L["arm_far_hat_back"]["xy"],
                            "size": L["arm_far_hat_back"]["size"],
                        },
                        "front": {
                            "file": "arm_far_hat_front.png",
                            "xy": L["arm_far_hat_front"]["xy"],
                            "size": L["arm_far_hat_front"]["size"],
                        },
                    }
                    (shared_dir / "arm_far_hat_meta.json").write_text(
                        json.dumps(hh_meta, ensure_ascii=False, indent=2), encoding="utf-8"
                    )

        meta_path = PARTS_DIR / stage_slug / "psd_layout.json"
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(json.dumps(stage_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK: экспортировано {total_exported} слоёв из {psd_path.name} -> {PARTS_DIR} (modular_v15={is_modular_v15})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--psd", type=str, default=None, help="Путь к конкретному PSD (по умолчанию последний vNN)")
    args = ap.parse_args()
    psd_path = Path(args.psd) if args.psd else find_latest_psd()
    export_psd(psd_path)


if __name__ == "__main__":
    main()
