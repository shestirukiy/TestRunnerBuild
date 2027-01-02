"""Build anatomical Spine 3.8.75 skeleton + weighted geodesic meshes + all 13 playable animations
for Kep (Gopnik Runner) from the 21 verified key poses in cap_all_poses_flat_backup.json.

Architecture modeled after Boxy_Spine_Poses (H:/PLBX/Mascot/Anim/Boxy_Spine_Poses):
- One combined Spine 3.8.75 JSON with 21 independent pose rigs under `root`.
- Every pose rig has anatomical bone chains ONLY for limbs that actually move
  (e.g. NO arm bones when arms are in pockets in stand/run/damage/run_police/crouch).
- Weighted alpha-contour meshes with geodesic skinning on every bendable limb.
- Static key poses named `pose_<name>` (for Key Poses mode in viewer).
- Playable skeletal animations (`idle`, `run`, `run_fast`, `run_police`, `damage`,
  `crouch`, `jump`, `djump_p1`, `djump_p2`, `glide`, `seeds`, `bag`, `muscle`)
  with multi-rig transitions at maximum stretch / passing moments.
"""
import copy
import json
import math
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
KEP_DIR = os.path.dirname(SCRIPTS_DIR)
EXPORT_DIR = os.path.join(KEP_DIR, "spine_export")
BACKUP_JSON = os.path.join(KEP_DIR, "Дубликаты", "cap_all_poses_flat_backup.json")
ATLAS_PATH = os.path.join(EXPORT_DIR, "cap_all_poses.atlas")
ATLAS_PNG = os.path.join(EXPORT_DIR, "cap_all_poses.png")
OUT_JSON = os.path.join(EXPORT_DIR, "cap_all_poses.json")
OVERRIDES_JSON = os.path.join(SCRIPTS_DIR, "rig_overrides.json")
QA_BONES_PNG = os.path.join(KEP_DIR, "01_Генерации", "Черновики", "bone_placement_kep.png")

MESH_MARGIN = 3


# ---------------------------------------------------------------------------
# Geodesic & Alpha-Contour Mesh helpers (from Boxy spine_mesh.py)
# ---------------------------------------------------------------------------
def geodesic(mask, sources):
    """Geodesic distance inside alpha mask from each list of polylines (in px)."""
    h, w = mask.shape
    pts = np.argwhere(mask)
    if len(pts) == 0:
        return [np.full((h, w), np.inf) for _ in sources]
    idx = -np.ones((h, w), np.int64)
    idx[pts[:, 0], pts[:, 1]] = np.arange(len(pts))
    rows, cols, vals = [], [], []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        b = pts + (dy, dx)
        ok = (b[:, 0] < h) & (b[:, 1] >= 0) & (b[:, 1] < w)
        a, b = pts[ok], b[ok]
        ok = mask[b[:, 0], b[:, 1]]
        a, b = a[ok], b[ok]
        if len(a) == 0:
            continue
        rows.append(idx[a[:, 0], a[:, 1]])
        cols.append(idx[b[:, 0], b[:, 1]])
        vals.append(np.full(len(a), math.hypot(dy, dx)))
    g = coo_matrix(
        (np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
        shape=(len(pts), len(pts)),
    ).tocsr()

    _, (ny, nx) = distance_transform_edt(~mask, return_indices=True)
    out = []
    for polys in sources:
        src = set()
        for poly in polys:
            for a, b in zip(poly[:-1], poly[1:]):
                a, b = np.asarray(a, float), np.asarray(b, float)
                steps = max(2, int(np.hypot(*(b - a))) + 2)
                for t in np.linspace(0, 1, steps):
                    x, y = (a + t * (b - a)).round().astype(int)
                    x = min(w - 1, max(0, x))
                    y = min(h - 1, max(0, y))
                    yy, xx = int(ny[y, x]), int(nx[y, x])
                    if idx[yy, xx] >= 0:
                        src.add(int(idx[yy, xx]))
        if not src:
            out.append(np.full((h, w), np.inf))
            continue
        d = dijkstra(g, directed=False, indices=sorted(src), min_only=True)
        full = np.full((h, w), np.inf)
        full[pts[:, 0], pts[:, 1]] = d
        out.append(full)
    return out


def make_mesh(alpha, extra=()):
    """Alpha-contour Delaunay mesh: (points px, triangles, hull_count)."""
    h, w = alpha.shape
    m = (alpha > 8).astype(np.uint8)
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * MESH_MARGIN + 1,) * 2))
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cnts:
        return [(0.0, 0.0), (float(w), 0.0), (float(w), float(h)), (0.0, float(h))], [[0, 1, 2], [0, 2, 3]], 4
    # If multiple disconnected blobs, use convex hull or largest contour; merge if needed
    main_cnt = max(cnts, key=cv2.contourArea)
    eps = max(1.8, min(w, h) * 0.012)
    hull = cv2.approxPolyDP(main_cnt, eps, True)[:, 0, :].astype(np.float64)
    hull[:, 0] = np.clip(hull[:, 0], 0, w)
    hull[:, 1] = np.clip(hull[:, 1], 0, h)
    hull = [tuple(p) for i, p in enumerate(hull) if i == 0 or tuple(p) != tuple(hull[i - 1])]
    if len(hull) > 1 and hull[0] == hull[-1]:
        hull.pop()

    poly_mask = np.zeros((h, w), np.uint8)
    cv2.fillPoly(poly_mask, [np.round(np.array(hull)).astype(np.int32)], 1)
    dist = cv2.distanceTransform(poly_mask, cv2.DIST_L2, 5)
    step = float(np.clip(min(w, h) / 4.5, 42, 95))
    inner = [
        (float(x), float(y))
        for y in np.arange(step / 2, h, step)
        for x in np.arange(step / 2, w, step)
        if dist[int(y), int(x)] > step * 0.38
    ]
    for qx, qy in extra:
        if 0 <= qx < w and 0 <= qy < h and dist[int(qy), int(qx)] > 5 and all(math.hypot(qx - a, qy - b) > 14 for a, b in inner):
            inner.append((float(qx), float(qy)))

    poly = np.array(hull, np.float32)
    for _ in range(25):
        pts = hull + inner
        sub = cv2.Subdiv2D((-4, -4, w + 8, h + 8))
        index = {}
        for i, p in enumerate(pts):
            key = (round(p[0], 3), round(p[1], 3))
            if key in index:
                continue
            index[key] = i
            sub.insert((float(p[0]), float(p[1])))
        tris = []
        for t in sub.getTriangleList():
            ids = [index.get((round(float(t[k]), 3), round(float(t[k + 1]), 3))) for k in (0, 2, 4)]
            if None in ids or len(set(ids)) < 3:
                continue
            c = ((t[0] + t[2] + t[4]) / 3, (t[1] + t[3] + t[5]) / 3)
            if cv2.pointPolygonTest(poly, (float(c[0]), float(c[1])), False) > 0:
                tris.append(ids)
        edges = {tuple(sorted((a, b))) for a, b, c in tris for a, b in ((a, b), (b, c), (c, a))}
        missing = [i for i in range(len(hull)) if tuple(sorted((i, (i + 1) % len(hull)))) not in edges]
        if not missing:
            return pts, tris, len(hull)
        added = False
        for i in reversed(missing):
            a, b = hull[i], hull[(i + 1) % len(hull)]
            if math.hypot(a[0] - b[0], a[1] - b[1]) < 3.0 or len(hull) >= 240:
                continue
            hull.insert(i + 1, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
            added = True
        if not added:
            return pts, tris, len(hull)
        poly = np.array(hull, np.float32)
    return pts, tris, len(hull)


# ---------------------------------------------------------------------------
# Medial-axis anatomical limb tracer (finds hip/shoulder -> knee/elbow -> ankle/wrist -> tip)
# ---------------------------------------------------------------------------
def trace_limb_chain(mask, anchor_px, is_leg=True, target_px=None, style="sharp"):
    """Given binary mask (h, w) in local sprite pixels (y down) and anchor_px (x, y),
    trace the anatomical centerline from root joint to extremity:
    - style='sharp'  (clear joint): returns 3 points [root, bend, tip] -> 2 bones / 2 joints.
    - style='noodle' (rubber-hose): returns 4 evenly-spaced points [p0, p1, p2, p3] -> 3 bones / 3 joints.
    """
    h, w = mask.shape
    # Downsample for fast medial-axis Dijkstra (~120px max dim)
    ds = max(1.0, max(w, h) / 140.0)
    sw, sh = max(8, int(round(w / ds))), max(8, int(round(h / ds)))
    sm = (cv2.resize(mask.astype(np.uint8) * 255, (sw, sh), interpolation=cv2.INTER_AREA) > 64)
    # Keep largest connected component near anchor
    n_cc, labels = cv2.connectedComponents(sm.astype(np.uint8))
    if n_cc > 2:
        ax_s, ay_s = anchor_px[0] / ds, anchor_px[1] / ds
        best_cc, best_d = 1, 1e9
        for cc in range(1, n_cc):
            ys, xs = np.where(labels == cc)
            if len(xs) < 12:
                continue
            d = float(np.min((xs - ax_s) ** 2 + (ys - ay_s) ** 2))
            if d < best_d:
                best_d, best_cc = d, cc
        sm = (labels == best_cc)

    pts = np.argwhere(sm)
    if len(pts) < 6:
        ax, ay = anchor_px
        if style == "sharp":
            return [(ax, ay), (ax, ay + 28), (ax, ay + 55)]
        return [(ax, ay), (ax, ay + 18), (ax, ay + 36), (ax, ay + 55)]

    dt = cv2.distanceTransform(sm.astype(np.uint8), cv2.DIST_L2, 5)
    dt_max = max(1.0, float(dt.max()))

    # Find root pixel inside mask closest to anchor_px, biased slightly inward along dt
    ax_s, ay_s = anchor_px[0] / ds, anchor_px[1] / ds
    d_anchor = np.hypot(pts[:, 1] - ax_s, pts[:, 0] - ay_s)
    min_da = float(d_anchor.min())
    near_mask = d_anchor <= min_da + max(3.5, dt_max * 0.45)
    near_ids = np.where(near_mask)[0]
    root_i = int(near_ids[np.argmax(dt[pts[near_ids, 0], pts[near_ids, 1]])])

    # Build centerline-weighted graph
    idx = -np.ones((sh, sw), np.int64)
    idx[pts[:, 0], pts[:, 1]] = np.arange(len(pts))
    rows, cols, vals = [], [], []
    pen = 1.0 + 3.0 * (1.0 - dt / dt_max) ** 2
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        b = pts + (dy, dx)
        ok = (b[:, 0] < sh) & (b[:, 1] >= 0) & (b[:, 1] < sw)
        a, b = pts[ok], b[ok]
        ok = sm[b[:, 0], b[:, 1]]
        a, b = a[ok], b[ok]
        if len(a) == 0:
            continue
        ia = idx[a[:, 0], a[:, 1]]
        ib = idx[b[:, 0], b[:, 1]]
        w_edge = math.hypot(dy, dx) * 0.5 * (pen[a[:, 0], a[:, 1]] + pen[b[:, 0], b[:, 1]])
        rows.append(ia); cols.append(ib); vals.append(w_edge)
        rows.append(ib); cols.append(ia); vals.append(w_edge)

    g = coo_matrix(
        (np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
        shape=(len(pts), len(pts)),
    ).tocsr()

    dist_from_root, pred = dijkstra(g, directed=False, indices=root_i, return_predecessors=True)
    finite = np.isfinite(dist_from_root)
    if not np.any(finite):
        ax, ay = anchor_px
        if style == "sharp":
            return [(ax, ay), (ax, ay + 28), (ax, ay + 55)]
        return [(ax, ay), (ax, ay + 18), (ax, ay + 36), (ax, ay + 55)]

    if target_px is not None:
        tx_s, ty_s = target_px[0] / ds, target_px[1] / ds
        d_t = np.hypot(pts[:, 1] - tx_s, pts[:, 0] - ty_s)
        d_t[~finite] = 1e9
        tip_i = int(np.argmin(d_t))
    else:
        d_copy = dist_from_root.copy()
        d_copy[~finite] = -1.0
        tip_i = int(np.argmax(d_copy))

    path = []
    cur = tip_i
    while cur >= 0 and cur != root_i:
        path.append(cur)
        cur = int(pred[cur])
    path.append(root_i)
    path.reverse()

    coords = np.array([[pts[i, 1] * ds, pts[i, 0] * ds] for i in path], dtype=float)
    if len(coords) < 4:
        p0, p_end = coords[0], coords[-1]
        if style == "sharp":
            return [tuple(p0), tuple(p0 * 0.5 + p_end * 0.5), tuple(p_end)]
        return [tuple(p0), tuple(p0 * 0.67 + p_end * 0.33), tuple(p0 * 0.33 + p_end * 0.67), tuple(p_end)]

    if len(coords) >= 7:
        k = np.ones(5) / 5.0
        cx_s = np.convolve(np.pad(coords[:, 0], 2, mode="edge"), k, mode="valid")
        cy_s = np.convolve(np.pad(coords[:, 1], 2, mode="edge"), k, mode="valid")
        coords = np.column_stack([cx_s, cy_s])

    seg = np.hypot(np.diff(coords[:, 0]), np.diff(coords[:, 1]))
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    total = float(arc[-1])
    if total < 10.0:
        p0, p_end = coords[0], coords[-1]
        if style == "sharp":
            return [tuple(p0), tuple(p0 * 0.5 + p_end * 0.5), tuple(p_end)]
        return [tuple(p0), tuple(p0 * 0.67 + p_end * 0.33), tuple(p0 * 0.33 + p_end * 0.67), tuple(p_end)]
    u = arc / total

    def sample(frac):
        i = int(np.searchsorted(u, frac))
        i = min(len(coords) - 1, max(0, i))
        return coords[i]

    p0 = sample(0.04)
    p_end = sample(0.95)

    if style == "noodle":
        # 3 evenly-spaced rubber-hose joints (макаронина) for fluid distributed curvature
        return [tuple(p0), tuple(sample(0.35)), tuple(sample(0.67)), tuple(p_end)]

    # style == "sharp": 2 joints — root + exact elbow/knee bend point + tip
    mid_ids = np.where((u >= 0.25) & (u <= 0.68))[0]
    line_v = p_end - p0
    line_len = max(1.0, float(np.linalg.norm(line_v)))
    if len(mid_ids) > 0:
        rel = coords[mid_ids] - p0
        perp = np.abs(rel[:, 0] * line_v[1] - rel[:, 1] * line_v[0]) / line_len
        if float(perp.max()) > total * 0.06:
            p1 = coords[mid_ids[int(np.argmax(perp))]]
        else:
            p1 = sample(0.48)
    else:
        p1 = sample(0.48)
    return [tuple(p0), tuple(p1), tuple(p_end)]


# ---------------------------------------------------------------------------
# Atlas loader
# ---------------------------------------------------------------------------
def load_atlas():
    atlas_im = Image.open(ATLAS_PNG).convert("RGBA")
    regions = {}
    with open(ATLAS_PATH, encoding="utf-8") as f:
        lines = [l.rstrip("\r\n") for l in f]
    cur = None
    for l in lines[5:]:
        if not l.startswith("  ") and l.strip():
            if l.strip().lower().endswith((".png", ".webp", ".jpg", ".jpeg")):
                break
            cur = l.strip()
            regions[cur] = {}
        elif cur and ":" in l:
            k, v = l.strip().split(":", 1)
            regions[cur][k.strip()] = v.strip()
    sprites = {}
    for name, r in regions.items():
        x, y = map(int, r["xy"].split(","))
        w, h = map(int, r["size"].split(","))
        sprites[name] = atlas_im.crop((x, y, x + w, y + h))
    return sprites, regions


def ensure_crotch_atlas_regions(sprites, regions):
    """Procedurally generate `leg_run_fast_2_clean` (seamless upper crotch fill)
    and `crotch_fold` (curved groin crease overlay) and pack them idempotently
    into the unused bottom-right area of `cap_all_poses.png` / `.atlas`."""
    if "leg_run_fast_2" not in sprites:
        return

    # One-time safety backup of atlas files into `Дубликаты`
    dup_dir = os.path.join(KEP_DIR, "Дубликаты")
    os.makedirs(dup_dir, exist_ok=True)
    for src_p, bak_name in [
        (ATLAS_PNG, "cap_all_poses_before_crotch.png"),
        (ATLAS_PATH, "cap_all_poses_before_crotch.atlas"),
    ]:
        bak_p = os.path.join(dup_dir, bak_name)
        if not os.path.exists(bak_p) and os.path.exists(src_p):
            import shutil
            shutil.copy2(src_p, bak_p)

    # 1. Build `leg_run_fast_2_clean`: keep 100% solid outline up to V-apex (x=416),
    #    then taper off above x=416..434 and softly feather alpha on x>=424 so the
    #    upper overlap melts invisibly into `leg_run_front` without breaking the V-apex outline.
    arr = np.array(sprites["leg_run_fast_2"].convert("RGBA")).copy()
    h, w = arr.shape[:2]
    x_fade0, x_fade1 = 416, 434
    for x in range(x_fade0, w):
        ys = np.where(arr[:, x, 3] > 20)[0]
        if len(ys) < 10:
            continue
        yb = ys[-1]
        fade = min(1.0, max(0.0, (x - x_fade0) / float(x_fade1 - x_fade0)))
        y_samp = max(ys[0] + 2, yb - 20)
        fill_rgb = arr[y_samp, x, :3].astype(float)
        if fill_rgb.mean() < 36.0:
            fill_rgb = np.array([46.0, 48.0, 56.0])
        for y in range(max(0, yb - 16), yb + 1):
            if arr[y, x, 3] < 10:
                continue
            r, g, b = arr[y, x, :3].astype(float)
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum < 44.0 and (b - r) < 5.0:
                new_rgb = arr[y, x, :3].astype(float) * (1.0 - fade) + fill_rgb * fade
                arr[y, x, :3] = np.clip(new_rgb, 0, 255).astype(np.uint8)
        if x >= 424:
            f_x = min(1.0, (x - 424) / 18.0)
            feather_depth = int(round(22 * f_x))
            if feather_depth > 0:
                for y in range(max(0, yb - feather_depth), yb + 1):
                    dist = yb - y
                    a_mult = max(0.0, min(1.0, dist / float(feather_depth)))
                    a_mult = a_mult * a_mult * (3.0 - 2.0 * a_mult)
                    arr[y, x, 3] = int(round(arr[y, x, 3] * a_mult))
    leg_clean = Image.fromarray(arr, "RGBA")

    # 2. Load `crotch_fold` directly from artist's `Бедра копия 2` (exported from Cap_Parts_Named1.psd)
    crotch_src = os.path.join(KEP_DIR, "parts", "named", "crotch_fold.png")
    crotch_im = Image.open(crotch_src).convert("RGBA")

    # 3. Build `leg_run_bent_1_clean`: smoothly trim the protruding upper-right hip dome
    #    on Phase 2 far leg using a C1-continuous tangent curve (no sharp kink at y=125!).
    leg_bent_clean = None
    if "leg_run_bent_1" in sprites:
        b_arr = np.array(sprites["leg_run_bent_1"].convert("RGBA")).copy()
        bh, bw = b_arr.shape[:2]
        # Below y=145, thigh right edge is x ≈ 348 - 0.80*(y - 145).
        # For y < 145, smoothly bend slope from -0.80 (at y=145) to +0.05 (at y=0) via quadratic curve
        # so the outline curves gently inward under the jacket with ZERO polygonal corner!
        for y in range(0, 146):
            u = (145.0 - y) / 145.0  # 0 at y=145 -> 1 at y=0
            # dx/du at u=0 is 0.80*145 = 116; curve smoothly bends so at u=1 x_lim ≈ 378 (not 404!)
            # Quadratic Bezier in (u, x): P0=(0, 348), P1=(0.45, 348 + 0.45*116=400.2 -> clamp to 378),
            # Actually exact Hermite: x(u) = 348 + 116*u*(1 - u)^2 ... simpler smooth curve:
            # x(u) = 348 + 44*sin(u * pi * 0.52) -> dx/du|_0 = 44*0.52*pi = 71.9 (slope 0.50), max at u=1 is 392.
            # Better: match slope 0.78 at y=145 and cap max x at 376!
            # x(u) = 348 + 28 * (1 - (1 - u)^2.4) -> dx/du|_0 = 28*2.4 = 67.2, smooth monotonic arc 348 -> 376!
            x_lim = 348.0 + 29.0 * (1.0 - (1.0 - u) ** 2.6)
            xs = np.where(b_arr[y, :, 3] > 20)[0]
            if len(xs) == 0:
                continue
            if xs[-1] > x_lim:
                xi = int(round(x_lim))
                b_arr[y, xi + 1:, 3] = 0
                for dx in range(0, 5):
                    xx = xi - dx
                    if 0 <= xx < bw and b_arr[y, xx, 3] > 20:
                        w_out = 1.0 if dx < 4 else 0.5
                        b_arr[y, xx, :3] = np.clip(
                            b_arr[y, xx, :3].astype(float) * (1.0 - w_out) + np.array([28.0, 22.0, 15.0]) * w_out,
                            0, 255
                        ).astype(np.uint8)
                if xi + 1 < bw:
                    b_arr[y, xi + 1, :3] = [28, 22, 15]
                    b_arr[y, xi + 1, 3] = 110
        leg_bent_clean = Image.fromarray(b_arr, "RGBA")

    # 4. Pack into free bottom-right area of `cap_all_poses.png` (y=4506) + glide row (y=4860)
    placements = [
        ("leg_run_fast_2_clean", leg_clean, 680, 4506),
        ("crotch_fold", crotch_im, 1170, 4506),
    ]
    if leg_bent_clean is not None:
        placements.append(("leg_run_bent_1_clean", leg_bent_clean, 1350, 4506))

    # Optional updated glide sprites exported from Cap_Parts_Named1.psd
    named_dir = os.path.join(KEP_DIR, "parts", "named")
    glide_v2_specs = [
        ("glide_dome_v2", 2, 4860),
        ("glide_shirt_v2", 510, 4860),
        ("glide_torso_v2", 730, 4860),
    ]
    need_h = 4854
    for gname, gx, gy in glide_v2_specs:
        gp = os.path.join(named_dir, f"{gname}.png")
        if os.path.isfile(gp):
            gim = Image.open(gp).convert("RGBA")
            placements.append((gname, gim, gx, gy))
            need_h = max(need_h, gy + gim.size[1] + 10)

    # Symmetric flipped far arm for `djump_p2_b` (derived directly from `arm_straight_down`)
    if "arm_straight_down" in sprites:
        far_arm_im = sprites["arm_straight_down"].convert("RGBA").transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        placements.append(("arm_straight_down_far", far_arm_im, 1070, 4860))
        need_h = max(need_h, 4860 + far_arm_im.size[1] + 10)

    # Single separated sunflower seed sprite for particle VFX (`parts/named/seed_single.png`)
    seed_single_p = os.path.join(named_dir, "seed_single.png")
    if os.path.isfile(seed_single_p):
        seed_im = Image.open(seed_single_p).convert("RGBA")
        placements.append(("seed_single", seed_im, 1280, 4860))
        need_h = max(need_h, 4860 + seed_im.size[1] + 10)

    # Watermelon bonus sprites (`face_scream_wink`, `watermelon_whole`, `wm_rind_1..3`, `arm_stand_nosiga`)
    # Packed cleanly into the unused right strip of row y=4860..5520 (x >= 1370)
    wm_extra_specs = [
        ("face_scream_wink", 1370, 4860),
        ("watermelon_whole", 1570, 4860),
        ("wm_rind_2", 1895, 4860),
        ("wm_rind_3", 1895, 4960),
        ("arm_stand_nosiga", 1370, 5185),
        ("wm_rind_1", 1615, 5185),
    ]
    for wname, wx, wy in wm_extra_specs:
        wp = os.path.join(named_dir, f"{wname}.png")
        if os.path.isfile(wp):
            wim = Image.open(wp).convert("RGBA")
            placements.append((wname, wim, wx, wy))
            need_h = max(need_h, wy + wim.size[1] + 10)

    # Car getaway victory collage sprites (`car_body`, `car_wheel`, `car_door_front`, `car_mirror_front`,
    # `car_shadow`, `fx_exhaust_1..2`) + anatomical V3+V2 base & 3 taunt parts packed at y >= 5540
    car_extra_specs = [
        ("car_body", 2, 5540),
        ("car_wheel", 1212, 5540),
        ("car_door_front", 1386, 5540),
        ("car_mirror_front", 1890, 5540),
        ("fx_exhaust_1", 1434, 5714),
        ("fx_exhaust_2", 1612, 5714),
        ("car_shadow", 2, 5974),
        # Anatomical V3+V2 base + 3 taunt heads, semi-transparent interior & door sill (row y=6056)
        ("car_kep_torso_v2", 2, 6056),
        ("car_kep_arm_r", 180, 6056),
        ("car_kep_head_troll", 360, 6056),
        ("car_kep_head_kiss", 502, 6056),
        ("car_kep_head_tongue", 644, 6056),
        ("car_kep_head_gun", 790, 6056),
        ("car_interior_bg", 934, 6056),
        ("car_door_sill", 1180, 6056),
        # Dark shaded mechanical underbody + 2-piece elbow-split left arms (row y=6244, generous padding)
        ("car_underbody", 2, 6244),
        ("car_kep_arm_l_hang_upper", 924, 6244),
        ("car_kep_arm_l_hang_fore", 1044, 6244),
        ("car_kep_arm_l_kiss_upper", 1216, 6244),
        ("car_kep_arm_l_kiss_fore", 1310, 6244),
        ("car_kep_arm_l_wave_upper", 1416, 6244),
        ("car_kep_arm_l_wave_fore", 1492, 6244),
        ("car_kep_arm_l_wave_hand", 1160, 6910),
        ("car_kep_arm_l_gun_upper", 1616, 6244),
        ("car_kep_arm_l_gun_fore", 1692, 6244),
    ]
    # 36 frame-by-frame round volumetric translucent 2D cartoon smoke sprites (Variants A/B/C x 12 @ 160x160)
    # Packed cleanly in 12 cols x 3 rows starting at y=6406 (max x=1988 <= 2048, max y=6908)
    for vi, vtag in enumerate(("a", "b", "c")):
        for si in range(12):
            car_extra_specs.append((f"fx_smoke_{vtag}_{si + 1:02d}", 2 + si * 166, 6406 + vi * 166))
    for cname, cx, cy in car_extra_specs:
        cp = os.path.join(named_dir, f"{cname}.png")
        if os.path.isfile(cp):
            cim = Image.open(cp).convert("RGBA")
            placements.append((cname, cim, cx, cy))
            need_h = max(need_h, cy + cim.size[1] + 10)

    # Modified Adidas trefoil logo (`parts/named/adidas_logo.png`, extracted from `Кеп эскиз4.psd`
    # smart object `Эллипс 1 копия 2`) + cleaned jacket sprites with old sharp trefoil removed.
    # Packed cleanly on a dedicated row at y=6910 (below smoke frames ending at y=6898).
    def _erase_old_logo(src_im, roi):
        arr = np.array(src_im.convert("RGBA")).copy()
        x0, y0, x1, y1 = roi
        sub = arr[y0:y1, x0:x1]
        # Bright pixels of the old trefoil inside tight ROI
        mask = (
            (sub[:, :, 3] > 30)
            & ((sub[:, :, 0].astype(int) + sub[:, :, 1].astype(int) + sub[:, :, 2].astype(int)) > 270)
        ).astype(np.uint8) * 255
        # Dilate by 2 px to cover antialiased bright fringe around the old logo
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.dilate(mask, kernel, iterations=1)
        if mask.any():
            bgr = cv2.cvtColor(sub[:, :, :3], cv2.COLOR_RGB2BGR)
            inpainted = cv2.inpaint(bgr, mask, 4, cv2.INPAINT_TELEA)
            sub_rgb = cv2.cvtColor(inpainted, cv2.COLOR_BGR2RGB)
            arr[y0:y1, x0:x1, :3] = sub_rgb
        return Image.fromarray(arr, "RGBA")

    logo_p = os.path.join(named_dir, "adidas_logo.png")
    if os.path.isfile(logo_p):
        logo_im = Image.open(logo_p).convert("RGBA")
        placements.append(("adidas_logo", logo_im, 2, 6910))
        need_h = max(need_h, 6910 + logo_im.size[1] + 10)

    old_logo_clean_specs = [
        ("torso_jacket_jump", "torso_jacket_jump_clean", (320, 134, 374, 172), 140, 6910),
        ("arm_jump_chest", "arm_jump_chest_clean", (143, 113, 190, 147), 574, 6910),
        ("car_kep_torso_v2", "car_kep_torso_v2_clean", (50, 78, 82, 105), 970, 6910),
    ]
    for src_name, dst_name, roi, px_pos, py_pos in old_logo_clean_specs:
        src_im = None
        if src_name in sprites:
            src_im = sprites[src_name]
        else:
            src_p = os.path.join(named_dir, f"{src_name}.png")
            if os.path.isfile(src_p):
                src_im = Image.open(src_p).convert("RGBA")
        if src_im is not None:
            clean_im = _erase_old_logo(src_im, roi)
            placements.append((dst_name, clean_im, px_pos, py_pos))
            need_h = max(need_h, py_pos + clean_im.size[1] + 10)

    atlas_im = Image.open(ATLAS_PNG).convert("RGBA")
    if atlas_im.size[1] < need_h:
        expanded = Image.new("RGBA", (atlas_im.size[0], need_h), (0, 0, 0, 0))
        expanded.paste(atlas_im, (0, 0))
        atlas_im = expanded
    # Clear reserved strips before pasting so no stale pixels remain across runs
    atlas_im.paste(Image.new("RGBA", (1120, 290), (0, 0, 0, 0)), (680, 4506))
    if atlas_im.size[1] >= 4860:
        atlas_im.paste(Image.new("RGBA", (atlas_im.size[0], atlas_im.size[1] - 4860), (0, 0, 0, 0)), (0, 4860))
    for name, im_part, px, py in placements:
        pw, ph = im_part.size
        atlas_im.paste(im_part, (px, py))
        sprites[name] = im_part
        regions[name] = {
            "rotate": "false",
            "xy": f"{px}, {py}",
            "size": f"{pw}, {ph}",
            "orig": f"{pw}, {ph}",
            "offset": "0, 0",
            "index": "-1",
        }
    atlas_im.save(ATLAS_PNG)

    # Update/append entries in page 1 (`cap_all_poses.png`) of `cap_all_poses.atlas`,
    # keeping any subsequent pages (e.g. `policeman.png`) strictly intact at the end.
    with open(ATLAS_PATH, encoding="utf-8") as f:
        atlas_lines = [l.rstrip("\r\n") for l in f]
    gen_names = {p[0] for p in placements}
    cleaned = []
    tail_pages = []
    in_tail = False
    skip = False
    for idx_l, line in enumerate(atlas_lines):
        if not in_tail and idx_l >= 5 and not line.startswith("  ") and line.strip().lower().endswith((".png", ".webp", ".jpg", ".jpeg")):
            in_tail = True
            while cleaned and cleaned[-1] == "":
                cleaned.pop()
            tail_pages.append("")
        if in_tail:
            tail_pages.append(line)
            continue
        if line.startswith("size:"):
            line = f"size: {atlas_im.size[0]},{atlas_im.size[1]}"
        if not line.startswith("  ") and line.strip():
            skip = line.strip() in gen_names
        if not skip:
            cleaned.append(line)
    for name, im_part, px, py in placements:
        pw, ph = im_part.size
        cleaned.extend([
            name,
            "  rotate: false",
            f"  xy: {px}, {py}",
            f"  size: {pw}, {ph}",
            f"  orig: {pw}, {ph}",
            "  offset: 0, 0",
            "  index: -1",
        ])
    cleaned.extend(tail_pages)
    with open(ATLAS_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(cleaned) + "\n")

    # Also mirror into `parts/named/` if present (for direct Spine editor import)
    named_dir = os.path.join(KEP_DIR, "parts", "named")
    if os.path.isdir(named_dir):
        for name, im_part, _, _ in placements:
            im_part.save(os.path.join(named_dir, f"{name}.png"))


# ---------------------------------------------------------------------------
# Role classification for every sprite in every pose
# ---------------------------------------------------------------------------
# Explicit per-pose mapping of sprite name -> role:
# Roles:
#   head      : attached to `<rig>_head` (region)
#   chest     : attached to `<rig>_chest` (region)
#   body      : attached to `<rig>_body` (region)
#   crouch_body: crouched merged body+legs weighted between body & chest
#   legs_pair : combined 2-leg sprite -> weighted mesh on leg_near + leg_far + body
#   legs_kick : combined kicking 2-leg sprite -> weighted mesh on leg_near + leg_far + body
#   leg_near  : separate near leg -> 3-bone FK chain + weighted mesh
#   leg_far   : separate far leg -> 3-bone FK chain + weighted mesh
#   arm_near  : separate moving near arm -> 3-bone FK chain + weighted mesh
#   arm_far   : separate moving far arm -> 3-bone FK chain + weighted mesh
#   arm_far_attach: accessory riding on arm_far_hand (e.g. bag_straight, hand_thumb)
#   prop_bag  : bag bone (child of arm_far_hand or chest)
#   prop_cloud: seeds_cloud bone (child of arm_far_hand)
#   dome      : parachute jacket dome (child of chest)
#   hood      : trailing hood tail (child of chest)
#
# NOTE: Notice that in `stand`, `run`, `run_phase2`, `damage`, `run_police`, `crouch`,
# arms in pockets / on knees are part of `torso_jacket_stand` / `sloy_11_kopiya_19` -> role `chest` / `crouch_body`
# -> ZERO arm bones created for them!

def classify_part(pose, att):
    # Pelvis / hips bridge (`Бедра` from Cap_Parts_Named1.psd)
    if att == "bedra":
        return "pelvis"

    # Dedicated chewing cheek layer in `seeds_3` (`eyes_squint` is the puffed cheek + chewing mouth)
    if pose == "seeds_3" and att == "eyes_squint":
        return "cheek"

    # Head & face & hat
    if any(att.startswith(p) for p in ("head_", "face_", "eyes_", "hat_cap")):
        return "head"

    # Special crouch merged body
    if pose == "crouch" and att == "sloy_11_kopiya_19":
        return "crouch_body"

    # Combined 2-leg sprites
    if att in ("legs_stand_alt", "legs_wide_stand_2", "legs_stand_straight"):
        return "legs_pair"
    if att == "legs_djump_kick":
        return "legs_kick"

    # Separate legs per pose
    if att.startswith("leg_"):
        # Determine near vs far leg per pose
        if pose in ("run", "damage", "run_fast", "run_police"):
            # leg_run_fast_2 is back/left (near?), leg_run_front is forward/right
            return "leg_far" if att == "leg_run_front" else "leg_near"
        if pose == "run_phase2":
            # leg_run_bent_1 is back/left, leg_run_stride is forward/right
            return "leg_near" if att == "leg_run_stride" else "leg_far"
        if pose == "glide":
            return "leg_far" if att == "leg_run_front" else "leg_near"
        if pose in ("jump", "djump_p1_a"):
            return "leg_far" if att.startswith("leg_run_bent_1") else "leg_near"
        if pose == "djump_p1_b":
            return "leg_far" if att == "leg_jump_bent_r" else "leg_near"
        if pose == "djump_p2_a":
            return "leg_far" if att.startswith("leg_run_bent_1") else "leg_near"
        if pose == "djump_p2_b":
            return "chest"  # leg_vertical_front is actually front flap/vertical stripe at y=394..782

    # Props / secondary cloth
    if att == "jacket_glide_dome":
        return "dome"
    if att == "jacket_hood_tail":
        return "hood"
    if att == "seeds_cloud":
        return "prop_cloud"
    if att == "bag_straight":
        return "prop_bag"
    if att == "hand_thumb":
        return "arm_far_hand"

    # Moving arms ONLY (NO pocket arms!)
    if pose == "stand":
        if att == "arm_stand_siga":
            return "arm_far"
        return "chest"

    if pose in ("run", "damage", "run_police", "run_phase2"):
        # Both arms are in pockets -> NO arm bones!
        return "chest"

    if pose == "run_fast":
        if att == "arm_run_bent":
            return "arm_near"
        if att == "jacket_sleeve_bent":
            return "arm_far"
        if att == "arm_run_back":
            return "chest"
        return "chest"

    if pose in ("seeds_1", "seeds_2", "seeds_3"):
        if att in ("arm_c_curve_fist_2", "arm_run_bent_2", "arm_run_bent_3"):
            return "arm_near"
        if att in ("arm_seeds_hold_full", "arm_seeds_eat_2", "arm_bent_fist"):
            return "arm_far"
        return "chest"

    if pose == "muscle":
        if att == "arm_muscle_right":
            return "arm_near"
        if att == "arm_muscle_left":
            return "arm_far"
        return "chest"

    if pose == "bag_1":
        if att == "arm_c_curve_fist_2":
            return "arm_near"
        if att == "arm_bag_hold":
            return "arm_far"
        return "chest"

    if pose == "bag_2":
        if att == "torso_jacket_flap_2":
            return "arm_near"
        if att == "arm_bag_tuck":
            return "arm_far"
        return "chest"

    if pose == "bag_3":
        if att == "arm_run_bent_4":
            return "arm_near"
        if att == "arm_bag_tuck_2":
            return "arm_far"
        return "chest"

    if pose == "jump":
        if att == "torso_jacket_jump":
            return "arm_near"
        if att == "arm_straight_fist":
            return "arm_far"
        return "chest"

    if pose == "djump_p1_a":
        if att == "sloy_5":
            return "arm_near"
        if att == "jacket_sleeve_bent_2":
            return "arm_far"
        return "chest"

    if pose == "djump_p1_b":
        if att == "arm_crouch_fist_2":
            return "arm_near"
        return "chest"

    if pose == "djump_p2_a":
        if att == "arm_run_bent_5":
            return "arm_near"
        if att == "jacket_sleeve_bent_3":
            return "arm_far"
        return "chest"

    if pose == "djump_p2_b":
        if att == "arm_straight_down":
            return "arm_near"
        return "chest"

    if pose == "djump_p2_c":
        if att == "arm_jump_chest":
            return "arm_near"
        return "chest"

    if pose == "glide":
        if att == "arm_crouch_fist_3":
            return "arm_near"
        if att == "arm_straight_fist_2":
            return "arm_far"
        return "chest"

    return "chest"


# ---------------------------------------------------------------------------
# Coordinate helpers
# ---------------------------------------------------------------------------
def mat(x, y, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, -s, x], [s, c, y], [0.0, 0.0, 1.0]])


