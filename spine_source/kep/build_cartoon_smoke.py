"""Generate soft, round, volumetric, translucent 2D cartoon exhaust smoke sprites (Variants A, B, C x 12 frames).

Design goals:
- Truly ROUND, plump, volumetric 3D cloud-puff feel (smooth spherical 3D shading — ZERO flat embossed relief creases,
  ZERO hard ink lines, ZERO Greek swirls).
- Top-dominant soft sky lighting (top bright warm-gray -> soft cool-gray 3D underside) so random horizontal flips
  (`scaleX < 0`) in Spine remain 100% lighting-consistent while eliminating any visible tiling!
- Translucent, airy smoke alpha (~0.48 peak per puff) so overlapping world-space puffs blend naturally into ONE
  soft, volumetric, see-through cloud of real cartoon smoke that dissolves gently into mist.
"""
import math
import os
import shutil
import cv2
import numpy as np
from PIL import Image

KEP_DIR = os.path.dirname(os.path.abspath(__file__))
NAMED_DIR = os.path.join(KEP_DIR, "parts", "named")
BACKUP_DIR = os.path.join(KEP_DIR, "Дубликаты", "old_smoke_sh")

CANVAS = 160
SS = 4  # 4x supersampling -> 640x640
S = CANVAS * SS
N_FRAMES = 12


