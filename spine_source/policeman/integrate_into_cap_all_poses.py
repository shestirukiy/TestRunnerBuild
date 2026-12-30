"""Idempotently integrate Policeman v02 (3 stages) into Кеп/spine_export/cap_all_poses.{json,atlas}
so Spine Viewer shows ALL Kep + Policeman v02 animations and poses in ONE unified file,
and archives redundant standalone spine exports into Дубликаты/old_spine_exports/ (Zero Permanent Deletions).
"""
import copy
import json
import shutil
from pathlib import Path

POL_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = POL_DIR.parent
KEP_DIR = PROJECT_ROOT / "Кеп"
KEP_EXP = KEP_DIR / "spine_export"
POL_EXP = POL_DIR / "spine_export"

CAP_JSON = KEP_EXP / "cap_all_poses.json"
CAP_ATLAS = KEP_EXP / "cap_all_poses.atlas"
POL_JSON = POL_EXP / "policeman_3stages_v02.json"
POL_ATLAS = POL_EXP / "policeman_3stages_v02.atlas"
POL_PNG = POL_EXP / "policeman_3stages_v02.png"


def remap_mesh_vertices(vertices, index_map):
    """Remap Spine 3.8 weighted mesh vertex bone indices: [count, b0, x0, y0, w0, ...]"""
    out = []
    i = 0
    n = len(vertices)
    while i < n:
        cnt = int(vertices[i])
        out.append(cnt)
        i += 1
        for _ in range(cnt):
            old_b = int(vertices[i])
            out.append(index_map[old_b])
            out.append(vertices[i + 1])
            out.append(vertices[i + 2])
            out.append(vertices[i + 3])
            i += 4
    return out