def mat_rad(x, y, rad):
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[c, -s, x], [s, c, y], [0.0, 0.0, 1.0]])


def local_px_to_spine(layer, qx, qy):
    """Convert sprite local pixel (qx right, qy down) to pose Spine coords (x right, y up)."""
    w, h = layer["im"].size
    sx, sy = layer["sx"], layer["sy"]
    rot = math.radians(layer["rot"])
    # Offset from sprite center in Spine (y up)
    dx = (qx - w * 0.5) * sx
    dy = (h * 0.5 - qy) * sy
    rx = dx * math.cos(rot) - dy * math.sin(rot)
    ry = dx * math.sin(rot) + dy * math.cos(rot)
    return np.array([layer["tx"] + rx, layer["ty"] + ry], dtype=float)


def spine_to_local_px(layer, sx_pt, sy_pt):
    """Convert pose Spine coords (x right, y up) to sprite local pixel (qx right, qy down)."""
    w, h = layer["im"].size
    sx, sy = layer["sx"], layer["sy"]
    rot = math.radians(-layer["rot"])
    rx = sx_pt - layer["tx"]
    ry = sy_pt - layer["ty"]
    dx = rx * math.cos(rot) - ry * math.sin(rot)
    dy = rx * math.sin(rot) + ry * math.cos(rot)
    qx = dx / sx + w * 0.5
    qy = h * 0.5 - dy / sy
    return (float(qx), float(qy))