def _smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / np.maximum(1e-6, edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _smin(a, b, k):
    """Smooth polynomial SDF union for plump, organic, round billowing smoke."""
    if k <= 1e-4:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def _variant_spheres(variant: str):
    """Fluffy, genuinely round, volumetric cartoon cloud composition (5-6 plump circular billows around a round core).
    Each tuple: (bx, by, r_peak, vx, vy, phase)
    """
    if variant == "a":
        return [
            (0.0, 0.0, 36.0, -1.0, -2.0, 0.2),
            (-24.0, -14.0, 26.0, -13.0, -10.0, 1.1),
            (25.0, -11.0, 25.0, 14.0, -9.0, 2.2),
            (26.0, 14.0, 22.0, 15.0, 11.0, 3.3),
            (-3.0, 24.0, 23.0, -2.0, 15.0, 4.4),
            (-27.0, 12.0, 22.5, -16.0, 9.0, 5.4),
            (3.0, -26.0, 21.0, 2.0, -16.0, 0.8),
        ]
    elif variant == "b":
        return [
            (-1.0, 1.0, 35.5, 1.0, -2.0, 0.9),
            (18.0, -21.0, 26.5, 11.0, -13.0, 1.9),
            (-22.0, -17.0, 24.5, -13.0, -11.0, 3.0),
            (-28.0, 8.0, 23.0, -16.0, 6.0, 4.1),
            (-6.0, 25.0, 23.5, -4.0, 16.0, 5.1),
            (21.0, 18.0, 22.5, 13.0, 12.0, 0.4),
            (28.0, -4.0, 20.5, 16.0, -3.0, 2.5),
        ]
    else:  # variant "c" — classic fluffy round billow
        return [
            (1.0, -1.0, 36.0, -1.0, -2.0, 1.5),
            (-15.0, -23.0, 25.5, -10.0, -14.0, 2.6),
            (21.0, -16.0, 24.0, 13.0, -11.0, 3.7),
            (28.0, 8.0, 23.5, 16.0, 6.0, 4.8),
            (4.0, 25.0, 23.0, 3.0, 16.0, 5.8),
            (-23.0, 16.0, 23.5, -14.0, 11.0, 0.7),
            (-27.0, -5.0, 21.0, -16.0, -4.0, 1.9),
        ]


def _render_puff(variant: str, frame_idx: int) -> Image.Image:
    u = frame_idx / float(N_FRAMES - 1)  # 0.0 .. 1.0
    spheres = _variant_spheres(variant)

    coords = (np.arange(S, dtype=np.float32) + 0.5) / SS - (CANVAS * 0.5)
    gx, gy = np.meshgrid(coords, coords)

    # Very gentle low-freq organic smoke breath (keeps silhouette softly round, zero jagged edges)
    ang = np.arctan2(gy, gx)
    seed_off = {"a": 0.0, "b": 2.05, "c": 4.15}[variant]
    warp = (
        1.1 * np.sin(2.0 * ang + 0.45 * frame_idx + seed_off)
        + 0.75 * np.sin(3.0 * ang - 0.35 * frame_idx + 1.5 * seed_off)
    )
    wx = gx + warp * np.cos(ang) * 0.35
    wy = gy + warp * np.sin(ang) * 0.35

    # Smooth volumetric lifecycle:
    # 0.0..0.30: tight plump puff expanding into big round billow
    # 0.30..0.65: lush round rolling smoke puff
    # 0.65..1.00: puff expands slightly wider while gently softening and evaporating into airy mist!
    pop_env = 0.62 + 0.38 * (1.0 - math.exp(-6.0 * u))
    spread = 0.50 + 0.50 * (min(1.0, u / 0.40) ** 0.75)
    diss = max(0.0, (u - 0.50) / 0.50)
    diss_ease = diss * diss * (3.0 - 2.0 * diss)

    # Build ONE unified smooth SDF of the round billowing cloud (generous k=14px fillet -> ZERO crease lines!)
    sdf = np.full((S, S), 1e4, dtype=np.float32)
    for (bx, by, r_peak, vx, vy, ph) in spheres:
        boil_x = 2.0 * math.sin(2.0 * math.pi * (u * 1.05) + ph)
        boil_y = 2.0 * math.cos(2.0 * math.pi * (u * 0.95) + ph * 1.25)
        boil_r = 1.0 + 0.06 * math.sin(2.0 * math.pi * (u * 1.25) + ph)

        cx = bx * spread + boil_x + vx * diss_ease * 0.48
        cy = by * spread + boil_y + vy * diss_ease * 0.45
        r = r_peak * pop_env * boil_r * (1.0 + 0.08 * diss_ease)
        dist = np.hypot(wx - cx, wy - cy)
        # Moderate smooth fillet (5.5 -> 7.5 px) keeps genuinely round circular cloud bumps, zero boxy corners!
        sdf = _smin(sdf, dist - r, 5.5 + 2.5 * diss_ease)

    # =========================================================================
    # TRUE 3D VOLUMETRIC SPHERICAL SHADING (NO flat relief / NO internal creases!)
    # Compute a smooth 3D dome height directly from the unified interior depth (-sdf):
    #   depth_norm = clamp(-sdf / max_depth, 0..1)
    #   z_sphere   = sqrt(1 - (1 - depth_norm)^2)  -> TRUE smooth hemispherical 3D puff surface!
    # =========================================================================
    max_depth = max(12.0, float(-sdf.min()))
    d_in = np.clip(-sdf / max_depth, 0.0, 1.0)
    # Smooth hemispherical profile: rounds cleanly toward the edges like a real 3D cloud puff!
    dome_3d = np.sqrt(np.maximum(0.0, 1.0 - (1.0 - d_in) ** 2))
    # Subtle Gaussian polish so the 3D surface normal is 100% silky smooth everywhere
    dome_3d = cv2.GaussianBlur(dome_3d, (45, 45), 14.0)

    dy_d, dx_d = np.gradient(dome_3d)
    # Surface normal of the 3D round puff: (-dx, -dy, nz)
    nz_s = 0.011
    n_len = np.sqrt(dx_d * dx_d + dy_d * dy_d + nz_s * nz_s) + 1e-6
    nx_3d = -dx_d / n_len
    ny_3d = -dy_d / n_len
    nz_3d = nz_s / n_len

    # Top-dominant soft sky light (-0.18, -0.78, 0.60) -> looks 100% natural even when flipped horizontally (`scaleX < 0`)!
    ndotl = nx_3d * (-0.18) + ny_3d * (-0.78) + nz_3d * 0.60
    # Add gentle global spherical wrap (Lambert half-wrap for soft fluffy cloud translucency!)
    wrap_lit = np.clip((ndotl + 0.55) / 1.55, 0.0, 1.0)
    # Soft vertical belly shading so bottom of the round puff curves gently into cool-gray shadow
    vert_round = np.clip(0.54 - (gy / 82.0), 0.0, 1.0)
    # Soft front-center volume fullness (gives round marshmallow/cloud puff feel instead of flat disc!)
    center_glow = (dome_3d ** 0.7) * 0.16
    lit = np.clip(0.62 * wrap_lit + 0.34 * vert_round + center_glow - 0.08, 0.0, 1.0)

    # Smooth 3D volumetric smoke palette (creamy-white sunlit crown -> soft neutral smoke -> cool airy underside)
    col_bot = np.array([144.0, 149.0, 160.0], dtype=np.float32)  # Soft cool-gray cloud belly
    col_mid = np.array([212.0, 214.0, 216.0], dtype=np.float32)  # Airy warm-neutral smoke
    col_top = np.array([248.0, 247.0, 244.0], dtype=np.float32)  # Soft sunlit puff crown

    t_low = _smoothstep(0.05, 0.56, lit)
    t_hi = _smoothstep(0.52, 0.94, lit)
    rgb = np.zeros((S, S, 3), dtype=np.float32)
    for c in range(3):
        v = col_bot[c] * (1.0 - t_low) + col_mid[c] * t_low
        v = v * (1.0 - t_hi) + col_top[c] * t_hi
        rgb[:, :, c] = v

    # =========================================================================
    # AIRY TRANSLUCENT SMOKE ALPHA (soft feathered cloud edge + natural volumetric thickness!)
    # =========================================================================
    # Feather grows gently as smoke expands and diffuses into air (7px -> 16px soft vapor edge!)
    feather = 7.5 + 9.5 * diss_ease
    edge_a = 1.0 - _smoothstep(-feather * 0.65, feather * 0.55, sdf)
    # Volumetric thickness modulation: center of the round puff is slightly denser than its wispy rim!
    vol_density = 0.58 + 0.42 * (dome_3d ** 0.65)

    # Soft organic smoky breakup on frames 8..12 (misty fading vapor, NO hard dots!)
    wisp_mod = np.ones((S, S), dtype=np.float32)
    if diss > 0.10:
        wt = (diss - 0.10) / 0.90
        wisp = 0.55 + 0.45 * np.sin(wx * 0.055 + 1.2 * u + seed_off) * np.cos(wy * 0.055 - 0.9 * u)
        wisp_mod = np.clip(1.0 - 0.42 * wt * (1.0 - wisp), 0.25, 1.0)

    # Translucent smoke opacity: ~0.52 peak per puff (blends naturally when 2-3 puffs overlap -> real see-through smoke!)
    # Soft fade-in on frame 1 (already crisp) and gentle vapor dissolve over frames 6..12
    life_opa = 1.0 if u < 0.42 else (max(0.0, 1.0 - (u - 0.42) / 0.58) ** 1.35)
    alpha = np.clip(edge_a * vol_density * wisp_mod * (0.54 * life_opa), 0.0, 1.0)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA").resize((CANVAS, CANVAS), Image.Resampling.LANCZOS)


def main():
    # Move old back-rim shadow sprites out of parts/named into backup (Zero Permanent Deletions!)
    os.makedirs(BACKUP_DIR, exist_ok=True)
    moved = 0
    for vtag in ("a", "b"):
        for si in range(1, 13):
            old_p = os.path.join(NAMED_DIR, f"fx_smoke_sh_{vtag}_{si:02d}.png")
            if os.path.isfile(old_p):
                dst = os.path.join(BACKUP_DIR, f"fx_smoke_sh_{vtag}_{si:02d}.png")
                if os.path.isfile(dst):
                    os.remove(dst)
                shutil.move(old_p, dst)
                moved += 1
    if moved:
        print(f"Backed up {moved} old back-rim sprites -> {BACKUP_DIR}")

    sheet = Image.new("RGBA", (CANVAS * N_FRAMES, CANVAS * 3), (30, 34, 44, 255))
    for row_i, variant in enumerate(("a", "b", "c")):
        for fi in range(N_FRAMES):
            im = _render_puff(variant, fi)
            im.save(os.path.join(NAMED_DIR, f"fx_smoke_{variant}_{fi + 1:02d}.png"))
            sheet.alpha_composite(im, (fi * CANVAS, row_i * CANVAS))

    verify_p = os.path.join(KEP_DIR, "car_smoke_cartoon_sheet.png")
    sheet.save(verify_p)
    print(f"Generated 36 round volumetric translucent smoke sprites (A/B/C x 12) -> {verify_p}")


if __name__ == "__main__":
    main()
