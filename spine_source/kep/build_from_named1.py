"""Сборка Spine 3.8 проекта (cap_all_poses.json + .atlas + .png) 1-в-1 из Cap_Parts_Named1.psd.
Использует исходные несморфленные спрайты из Кеп/parts/named/ там, где слой совпадает
с оригиналом (с учётом поворота/масштаба кости), и добавляет новые детали (neck и т.д.).
"""
import hashlib
import json
import math
import os
import re
import numpy as np
import psd_tools
from PIL import Image

KEP_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_PSD = os.path.join(KEP_DIR, "Cap_Parts_Named1.psd")
NAMED_DIR = os.path.join(KEP_DIR, "parts", "named")
OUT_DIR = os.path.join(KEP_DIR, "spine_export")
os.makedirs(OUT_DIR, exist_ok=True)

ZONES = {
    "crouch":      (200, 450, 1500, 1450),
    "stand":       (1600, 200, 2300, 1350),
    "run":         (2150, 450, 3050, 1380),
    "run_legs_p2": (2150, 1280, 3050, 1650),
    "damage":      (3200, 550, 3950, 1300),
    "run_fast":    (3950, 500, 4800, 1300),
    "run_police":  (4950, 500, 5650, 1300),
    "seeds_1":     (6050, 400, 6900, 1480),
    "seeds_2":     (6750, 300, 7550, 1400),
    "seeds_3":     (7380, 350, 8150, 1450),
    "muscle":      (8100, 250, 8950, 1450),
    "bag_1":       (6000, 1400, 6850, 2500),
    "bag_2":       (6850, 1400, 7550, 2500),
    "bag_3":       (7550, 1400, 8250, 2500),
    "jump":        (350, 1700, 1280, 2750),
    "djump_p1_a":  (1200, 1650, 1780, 2750),
    "djump_p1_b":  (1650, 1700, 2250, 2600),
    "djump_p2_a":  (2100, 1600, 2850, 2700),
    "djump_p2_b":  (2820, 1600, 3260, 2750),
    "djump_p2_c":  (3250, 1700, 4250, 2600),
    "glide":       (5150, 1850, 6100, 2750),
}

SKIP_NAMES = {"Слой 163 копия 6", "ref_stand_siga"}