def extract_poses_from_backup(sprites):
    """Load exact 21 pose layer layouts from cap_all_poses_flat_backup.json."""
    raw = json.load(open(BACKUP_JSON, encoding="utf-8"))
    poses = {}
    for pname, anim in raw["animations"].items():
        layers = []
        for s in raw["slots"]:
            sname, bname = s["name"], s["bone"]
            att = anim.get("slots", {}).get(sname, {}).get("attachment", [{}])[0].get("name")
            if not att:
                continue
            bt = anim["bones"].get(bname, {})
            tr = bt.get("translate", [{}])[0]
            rot = bt.get("rotate", [{}])[0].get("angle", 0.0)
            sc = bt.get("scale", [{}])[0]
            im = sprites[att]
            tx, ty = float(tr.get("x", 0.0)), float(tr.get("y", 0.0))
            sx, sy = float(sc.get("x", 1.0)), float(sc.get("y", 1.0))
            w, h = im.size
            sw, sh = w * abs(sx), h * abs(sy)
            layers.append({
                "att": att,
                "role": classify_part(pname, att),
                "im": im,
                "tx": tx, "ty": ty, "rot": float(rot), "sx": sx, "sy": sy,
                "x0": tx - sw * 0.5, "x1": tx + sw * 0.5,
                "y0": ty - sh * 0.5, "y1": ty + sh * 0.5,
            })
        if pname == "stand":
            # Левая часть куртки (arm_stand_siga) должна быть поверх футболки (shirt_stand_2)
            arm_idx = next((i for i, l in enumerate(layers) if l["att"] == "arm_stand_siga"), None)
            shirt_idx = next((i for i, l in enumerate(layers) if l["att"] == "shirt_stand_2"), None)
            if arm_idx is not None and shirt_idx is not None and arm_idx < shirt_idx:
                arm_layer = layers.pop(arm_idx)
                layers.insert(shirt_idx, arm_layer)
            # Чуть приподнимаем оба слоя куртки на одинаковую высоту (+22px),
            # чтобы левая и правая полы куртки были на одном уровне по линии верха ног;
            # слой с рукой (arm_stand_siga) также чуть сдвигаем вправо (+3px)
            for l in layers:
                if l["att"] == "torso_jacket_stand":
                    dy = 22.0
                    l["ty"] += dy
                    l["y0"] += dy
                    l["y1"] += dy
                elif l["att"] == "arm_stand_siga":
                    dx, dy = 3.0, 22.0
                    l["tx"] += dx
                    l["x0"] += dx
                    l["x1"] += dx
                    l["ty"] += dy
                    l["y0"] += dy
                    l["y1"] += dy
        if pname in ("djump_p1_a", "jump"):
            # Выравниваем ноги под туловищем/футболкой (в исходнике ноги были сдвинуты вправо,
            # оставляя пустоту под нижним краем белой футболки)
            leg_dx, leg_dy = -52.0, 26.0
            for l in layers:
                if l["role"] in ("leg_near", "leg_far"):
                    l["tx"] += leg_dx
                    l["x0"] += leg_dx
                    l["x1"] += leg_dx
                    l["ty"] += leg_dy
                    l["y0"] += leg_dy
                    l["y1"] += leg_dy
        if pname == "glide":
            # Apply updated PSD sprites (`Слой 10`, `shirt_wide`, `torso_jacket_vertical искаженная морфингом копия`)
            # at exact PSD coordinates relative to `head_blank` (no extra `shirt_run_fast_hem` layer!).
            glide_swaps = {
                "jacket_glide_dome": ("glide_dome_v2", -134.0, 516.5),
                "shirt_wide_4": ("glide_shirt_v2", -74.0, 351.0),
                "torso_jacket_vertical_iskazhennaya_morfingom_kopiya": ("glide_torso_v2", -163.0, 415.0),
            }
            for l in layers:
                if l["att"] in glide_swaps:
                    new_att, ntx, nty = glide_swaps[l["att"]]
                    if new_att in sprites:
                        nim = sprites[new_att]
                        nw, nh = nim.size
                        l["att"] = new_att
                        l["im"] = nim
                        l["tx"], l["ty"] = ntx, nty
                        l["x0"], l["x1"] = ntx - nw * 0.5, ntx + nw * 0.5
                        l["y0"], l["y1"] = nty - nh * 0.5, nty + nh * 0.5
            # Align both legs to their exact PSD positions under the bottom of `glide_shirt_v2`
            # (backup JSON had them shifted (-28, +22) relative to Cap_Parts_Named1.psd).
            for l in layers:
                if l["att"] in ("leg_run_front", "leg_run_stride"):
                    l["tx"] += 28.0
                    l["x0"] += 28.0
                    l["x1"] += 28.0
                    l["ty"] -= 22.0
                    l["y0"] -= 22.0
                    l["y1"] -= 22.0
            # Exact PSD Z-order:
            #   glide_dome_v2 (idx 0) -> arm_straight_fist_2 -> leg_run_front -> leg_run_stride
            #   -> sloy_2 -> glide_shirt_v2 -> glide_torso_v2 -> sloy_3 -> arm_crouch_fist_3 -> ...
            dome_l = next((l for l in layers if l["att"] in ("glide_dome_v2", "jacket_glide_dome")), None)
            if dome_l is not None:
                layers.remove(dome_l)
                layers.insert(0, dome_l)
            ln_l = next((l for l in layers if l["att"] == "leg_run_stride"), None)
            lf_idx = next((i for i, l in enumerate(layers) if l["att"] == "leg_run_front"), None)
            if ln_l is not None and lf_idx is not None:
                layers.remove(ln_l)
                lf_idx = next(i for i, l in enumerate(layers) if l["att"] == "leg_run_front")
                layers.insert(lf_idx + 1, ln_l)
        if pname == "muscle":
            # Raise viewer-left flexing arm (`arm_muscle_right`, role `arm_near`) to the front layer
            # ABOVE `torso_jacket_open` and `sloy_1_kopiya_4` so the deltoid & white stripes sit cleanly over the jacket
            arm_near_l = next((l for l in layers if l["att"] == "arm_muscle_right"), None)
            if arm_near_l is not None:
                layers.remove(arm_near_l)
                layers.append(arm_near_l)
        if pname == "bag_1":
            # Lift bag slightly upward relative to the thumb/palm so the thumb cradles the lower corner cleanly
            for l in layers:
                if l["att"] == "bag_straight":
                    l["ty"] += 20.0
                    l["y0"] += 20.0
                    l["y1"] += 20.0
        if pname == "djump_p2_b":
            # Raise near arm (`arm_straight_down`) ABOVE torso jacket layers (just below `head_blank`)
            arm_near_l = next((l for l in layers if l["att"] == "arm_straight_down"), None)
            if arm_near_l is not None:
                layers.remove(arm_near_l)
                head_idx = next((i for i, l in enumerate(layers) if l["role"] == "head"), len(layers))
                layers.insert(head_idx, arm_near_l)
            # Add symmetric far arm (`arm_straight_down_far`) on the far layer (idx 0) behind torso/legs
            if "arm_straight_down_far" in sprites:
                fim = sprites["arm_straight_down_far"]
                fw_px, fh_px = fim.size
                ftx, fty, frot, fsx, fsy = 74.0, 532.0, 3.0, 0.90, 0.95
                fsw, fsh = fw_px * fsx, fh_px * fsy
                layers.insert(0, {
                    "att": "arm_straight_down_far",
                    "role": "arm_far",
                    "im": fim,
                    "tx": ftx, "ty": fty, "rot": frot, "sx": fsx, "sy": fsy,
                    "x0": ftx - fsw * 0.5, "x1": ftx + fsw * 0.5,
                    "y0": fty - fsh * 0.5, "y1": fty + fsh * 0.5,
                })
        if pname == "run_fast" and "shirt_run_fast" in sprites:
            # Use dedicated `Слой 6` (`shirt_run_fast`) from updated `Cap_Parts_Named1.psd`
            # at its exact PSD offset relative to `torso_jacket_run`:
            #   dx = 4349.5 - 4276.0 = +73.5 -> tx = -42.0 + 73.5 = +31.5
            #   dy_psd = 974.0 - 941.0 = +33.0 -> ty = 353.0 - 33.0 = 320.0
            # Exact PSD order:
            #   jacket_sleeve_bent (idx 0, farthest) -> bedra -> legs -> arm_run_back
            #   -> shirt_run_fast -> torso_jacket_run -> head_blank -> face_pain_grit
            #   -> arm_run_bent (near arm ABOVE face).
            sim = sprites["shirt_run_fast"]
            sw_px, sh_px = sim.size
            stx, sty, srot, ssx, ssy = 31.5, 320.0, 0.0, 1.0, 1.0
            sw, sh = sw_px * ssx, sh_px * ssy
            shirt_layer = {
                "att": "shirt_run_fast",
                "role": "chest",
                "im": sim,
                "tx": stx, "ty": sty, "rot": srot, "sx": ssx, "sy": ssy,
                "x0": stx - sw * 0.5, "x1": stx + sw * 0.5,
                "y0": sty - sh * 0.5, "y1": sty + sh * 0.5,
            }
            layers = [l for l in layers if l["att"] not in ("shirt_wide_run_fast", "sloy_1_kopiya_6")]
            near_arm = next((l for l in layers if l["att"] == "arm_run_bent"), None)
            if near_arm is not None:
                layers.remove(near_arm)
            back_jacket_idx = next((i for i, l in enumerate(layers) if l["att"] == "arm_run_back"), None)
            if back_jacket_idx is not None:
                layers.insert(back_jacket_idx + 1, shirt_layer)
            else:
                layers.append(shirt_layer)
            if "shirt_run_fast_hem" in sprites:
                # `Слой 6 копия` (PSD idx 168): right below `torso_jacket_run` (idx 170) and above legs
                him = sprites["shirt_run_fast_hem"]
                hw_px, hh_px = him.size
                htx, hty = 18.5, 241.5
                hem_layer = {
                    "att": "shirt_run_fast_hem",
                    "role": "chest",
                    "im": him,
                    "tx": htx, "ty": hty, "rot": 0.0, "sx": 1.0, "sy": 1.0,
                    "x0": htx - hw_px * 0.5, "x1": htx + hw_px * 0.5,
                    "y0": hty - hh_px * 0.5, "y1": hty + hh_px * 0.5,
                }
                torso_idx = next((i for i, l in enumerate(layers) if l["att"] == "torso_jacket_run"), None)
                if torso_idx is not None:
                    layers.insert(torso_idx, hem_layer)
                else:
                    layers.append(hem_layer)
            if near_arm is not None:
                layers.append(near_arm)
        if pname in ("run", "run_phase2", "run_fast", "run_police", "damage") and "bedra" in sprites:
            # Pelvis/hips layer (`Бедра` from Cap_Parts_Named1.psd): matched to shirt_stand_3 width (~151px)
            # and pinned to `{rig}_chest` (same torso bone as shirt & jacket) so it never drifts or peeks out
            bim = sprites["bedra"]
            bw, bh = bim.size
            bsx, bsy = 0.70, 0.94
            sw, sh = bw * bsx, bh * bsy
            btx = (12.0 - 24.25) if pname == "run_phase2" else 12.0
            bty = (228.0 + 14.0) if pname == "run_phase2" else 228.0
            layers.insert(0, {
                "att": "bedra",
                "role": "pelvis",
                "im": bim,
                "tx": btx, "ty": bty, "rot": 0.0, "sx": bsx, "sy": bsy,
                "x0": btx - sw * 0.5, "x1": btx + sw * 0.5,
                "y0": bty - sh * 0.5, "y1": bty + sh * 0.5,
            })
        if pname in ("run", "run_fast", "run_police", "damage") and "leg_run_fast_2_clean" in sprites and "crotch_fold" in sprites:
            # Replace near leg with seamless-crotch variant and add curved groin fold overlay
            # right above it (attached to `body` so it never rotates vertical at passing).
            near_idx = next((i for i, l in enumerate(layers) if l["att"] == "leg_run_fast_2"), None)
            if near_idx is not None:
                layers[near_idx]["att"] = "leg_run_fast_2_clean"
                layers[near_idx]["im"] = sprites["leg_run_fast_2_clean"]
                cim = sprites["crotch_fold"]
                cw_px, ch_px = cim.size
                # Artist's `Бедра копия 2` positioned between far and near legs, neatly inside `bedra`
                ctx, cty, crot, csx, csy = 6.0, 208.0, 0.0, 0.78, 0.96
                csw, csh = cw_px * csx, ch_px * csy
                layers.insert(near_idx, {
                    "att": "crotch_fold",
                    "role": "crotch_fold",
                    "im": cim,
                    "tx": ctx, "ty": cty, "rot": crot, "sx": csx, "sy": csy,
                    "x0": ctx - csw * 0.5, "x1": ctx + csw * 0.5,
                    "y0": cty - csh * 0.5, "y1": cty + csh * 0.5,
                })
        if pname == "run_phase2" and "leg_run_bent_1_clean" in sprites:
            for l in layers:
                if l["att"] == "leg_run_bent_1":
                    l["att"] = "leg_run_bent_1_clean"
                    l["im"] = sprites["leg_run_bent_1_clean"]
        poses[pname] = layers
    return poses


# ---------------------------------------------------------------------------
# Per-pose limb style:
#   "sharp"  -> 2 joints (2 bones: root -> clear elbow/knee -> tip)
#   "noodle" -> 3 joints (3 evenly-spaced bones: rubber-hose "макаронина")
# ---------------------------------------------------------------------------
LIMB_STYLE = {
    "stand":      {"leg_near": "noodle", "leg_far": "noodle", "arm_far": "sharp"},
    "run":        {"leg_near": "sharp",  "leg_far": "noodle"},
    "run_phase2": {"leg_near": "noodle", "leg_far": "sharp"},
    "damage":     {"leg_near": "sharp",  "leg_far": "noodle"},
    "run_police": {"leg_near": "sharp",  "leg_far": "noodle"},
    "run_fast":   {"leg_near": "sharp",  "leg_far": "noodle", "arm_near": "sharp",  "arm_far": "sharp"},
    "seeds_1":    {"leg_near": "noodle", "leg_far": "noodle", "arm_near": "noodle", "arm_far": "noodle"},
    "seeds_2":    {"leg_near": "noodle", "leg_far": "noodle", "arm_near": "noodle", "arm_far": "sharp"},
    "seeds_3":    {"leg_near": "noodle", "leg_far": "noodle", "arm_near": "noodle", "arm_far": "sharp"},
    "muscle":     {"leg_near": "noodle", "leg_far": "noodle", "arm_near": "sharp",  "arm_far": "sharp"},
    "bag_1":      {"leg_near": "noodle", "leg_far": "noodle", "arm_near": "noodle", "arm_far": "noodle"},
    "bag_2":      {"leg_near": "noodle", "leg_far": "noodle", "arm_near": "noodle", "arm_far": "sharp"},
    "bag_3":      {"leg_near": "noodle", "leg_far": "noodle", "arm_near": "noodle", "arm_far": "sharp"},
    "jump":       {"leg_near": "sharp",  "leg_far": "sharp",  "arm_near": "noodle", "arm_far": "noodle"},
    "djump_p1_a": {"leg_near": "sharp",  "leg_far": "sharp",  "arm_near": "noodle", "arm_far": "sharp"},
    "djump_p1_b": {"leg_near": "sharp",  "leg_far": "sharp",  "arm_near": "sharp"},
    "djump_p2_a": {"leg_near": "noodle", "leg_far": "sharp",  "arm_near": "noodle", "arm_far": "sharp"},
    "djump_p2_b": {"leg_near": "noodle", "leg_far": "noodle", "arm_near": "noodle"},
    "djump_p2_c": {"leg_near": "sharp",  "leg_far": "noodle", "arm_near": "sharp"},
    "glide":      {"leg_near": "noodle", "leg_far": "noodle", "arm_near": "sharp",  "arm_far": "noodle"},
}


def get_limb_style(pose, role):
    return LIMB_STYLE.get(pose, {}).get(role, "sharp")


def chain_suffixes(role, n_bones):
    """Bone name suffixes for 2-bone (sharp) or 3-bone (noodle) limb."""
    end_sfx = "_hand" if role.startswith("arm") else "_foot"
    if n_bones == 2:
        return ["", "_lower"]
    return ["", "_lower", end_sfx]


# ---------------------------------------------------------------------------
# Anatomical skeleton builder for each pose
# ---------------------------------------------------------------------------
def build_pose_anatomy(pname, layers):
    """Compute anatomical pivots and limb chains (in pose Spine coords) for one pose."""
    heads = [l for l in layers if l["role"] == "head" and l["att"].startswith("head_blank")]
    if not heads:
        heads = [l for l in layers if l["role"] == "head"]
    chests = [l for l in layers if l["role"] in ("chest", "crouch_body")]
    legs = [l for l in layers if l["role"] in ("legs_pair", "legs_kick", "leg_near", "leg_far")]

    # Head center & neck base & head tip
    h_main = heads[0]
    head_cx = h_main["tx"]
    head_y0, head_y1 = h_main["y0"], h_main["y1"]
    # Neck pivot sits at lower 18% of head_blank, slightly toward torso
    head_rot = math.radians(h_main["rot"])

    # Torso bounding box
    if chests:
        # Weight torso center by main jacket/shirt layers
        main_chests = [l for l in chests if any(k in l["att"] for k in ("torso", "shirt", "sloy_11"))] or chests
        t_x0 = min(l["x0"] for l in main_chests)
        t_x1 = max(l["x1"] for l in main_chests)
        t_y0 = min(l["y0"] for l in main_chests)
        t_y1 = max(l["y1"] for l in main_chests)
        torso_cx = (t_x0 + t_x1) * 0.5
        torso_cy = (t_y0 + t_y1) * 0.5
    else:
        t_x0, t_x1, t_y0, t_y1 = head_cx - 100, head_cx + 100, head_y0 - 300, head_y0
        torso_cx, torso_cy = head_cx, head_y0 - 150

    # Pelvis / body pivot
    if pname == "crouch":
        body_p = np.array([torso_cx - 25.0, 175.0])
        chest_p = np.array([torso_cx - 10.0, 340.0])
        head_p = np.array([head_cx - 18.0, head_y0 + 55.0])
        head_tip = np.array([head_cx, head_y1 - 25.0])
    elif pname == "djump_p2_c":
        # Horizontal flying kick: torso tilted left-down, legs right!
        body_p = np.array([-85.0, 210.0])
        chest_p = np.array([-195.0, 315.0])
        head_p = np.array([head_cx + 10.0, head_y0 + 60.0])
        head_tip = np.array([head_cx - 20.0, head_y1 - 20.0])
    elif pname == "glide":
        body_p = np.array([-30.0, 245.0])
        chest_p = np.array([-45.0, 365.0])
        head_p = np.array([head_cx - 15.0, head_y0 + 65.0])
        head_tip = np.array([head_cx + 5.0, head_y1 - 20.0])
    else:
        # Standard upright / running / jumping anatomy
        if legs:
            leg_top = max(l["y1"] for l in legs)
            leg_cx = sum(l["tx"] for l in legs) / len(legs)
            # Pelvis sits where torso meets top of legs
            pelvis_y = min(leg_top - 25.0, t_y0 + (t_y1 - t_y0) * 0.22)
            pelvis_x = torso_cx * 0.65 + leg_cx * 0.35
        else:
            pelvis_y = t_y0 + (t_y1 - t_y0) * 0.20
            pelvis_x = torso_cx

        body_p = np.array([pelvis_x, pelvis_y])
        chest_p = np.array([torso_cx * 0.7 + head_cx * 0.3, pelvis_y + (head_y0 - pelvis_y) * 0.58])
        head_p = np.array([head_cx * 0.78 + chest_p[0] * 0.22, head_y0 + (head_y1 - head_y0) * 0.17])
        head_tip = np.array([head_cx, head_y1 - 20.0])

    pivots = {"body": body_p, "chest": chest_p, "head": head_p}
    chains = {}

    # 1. Legs
    for l in layers:
        role = l["role"]
        if role in ("leg_near", "leg_far"):
            mask = np.array(l["im"])[:, :, 3] > 20
            anchor_px = spine_to_local_px(l, body_p[0], body_p[1])
            pts_px = trace_limb_chain(mask, anchor_px, is_leg=True, style=get_limb_style(pname, role))
            chains[role] = [local_px_to_spine(l, qx, qy) for qx, qy in pts_px]

        elif role == "legs_pair":
            # Split combined two-leg sprite at crotch X
            alpha = np.array(l["im"])[:, :, 3]
            h, w = alpha.shape
            mask = alpha > 20
            lo = mask[int(h * 0.35):, :]
            col_sum = lo.sum(axis=0)
            c0, c1 = int(w * 0.28), int(w * 0.72)
            split_x = c0 + int(np.argmin(col_sum[c0:c1]))
            m_left = mask.copy()
            m_left[:, split_x:] = False
            m_left[:int(h * 0.08), :] = False
            m_right = mask.copy()
            m_right[:, :split_x] = False
            m_right[:int(h * 0.08), :] = False

            hip_l = (split_x * 0.52, h * 0.10)
            hip_r = (split_x + (w - split_x) * 0.48, h * 0.10)
            pts_l = trace_limb_chain(m_left, hip_l, is_leg=True, style=get_limb_style(pname, "leg_near"))
            pts_r = trace_limb_chain(m_right, hip_r, is_leg=True, style=get_limb_style(pname, "leg_far"))
            chains["leg_near"] = [local_px_to_spine(l, qx, qy) for qx, qy in pts_l]
            chains["leg_far"] = [local_px_to_spine(l, qx, qy) for qx, qy in pts_r]

        elif role == "legs_kick":
            # djump_p2_c legs_djump_kick: extended kicking leg (top-right, noodle) + bent lower leg (bottom-right, sharp)
            alpha = np.array(l["im"])[:, :, 3]
            h, w = alpha.shape
            mask = alpha > 20
            hip_px = spine_to_local_px(l, body_p[0], body_p[1])
            m_upper = mask.copy()
            m_upper[int(h * 0.68):, int(w * 0.35):] = False
            m_lower = mask.copy()
            m_lower[:int(h * 0.45), int(w * 0.48):] = False
            pts_kick = trace_limb_chain(m_upper, (hip_px[0] + 35, hip_px[1] - 10), is_leg=True,
                                        target_px=(w - 15, h * 0.16), style=get_limb_style(pname, "leg_far"))
            pts_bent = trace_limb_chain(m_lower, (hip_px[0] + 30, hip_px[1] + 25), is_leg=True,
                                        target_px=(w * 0.80, h - 18), style=get_limb_style(pname, "leg_near"))
            chains["leg_far"] = [local_px_to_spine(l, qx, qy) for qx, qy in pts_kick]
            chains["leg_near"] = [local_px_to_spine(l, qx, qy) for qx, qy in pts_bent]

    # Explicit anatomical arm chains for `bag_1..3` (shoulder -> elbow -> wrist/hand)
    # so auto-tracing never picks the chest-side fist as the root joint.
    BAG_ARM_CHAINS = {
        "bag_1": {
            "arm_near": [(-168.0, 635.0), (-290.0, 550.0), (-245.0, 460.0), (-155.0, 465.0)],
            "arm_far":  [(12.0, 612.0), (115.0, 518.0), (195.0, 585.0), (245.0, 635.0)],
        },
        "bag_2": {
            "arm_near": [(-45.0, 695.0), (-155.0, 635.0), (-222.0, 555.0), (-210.0, 415.0)],
            "arm_far":  [(155.0, 668.0), (212.0, 522.0), (75.0, 538.0)],
        },
        "bag_3": {
            "arm_near": [(-68.0, 665.0), (-198.0, 555.0), (-130.0, 468.0), (-48.0, 478.0)],
            "arm_far":  [(112.0, 608.0), (112.0, 488.0), (-55.0, 522.0)],
        },
    }

    # 2. Moving Arms (ONLY if role arm_near / arm_far exists in this pose!)
    for arm_role in ("arm_near", "arm_far"):
        arm_layers = [l for l in layers if l["role"] == arm_role]
        if not arm_layers:
            continue
        if pname in BAG_ARM_CHAINS and arm_role in BAG_ARM_CHAINS[pname]:
            chains[arm_role] = [np.array(pt, dtype=float) for pt in BAG_ARM_CHAINS[pname][arm_role]]
            continue
        primary = max(arm_layers, key=lambda l: l["im"].width * l["im"].height)
        mask = np.array(primary["im"])[:, :, 3] > 20
        sh_x = chest_p[0] + (-55.0 if arm_role == "arm_near" else 55.0)
        sh_y = chest_p[1] + (head_p[1] - chest_p[1]) * 0.45
        anchor_px = spine_to_local_px(primary, sh_x, sh_y)
        pts_px = trace_limb_chain(mask, anchor_px, is_leg=False, style=get_limb_style(pname, arm_role))
        chains[arm_role] = [local_px_to_spine(primary, qx, qy) for qx, qy in pts_px]

    # 3. Special secondary props (dome, hood, prop_bag, prop_cloud, cheek)
    extras = {}
    for l in layers:
        if l["role"] in ("dome", "hood", "prop_bag", "prop_cloud", "cheek"):
            r = l["role"]
            if r == "dome":
                p0 = np.array([chest_p[0] - 25.0, chest_p[1] + 10.0])
                p1 = np.array([l["tx"] - 40.0, l["y1"] - 40.0])
                extras[r] = ("chest", p0, p1)
            elif r == "hood":
                p0 = np.array([chest_p[0] - 30.0, chest_p[1] - 40.0])
                p1 = np.array([l["tx"], l["y0"] + 25.0])
                extras[r] = ("chest", p0, p1)
            elif r == "prop_bag":
                if "arm_far" in chains:
                    sfx = chain_suffixes("arm_far", len(chains["arm_far"]) - 1)[-1]
                    parent = f"arm_far{sfx}"
                else:
                    parent = "chest"
                p0 = np.array([l["tx"], l["y1"] - 20.0])
                p1 = np.array([l["tx"], l["y0"] + 20.0])
                extras[r] = (parent, p0, p1)
            elif r == "prop_cloud":
                # Parent to `chest` with pivot at seed-cluster center so Popeye arc into the mouth
                # stays decoupled from the cone-squeezing arm motion.
                p0 = np.array([l["tx"] - 2.0, l["ty"] + 44.0])
                p1 = np.array([l["tx"] - 62.0, l["ty"] + 104.0])
                extras[r] = ("chest", p0, p1)
            elif r == "cheek":
                # Pivot inside the mouth/cheek crease pointing outward across the puffed cheek bulge
                p0 = np.array([l["x1"] - 28.0, l["ty"] + 7.0])
                p1 = np.array([l["x0"] + 14.0, l["ty"] + 1.0])
                extras[r] = ("head", p0, p1)

    core_segments = [
        ("body", None, pivots["body"], pivots["chest"]),
        ("chest", "body", pivots["chest"], pivots["head"]),
        ("head", "chest", pivots["head"], head_tip),
    ]
    chain_segments = {}
    for cname, pts in chains.items():
        n_bones = len(pts) - 1
        sfxs = chain_suffixes(cname, n_bones)
        chain_segments[cname] = [
            (f"{cname}{sfxs[i]}", np.asarray(pts[i], float), np.asarray(pts[i + 1], float))
            for i in range(n_bones)
        ]

    return {
        "pivots": pivots,
        "head_tip": head_tip,
        "chains": chains,
        "core_segments": core_segments,
        "chain_segments": chain_segments,
        "chest_top_role": "chest",
        "extras": extras,
    }