def main():
    # 1. Backup existing cap_all_poses.{json,atlas}
    bak_dir = KEP_DIR / "Дубликаты"
    bak_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(CAP_JSON, bak_dir / "cap_all_poses_before_pol_v02.json")
    shutil.copy2(CAP_ATLAS, bak_dir / "cap_all_poses_before_pol_v02.atlas")

    cap = json.loads(CAP_JSON.read_text(encoding="utf-8"))
    pol = json.loads(POL_JSON.read_text(encoding="utf-8"))

    # 2. Strip old pol_* bones, slots, skin attachments, and old police_* animations from cap
    old_kep_bones = [b for b in cap["bones"] if not b["name"].startswith("pol_")]
    old_bone_idx = {b["name"]: i for i, b in enumerate(cap["bones"])}
    new_kep_idx = {b["name"]: i for i, b in enumerate(old_kep_bones)}

    # Check if any Kep bone index shifted (only if pol_ bones were before Kep bones — remap just in case!)
    kep_shifted = any(old_bone_idx[b["name"]] != new_kep_idx[b["name"]] for b in old_kep_bones)
    kep_idx_map = {old_bone_idx[b["name"]]: new_kep_idx[b["name"]] for b in old_kep_bones}

    kep_slots = [s for s in cap["slots"] if not s["name"].startswith("pol_")]
    kep_slot_names = [s["name"] for s in kep_slots]

    kep_skin = {k: v for k, v in cap["skins"][0]["attachments"].items() if not k.startswith("pol_")}
    if kep_shifted:
        for sname, atts in kep_skin.items():
            for aname, att in atts.items():
                if att.get("type") == "mesh" and len(att.get("vertices", [])) > len(att.get("uvs", [])):
                    att["vertices"] = remap_mesh_vertices(att["vertices"], kep_idx_map)

    # 3. Append new pol_* bones and remap pol mesh vertex bone indices
    merged_bones = list(old_kep_bones)
    pol_idx_map = {0: 0}  # root -> 0
    for old_i, b in enumerate(pol["bones"]):
        if old_i == 0:
            continue
        pol_idx_map[old_i] = len(merged_bones)
        merged_bones.append(copy.deepcopy(b))

    new_pol_slots = copy.deepcopy(pol["slots"])
    new_pol_slot_names = [s["name"] for s in new_pol_slots]
    # Default pol slots hidden in setup pose (shown only in police_* animations)
    for s in new_pol_slots:
        s.pop("attachment", None)

    new_pol_skin = copy.deepcopy(pol["skins"][0]["attachments"])
    for sname, atts in new_pol_skin.items():
        for aname, att in atts.items():
            if att.get("type") == "mesh" and len(att.get("vertices", [])) > len(att.get("uvs", [])):
                att["vertices"] = remap_mesh_vertices(att["vertices"], pol_idx_map)

    merged_slots = kep_slots + new_pol_slots
    merged_skin = dict(kep_skin)
    merged_skin.update(new_pol_skin)

    # 4. Clean Kep animations (strip old pol_* slot/bone tracks, hide new pol_* slots)
    old_pol_anim_prefixes = ("police_", "lineup_all_3", "pose_1_fat", "pose_2_fit", "pose_3_marathon")
    merged_anims = {}
    for aname, anim in cap["animations"].items():
        if aname.startswith(old_pol_anim_prefixes):
            continue
        clean_anim = copy.deepcopy(anim)
        if "bones" in clean_anim:
            clean_anim["bones"] = {k: v for k, v in clean_anim["bones"].items() if not k.startswith("pol_")}
        clean_slots = {k: v for k, v in clean_anim.get("slots", {}).items() if not k.startswith("pol_")}
        for psn in new_pol_slot_names:
            clean_slots[psn] = {"attachment": [{"time": 0.0, "name": None}]}
        clean_anim["slots"] = clean_slots
        merged_anims[aname] = clean_anim

    # 5. Add all new Policeman v02 animations (hiding all Kep slots)
    for aname, anim in pol["animations"].items():
        pa = copy.deepcopy(anim)
        pslots = pa.setdefault("slots", {})
        for ksn in kep_slot_names:
            pslots[ksn] = {"attachment": [{"time": 0.0, "name": None}]}
        merged_anims[aname] = pa

    cap["bones"] = merged_bones
    cap["slots"] = merged_slots
    cap["skins"][0]["attachments"] = merged_skin
    cap["animations"] = merged_anims
    CAP_JSON.write_text(json.dumps(cap, ensure_ascii=False, indent=2), encoding="utf-8")

    # 6. Merge atlas: keep only cap_all_poses.png page + append policeman_3stages_v02.png page
    shutil.copy2(POL_PNG, KEP_EXP / POL_PNG.name)
    raw_cap_atlas = CAP_ATLAS.read_text(encoding="utf-8")
    # Split pages by blank-line + .png header
    kept_lines = []
    for line in raw_cap_atlas.splitlines():
        s = line.strip()
        if s in ("policeman.png", "policeman_v21_hybrid.png", "policeman_3stages_v02.png"):
            break
        kept_lines.append(line)
    while kept_lines and kept_lines[-1].strip() == "":
        kept_lines.pop()

    pol_atlas_text = POL_ATLAS.read_text(encoding="utf-8").strip()
    merged_atlas = "\n".join(kept_lines) + "\n\n" + pol_atlas_text + "\n"
    CAP_ATLAS.write_text(merged_atlas, encoding="utf-8")

    # 7. Archive redundant standalone exports so Spine Viewer dropdown stays 100% clean
    old_kep_exp = KEP_DIR / "Дубликаты" / "old_spine_exports"
    old_kep_exp.mkdir(parents=True, exist_ok=True)
    for fname in ["cap_stand.json", "cap_stand.atlas", "cap_stand.png", "policeman.png", "policeman_v21_hybrid.png"]:
        p = KEP_EXP / fname
        if p.exists():
            shutil.move(str(p), str(old_kep_exp / fname))

    old_pol_exp = POL_DIR / "Дубликаты" / "old_spine_exports"
    old_pol_exp.mkdir(parents=True, exist_ok=True)
    for fname in ["policeman.json", "policeman.atlas", "policeman.png",
                  "policeman_v21_hybrid.json", "policeman_v21_hybrid.atlas", "policeman_v21_hybrid.png",
                  "policeman_3stages_v02.json", "policeman_3stages_v02.atlas", "policeman_3stages_v02.png"]:
        p = POL_EXP / fname
        if p.exists():
            shutil.move(str(p), str(old_pol_exp / fname))

    print(f"OK Merged into {CAP_JSON.name}: bones={len(merged_bones)}, slots={len(merged_slots)}, anims={len(merged_anims)}")
    print("   Police anims:", [k for k in merged_anims if k.startswith(old_pol_anim_prefixes)])


if __name__ == "__main__":
    main()
