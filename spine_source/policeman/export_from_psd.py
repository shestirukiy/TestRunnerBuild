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
        m = re.search(r"_v(\d+)\.psd$", p.name, re.IGNORECASE)
        if m:
            candidates.append((int(m.group(1)), p))
    if not candidates:
        raise FileNotFoundError(f"Не найден Policeman_vNN.psd в {PSD_DIR}")
    candidates.sort(key=lambda t: t[0])
    return candidates[-1][1]


def export_psd(psd_path: Path):
    psd = psd_tools.PSDImage.open(psd_path)
    total_exported = 0
    for sg in psd:
        sg_name = sg.name.strip(" \x00")
        if not sg.is_group() or sg_name not in STAGE_MAP:
            continue
        stage_slug = STAGE_MAP[sg_name]
        stage_meta = {"source_psd": psd_path.name, "stage": stage_slug, "phases": {}}
        for pg in sg:
            pg_name = pg.name.strip(" \x00")
            if not pg.is_group() or pg_name not in ("phase_1", "phase_2"):
                continue
            out_phase_dir = PARTS_DIR / stage_slug / f"{pg_name}_from_psd"
            out_phase_dir.mkdir(parents=True, exist_ok=True)
            phase_meta = {"bbox": list(pg.bbox), "layers": {}}
            for layer in pg:
                lname = layer.name.strip(" \x00")
                if layer.is_group() or lname in ("ref_full",):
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
            stage_meta["phases"][pg_name] = phase_meta
        meta_path = PARTS_DIR / stage_slug / "psd_layout.json"
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(json.dumps(stage_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK: экспортировано {total_exported} слоёв из {psd_path.name} -> {PARTS_DIR}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--psd", type=str, default=None, help="Путь к конкретному PSD (по умолчанию последний vNN)")
    args = ap.parse_args()
    psd_path = Path(args.psd) if args.psd else find_latest_psd()
    export_psd(psd_path)


if __name__ == "__main__":
    main()