def apply_rig_overrides(anatomies, overrides_path=OVERRIDES_JSON):
    """Apply manual bone coordinates & splitFrom segments from spine_viewer config JSON."""
    if not os.path.isfile(overrides_path):
        return
    with open(overrides_path, encoding="utf-8") as f:
        cfg = json.load(f)

    rigs_cfg = dict(cfg.get("rigs", {}))
    # Propagate `run` overrides to sibling running poses that share the same phase-1 leg sprites
    if "run" in rigs_cfg:
        run_bones = rigs_cfg["run"].get("bones", {})
        for sibling, legs_only, dx in (("damage", False, 0.0), ("run_police", False, 0.0), ("run_fast", True, -1.5)):
            if sibling in rigs_cfg:
                continue
            cloned = {}
            for full_name, bdata in run_bones.items():
                role = full_name[4:] if full_name.startswith("run_") else full_name
                if legs_only and not role.startswith("leg_"):
                    continue
                nb = dict(bdata)
                if "start" in nb:
                    nb["start"] = [round(nb["start"][0] + dx, 4), nb["start"][1]]
                if "end" in nb:
                    nb["end"] = [round(nb["end"][0] + dx, 4), nb["end"][1]]
                if "splitFrom" in nb and nb["splitFrom"].startswith("run_"):
                    nb["splitFrom"] = f"{sibling}_{nb['splitFrom'][4:]}"
                cloned[f"{sibling}_{role}"] = nb
            if cloned:
                rigs_cfg[sibling] = {"bones": cloned}

    for rig, rig_cfg in rigs_cfg.items():
        if rig not in anatomies:
            continue
        bones_cfg = rig_cfg.get("bones", {})
        if not bones_cfg:
            continue

        ana = anatomies[rig]
        prefix = f"{rig}_"

        def strip_prefix(full_name):
            return full_name[len(prefix):] if full_name.startswith(prefix) else full_name

        # Collect splitFrom children indexed by parent role
        splits_by_parent = {}
        for full_name, bdata in bones_cfg.items():
            split_from = bdata.get("splitFrom")
            if split_from:
                p_role = strip_prefix(split_from)
                c_role = strip_prefix(full_name)
                splits_by_parent.setdefault(p_role, []).append((c_role, bdata))

        def expand_role(role, default_p0, default_p1):
            bdata = bones_cfg.get(f"{prefix}{role}")
            p0 = np.array(bdata["start"], dtype=float) if bdata and "start" in bdata else np.asarray(default_p0, float)
            p1 = np.array(bdata["end"], dtype=float) if bdata and "end" in bdata else np.asarray(default_p1, float)
            out = [(role, p0, p1)]
            for c_role, cdata in splits_by_parent.get(role, []):
                cp0 = np.array(cdata["start"], dtype=float)
                cp1 = np.array(cdata["end"], dtype=float)
                out.extend(expand_role(c_role, cp0, cp1))
            return out

        # 1. Core segments: body -> chest (+ splits) -> head (+ splits)
        new_core = []
        prev_role = None
        chest_top_role = "chest"
        for role, _parent, p0, p1 in ana["core_segments"]:
            expanded = expand_role(role, p0, p1)
            for erole, ep0, ep1 in expanded:
                new_core.append((erole, prev_role, ep0, ep1))
                if erole == "chest" or (prev_role == chest_top_role and role == "chest"):
                    chest_top_role = erole
                prev_role = erole
        ana["core_segments"] = new_core
        ana["chest_top_role"] = chest_top_role

        core_map = {r: (p0, p1) for r, _pr, p0, p1 in new_core}
        if "body" in core_map:
            ana["pivots"]["body"] = core_map["body"][0]
        if "chest" in core_map:
            ana["pivots"]["chest"] = core_map["chest"][0]
        if "head" in core_map:
            ana["pivots"]["head"] = core_map["head"][0]
            ana["head_tip"] = core_map["head"][1]

        # 2. Limb chains (preserve splitFrom segments in exact order)
        for cname, segs in list(ana["chain_segments"].items()):
            new_segs = []
            for role, p0, p1 in segs:
                new_segs.extend(expand_role(role, p0, p1))
            if rig == "stand" and cname == "arm_far":
                # Keep arm_far bones aligned with arm_stand_siga (+3px X, +22px Y shift)
                new_segs = [(r, p0 + np.array([3.0, 22.0]), p1 + np.array([3.0, 22.0])) for r, p0, p1 in new_segs]
            ana["chain_segments"][cname] = new_segs
            ana["chains"][cname] = [s[1] for s in new_segs] + [new_segs[-1][2]]

        # 3. Extras (if overridden, and re-parent `prop_bag` to the final hand bone after splits)
        for ename, (parent_role, p0, p1) in list(ana["extras"].items()):
            bdata = bones_cfg.get(f"{prefix}{ename}")
            np0 = np.array(bdata["start"], dtype=float) if bdata and "start" in bdata else p0
            np1 = np.array(bdata["end"], dtype=float) if bdata and "end" in bdata else p1
            if ename == "prop_bag" and "arm_far" in ana["chain_segments"]:
                pr = ana["chain_segments"]["arm_far"][-1][0]
            else:
                pr = chest_top_role if parent_role == "chest" else parent_role
            ana["extras"][ename] = (pr, np0, np1)

        print(f"Applied rig overrides for '{rig}': {len(new_core)} core bones, "
              f"{sum(len(s) for s in ana['chain_segments'].values())} limb bones")


# ---------------------------------------------------------------------------
# Build full Spine skeleton JSON + QA Bone Placement Sheet
# ---------------------------------------------------------------------------
def _point_to_polylines_dist(qx, qy, polylines):
    """Minimum Euclidean distance from (qx, qy) to a list of polyline arrays."""
    p = np.array([qx, qy], dtype=float)
    best = float("inf")
    for pl in polylines:
        arr = np.asarray(pl, dtype=float)
        if len(arr) == 1:
            d = float(np.linalg.norm(p - arr[0]))
            if d < best:
                best = d
            continue
        for a, b in zip(arr[:-1], arr[1:]):
            ab = b - a
            ab2 = float(np.dot(ab, ab))
            t = 0.0 if ab2 < 1e-12 else max(0.0, min(1.0, float(np.dot(p - a, ab)) / ab2))
            d = float(np.linalg.norm(p - (a + t * ab)))
            if d < best:
                best = d
    return best


def _sample_geodesic_weights(points, geo, sources, sil, w, h, sigma):
    """Sample geodesic weights at mesh vertices, projecting onto reachable silhouette pixels
    so detached alpha islands never receive uniform fallback weights across all bones."""
    reachable = np.any(np.isfinite(geo), axis=0)
    proj_mask = reachable if reachable.any() else sil
    _, (ny, nx) = distance_transform_edt(~proj_mask, return_indices=True)

    weights = []
    for qx, qy in points:
        xi, yi = min(w - 1, max(0, round(qx))), min(h - 1, max(0, round(qy)))
        yi, xi = int(ny[yi, xi]), int(nx[yi, xi])
        ds = np.array([g[yi, xi] for g in geo], dtype=float)
        finite = np.isfinite(ds)
        if not np.any(finite):
            ds = np.array([_point_to_polylines_dist(qx, qy, src) for src in sources], dtype=float)
        elif not np.all(finite):
            ds[~finite] = ds[finite].max() + 10.0 * sigma
        ws = np.exp(-(ds - ds.min()) / sigma)
        s = ws.sum()
        weights.append(ws / s if s > 0 else np.ones_like(ws) / len(ws))
    return np.array(weights)


def build_weighted_mesh(rig, layer, chain_roles, anatomy, bind, bone_index, extra_anchor_role=None, crotch_anchor_role=None, anchor_range=(-10.0, 22.0), dense_anchor=False, plant_feet=False, butt_anchor=False):
    """Build geodesic weighted Spine 3.8 MeshAttachment for a limb layer.
    If `crotch_anchor_role` (e.g. 'body' or 'chest') is set, vertices above/behind the root joint
    are smoothly pinned to `{rig}_{crotch_anchor_role}` across `anchor_range`.
    """
    im = layer["im"]
    w, h = im.size
    alpha = np.array(im)[:, :, 3]
    names = []
    sources = []
    extra_pts = []

    for cr in chain_roles:
        for brole, p0, p1 in anatomy["chain_segments"][cr]:
            q0 = np.asarray(spine_to_local_px(layer, p0[0], p0[1]), float)
            q1 = np.asarray(spine_to_local_px(layer, p1[0], p1[1]), float)
            names.append(f"{rig}_{brole}")
            sources.append([np.array([q0, q1], float)])
            extra_pts.extend([tuple(q0 * (1 - t) + q1 * t) for t in np.linspace(0, 1, 6)])

    if extra_anchor_role:
        names.append(f"{rig}_{extra_anchor_role}")
        # Anchor sewn waist/shoulder edge (pixels closest to parent joint)
        parent_p = anatomy["pivots"][extra_anchor_role]
        apx = spine_to_local_px(layer, parent_p[0], parent_p[1])
        sources.append([np.array([[apx[0] - 18, apx[1]], [apx[0] + 18, apx[1]]], float)])

    # Add pelvis/hip-socket support points for clean triangulation when pinning crotch to torso
    crotch_q0 = crotch_u = None
    if crotch_anchor_role and chain_roles:
        _brole, hp0, hp1 = anatomy["chain_segments"][chain_roles[0]][0]
        crotch_q0 = np.asarray(spine_to_local_px(layer, hp0[0], hp0[1]), float)
        crotch_q1 = np.asarray(spine_to_local_px(layer, hp1[0], hp1[1]), float)
        v_th = crotch_q1 - crotch_q0
        v_len = float(np.linalg.norm(v_th))
        if v_len > 1e-3:
            crotch_u = v_th / v_len
            perp = np.array([-crotch_u[1], crotch_u[0]])
            if dense_anchor:
                s_offs = (-24.0, -8.0, 8.0, 24.0, 40.0, 56.0)
                p_offs = (-44.0, -22.0, 0.0, 22.0, 44.0)
            else:
                s_offs = (-8.0, 14.0, 34.0)
                p_offs = (-22.0, 0.0, 22.0)
            for s_off in s_offs:
                for p_off in p_offs:
                    pt = crotch_q0 + crotch_u * s_off + perp * p_off
                    if 0 <= pt[0] < w and 0 <= pt[1] < h and alpha[int(pt[1]), int(pt[0])] > 8:
                        extra_pts.append((float(pt[0]), float(pt[1])))
        parent_p = anatomy["pivots"].get(crotch_anchor_role)
        if parent_p is not None:
            apx = spine_to_local_px(layer, parent_p[0], parent_p[1])
            if 0 <= apx[0] < w and 0 <= apx[1] < h and alpha[int(apx[1]), int(apx[0])] > 8:
                extra_pts.append((float(apx[0]), float(apx[1])))

    points, tris, hull = make_mesh(alpha, extra_pts)
    sil = alpha > 8
    geo = geodesic(sil, sources)

    # Softness sigma scales with limb size
    sigma = max(14.0, min(w, h) * 0.09)
    weights = _sample_geodesic_weights(points, geo, sources, sil, w, h, sigma)

    # Smooth weights across neighboring mesh vertices
    nbr = [set() for _ in points]
    for tri in tris:
        for a, b in zip(tri, tri[1:] + tri[:1]):
            if math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1]) < 45:
                nbr[a].add(b)
                nbr[b].add(a)
    for _ in range(3):
        weights = 0.65 * weights + 0.35 * np.array([
            weights[list(ns)].mean(axis=0) if ns else weights[i]
            for i, ns in enumerate(nbr)
        ])

    # Blend crotch/pelvis/shoulder vertices smoothly onto `{rig}_{crotch_anchor_role}` (torso/chest)
    if crotch_anchor_role and crotch_u is not None:
        anchor_bname = f"{rig}_{crotch_anchor_role}"
        if anchor_bname in bind:
            names.append(anchor_bname)
            s_min, s_max = anchor_range
            body_col = np.zeros((len(points), 1), dtype=float)
            for idx_p, (qx, qy) in enumerate(points):
                s_val = float(np.dot(np.array([qx, qy]) - crotch_q0, crotch_u))
                if s_val <= s_min:
                    wb = 0.88 if butt_anchor else 1.0
                elif s_val >= s_max:
                    wb = 0.0
                else:
                    t = (s_val - s_min) / (s_max - s_min)
                    wb = (0.88 if butt_anchor else 1.0) * (1.0 - (t * t * (3.0 - 2.0 * t)))
                if butt_anchor and s_val < s_max + 28.0:
                    # Upper-back thigh / buttock zone in local sprite px (-X is back/left, -Y is up toward waist)
                    dx_back = float(crotch_q0[0] - qx)
                    dy_up = float(crotch_q0[1] - qy)
                    back_f = max(0.0, min(1.0, (dx_back + 14.0) / 55.0))
                    up_f = max(0.0, min(1.0, (dy_up + 30.0) / 55.0))
                    along_t = max(0.0, min(1.0, (s_val - s_min) / max(1.0, (s_max + 28.0) - s_min)))
                    along_f = 1.0 - (along_t * along_t * (3.0 - 2.0 * along_t))
                    wb = max(wb, 0.92 * (0.55 * up_f + 0.45 * back_f) * along_f)
                body_col[idx_p, 0] = wb
            if butt_anchor:
                for _ in range(4):
                    body_col[:, 0] = 0.60 * body_col[:, 0] + 0.40 * np.array([
                        body_col[list(ns), 0].mean() if ns else body_col[i, 0]
                        for i, ns in enumerate(nbr)
                    ])
            weights = np.hstack([weights * (1.0 - body_col), body_col])

    # Plant foot vertices strictly onto stationary foot bones in static IK rigs (zero sole drift)
    if plant_feet:
        foot_entries = []
        for idx_n, bname in enumerate(names):
            if bname.endswith("_foot"):
                # Match corresponding chain's ankle height & foot segment
                for cr in chain_roles:
                    segs = anatomy["chain_segments"].get(cr, [])
                    if segs and f"{rig}_{segs[-1][0]}" == bname:
                        foot_entries.append((idx_n, segs[-1][1], segs[-1][2]))
                        break
        if foot_entries:
            for idx_p, (qx, qy) in enumerate(points):
                sp = local_px_to_spine(layer, qx, qy)
                # Find nearest foot bone by segment distance
                best_fi = None
                best_d = float("inf")
                best_ank_y = 0.0
                for fi, fp0, fp1 in foot_entries:
                    ab = fp1 - fp0
                    ab2 = float(np.dot(ab, ab))
                    t_seg = max(0.0, min(1.0, float(np.dot(sp - fp0, ab)) / ab2)) if ab2 > 1e-6 else 0.0
                    d = float(np.linalg.norm(sp - (fp0 + t_seg * ab)))
                    if d < best_d:
                        best_d = d
                        best_fi = fi
                        best_ank_y = float(fp0[1])
                if best_fi is not None and sp[1] <= best_ank_y + 8.0:
                    # Smoothly ramp to 100% foot bone from ankle+8 down to ankle-8
                    if sp[1] <= best_ank_y - 8.0:
                        k_plant = 1.0
                    else:
                        u_p = (best_ank_y + 8.0 - float(sp[1])) / 16.0
                        k_plant = u_p * u_p * (3.0 - 2.0 * u_p)
                    weights[idx_p, :] *= (1.0 - k_plant)
                    weights[idx_p, best_fi] += k_plant

    inv = [np.linalg.inv(bind[n]) for n in names]
    verts = []
    for (qx, qy), ws in zip(points, weights):
        p = local_px_to_spine(layer, qx, qy)
        ids = [i for i in np.argsort(-ws)[:4] if ws[i] >= 0.02]
        if not ids:
            ids = [int(np.argmax(ws))]
        total = float(ws[ids].sum())
        verts.append(len(ids))
        for k in ids:
            q = inv[k] @ np.r_[p, 1.0]
            verts.extend([bone_index[names[k]], round(float(q[0]), 4), round(float(q[1]), 4), round(float(ws[k] / total), 6)])

    return {
        "type": "mesh",
        "path": layer["att"],
        "width": w,
        "height": h,
        "uvs": [round(v, 6) for qx, qy in points for v in (qx / w, qy / h)],
        "triangles": [int(i) for tri in tris for i in tri],
        "vertices": verts,
        "hull": hull,
        "edges": [v for i in range(hull) for v in (2 * i, 2 * ((i + 1) % hull))],
    }