def slug(s):
    tr = {
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
        "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
        "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
        "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
        "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    }
    res = []
    for ch in s.lower():
        if ch in tr:
            res.append(tr[ch])
        elif ch.isalnum() or ch in "_-":
            res.append(ch)
        else:
            res.append("_")
    return re.sub(r"_+", "_", "".join(res)).strip("_") or "layer"


def crop_rgba(im):
    im = im.convert("RGBA")
    arr = np.array(im)
    ys, xs = np.where(arr[:, :, 3] > 8)
    if len(xs) == 0:
        return None, (0, 0)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
    return im.crop((x0, y0, x1, y1)), (x0, y0)


def fit_base_transform(layer_im, base_im):
    """Проверяет, можно ли получить layer_im из base_im простым поворотом (angle) и масштабом (sx, sy).
    Проверяет И альфа-силуэт (IoU), И RGB-совпадение, чтобы никогда не переворачивать деталь.
    """
    la = np.array(layer_im)
    lm = la[:, :, 3] > 24
    lw, lh = layer_im.size
    bw, bh = base_im.size

    # Быстрая проверка прямого совпадения без поворота
    if abs(lw - bw) <= 4 and abs(lh - bh) <= 4:
        b_res = np.array(base_im.resize((lw, lh), Image.BILINEAR))
        bm = b_res[:, :, 3] > 24
        inter_m = lm & bm
        inter = np.count_nonzero(inter_m)
        union = np.count_nonzero(lm | bm)
        iou = inter / union if union else 0.0
        if iou >= 0.90 and inter > 0:
            rgb_diff = float(np.abs(la[inter_m, :3].astype(np.float32) - b_res[inter_m, :3].astype(np.float32)).mean())
            if rgb_diff < 22.0:
                return iou, 0.0, lw / bw, lh / bh

    # Перебор углов поворота (без слепого flip_x, с проверкой RGB)
    scale = min(1.0, 128.0 / max(lw, lh, bw, bh))
    tlw, tlh = max(8, int(lw * scale)), max(8, int(lh * scale))
    tbw, tbh = max(8, int(bw * scale)), max(8, int(bh * scale))
    la_s = np.array(layer_im.resize((tlw, tlh), Image.BILINEAR))
    lm_s = la_s[:, :, 3] > 24
    b_small = base_im.resize((tbw, tbh), Image.BILINEAR)

    best = (0.0, 0.0, 1.0, 1.0)
    for flip_x in (1.0, -1.0):
        src = b_small if flip_x > 0 else b_small.transpose(Image.FLIP_LEFT_RIGHT)
        for ang in range(-180, 180, 5):
            rot = src.rotate(ang, resample=Image.BILINEAR, expand=True)
            rw, rh = rot.size
            sx = tlw / rw
            sy = tlh / rh
            if max(sx / sy, sy / sx) > 1.20:
                continue
            cand = np.array(rot.resize((tlw, tlh), Image.BILINEAR))
            cm = cand[:, :, 3] > 24
            inter_m = lm_s & cm
            inter = np.count_nonzero(inter_m)
            union = np.count_nonzero(lm_s | cm)
            iou = inter / union if union else 0.0
            if iou >= 0.90 and iou > best[0] and inter > 0:
                rgb_diff = float(np.abs(la_s[inter_m, :3].astype(np.float32) - cand[inter_m, :3].astype(np.float32)).mean())
                if rgb_diff < 24.0:
                    real_s = math.sqrt((lw * lh) / max(1, rot.size[0] / scale * rot.size[1] / scale))
                    best = (iou, float(ang), flip_x * real_s, real_s)
    return best


def pack_atlas(sprite_dict, atlas_name="cap_all_poses"):
    pad = 4
    max_w = 2048
    items = sorted(sprite_dict.items(), key=lambda kv: -kv[1].height)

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
        atlas_im.paste(sprite_dict[name], (px, py))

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
    return (atlas_w, atlas_h)


def main():
    # Загружаем исходные несморфленные ресурсы из parts/named/
    base_sprites = {}
    for fn in os.listdir(NAMED_DIR):
        if fn.lower().endswith(".png"):
            base_sprites[os.path.splitext(fn)[0]] = Image.open(os.path.join(NAMED_DIR, fn)).convert("RGBA")

    psd = psd_tools.PSDImage.open(SRC_PSD)
    pose_layers = {k: [] for k in ZONES}

    for idx, l in enumerate(psd):
        if not l.visible or l.name in SKIP_NAMES:
            continue
        x1, y1, x2, y2 = l.bbox
        if x2 <= x1 or y2 <= y1:
            continue
        cx, cy = (x1 + x2) * 0.5, (y1 + y2) * 0.5
        if cy > 2680:
            continue
        if 2880 <= x1 <= 3260 and 640 <= y1 <= 1070:
            continue
        if 3880 <= x1 <= 4210 and 220 <= y1 <= 680:
            continue

        for zname, (zx1, zy1, zx2, zy2) in ZONES.items():
            if zx1 <= cx <= zx2 and zy1 <= cy <= zy2:
                im, (dx, dy) = crop_rgba(l.composite())
                if im is not None:
                    pose_layers[zname].append({
                        "psd_idx": idx,
                        "name": l.name,
                        "im": im,
                        "x1": l.left + dx,
                        "y1": l.top + dy,
                        "x2": l.left + dx + im.width,
                        "y2": l.top + dy + im.height,
                    })
                break

    # Достраиваем общие части для беговых состояний (как подтвердил пользователь):
    # 1. run_phase2 = верх от run + ноги от run_legs_p2 (выравниваем по ВЕРХУ таза y1, чтобы ноги не уезжали в спину!)
    run_legs = [it for it in pose_layers["run"] if "leg_" in it["name"]]
    run_upper = [it for it in pose_layers["run"] if "leg_" not in it["name"]]
    if run_legs and pose_layers["run_legs_p2"]:
        run_leg_cx = sum((it["x1"] + it["x2"]) * 0.5 for it in run_legs) / len(run_legs)
        run_leg_y1 = min(it["y1"] for it in run_legs)
        p2_cx = sum((it["x1"] + it["x2"]) * 0.5 for it in pose_layers["run_legs_p2"]) / len(pose_layers["run_legs_p2"])
        p2_y1 = min(it["y1"] for it in pose_layers["run_legs_p2"])
        dx_p2 = run_leg_cx - p2_cx
        dy_p2 = (run_leg_y1 - p2_y1) - 16  # поднимаем ноги вплотную под футболку без щели
        p2_shifted = []
        for it in pose_layers["run_legs_p2"]:
            c = dict(it)
            c["x1"] += dx_p2; c["x2"] += dx_p2
            c["y1"] += dy_p2; c["y2"] += dy_p2
            p2_shifted.append(c)
        pose_layers["run_phase2"] = p2_shifted + [dict(it) for it in run_upper]

    # 2. run_fast: добавляем ноги из run (выравниваем по торсу)
    run_head = next((it for it in pose_layers["run"] if it["name"] == "head_blank"), None)
    run_torso = next((it for it in pose_layers["run"] if "torso_jacket" in it["name"]), None)
    rf_t = next((it for it in pose_layers["run_fast"] if "torso_jacket" in it["name"]), None)
    if run_torso and rf_t and run_legs:
        dx = (rf_t["x1"] + rf_t["x2"]) * 0.5 - (run_torso["x1"] + run_torso["x2"]) * 0.5
        dy = rf_t["y2"] - run_torso["y2"]
        shifted_legs = []
        for it in run_legs:
            c = dict(it)
            c["x1"] += dx; c["x2"] += dx
            c["y1"] += dy; c["y2"] += dy
            c["psd_idx"] = -100 + it["psd_idx"]
            shifted_legs.append(c)
        pose_layers["run_fast"] = shifted_legs + pose_layers["run_fast"]

    # 2b. damage: ставим ровно как в run и run_police (ноги + торс от run, голова + лицо от damage)
    dmg_head = next((it for it in pose_layers["damage"] if it["name"] == "head_blank"), None)
    dmg_face = next((it for it in pose_layers["damage"] if it["name"] == "face_whistle_angry"), None)
    if run_head and dmg_head:
        dx = (dmg_head["x1"] + dmg_head["x2"]) * 0.5 - (run_head["x1"] + run_head["x2"]) * 0.5
        dy = (dmg_head["y1"] + dmg_head["y2"]) * 0.5 - (run_head["y1"] + run_head["y2"]) * 0.5
        body_from_run = []
        for it in pose_layers["run"]:
            if it["name"] in ("head_blank", "face_skeptic", "hat_cap"):
                continue
            c = dict(it)
            c["x1"] += dx; c["x2"] += dx
            c["y1"] += dy; c["y2"] += dy
            c["psd_idx"] = -100 + it["psd_idx"]
            body_from_run.append(c)
        dmg_head["psd_idx"] = 200
        new_dmg = body_from_run + [dmg_head]
        if dmg_face:
            dmg_face["psd_idx"] = 201
            new_dmg.append(dmg_face)
        pose_layers["damage"] = new_dmg

    # 3. Если в позе есть head_blank, но нет слоя лица (djump_p1_a, djump_p2_b),
    # подставляем соответствующее лицо из parts/named поверх head_blank.
    AUTO_FACE = {
        "djump_p1_a": ("face_skeptic", 95, 114, 0.0),
        "djump_p2_b": ("head_full_wow", 48, 100, 0.0),
    }
    for pname, (fname, fdx, fdy, fang) in AUTO_FACE.items():
        if fname in base_sprites:
            hb = next((it for it in pose_layers[pname] if it["name"] == "head_blank"), None)
            if hb:
                fim = base_sprites[fname]
                pose_layers[pname].append({
                    "psd_idx": hb["psd_idx"] + 1,
                    "name": fname,
                    "im": fim,
                    "x1": hb["x1"] + fdx,
                    "y1": hb["y1"] + fdy,
                    "x2": hb["x1"] + fdx + fim.width,
                    "y2": hb["y1"] + fdy + fim.height,
                    "force_rot": fang,
                })

    # 3b. djump_p2_c: копируем точную пару head_blank + head_full_wow из glide и поворачиваем вместе на +11°
    g_hb = next((it for it in pose_layers["glide"] if it["name"] == "head_blank"), None)
    g_fc = next((it for it in pose_layers["glide"] if it["name"] == "head_full_wow"), None)
    p2c_hb = next((it for it in pose_layers["djump_p2_c"] if it["name"] == "head_blank"), None)
    if g_hb and g_fc and p2c_hb:
        # Точный сдвиг центра лица относительно центра головы в glide
        g_hcx, g_hcy = (g_hb["x1"] + g_hb["x2"]) * 0.5, (g_hb["y1"] + g_hb["y2"]) * 0.5
        g_fcx, g_fcy = (g_fc["x1"] + g_fc["x2"]) * 0.5, (g_fc["y1"] + g_fc["y2"]) * 0.5
        rel_x, rel_y = g_fcx - g_hcx, g_fcy - g_hcy  # Y вниз в PSD!
        # Поворот на +11° против часовой (в PSD Y вниз -> угол -11° в экранных координатах)
        ang_deg = 11.0
        rad = math.radians(-ang_deg)
        r_rel_x = rel_x * math.cos(rad) - rel_y * math.sin(rad)
        r_rel_y = rel_x * math.sin(rad) + rel_y * math.cos(rad)

        p_hcx, p_hcy = (p2c_hb["x1"] + p2c_hb["x2"]) * 0.5, (p2c_hb["y1"] + p2c_hb["y2"]) * 0.5
        # Заменяем деформированную head_blank на чистую head_blank из glide с поворотом +11°
        p2c_hb["im"] = g_hb["im"]
        p2c_hb["x1"] = p_hcx - g_hb["im"].width * 0.5
        p2c_hb["y1"] = p_hcy - g_hb["im"].height * 0.5
        p2c_hb["x2"] = p_hcx + g_hb["im"].width * 0.5
        p2c_hb["y2"] = p_hcy + g_hb["im"].height * 0.5
        p2c_hb["force_rot"] = ang_deg

        fc_cx, fc_cy = p_hcx + r_rel_x, p_hcy + r_rel_y
        pose_layers["djump_p2_c"].append({
            "psd_idx": p2c_hb["psd_idx"] + 1,
            "name": "head_full_wow",
            "im": g_fc["im"],
            "x1": fc_cx - g_fc["im"].width * 0.5,
            "y1": fc_cy - g_fc["im"].height * 0.5,
            "x2": fc_cx + g_fc["im"].width * 0.5,
            "y2": fc_cy + g_fc["im"].height * 0.5,
            "force_rot": ang_deg,
        })

    # 4. Точечные правки сортировки и недостающих слоёв по ревью пользователя:
    # 4a. damage: голова и лицо выше торса
    for it in pose_layers["damage"]:
        if it["name"] == "head_blank":
            it["psd_idx"] = 200
        elif it["name"] == "face_whistle_angry":
            it["psd_idx"] = 201

    # 4b. run_fast: футболка и дальняя рука ниже по сортировке, чем дальняя нога (-79)
    rf_torso = next((it for it in pose_layers["run_fast"] if it["name"] == "torso_jacket_run"), None)
    for it in pose_layers["run_fast"]:
        if it["name"] == "jacket_sleeve_bent":
            it["psd_idx"] = -200
        elif it["name"] == "arm_run_back":
            it["psd_idx"] = -190
    if rf_torso and "shirt_wide" in base_sprites:
        sh = base_sprites["shirt_wide"]
        sh_im = sh.resize((int(sh.width * 0.65), int(sh.height * 0.65)), Image.BICUBIC)
        sx1 = rf_torso["x1"] + 185
        sy1 = rf_torso["y1"] + 78
        pose_layers["run_fast"].append({
            "psd_idx": -180,  # ниже дальней ноги (-79)
            "name": "shirt_wide_run_fast",
            "im": sh_im,
            "x1": sx1, "y1": sy1, "x2": sx1 + sh_im.width, "y2": sy1 + sh_im.height,
        })

    # 4c. djump_p1_a: ноги берём как в jump (вместо legs_jump) + правильная сортировка торса и головы
    jump_legs = [it for it in pose_layers["jump"] if it["name"] in ("leg_run_bent_1", "leg_jump_bent_l")]
    jump_torso = next((it for it in pose_layers["jump"] if it["name"] == "torso_jacket_open копия 3"), None)
    p1a_torso = next((it for it in pose_layers["djump_p1_a"] if it["name"] == "torso_jacket_open копия 2"), None)
    pose_layers["djump_p1_a"] = [it for it in pose_layers["djump_p1_a"] if it["name"] != "legs_jump"]
    if jump_legs and jump_torso and p1a_torso:
        dx = p1a_torso["x1"] - jump_torso["x1"]
        dy = p1a_torso["y1"] - jump_torso["y1"]
        for jl in jump_legs:
            c = dict(jl)
            c["x1"] += dx; c["x2"] += dx
            c["y1"] += dy; c["y2"] += dy
            c["psd_idx"] = 20 if jl["name"] == "leg_run_bent_1" else 90
            pose_layers["djump_p1_a"].append(c)
    p1a_order = {
        "jacket_sleeve_bent": 10,
        "leg_run_bent_1": 20,
        "torso_jacket_open копия 2": 40,
        "torso_jacket_run": 60,
        "leg_jump_bent_l": 90,
        "Слой 5": 110,
        "head_blank": 200,
        "face_skeptic": 201,
    }
    for it in pose_layers["djump_p1_a"]:
        if it["name"] in p1a_order:
            it["psd_idx"] = p1a_order[it["name"]]

    # 4d. djump_p1_b: дальняя нога вниз, голова наверх, глаза face_look_back (нахмуренные) + рот face_smirk
    p1b_hb = next((it for it in pose_layers["djump_p1_b"] if it["name"] == "head_blank"), None)
    if p1b_hb and "face_look_back" in base_sprites:
        pose_layers["djump_p1_b"] = [it for it in pose_layers["djump_p1_b"] if it["name"] != "head_full_smile"]
        flb = base_sprites["face_look_back"]
        fx1 = p1b_hb["x1"] + 90
        fy1 = p1b_hb["y1"] + 105
        pose_layers["djump_p1_b"].append({
            "psd_idx": 201,
            "name": "face_look_back",
            "im": flb,
            "x1": fx1, "y1": fy1, "x2": fx1 + flb.width, "y2": fy1 + flb.height,
        })
    p1b_order = {
        "leg_jump_bent_r": 10,
        "torso_jacket_open копия": 30,
        "torso_jacket_openf копия": 40,
        "leg_jump_bent_l": 60,
        "arm_crouch_fist": 80,
        "head_blank": 200,
        "face_look_back": 201,
        "face_smirk": 202,
    }
    for it in pose_layers["djump_p1_b"]:
        if it["name"] in p1b_order:
            it["psd_idx"] = p1b_order[it["name"]]

    # 4e. seeds_2: добавляем облако летящих семечек seeds_cloud поверх кулька arm_seeds_eat
    s2_arm = next((it for it in pose_layers["seeds_2"] if it["name"] == "arm_seeds_eat"), None)
    if s2_arm and "seeds_cloud" in base_sprites:
        sc_im = base_sprites["seeds_cloud"]
        sx1 = s2_arm["x2"] - 171
        sy1 = s2_arm["y1"] - 211
        pose_layers["seeds_2"].append({
            "psd_idx": 210,
            "name": "seeds_cloud",
            "im": sc_im,
            "x1": sx1, "y1": sy1, "x2": sx1 + sc_im.width, "y2": sy1 + sc_im.height,
        })

    # 4f. glide: ноги чуть левее и выше, шар за спиной (jacket_glide_dome) выше и правее
    for it in pose_layers["glide"]:
        if it["name"] in ("leg_run_front", "leg_run_stride"):
            it["x1"] -= 28; it["x2"] -= 28
            it["y1"] -= 22; it["y2"] -= 22
        elif it["name"] == "jacket_glide_dome":
            it["x1"] += 24; it["x2"] += 24
            it["y1"] -= 26; it["y2"] -= 26

    # 3. run_police: добавляем ноги и торс от run (выравниваем по голове)
    p_head = next((it for it in pose_layers["run_police"] if it["name"] == "head_blank"), None)
    if run_head and p_head:
        dx = (p_head["x1"] + p_head["x2"]) * 0.5 - (run_head["x1"] + run_head["x2"]) * 0.5
        dy = (p_head["y1"] + p_head["y2"]) * 0.5 - (run_head["y1"] + run_head["y2"]) * 0.5
        body_from_run = []
        for it in pose_layers["run"]:
            if it["name"] in ("head_blank", "face_skeptic", "hat_cap"):
                continue
            c = dict(it)
            c["x1"] += dx; c["x2"] += dx
            c["y1"] += dy; c["y2"] += dy
            c["psd_idx"] = -100 + it["psd_idx"]
            body_from_run.append(c)
        pose_layers["run_police"] = body_from_run + pose_layers["run_police"]

    # Убираем служебную run_legs_p2 из финального списка поз
    pose_layers.pop("run_legs_p2", None)

    # Маппим каждый слой каждой позы на спрайт атласа + (tx, ty, rot, sx, sy)
    atlas_sprites = {}
    extra_hash_map = {}

    def register_extra(name_hint, im):
        h = hashlib.md5(im.tobytes()).hexdigest()[:10]
        if h in extra_hash_map:
            return extra_hash_map[h]
        base = slug(name_hint)
        cand = base
        n = 2
        while cand in atlas_sprites or cand in base_sprites:
            cand = f"{base}_{n}"
            n += 1
        atlas_sprites[cand] = im
        extra_hash_map[h] = cand
        return cand

    # Определяем максимальное число слоёв в одной позе
    max_slots = max(len(v) for v in pose_layers.values())
    slot_names = [f"layer_{i:02d}" for i in range(max_slots)]
    bones = [{"name": "root"}] + [{"name": f"b_{i:02d}", "parent": "root"} for i in range(max_slots)]
    slots = [{"name": s, "bone": f"b_{i:02d}"} for i, s in enumerate(slot_names)]
    skin_attachments = {s: {} for s in slot_names}

    animations = {}
    reused_count = 0
    unique_count = 0

    for pose_name, items in pose_layers.items():
        # Сортируем строго по порядку в PSD (снизу вверх = drawOrder!)
        items = sorted(items, key=lambda it: it["psd_idx"])

        # Опорная точка позы (центр по X, низ по Y -> Spine (0, 0))
        min_x = min(it["x1"] for it in items)
        max_x = max(it["x2"] for it in items)
        max_y = max(it["y2"] for it in items)
        pose_cx = (min_x + max_x) * 0.5
        pose_bottom = max_y

        slot_tl = {s: {"attachment": [{"time": 0, "name": None}]} for s in slot_names}
        bone_tl = {}

        for i, it in enumerate(items):
            sname = slot_names[i]
            bname = f"b_{i:02d}"
            raw_name = it["name"]

            # Ищем соответствующий базовый ресурс в parts/named/
            base_key = None
            for k in sorted(base_sprites.keys(), key=len, reverse=True):
                if raw_name == k or raw_name.startswith(k + " ") or raw_name.startswith(k + "f"):
                    base_key = k
                    break

            sprite_name = None
            ang, sx, sy = 0.0, 1.0, 1.0
            if base_key is not None:
                iou, f_ang, f_sx, f_sy = fit_base_transform(it["im"], base_sprites[base_key])
                if iou >= 0.85:
                    sprite_name = base_key
                    if sprite_name not in atlas_sprites:
                        atlas_sprites[sprite_name] = base_sprites[base_key]
                    ang, sx, sy = f_ang, f_sx, f_sy
                    reused_count += 1

            if sprite_name is None:
                sprite_name = register_extra(raw_name, it["im"])
                unique_count += 1
            if "force_rot" in it and abs(it["force_rot"]) > 0.01:
                ang = float(it["force_rot"])

            im_ref = atlas_sprites[sprite_name]
            skin_attachments[sname][sprite_name] = {
                "x": 0, "y": 0, "width": im_ref.width, "height": im_ref.height
            }

            cx = (it["x1"] + it["x2"]) * 0.5
            cy = (it["y1"] + it["y2"]) * 0.5
            tx = round(cx - pose_cx, 2)
            ty = round(pose_bottom - cy, 2)

            slot_tl[sname] = {"attachment": [{"time": 0, "name": sprite_name}]}
            bt = {
                "translate": [
                    {"time": 0, "x": tx, "y": ty},
                    {"time": 0.5, "x": tx, "y": ty},
                ]
            }
            if abs(ang) > 0.1:
                bt["rotate"] = [
                    {"time": 0, "angle": round(ang, 2)},
                    {"time": 0.5, "angle": round(ang, 2)},
                ]
            if abs(sx - 1.0) > 0.01 or abs(sy - 1.0) > 0.01:
                bt["scale"] = [
                    {"time": 0, "x": round(sx, 3), "y": round(sy, 3)},
                    {"time": 0.5, "x": round(sx, 3), "y": round(sy, 3)},
                ]
            bone_tl[bname] = bt

        animations[pose_name] = {
            "slots": slot_tl,
            "bones": bone_tl,
        }

    atlas_size = pack_atlas(atlas_sprites, "cap_all_poses")

    skel_json = {
        "skeleton": {
            "hash": "kep_all_poses_v2_named1",
            "spine": "3.8.75",
            "x": -350,
            "y": 0,
            "width": 700,
            "height": 1100,
            "images": "./parts/named/",
        },
        "bones": bones,
        "slots": slots,
        "skins": [{"name": "default", "attachments": skin_attachments}],
        "animations": animations,
    }
    json_path = os.path.join(OUT_DIR, "cap_all_poses.json")
    with open(json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(skel_json, f, ensure_ascii=False, indent=2)

    print(f"Built {len(animations)} poses | atlas sprites: {len(atlas_sprites)} ({atlas_size}) | reused base: {reused_count}, extra/morphed: {unique_count}")
    print("Wrote:", json_path)


if __name__ == "__main__":
    main()