def build_segments_weighted_mesh(rig, layer, segs, bind, bone_index):
    """Build geodesic weighted Spine 3.8 MeshAttachment from explicit (role, p0, p1) bone segments."""
    im = layer["im"]
    w, h = im.size
    alpha = np.array(im)[:, :, 3]
    names = []
    sources = []
    extra_pts = []

    for brole, p0, p1 in segs:
        q0 = np.asarray(spine_to_local_px(layer, p0[0], p0[1]), float)
        q1 = np.asarray(spine_to_local_px(layer, p1[0], p1[1]), float)
        names.append(f"{rig}_{brole}")
        sources.append([np.array([q0, q1], float)])
        extra_pts.extend([tuple(q0 * (1 - t) + q1 * t) for t in np.linspace(0, 1, 6)])

    points, tris, hull = make_mesh(alpha, extra_pts)
    sil = alpha > 8
    geo = geodesic(sil, sources)

    sigma = max(18.0, min(w, h) * 0.11)
    weights = _sample_geodesic_weights(points, geo, sources, sil, w, h, sigma)

    nbr = [set() for _ in points]
    for tri in tris:
        for a, b in zip(tri, tri[1:] + tri[:1]):
            if math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1]) < 45:
                nbr[a].add(b)
                nbr[b].add(a)
    for _ in range(3):
        weights = 0.65 * weights + 0.35 * np.array([
            weights[list(ns)].mean(axis=0) if ns else weights[i]
            for i, ns in enumerate(nbr)
        ])

    inv = [np.linalg.inv(bind[n]) for n in names]
    verts = []
    for (qx, qy), ws in zip(points, weights):
        p = local_px_to_spine(layer, qx, qy)
        ids = [i for i in np.argsort(-ws)[:4] if ws[i] >= 0.02]
        if not ids:
            ids = [int(np.argmax(ws))]
        total = float(ws[ids].sum())
        verts.append(len(ids))
        for k in ids:
            q = inv[k] @ np.r_[p, 1.0]
            verts.extend([bone_index[names[k]], round(float(q[0]), 4), round(float(q[1]), 4), round(float(ws[k] / total), 6)])

    return {
        "type": "mesh",
        "path": layer["att"],
        "width": w,
        "height": h,
        "uvs": [round(v, 6) for qx, qy in points for v in (qx / w, qy / h)],
        "triangles": [int(i) for tri in tris for i in tri],
        "vertices": verts,
        "hull": hull,
        "edges": [v for i in range(hull) for v in (2 * i, 2 * ((i + 1) % hull))],
    }


def build_stand_siga_mesh(rig, layer, anatomy, bind, bone_index):
    """Build hybrid weighted mesh for `arm_stand_siga` in `stand`:
    - The vertical right jacket lapel (left side of the sprite, wrapping over the torso)
      is pinned to the core torso bones (`body`, `chest`, `chest_part2`) so it moves in
      lockstep with the shirt & near jacket and never swings inward across the belly/crotch.
    - The sleeve, elbow, and cigarette hand remain weighted to `arm_far*`, with a smooth
      blend across the armpit/shoulder seam.
    """
    im = layer["im"]
    w, h = im.size
    alpha = np.array(im)[:, :, 3]

    torso_segs = [(r, p0, p1) for r, _pr, p0, p1 in anatomy["core_segments"] if r != "head"]
    arm_segs = list(anatomy["chain_segments"]["arm_far"])

    torso_names, torso_sources = [], []
    arm_names, arm_sources = [], []
    extra_pts = []

    for brole, p0, p1 in torso_segs:
        q0 = np.asarray(spine_to_local_px(layer, p0[0], p0[1]), float)
        q1 = np.asarray(spine_to_local_px(layer, p1[0], p1[1]), float)
        torso_names.append(f"{rig}_{brole}")
        torso_sources.append([np.array([q0, q1], float)])

    for brole, p0, p1 in arm_segs:
        q0 = np.asarray(spine_to_local_px(layer, p0[0], p0[1]), float)
        q1 = np.asarray(spine_to_local_px(layer, p1[0], p1[1]), float)
        arm_names.append(f"{rig}_{brole}")
        arm_sources.append([np.array([q0, q1], float)])
        extra_pts.extend([tuple(q0 * (1 - t) + q1 * t) for t in np.linspace(0, 1, 6)])

    # Armpit/shoulder seam line separating vertical jacket lapel (left) from sleeve (right)
    seam_y = np.array([50.0, 90.0, 130.0, 170.0, 214.0], dtype=float)
    seam_x = np.array([62.0, 59.0, 55.0, 52.0, 53.0], dtype=float)
    for y_s in np.linspace(60.0, 210.0, 7):
        x_s = float(np.interp(y_s, seam_y, seam_x))
        for dx in (-8.0, 0.0, 12.0):
            px, py = x_s + dx, float(y_s)
            if 0 <= px < w and 0 <= py < h and alpha[int(py), int(px)] > 8:
                extra_pts.append((px, py))

    points, tris, hull = make_mesh(alpha, extra_pts)
    sil = alpha > 8

    geo_torso = geodesic(sil, torso_sources)
    geo_arm = geodesic(sil, arm_sources)

    w_torso = _sample_geodesic_weights(points, geo_torso, torso_sources, sil, w, h, max(18.0, min(w, h) * 0.11))
    w_arm = _sample_geodesic_weights(points, geo_arm, arm_sources, sil, w, h, max(14.0, min(w, h) * 0.09))

    # Smooth each group independently before blending across the lapel/sleeve seam
    nbr = [set() for _ in points]
    for tri in tris:
        for a, b in zip(tri, tri[1:] + tri[:1]):
            if math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1]) < 45:
                nbr[a].add(b)
                nbr[b].add(a)
    for _ in range(3):
        w_torso = 0.65 * w_torso + 0.35 * np.array([
            w_torso[list(ns)].mean(axis=0) if ns else w_torso[i] for i, ns in enumerate(nbr)
        ])
        w_arm = 0.65 * w_arm + 0.35 * np.array([
            w_arm[list(ns)].mean(axis=0) if ns else w_arm[i] for i, ns in enumerate(nbr)
        ])

    # Spatial mask: 1.0 on vertical jacket lapel & collar, 0.0 on sleeve & hand
    torso_mask = np.zeros((len(points), 1), dtype=float)
    for i, (qx, qy) in enumerate(points):
        if qy >= 214.0:
            # Below armpit notch: diagonal gap line runs cleanly through the empty wedge
            # between the hanging jacket lapel (left) and the lower sleeve/forearm (right)
            gap_x = min(85.0, 54.0 + (qy - 214.0) * 0.55)
            tb = 1.0 if qx <= gap_x else 0.0
        elif qy <= 55.0:
            # Collar / top of shoulder glued to chest_part2
            tb = 1.0
        else:
            sx = float(np.interp(qy, seam_y, seam_x))
            t = (qx - (sx - 6.0)) / 20.0
            t = max(0.0, min(1.0, t))
            tb = 1.0 - (t * t * (3.0 - 2.0 * t))
        torso_mask[i, 0] = tb

    names = torso_names + arm_names
    weights = np.hstack([w_torso * torso_mask, w_arm * (1.0 - torso_mask)])

    inv = [np.linalg.inv(bind[n]) for n in names]
    verts = []
    for (qx, qy), ws in zip(points, weights):
        p = local_px_to_spine(layer, qx, qy)
        ids = [i for i in np.argsort(-ws)[:4] if ws[i] >= 0.02]
        if not ids:
            ids = [int(np.argmax(ws))]
        total = float(ws[ids].sum())
        verts.append(len(ids))
        for k in ids:
            q = inv[k] @ np.r_[p, 1.0]
            verts.extend([bone_index[names[k]], round(float(q[0]), 4), round(float(q[1]), 4), round(float(ws[k] / total), 6)])

    return {
        "type": "mesh",
        "path": layer["att"],
        "width": w,
        "height": h,
        "uvs": [round(v, 6) for qx, qy in points for v in (qx / w, qy / h)],
        "triangles": [int(i) for tri in tris for i in tri],
        "vertices": verts,
        "hull": hull,
        "edges": [v for i in range(hull) for v in (2 * i, 2 * ((i + 1) % hull))],
    }


def build_crouch_mesh(rig, layer, anatomy, bind, bone_index):
    """Smoothly weight crouch body+legs between body (lower) and chest (upper)."""
    im = layer["im"]
    w, h = im.size
    alpha = np.array(im)[:, :, 3]
    points, tris, hull = make_mesh(alpha)
    names = [f"{rig}_body", f"{rig}_chest"]
    inv = [np.linalg.inv(bind[n]) for n in names]
    by = anatomy["pivots"]["body"][1]
    cy = anatomy["pivots"]["chest"][1]
    verts = []
    for qx, qy in points:
        p = local_px_to_spine(layer, qx, qy)
        t = float(np.clip((p[1] - by) / max(1.0, (cy - by) * 1.15), 0.0, 1.0))
        t = t * t * (3.0 - 2.0 * t)
        ws = [1.0 - t, t]
        ids = [i for i in (0, 1) if ws[i] >= 0.02]
        tot = sum(ws[i] for i in ids)
        verts.append(len(ids))
        for k in ids:
            q = inv[k] @ np.r_[p, 1.0]
            verts.extend([bone_index[names[k]], round(float(q[0]), 4), round(float(q[1]), 4), round(float(ws[k] / tot), 6)])
    return {
        "type": "mesh",
        "path": layer["att"],
        "width": w,
        "height": h,
        "uvs": [round(v, 6) for qx, qy in points for v in (qx / w, qy / h)],
        "triangles": [int(i) for tri in tris for i in tri],
        "vertices": verts,
        "hull": hull,
        "edges": [v for i in range(hull) for v in (2 * i, 2 * ((i + 1) % hull))],
    }


def build_region_attachment(layer, bone_world_mat, bone_world_angle_deg):
    """Build Spine RegionAttachment positioned relative to its parent bone."""
    w, h = layer["im"].size
    p = (np.linalg.inv(bone_world_mat) @ np.r_[layer["tx"], layer["ty"], 1.0])[:2]
    return {
        "path": layer["att"],
        "x": round(float(p[0]), 4),
        "y": round(float(p[1]), 4),
        "rotation": round(float(layer["rot"] - bone_world_angle_deg), 4),
        "width": w,
        "height": h,
        "scaleX": round(float(layer["sx"]), 4),
        "scaleY": round(float(layer["sy"]), 4),
    }


# Exact modified Adidas logo placement specs on every jacket pose missing the logo (or replacing
# the old sharp trefoil). Keyed by `(rig, jacket_att_key)` -> `(u_px, v_px, w_px, h_px, angle_deg)`
# in the parent jacket sprite's pixel space (`angle_deg` is CCW in Spine space).
JACKET_LOGO_SPECS = {
    ("run_fast", "torso_jacket_run"): (222.0, 152.0, 42.0, 33.0, -24.0),
    ("seeds_1", "torso_jacket_open"): (106.0, 178.0, 44.0, 35.0, -4.0),
    ("seeds_2", "torso_jacket_open_2"): (142.0, 182.0, 44.0, 35.0, 22.0),
    ("seeds_3", "torso_jacket_open"): (106.0, 178.0, 44.0, 35.0, -4.0),
    ("muscle", "torso_jacket_open"): (106.0, 178.0, 44.0, 35.0, -4.0),
    ("bag_1", "torso_jacket_open"): (106.0, 178.0, 44.0, 35.0, -4.0),
    ("bag_3", "torso_jacket_vertical_iskazhennaya_morfingom"): (148.0, 154.0, 38.0, 30.0, -14.0),
    ("jump", "torso_jacket_jump"): (346.5, 153.0, 43.0, 34.0, -5.0),
    ("djump_p1_a", "torso_jacket_run_2"): (168.0, 175.0, 42.0, 33.0, -12.0),
    ("djump_p1_b", "torso_jacket_openf_kopiya"): (123.0, 170.0, 39.0, 31.0, -8.0),
    ("djump_p2_a", "torso_jacket_openf_kopiya"): (110.0, 168.0, 42.0, 33.0, -8.0),
    ("djump_p2_b", "torso_jacket_vertical"): (110.0, 170.0, 42.0, 33.0, -5.0),
    ("djump_p2_c", "arm_jump_chest"): (166.5, 129.5, 40.0, 31.0, 28.0),
    ("glide", "glide_torso_v2"): (262.0, 163.0, 37.0, 29.0, -38.0),
}


def build_logo_attachment_on_jacket(
    jacket_layer, jacket_att_data, jacket_bname, jacket_bone_ang_deg,
    logo_im, spec, bind, bones,
):
    """Build a Spine attachment for `adidas_logo` locked onto `jacket_layer`.

    - If the jacket is a rigid RegionAttachment, returns a RegionAttachment on `jacket_bname`.
    - If the jacket is a weighted MeshAttachment, builds a 4x4 grid MeshAttachment whose every
      vertex inherits exact barycentrically-interpolated bone weights from the underlying jacket
      mesh triangle so the logo bends/stretches 1:1 with the jacket fabric with zero drift.
    """
    u_px, v_px, w_px, h_px, angle_deg = spec
    lw, lh = logo_im.size
    # Account for 2px transparent pad on `adidas_logo.png` (cropped art is lw-4 x lh-4)
    art_w = max(1.0, lw - 4.0)
    art_h = max(1.0, lh - 4.0)

    if jacket_att_data.get("type") != "mesh":
        p_center = local_px_to_spine(jacket_layer, u_px, v_px)
        logo_layer = {
            "att": "adidas_logo",
            "im": logo_im,
            "tx": float(p_center[0]),
            "ty": float(p_center[1]),
            "rot": float(jacket_layer["rot"] + angle_deg),
            "sx": float((w_px / art_w) * jacket_layer["sx"]),
            "sy": float((h_px / art_h) * jacket_layer["sy"]),
        }
        return build_region_attachment(logo_layer, bind[jacket_bname], jacket_bone_ang_deg)

    # Decode jacket mesh bind-pose vertices (in pose Spine coords) and per-vertex bone weights
    jw, jh = jacket_layer["im"].size
    j_uvs = jacket_att_data["uvs"]
    j_verts = jacket_att_data["vertices"]
    j_tris = jacket_att_data["triangles"]
    n_jv = len(j_uvs) // 2

    jv_pts = np.zeros((n_jv, 2), dtype=float)
    for vi in range(n_jv):
        jv_pts[vi] = local_px_to_spine(jacket_layer, j_uvs[2 * vi] * jw, j_uvs[2 * vi + 1] * jh)

    jv_weights = []
    if len(j_verts) > len(j_uvs):
        idx = 0
        for _ in range(n_jv):
            cnt = int(j_verts[idx]); idx += 1
            wd = {}
            for _ in range(cnt):
                bi = int(j_verts[idx])
                w_val = float(j_verts[idx + 3])
                wd[bi] = wd.get(bi, 0.0) + w_val
                idx += 4
            jv_weights.append(wd)
    else:
        b_idx = next(i for i, b in enumerate(bones) if b["name"] == jacket_bname)
        jv_weights = [{b_idx: 1.0} for _ in range(n_jv)]

    tri_arr = np.array(j_tris, dtype=int).reshape(-1, 3)

    def _interp_weights(pt):
        px_w, py_w = float(pt[0]), float(pt[1])
        best_dist2 = float("inf")
        best_bary = None
        best_tri = None
        for i0, i1, i2 in tri_arr:
            a = jv_pts[i0]
            b = jv_pts[i1]
            c = jv_pts[i2]
            v0 = b - a
            v1 = c - a
            v2 = np.array([px_w - a[0], py_w - a[1]])
            denom = v0[0] * v1[1] - v1[0] * v0[1]
            if abs(denom) < 1e-8:
                continue
            inv_d = 1.0 / denom
            u = (v2[0] * v1[1] - v1[0] * v2[1]) * inv_d
            v = (v0[0] * v2[1] - v2[0] * v0[1]) * inv_d
            w0 = 1.0 - u - v
            if w0 >= -1e-4 and u >= -1e-4 and v >= -1e-4:
                bary = (max(0.0, w0), max(0.0, u), max(0.0, v))
                s = sum(bary)
                best_bary = (bary[0] / s, bary[1] / s, bary[2] / s)
                best_tri = (i0, i1, i2)
                best_dist2 = 0.0
                break
            # Fallback: clamped barycentric distance to triangle
            cw0, cu, cv = max(0.0, w0), max(0.0, u), max(0.0, v)
            cs = cw0 + cu + cv
            if cs > 1e-8:
                cw0, cu, cv = cw0 / cs, cu / cs, cv / cs
                proj = cw0 * a + cu * b + cv * c
                d2 = float((proj[0] - px_w) ** 2 + (proj[1] - py_w) ** 2)
                if d2 < best_dist2:
                    best_dist2 = d2
                    best_bary = (cw0, cu, cv)
                    best_tri = (i0, i1, i2)
        if best_tri is None:
            vi_near = int(np.argmin(np.sum((jv_pts - pt) ** 2, axis=1)))
            return dict(jv_weights[vi_near])
        out_w = {}
        for vi, bv in zip(best_tri, best_bary):
            if bv <= 0.0:
                continue
            for bi, wv in jv_weights[vi].items():
                out_w[bi] = out_w.get(bi, 0.0) + bv * wv
        return out_w

    # Build a 4x4 grid with perimeter vertices first (indices 0..11, hull=12) and 4 interior vertices
    nu, nv = 4, 4
    grid_id = {}
    uv_pts = []
    # Perimeter in clockwise order in UV space: top -> right -> bottom -> left
    perim = (
        [(ix, 0) for ix in range(nu)]
        + [(nu - 1, iy) for iy in range(1, nv)]
        + [(ix, nv - 1) for ix in range(nu - 2, -1, -1)]
        + [(0, iy) for iy in range(nv - 2, 0, -1)]
    )
    for gx, gy in perim:
        grid_id[(gx, gy)] = len(uv_pts)
        uv_pts.append((gx / (nu - 1), gy / (nv - 1)))
    hull = len(uv_pts)
    for iy in range(1, nv - 1):
        for ix in range(1, nu - 1):
            grid_id[(ix, iy)] = len(uv_pts)
            uv_pts.append((ix / (nu - 1), iy / (nv - 1)))

    tris = []
    for iy in range(nv - 1):
        for ix in range(nu - 1):
            a = grid_id[(ix, iy)]
            b = grid_id[(ix + 1, iy)]
            c = grid_id[(ix + 1, iy + 1)]
            d = grid_id[(ix, iy + 1)]
            tris.extend([a, b, c, a, c, d])

    # Map each logo UV point -> jacket local pixel -> Spine pose coords -> weighted bone locals
    full_w = w_px * (lw / art_w)
    full_h = h_px * (lh / art_h)
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    inv_cache = {}
    verts = []
    for u, v in uv_pts:
        dx = (u - 0.5) * full_w
        dy = (0.5 - v) * full_h
        rx = dx * ca - dy * sa
        ry = dx * sa + dy * ca
        jpx = u_px + rx
        jpy = v_px - ry
        p_world = local_px_to_spine(jacket_layer, jpx, jpy)

        wd = _interp_weights(p_world)
        items = sorted(wd.items(), key=lambda kv: -kv[1])[:4]
        items = [(bi, wv) for bi, wv in items if wv >= 0.005]
        if not items:
            bi0 = max(wd.items(), key=lambda kv: kv[1])[0]
            items = [(bi0, 1.0)]
        tot = sum(wv for _, wv in items)

        verts.append(len(items))
        for bi, wv in items:
            if bi not in inv_cache:
                inv_cache[bi] = np.linalg.inv(bind[bones[bi]["name"]])
            q = inv_cache[bi] @ np.r_[p_world, 1.0]
            verts.extend([bi, round(float(q[0]), 4), round(float(q[1]), 4), round(float(wv / tot), 6)])

    return {
        "type": "mesh",
        "path": "adidas_logo",
        "width": lw,
        "height": lh,
        "uvs": [round(val, 6) for u, v in uv_pts for val in (u, v)],
        "triangles": tris,
        "vertices": verts,
        "hull": hull,
        "edges": [v for i in range(hull) for v in (2 * i, 2 * ((i + 1) % hull))],
    }


def render_bone_qa_sheet(poses, anatomies):
    """Render all 21 poses with anatomical bones & joints overlaid (like Boxy bone_placement.png)."""
    pnames = list(poses.keys())
    cols = 7
    rows = (len(pnames) + cols - 1) // cols
    cell_w, cell_h = 340, 440
    sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (24, 26, 34, 255))
    sdraw = ImageDraw.Draw(sheet)

    for idx, pname in enumerate(pnames):
        canvas = Image.new("RGBA", (920, 1120), (0, 0, 0, 0))
        ox, oy = 460, 1040
        for l in poses[pname]:
            sp = l["im"]
            sx, sy, rot = l["sx"], l["sy"], l["rot"]
            if sx < 0:
                sp = sp.transpose(Image.FLIP_LEFT_RIGHT); sx = -sx
            if sy < 0:
                sp = sp.transpose(Image.FLIP_TOP_BOTTOM); sy = -sy
            if abs(sx - 1.0) > 0.01 or abs(sy - 1.0) > 0.01:
                sp = sp.resize((max(1, int(round(sp.width * sx))), max(1, int(round(sp.height * sy)))), Image.BICUBIC)
            if abs(rot) > 0.1:
                sp = sp.rotate(rot, resample=Image.BICUBIC, expand=True)
            px = int(round(ox + l["tx"] - sp.width * 0.5))
            py = int(round(oy - l["ty"] - sp.height * 0.5))
            tmp = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            tmp.paste(sp, (px, py))
            canvas = Image.alpha_composite(canvas, tmp)

        # Draw bones & joints
        d = ImageDraw.Draw(canvas)
        ana = anatomies[pname]
        to_c = lambda pt: (ox + float(pt[0]), oy - float(pt[1]))

        def draw_bone(p0, p1, color=(55, 215, 255, 255), w=5):
            a, b = to_c(p0), to_c(p1)
            d.line([a, b], fill=color, width=w)
            r = 8
            d.ellipse([a[0] - r, a[1] - r, a[0] + r, a[1] + r], fill=(255, 70, 70, 255), outline=(255, 255, 255, 255), width=2)

        pv = ana["pivots"]
        for _role, _pr, p0, p1 in ana["core_segments"]:
            draw_bone(p0, p1, (80, 235, 255, 255), 6)

        for cname, segs in ana["chain_segments"].items():
            col = (80, 255, 160, 255) if cname.startswith("leg") else (255, 200, 70, 255)
            # Connector from parent pivot
            parent_p = pv["body"] if cname.startswith("leg") else pv["chest"]
            d.line([to_c(parent_p), to_c(segs[0][1])], fill=(180, 180, 200, 160), width=3)
            for _r, a, b in segs:
                draw_bone(a, b, col, 5)
            tip = to_c(segs[-1][2])
            d.ellipse([tip[0] - 5, tip[1] - 5, tip[0] + 5, tip[1] + 5], fill=col)

        for ename, (pr, p0, p1) in ana["extras"].items():
            draw_bone(p0, p1, (220, 120, 255, 255), 5)

        thumb = canvas.resize((cell_w - 16, int((cell_w - 16) * 1120 / 920)), Image.LANCZOS)
        c, r = idx % cols, idx // cols
        x0, y0 = c * cell_w, r * cell_h
        sheet.paste(thumb, (x0 + 8, y0 + 28), thumb)
        sdraw.rectangle([x0, y0, x0 + cell_w - 1, y0 + cell_h - 1], outline=(60, 68, 86, 255))
        arm_str = ",".join(k for k in ana["chains"] if k.startswith("arm")) or "no arms"
        leg_str = ",".join(k for k in ana["chains"] if k.startswith("leg")) or "no legs"
        sdraw.text((x0 + 10, y0 + 6), f"{pname} | {arm_str} | {leg_str}", fill=(240, 244, 255, 255))

    sheet.save(QA_BONES_PNG)
    print("Saved QA bone sheet:", QA_BONES_PNG)


STATIC_IK_RIGS = (
    "stand",
    "seeds_1",
    "seeds_2",
    "seeds_3",
    "bag_1",
    "bag_2",
    "bag_3",
    "muscle",
)


def build_skeleton(poses, anatomies, sprites):
    """Build Spine 3.8.75 skeleton structure (bones, slots, skins, IK/transform constraints)."""
    bones = [{"name": "root"}]
    bind = {"root": mat(0, 0, 0)}
    world_angle = {}  # (rig, role) -> radians
    world_pos = {}
    ik_constraints = []
    transform_constraints = []
    constraint_order = 0

    # Lay out rigs side by side in Setup pose (just like Boxy!)
    pnames = list(poses.keys())
    layout = {p: (i - len(pnames) // 2) * 900 for i, p in enumerate(pnames)}

    for rig in pnames:
        ana = anatomies[rig]
        pv = ana["pivots"]
        bones.append({"name": rig, "parent": "root", "x": float(layout[rig]), "y": 0.0, "color": "a8bdffff"})
        bind[rig] = mat(0, 0, 0)  # pose-local bind (rig is translated to 0 when active)

        # Core chain: body -> chest (+ splits) -> head
        for role, parent, p, target in ana["core_segments"]:
            pa = world_angle[(rig, parent)] if parent else 0.0
            ppos = world_pos[(rig, parent)] if parent else np.zeros(2)
            q = p - ppos
            q = np.array([[math.cos(pa), math.sin(pa)], [-math.sin(pa), math.cos(pa)]]) @ q
            ang = math.atan2((target - p)[1], (target - p)[0])
            world_pos[(rig, role)] = p
            world_angle[(rig, role)] = ang
            bname = f"{rig}_{role}"
            bdict = {
                "name": bname,
                "parent": f"{rig}_{parent}" if parent else rig,
                "x": round(float(q[0]), 4),
                "y": round(float(q[1]), 4),
                "rotation": round(math.degrees(ang - pa), 4),
                "length": round(float(np.linalg.norm(target - p)), 4),
            }
            if rig == "stand" and role == "head":
                # Keep head rigid in idle: do not inherit non-uniform chest squash/stretch shear
                bdict["transform"] = "noScale"
            bones.append(bdict)
            bind[bname] = mat_rad(p[0], p[1], ang)

        # Limb chains (including any splitFrom segments)
        chest_top_role = ana.get("chest_top_role", "chest")
        for cname, segs in ana["chain_segments"].items():
            parent_role = "body" if cname.startswith("leg") else chest_top_role
            prev_role = parent_role
            prev_name = f"{rig}_{parent_role}"
            for brole, p0, p1 in segs:
                ang = math.atan2((p1 - p0)[1], (p1 - p0)[0])
                q = (np.linalg.inv(bind[prev_name]) @ np.r_[p0, 1.0])[:2]
                bname = f"{rig}_{brole}"
                bones.append({
                    "name": bname,
                    "parent": prev_name,
                    "x": round(float(q[0]), 4),
                    "y": round(float(q[1]), 4),
                    "rotation": round(math.degrees(ang - world_angle[(rig, prev_role)]), 4),
                    "length": round(float(np.linalg.norm(p1 - p0)), 4),
                })
                bind[bname] = mat_rad(p0[0], p0[1], ang)
                world_angle[(rig, brole)] = ang
                prev_role = brole
                prev_name = bname

        # Extra secondary bones (dome, hood, prop_bag, prop_cloud)
        for ename, (parent_role, p0, p1) in ana["extras"].items():
            parent_name = f"{rig}_{parent_role}"
            pa = world_angle[(rig, parent_role)]
            q0 = (np.linalg.inv(bind[parent_name]) @ np.r_[p0, 1.0])[:2]
            ang = math.atan2((p1 - p0)[1], (p1 - p0)[0])
            bname = f"{rig}_{ename}"
            bones.append({
                "name": bname,
                "parent": parent_name,
                "x": round(float(q0[0]), 4),
                "y": round(float(q0[1]), 4),
                "rotation": round(math.degrees(ang - pa), 4),
                "length": round(float(np.linalg.norm(p1 - p0)), 4),
            })
            bind[bname] = mat_rad(p0[0], p0[1], ang)
            world_angle[(rig, ename)] = ang

        # Secondary fluttering jacket-hem chain + stretchable shirt-hem bone for `run_fast`
        # Start `jacket_mid` high up below the shoulder so the ENTIRE lower/back half of the jacket flaps!
        if rig == "run_fast":
            j_chain = [
                ("jacket_mid", "chest", np.array([25.0, 385.0]), np.array([-65.0, 310.0])),
                ("jacket_tail", "jacket_mid", np.array([-65.0, 310.0]), np.array([-165.0, 230.0])),
                ("shirt_hem", "chest", np.array([-25.0, 275.0]), np.array([75.0, 275.0])),
            ]
            for jrole, jparent, jp0, jp1 in j_chain:
                pname_j = f"{rig}_{jparent}"
                pa = world_angle[(rig, jparent)]
                q0 = (np.linalg.inv(bind[pname_j]) @ np.r_[jp0, 1.0])[:2]
                ang = math.atan2((jp1 - jp0)[1], (jp1 - jp0)[0])
                bname = f"{rig}_{jrole}"
                bones.append({
                    "name": bname,
                    "parent": pname_j,
                    "x": round(float(q0[0]), 4),
                    "y": round(float(q0[1]), 4),
                    "rotation": round(math.degrees(ang - pa), 4),
                    "length": round(float(np.linalg.norm(jp1 - jp0)), 4),
                })
                bind[bname] = mat_rad(jp0[0], jp0[1], ang)
                world_angle[(rig, jrole)] = ang

        # Single-seed particle VFX bones for `seeds_2` (spawned at the cone rim, parented to `seeds_2_chest`)
        if rig == "seeds_2":
            seed_p0 = np.array([212.0, 838.0])
            pname_s = f"{rig}_chest"
            pa_s = world_angle[(rig, "chest")]
            q0_s = (np.linalg.inv(bind[pname_s]) @ np.r_[seed_p0, 1.0])[:2]
            for pi in range(1, 7):
                srole = f"seed_p{pi}"
                bname = f"{rig}_{srole}"
                bones.append({
                    "name": bname,
                    "parent": pname_s,
                    "x": round(float(q0_s[0]), 4),
                    "y": round(float(q0_s[1]), 4),
                    "rotation": round(math.degrees(-pa_s), 4),
                    "length": 32.0,
                })
                bind[bname] = mat_rad(seed_p0[0], seed_p0[1], 0.0)
                world_angle[(rig, srole)] = 0.0

        # Watermelon falling-rind & chewing-cheek bones on `stand` (used in `watermelon` chew phase:
        # near hand in pocket like `idle`, far arm in `arm_stand_nosiga` pose!)
        if rig == "stand":
            mouth_p0 = np.array([124.0, 668.0])
            for ri in range(1, 6):
                rrole = f"wm_rind{ri}"
                bname = f"{rig}_{rrole}"
                bones.append({
                    "name": bname,
                    "parent": rig,
                    "x": round(float(mouth_p0[0]), 4),
                    "y": round(float(mouth_p0[1]), 4),
                    "rotation": 0.0,
                    "length": 44.0,
                })
                bind[bname] = mat_rad(mouth_p0[0], mouth_p0[1], 0.0)
                world_angle[(rig, rrole)] = 0.0
            if "eyes_squint" in sprites:
                ck_p0 = np.array([59.0, 703.0])
                pname_c = f"{rig}_head"
                pa_c = world_angle[(rig, "head")]
                q0_c = (np.linalg.inv(bind[pname_c]) @ np.r_[ck_p0, 1.0])[:2]
                bname = f"{rig}_cheek"
                bones.append({
                    "name": bname,
                    "parent": pname_c,
                    "x": round(float(q0_c[0]), 4),
                    "y": round(float(q0_c[1]), 4),
                    "rotation": round(math.degrees(-pa_c), 4),
                    "length": 45.0,
                })
                bind[bname] = mat_rad(ck_p0[0], ck_p0[1], 0.0)
                world_angle[(rig, "cheek")] = 0.0

        # Optional chewing-cheek bone on `run` (parented to `run_head`, used only in `watermelon` post-chew run)
        if rig == "run" and "eyes_squint" in sprites:
            ck_p0 = np.array([92.5, 503.0])
            pname_c = f"{rig}_head"
            pa_c = world_angle[(rig, "head")]
            q0_c = (np.linalg.inv(bind[pname_c]) @ np.r_[ck_p0, 1.0])[:2]
            bname = f"{rig}_cheek"
            bones.append({
                "name": bname,
                "parent": pname_c,
                "x": round(float(q0_c[0]), 4),
                "y": round(float(q0_c[1]), 4),
                "rotation": round(math.degrees(-pa_c), 4),
                "length": 45.0,
            })
            bind[bname] = mat_rad(ck_p0[0], ck_p0[1], 0.0)
            world_angle[(rig, "cheek")] = 0.0

        # Foot IK targets + 2-bone IK + foot rotation lock for static standing poses.
        # Always anchor IK on the real ankle (`*_foot.start`) so macaroni shin splits
        # (`_lower` + `_lower_part2`) never pull `ik_target` / `foot_lock` up to mid-shin!
        # - For 3-bone legs (`thigh -> lower -> foot`): IK solves `[thigh, lower]`.
        # - For 4-bone legs (`thigh -> lower -> lower_part2 -> foot`): IK solves `[lower, lower_part2]`
        #   so the split shin bends smoothly like a noodle while the ankle & foot stay locked at 0.00 px.
        if rig in STATIC_IK_RIGS:
            for cname in ("leg_near", "leg_far"):
                segs = ana["chain_segments"].get(cname)
                if not segs or len(segs) < 2:
                    continue
                if len(segs) >= 3 and segs[-1][0].endswith("_foot"):
                    upper_role, hip_p, knee_p = segs[-3]
                    lower_role, _, lower_end_p = segs[-2]
                    lock_role = segs[-1][0]
                else:
                    upper_role, hip_p, knee_p = segs[0]
                    lower_role, _, lower_end_p = segs[1]
                    lock_role = segs[2][0] if len(segs) >= 3 else f"{cname}_foot"
                upper_bname = f"{rig}_{upper_role}"
                lower_bname = f"{rig}_{lower_role}"
                lock_bname = f"{rig}_{lock_role}"
                has_lock = lock_bname in bind

                # Determine knee bend direction from setup pose so IK matches setup exactly
                a1 = math.degrees(math.atan2(knee_p[1] - hip_p[1], knee_p[0] - hip_p[0]))
                a2 = math.degrees(math.atan2(lower_end_p[1] - knee_p[1], lower_end_p[0] - knee_p[0]))
                rel_knee = (a2 - a1 + 180.0) % 360.0 - 180.0
                bend_positive = bool(rel_knee >= 0.0)

                lock_ang_deg = math.degrees(world_angle[(rig, lock_role)]) if has_lock else 0.0
                ik_target = f"{rig}_{cname}_ik"
                bones.append({
                    "name": ik_target,
                    "parent": rig,
                    "x": round(float(lower_end_p[0]), 4),
                    "y": round(float(lower_end_p[1]), 4),
                    "rotation": round(float(lock_ang_deg), 4),
                    "length": 24,
                    "color": "ff5588ff",
                })
                bind[ik_target] = mat(float(lower_end_p[0]), float(lower_end_p[1]), lock_ang_deg)

                ik_constraints.append({
                    "name": f"{rig}_{cname}_ik_c",
                    "order": constraint_order,
                    "bones": [upper_bname, lower_bname],
                    "target": ik_target,
                    "bendPositive": bend_positive,
                    "mix": 1,
                    "softness": 0,
                    "compress": False,
                    "stretch": False,
                })
                constraint_order += 1

                if has_lock:
                    transform_constraints.append({
                        "name": f"{rig}_{cname}_foot_lock",
                        "order": constraint_order,
                        "bones": [lock_bname],
                        "target": ik_target,
                        "rotateMix": 1,
                        "translateMix": 0,
                        "scaleMix": 0,
                        "shearMix": 0,
                        "local": False,
                        "relative": False,
                    })
                    constraint_order += 1

    bone_index = {b["name"]: i for i, b in enumerate(bones)}

    # Build slots & attachments
    slots = []
    skin_attachments = {}
    rig_slots = {rig: [] for rig in pnames}
    optional_slots = []

    for rig in pnames:
        ana = anatomies[rig]
        for idx, l in enumerate(poses[rig]):
            role = l["role"]
            # `crouch` uses `sloy_11_kopiya_19` which already contains the head & face;
            # skip duplicate head/face slots so no second head appears behind it.
            if rig == "crouch" and role == "head":
                continue
            sname = f"{rig}_s{idx:02d}_crotch_fold" if role == "crotch_fold" else f"{rig}_s{idx:02d}_{l['att']}"
            att_key = l["att"]

            # Decide bone & whether it's a weighted mesh
            if role in ("leg_near", "leg_far"):
                bname = f"{rig}_{role}"
                is_run_leg = rig in ("run", "run_phase2", "run_fast", "run_police", "damage")
                att_data = build_weighted_mesh(
                    rig, l, [role], ana, bind, bone_index,
                    extra_anchor_role=None,
                    crotch_anchor_role="body" if is_run_leg else None,
                    anchor_range=(-10.0, 52.0),
                    dense_anchor=is_run_leg,
                    plant_feet=(rig in STATIC_IK_RIGS),
                    butt_anchor=is_run_leg,
                )
            elif role in ("legs_pair", "legs_kick"):
                bname = f"{rig}_body"
                att_data = build_weighted_mesh(
                    rig, l, ["leg_near", "leg_far"], ana, bind, bone_index,
                    extra_anchor_role="body",
                    plant_feet=(rig in STATIC_IK_RIGS),
                )
            elif rig == "stand" and att_key == "arm_stand_siga":
                bname = f"{rig}_body"
                att_data = build_stand_siga_mesh(rig, l, ana, bind, bone_index)
            elif rig == "bag_2" and att_key == "torso_jacket_flap_2":
                # Keep collar and inner jacket back sewn rigidly to torso (`chest` + `chest_part2` if split)
                # while only the outer flap + hand swing open on `arm_near*`
                bname = f"{rig}_chest"
                top_r = ana.get("chest_top_role", "chest")
                if top_r != "chest":
                    torso_seam = [
                        ("chest", np.array([-70.0, 460.0]), np.array([-30.0, 665.0])),
                        (top_r, np.array([-30.0, 665.0]), np.array([45.0, 725.0])),
                    ]
                else:
                    torso_seam = [("chest", np.array([-70.0, 460.0]), np.array([45.0, 725.0]))]
                flap_segs = torso_seam + list(ana["chain_segments"]["arm_near"])
                att_data = build_segments_weighted_mesh(rig, l, flap_segs, bind, bone_index)
            elif role in ("arm_near", "arm_far"):
                bname = f"{rig}_{role}"
                arm_anchor = ana.get("chest_top_role", "chest") if rig in ("muscle", "seeds_3", "djump_p1_b", "bag_1", "bag_2", "bag_3") else None
                is_bag_rig = rig in ("bag_1", "bag_2", "bag_3")
                att_data = build_weighted_mesh(
                    rig, l, [role], ana, bind, bone_index,
                    extra_anchor_role=None,
                    crotch_anchor_role=arm_anchor,
                    anchor_range=(-10.0, 32.0) if is_bag_rig else (-12.0, 26.0),
                    dense_anchor=is_bag_rig,
                )
            elif rig == "run_fast" and att_key == "shirt_run_fast_hem":
                bname = f"{rig}_shirt_hem"
                att_data = build_region_attachment(l, bind[bname], math.degrees(world_angle[(rig, "shirt_hem")]))
            elif role == "glide_hem":
                bname = f"{rig}_body"
                att_data = build_region_attachment(l, bind[bname], math.degrees(world_angle[(rig, "body")]))
            elif rig == "run_fast" and att_key == "torso_jacket_run":
                bname = f"{rig}_chest"
                # Pin ONLY the upper shoulder/collar to `chest` so the entire lower & back half
                # of the open jacket swings freely on `jacket_mid` -> `jacket_tail`!
                jacket_segs = [
                    ("chest", np.array([50.0, 420.0]), np.array([95.0, 485.0])),
                    ("jacket_mid", np.array([25.0, 385.0]), np.array([-65.0, 310.0])),
                    ("jacket_tail", np.array([-65.0, 310.0]), np.array([-165.0, 230.0])),
                ]
                att_data = build_segments_weighted_mesh(rig, l, jacket_segs, bind, bone_index)
            elif role == "crouch_body":
                bname = f"{rig}_body"
                att_data = build_crouch_mesh(rig, l, ana, bind, bone_index)
            elif role == "arm_far_hand":
                if f"{rig}_arm_far_hand" in bind:
                    brole = "arm_far_hand"
                elif f"{rig}_arm_far_lower" in bind:
                    brole = "arm_far_lower"
                else:
                    brole = "chest"
                bname = f"{rig}_{brole}"
                att_data = build_region_attachment(l, bind[bname], math.degrees(world_angle[(rig, brole)]))
            elif role == "pelvis":
                bname = f"{rig}_chest"
                att_data = build_region_attachment(l, bind[bname], math.degrees(world_angle[(rig, "chest")]))
            elif role == "crotch_fold":
                bname = f"{rig}_chest"
                att_data = build_region_attachment(l, bind[bname], math.degrees(world_angle[(rig, "chest")]))
            elif role in ("dome", "hood", "prop_bag", "prop_cloud", "cheek"):
                bname = f"{rig}_{role}"
                att_data = build_region_attachment(l, bind[bname], math.degrees(world_angle[(rig, role)]))
            elif rig == "glide" and att_key == "glide_torso_v2":
                # Bottom-left skirt of the jacket transitions seamlessly into the inflated dome (`glide_dome`),
                # while the upper-right collar horn stays anchored to `glide_chest`.
                bname = f"{rig}_dome"
                glide_torso_segs = [
                    ("dome", np.array([-320.0, 345.0]), np.array([-175.0, 295.0])),
                    ("chest", np.array([-80.0, 420.0]), np.array([-55.0, 510.0])),
                ]
                att_data = build_segments_weighted_mesh(rig, l, glide_torso_segs, bind, bone_index)
            elif role != "head" and (
                ana.get("chest_top_role", "chest") != "chest"
                or rig in ("djump_p1_a", "jump", "djump_p1_b", "djump_p2_a", "djump_p2_b", "djump_p2_c")
                or (rig == "glide" and att_key in ("shirt_wide_4", "glide_shirt_v2", "torso_jacket_vertical_iskazhennaya_morfingom_kopiya", "sloy_2"))
            ):
                # Split torso or jump rigs: weight across core torso segments (body + chest)
                # so the lower hem/waist stays sewn to `body` (where the legs attach) without tearing.
                torso_segs = [(r, p0, p1) for r, _pr, p0, p1 in ana["core_segments"] if not r.startswith("head")]
                bname = f"{rig}_body"
                att_data = build_segments_weighted_mesh(rig, l, torso_segs, bind, bone_index)
            else:
                brole = "head" if role == "head" else "chest"
                bname = f"{rig}_{brole}"
                att_data = build_region_attachment(l, bind[bname], math.degrees(world_angle[(rig, brole)]))

            # Swap old sharp-trefoil sprites to clean versions (replaced by `adidas_logo` slot right above)
            if (rig, att_key) in (("jump", "torso_jacket_jump"), ("djump_p2_c", "arm_jump_chest")):
                clean_key = f"{att_key}_clean"
                if clean_key in sprites:
                    att_data["path"] = clean_key

            slots.append({"name": sname, "bone": bname, "attachment": att_key})
            skin_attachments[sname] = {att_key: att_data}
            rig_slots[rig].append((sname, att_key))

            # Insert modified Adidas logo slot immediately above jacket (below near arm / head),
            # sharing exact barycentric bone weights whenever the jacket is a weighted mesh.
            if (rig, att_key) in JACKET_LOGO_SPECS and "adidas_logo" in sprites:
                logo_sname = f"{rig}_s_adidas_logo"
                brole_key = bname[len(rig) + 1:] if bname.startswith(f"{rig}_") else ""
                b_ang_deg = math.degrees(world_angle.get((rig, brole_key), 0.0))
                logo_att_data = build_logo_attachment_on_jacket(
                    l, att_data, bname, b_ang_deg,
                    sprites["adidas_logo"], JACKET_LOGO_SPECS[(rig, att_key)],
                    bind, bones,
                )
                slots.append({"name": logo_sname, "bone": bname, "attachment": "adidas_logo"})
                skin_attachments[logo_sname] = {"adidas_logo": logo_att_data}
                rig_slots[rig].append((logo_sname, "adidas_logo"))

            # Extra secondary attachments for `watermelon` bonus (zero impact on existing clips!)
            if rig == "bag_1" and att_key == "bag_straight" and "watermelon_whole" in sprites:
                wm_layer = {
                    "att": "watermelon_whole",
                    "im": sprites["watermelon_whole"],
                    "tx": 236.0, "ty": 738.0, "rot": -8.0, "sx": 1.0, "sy": 1.0,
                }
                skin_attachments[sname]["watermelon_whole"] = build_region_attachment(
                    wm_layer, bind[bname], math.degrees(world_angle[(rig, "prop_bag")])
                )
            elif rig == "bag_1" and att_key == "face_grin" and "face_scream_wink" in sprites:
                sw_layer = {
                    "att": "face_scream_wink",
                    "im": sprites["face_scream_wink"],
                    "tx": 46.0, "ty": 744.0, "rot": 0.0, "sx": 0.94, "sy": 0.94,
                }
                skin_attachments[sname]["face_scream_wink"] = build_region_attachment(
                    sw_layer, bind[bname], math.degrees(world_angle[(rig, "head")])
                )
            elif rig == "stand" and att_key == "arm_stand_siga" and "arm_stand_nosiga" in sprites:
                # Exact same weighted mesh as `arm_stand_siga`, just pointing to the cigarette-free sprite!
                nosiga_att = copy.deepcopy(att_data)
                nosiga_att["path"] = "arm_stand_nosiga"
                skin_attachments[sname]["arm_stand_nosiga"] = nosiga_att
            elif rig == "stand" and att_key == "face_skeptic":
                head_ang = math.degrees(world_angle[(rig, "head")])
                if "face_look_back" in sprites:
                    flb_layer = {
                        "att": "face_look_back",
                        "im": sprites["face_look_back"],
                        "tx": 128.0, "ty": 714.5, "rot": 0.0, "sx": 1.0, "sy": 1.0,
                    }
                    skin_attachments[sname]["face_look_back"] = build_region_attachment(
                        flb_layer, bind[bname], head_ang
                    )
                if "eyes_squint" in sprites and f"{rig}_cheek" in bind:
                    ck_sname = f"{rig}_s_cheek"
                    ck_bname = f"{rig}_cheek"
                    ck_layer = {
                        "att": "eyes_squint",
                        "im": sprites["eyes_squint"],
                        "tx": 59.0, "ty": 703.0, "rot": 0.0, "sx": 1.0, "sy": 1.0,
                    }
                    slots.append({"name": ck_sname, "bone": ck_bname, "attachment": None})
                    skin_attachments[ck_sname] = {
                        "eyes_squint": build_region_attachment(ck_layer, bind[ck_bname], 0.0)
                    }
                    optional_slots.append(ck_sname)
            elif rig == "run" and att_key == "face_skeptic":
                head_ang = math.degrees(world_angle[(rig, "head")])
                if "face_look_back" in sprites:
                    flb_layer = {
                        "att": "face_look_back",
                        "im": sprites["face_look_back"],
                        "tx": 161.5, "ty": 514.5, "rot": 0.0, "sx": 1.0, "sy": 1.0,
                    }
                    skin_attachments[sname]["face_look_back"] = build_region_attachment(
                        flb_layer, bind[bname], head_ang
                    )
                if "face_pain_grit" in sprites:
                    fpg_layer = {
                        "att": "face_pain_grit",
                        "im": sprites["face_pain_grit"],
                        "tx": 148.0, "ty": 529.5, "rot": 0.0, "sx": 1.0, "sy": 1.0,
                    }
                    skin_attachments[sname]["face_pain_grit"] = build_region_attachment(
                        fpg_layer, bind[bname], head_ang
                    )
                # Insert optional `run_cheek` slot immediately above `face_skeptic` (below `hat_cap`)
                if "eyes_squint" in sprites and f"{rig}_cheek" in bind:
                    ck_sname = f"{rig}_s_cheek"
                    ck_bname = f"{rig}_cheek"
                    ck_layer = {
                        "att": "eyes_squint",
                        "im": sprites["eyes_squint"],
                        "tx": 92.5, "ty": 503.0, "rot": 0.0, "sx": 1.0, "sy": 1.0,
                    }
                    slots.append({"name": ck_sname, "bone": ck_bname, "attachment": None})
                    skin_attachments[ck_sname] = {
                        "eyes_squint": build_region_attachment(ck_layer, bind[ck_bname], 0.0)
                    }
                    optional_slots.append(ck_sname)

        # Optional front-layer watermelon slot on `bag_1` (drawn ABOVE head/face when shoved onto open mouth)
        if rig == "bag_1" and "watermelon_whole" in sprites and f"{rig}_prop_bag" in bind:
            wf_sname = "bag_1_s_wm_front"
            wf_bname = f"{rig}_prop_bag"
            wf_layer = {
                "att": "watermelon_whole",
                "im": sprites["watermelon_whole"],
                "tx": 236.0, "ty": 738.0, "rot": -8.0, "sx": 1.0, "sy": 1.0,
            }
            slots.append({"name": wf_sname, "bone": wf_bname, "attachment": None})
            skin_attachments[wf_sname] = {
                "watermelon_whole": build_region_attachment(
                    wf_layer, bind[wf_bname], math.degrees(world_angle[(rig, "prop_bag")])
                )
            }
            optional_slots.append(wf_sname)

        # Add 5 optional falling watermelon rind slots on top of `stand`
        if rig == "stand":
            rind_cycle = ["wm_rind_1", "wm_rind_2", "wm_rind_3", "wm_rind_2", "wm_rind_1"]
            for ri, r_att in enumerate(rind_cycle, start=1):
                if r_att not in sprites:
                    continue
                rw, rh = sprites[r_att].size
                sname = f"stand_s_wm_rind{ri}"
                bname = f"stand_wm_rind{ri}"
                slots.append({"name": sname, "bone": bname, "attachment": None})
                skin_attachments[sname] = {
                    r_att: {
                        "path": r_att,
                        "x": 0.0, "y": 0.0, "rotation": 0.0,
                        "width": rw, "height": rh, "scaleX": 1.0, "scaleY": 1.0,
                    }
                }
                optional_slots.append(sname)

        # Add 6 single-seed particle slots on top of `seeds_2`
        if rig == "seeds_2":
            seed_png = os.path.join(KEP_DIR, "parts", "named", "seed_single.png")
            if os.path.isfile(seed_png):
                sw, sh = Image.open(seed_png).size
                base_idx = len(poses[rig])
                for pi in range(1, 7):
                    sname = f"{rig}_s{base_idx + pi - 1:02d}_seed_p{pi}"
                    bname = f"{rig}_seed_p{pi}"
                    att_data = {
                        "path": "seed_single",
                        "x": 0.0,
                        "y": 0.0,
                        "rotation": 0.0,
                        "width": sw,
                        "height": sh,
                        "scaleX": 1.0,
                        "scaleY": 1.0,
                    }
                    slots.append({"name": sname, "bone": bname, "attachment": None})
                    skin_attachments[sname] = {"seed_single": att_data}
                    rig_slots[rig].append((sname, "seed_single"))

    # Ensure shared running leg slots draw in exact PSD sandwich order:
    #   *_bedra -> run_phase2 far leg -> run far leg -> *_crotch_fold (`Бедра копия 2`) -> run near leg -> run_phase2 near leg -> shirts/jackets!
    run_leg_idx = next((i for i, s in enumerate(slots) if s["name"].startswith("run_s") and "_leg_" in s["name"]), None)
    if run_leg_idx is not None:
        p2_far_legs = [s for s in slots if s["name"].startswith("run_phase2_s") and "_leg_" in s["name"] and "leg_run_stride" not in s["name"]]
        p2_near_legs = [s for s in slots if s["name"].startswith("run_phase2_s") and "leg_run_stride" in s["name"]]
        crotch_slots = [s for s in slots if s["name"].endswith("_crotch_fold")]
        # 1) Place Phase 2 far leg right before Phase 1 far leg (`run_s01_leg_run_front`)
        if p2_far_legs:
            slots = [s for s in slots if s not in p2_far_legs]
            run_leg_idx = next(i for i, s in enumerate(slots) if s["name"].startswith("run_s") and "_leg_" in s["name"])
            for offset, s in enumerate(p2_far_legs):
                slots.insert(run_leg_idx + offset, s)
        # 2) Place all `*_crotch_fold` (`Бедра копия 2`) BETWEEN far legs and near legs!
        if crotch_slots:
            slots = [s for s in slots if s not in crotch_slots]
            run_far_idx = next(i for i, s in enumerate(slots) if s["name"].startswith("run_s") and "leg_run_front" in s["name"])
            for offset, s in enumerate(crotch_slots):
                slots.insert(run_far_idx + 1 + offset, s)
        # 3) Place Phase 2 near leg (`leg_run_stride`) right AFTER Phase 1 near leg (ABOVE `*_crotch_fold`, BELOW shirts/jackets)
        if p2_near_legs:
            slots = [s for s in slots if s not in p2_near_legs]
            last_run_leg_idx = max(i for i, s in enumerate(slots) if s["name"].startswith("run_s") and "_leg_" in s["name"])
            for offset, s in enumerate(p2_near_legs):
                slots.insert(last_run_leg_idx + 1 + offset, s)
        # 4) Keep all `*_bedra` pelvis slots BELOW both sets of running legs
        bedra_slots = [s for s in slots if s["name"].endswith("_bedra")]
        if bedra_slots:
            slots = [s for s in slots if s not in bedra_slots]
            first_leg_idx = next(
                i for i, s in enumerate(slots)
                if (s["name"].startswith("run_s") or s["name"].startswith("run_phase2_s")) and "_leg_" in s["name"]
            )
            for offset, s in enumerate(bedra_slots):
                slots.insert(first_leg_idx + offset, s)

    # Put `run_fast` far arm (`jacket_sleeve_bent`) on the VERY FARTHEST layer (idx 0),
    # and keep `arm_run_back` + `shirt_run_fast` (`Слой 6`) BELOW the shared running legs
    # (just like in `Cap_Parts_Named1.psd`), while `shirt_run_fast_hem` (`Слой 6 копия`) stays ABOVE the legs!
    rf_far_arm_slots = [s for s in slots if s["name"].startswith("run_fast_s") and s["bone"] == "run_fast_arm_far"]
    if rf_far_arm_slots:
        slots = [s for s in slots if s not in rf_far_arm_slots]
        for offset, s in enumerate(rf_far_arm_slots):
            slots.insert(offset, s)

    rf_behind_legs = [
        s for s in slots
        if s["name"].startswith("run_fast_s") and s.get("attachment") in ("arm_run_back", "shirt_run_fast")
    ]
    if rf_behind_legs:
        slots = [s for s in slots if s not in rf_behind_legs]
        first_leg_idx = next(
            i for i, s in enumerate(slots)
            if (s["name"].startswith("run_s") or s["name"].startswith("run_phase2_s")) and "_leg_" in s["name"]
        )
        for offset, s in enumerate(rf_behind_legs):
            slots.insert(first_leg_idx + offset, s)

    # -----------------------------------------------------------------------
    # Dedicated `car` getaway rig (Lada 2109 + anatomical V3+V2 base & 3 rotating taunts).
    # Features:
    #   - Dedicated `car_kep_breath` bone above torso (preserves geodesic arm mesh weights!)
    #   - Right arm on steering wheel with 2-bone IK (`car_wheel_grip_ik` on `car_chassis`) + geodesic mesh
    #   - 4 swappable aligned heads (`troll`, `kiss`, `tongue`, `gun`) on `car_s_kep_head`
    #   - 4 geodesic-weighted 3-bone noodle left arms (`hang`, `kiss`, `wave`, `gun`) from shared shoulder
    # All slots start with attachment=None and live in `optional_slots`, so existing animations stay 100% untouched.
    # -----------------------------------------------------------------------
    car_layout_p = os.path.join(KEP_DIR, "scripts", "props", "car_parts_v2_layout.json")
    if not os.path.isfile(car_layout_p):
        car_layout_p = os.path.join(KEP_DIR, "car_parts_v2_layout.json")
    if "car_body" in sprites and "car_wheel" in sprites and os.path.isfile(car_layout_p):
        cl = json.load(open(car_layout_p, encoding="utf-8"))
        torso_c = np.array(cl["torso_center"], float)
        neck_p = np.array(cl["neck_pivot"], float)
        sh_l = np.array(cl["arm_l_shoulder"], float)
        arm_r_sh = np.array(cl["arm_r"]["shoulder"], float)
        arm_r_el = np.array(cl["arm_r"]["elbow"], float)
        arm_r_wr = np.array(cl["arm_r"]["wrist"], float)

        def _add_car_bone(bname, parent, wx, wy, ang_deg=0.0, length=40.0, color="ff9944ff", transform=None):
            p_mat = bind[parent]
            p_ang = world_angle.get(("car", parent[4:]), 0.0) if parent.startswith("car_") else 0.0
            q = (np.linalg.inv(p_mat) @ np.array([wx, wy, 1.0]))[:2]
            rel_rot = (ang_deg - math.degrees(p_ang) + 180.0) % 360.0 - 180.0
            b_rec = {
                "name": bname,
                "parent": parent,
                "x": round(float(q[0]), 4),
                "y": round(float(q[1]), 4),
                "rotation": round(float(rel_rot), 4),
                "length": round(float(length), 2),
                "color": color,
            }
            if transform:
                b_rec["transform"] = transform
            bones.append(b_rec)
            bind[bname] = mat_rad(wx, wy, math.radians(ang_deg))
            if bname != "car":
                world_angle[("car", bname[4:])] = math.radians(ang_deg)

        # Core car & chassis hierarchy
        _add_car_bone("car", "root", 0.0, 0.0, 0.0, 80.0, "ff9944ff")
        _add_car_bone("car_shadow", "car", 0.0, 10.0, 0.0, 40.0, "888888ff")
        for ei in range(1, 5):
            _add_car_bone(f"car_exhaust_{ei}", "car", -575.0, 78.0, 0.0, 40.0, "ccccccff")
        _add_car_bone("car_wheel_rear", "car", -383.68, 77.86, 0.0, 65.0, "44ccffff")
        _add_car_bone("car_wheel_front", "car", 356.64, 77.86, 0.0, 65.0, "44ccffff")
        _add_car_bone("car_chassis", "car", 0.0, 77.86, 0.0, 120.0, "ff5544ff")

        # 10 world-space 2D cartoon smoke puff bones parented directly to `root`
        # (decoupled from `car` & `car_chassis` so emitted smoke drifts in world coordinates and NEVER tilts with car pitch!)
        for pi in range(1, 11):
            _add_car_bone(f"car_puff_{pi}", "root", 0.0, 0.0, 0.0, 40.0, "ccccccff")

        # Steering wheel grip IK target anchored rigidly to `car_chassis`!
        _add_car_bone("car_wheel_grip_ik", "car_chassis", arm_r_wr[0], arm_r_wr[1], 0.0, 24.0, "ff5588ff")

        # Breath parent -> Torso -> Head
        _add_car_bone("car_kep_breath", "car_chassis", torso_c[0], torso_c[1] - 42.0, 0.0, 45.0, "88ee88ff")
        _add_car_bone("car_kep_torso", "car_kep_breath", torso_c[0], torso_c[1], 0.0, 65.0, "66dd77ff")
        _add_car_bone("car_kep_head", "car_kep_torso", neck_p[0], neck_p[1], 0.0, 95.0, "ffdd55ff")

        # Right arm (2-bone chain shoulder -> elbow -> wrist + 2-bone IK locked to steering wheel!)
        ar_a1 = math.degrees(math.atan2(arm_r_el[1] - arm_r_sh[1], arm_r_el[0] - arm_r_sh[0]))
        ar_l1 = max(12.0, float(np.linalg.norm(arm_r_el - arm_r_sh)))
        ar_a2 = math.degrees(math.atan2(arm_r_wr[1] - arm_r_el[1], arm_r_wr[0] - arm_r_el[0]))
        ar_l2 = max(12.0, float(np.linalg.norm(arm_r_wr - arm_r_el)))
        _add_car_bone("car_arm_r", "car_kep_torso", arm_r_sh[0], arm_r_sh[1], ar_a1, ar_l1, "55bbffff")
        _add_car_bone("car_arm_r_lower", "car_arm_r", arm_r_el[0], arm_r_el[1], ar_a2, ar_l2, "55bbffff")

        rel_ar_bend = (ar_a2 - ar_a1 + 180.0) % 360.0 - 180.0
        ik_constraints.append({
            "name": "car_arm_r_ik_c",
            "order": constraint_order,
            "bones": ["car_arm_r", "car_arm_r_lower"],
            "target": "car_wheel_grip_ik",
            "bendPositive": bool(rel_ar_bend >= 0.0),
            "mix": 1,
            "softness": 0,
            "compress": False,
            "stretch": False,
        })
        constraint_order += 1

        # 4 3-bone chains for viewer-left arm (hang, kiss, wave, gun) — split cleanly at elbow into 2 separate meshes!
        arm_l_tags = ["hang", "kiss", "wave", "gun"]
        arm_l_segs = {}
        for tag in arm_l_tags:
            if tag not in cl["arm_l_variants"]:
                continue
            av = cl["arm_l_variants"][tag]
            if av["upper_att"] not in sprites or av["fore_att"] not in sprites:
                continue
            pts = [np.array(p, float) for p in av["joints"]]
            p0, p1, p2, p3 = pts[0], pts[1], pts[2], pts[3]
            a1 = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
            l1 = max(10.0, float(np.linalg.norm(p1 - p0)))
            a2 = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
            l2 = max(10.0, float(np.linalg.norm(p2 - p1)))
            a3 = math.degrees(math.atan2(p3[1] - p2[1], p3[0] - p2[0]))
            l3 = max(10.0, float(np.linalg.norm(p3 - p2)))

            r1, r2, r3 = f"arm_l_{tag}", f"arm_l_{tag}_lower", f"arm_l_{tag}_hand"
            _add_car_bone(f"car_{r1}", "car_kep_torso", p0[0], p0[1], a1, l1, "66aaffff")
            # `noScale` on elbow bone so upper-arm midpoint foreshortening (`scaleX`) tracks elbow
            # cleanly with ZERO non-uniform shear bleeding into the forearm & hand meshes!
            _add_car_bone(f"car_{r2}", f"car_{r1}", p1[0], p1[1], a2, l2, "66aaffff", transform="noScale")
            _add_car_bone(f"car_{r3}", f"car_{r2}", p2[0], p2[1], a3, l3, "66aaffff")
            arm_l_segs[tag] = [(r1, p0, p1), (r2, p1, p2), (r3, p2, p3)]

        # Refresh bone_index so geodesic mesh builder sees all newly added `car_*` bones!
        bone_index = {b["name"]: i for i, b in enumerate(bones)}

        def _car_region(att_name, lx, ly, sx=1.0, sy=1.0, rot=0.0):
            w_px, h_px = sprites[att_name].size
            return {
                "path": att_name,
                "x": round(float(lx), 3),
                "y": round(float(ly), 3),
                "rotation": round(float(rot), 3),
                "width": w_px,
                "height": h_px,
                "scaleX": round(float(sx), 4),
                "scaleY": round(float(sy), 4),
            }

        def _add_car_slot(sname, bname, att_dict):
            slots.append({"name": sname, "bone": bname, "attachment": None})
            skin_attachments[sname] = att_dict
            optional_slots.append(sname)

        def _build_car_grid_mesh(layer, segs, step_px=11):
            """100% mathematically hole-free regular quad-grid geodesic mesh for concave cartoon hands & arms!
            Every grid cell touching dilated alpha > 4 emits 2 clean triangles -> ZERO dropped triangles on splayed fingers!
            First segment may be `kep_torso` so the shoulder socket stays sewn tightly to the torso at all angles."""
            im = layer["im"]
            w_px, h_px = im.size
            alpha = np.array(im)[:, :, 3]
            m_dil = cv2.dilate((alpha > 6).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0

            xs = list(range(0, w_px, step_px))
            if xs[-1] != w_px:
                xs.append(w_px)
            ys = list(range(0, h_px, step_px))
            if ys[-1] != h_px:
                ys.append(h_px)

            # Determine active cells (any cell containing dilated opaque pixels)
            nx, ny = len(xs) - 1, len(ys) - 1
            active_cells = []
            used_grid_pts = {}
            pts = []

            def _get_vid(gx, gy):
                key = (gx, gy)
                if key not in used_grid_pts:
                    used_grid_pts[key] = len(pts)
                    pts.append((float(xs[gx]), float(ys[gy])))
                return used_grid_pts[key]

            tris = []
            for gy in range(ny):
                y0, y1 = ys[gy], ys[gy + 1]
                for gx in range(nx):
                    x0, x1 = xs[gx], xs[gx + 1]
                    if np.any(m_dil[y0:y1, x0:x1]):
                        v00 = _get_vid(gx, gy)
                        v10 = _get_vid(gx + 1, gy)
                        v01 = _get_vid(gx, gy + 1)
                        v11 = _get_vid(gx + 1, gy + 1)
                        tris.append([v00, v10, v11])
                        tris.append([v00, v11, v01])

            # Geodesic distance fields inside alpha mask from each bone segment
            names, sources = [], []
            for brole, p0, p1 in segs:
                q0 = np.asarray(spine_to_local_px(layer, p0[0], p0[1]), float)
                q1 = np.asarray(spine_to_local_px(layer, p1[0], p1[1]), float)
                names.append(f"car_{brole}")
                sources.append([[q0, q1]])

            mask_geo = (alpha > 8)
            if not np.any(mask_geo):
                mask_geo = np.ones((h_px, w_px), bool)
            dists = geodesic(mask_geo, sources)
            _, (ny_i, nx_i) = distance_transform_edt(~mask_geo, return_indices=True)

            # Sharp transition sigma (~22% of segment length) so shoulder stays welded & fingers stay rigid!
            sigma = max(14.0, min(w_px, h_px) * 0.16)
            uvs = []
            vertices = []
            for qx, qy in pts:
                uvs.extend([round(qx / w_px, 5), round(qy / h_px, 5)])
                ix = min(w_px - 1, max(0, int(round(qx))))
                iy = min(h_px - 1, max(0, int(round(qy))))
                yy_s, xx_s = int(ny_i[iy, ix]), int(nx_i[iy, ix])
                dv = np.array([d[yy_s, xx_s] for d in dists], dtype=float)
                dv = np.where(np.isfinite(dv), dv, 1e6)
                dmin = float(dv.min())
                w_raw = np.exp(-((dv - dmin) / sigma) ** 2)
                w_raw[w_raw < 0.03] = 0.0
                if w_raw.sum() <= 0:
                    w_raw[int(np.argmin(dv))] = 1.0
                w_norm = w_raw / w_raw.sum()

                sp_pt = local_px_to_spine(layer, qx, qy)
                nz = [i for i, wt in enumerate(w_norm) if wt > 0.005]
                vertices.append(len(nz))
                for i_b in nz:
                    bn = names[i_b]
                    q_loc = (np.linalg.inv(bind[bn]) @ np.r_[sp_pt, 1.0])[:2]
                    vertices.extend([
                        bone_index[bn],
                        round(float(q_loc[0]), 3),
                        round(float(q_loc[1]), 3),
                        round(float(w_norm[i_b]), 4),
                    ])

            return {
                "type": "mesh",
                "path": layer["att"],
                "uvs": uvs,
                "triangles": [i for tri in tris for i in tri],
                "vertices": vertices,
                "hull": 0,
                "width": w_px,
                "height": h_px,
            }

        # Exact Z-ORDER SANDWICH (bottom -> top):
        # 1. Shadow, exhaust puffs
        for sname, bname, att_name, lx, ly in [
            ("car_s_shadow", "car_shadow", "car_shadow", 0.0, 0.0),
            ("car_s_exhaust_4", "car_exhaust_4", "fx_exhaust_2", 0.0, 0.0),
            ("car_s_exhaust_3", "car_exhaust_3", "fx_exhaust_1", 0.0, 0.0),
            ("car_s_exhaust_2", "car_exhaust_2", "fx_exhaust_2", 0.0, 0.0),
            ("car_s_exhaust_1", "car_exhaust_1", "fx_exhaust_1", 0.0, 0.0),
        ]:
            if att_name in sprites:
                _add_car_slot(sname, bname, {att_name: _car_region(att_name, lx, ly)})

        # 1A. 10 WORLD-SPACE TRANSLUCENT VOLUMETRIC 2D SMOKE PUFFS (Variants A/B/C x 12, parented to `root`!)
        if "fx_smoke_a_01" in sprites:
            puff_atts = {
                f"fx_smoke_{vtag}_{si + 1:02d}": _car_region(f"fx_smoke_{vtag}_{si + 1:02d}", 0.0, 0.0)
                for vtag in ("a", "b", "c")
                for si in range(12)
                if f"fx_smoke_{vtag}_{si + 1:02d}" in sprites
            }
            if puff_atts:
                for pi in range(1, 11):
                    _add_car_slot(f"car_s_puff_{pi}", f"car_puff_{pi}", puff_atts)

        # 1B. DARK SHADED UNDERBODY, WHEEL WELLS & SUSPENSION STRUTS (BEHIND spinning wheels!)
        if "car_underbody" in sprites and "underbody_center" in cl:
            uc = cl["underbody_center"]
            _add_car_slot("car_s_underbody", "car_chassis", {
                "car_underbody": _car_region("car_underbody", uc[0], uc[1] - 77.86)
            })

        # 1C. Spinning wheels (IN FRONT of dark wheel wells/struts, BEHIND `car_body` red fenders!)
        for sname, bname, att_name in [
            ("car_s_wheel_rear", "car_wheel_rear", "car_wheel"),
            ("car_s_wheel_front", "car_wheel_front", "car_wheel"),
        ]:
            if att_name in sprites:
                _add_car_slot(sname, bname, {att_name: _car_region(att_name, 0.0, 0.0)})

        # 2. FAR PASSENGER WINDOW + INTERIOR CABIN BACKGROUND (BEHIND far right arm & torso!)
        if "car_interior_bg" in sprites and "interior_bg_center" in cl:
            ic = cl["interior_bg_center"]
            _add_car_slot("car_s_interior_bg", "car_chassis", {
                "car_interior_bg": _car_region("car_interior_bg", ic[0], ic[1] - 77.86)
            })

        # 3. FAR RIGHT ARM on steering wheel (IN FRONT of far window, BEHIND `car_body` window frame & A-pillar!)
        if "car_kep_arm_r" in sprites:
            ar_c = cl["arm_r"]["center"]
            ar_layer = {
                "att": "car_kep_arm_r", "im": sprites["car_kep_arm_r"],
                "tx": ar_c[0], "ty": ar_c[1], "rot": 0.0, "sx": 1.0, "sy": 1.0,
            }
            ar_torso_in = np.array([arm_r_sh[0] - 18.0, arm_r_sh[1]])
            ar_mesh = _build_car_grid_mesh(
                ar_layer,
                [("kep_torso", ar_torso_in, arm_r_sh), ("arm_r", arm_r_sh, arm_r_el), ("arm_r_lower", arm_r_el, arm_r_wr)],
                step_px=10,
            )
            _add_car_slot("car_s_arm_r", "car_arm_r", {"car_kep_arm_r": ar_mesh})

        # 4. PRECISION-CUT CAR BODY (transparent driver window -> B-pillar sits BEHIND torso so left shoulder is UNCLIPPED!)
        if "car_body" in sprites:
            _add_car_slot("car_s_body", "car_chassis", {
                "car_body": _car_region("car_body", 0.0, 127.89)
            })

        # 5. COMPLETE GENERATED HOLE-FREE TORSO (IN FRONT of B-pillar so left shoulder sticks freely out of window!)
        if "car_kep_torso_v2" in sprites:
            torso_path = "car_kep_torso_v2_clean" if "car_kep_torso_v2_clean" in sprites else "car_kep_torso_v2"
            torso_reg = _car_region("car_kep_torso_v2", 0.0, 0.0)
            torso_reg["path"] = torso_path
            _add_car_slot("car_s_kep_torso", "car_kep_torso", {
                "car_kep_torso_v2": torso_reg
            })
            if "adidas_logo" in sprites and torso_path == "car_kep_torso_v2_clean":
                lw_c, lh_c = sprites["adidas_logo"].size
                _add_car_slot("car_s_adidas_logo", "car_kep_torso", {
                    "adidas_logo": _car_region(
                        "adidas_logo",
                        -20.5, -20.0,
                        sx=round(26.0 / max(1.0, lw_c - 4.0), 4),
                        sy=round(20.0 / max(1.0, lh_c - 4.0), 4),
                        rot=10.0,
                    )
                })

        # 5B. DOOR SILL OVERLAY (tucks lower chest/waist cleanly inside the red door below the window rubber!)
        if "car_door_sill" in sprites and "door_sill_center" in cl:
            sc_pt = cl["door_sill_center"]
            _add_car_slot("car_s_door_sill", "car_chassis", {
                "car_door_sill": _car_region("car_door_sill", sc_pt[0], sc_pt[1] - 77.86)
            })

        # 6. Swappable Head slot (4 aligned emotions leaning out of open window!)
        head_atts = {}
        for hname, hoff in cl["heads"].items():
            if hname in sprites:
                head_atts[hname] = _car_region(hname, hoff[0], hoff[1])
        if head_atts:
            _add_car_slot("car_s_kep_head", "car_kep_head", head_atts)

        # 7. Four 2-PIECE ELBOW-SPLIT viewer-left arms OUTSIDE red door:
        #    - `upper` (shoulder->elbow): sewn to `car_kep_torso` + `arm_l_{tag}` ONLY (no elbow-crook webbing!)
        #    - `fore`  (elbow->wrist->hand): `arm_l_{tag}_lower` + `arm_l_{tag}_hand` ONLY (pivots cleanly at elbow!)
        for tag in arm_l_tags:
            if tag not in arm_l_segs:
                continue
            av = cl["arm_l_variants"][tag]
            u_att, f_att = av["upper_att"], av["fore_att"]
            if u_att not in sprites or f_att not in sprites:
                continue
            (r1, p0, p1), (r2, p1_b, p2), (r3, p2_b, p3) = arm_l_segs[tag]

            # Upper arm (for `wave`, use crisp RegionAttachment so Canvas2D never draws mesh grid seams)
            uc = av["upper_center"]
            u_layer = {
                "att": u_att, "im": sprites[u_att],
                "tx": uc[0], "ty": uc[1], "rot": 0.0, "sx": 1.0, "sy": 1.0,
            }
            if tag == "wave":
                u_att_data = build_region_attachment(
                    u_layer, bind[f"car_{r1}"], math.degrees(world_angle[("car", r1)])
                )
            else:
                sh_seam_in = np.array([p0[0] + 22.0, p0[1]])
                u_att_data = _build_car_grid_mesh(u_layer, [("kep_torso", sh_seam_in, p0), (r1, p0, p1)], step_px=10)
            _add_car_slot(f"car_s_arm_l_{tag}_upper", f"car_{r1}", {u_att: u_att_data})

            # Forearm + hand: if `hand_att` exists (clean 5-finger `wave` split), draw `hand` behind `fore`
            # sleeve+cuff as pure RegionAttachments (0 triangles -> 0 Canvas2D mesh seams & 0 wrist distortion!)
            fc = av["fore_center"]
            f_layer = {
                "att": f_att, "im": sprites[f_att],
                "tx": fc[0], "ty": fc[1], "rot": 0.0, "sx": 1.0, "sy": 1.0,
            }
            h_att = av.get("hand_att")
            if h_att and h_att in sprites and "hand_center" in av:
                hc = av["hand_center"]
                h_layer = {
                    "att": h_att, "im": sprites[h_att],
                    "tx": hc[0], "ty": hc[1], "rot": 0.0, "sx": 1.0, "sy": 1.0,
                }
                h_reg = build_region_attachment(
                    h_layer, bind[f"car_{r3}"], math.degrees(world_angle[("car", r3)])
                )
                _add_car_slot(f"car_s_arm_l_{tag}_hand", f"car_{r3}", {h_att: h_reg})
                f_reg = build_region_attachment(
                    f_layer, bind[f"car_{r2}"], math.degrees(world_angle[("car", r2)])
                )
                _add_car_slot(f"car_s_arm_l_{tag}_fore", f"car_{r2}", {f_att: f_reg})
            else:
                f_mesh = _build_car_grid_mesh(f_layer, [(r2, p1_b, p2), (r3, p2_b, p3)], step_px=10)
                _add_car_slot(f"car_s_arm_l_{tag}_fore", f"car_{r2}", {f_att: f_mesh})

    return {
        "bones": bones,
        "slots": slots,
        "ik": ik_constraints,
        "transform": transform_constraints,
        "skin_attachments": skin_attachments,
        "rig_slots": rig_slots,
        "optional_slots": optional_slots,
        "layout": layout,
        "bind": bind,
        "world_angle": world_angle,
    }


def make_static_car_pose_anim(skel, car_anim=None):
    """Static key pose clip `pose_car`: shows the anatomical V3+V2 base pose inside the Lada 2109
    plus a crisp frozen world-space cartoon smoke trail matching t=0.0 of `car`."""
    slots_tl = {}
    bones_tl = {}
    for _r, slist in skel["rig_slots"].items():
        for sname, _att_key in slist:
            slots_tl[sname] = {"attachment": [{"time": 0, "name": None}]}
    car_show = {
        "car_s_shadow": "car_shadow",
        "car_s_underbody": "car_underbody",
        "car_s_wheel_rear": "car_wheel",
        "car_s_wheel_front": "car_wheel",
        "car_s_interior_bg": "car_interior_bg",
        "car_s_arm_r": "car_kep_arm_r",
        "car_s_body": "car_body",
        "car_s_kep_torso": "car_kep_torso_v2",
        "car_s_adidas_logo": "adidas_logo",
        "car_s_door_sill": "car_door_sill",
        "car_s_kep_head": "car_kep_head_troll",
        "car_s_arm_l_hang_upper": "car_kep_arm_l_hang_upper",
        "car_s_arm_l_hang_fore": "car_kep_arm_l_hang_fore",
    }
    for sname in skel.get("optional_slots", []):
        slots_tl[sname] = {"attachment": [{"time": 0, "name": car_show.get(sname)}]}
    # Copy t=0.0 world-space cartoon puff transforms & attachments from `car` clip if available
    if car_anim:
        for pi in range(1, 11):
            bname = f"car_puff_{pi}"
            sname = f"car_s_puff_{pi}"
            if bname in car_anim.get("bones", {}):
                bt = car_anim["bones"][bname]
                b_pose = {}
                for k in ("translate", "rotate", "scale"):
                    if bt.get(k):
                        k0 = dict(bt[k][0])
                        k0["time"] = 0
                        k0.pop("curve", None)
                        b_pose[k] = [k0]
                if b_pose:
                    bones_tl[bname] = b_pose
            for sname in (f"car_s_puff_sh_{pi}", f"car_s_puff_{pi}"):
                if sname in car_anim.get("slots", {}):
                    st = car_anim["slots"][sname]
                    s_pose = {}
                    if st.get("attachment"):
                        a0 = dict(st["attachment"][0])
                        a0["time"] = 0
                        s_pose["attachment"] = [a0]
                    if st.get("color"):
                        c0 = dict(st["color"][0])
                        c0["time"] = 0
                        c0.pop("curve", None)
                        s_pose["color"] = [c0]
                    if s_pose:
                        slots_tl[sname] = s_pose
    return {"bones": bones_tl, "slots": slots_tl}


def make_static_pose_anim(rig, skel):
    """Static key pose clip `pose_<rig>`: shows only `rig` centered at x=0."""
    bones_tl = {}
    for r, lx in skel["layout"].items():
        if r == rig:
            bones_tl[r] = {"translate": [{"time": 0, "x": -lx, "y": 0}]}
    slots_tl = {}
    for r, slist in skel["rig_slots"].items():
        for sname, att_key in slist:
            show = (r == rig) and (att_key != "seed_single")
            slots_tl[sname] = {"attachment": [{"time": 0, "name": att_key if show else None}]}
    for sname in skel.get("optional_slots", []):
        slots_tl[sname] = {"attachment": [{"time": 0, "name": None}]}
    return {"bones": bones_tl, "slots": slots_tl}


def main():
    sprites, regions = load_atlas()
    ensure_crotch_atlas_regions(sprites, regions)
    poses = extract_poses_from_backup(sprites)
    anatomies = {p: build_pose_anatomy(p, layers) for p, layers in poses.items()}
    apply_rig_overrides(anatomies)
    render_bone_qa_sheet(poses, anatomies)

    skel = build_skeleton(poses, anatomies, sprites)
    print(f"Built anatomical skeleton: {len(skel['bones'])} bones, {len(skel['slots'])} slots across {len(poses)} rigs")

    from kep_animations import build_all_animations

    animations = {}
    # 1. Playable skeletal animations (13 clips)
    playable = build_all_animations(skel, anatomies)
    animations.update(playable)
    # 2. Static key poses (`pose_<name>`, 21 clips + `pose_car`)
    for p in poses:
        animations[f"pose_{p}"] = make_static_pose_anim(p, skel)
    if "car_body" in sprites:
        animations["pose_car"] = make_static_car_pose_anim(skel, car_anim=playable.get("car"))

    out = {
        "skeleton": {
            "hash": "kep_anatomical_v2",
            "spine": "3.8.75",
            "x": -350,
            "y": 0,
            "width": 700,
            "height": 1100,
            "images": "./parts/named/",
        },
        "bones": skel["bones"],
        "slots": skel["slots"],
        "ik": skel["ik"],
        "transform": skel["transform"],
        "skins": [{"name": "default", "attachments": skel["skin_attachments"]}],
        "animations": animations,
    }
    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Wrote: {OUT_JSON} ({len(playable)} animations + {len(poses)} key poses)")


if __name__ == "__main__":
    main()
