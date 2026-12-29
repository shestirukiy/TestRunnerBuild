"""All 10 playable skeletal animations for Kep (Gopnik Runner) in Spine 3.8.75 format.

Features:
- `idle`: relaxed breathing, squash & stretch, gentle sway, cigarette hand flick.
- `run`: 2-rig stride (`run` <-> `run_phase2`) swapping at max leg stretch / passing,
  with ballistic hop, ground squash, flight stretch, and head/chest inertia.
- `run_fast`: high-energy pumping sprint with both arms & legs swinging in contrapposto.
- `run_police`: panicked run keeping `run_police` head/torso while swapping legs
  (`run_police` <-> `run_phase2`) at passing, with anxious head glances.
- `damage`: sharp hit recoil, violent squash, pain tremor/shiver, recovery,
  with 2-phase running legs (`damage` <-> `run_phase2`).
- `crouch`: classic gopnik squat ("на кортах") breathing bounce & head bob.
- `jump`: full jump + triple double-jump combo sequence:
  `run` (jump-modified launch, like Cocos `GopJumpAnim`) ->
  1st djump (`jump` coil -> `djump_p2_a` kick pose) ->
  2nd djump (`djump_p1_a` coil -> `djump_p2_b` vertical stretch pose) ->
  3rd djump (`djump_p1_b` tuck coil -> `djump_p2_c` flying kick) -> `run` (landing).
- `glide`: floating parachute-jacket glide with billowing dome & dangling wind-blown legs.
- `seeds`: combined seeds + muscle power-up sequence bookended by canonical `run` cycles:
  `run` -> `seeds_1` (show cone) -> `seeds_2` (squeeze cone, Popeye seed arc into mouth) ->
  `seeds_3` (combat stance, 5 cheek chews + subtle arm bob) -> `muscle` (double-bicep flex) -> `run`.
- `bag`: 3-rig sequence bookended by canonical `run` cycles:
  `run` -> `bag_1` -> `bag_2` -> `bag_3` -> `run`.
"""
import copy
import math
import numpy as np


def _smooth_curve():
    return {"curve": 0.35, "c2": 0.0, "c3": 0.65, "c4": 1.0}


def _step_curve():
    return {"curve": "stepped"}


def _bone_exists(skel, bname):
    return bname in skel["bind"]


def _parent_angle_rad(skel, rig, role):
    """World angle (radians) of the parent of `<rig>_<role>`."""
    bname = f"{rig}_{role}" if role else rig
    b = next((x for x in skel["bones"] if x["name"] == bname), None)
    if not b or b.get("parent") in (None, "root", rig):
        return 0.0
    pname = b["parent"]
    prole = pname[len(rig) + 1:]
    return skel["world_angle"].get((rig, prole), 0.0)


def set_keys(anim, skel, rig, role, kind, rows, smooth=True):
    """Add Spine bone timeline keys for `<rig>_<role>` (or `<rig>` if role is None).
    rows: list of (time, angle) for 'rotate', or (time, x, y) for 'translate'/'scale'.
    Translate (x, y) is authored in WORLD space and auto-converted to parent-local space!
    """
    bname = f"{rig}_{role}" if role else rig
    if bname != "root" and not _bone_exists(skel, bname):
        return
    pa = _parent_angle_rad(skel, rig, role) if kind == "translate" and role else 0.0
    ca, sa = math.cos(pa), math.sin(pa)
    tl = []
    for idx, row in enumerate(rows):
        t = round(float(row[0]), 4)
        k = {"time": t}
        if kind == "rotate":
            k["angle"] = round(float(row[1]), 3)
        elif kind == "translate":
            wx, wy = float(row[1]), float(row[2])
            lx = ca * wx + sa * wy
            ly = -sa * wx + ca * wy
            k["x"] = round(lx, 3)
            k["y"] = round(ly, 3)
        elif kind == "scale":
            k["x"] = round(float(row[1]), 4)
            k["y"] = round(float(row[2]), 4)
        if smooth and idx < len(rows) - 1:
            k.update(_smooth_curve())
        tl.append(k)
    anim["bones"].setdefault(bname, {})[kind] = tl

    # Split-bone auto-follow: if `<rig>_<role>_part2` (and `_part3`, ...) exist (from spine_viewer splitFrom)
    # and weren't explicitly keyed yet, distribute rotation smoothly across all segments.
    if kind == "rotate" and role:
        split_names = []
        idx_part = 2
        while True:
            cand = f"{rig}_{role}_part{idx_part}"
            if _bone_exists(skel, cand) and "rotate" not in anim["bones"].get(cand, {}):
                split_names.append(cand)
                idx_part += 1
            else:
                break
        if split_names:
            n_seg = 1 + len(split_names)
            share = 1.15 / n_seg
            for k in tl:
                k["angle"] = round(k["angle"] * share, 3)
            for sname in split_names:
                p_tl = []
                for idx, row in enumerate(rows):
                    k = {"time": round(float(row[0]), 4), "angle": round(float(row[1]) * share, 3)}
                    if smooth and idx < len(rows) - 1:
                        k.update(_smooth_curve())
                    p_tl.append(k)
                anim["bones"].setdefault(sname, {})["rotate"] = p_tl

    # Rubber-hose ("макаронина") auto-follow: if this is a `_lower` rotation on a 3-bone noodle limb
    # and the 3rd joint (`_hand` / `_foot`) exists and wasn't explicitly keyed yet, distribute
    # smooth curvature into the 3rd joint automatically!
    if kind == "rotate" and role and role.endswith("_lower"):
        base_limb = role[:-6]
        tip_role = f"{base_limb}_hand" if base_limb.startswith("arm") else f"{base_limb}_foot"
        tip_bname = f"{rig}_{tip_role}"
        if _bone_exists(skel, tip_bname) and "rotate" not in anim["bones"].get(tip_bname, {}):
            tip_tl = []
            for idx, row in enumerate(rows):
                k = {"time": round(float(row[0]), 4), "angle": round(float(row[1]) * 0.65, 3)}
                if smooth and idx < len(rows) - 1:
                    k.update(_smooth_curve())
                tip_tl.append(k)
            anim["bones"].setdefault(tip_bname, {})["rotate"] = tip_tl


def init_slots_hidden(skel, active_rigs=()):
    """Create slot attachment timelines hiding all rigs not in active_rigs at t=0."""
    slots_tl = {}
    active_set = set(active_rigs)
    for r, slist in skel["rig_slots"].items():
        for sname, att_key in slist:
            slots_tl[sname] = {"attachment": [{"time": 0, "name": att_key if r in active_set else None}]}
    for sname in skel.get("optional_slots", []):
        slots_tl[sname] = {"attachment": [{"time": 0, "name": None}]}
    return slots_tl


def center_rig(anim, skel, rig, offset_x=0.0, offset_y=0.0):
    """Position `<rig>` at world (offset_x, offset_y) by cancelling its Setup layout X."""
    lx = skel["layout"][rig]
    anim["bones"].setdefault(rig, {})["translate"] = [{"time": 0, "x": round(-lx + offset_x, 3), "y": round(offset_y, 3)}]


def rig_pelvis(anatomies, rig):
    return anatomies[rig]["pivots"]["body"]


def rig_feet_anchor(anatomies, rig):
    """Midpoint of leg_near and leg_far feet (works identically whether shin is split or not)."""
    ana = anatomies[rig]
    tips = []
    for cname in ("leg_near", "leg_far"):
        segs = ana["chain_segments"].get(cname)
        if segs:
            # Last segment is `*_foot` (use foot tip so rigs sharing `legs_stand_alt` align to 0.0 px
            # regardless of shin `splitFrom` splits).
            tips.append(segs[-1][2])
    if tips:
        return sum(tips) / len(tips)
    return ana["pivots"]["body"]


def rig_head(anatomies, rig):
    return anatomies[rig]["pivots"]["head"]


def add_sampled_curve(anim, skel, rig, role, kind, duration, n_samples, fn, smooth=False):
    """Sample a continuous periodic function fn(u) for u in [0, 1] into n_samples+1 keyframes."""
    rows = []
    for i in range(n_samples + 1):
        u = i / n_samples
        t = u * duration
        val = fn(u)
        if kind == "rotate":
            rows.append((t, val))
        else:
            rows.append((t, val[0], val[1]))
    set_keys(anim, skel, rig, role, kind, rows, smooth=smooth)


# ---------------------------------------------------------------------------
# 1. IDLE (2.40 s, loop, rig: stand)
# ---------------------------------------------------------------------------
def build_idle(skel, anatomies):
    T = 3.60
    rig = "stand"
    anim = {"bones": {}, "slots": init_slots_hidden(skel, [rig])}
    fa = rig_feet_anchor(anatomies, rig)
    center_rig(anim, skel, rig, float(-fa[0]), 0.0)

    N = 24
    # Gentle breathing bob & cool sway (feet locked to ground via 2-bone IK + foot lock;
    # keep body y <= 0 and no body scale so IK knees bend naturally with zero foot sliding)
    add_sampled_curve(anim, skel, rig, "body", "translate", T, N,
                      lambda u: (3.5 * math.sin(2 * math.pi * u), -6.5 * (1 - math.cos(4 * math.pi * u)) * 0.5))
    add_sampled_curve(anim, skel, rig, "body", "rotate", T, N,
                      lambda u: 1.2 * math.sin(2 * math.pi * u))

    # Chest breathes with slight phase lag (volume-preserving squash & stretch here)
    add_sampled_curve(anim, skel, rig, "chest", "rotate", T, N,
                      lambda u: 1.6 * math.sin(2 * math.pi * u - 0.45))
    add_sampled_curve(anim, skel, rig, "chest", "scale", T, N,
                      lambda u: (1.0 + 0.016 * math.sin(4 * math.pi * u) - 0.010 * math.cos(4 * math.pi * u - 0.3),
                                 1.0 - 0.018 * math.sin(4 * math.pi * u) + 0.020 * math.cos(4 * math.pi * u - 0.3)))

    # Head stays calm with only a very subtle breathing tilt
    add_sampled_curve(anim, skel, rig, "head", "rotate", T, N,
                      lambda u: 1.0 * math.sin(2 * math.pi * u - 0.9) + 0.35 * math.sin(4 * math.pi * u - 0.5))

    # Cigarette arm (arm_far) relaxes & flicks ash subtly (slight downward rest bias clears chin)
    add_sampled_curve(anim, skel, rig, "arm_far", "rotate", T, N,
                      lambda u: 5.0 * math.sin(2 * math.pi * u - 0.3))
    add_sampled_curve(anim, skel, rig, "arm_far_lower", "rotate", T, N,
                      lambda u: -7.0 + 6.5 * math.sin(2 * math.pi * u - 0.8) + 3.0 * math.sin(4 * math.pi * u))
    add_sampled_curve(anim, skel, rig, "arm_far_hand", "rotate", T, N,
                      lambda u: 8.0 * math.sin(4 * math.pi * u - 0.6))
    return anim


# ---------------------------------------------------------------------------
# Helper: 2-rig stride engine (used by run, run_fast, run_police, damage)
# Principle from Boxy (`run_two_rigs.py`):
# - Upper body stays on `upper_rig` continuously (never swapped).
# - Only legs swap between `run` (phase 1) and `run_phase2` (phase 2) at passing.
# - Meet-halfway FK solver: at both swap instants (t=0 and t=T/2), every bone
#   in each physical leg chain (`leg_far`<->`leg_far`, `leg_near`<->`leg_near`)
#   is brought to the exact midpoint world position & angle between the two rigs,
#   so both rigs share equal distortion (~50/50) and zero jump at the swap, while
#   returning to 0% correction at each rig's drawn pose (window midpoint u=0.5).
# ---------------------------------------------------------------------------
def _mat2d(x, y, deg):
    c = math.cos(math.radians(deg))
    s = math.sin(math.radians(deg))
    return np.array([[c, -s, x], [s, c, y], [0.0, 0.0, 1.0]], dtype=float)


def _wrap_deg(a):
    return (a + 180.0) % 360.0 - 180.0


def _circ_mean_deg(a, b):
    return a + _wrap_deg(b - a) * 0.5


def _mat_pos(M):
    return M[:2, 2]


def _mat_angle(M):
    return math.degrees(math.atan2(M[1, 0], M[0, 0]))


def _smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def _leg_chain_roles(skel, rig, base_leg):
    """Return ordered list of role names (without `<rig>_` prefix) for a leg chain."""
    prefix = f"{rig}_{base_leg}"
    chain = []
    cur = prefix
    bones_by_parent = {}
    for b in skel["bones"]:
        bones_by_parent.setdefault(b.get("parent"), []).append(b["name"])
    while _bone_exists(skel, cur):
        chain.append(cur[len(rig) + 1:])
        children = [c for c in bones_by_parent.get(cur, []) if c.startswith(prefix)]
        if not children:
            break
        cur = children[0]
    return chain


def _apply_meet_halfway_legs(anim, skel, anatomies, r_leg1, r_leg2, T, off2,
                             leg_amp=62.0, knee_amp=26.0,
                             near_hip_dx=-30.0, far_hip_dx=14.0, far_hip_dy=4.0, n_steps=12):
    """Animate `r_leg1` (visible [0, T/2)) and `r_leg2` (visible [T/2, T))
    with exact meet-halfway FK matching at both swap instants (t=0 and t=T/2).
    - `near_hip_dx` / `far_hip_dx` (world px) position hips at passing (0 at drawn pose u=0.5).
    - At each passing swap, the backward-moving (stance) leg plants with a horizontal foot
      on the ground, while the forward-moving (swing) leg folds its knee and lifts higher.
    """
    half = T * 0.5
    bones = {b["name"]: b for b in skel["bones"]}
    rigs = (r_leg1, r_leg2)
    chains = {
        r: {
            "leg_far": _leg_chain_roles(skel, r, "leg_far"),
            "leg_near": _leg_chain_roles(skel, r, "leg_near"),
        }
        for r in rigs
    }
    shown = {r_leg1: (0.0, 0.0), r_leg2: (float(off2[0]), float(off2[1]))}

    def world_to_body_local(rig, wx, wy):
        pa = math.radians(bones[f"{rig}_body"].get("rotation", 0.0))
        ca, sa = math.cos(pa), math.sin(pa)
        return (ca * wx + sa * wy, -sa * wx + ca * wy)

    # Base symmetric stride deltas before meet-halfway correction:
    # u = 0 and u = 1 are passing poses (c = 1); u = 0.5 is the drawn pose (c = 0).
    # In `run`:        leg_far is FORWARD -> swings back (-leg_amp*c), leg_near is BACKWARD -> swings fwd (+leg_amp*c).
    # In `run_phase2`: leg_far is BACKWARD -> swings fwd (+leg_amp*c), leg_near is FORWARD -> swings back (-leg_amp*c).
    def base_window(rig, u):
        c = 0.5 * (1.0 + math.cos(2.0 * math.pi * u))
        # Passing weights: w0 peaks at u=0 (start swap), w1 peaks at u=1 (end swap), both 0 at u=0.5
        w0 = _smoothstep(1.0 - u / 0.5) if u < 0.5 else 0.0
        w1 = _smoothstep((u - 0.5) / 0.5) if u > 0.5 else 0.0
        # Forward-swinging leg folds its knee across the whole swing through passing
        fold_first = math.sin(math.pi * (u / 0.5)) if u < 0.5 else 0.0
        fold_second = math.sin(math.pi * ((u - 0.5) / 0.5)) if u > 0.5 else 0.0
        d = {}
        # Asymmetric hip placement at passing: leg_near left (-30px under pocket), leg_far tucked right & up under shirt.
        # In `run_phase2` (`r_leg2`), give `leg_far` extra rightward shift on forward swing (w1) so its upper thigh
        # emerges cleanly past the groin/`bedra` at t=0.70..0.84 instead of lagging behind the near leg.
        tr_near = world_to_body_local(rig, near_hip_dx * c, 0.0)
        far_dx_eff = far_hip_dx * c + ((18.0 * w1 + 28.0 * fold_second) if rig == r_leg2 else 0.0)
        tr_far = world_to_body_local(rig, far_dx_eff, far_hip_dy * c)
        if rig == r_leg1:
            # At u=0 (t=0):   leg_far swings FORWARD (lifted), leg_near is STANCE (horizontal foot)
            # At u=1 (t=T/2): leg_far is STANCE (horizontal foot), leg_near swings FORWARD (lifted)
            swing_far, stance_far = w0, w1
            swing_near, stance_near = w1, w0
            d["leg_far"] = {"rotate": -leg_amp * c + 12.0 * swing_far, "translate": tr_far}
            d["leg_near"] = {"rotate": leg_amp * c + 12.0 * swing_near, "translate": tr_near}
            f_far, f_near = fold_first, fold_second
        else:
            # At u=0 (t=T/2): leg_near swings FORWARD (lifted), leg_far is STANCE (horizontal foot)
            # At u=1 (t=T):   leg_near is STANCE (horizontal foot), leg_far swings FORWARD (lifted)
            swing_near, stance_near = w0, w1
            swing_far, stance_far = w1, w0
            d["leg_far"] = {"rotate": leg_amp * c + 12.0 * swing_far, "translate": tr_far}
            d["leg_near"] = {"rotate": -leg_amp * c + 12.0 * swing_near, "translate": tr_near}
            f_near, f_far = fold_first, fold_second

        for base_leg, fold, sw, st in (
            ("leg_far", f_far, swing_far, stance_far),
            ("leg_near", f_near, swing_near, stance_near),
        ):
            ch = chains[rig][base_leg]
            # Swing leg bends knee more at passing so foot clears ground; stance leg straightens slightly.
            # Keep upper-thigh bend (ch[1]) gentler and shift more bend into the actual knee (ch[2])
            # so the upper thigh of `leg_run_stride` never pinches narrow at t=0.42..0.50.
            if len(ch) >= 2:
                d[ch[1]] = {"rotate": -knee_amp * 0.42 * fold - 14.0 * sw + 10.0 * st}
            if len(ch) >= 3:
                d[ch[2]] = {"rotate": -knee_amp * 0.42 * fold - 24.0 * sw + 8.0 * st}
            if len(ch) >= 4:
                # Stance foot levels horizontally on the ground; swing foot stays relaxed
                d[ch[3]] = {"rotate": knee_amp * 0.35 * fold + 28.0 * st}
        return d

    def fk_rig(rig, deltas):
        sx, sy = shown[rig]
        Wd = {rig: _mat2d(sx, sy, 0.0)}
        for b in skel["bones"]:
            n = b["name"]
            if b.get("parent") not in Wd:
                continue
            role = n[len(rig) + 1:]
            dd = deltas.get(role, {})
            tx, ty = dd.get("translate", (0.0, 0.0))
            rot = dd.get("rotate", 0.0)
            Wd[n] = Wd[b["parent"]] @ _mat2d(
                b.get("x", 0.0) + tx,
                b.get("y", 0.0) + ty,
                b.get("rotation", 0.0) + rot,
            )
        return Wd

    def solve_swap(ra, ua, rb, ub):
        """Compute local (translate, rotate) corrections for `ra` at `ua` and `rb` at `ub`
        so every joint of `leg_far` and `leg_near` meets at the exact midpoint (50/50 distortion)."""
        da, db = base_window(ra, ua), base_window(rb, ub)
        Wa, Wb = fk_rig(ra, da), fk_rig(rb, db)
        ca, cb = {}, {}

        for base_leg in ("leg_far", "leg_near"):
            chain_a = chains[ra][base_leg]
            chain_b = chains[rb][base_leg]
            target_parent = {}
            for role_a, role_b in zip(chain_a, chain_b):
                Ma = Wa[f"{ra}_{role_a}"]
                Mb = Wb[f"{rb}_{role_b}"]
                P = (_mat_pos(Ma) + _mat_pos(Mb)) * 0.5
                A = _circ_mean_deg(_mat_angle(Ma), _mat_angle(Mb))

                for rig, role, Wx, dx, out in (
                    (ra, role_a, Wa, da, ca),
                    (rb, role_b, Wb, db, cb),
                ):
                    bname = f"{rig}_{role}"
                    b = bones[bname]
                    parent = b["parent"]
                    pw = target_parent.get((rig, parent), Wx[parent])
                    cur = dx.get(role, {})
                    cur_t = cur.get("translate", (0.0, 0.0))
                    cur_r = cur.get("rotate", 0.0)
                    local_p = np.linalg.inv(pw) @ np.array([P[0], P[1], 1.0])
                    out[role] = {
                        "translate": (
                            float(local_p[0] - b.get("x", 0.0) - cur_t[0]),
                            float(local_p[1] - b.get("y", 0.0) - cur_t[1]),
                        ),
                        "rotate": float(_wrap_deg(A - _mat_angle(pw) - b.get("rotation", 0.0) - cur_r)),
                    }
                    target_parent[(rig, bname)] = _mat2d(P[0], P[1], A)
        return ca, cb

    # Swap 1 at t = T/2: r_leg1(u=1) -> r_leg2(u=0)
    s1_a, s1_b = solve_swap(r_leg1, 1.0, r_leg2, 0.0)
    # Swap 2 at t = 0 / T: r_leg2(u=1) -> r_leg1(u=0)
    s2_b, s2_a = solve_swap(r_leg2, 1.0, r_leg1, 0.0)
    corr_map = {r_leg1: (s2_a, s1_a), r_leg2: (s1_b, s2_b)}

    def eval_corrected(rig, u):
        d = {k: dict(v) for k, v in base_window(rig, u).items()}
        c0, c1 = corr_map[rig]
        ws = _smoothstep(1.0 - u / 0.5) if u < 0.5 else 0.0
        we = _smoothstep((u - 0.5) / 0.5) if u > 0.5 else 0.0
        for c, w in ((c0, ws), (c1, we)):
            if w <= 0.0:
                continue
            for role, kinds in c.items():
                dd = d.setdefault(role, {})
                if "rotate" in kinds:
                    dd["rotate"] = dd.get("rotate", 0.0) + w * kinds["rotate"]
                if "translate" in kinds:
                    t0 = dd.get("translate", (0.0, 0.0))
                    tv = kinds["translate"]
                    dd["translate"] = (t0[0] + w * tv[0], t0[1] + w * tv[1])
        return d

    # Write explicit bone timelines directly (bypassing split/noodle auto-follow)
    for k, rig in enumerate(rigs):
        t0 = k * half
        samples = [(i / n_steps, eval_corrected(rig, i / n_steps)) for i in range(n_steps + 1)]
        all_roles = chains[rig]["leg_far"] + chains[rig]["leg_near"]
        for role in all_roles:
            bname = f"{rig}_{role}"
            rot_keys = []
            tr_keys = []
            for u, d in samples:
                t = round(t0 + u * half, 4)
                dd = d.get(role, {})
                rot_keys.append({"time": t, "angle": round(float(dd.get("rotate", 0.0)), 3)})
                tx, ty = dd.get("translate", (0.0, 0.0))
                tr_keys.append({"time": t, "x": round(float(tx), 3), "y": round(float(ty), 3)})
            if k == 0:
                # r_leg1 hidden on [half, T]: close loop cleanly at T
                rot_keys.append(dict(rot_keys[0], time=round(T, 4)))
                tr_keys.append(dict(tr_keys[0], time=round(T, 4)))
            else:
                # r_leg2 hidden on [0, half]: hold start pose from t=0 (matches loop end at T)
                rot_keys.insert(0, dict(rot_keys[-1], time=0.0))
                tr_keys.insert(0, dict(tr_keys[-1], time=0.0))
            btl = anim["bones"].setdefault(bname, {})
            btl["rotate"] = rot_keys
            btl["translate"] = tr_keys


def _eased_cos(phi, ease_mix=0.65):
    """Cosine wave with extra cubic ease-in/ease-out at peaks & troughs (direction reversals),
    so turnarounds feel soft and inertial instead of snappy."""
    s = 0.5 * (1.0 - math.cos(phi))
    e = s * s * (3.0 - 2.0 * s)
    b = (1.0 - ease_mix) * s + ease_mix * e
    return 1.0 - 2.0 * b


def _apply_boxy_run_hop(anim, T, char_px=756.0, com_y=470.0, char_m=1.0, hop_scale=1.8,
                        contact=0.26, squash=0.095, stretch=0.06, n_per_step=32):
    """Boxy in-game ballistic hop + Disney squash & stretch on `root`
    (ported from `run_hop.py` + `boxy-mascot-b1-c1/src/config.ts` `HERO.hopScale = 1.8`):
    - Ground contact (`contact` share of a step, centered on the rig swap u=0):
      cushioned C2 `sin^2` squash about the feet (`pivot=0`) with soft turnaround.
    - Ballistic air arc (`H = hop_scale * g * T_air^2 / 8`):
      smooth takeoff/landing ramp (no velocity kink at contact) + fuller parabolic apex
      (`(4f(1-f))^0.85`) for natural hang-time after pushing off the planted foot.
    - Volume-preserving stretch (`sx = 1/sy`) pivoted at center of mass in air.
    """
    step = T * 0.5
    g = 9.81 * char_px / char_m
    t_air = (1.0 - contact) * step
    H = hop_scale * g * (t_air ** 2) / 8.0
    c = contact * 0.5

    def hop(u):
        if u < c or u > 1.0 - c:
            p = ((u + c) % 1.0) / (2.0 * c)
            s2 = math.sin(math.pi * p) ** 2
            # Soft cushioned contact dip & squash with C2 turnaround
            return -5.0 * s2, 1.0 - squash * s2, 0.0
        f = (u - c) / (1.0 - 2.0 * c)
        # Smooth takeoff & landing blend + floaty apex hang
        parab = max(0.0, 4.0 * f * (1.0 - f))
        edge = _smoothstep(f / 0.14) * _smoothstep((1.0 - f) / 0.14)
        y = H * (parab ** 0.85) * (0.25 + 0.75 * edge)
        ramp = _smoothstep(min(f, 1.0 - f) / 0.16)
        sy = 1.0 + ramp * (
            stretch * (1.0 - 2.0 * f) ** 2 if f < 0.5 else 0.45 * stretch * (2.0 * f - 1.0) ** 2
        )
        pivot = com_y * min(1.0, y / (0.35 * H)) if H > 1e-4 else 0.0
        return y, sy, pivot

    tr, sc = [], []
    for w in range(2):
        for i in range(n_per_step + (1 if w == 1 else 0)):
            u = i / n_per_step
            t = round((w + u) * step, 4)
            y, sy, pivot = hop(u % 1.0)
            y_root = y + pivot * (1.0 - sy)
            tr.append({"time": t, "x": 0.0, "y": round(y_root, 3)})
            sc.append({"time": t, "x": round(1.0 / sy, 4), "y": round(sy, 4)})
    anim["bones"]["root"] = {"translate": tr, "scale": sc}


RUN_BASE_T = 0.84
# Vertical lift (px) applied to `run` & `run`-family rigs so their stance shoe sole at
# ground contact (t=0, T/2, T) lands right on y = 0.0 — identical to `idle`, `crouch`,
# `seeds_1..3`, `muscle`, and `bag_1..3` (zero vertical jump across transitions!).
RUN_GROUND_LIFT = 204.0


def _scale_timeline_times(tl_dict, time_scale):
    """Deep-copy a Spine bone or slot timeline dict, scaling all keyframe timestamps."""
    out = copy.deepcopy(tl_dict)
    for keys in out.values():
        if isinstance(keys, list):
            for k in keys:
                if "time" in k:
                    k["time"] = round(float(k["time"]) * time_scale, 4)
    return out


def _attach_legs_from_run(anim, run_anim, skel, anatomies, upper_rig, T, T_run=RUN_BASE_T):
    """Single source of truth for running legs:
    Clone ALL leg bone timelines (`run_leg_*`, `run_phase2_leg_*`) and leg slot timelines
    directly from the canonical `run` animation (re-timed by `T / T_run`), and attach them
    underneath `upper_rig` (`run_fast`, `run_police`, `damage`).
    """
    r_leg1, r_leg2 = "run", "run_phase2"
    time_scale = T / float(T_run)

    # Align shared legs to upper_rig hips
    leg1_dx = -1.5 if upper_rig == "run_fast" else 0.0
    upper_dy = -10.0 if upper_rig == "run_fast" else 0.0
    p1, p2 = rig_pelvis(anatomies, r_leg1), rig_pelvis(anatomies, r_leg2)
    off2 = p1 - p2

    center_rig(anim, skel, upper_rig, 0.0, upper_dy + RUN_GROUND_LIFT)
    if r_leg1 != upper_rig:
        center_rig(anim, skel, r_leg1, leg1_dx, RUN_GROUND_LIFT)
    center_rig(anim, skel, r_leg2, float(off2[0]) + leg1_dx, float(off2[1]) + RUN_GROUND_LIFT)

    # Keep upper-body slots of `upper_rig` continuously visible; hide its duplicate leg slots
    for sname, att in skel["rig_slots"][upper_rig]:
        if "_leg_" not in sname:
            anim["slots"][sname] = {"attachment": [{"time": 0.0, "name": att}]}

    # Clone canonical leg slot timelines from `run_anim`
    for sname, s_tl in run_anim.get("slots", {}).items():
        if (sname.startswith(f"{r_leg1}_s") or sname.startswith(f"{r_leg2}_s")) and "_leg_" in sname:
            anim["slots"][sname] = _scale_timeline_times(s_tl, time_scale)

    # Clone canonical leg bone timelines from `run_anim`
    leg_prefixes = (f"{r_leg1}_leg_", f"{r_leg2}_leg_")
    for bname, b_tl in run_anim.get("bones", {}).items():
        if bname.startswith(leg_prefixes):
            anim["bones"][bname] = _scale_timeline_times(b_tl, time_scale)

    sync_rigs = [upper_rig]
    for r in (r_leg1, r_leg2):
        if r not in sync_rigs:
            sync_rigs.append(r)
    return sync_rigs


def _setup_shared_running_legs(anim, skel, anatomies, upper_rig, T, leg_amp=62.0, knee_amp=26.0, n_steps=12):
    """Attach ONE shared 2-phase running legs skeleton (`run` phase 1 <-> `run_phase2` phase 2)
    underneath any upper-body rig (`run`, `run_fast`, `run_police`, `damage`).
    Upper body of `upper_rig` stays continuously visible (never swapped).
    Returns the deduplicated list of rigs whose `body` must move in sync.
    """
    half = T * 0.5
    r_leg1, r_leg2 = "run", "run_phase2"

    # Align shared legs to upper_rig hips
    leg1_dx = -1.5 if upper_rig == "run_fast" else 0.0
    upper_dy = -10.0 if upper_rig == "run_fast" else 0.0
    p1, p2 = rig_pelvis(anatomies, r_leg1), rig_pelvis(anatomies, r_leg2)
    off2 = p1 - p2

    center_rig(anim, skel, upper_rig, 0.0, upper_dy + RUN_GROUND_LIFT)
    if r_leg1 != upper_rig:
        center_rig(anim, skel, r_leg1, leg1_dx, RUN_GROUND_LIFT)
    center_rig(anim, skel, r_leg2, float(off2[0]) + leg1_dx, float(off2[1]) + RUN_GROUND_LIFT)

    # Upper body slots of `upper_rig` stay continuously visible; hide its duplicate leg slots
    for sname, att in skel["rig_slots"][upper_rig]:
        if "_leg_" not in sname:
            anim["slots"][sname] = {"attachment": [{"time": 0.0, "name": att}]}

    # Shared phase-1 legs (`run`) visible [0, half), phase-2 legs (`run_phase2`) visible [half, T)
    for sname, att in skel["rig_slots"][r_leg1]:
        if "_leg_" in sname:
            anim["slots"][sname] = {"attachment": [
                {"time": 0.0, "name": att},
                {"time": round(half, 4), "name": None},
                {"time": round(T, 4), "name": att},
            ]}
    for sname, att in skel["rig_slots"][r_leg2]:
        if "_leg_" in sname:
            anim["slots"][sname] = {"attachment": [
                {"time": 0.0, "name": None},
                {"time": round(half, 4), "name": att},
                {"time": round(T, 4), "name": None},
            ]}

    # Exact meet-halfway FK stride on both leg chains (`leg_far` and `leg_near`)
    _apply_meet_halfway_legs(anim, skel, anatomies, r_leg1, r_leg2, T, off2,
                             leg_amp=leg_amp, knee_amp=knee_amp, n_steps=n_steps)

    sync_rigs = [upper_rig]
    for r in (r_leg1, r_leg2):
        if r not in sync_rigs:
            sync_rigs.append(r)
    return sync_rigs


# ---------------------------------------------------------------------------
# 2. RUN (0.73 s, loop — 40% slower than 0.52s, with pelvis->chest->head spring inertia)
# ---------------------------------------------------------------------------
def _apply_spine_inertia_wave(anim, skel, rig, sync_rigs, T,
                              pelvis_rot=4.5, chest_rot=9.5, head_nod=4.8,
                              chest_lean=-6.0, head_bias=1.0, n_samples=32, apply_body=True):
    """Readable overlapping inertial spring wave driven by the spine (`body` + `chest`),
    while `head` is solved in WORLD space as a pure minimum-jerk harmonic wave so its
    direction reversals are completely smooth with zero snap.
    """
    bd_rot, bd_tr = [], []
    ch_rot, ch_sc = [], []
    hd_rot, hd_tr = [], []
    for i in range(n_samples + 1):
        u = i / n_samples
        t = u * T
        w = 4.0 * math.pi * u  # 2 steps per stride cycle
        # Gentle ease on spine (soft turnarounds without steep mid-swing whip)
        b_a = -2.0 - pelvis_rot * _eased_cos(w - 0.25, 0.35)
        c_a = chest_lean - chest_rot * _eased_cos(w - 0.80, 0.40)
        spine_sum = (b_a if apply_body else 0.0) + c_a

        # Pure minimum-jerk harmonic for WORLD head angle -> silky-smooth turnaround, zero snap!
        head_world = head_bias - head_nod * math.cos(w - 1.35) + 0.8 * math.sin(2.0 * math.pi * u)
        h_a = head_world - spine_sum

        bd_rot.append((t, b_a))
        bd_tr.append((t, 0.0, -7.5 * _eased_cos(w - 0.25, 0.35)))
        ch_rot.append((t, c_a))
        c_sq = _eased_cos(w - 0.70, 0.40)
        ch_sc.append((t, 1.0 + 0.042 * c_sq, 1.0 - 0.048 * c_sq))
        hd_rot.append((t, h_a))
        hd_tr.append((t, 0.0, -6.0 * math.cos(w - 1.25)))

    if apply_body:
        for r in sync_rigs:
            set_keys(anim, skel, r, "body", "rotate", bd_rot, smooth=False)
            set_keys(anim, skel, r, "body", "translate", bd_tr, smooth=False)
    set_keys(anim, skel, rig, "chest", "rotate", ch_rot, smooth=False)
    set_keys(anim, skel, rig, "chest", "scale", ch_sc, smooth=False)
    set_keys(anim, skel, rig, "head", "rotate", hd_rot, smooth=False)
    set_keys(anim, skel, rig, "head", "translate", hd_tr, smooth=False)


def build_run(skel, anatomies):
    T = RUN_BASE_T
    rig = "run"
    anim = {"bones": {}, "slots": init_slots_hidden(skel, [])}
    sync_rigs = _setup_shared_running_legs(anim, skel, anatomies, rig, T, leg_amp=64.0, knee_amp=26.0, n_steps=12)
    _apply_boxy_run_hop(anim, T, char_px=756.0, com_y=470.0, char_m=1.80, contact=0.25, squash=0.135, stretch=0.075)
    _apply_spine_inertia_wave(anim, skel, rig, sync_rigs, T,
                              pelvis_rot=4.0, chest_rot=9.5, head_nod=4.8,
                              chest_lean=-5.5, head_bias=1.0)
    return anim


# ---------------------------------------------------------------------------
# 3. RUN_FAST (0.84 s, loop, upper `run_fast` + legs cloned from `run`)
# ---------------------------------------------------------------------------
def build_run_fast(skel, anatomies, run_anim=None):
    T = RUN_BASE_T
    rig = "run_fast"
    if run_anim is None:
        run_anim = build_run(skel, anatomies)
    anim = {"bones": {}, "slots": init_slots_hidden(skel, [])}
    sync_rigs = _attach_legs_from_run(anim, run_anim, skel, anatomies, rig, T)
    _apply_boxy_run_hop(anim, T, char_px=756.0, com_y=470.0, char_m=1.75, contact=0.22, squash=0.145, stretch=0.085)
    _apply_spine_inertia_wave(anim, skel, rig, sync_rigs, T,
                              pelvis_rot=5.0, chest_rot=10.5, head_nod=5.2,
                              chest_lean=-9.5, head_bias=2.0)

    # Wide, sweeping athletic arm swing in world space (compensated for chest pitch),
    # matching the artist's dynamic sprint reference pose at u = 0.75 (near arm flung
    # far back with open elbow, far arm pumping up in front of chin) and mirroring
    # cleanly in contrapposto at u = 0.25:
    #   u = 0.25 (leg_far forward, leg_near back) -> arm_near forward (-52 deg), arm_far back (-174 deg).
    #   u = 0.75 (leg_near forward, leg_far back) -> arm_near back (-182 deg), arm_far forward (-46 deg).
    bones_map = {b["name"]: b for b in skel["bones"]}
    chest_bind_world = math.degrees(skel["world_angle"].get((rig, "chest"), 0.0))
    an_bind = bones_map[f"{rig}_arm_near"].get("rotation", 0.0)
    anl_bind = _wrap_deg(bones_map[f"{rig}_arm_near_lower"].get("rotation", 0.0))
    anl2_bind = _wrap_deg(bones_map[f"{rig}_arm_near_lower_part2"].get("rotation", 0.0)) if _bone_exists(skel, f"{rig}_arm_near_lower_part2") else 0.0
    af_bind = bones_map[f"{rig}_arm_far"].get("rotation", 0.0)
    afl_bind = _wrap_deg(bones_map[f"{rig}_arm_far_lower"].get("rotation", 0.0))
    afl2_bind = _wrap_deg(bones_map[f"{rig}_arm_far_lower_part2"].get("rotation", 0.0)) if _bone_exists(skel, f"{rig}_arm_far_lower_part2") else 0.0

    bd_keys = anim["bones"][f"{rig}_body"]["rotate"]
    ch_keys = anim["bones"][f"{rig}_chest"]["rotate"]
    N = len(ch_keys) - 1

    # Wide asymmetric arcs matching each arm's bind geometry & clearing the face:
    #   arm_near: [-186 deg back (near native -195.5 bind) .. -60 deg forward (clears chin/mouth)]
    #   arm_far : [-192 deg back (sweeps visibly behind jacket) .. -46 deg forward (right on -47.6 bind)]
    an_center, an_amp = -123.0, 63.0
    af_center, af_amp = -119.0, 73.0

    # Precompute honest 2nd-order damped-pendulum cloth response driven by actual `root.y` acceleration
    # (periodic Fourier solve -> exact loop closure, true inertial lag behind vertical body motion!).
    root_tr = anim["bones"]["root"]["translate"]
    n_root = len(root_tr) - 1
    y_samples = np.array([
        root_tr[round(i * n_root / N)]["y"] for i in range(N)
    ], dtype=float)
    # Periodic transfer function H(w) = -w^2 / ((w0^2 - w^2) + i * 2*zeta*w0*w)
    # Positive root acceleration (+a_y on takeoff) pushes cloth DOWN (+angle -> thigh slap) with inertial lag.
    freqs = 2.0 * np.pi * np.fft.rfftfreq(N, d=T / N)
    Y_f = np.fft.rfft(y_samples)
    w_step = 4.0 * np.pi / T  # step frequency (~15 rad/s at T=0.84s)

    def _pendulum_response(drive_f, w0, zeta):
        H = np.zeros_like(freqs, dtype=complex)
        for k_idx, om in enumerate(freqs):
            if om < 1e-6:
                continue
            # -om^2 * Y_f is acceleration a_y; cloth lags behind +a_y -> drives +angle (down toward thigh)
            H[k_idx] = -(om * om) / ((w0 * w0 - om * om) + 1j * 2.0 * zeta * w0 * om)
        out = np.fft.irfft(drive_f * H, n=N)
        peak = float(np.max(np.abs(out))) or 1.0
        return out / peak

    # Mid-jacket lags behind vertical bounce (lower w0 & damping -> pronounced heavy pendulum swing!)
    mid_phys = _pendulum_response(Y_f, w0=0.72 * w_step, zeta=0.30)
    # Tail-jacket is a second coupled pendulum lagging further behind mid-jacket!
    mid_f = np.fft.rfft(mid_phys)
    w_tail = 0.68 * w_step
    H_tail = np.array([
        0.0 if om < 1e-6 else (w_tail * w_tail) / ((w_tail * w_tail - om * om) + 1j * 2.0 * 0.32 * w_tail * om)
        for om in freqs
    ], dtype=complex)
    tail_phys = np.fft.irfft(mid_f * H_tail, n=N)
    tail_phys /= (float(np.max(np.abs(tail_phys))) or 1.0)

    an_rows, an_tr_rows, anl_rows, anl2_rows = [], [], [], []
    af_rows, af_tr_rows, afl_rows, afl2_rows = [], [], [], []
    jm_rot, jm_tr, jm_sc, jt_rot, jt_tr, jt_sc = [], [], [], [], [], []
    sh_rot, sh_sc = [], []
    prev_an = prev_af = None
    for i in range(N + 1):
        u = i / N
        t = u * T
        chest_world = chest_bind_world + bd_keys[i]["angle"] + ch_keys[i]["angle"]

        # Energetic athletic swing with inertial follow-through along the arm chain
        phi = 2.0 * math.pi * u - 0.5 * math.pi
        swing = _eased_cos(phi, 0.22)
        swing_elbow = _eased_cos(phi - 0.28, 0.22)
        swing_wrist = _eased_cos(phi - 0.44, 0.22)

        # Upper arms: exact opposite phase, wide sweeping sprint arcs
        an_target = an_center + an_amp * swing
        af_target = af_center - af_amp * swing

        an_delta = _wrap_deg(an_target - (chest_world + an_bind))
        af_delta = _wrap_deg(af_target - (chest_world + af_bind))
        if prev_an is not None:
            an_delta = prev_an + _wrap_deg(an_delta - prev_an)
        if prev_af is not None:
            af_delta = prev_af + _wrap_deg(af_delta - prev_af)
        prev_an, prev_af = an_delta, af_delta

        # 2.5D shoulder-girdle protraction/retraction + shoulder cap seam compensation:
        #   u = 0.75 (swing=-1, fwd_01=0): both shoulders at exact (0, 0) reference bind pose!
        #   u = 0.25 (swing=+1, fwd_01=1): near shoulder shifts forward (+X, -Y) into jacket silhouette,
        #                                  far shoulder retracts slightly back (-X, +Y) behind torso.
        fwd_01 = 0.5 * (swing + 1.0)
        shift_w = fwd_01 ** 1.15
        an_tr_rows.append((t, 30.0 * shift_w, -18.0 * shift_w))
        af_tr_rows.append((t, -42.0 * shift_w, 16.0 * shift_w))

        # Sweeping sprint elbow & forearm bend (open on back-swing, punchy flex up on forward-swing):
        #   arm_near (bind bend = 50.1 deg, split ~55/45):
        #     back    (swing=-1): +50 deg -> forearm sweeps far back (-136 deg world, exact reference!)
        #     forward (swing=+1): +78 deg -> fist drives up to chest (+18 deg world, 100% clears chin/mouth)
        #   arm_far  (bind bend = 84.4 deg, split ~29/71):
        #     forward (swing=-1): +88 deg -> fist punches up in front of chin (+42 deg world, reference!)
        #     back    (swing=+1): +42 deg -> forearm sweeps cleanly out behind jacket (-150 deg world)
        an_bend = 64.0 + 14.0 * swing_elbow
        an_bend2 = 64.0 + 14.0 * swing_wrist
        af_bend = 65.0 - 23.0 * swing_elbow
        af_bend2 = 65.0 - 23.0 * swing_wrist

        an_rows.append((t, an_delta))
        anl_rows.append((t, 0.46 * an_bend - anl_bind))
        anl2_rows.append((t, 0.54 * an_bend2 - anl2_bind))
        af_rows.append((t, af_delta))
        afl_rows.append((t, 0.32 * af_bend - afl_bind))
        afl2_rows.append((t, 0.68 * af_bend2 - afl2_bind))

        # Coupled 2-segment inertial pendulum on the open jacket:
        #   +angle (CCW) = deep downward slap onto the back leg (mid up to +26 deg, tail up to +38 deg)
        #                  + leftward/downward inertial slide so the ribbed hem sweeps onto the thigh!
        #   -angle (CW)  = controlled upward return capped at -11 / -16 deg (zero exposed seams!)
        w = 4.0 * math.pi * u
        pm = float(mid_phys[i % N])
        pt = float(tail_phys[i % N])

        jm_a = 4.5 + (21.5 * pm if pm >= 0.0 else 15.5 * pm)
        jt_a = 6.0 + (32.0 * pt if pt >= 0.0 else 22.0 * pt)

        down_m = max(0.0, pm)
        down_t = max(0.0, pt)
        # World-space inertial drift: slightly left (-X) and down (-Y) onto the leg at max slap
        jm_tr.append((t, -10.0 * down_m, -12.0 * down_m))
        jt_tr.append((t, -14.0 * down_t, -16.0 * down_t))

        jm_rot.append((t, jm_a))
        jm_sc.append((t, 1.0 + 0.055 * down_m - 0.030 * max(0.0, -pm), 1.0 - 0.020 * down_m))
        jt_rot.append((t, jt_a))
        jt_sc.append((t, 1.0 + 0.085 * down_t - 0.040 * max(0.0, -pt), 1.0 - 0.025 * down_t))

        # Stretch lower shirt hem (`shirt_run_fast_hem`) horizontally & slightly downward
        # at max stride stretch (u=0.25, 0.75) so it cleanly covers the top of the pants!
        stride_open = 0.5 * (1.0 - math.cos(w))
        sh_rot.append((t, 5.0 * stride_open))
        sh_sc.append((t, 1.08 + 0.18 * stride_open, 1.02 + 0.08 * stride_open))

    # Key `_lower_part2` BEFORE `_lower` so set_keys split-bone auto-follow does not rescale `_lower`
    set_keys(anim, skel, rig, "arm_near", "rotate", an_rows, smooth=False)
    set_keys(anim, skel, rig, "arm_near", "translate", an_tr_rows, smooth=False)
    set_keys(anim, skel, rig, "arm_near_lower_part2", "rotate", anl2_rows, smooth=False)
    set_keys(anim, skel, rig, "arm_near_lower", "rotate", anl_rows, smooth=False)
    set_keys(anim, skel, rig, "arm_far", "rotate", af_rows, smooth=False)
    set_keys(anim, skel, rig, "arm_far", "translate", af_tr_rows, smooth=False)
    set_keys(anim, skel, rig, "arm_far_lower_part2", "rotate", afl2_rows, smooth=False)
    set_keys(anim, skel, rig, "arm_far_lower", "rotate", afl_rows, smooth=False)

    set_keys(anim, skel, rig, "jacket_mid", "rotate", jm_rot, smooth=False)
    set_keys(anim, skel, rig, "jacket_mid", "translate", jm_tr, smooth=False)
    set_keys(anim, skel, rig, "jacket_mid", "scale", jm_sc, smooth=False)
    set_keys(anim, skel, rig, "jacket_tail", "rotate", jt_rot, smooth=False)
    set_keys(anim, skel, rig, "jacket_tail", "translate", jt_tr, smooth=False)
    set_keys(anim, skel, rig, "jacket_tail", "scale", jt_sc, smooth=False)
    set_keys(anim, skel, rig, "shirt_hem", "rotate", sh_rot, smooth=False)
    set_keys(anim, skel, rig, "shirt_hem", "scale", sh_sc, smooth=False)
    return anim


# ---------------------------------------------------------------------------
# 4. RUN_POLICE (0.84 s, loop, upper `run_police` + legs cloned from `run`)
#    Upright posture with active inertia compensation ("fighting inertia to
#    keep a straight, composed posture while running").
# ---------------------------------------------------------------------------
def build_run_police(skel, anatomies, run_anim=None):
    T = RUN_BASE_T
    rig = "run_police"
    if run_anim is None:
        run_anim = build_run(skel, anatomies)
    anim = {"bones": {}, "slots": init_slots_hidden(skel, [])}
    sync_rigs = _attach_legs_from_run(anim, run_anim, skel, anatomies, rig, T)
    # Controlled, braced hop so the upper body resists excessive vertical bounce/squash
    _apply_boxy_run_hop(anim, T, char_px=756.0, com_y=470.0, char_m=1.80,
                        hop_scale=1.45, contact=0.25, squash=0.095, stretch=0.050)

    n_samples = 32
    bd_rot, bd_tr = [], []
    ch_rot, ch_tr, ch_sc = [], [], []
    hd_rot, hd_tr = [], []

    for i in range(n_samples + 1):
        u = i / n_samples
        t = u * T
        w = 4.0 * math.pi * u  # 2 steps per stride cycle

        # Pelvis still absorbs the running stride impulse, kept slightly more upright
        b_a = 0.5 - 3.0 * _eased_cos(w - 0.25, 0.35)

        # Chest actively counter-compensates pelvis pitch to maintain an upright posture:
        #   +8.5 deg baseline straightens the hunched bind pose into an upright torso,
        #   small impact dip (-2.4 deg) is quickly braced back (+2.2 deg) via 2nd-harmonic
        #   postural correction so it reads as fighting inertia rather than being rigid.
        inertia_dip = -2.4 * _eased_cos(w - 0.55, 0.35)
        brace_back = 1.0 * math.sin(2.0 * w - 0.45)
        chest_world = 8.5 + inertia_dip + brace_back
        c_a = chest_world - b_a

        # Head stays level and composed in world space (minimal nod, proud chin)
        head_world = 1.5 - 1.6 * math.cos(w - 1.10) + 0.4 * math.sin(2.0 * math.pi * u)
        h_a = head_world - chest_world

        # Counter-phase micro-damping along the spine to stabilize upper-body height
        pelvis_bob = -5.5 * _eased_cos(w - 0.25, 0.35)
        chest_stab = 3.5 * math.cos(w - 0.35)
        head_stab = 2.5 * math.cos(w - 0.65)

        bd_rot.append((t, b_a))
        bd_tr.append((t, 0.0, pelvis_bob))
        ch_rot.append((t, c_a))
        ch_tr.append((t, chest_stab, 0.0))  # chest local +X points up along spine
        c_sq = _eased_cos(w - 0.55, 0.40)
        ch_sc.append((t, 1.0 + 0.016 * c_sq, 1.0 - 0.018 * c_sq))
        hd_rot.append((t, h_a))
        hd_tr.append((t, head_stab, 0.0))

    for r in sync_rigs:
        set_keys(anim, skel, r, "body", "rotate", bd_rot, smooth=False)
        set_keys(anim, skel, r, "body", "translate", bd_tr, smooth=False)
    set_keys(anim, skel, rig, "chest", "rotate", ch_rot, smooth=False)
    set_keys(anim, skel, rig, "chest", "translate", ch_tr, smooth=False)
    set_keys(anim, skel, rig, "chest", "scale", ch_sc, smooth=False)
    set_keys(anim, skel, rig, "head", "rotate", hd_rot, smooth=False)
    set_keys(anim, skel, rig, "head", "translate", hd_tr, smooth=False)
    return anim


# ---------------------------------------------------------------------------
# 5. DAMAGE (0.84 s, loop — frame 0 identical to `run`, then stumbles forward
#    and recovers balance cleanly back to the `run` pose by the end of the cycle)
# ---------------------------------------------------------------------------
def _stumble_bump(u, u0, u_peak, u1):
    """C1-smooth asymmetric bell in [0, 1]: strictly 0 at u<=u0 and u>=u1, 1 at u_peak."""
    if u <= u0 or u >= u1:
        return 0.0
    if u < u_peak:
        return _smoothstep((u - u0) / (u_peak - u0))
    return _smoothstep((u1 - u) / (u1 - u_peak))


def build_damage(skel, anatomies, run_anim=None):
    T = RUN_BASE_T
    rig = "damage"
    if run_anim is None:
        run_anim = build_run(skel, anatomies)
    anim = {"bones": {}, "slots": init_slots_hidden(skel, [])}
    sync_rigs = _attach_legs_from_run(anim, run_anim, skel, anatomies, rig, T)
    _apply_boxy_run_hop(anim, T, char_px=756.0, com_y=470.0, char_m=1.80, contact=0.25, squash=0.135, stretch=0.075)

    # Modulate `root` hop so frame 0 & T are 100% identical to `run`, while during the
    # first stride the hop gets cut short (trip/stumble), drifts slightly forward, and
    # catches weight with a heavier mid-cycle squash before recovering to `run` at T.
    root_tr = anim["bones"]["root"]["translate"]
    root_sc = anim["bones"]["root"]["scale"]
    for tr_k, sc_k in zip(root_tr, root_sc):
        u = float(tr_k["time"]) / T
        hop_damp = _stumble_bump(u, 0.02, 0.25, 0.52)
        fwd_drift = _stumble_bump(u, 0.02, 0.32, 0.86)
        catch = _stumble_bump(u, 0.26, 0.48, 0.74)

        y_base = float(tr_k["y"])
        # Dampen positive air arc on the stumbled first step + add weight-catch dip
        y_mod = (y_base * (1.0 - 0.52 * hop_damp) if y_base > 0.0 else y_base) - 12.0 * catch
        tr_k["x"] = round(14.0 * fwd_drift, 3)
        tr_k["y"] = round(y_mod, 3)

        sy = float(sc_k["y"]) * (1.0 - 0.055 * catch)
        sc_k["x"] = round(1.0 / sy, 4)
        sc_k["y"] = round(sy, 4)

    # Spine inertia wave: exact `run` baseline + zero-boundary stumble-and-recover overlay
    n_samples = 32
    pelvis_rot, chest_rot, head_nod = 4.0, 9.5, 4.8
    chest_lean, head_bias = -5.5, 1.0

    bd_rot, bd_tr = [], []
    ch_rot, ch_sc = [], []
    hd_rot, hd_tr = [], []
    for i in range(n_samples + 1):
        u = i / n_samples
        t = u * T
        w = 4.0 * math.pi * u

        # Exact `run` baseline
        b_a = -2.0 - pelvis_rot * _eased_cos(w - 0.25, 0.35)
        b_y = -7.5 * _eased_cos(w - 0.25, 0.35)
        c_a = chest_lean - chest_rot * _eased_cos(w - 0.80, 0.40)
        c_sq = _eased_cos(w - 0.70, 0.40)
        c_sx = 1.0 + 0.042 * c_sq
        c_sy = 1.0 - 0.048 * c_sq
        head_world = head_bias - head_nod * math.cos(w - 1.35) + 0.8 * math.sin(2.0 * math.pi * u)
        h_y = -6.0 * math.cos(w - 1.25)

        # Zero-at-boundaries (u=0 and u=1) stumble lean & balance recovery overlay:
        #   - Negative angle = forward lean (CW toward +X running direction)
        #   - Small recovery overshoot (+angle) around u=0.80 before settling to 0 at u=1.0
        pelvis_stumble = -4.5 * _stumble_bump(u, 0.02, 0.28, 0.84)
        pelvis_dip = -8.0 * _stumble_bump(u, 0.04, 0.36, 0.82)
        chest_stumble = -10.5 * _stumble_bump(u, 0.03, 0.32, 0.86) + 2.2 * _stumble_bump(u, 0.62, 0.80, 1.00)
        chest_catch = _stumble_bump(u, 0.08, 0.38, 0.78)
        # Head lags briefly on initial trip (+2.8 deg), then pitches forward (-8.5 deg), then rights itself
        head_stumble = (
            2.8 * _stumble_bump(u, 0.02, 0.12, 0.26)
            - 8.5 * _stumble_bump(u, 0.14, 0.38, 0.84)
            + 2.0 * _stumble_bump(u, 0.66, 0.84, 1.00)
        )
        head_dip = -5.0 * _stumble_bump(u, 0.08, 0.38, 0.84)

        b_a_tot = b_a + pelvis_stumble
        c_a_tot = c_a + chest_stumble
        h_a_tot = (head_world + head_stumble) - (b_a_tot + c_a_tot)

        bd_rot.append((t, b_a_tot))
        bd_tr.append((t, 0.0, b_y + pelvis_dip))
        ch_rot.append((t, c_a_tot))
        ch_sc.append((t, c_sx + 0.028 * chest_catch, c_sy - 0.032 * chest_catch))
        hd_rot.append((t, h_a_tot))
        hd_tr.append((t, 0.0, h_y + head_dip))

    for r in sync_rigs:
        set_keys(anim, skel, r, "body", "rotate", bd_rot, smooth=False)
        set_keys(anim, skel, r, "body", "translate", bd_tr, smooth=False)
    set_keys(anim, skel, rig, "chest", "rotate", ch_rot, smooth=False)
    set_keys(anim, skel, rig, "chest", "scale", ch_sc, smooth=False)
    set_keys(anim, skel, rig, "head", "rotate", hd_rot, smooth=False)
    set_keys(anim, skel, rig, "head", "translate", hd_tr, smooth=False)
    return anim


# ---------------------------------------------------------------------------
# 6. CROUCH (1.60 s, loop, rig: `crouch`)
# ---------------------------------------------------------------------------
def build_crouch(skel, anatomies):
    T = 1.60
    rig = "crouch"
    anim = {"bones": {}, "slots": init_slots_hidden(skel, [rig])}
    p_crouch = rig_pelvis(anatomies, rig)
    center_rig(anim, skel, rig, float(-p_crouch[0]), 0.0)

    N = 20
    # Keep crouch_body planted on ground (lower sprite+feet weighted 100% to body);
    # drive squat breathing bounce purely through chest & head so feet never slide!
    add_sampled_curve(anim, skel, rig, "chest", "translate", T, N,
                      lambda u: (3.0 * math.sin(2 * math.pi * u), -9.0 * (1 - math.cos(2 * math.pi * u)) * 0.5))
    add_sampled_curve(anim, skel, rig, "chest", "scale", T, N,
                      lambda u: (1.0 + 0.032 * (1 - math.cos(2 * math.pi * u)) * 0.5,
                                 1.0 - 0.036 * (1 - math.cos(2 * math.pi * u)) * 0.5))
    add_sampled_curve(anim, skel, rig, "chest", "rotate", T, N,
                      lambda u: 3.5 * math.sin(2 * math.pi * u - 0.4))
    add_sampled_curve(anim, skel, rig, "head", "rotate", T, N,
                      lambda u: 5.0 * math.sin(2 * math.pi * u - 0.8))
    return anim


# ---------------------------------------------------------------------------
# Helper: Multi-rig sequential transition builder (for jump combo, seeds, bag)
# ---------------------------------------------------------------------------
def _setup_multi_rig_slots(skel, segments, total_T):
    """segments: list of (rig_name, t_start, t_end). Returns slots_tl with clean swaps."""
    slots_tl = init_slots_hidden(skel, [])
    first_rig = segments[0][0]
    for rig, t0, t1 in segments:
        for sname, att in skel["rig_slots"][rig]:
            tl = slots_tl[sname]["attachment"]
            if t0 == 0.0:
                tl[0]["name"] = att
            else:
                tl.append({"time": round(t0, 4), "name": att})
            if t1 < total_T - 1e-4:
                tl.append({"time": round(t1, 4), "name": None})
            else:
                # Loop closure: return to first_rig visibility at total_T
                tl.append({"time": round(total_T, 4), "name": att if rig == first_rig else None})
    # Ensure first_rig reappears at total_T
    if len(segments) > 1:
        for sname, att in skel["rig_slots"][first_rig]:
            tl = slots_tl[sname]["attachment"]
            if tl[-1]["time"] < round(total_T, 4):
                tl.append({"time": round(total_T, 4), "name": att})
    return slots_tl


# ---------------------------------------------------------------------------
# 7. JUMP COMBO (3.88 s, loop):
#    Run -> Jump (1x) -> 1st Double (2x) -> 2nd Double (3x) -> 3rd Double (4x) -> Land.
#    No return to normal jump between air tiers: after each burst the character
#    holds the heroic pose in mid-air, then gently coils directly into the next tier!
#
#    0.00 -> 0.84 : 1 full canonical `run` cycle
#    0.84 -> 1.38 : 1x base jump (`run`, `GopJumpAnim` style, peak y=72)
#    1.38 -> 2.04 : 1st double (2x): coil (`jump`, 0.16s) -> burst hold (`djump_p2_a`, 0.50s, peak y=102)
#    2.04 -> 2.70 : 2nd double (3x): coil (`djump_p1_a`, 0.16s) -> burst hold (`djump_p2_b` vertical, 0.50s, peak y=124)
#    2.70 -> 3.42 : 3rd double (4x): coil (`djump_p1_b`, 0.16s) -> burst hold (`djump_p2_c` flying kick, 0.56s, peak y=140)
#    3.42 -> 3.88 : descent & landing back into `run` cycle
# ---------------------------------------------------------------------------
def build_jump(skel, anatomies, run_anim=None):
    if run_anim is None:
        run_anim = build_run(skel, anatomies)

    t_run   = RUN_BASE_T  # 0.84 s — 1 full canonical run cycle
    t_dj1_c = 1.38        # 0.54 s 1x base jump (`run`)
    t_dj1_b = 1.54        # 0.16 s 1st double coil (`jump`)
    t_dj2_c = 2.04        # 0.50 s 1st double burst + hold (`djump_p2_a`)
    t_dj2_b = 2.20        # 0.16 s 2nd double coil (`djump_p1_a`)
    t_dj3_c = 2.70        # 0.50 s 2nd double burst + vertical hold (`djump_p2_b`)
    t_dj3_b = 2.86        # 0.16 s 3rd double coil (`djump_p1_b`)
    t_land  = 3.42        # 0.56 s 3rd double burst + flying kick hold (`djump_p2_c`)
    T       = 3.88        # 0.46 s descent + landing back into run(t=0)

    r_jmp = "run"
    r_p2  = "run_phase2"
    rc1, rb1 = "jump",       "djump_p2_a"
    rc2, rb2 = "djump_p1_a", "djump_p2_b"
    rc3, rb3 = "djump_p1_b", "djump_p2_c"

    # --- 1. Slot visibility timelines ---
    slots_tl = init_slots_hidden(skel, [])

    # `run` visible ONLY for initial run + 1x jump [0..1.38] and final descent/landing [3.42..3.88]
    run_upper_windows = [(0.0, t_dj1_c), (t_land, T)]
    run_leg_windows = [(0.0, t_run * 0.5), (t_run, t_dj1_c), (t_land, T)]

    def _set_slot_windows(sname, att, windows):
        tl = []
        if windows[0][0] > 0.0:
            tl.append({"time": 0.0, "name": None})
        for w0, w1 in windows:
            tl.append({"time": round(w0, 4), "name": att})
            if w1 < T - 1e-4:
                tl.append({"time": round(w1, 4), "name": None})
            else:
                tl.append({"time": round(T, 4), "name": att})
        slots_tl[sname] = {"attachment": tl}

    for sname, att in skel["rig_slots"][r_jmp]:
        if "_leg_" in sname:
            _set_slot_windows(sname, att, run_leg_windows)
        else:
            _set_slot_windows(sname, att, run_upper_windows)

    # `run_phase2` legs: visible ONLY on [t_run/2, t_run) during the initial run cycle
    for sname, att in skel["rig_slots"][r_p2]:
        if "_leg_" in sname:
            slots_tl[sname] = {"attachment": [
                {"time": 0.0, "name": None},
                {"time": round(t_run * 0.5, 4), "name": att},
                {"time": round(t_run, 4), "name": None},
            ]}

    # Direct cascade: 2x -> 3x -> 4x (6 unique rigs, zero return to `run` in between)
    djump_windows = {
        rc1: [(t_dj1_c, t_dj1_b)],
        rb1: [(t_dj1_b, t_dj2_c)],
        rc2: [(t_dj2_c, t_dj2_b)],
        rb2: [(t_dj2_b, t_dj3_c)],
        rc3: [(t_dj3_c, t_dj3_b)],
        rb3: [(t_dj3_b, t_land)],
    }
    for rig, wins in djump_windows.items():
        for sname, att in skel["rig_slots"][rig]:
            _set_slot_windows(sname, att, wins)

    anim = {"bones": {}, "slots": slots_tl}

    # --- 2. Align all rigs by pelvis to `run` (lifted onto y=0 ground plane) ---
    p_base = rig_pelvis(anatomies, r_jmp)
    center_rig(anim, skel, r_jmp, 0.0, RUN_GROUND_LIFT)
    for r in (r_p2, rc1, rb1, rc2, rb2, rc3, rb3):
        off = p_base - rig_pelvis(anatomies, r)
        center_rig(anim, skel, r, float(off[0]), float(off[1]) + RUN_GROUND_LIFT)

    # --- 3. Clone canonical `run` cycle [0.00 .. 0.84] onto `root`, `run_phase2`, and `run` ---
    r_tr = copy.deepcopy(run_anim["bones"]["root"]["translate"])
    r_sc = copy.deepcopy(run_anim["bones"]["root"]["scale"])
    r_tr0, r_sc0 = r_tr[0], r_sc[0]
    r_tr.extend([
        {"time": round(t_run + 0.12, 4), "x": 0.0, "y": 0.0},
        {"time": round(T - 0.14, 4), "x": 0.0, "y": 0.0},
        {"time": round(T, 4), "x": r_tr0["x"], "y": r_tr0["y"]},
    ])
    r_sc.extend([
        {"time": round(t_run + 0.12, 4), "x": 1.0, "y": 1.0},
        {"time": round(T - 0.14, 4), "x": 1.0, "y": 1.0},
        {"time": round(T, 4), "x": r_sc0["x"], "y": r_sc0["y"]},
    ])
    anim["bones"]["root"] = {"translate": r_tr, "scale": r_sc}

    for bname, b_tl in run_anim["bones"].items():
        if bname.startswith(f"{r_p2}_"):
            anim["bones"][bname] = copy.deepcopy(b_tl)

    def _extend_run_bone(role, kind, extra_rows, smooth=True):
        bname = f"{r_jmp}_{role}"
        if not _bone_exists(skel, bname):
            return
        base_keys = copy.deepcopy(run_anim["bones"].get(bname, {}).get(kind, []))
        pa = _parent_angle_rad(skel, r_jmp, role) if kind == "translate" else 0.0
        ca, sa = math.cos(pa), math.sin(pa)
        add_keys = []
        for idx, row in enumerate(extra_rows):
            t = round(float(row[0]), 4)
            k = {"time": t}
            if kind == "rotate":
                k["angle"] = round(float(row[1]), 3)
            elif kind == "translate":
                wx, wy = float(row[1]), float(row[2])
                k["x"] = round(ca * wx + sa * wy, 3)
                k["y"] = round(-sa * wx + ca * wy, 3)
            elif kind == "scale":
                k["x"] = round(float(row[1]), 4)
                k["y"] = round(float(row[2]), 4)
            if smooth and idx < len(extra_rows) - 1:
                k.update(_smooth_curve())
            add_keys.append(k)
        if base_keys:
            k0 = {k: v for k, v in base_keys[0].items() if k not in ("curve", "c2", "c3", "c4")}
            k0["time"] = round(T, 4)
            if smooth and add_keys:
                add_keys[-1].update(_smooth_curve())
            if add_keys and abs(add_keys[0]["time"] - base_keys[-1]["time"]) < 1e-4:
                base_keys.pop()
            if add_keys and abs(add_keys[-1]["time"] - round(T, 4)) < 1e-4:
                add_keys[-1] = k0
            else:
                add_keys.append(k0)
            tl = base_keys + add_keys
        else:
            ident = {"time": 0.0, "x": 1.0, "y": 1.0} if kind == "scale" else (
                {"time": 0.0, "angle": 0.0} if kind == "rotate" else {"time": 0.0, "x": 0.0, "y": 0.0}
            )
            ident_run = dict(ident, time=round(t_run, 4))
            ident_end = dict(ident, time=round(T, 4))
            if smooth:
                ident_run.update(_smooth_curve())
                if add_keys:
                    add_keys[-1].update(_smooth_curve())
            if add_keys and abs(add_keys[0]["time"] - round(t_run, 4)) < 1e-4:
                tl = [ident] + add_keys
            else:
                tl = [ident, ident_run] + add_keys
            if abs(tl[-1]["time"] - round(T, 4)) > 1e-4:
                tl.append(ident_end)
        anim["bones"].setdefault(bname, {})[kind] = tl

    # --- 4. `run` 1x base jump [0.84..1.38] + final descent & landing [3.42..3.88] ---
    # Note: `*_body` bones point UP (~75..106 deg), so local scaleX = vertical stretch, scaleY = horizontal width.
    _extend_run_bone("body", "translate", [
        (t_run + 0.12, 0, 22), (1.14, 0, 72), (t_dj1_c, 0, 58),
        (t_land, 6, 94), (3.60, 2, 42), (3.76, 0, -16),
    ])
    _extend_run_bone("body", "scale", [
        (t_run + 0.10, 1.07, 0.94), (1.14, 1.02, 0.98), (t_dj1_c, 0.97, 1.03),
        (t_land, 1.05, 0.96), (3.60, 1.04, 0.97), (3.76, 0.92, 1.07),
    ])
    _extend_run_bone("body", "rotate", [
        (t_run + 0.14, 4), (1.14, 6), (t_dj1_c, 1),
        (t_land, -3), (3.60, 2), (3.76, -5),
    ])
    _extend_run_bone("chest", "rotate", [
        (t_run + 0.14, 3), (1.14, 4), (t_dj1_c, 1),
        (t_land, -1), (3.60, 2), (3.76, -4),
    ])
    _extend_run_bone("chest", "scale", [
        (t_run + 0.14, 1.03, 0.98), (1.14, 1.01, 0.99), (t_dj1_c, 0.98, 1.02),
        (t_land, 1.02, 0.98), (3.76, 0.96, 1.04),
    ])
    _extend_run_bone("head", "rotate", [
        (t_run + 0.16, -2), (1.16, -3), (t_dj1_c, 2),
        (t_land, 2), (3.60, -1), (3.76, 4),
    ])
    _extend_run_bone("head", "translate", [
        (t_run + 0.16, 0, 2), (1.16, 0, 4), (t_dj1_c, 0, -2),
        (t_land, 0, 0), (3.76, 0, -4),
    ])

    def _extend_run_leg_zero_tr(role):
        bname = f"{r_jmp}_{role}"
        if not _bone_exists(skel, bname) or bname not in run_anim["bones"]:
            return
        tr = copy.deepcopy(run_anim["bones"][bname]["translate"])
        k0 = {k: v for k, v in tr[0].items() if k not in ("curve", "c2", "c3", "c4")}
        k0["time"] = round(T, 4)
        tr.extend([
            {"time": round(t_run + 0.12, 4), "x": 0.0, "y": 0.0},
            {"time": round(T - 0.14, 4), "x": 0.0, "y": 0.0},
            k0,
        ])
        anim["bones"].setdefault(bname, {})["translate"] = tr

    def _extend_run_leg_rot(role, flight_rows):
        bname = f"{r_jmp}_{role}"
        if not _bone_exists(skel, bname) or bname not in run_anim["bones"]:
            return
        rot = copy.deepcopy(run_anim["bones"][bname]["rotate"])
        k0 = {k: v for k, v in rot[0].items() if k not in ("curve", "c2", "c3", "c4")}
        k0["time"] = round(T, 4)
        for t, a in flight_rows:
            k = {"time": round(float(t), 4), "angle": round(float(a), 3)}
            k.update(_smooth_curve())
            rot.append(k)
        rot.append(k0)
        anim["bones"].setdefault(bname, {})["rotate"] = rot

    for leg_role in (
        "leg_far", "leg_far_lower", "leg_far_lower_part2", "leg_far_foot",
        "leg_near", "leg_near_lower", "leg_near_lower_part2", "leg_near_lower_part3",
    ):
        _extend_run_leg_zero_tr(leg_role)

    _extend_run_leg_rot("leg_far", [
        (t_run + 0.14, 10), (1.14, 16), (t_dj1_c, 10),
        (t_land, 10), (3.60, 6), (3.76, -6),
    ])
    for sub in ("leg_far_lower", "leg_far_lower_part2"):
        _extend_run_leg_rot(sub, [
            (t_run + 0.14, -4), (1.14, -7), (t_dj1_c, -5),
            (t_land, -4), (3.60, 2), (3.76, -6),
        ])
    _extend_run_leg_rot("leg_far_foot", [
        (t_run + 0.14, 10), (1.14, 14), (t_dj1_c, 8),
        (t_land, 6), (3.60, -4), (3.76, 4),
    ])
    _extend_run_leg_rot("leg_near", [
        (t_run + 0.14, -8), (1.14, -12), (t_dj1_c, -5),
        (t_land, -8), (3.60, -4), (3.76, 6),
    ])
    for sub in ("leg_near_lower", "leg_near_lower_part2", "leg_near_lower_part3"):
        _extend_run_leg_rot(sub, [
            (t_run + 0.14, -4), (1.14, -7), (t_dj1_c, -5),
            (t_land, -5), (3.60, -4), (3.76, -3),
        ])

    # =========================================================================
    # 5. 1st DOUBLE JUMP (2x): Subtle Coil (`jump`, 0.16s) -> Burst + Hold (`djump_p2_a`, 0.50s)
    # =========================================================================
    t1_mid = t_dj1_c + 0.09
    set_keys(anim, skel, rc1, "body", "translate", [(t_dj1_c, 0, 58), (t1_mid, 0, 50), (t_dj1_b, 0, 56)])
    set_keys(anim, skel, rc1, "body", "scale", [(t_dj1_c, 0.99, 1.01), (t1_mid, 0.96, 1.03), (t_dj1_b, 1.03, 0.98)])
    set_keys(anim, skel, rc1, "body", "rotate", [(t_dj1_c, 0), (t1_mid, -2), (t_dj1_b, 1)])
    set_keys(anim, skel, rc1, "chest", "rotate", [(t_dj1_c, 0), (t1_mid, -1.5), (t_dj1_b, 1)])
    set_keys(anim, skel, rc1, "head", "rotate", [(t_dj1_c, 0), (t1_mid, -2), (t_dj1_b, 1.5)])
    set_keys(anim, skel, rc1, "arm_near", "rotate", [(t_dj1_c, 0), (t1_mid, 6), (t_dj1_b, -3)])
    set_keys(anim, skel, rc1, "arm_far", "rotate", [(t_dj1_c, 0), (t1_mid, -6), (t_dj1_b, 3)])
    set_keys(anim, skel, rc1, "leg_near", "rotate", [(t_dj1_c, 0), (t1_mid, 3), (t_dj1_b, -1.5)])
    set_keys(anim, skel, rc1, "leg_far", "rotate", [(t_dj1_c, 0), (t1_mid, 3), (t_dj1_b, -1.5)])

    # Burst + superhero hold (`djump_p2_a` kick pose): peaks at y=102, holds cleanly until 2nd double coil!
    t1_ov  = t_dj1_b + 0.09
    t1_set = t_dj1_b + 0.16
    set_keys(anim, skel, rb1, "body", "translate", [(t_dj1_b, 0, 56), (t1_ov, 6, 98), (t1_set, 8, 102), (t_dj2_c, 2, 86)])
    set_keys(anim, skel, rb1, "body", "scale", [(t_dj1_b, 1.06, 0.95), (t1_ov, 0.98, 1.02), (t1_set, 1.00, 1.00), (t_dj2_c, 1.00, 1.00)])
    set_keys(anim, skel, rb1, "body", "rotate", [(t_dj1_b, 4), (t1_ov, -2), (t1_set, -0.5), (t_dj2_c, 0)])
    set_keys(anim, skel, rb1, "chest", "rotate", [(t_dj1_b, 2), (t1_ov, -1), (t1_set, 0), (t_dj2_c, 0)])
    set_keys(anim, skel, rb1, "head", "rotate", [(t_dj1_b, -3), (t1_ov, 1.5), (t1_set, 0), (t_dj2_c, 0)])
    set_keys(anim, skel, rb1, "leg_near", "rotate", [(t_dj1_b, 5), (t1_ov, -2), (t1_set, 0), (t_dj2_c, 0)])
    set_keys(anim, skel, rb1, "leg_far", "rotate", [(t_dj1_b, -5), (t1_ov, 2), (t1_set, 0), (t_dj2_c, 0)])
    set_keys(anim, skel, rb1, "arm_near", "rotate", [(t_dj1_b, 10), (t1_ov, -3), (t1_set, 0), (t_dj2_c, 0)])
    set_keys(anim, skel, rb1, "arm_far", "rotate", [(t_dj1_b, -10), (t1_ov, 3), (t1_set, 0), (t_dj2_c, 0)])

    # =========================================================================
    # 6. 2nd DOUBLE JUMP (3x): Subtle Coil (`djump_p1_a`, 0.16s) -> Vertical Burst + Hold (`djump_p2_b`, 0.50s)
    # =========================================================================
    t2_mid = t_dj2_c + 0.09
    set_keys(anim, skel, rc2, "body", "translate", [(t_dj2_c, 2, 86), (t2_mid, 0, 76), (t_dj2_b, 0, 82)])
    set_keys(anim, skel, rc2, "body", "scale", [(t_dj2_c, 0.99, 1.01), (t2_mid, 0.96, 1.03), (t_dj2_b, 1.03, 0.98)])
    set_keys(anim, skel, rc2, "body", "rotate", [(t_dj2_c, 0), (t2_mid, -2.5), (t_dj2_b, 0.5)])
    set_keys(anim, skel, rc2, "chest", "rotate", [(t_dj2_c, 0), (t2_mid, -1.5), (t_dj2_b, 0.5)])
    set_keys(anim, skel, rc2, "head", "rotate", [(t_dj2_c, 0), (t2_mid, -2), (t_dj2_b, 1.5)])
    set_keys(anim, skel, rc2, "arm_near", "rotate", [(t_dj2_c, 0), (t2_mid, -6), (t_dj2_b, 3)])
    set_keys(anim, skel, rc2, "arm_far", "rotate", [(t_dj2_c, 0), (t2_mid, 6), (t_dj2_b, -3)])
    set_keys(anim, skel, rc2, "leg_near", "rotate", [(t_dj2_c, 0), (t2_mid, 2), (t_dj2_b, -1)])
    set_keys(anim, skel, rc2, "leg_near_lower", "rotate", [(t_dj2_c, 0), (t2_mid, -4), (t_dj2_b, 2)])
    set_keys(anim, skel, rc2, "leg_far", "rotate", [(t_dj2_c, 0), (t2_mid, 2), (t_dj2_b, -1)])
    set_keys(anim, skel, rc2, "leg_far_lower", "rotate", [(t_dj2_c, 0), (t2_mid, -4), (t_dj2_b, 2)])

    # Burst + vertical stretch hold (`djump_p2_b`): shoots straight up to y=124 and holds crisp vertical pose!
    t2_ov  = t_dj2_b + 0.09
    t2_set = t_dj2_b + 0.16
    set_keys(anim, skel, rb2, "body", "translate", [(t_dj2_b, 0, 82), (t2_ov, 2, 120), (t2_set, 2, 124), (t_dj3_c, 0, 104)])
    set_keys(anim, skel, rb2, "body", "scale", [(t_dj2_b, 1.07, 0.94), (t2_ov, 0.99, 1.01), (t2_set, 1.00, 1.00), (t_dj3_c, 1.00, 1.00)])
    set_keys(anim, skel, rb2, "body", "rotate", [(t_dj2_b, 2.5), (t2_ov, -1), (t2_set, 0), (t_dj3_c, 0)])
    set_keys(anim, skel, rb2, "chest", "rotate", [(t_dj2_b, 1.5), (t2_ov, -0.5), (t2_set, 0), (t_dj3_c, 0)])
    set_keys(anim, skel, rb2, "head", "rotate", [(t_dj2_b, -2.5), (t2_ov, 1), (t2_set, 0), (t_dj3_c, 0)])
    set_keys(anim, skel, rb2, "arm_near", "rotate", [(t_dj2_b, -5), (t2_ov, 2), (t2_set, 0), (t_dj3_c, 0)])
    set_keys(anim, skel, rb2, "leg_near", "rotate", [(t_dj2_b, 3), (t2_ov, -1), (t2_set, 0), (t_dj3_c, 0)])
    set_keys(anim, skel, rb2, "leg_far", "rotate", [(t_dj2_b, -3), (t2_ov, 1), (t2_set, 0), (t_dj3_c, 0)])

    # =========================================================================
    # 7. 3rd DOUBLE JUMP (4x): Subtle Tuck Coil (`djump_p1_b`, 0.16s) -> Flying Kick Hold (`djump_p2_c`, 0.56s)
    # =========================================================================
    t3_mid = t_dj3_c + 0.09
    set_keys(anim, skel, rc3, "body", "translate", [(t_dj3_c, 0, 104), (t3_mid, -2, 94), (t_dj3_b, 0, 100)])
    set_keys(anim, skel, rc3, "body", "scale", [(t_dj3_c, 0.99, 1.01), (t3_mid, 0.95, 1.04), (t_dj3_b, 1.03, 0.98)])
    set_keys(anim, skel, rc3, "body", "rotate", [(t_dj3_c, 0), (t3_mid, -3), (t_dj3_b, 0.5)])
    set_keys(anim, skel, rc3, "chest", "rotate", [(t_dj3_c, 0), (t3_mid, -1.5), (t_dj3_b, 0.5)])
    set_keys(anim, skel, rc3, "head", "rotate", [(t_dj3_c, 0), (t3_mid, -2.5), (t_dj3_b, 1.5)])
    set_keys(anim, skel, rc3, "arm_near", "rotate", [(t_dj3_c, 0), (t3_mid, -6), (t_dj3_b, 3)])
    set_keys(anim, skel, rc3, "leg_near", "rotate", [(t_dj3_c, 0), (t3_mid, 2.5), (t_dj3_b, -1)])
    set_keys(anim, skel, rc3, "leg_far", "rotate", [(t_dj3_c, 0), (t3_mid, 2.5), (t_dj3_b, -1)])

    # Burst + superhero hold (`djump_p2_c`): highest peak y=140, heroic flying kick hold -> descent!
    t3_ov  = t_dj3_b + 0.09
    t3_set = t_dj3_b + 0.16
    set_keys(anim, skel, rb3, "body", "translate", [(t_dj3_b, 0, 100), (t3_ov, 16, 136), (t3_set, 18, 140), (t_land, 6, 94)])
    set_keys(anim, skel, rb3, "body", "scale", [(t_dj3_b, 1.06, 0.95), (t3_ov, 0.98, 1.02), (t3_set, 1.00, 1.00), (t_land, 1.00, 1.00)])
    set_keys(anim, skel, rb3, "body", "rotate", [(t_dj3_b, 6), (t3_ov, -2.5), (t3_set, -0.5), (t_land, 0)])
    set_keys(anim, skel, rb3, "chest", "rotate", [(t_dj3_b, 2), (t3_ov, -1), (t3_set, 0), (t_land, 0)])
    set_keys(anim, skel, rb3, "head", "rotate", [(t_dj3_b, -4), (t3_ov, 1.5), (t3_set, 0), (t_land, 0)])
    set_keys(anim, skel, rb3, "leg_far", "rotate", [(t_dj3_b, -6), (t3_ov, 2.5), (t3_set, 0), (t_land, 0)])
    set_keys(anim, skel, rb3, "leg_far_lower", "rotate", [(t_dj3_b, -6), (t3_ov, 2), (t3_set, 0), (t_land, 0)])
    set_keys(anim, skel, rb3, "leg_near", "rotate", [(t_dj3_b, 5), (t3_ov, -2), (t3_set, 0), (t_land, 0)])
    set_keys(anim, skel, rb3, "arm_near", "rotate", [(t_dj3_b, -8), (t3_ov, 3), (t3_set, 0), (t_land, 0)])
    set_keys(anim, skel, rb3, "hood", "rotate", [(t_dj3_b, -16), (t3_ov, 14), (t3_set, -6), (t3_set + 0.14, 3), (t_land, 0)])
    return anim


# ---------------------------------------------------------------------------
# 10. GLIDE (1.20 s, loop, rig: `glide`)
# ---------------------------------------------------------------------------
def build_glide(skel, anatomies):
    T = 1.20
    rig = "glide"
    anim = {"bones": {}, "slots": init_slots_hidden(skel, [rig])}
    p_g = rig_pelvis(anatomies, rig)
    center_rig(anim, skel, rig, float(-p_g[0]), RUN_GROUND_LIFT)

    N = 24
    # Floating air drift
    add_sampled_curve(anim, skel, rig, "body", "translate", T, N,
                      lambda u: (8.0 * math.sin(2 * math.pi * u), 24.0 * math.sin(2 * math.pi * u)))
    add_sampled_curve(anim, skel, rig, "body", "rotate", T, N,
                      lambda u: 4.0 * math.cos(2 * math.pi * u))
    add_sampled_curve(anim, skel, rig, "chest", "rotate", T, N,
                      lambda u: 1.8 * math.cos(2 * math.pi * u - 0.5))
    add_sampled_curve(anim, skel, rig, "head", "rotate", T, N,
                      lambda u: -3.5 * math.cos(2 * math.pi * u - 0.8) + 1.8 * math.sin(4 * math.pi * u))

    # Inflated parachute jacket dome billows gently in the wind without tearing under the fist
    add_sampled_curve(anim, skel, rig, "dome", "scale", T, N,
                      lambda u: (1.0 + 0.035 * math.sin(4 * math.pi * u), 1.0 - 0.030 * math.sin(4 * math.pi * u + 0.5)))
    add_sampled_curve(anim, skel, rig, "dome", "rotate", T, N,
                      lambda u: 3.0 * math.sin(2 * math.pi * u - 0.4) + 1.5 * math.sin(6 * math.pi * u))

    # Dangling legs sway smoothly from mid-thigh down so hip/waist stays sealed under shirt hem
    add_sampled_curve(anim, skel, rig, "leg_near", "rotate", T, N,
                      lambda u: 3.5 * math.sin(2 * math.pi * u - 0.5))
    add_sampled_curve(anim, skel, rig, "leg_near_part2", "rotate", T, N,
                      lambda u: 8.5 * math.sin(2 * math.pi * u - 0.9))
    add_sampled_curve(anim, skel, rig, "leg_near_lower", "rotate", T, N,
                      lambda u: 12.0 * math.sin(2 * math.pi * u - 1.4))
    add_sampled_curve(anim, skel, rig, "leg_near_foot", "rotate", T, N,
                      lambda u: 11.0 * math.sin(2 * math.pi * u - 1.9))
    add_sampled_curve(anim, skel, rig, "leg_far", "rotate", T, N,
                      lambda u: 3.5 * math.sin(2 * math.pi * u - 1.2))
    add_sampled_curve(anim, skel, rig, "leg_far_part2", "rotate", T, N,
                      lambda u: 7.5 * math.sin(2 * math.pi * u - 1.6))
    add_sampled_curve(anim, skel, rig, "leg_far_lower", "rotate", T, N,
                      lambda u: 11.0 * math.sin(2 * math.pi * u - 2.1))
    add_sampled_curve(anim, skel, rig, "leg_far_foot", "rotate", T, N,
                      lambda u: 10.0 * math.sin(2 * math.pi * u - 2.5))
    return anim


# ---------------------------------------------------------------------------
# Helper: Bookend a standing multi-rig sequence with canonical `run` at start & end
# ---------------------------------------------------------------------------
def _shift_timeline_keys(keys, dt):
    out = copy.deepcopy(keys)
    for k in out:
        if "time" in k:
            k["time"] = round(float(k["time"]) + dt, 4)
    return out


def _init_run_bookended_anim(skel, anatomies, run_anim, mid_segments):
    """Build an animation shell with:
      [0.00 .. RUN_BASE_T]                : 1 full canonical `run` cycle
      [RUN_BASE_T .. t_end_run]           : middle standing poses `mid_segments = [(rig, t0, t1), ...]`
      [t_end_run .. t_end_run+RUN_BASE_T] : 1 full canonical `run` cycle (seamless loop back to t=0)

    All middle standing rigs are centered at feet.x = 0.0 and planted on ground y = 0.0.
    Returns `(anim, t_end_run, T)`.
    """
    t_run = RUN_BASE_T
    t_end_run = float(mid_segments[-1][2])
    T = round(t_end_run + t_run, 4)
    half_run = t_run * 0.5

    r_run, r_p2 = "run", "run_phase2"
    slots_tl = init_slots_hidden(skel, [])

    # `run` upper body visible during both start and end run cycles
    for sname, att in skel["rig_slots"][r_run]:
        if "_leg_" in sname:
            slots_tl[sname] = {"attachment": [
                {"time": 0.0, "name": att},
                {"time": round(half_run, 4), "name": None},
                {"time": round(t_end_run, 4), "name": att},
                {"time": round(t_end_run + half_run, 4), "name": None},
                {"time": T, "name": att},
            ]}
        else:
            slots_tl[sname] = {"attachment": [
                {"time": 0.0, "name": att},
                {"time": round(t_run, 4), "name": None},
                {"time": round(t_end_run, 4), "name": att},
                {"time": T, "name": att},
            ]}

    # `run_phase2` legs visible on the 2nd half of both start and end run cycles
    for sname, att in skel["rig_slots"][r_p2]:
        if "_leg_" in sname:
            slots_tl[sname] = {"attachment": [
                {"time": 0.0, "name": None},
                {"time": round(half_run, 4), "name": att},
                {"time": round(t_run, 4), "name": None},
                {"time": round(t_end_run + half_run, 4), "name": att},
                {"time": T, "name": None},
            ]}

    # Middle standing rigs visible strictly inside their own windows
    for rig, t0, t1 in mid_segments:
        for sname, att in skel["rig_slots"][rig]:
            if att == "seed_single":
                continue
            slots_tl[sname] = {"attachment": [
                {"time": 0.0, "name": None},
                {"time": round(float(t0), 4), "name": att},
                {"time": round(float(t1), 4), "name": None},
            ]}

    anim = {"bones": {}, "slots": slots_tl}

    # Position `run`, `run_phase2` lifted onto y=0 ground plane, and align every standing rig to feet.x = 0, ground y = 0
    center_rig(anim, skel, r_run, 0.0, RUN_GROUND_LIFT)
    off_p2 = rig_pelvis(anatomies, r_run) - rig_pelvis(anatomies, r_p2)
    center_rig(anim, skel, r_p2, float(off_p2[0]), float(off_p2[1]) + RUN_GROUND_LIFT)
    seen_mid = set()
    for rig, _, _ in mid_segments:
        if rig in seen_mid:
            continue
        seen_mid.add(rig)
        fa = rig_feet_anchor(anatomies, rig)
        center_rig(anim, skel, rig, float(-fa[0]), 0.0)

    # Clone `root` hop strictly for start & end run cycles; hold `root` rock-solid at (0, 0) / (1, 1)
    # across the entire standing window [t_run .. t_end_run] so IK-locked feet NEVER slide!
    r_tr_start = copy.deepcopy(run_anim["bones"]["root"]["translate"])
    r_sc_start = copy.deepcopy(run_anim["bones"]["root"]["scale"])
    r_tr_end = _shift_timeline_keys(run_anim["bones"]["root"]["translate"], t_end_run)
    r_sc_end = _shift_timeline_keys(run_anim["bones"]["root"]["scale"], t_end_run)

    t_in_prev = round(t_run - 0.001, 4)
    t_out_prev = round(t_end_run - 0.001, 4)
    r_tr_start[-1]["time"] = t_in_prev
    r_tr_start[-1].update(_step_curve())
    r_sc_start[-1]["time"] = t_in_prev
    r_sc_start[-1].update(_step_curve())

    tr_mid = [
        {"time": round(t_run, 4), "x": 0.0, "y": 0.0},
        dict({"time": t_out_prev, "x": 0.0, "y": 0.0}, **_step_curve()),
    ]
    sc_mid = [
        {"time": round(t_run, 4), "x": 1.0, "y": 1.0},
        dict({"time": t_out_prev, "x": 1.0, "y": 1.0}, **_step_curve()),
    ]
    anim["bones"]["root"] = {
        "translate": r_tr_start + tr_mid + r_tr_end,
        "scale": r_sc_start + sc_mid + r_sc_end,
    }

    # Clone ALL bone timelines of `run` and `run_phase2` into both [0..t_run] and [t_end_run..T]
    run_prefixes = (f"{r_run}_", f"{r_p2}_")
    for bname, b_tl in run_anim["bones"].items():
        if not bname.startswith(run_prefixes):
            continue
        dst = anim["bones"].setdefault(bname, {})
        for kind, keys in b_tl.items():
            dst[kind] = copy.deepcopy(keys) + _shift_timeline_keys(keys, t_end_run)

    return anim, t_end_run, T


STATIC_IK_RIG_SET = {
    "stand", "seeds_1", "seeds_2", "seeds_3", "bag_1", "bag_2", "bag_3", "muscle",
}


def _eval_tl_val(keys, t, kind):
    """Evaluate a Spine timeline (`translate`, `rotate`, `scale`) at time `t`."""
    if not keys:
        if kind == "rotate":
            return 0.0
        if kind == "scale":
            return (1.0, 1.0)
        return (0.0, 0.0)

    def _kval(k):
        if kind == "rotate":
            return float(k.get("angle", 0.0))
        if kind == "scale":
            return (float(k.get("x", 1.0)), float(k.get("y", 1.0)))
        return (float(k.get("x", 0.0)), float(k.get("y", 0.0)))

    if t <= keys[0]["time"] + 1e-6:
        return _kval(keys[0])
    if t >= keys[-1]["time"] - 1e-6:
        return _kval(keys[-1])

    for k0, k1 in zip(keys[:-1], keys[1:]):
        t0, t1 = float(k0["time"]), float(k1["time"])
        if t0 - 1e-6 <= t <= t1 + 1e-6:
            if k0.get("curve") == "stepped" or (t1 - t0) < 1e-7:
                return _kval(k0)
            u = max(0.0, min(1.0, (t - t0) / (t1 - t0)))
            if isinstance(k0.get("curve"), (list, tuple, float, int)):
                u = _smoothstep(u)
            v0, v1 = _kval(k0), _kval(k1)
            if kind == "rotate":
                return v0 + (v1 - v0) * u
            return (v0[0] + (v1[0] - v0[0]) * u, v0[1] + (v1[1] - v0[1]) * u)
    return _kval(keys[-1])


def _eval_rig_fk(anim, skel, rig, t):
    """Forward kinematics for `rig` at time `t` using current `anim['bones']` timelines.
    Returns `{bname: (M3x3, world_ang_deg, length)}` for `root`, `rig`, and all `{rig}_*` bones."""
    bones_tl = anim["bones"]
    Wd = {}
    Ang = {}
    Len = {}
    prefix = f"{rig}_"

    def _local_mat(b):
        n = b["name"]
        tl = bones_tl.get(n, {})
        tx, ty = _eval_tl_val(tl.get("translate"), t, "translate")
        rot = _eval_tl_val(tl.get("rotate"), t, "rotate")
        sx, sy = _eval_tl_val(tl.get("scale"), t, "scale")
        x = float(b.get("x", 0.0)) + tx
        y = float(b.get("y", 0.0)) + ty
        a = float(b.get("rotation", 0.0)) + rot
        rad = math.radians(a)
        c, s = math.cos(rad), math.sin(rad)
        M = np.array([
            [c * sx, -s * sy, x],
            [s * sx,  c * sy, y],
            [0.0,     0.0,    1.0],
        ], dtype=float)
        return M, a

    for b in skel["bones"]:
        n = b["name"]
        if n == "root":
            M, a = _local_mat(b)
            Wd[n] = M
            Ang[n] = a
            Len[n] = float(b.get("length", 0.0))
        elif n == rig or n.startswith(prefix):
            p = b.get("parent")
            if p not in Wd:
                continue
            Ml, a = _local_mat(b)
            Wd[n] = Wd[p] @ Ml
            Ang[n] = Ang[p] + a
            Len[n] = float(b.get("length", 0.0))
    return Wd, Ang, Len


def _overlay_bone_delta(anim, bname, kind, t_start, t_end, delta, ramp_up=True, n_samples=8, clamp_fn=None):
    """Additively blend `delta` onto `anim['bones'][bname][kind]` across `[t_start, t_end]`
    using a smoothstep ramp (0->1 if ramp_up else 1->0), preserving all keys outside the window."""
    if t_end <= t_start + 1e-5:
        return
    btl = anim["bones"].setdefault(bname, {})
    orig = copy.deepcopy(btl.get(kind, []))

    # Sample union of existing key times in [t_start, t_end] + uniform grid
    times = [t_start + (t_end - t_start) * i / n_samples for i in range(n_samples + 1)]
    for k in orig:
        kt = float(k["time"])
        if t_start + 1e-4 < kt < t_end - 1e-4:
            times.append(kt)
    times.sort()
    uniq_t = []
    for tv in times:
        if not uniq_t or tv - uniq_t[-1] > 1e-4:
            uniq_t.append(tv)

    def _make_key(t, val):
        if kind == "rotate":
            return {"time": round(float(t), 4), "angle": round(float(val), 3)}
        return {"time": round(float(t), 4), "x": round(float(val[0]), 3), "y": round(float(val[1]), 3)}

    new_seg = []
    for tv in uniq_t:
        u = max(0.0, min(1.0, (tv - t_start) / (t_end - t_start)))
        w = _smoothstep(u) if ramp_up else (1.0 - _smoothstep(u))
        base = _eval_tl_val(orig, tv, kind)
        if kind == "rotate":
            val = base + w * float(delta)
        else:
            val = (base[0] + w * float(delta[0]), base[1] + w * float(delta[1]))
        if clamp_fn is not None:
            val = clamp_fn(val, tv)
        new_seg.append(_make_key(tv, val))

    before = [k for k in orig if float(k["time"]) < t_start - 1e-4]
    after = [k for k in orig if float(k["time"]) > t_end + 1e-4]

    # Prevent the peak delta at t_swap from bleeding into another visibility window of the same rig
    if ramp_up and after:
        t_reset = round(t_end + 0.002, 4)
        if float(after[0]["time"]) > t_reset + 1e-4:
            new_seg[-1].update(_step_curve())
            new_seg.append(_make_key(t_reset, _eval_tl_val(orig, t_reset, kind)))
    elif (not ramp_up) and before:
        t_reset = round(t_start - 0.002, 4)
        if float(before[-1]["time"]) < t_reset - 1e-4:
            rk = _make_key(t_reset, _eval_tl_val(orig, t_reset, kind))
            rk.update(_step_curve())
            before.append(rk)

    btl[kind] = before + new_seg + after


def _apply_meet_halfway_transition(anim, skel, anatomies, rig_a, rig_b, t_swap,
                                   lead_in=0.20, lead_out=0.20,
                                   match_body_pos=True, match_arms=True,
                                   sym_arm_lift=False):
    """Apply skill-based meet-halfway morphing across a rig swap `rig_a -> rig_b` at `t_swap`:
    - `rig_a` smoothly moves toward the midpoint pose over `[t_swap - lead_in, t_swap]`.
    - `rig_b` starts at the midpoint pose at `t_swap` and eases back to its own animation over `[t_swap, t_swap + lead_out]`.
    - Arms use rotation ONLY (0 px translate) so they never detach from shoulders.
    - Standing IK rigs clamp `body.translate` strictly inside leg reach (`y <= 0`, `dist(hip, ik) <= L1 + L2`)
      so feet remain 100% stationary on the ground.
    """
    Wa, Aa, La = _eval_rig_fk(anim, skel, rig_a, t_swap)
    Wb, Ab, Lb = _eval_rig_fk(anim, skel, rig_b, t_swap)

    def _bone_end(W, L, bname):
        M = W[bname]
        return (M @ np.array([L[bname], 0.0, 1.0]))[:2]

    def _clamp(val, lo, hi):
        return max(lo, min(hi, float(val)))

    def _role_chain(rig, base_prefix):
        """Return ordered segment roles matching `base_prefix` (+ `_part2`, `_part3`, ...)."""
        out = []
        if _bone_exists(skel, f"{rig}_{base_prefix}"):
            out.append(base_prefix)
            idx = 2
            while _bone_exists(skel, f"{rig}_{base_prefix}_part{idx}"):
                out.append(f"{base_prefix}_part{idx}")
                idx += 1
        return out

    def _make_static_body_clamp(rig):
        """Ensure `body.translate` keeps both IK legs strictly within reachable length (zero foot lift/slide)."""
        ana = anatomies[rig]
        leg_specs = []
        for cname in ("leg_near", "leg_far"):
            segs = ana["chain_segments"].get(cname)
            if segs and len(segs) >= 2:
                if len(segs) >= 3 and segs[-1][0].endswith("_foot"):
                    hip0 = np.asarray(segs[-3][1], float)
                    knee0 = np.asarray(segs[-3][2], float)
                    low_end = np.asarray(segs[-2][2], float)
                else:
                    hip0 = np.asarray(segs[0][1], float)
                    knee0 = np.asarray(segs[0][2], float)
                    low_end = np.asarray(segs[1][2], float)
                L1 = float(np.linalg.norm(knee0 - hip0))
                L2 = float(np.linalg.norm(low_end - knee0))
                leg_specs.append((hip0, low_end, (L1 + L2) * 0.9985))

        def _clamp_fn(val, _t):
            dx = _clamp(val[0], -22.0, 22.0)
            dy = _clamp(val[1], -30.0, 0.0)
            # If horizontal shift stretches either leg past L1+L2, drop dy just enough to keep IK exact
            for hip0, ik_p, max_r in leg_specs:
                vx = (hip0[0] + dx) - ik_p[0]
                vy = (hip0[1] + dy) - ik_p[1]
                dist = math.hypot(vx, vy)
                if dist > max_r and abs(vx) < max_r:
                    max_vy = math.sqrt(max(0.0, max_r * max_r - vx * vx))
                    dy = min(dy, (ik_p[1] + max_vy) - hip0[1])
            return (dx, _clamp(dy, -32.0, 0.0))

        return _clamp_fn

    # --- 1. Pelvis / body position & tilt ---
    d_body_rot_a = d_body_rot_b = 0.0
    ba, bb = f"{rig_a}_body", f"{rig_b}_body"
    if ba in Wa and bb in Wb:
        if match_body_pos:
            pa, pb = _mat_pos(Wa[ba]), _mat_pos(Wb[bb])
            dp = pb - pa
            lim_a = 20.0 if rig_a in STATIC_IK_RIG_SET else 32.0
            lim_b = 20.0 if rig_b in STATIC_IK_RIG_SET else 32.0
            da_xy = (_clamp(0.5 * dp[0], -lim_a, lim_a), _clamp(0.5 * dp[1], -lim_a, lim_a))
            db_xy = (_clamp(-0.5 * dp[0], -lim_b, lim_b), _clamp(-0.5 * dp[1], -lim_b, lim_b))
            clamp_a = _make_static_body_clamp(rig_a) if rig_a in STATIC_IK_RIG_SET else None
            clamp_b = _make_static_body_clamp(rig_b) if rig_b in STATIC_IK_RIG_SET else None
            _overlay_bone_delta(anim, ba, "translate", t_swap - lead_in, t_swap, da_xy, ramp_up=True, clamp_fn=clamp_a)
            _overlay_bone_delta(anim, bb, "translate", t_swap, t_swap + lead_out, db_xy, ramp_up=False, clamp_fn=clamp_b)

        ang_ba, ang_bb = Aa[ba], Ab[bb]
        d_br = _wrap_deg(ang_bb - ang_ba)
        # Keep `body.rotate` at 0 on static IK rigs so hip sockets never lift past L1+L2 (zero foot drift);
        # torso lean difference is absorbed cleanly by `chest` below.
        d_body_rot_a = 0.0 if rig_a in STATIC_IK_RIG_SET else _clamp(0.5 * d_br, -10.0, 10.0)
        d_body_rot_b = 0.0 if rig_b in STATIC_IK_RIG_SET else _clamp(-0.5 * d_br, -10.0, 10.0)
        if abs(d_body_rot_a) > 1e-4:
            _overlay_bone_delta(anim, ba, "rotate", t_swap - lead_in, t_swap, d_body_rot_a, ramp_up=True)
        if abs(d_body_rot_b) > 1e-4:
            _overlay_bone_delta(anim, bb, "rotate", t_swap, t_swap + lead_out, d_body_rot_b, ramp_up=False)

    # --- 2. Chest / torso lean (distributed across chest + chest_part2 if split) ---
    d_ch_a = d_ch_b = 0.0
    ch_chain_a = _role_chain(rig_a, "chest")
    ch_chain_b = _role_chain(rig_b, "chest")
    if ch_chain_a and ch_chain_b:
        p0a = _mat_pos(Wa[f"{rig_a}_{ch_chain_a[0]}"])
        p1a = _bone_end(Wa, La, f"{rig_a}_{ch_chain_a[-1]}")
        p0b = _mat_pos(Wb[f"{rig_b}_{ch_chain_b[0]}"])
        p1b = _bone_end(Wb, Lb, f"{rig_b}_{ch_chain_b[-1]}")
        ang_ca = math.degrees(math.atan2(p1a[1] - p0a[1], p1a[0] - p0a[0])) + d_body_rot_a
        ang_cb = math.degrees(math.atan2(p1b[1] - p0b[1], p1b[0] - p0b[0])) + d_body_rot_b
        d_ch = _wrap_deg(ang_cb - ang_ca)
        d_ch_a = _clamp(0.5 * d_ch, -18.0, 18.0)
        d_ch_b = _clamp(-0.5 * d_ch, -18.0, 18.0)
        for r in ch_chain_a:
            _overlay_bone_delta(anim, f"{rig_a}_{r}", "rotate", t_swap - lead_in, t_swap,
                                d_ch_a / len(ch_chain_a), ramp_up=True)
        for r in ch_chain_b:
            _overlay_bone_delta(anim, f"{rig_b}_{r}", "rotate", t_swap, t_swap + lead_out,
                                d_ch_b / len(ch_chain_b), ramp_up=False)

    # --- 3. Head angle (neck-level blend so head doesn't snap) ---
    hd_chain_a = _role_chain(rig_a, "head")
    hd_chain_b = _role_chain(rig_b, "head")
    if hd_chain_a and hd_chain_b:
        p0a = _mat_pos(Wa[f"{rig_a}_{hd_chain_a[0]}"])
        p1a = _bone_end(Wa, La, f"{rig_a}_{hd_chain_a[-1]}")
        p0b = _mat_pos(Wb[f"{rig_b}_{hd_chain_b[0]}"])
        p1b = _bone_end(Wb, Lb, f"{rig_b}_{hd_chain_b[-1]}")
        ang_ha = math.degrees(math.atan2(p1a[1] - p0a[1], p1a[0] - p0a[0])) + d_body_rot_a + d_ch_a
        ang_hb = math.degrees(math.atan2(p1b[1] - p0b[1], p1b[0] - p0b[0])) + d_body_rot_b + d_ch_b
        d_hd = _wrap_deg(ang_hb - ang_ha)
        d_hd_a = _clamp(0.5 * d_hd, -22.0, 22.0)
        d_hd_b = _clamp(-0.5 * d_hd, -22.0, 22.0)
        _overlay_bone_delta(anim, f"{rig_a}_head", "rotate", t_swap - lead_in, t_swap, d_hd_a, ramp_up=True)
        _overlay_bone_delta(anim, f"{rig_b}_head", "rotate", t_swap, t_swap + lead_out, d_hd_b, ramp_up=False)

    # --- 4. Arms (`arm_near`, `arm_far`): rotation-ONLY meet-halfway (zero shoulder detachment!) ---
    if match_arms:
        torso_delta_a = d_body_rot_a + d_ch_a
        torso_delta_b = d_body_rot_b + d_ch_b
        for side in ("arm_near", "arm_far"):
            up_a = _role_chain(rig_a, side)
            up_b = _role_chain(rig_b, side)
            if not up_a or not up_b:
                continue
            p0a = _mat_pos(Wa[f"{rig_a}_{up_a[0]}"])
            p1a = _bone_end(Wa, La, f"{rig_a}_{up_a[-1]}")
            p0b = _mat_pos(Wb[f"{rig_b}_{up_b[0]}"])
            p1b = _bone_end(Wb, Lb, f"{rig_b}_{up_b[-1]}")
            ang_sha = math.degrees(math.atan2(p1a[1] - p0a[1], p1a[0] - p0a[0])) + torso_delta_a
            ang_shb = math.degrees(math.atan2(p1b[1] - p0b[1], p1b[0] - p0b[0])) + torso_delta_b
            d_sh = _wrap_deg(ang_shb - ang_sha)
            corr_sha = _clamp(0.5 * d_sh, -36.0, 36.0)
            corr_shb = _clamp(-0.5 * d_sh, -36.0, 36.0)
            for r in up_a:
                _overlay_bone_delta(anim, f"{rig_a}_{r}", "rotate", t_swap - lead_in, t_swap,
                                    corr_sha / len(up_a), ramp_up=True)
            for r in up_b:
                _overlay_bone_delta(anim, f"{rig_b}_{r}", "rotate", t_swap, t_swap + lead_out,
                                    corr_shb / len(up_b), ramp_up=False)

            # Forearm meet-halfway (distributed across `*_lower` + `*_lower_part2` if split)
            lo_a = _role_chain(rig_a, f"{side}_lower")
            lo_b = _role_chain(rig_b, f"{side}_lower")
            if lo_a and lo_b:
                e0a = _mat_pos(Wa[f"{rig_a}_{lo_a[0]}"])
                e1a = _bone_end(Wa, La, f"{rig_a}_{lo_a[-1]}")
                e0b = _mat_pos(Wb[f"{rig_b}_{lo_b[0]}"])
                e1b = _bone_end(Wb, Lb, f"{rig_b}_{lo_b[-1]}")
                ang_ela = math.degrees(math.atan2(e1a[1] - e0a[1], e1a[0] - e0a[0])) + torso_delta_a + corr_sha
                ang_elb = math.degrees(math.atan2(e1b[1] - e0b[1], e1b[0] - e0b[0])) + torso_delta_b + corr_shb
                d_el = _wrap_deg(ang_elb - ang_ela)
                # Ensure outward symmetric arc when lifting both forearms from guard up into double-bicep flex
                if sym_arm_lift:
                    if side == "arm_near" and d_el > 0.0:
                        d_el -= 360.0
                    elif side == "arm_far" and d_el < 0.0:
                        d_el += 360.0
                corr_ela = _clamp(0.5 * d_el, -44.0, 44.0)
                corr_elb = _clamp(-0.5 * d_el, -44.0, 44.0)
                for r in lo_a:
                    _overlay_bone_delta(anim, f"{rig_a}_{r}", "rotate", t_swap - lead_in, t_swap,
                                        corr_ela / len(lo_a), ramp_up=True)
                for r in lo_b:
                    _overlay_bone_delta(anim, f"{rig_b}_{r}", "rotate", t_swap, t_swap + lead_out,
                                        corr_elb / len(lo_b), ramp_up=False)


# ---------------------------------------------------------------------------
# 11. SEEDS + MUSCLE COMBINED (6.18 s, loop):
#     `run` (0.84s) -> `seeds_1` (show cone + squash/stretch, 0.64s) ->
#     `seeds_2` (strong cone squeeze + fast high Popeye seed arc, 0.66s) ->
#     `seeds_3` (combat stance, 8 fast intense chews + symmetric bent near arm, 1.80s) ->
#     `muscle` (double-bicep power transform & flex, 1.40s) -> `run` (0.84s)
# ---------------------------------------------------------------------------
def build_seeds(skel, anatomies, run_anim=None):
    if run_anim is None:
        run_anim = build_run(skel, anatomies)

    t_s1  = RUN_BASE_T      # 0.84 s: start `seeds_1` (looks at camera with cone)
    t_s2  = t_s1 + 0.64     # 1.48 s: start `seeds_2` (strong squeeze, fast high seed arc)
    t_s3  = t_s2 + 0.52     # 2.00 s: start `seeds_3` (snappy mouth-close right as seeds land + 8 fast chews)
    t_mus = t_s3 + 1.80     # 3.80 s: start `muscle`  (transforms into buff flex)
    t_end = t_mus + 1.40    # 5.20 s: return to canonical `run` cycle (-> 6.04 s)

    ra, rb, rc, rm = "seeds_1", "seeds_2", "seeds_3", "muscle"
    anim, t_end_run, T = _init_run_bookended_anim(
        skel, anatomies, run_anim,
        [(ra, t_s1, t_s2), (rb, t_s2, t_s3), (rc, t_s3, t_mus), (rm, t_mus, t_end)],
    )

    # -----------------------------------------------------------------------
    # Phase A: `seeds_1` (0.84 -> 1.48): seamless brake from `run`, proudly presents cone
    #          with expressive squash & stretch, then coils into strong anticipation squeeze
    # -----------------------------------------------------------------------
    set_keys(anim, skel, ra, "body", "translate", [
        (t_s1, 0.0, -16.0), (t_s1 + 0.15, 0.0, 0.0), (t_s1 + 0.36, 0.0, -5.0), (t_s2, 0.0, -2.0),
    ])
    set_keys(anim, skel, ra, "chest", "scale", [
        (t_s1, 1.04, 0.96), (t_s1 + 0.15, 0.98, 1.03), (t_s1 + 0.36, 1.04, 0.96), (t_s2, 0.96, 1.05),
    ])
    set_keys(anim, skel, ra, "chest", "rotate", [
        (t_s1, -9.0), (t_s1 + 0.16, 1.0), (t_s1 + 0.36, -3.5), (t_s2, 12.0),
    ])
    set_keys(anim, skel, ra, "head", "rotate", [
        (t_s1, -5.0), (t_s1 + 0.16, 2.0), (t_s1 + 0.36, -2.5), (t_s2, 18.0),
    ])
    # Expressive cone presentation & anticipation squeeze on `arm_far_hand` (cone+fist bone)
    set_keys(anim, skel, ra, "arm_far_hand", "scale", [
        (t_s1,        0.92, 1.10),
        (t_s1 + 0.14, 1.20, 0.80),   # crisp stretch pop showing cone to viewer!
        (t_s1 + 0.28, 0.84, 1.20),   # rubbery squash settle
        (t_s1 + 0.42, 1.06, 0.94),
        (t_s1 + 0.54, 1.24, 0.72),   # strong anticipation hand-grip squeeze right before `seeds_2`!
        (t_s2,        1.16, 0.82),
    ])
    set_keys(anim, skel, ra, "arm_far_hand", "rotate", [
        (t_s1, -5.0), (t_s1 + 0.14, 6.0), (t_s1 + 0.28, -4.0), (t_s1 + 0.54, 8.0), (t_s2, 6.0),
    ])
    set_keys(anim, skel, ra, "arm_far_lower", "scale", [
        (t_s1, 0.96, 1.04), (t_s1 + 0.14, 1.08, 0.90), (t_s1 + 0.28, 0.92, 1.09),
        (t_s1 + 0.54, 1.10, 0.88), (t_s2, 1.04, 0.95),
    ])
    set_keys(anim, skel, ra, "arm_far_lower", "rotate", [
        (t_s1, -4.0), (t_s1 + 0.16, 4.0), (t_s1 + 0.36, -3.0), (t_s2, 12.0),
    ])
    set_keys(anim, skel, ra, "arm_far", "rotate", [
        (t_s1, -6.0), (t_s1 + 0.16, 4.0), (t_s1 + 0.36, -6.0), (t_s2, 18.0),
    ])
    set_keys(anim, skel, ra, "arm_near", "rotate", [
        (t_s1, 4.0), (t_s1 + 0.20, 0.0), (t_s2, -10.0),
    ])

    # -----------------------------------------------------------------------
    # Phase B: `seeds_2` (1.48 -> 2.00): HEAVY fist squeeze on the cone with punchy
    #          squash & stretch; seeds + particles rocket HIGHER & FASTER into mouth,
    #          then mouth snaps shut immediately on arrival (`t_s3 = t_s2 + 0.52`)!
    # -----------------------------------------------------------------------
    t_cloud_show = round(t_s2 + 0.05, 4)
    t_cloud_hide = round(t_s2 + 0.50, 4)   # snappy 0.45s high arc; mouth closes right on arrival (0.02s later)
    for sname, att in skel["rig_slots"][rb]:
        if att == "seeds_cloud":
            anim["slots"][sname] = {"attachment": [
                {"time": 0.0, "name": None},
                {"time": t_cloud_show, "name": att},
                {"time": t_cloud_hide, "name": None},
            ]}

    # Body / chest / head punch down with squeeze, tilt back to catch fast high arc, then snap shut into `seeds_3`
    set_keys(anim, skel, rb, "body", "translate", [
        (t_s2, 0.0, -2.0), (t_s2 + 0.09, 0.0, -9.0), (t_s2 + 0.26, 0.0, -1.5),
        (t_s2 + 0.43, 0.0, -3.5), (t_s3, 0.0, -6.5),
    ])
    set_keys(anim, skel, rb, "chest", "scale", [
        (t_s2, 0.97, 1.04), (t_s2 + 0.09, 1.06, 0.94), (t_s2 + 0.26, 0.97, 1.04),
        (t_s2 + 0.44, 1.03, 0.97), (t_s3, 1.05, 0.95),
    ])
    set_keys(anim, skel, rb, "chest", "rotate", [
        (t_s2, 2.0), (t_s2 + 0.10, 6.0), (t_s2 + 0.36, 3.5), (t_s2 + 0.46, -2.0), (t_s3, -8.0),
    ])
    set_keys(anim, skel, rb, "head", "rotate", [
        (t_s2, 3.0), (t_s2 + 0.11, 8.5), (t_s2 + 0.38, 5.5), (t_s2 + 0.46, -1.0), (t_s3, -12.0),
    ])

    # Punchy hand-squeeze squash & stretch directly on the cone bone (`arm_far_lower_part2`)
    # Bone axis = along cone length -> scaleY < 1 crushes cone width tightly in the fist, scaleX > 1 shoots length!
    # Key `_part2` BEFORE `_lower` so split auto-follow doesn't overwrite it.
    set_keys(anim, skel, rb, "arm_far_lower_part2", "scale", [
        (t_s2,        0.92, 1.12),   # inflated pre-crush cone
        (t_s2 + 0.05, 1.32, 0.62),   # MAX CRUSH SQUEEZE — fist violently squeezes the paper cone!
        (t_s2 + 0.10, 1.24, 0.68),   # hold tight pressure as seeds erupt out
        (t_s2 + 0.19, 0.82, 1.22),   # elastic recoil bounce-back after burst
        (t_s2 + 0.29, 1.08, 0.92),   # secondary damped snap
        (t_s2 + 0.40, 1.00, 1.00),
        (t_s3,        1.00, 1.00),
    ])
    set_keys(anim, skel, rb, "arm_far_lower_part2", "rotate", [
        (t_s2, -3.0), (t_s2 + 0.05, 7.0), (t_s2 + 0.19, -5.0), (t_s2 + 0.32, 1.5), (t_s3, 0.0),
    ])
    set_keys(anim, skel, rb, "arm_far_lower", "scale", [
        (t_s2,        0.95, 1.06),
        (t_s2 + 0.05, 1.16, 0.80),   # wrist & forearm tense hard into the squeeze
        (t_s2 + 0.19, 0.90, 1.12),   # recoil
        (t_s2 + 0.32, 1.02, 0.98),
        (t_s3,        1.00, 1.00),
    ])
    set_keys(anim, skel, rb, "arm_far_lower", "rotate", [
        (t_s2, -2.5), (t_s2 + 0.06, 5.5), (t_s2 + 0.20, 1.0), (t_s2 + 0.38, -1.5), (t_s3, -8.0),
    ])
    set_keys(anim, skel, rb, "arm_far", "rotate", [
        (t_s2, -2.0), (t_s2 + 0.06, 4.0), (t_s2 + 0.20, 0.5), (t_s2 + 0.38, -2.5), (t_s3, -10.0),
    ])
    set_keys(anim, skel, rb, "arm_near", "rotate", [
        (t_s2, -4.0), (t_s2 + 0.12, 5.0), (t_s2 + 0.38, 2.0), (t_s3, 12.0),
    ])

    # Higher, faster Popeye seed cloud arc straight out of the squeezed cone rim into open mouth!
    n_arc = 16
    p0 = np.array([-28.0, -122.0])   # dead-center inside squeezed newspaper cone rim!
    p1 = np.array([-54.0, 225.0])    # rockets high & fast out along the cone axis (+127 px higher!)
    p2 = np.array([-206.0, 235.0])   # tall Popeye apex high over forehead (+125 px higher!)
    p3 = np.array([-252.0, -252.0])  # bullseye dive into open mouth cavity
    cloud_tr, cloud_rot, cloud_sc = [], [], []
    for i in range(n_arc + 1):
        u = i / n_arc
        t = t_cloud_show + u * (t_cloud_hide - t_cloud_show)
        # Fast explosive launch (steeper initial slope), brief hang at high apex, snappy drop into mouth
        s = 0.50 * u + 0.50 * (u * u * (3.0 - 2.0 * u))
        omt = 1.0 - s
        pos = (omt ** 3) * p0 + 3 * (omt ** 2) * s * p1 + 3 * omt * (s ** 2) * p2 + (s ** 3) * p3
        cloud_tr.append((t, float(pos[0]), float(pos[1])))

        ang = -14.0 + 138.0 * (s ** 1.02)
        cloud_rot.append((t, ang))

        if u < 0.16:
            k_in = _smoothstep(u / 0.16)
            sx = 0.22 + 0.94 * k_in    # burst stretch on launch
            sy = 0.16 + 0.78 * k_in
        elif u > 0.76:
            k_out = _smoothstep((u - 0.76) / 0.24)
            sx = 1.04 * (1.0 - 0.86 * k_out)
            sy = 1.00 * (1.0 - 0.86 * k_out)
        else:
            mid_w = math.sin(math.pi * (u - 0.16) / 0.60)
            sx = 1.12 - 0.14 * mid_w
            sy = 0.96 + 0.12 * mid_w
        cloud_sc.append((t, sx, sy))

    set_keys(anim, skel, rb, "prop_cloud", "translate", cloud_tr, smooth=False)
    set_keys(anim, skel, rb, "prop_cloud", "rotate", cloud_rot, smooth=False)
    set_keys(anim, skel, rb, "prop_cloud", "scale", cloud_sc, smooth=False)

    # 6 single-seed particles (`seed_p1..p6`) shooting HIGHER & FASTER out of the squeezed cone rim!
    particle_specs = [
        # (idx, dt_start, dt_dur, p0_off, p1, p2, p3, rot0, rot_spin, base_sc, is_splash)
        (1, 0.05, 0.42, (-36.0,   4.0), (-105.0, 425.0), (-272.0, 420.0), (-256.0, -126.0),  -20.0,  520.0, 0.90, False),
        (2, 0.07, 0.43, (-22.0,  -4.0), (  32.0, 380.0), (-130.0, 405.0), (-248.0, -132.0),   15.0, -480.0, 0.80, False),
        (3, 0.09, 0.41, (-32.0,  -2.0), ( -70.0, 460.0), (-228.0, 455.0), (-258.0, -124.0),   45.0,  620.0, 0.74, False),
        (4, 0.10, 0.40, (-26.0,  -6.0), (   8.0, 290.0), (-160.0, 285.0), (-252.0, -130.0),  -40.0, -540.0, 0.84, False),
        # 2 crisp high pop-out splash seeds sparkling outward from the crushed rim
        (5, 0.05, 0.34, (-18.0,   6.0), (  70.0, 260.0), ( 130.0, 220.0), ( 150.0,   20.0),  -15.0, -640.0, 0.78, True),
        (6, 0.07, 0.34, (-40.0,   8.0), (-135.0, 335.0), (-190.0, 385.0), (-225.0,  310.0),   25.0,  600.0, 0.70, True),
    ]
    n_p = 12
    for pi, dt_s, dt_d, sp0, sp1, sp2, sp3, r0, rspin, bsc, is_splash in particle_specs:
        t_ps = round(t_s2 + dt_s, 4)
        t_pe = round(min(t_s3 - 0.01, t_ps + dt_d), 4)
        sname = next((sn for sn, _ in skel["rig_slots"][rb] if sn.endswith(f"_seed_p{pi}")), None)
        if sname:
            anim["slots"][sname] = {"attachment": [
                {"time": 0.0, "name": None},
                {"time": t_ps, "name": "seed_single"},
                {"time": t_pe, "name": None},
            ]}
        q0, q1, q2, q3 = map(np.array, (sp0, sp1, sp2, sp3))
        p_tr, p_rot, p_sc = [], [], []
        for j in range(n_p + 1):
            u = j / n_p
            t = t_ps + u * (t_pe - t_ps)
            s = 0.60 * u + 0.40 * (u * u * (3.0 - 2.0 * u))
            omt = 1.0 - s
            pos = (omt ** 3) * q0 + 3 * (omt ** 2) * s * q1 + 3 * omt * (s ** 2) * q2 + (s ** 3) * q3
            p_tr.append((t, float(pos[0]), float(pos[1])))
            p_rot.append((t, r0 + rspin * u))
            if u < 0.14:
                sc_m = 0.25 + 0.75 * _smoothstep(u / 0.14)
            elif is_splash and u > 0.55:
                sc_m = 1.0 - 0.90 * _smoothstep((u - 0.55) / 0.45)
            elif not is_splash and u > 0.78:
                sc_m = 1.0 - 0.82 * _smoothstep((u - 0.78) / 0.22)
            else:
                sc_m = 1.0
            p_sc.append((t, bsc * sc_m, bsc * sc_m))
        srole = f"seed_p{pi}"
        set_keys(anim, skel, rb, srole, "translate", p_tr, smooth=False)
        set_keys(anim, skel, rb, srole, "rotate", p_rot, smooth=False)
        set_keys(anim, skel, rb, srole, "scale", p_sc, smooth=False)

    # -----------------------------------------------------------------------
    # Phase C: `seeds_3` (2.14 -> 3.94): combat stance, 8 FAST & INTENSE chews on `cheek`,
    #          near arm bent tighter inward to match far arm symmetrically!
    # -----------------------------------------------------------------------
    n_chews = 8
    chew_dur = 1.52                 # 8 rapid intense chews x 0.19s each -> ends at 3.66s
    t_gulp = t_s3 + chew_dur        # 3.66 -> 3.94 (0.28s swallow + power coil into `muscle`)
    n_s3 = 84

    bd_tr, ch_rot, ch_sc, hd_rot = [], [], [], []
    ck_tr, ck_rot, ck_sc = [], [], []
    an_rot, anl_rot, anh_rot = [], [], []
    af_rot, afl_rot = [], []

    for i in range(n_s3 + 1):
        u_all = i / n_s3
        t = t_s3 + u_all * (t_mus - t_s3)

        if t <= t_gulp:
            u_c = (t - t_s3) / chew_dur
            phi = 2.0 * math.pi * n_chews * u_c
            # Crisp snappy chewing wave in [0, 1] peaking 8 times rapidly
            chomp = (0.5 * (1.0 - math.cos(phi))) ** 0.82
            side = math.sin(phi)
            in_env = _smoothstep((t - t_s3) / 0.08)

            # High-energy circular cheek chew (stronger chomp squash/stretch, zero jaw seam)
            ck_dx = (-5.0 + 10.5 * chomp + 3.4 * side) * in_env
            ck_dy = (7.5 - 21.5 * chomp) * in_env
            ck_a = (-7.5 + 22.5 * chomp) * in_env
            ck_sx = 1.0 + (0.14 - 0.28 * chomp) * in_env
            ck_sy = 1.0 + (-0.08 + 0.25 * chomp) * in_env

            # Energetic grounded fighting-stance rhythm (feet locked via 2-bone IK; body y <= 0)
            by = -2.5 - 4.0 * chomp - 3.0 * (1.0 - in_env)
            ca = 2.6 * math.sin(phi - 0.35)
            csx = 1.0 + 0.024 * chomp
            csy = 1.0 - 0.024 * chomp
            ha = -4.2 * chomp + 1.6 * side

            # Near arm bends MUCH tighter inward (+38 deg at elbow, +14 deg at fist) so both elbows
            # & fists sit symmetrically on either side of the torso during intense chewing!
            an_a = -10.5 + 3.2 * math.sin(phi - 0.45)
            anl_a = 38.0 + 4.2 * math.sin(phi - 0.80)
            anh_a = 14.0 + 2.4 * math.sin(phi - 1.10)
            af_a = -2.5 - 3.2 * math.sin(phi - 0.45)
            afl_a = 2.5 - 4.2 * math.sin(phi - 0.80)
        else:
            # Final 0.28s: swallow gulp + symmetric power coil preparing for `muscle` meet-halfway morph
            u_g = (t - t_gulp) / (t_mus - t_gulp)
            gulp_up = _stumble_bump(u_g, 0.0, 0.35, 0.72)
            coil = _smoothstep(max(0.0, (u_g - 0.22) / 0.78))

            ck_dx = 4.5 * coil
            ck_dy = -7.0 * gulp_up - 4.5 * coil
            ck_a = 6.5 * gulp_up + 3.5 * coil
            ck_sx = 1.0 - 0.14 * max(gulp_up, coil)
            ck_sy = 1.0 - 0.08 * coil

            by = -2.5 - 9.5 * coil
            ca = 3.0 * gulp_up - 5.0 * coil
            csx = 1.0 + 0.060 * coil
            csy = 1.0 - 0.065 * coil
            ha = 6.0 * gulp_up - 5.0 * coil

            # Symmetric readiness coil right before meet-halfway lift into `muscle`
            an_a = -10.5 - 6.0 * coil
            anl_a = 38.0 - 16.0 * coil
            anh_a = 14.0 * (1.0 - coil)
            af_a = -2.5 + 6.0 * coil
            afl_a = 2.5 + 6.0 * coil

        bd_tr.append((t, 0.0, by))
        ch_rot.append((t, ca))
        ch_sc.append((t, csx, csy))
        hd_rot.append((t, ha))
        ck_tr.append((t, ck_dx, ck_dy))
        ck_rot.append((t, ck_a))
        ck_sc.append((t, ck_sx, ck_sy))
        an_rot.append((t, an_a))
        anl_rot.append((t, anl_a))
        anh_rot.append((t, anh_a))
        af_rot.append((t, af_a))
        afl_rot.append((t, afl_a))

    set_keys(anim, skel, rc, "body", "translate", bd_tr, smooth=False)
    set_keys(anim, skel, rc, "chest", "rotate", ch_rot, smooth=False)
    set_keys(anim, skel, rc, "chest", "scale", ch_sc, smooth=False)
    set_keys(anim, skel, rc, "head", "rotate", hd_rot, smooth=False)
    set_keys(anim, skel, rc, "cheek", "translate", ck_tr, smooth=False)
    set_keys(anim, skel, rc, "cheek", "rotate", ck_rot, smooth=False)
    set_keys(anim, skel, rc, "cheek", "scale", ck_sc, smooth=False)
    # Key `_hand` before `_lower` so rubber-hose auto-follow doesn't overwrite it
    set_keys(anim, skel, rc, "arm_near_hand", "rotate", anh_rot, smooth=False)
    set_keys(anim, skel, rc, "arm_near_lower", "rotate", anl_rot, smooth=False)
    set_keys(anim, skel, rc, "arm_near", "rotate", an_rot, smooth=False)
    set_keys(anim, skel, rc, "arm_far_lower", "rotate", afl_rot, smooth=False)
    set_keys(anim, skel, rc, "arm_far", "rotate", af_rot, smooth=False)

    # -----------------------------------------------------------------------
    # Phase D: `muscle` (3.94 -> 5.34): confident, rock-solid symmetric double-bicep power pose!
    #          Steady proud chest swell & crisp bicep lock (minimal micro-tension, zero shaky jitter),
    #          zero shoulder translate, and body.y <= 0 so both feet stay 100% locked to the ground.
    # -----------------------------------------------------------------------
    n_mus = 32
    m_tr, m_ch_sc, m_ch_rot, m_hd_rot = [], [], [], []
    m_an, m_anl, m_af, m_afl = [], [], [], []

    for i in range(n_mus + 1):
        u = i / n_mus
        t = t_mus + u * (t_end - t_mus)

        # Crisp pop-in [0..0.16], confident heroic hold with slow chest swell [0.16..0.80], release [0.80..1.0]
        pop_in = _smoothstep(u / 0.16) if u < 0.16 else 1.0
        overshoot = _stumble_bump(u, 0.07, 0.17, 0.30)
        release = _smoothstep((u - 0.80) / 0.20) if u > 0.80 else 0.0
        flex = pop_in * (1.0 - release)
        # Slow confident chest-out swell across the hold + barely perceptible bicep tension (no shaky jitter!)
        u_hold = max(0.0, min(1.0, (u - 0.16) / 0.64))
        swell = math.sin(math.pi * u_hold) * flex
        micro_tense = math.sin(2.0 * math.pi * u * 6.0) * (flex ** 2) * (1.0 - 0.7 * overshoot)

        # Keep body.y <= 0 so straight-leg IK stays planted with zero foot slide
        dip = -9.0 * (1.0 - pop_in) - 1.5 * (1.0 - overshoot) * flex - 14.0 * release
        m_tr.append((t, 0.0, dip))
        m_ch_sc.append((
            t,
            1.0 - 0.04 * (1.0 - pop_in) + 0.070 * flex + 0.025 * overshoot + 0.020 * swell,
            1.0 - 0.05 * (1.0 - pop_in) + 0.055 * flex + 0.020 * overshoot + 0.015 * swell - 0.02 * release,
        ))
        # Rock-steady torso & proud chin-up head (0 deg tremble!)
        m_ch_rot.append((t, 2.2 * flex + 1.0 * swell - 6.0 * release))
        m_hd_rot.append((t, 2.0 * flex + 0.8 * swell - 2.0 * release))

        # Mirror-symmetric confident double-bicep hold (only subtle 0.4 deg muscle tension on forearms)
        m_an.append((t, -11.5 * flex - 2.2 * overshoot - 1.5 * swell + 0.25 * micro_tense + 8.0 * release))
        m_anl.append((t, -6.5 * flex - 2.5 * overshoot - 2.0 * swell + 0.45 * micro_tense + 10.0 * release))
        m_af.append((t, 0.5 * flex + 2.2 * overshoot + 1.5 * swell - 0.25 * micro_tense - 8.0 * release))
        m_afl.append((t, 8.5 * flex + 2.5 * overshoot + 2.0 * swell - 0.45 * micro_tense - 10.0 * release))

    set_keys(anim, skel, rm, "body", "translate", m_tr, smooth=False)
    set_keys(anim, skel, rm, "chest", "scale", m_ch_sc, smooth=False)
    set_keys(anim, skel, rm, "chest", "rotate", m_ch_rot, smooth=False)
    set_keys(anim, skel, rm, "head", "rotate", m_hd_rot, smooth=False)
    set_keys(anim, skel, rm, "arm_near", "rotate", m_an, smooth=False)
    set_keys(anim, skel, rm, "arm_near_lower", "rotate", m_anl, smooth=False)
    set_keys(anim, skel, rm, "arm_far", "rotate", m_af, smooth=False)
    set_keys(anim, skel, rm, "arm_far_lower", "rotate", m_afl, smooth=False)

    # Meet-halfway rig transitions (skill principle: outgoing rig morphs 50% toward incoming rig,
    # incoming rig starts 50% toward outgoing rig so both meet at midpoint morph tension!)
    _apply_meet_halfway_transition(anim, skel, anatomies, "run", ra, t_s1, lead_in=0.16, lead_out=0.20, match_arms=False)
    _apply_meet_halfway_transition(anim, skel, anatomies, ra, rb, t_s2, lead_in=0.20, lead_out=0.20, match_arms=True)
    _apply_meet_halfway_transition(anim, skel, anatomies, rb, rc, t_s3, lead_in=0.16, lead_out=0.20, match_arms=True)
    _apply_meet_halfway_transition(anim, skel, anatomies, rc, rm, t_mus, lead_in=0.24, lead_out=0.24, match_arms=True, sym_arm_lift=True)
    _apply_meet_halfway_transition(anim, skel, anatomies, rm, "run", t_end, lead_in=0.22, lead_out=0.16, match_arms=False)
    return anim


# ---------------------------------------------------------------------------
# 12. BAG (2.96 s, loop):
#     `run` (0.84s) -> `bag_1` (0.48s) -> `bag_2` (0.30s) -> `bag_3` (0.50s) -> `run` (0.84s)
# ---------------------------------------------------------------------------
def build_bag(skel, anatomies, run_anim=None):
    if run_anim is None:
        run_anim = build_run(skel, anatomies)

    t0 = RUN_BASE_T         # 0.84 s: start `bag_1`
    t1 = t0 + 0.48          # 1.32 s: start `bag_2`
    t2 = t1 + 0.30          # 1.62 s: start `bag_3` (snappy 0.30s tuck phase!)
    t3 = t2 + 0.50          # 2.12 s: return to canonical `run` cycle (-> 2.96 s)

    ra, rb, rc = "bag_1", "bag_2", "bag_3"
    anim, t_end_run, T = _init_run_bookended_anim(
        skel, anatomies, run_anim,
        [(ra, t0, t1), (rb, t1, t2), (rc, t2, t3)],
    )

    # bag_1 (0.84 -> 1.32): seamless brake from `run`, shows bag (locked rigidly to thumb/hand,
    #        no size/slide), near hand rests on hip for most of the pose, then swings into bag_2!
    set_keys(anim, skel, ra, "body", "translate", [(t0, 0.0, -16.0), (t0 + 0.20, 0.0, -1.5), (t1, 0.0, -5.0)])
    set_keys(anim, skel, ra, "chest", "scale", [(t0, 1.02, 0.98), (t0 + 0.20, 0.98, 1.03), (t1, 1.04, 0.96)])
    set_keys(anim, skel, ra, "chest", "rotate", [(t0, -9.0), (t0 + 0.20, -2.0), (t1, 8.0)])
    set_keys(anim, skel, ra, "head", "rotate", [(t0, -5.0), (t0 + 0.20, 4.0), (t1, -8.0)])
    # Lock `arm_far_hand` at 0 deg (before keying `arm_far_lower`) & do NOT animate `prop_bag`
    # so the bag stays 100% locked to the thumb/palm with zero slide or size change.
    set_keys(anim, skel, ra, "arm_far_hand", "rotate", [(t0, 0.0), (t1, 0.0)])
    set_keys(anim, skel, ra, "arm_far", "rotate", [(t0, -6.0), (t0 + 0.16, 8.0), (t1, -18.0)])
    set_keys(anim, skel, ra, "arm_far_lower", "rotate", [(t0, 0.0), (t0 + 0.16, -6.0), (t1, 22.0)])
    # Keep near hand planted on the hip through 75% of `bag_1`, lifting only right before `bag_2`
    set_keys(anim, skel, ra, "arm_near", "rotate", [(t0, 0.0), (t0 + 0.36, 0.0), (t1, -7.0)])

    # bag_2 (1.32 -> 1.62): quick snappy jacket-open & bag tuck (bag stays rigidly locked to
    #        `arm_far_lower_part2` hand bone with constant 1.0x scale & zero slide along hand)!
    set_keys(anim, skel, rb, "body", "translate", [(t1, 0.0, -5.0), (t1 + 0.14, 0.0, -1.0), (t2, 0.0, -5.0)])
    set_keys(anim, skel, rb, "chest", "scale", [(t1, 1.04, 0.96), (t1 + 0.14, 0.97, 1.04), (t2, 1.04, 0.96)])
    set_keys(anim, skel, rb, "chest", "rotate", [(t1, 6.0), (t1 + 0.14, -3.0), (t2, -8.0)])
    set_keys(anim, skel, rb, "head", "rotate", [(t1, -6.0), (t1 + 0.14, 4.0), (t2, -6.0)])
    set_keys(anim, skel, rb, "arm_near", "rotate", [(t1, 6.0), (t1 + 0.13, -12.0), (t2, 12.0)])
    # Lock `arm_far_lower_part2` at 0 deg before keying `arm_far_lower` so wrist/hand + bag move as one unit
    set_keys(anim, skel, rb, "arm_far_lower_part2", "rotate", [(t1, 0.0), (t2, 0.0)])
    set_keys(anim, skel, rb, "arm_far", "rotate", [(t1, 8.0), (t1 + 0.15, -2.0), (t2, -8.0)])
    set_keys(anim, skel, rb, "arm_far_lower", "rotate", [(t1, -6.0), (t1 + 0.15, 2.0), (t2, 6.0)])

    # bag_3 (1.62 -> 2.12): near fist is ALREADY gripping the left jacket edge from frame 1,
    #        tucks & zips jacket closed, smug nod, then leans cleanly into `run` push-off!
    set_keys(anim, skel, rc, "body", "translate", [(t2, 0.0, -5.0), (t2 + 0.18, 0.0, -1.0), (t2 + 0.34, 0.0, -3.0), (t3, 0.0, -16.0)])
    set_keys(anim, skel, rc, "chest", "scale", [(t2, 1.05, 0.95), (t2 + 0.18, 0.97, 1.04), (t2 + 0.34, 1.01, 0.99), (t3, 1.03, 0.97)])
    set_keys(anim, skel, rc, "chest", "rotate", [(t2, -6.0), (t2 + 0.20, 4.0), (t2 + 0.34, 0.0), (t3, -9.0)])
    set_keys(anim, skel, rc, "head", "rotate", [(t2, -8.0), (t2 + 0.20, 6.0), (t2 + 0.34, 0.0), (t3, -2.0)])
    set_keys(anim, skel, rc, "arm_near_hand", "rotate", [(t2, 6.0), (t2 + 0.20, 10.0), (t3, 4.0)])
    set_keys(anim, skel, rc, "arm_near_lower", "rotate", [(t2, 14.0), (t2 + 0.20, 18.0), (t3, 10.0)])
    set_keys(anim, skel, rc, "arm_near", "rotate", [(t2, 8.0), (t2 + 0.20, 12.0), (t3, 6.0)])
    set_keys(anim, skel, rc, "arm_far", "rotate", [(t2, 10.0), (t2 + 0.20, -6.0), (t3, 0.0)])
    set_keys(anim, skel, rc, "arm_far_lower", "rotate", [(t2, -8.0), (t2 + 0.20, 6.0), (t3, 0.0)])

    # Meet-halfway rig transitions across every swap in `bag`
    # Keep `match_arms=False` across bag_1..3 because `bag_2`'s `arm_near` is an open jacket flap
    # and `bag_1`/`bag_2` forearms point opposite ways — hand-tuned arm keys above already meet cleanly.
    _apply_meet_halfway_transition(anim, skel, anatomies, "run", ra, t0, lead_in=0.16, lead_out=0.18, match_arms=False)
    _apply_meet_halfway_transition(anim, skel, anatomies, ra, rb, t1, lead_in=0.16, lead_out=0.13, match_arms=False)
    _apply_meet_halfway_transition(anim, skel, anatomies, rb, rc, t2, lead_in=0.13, lead_out=0.16, match_arms=False)
    _apply_meet_halfway_transition(anim, skel, anatomies, rc, "run", t3, lead_in=0.18, lead_out=0.16, match_arms=False)
    return anim


# ---------------------------------------------------------------------------
# 11. WATERMELON (`run` [0..0.84] -> `bag_1` with whole watermelon [0.84..1.68]:
#     snaps into hand immediately like `bag` at constant 100% scale -> swings AWAY
#     from head opening mouth -> snaps ONTO head with open mouth -> immediate `stand`
#     chewing [1.68..2.64] (near hand in pocket like idle, far arm `arm_stand_nosiga`
#     without cigarette, puffed cheek chewing + game-proportioned rinds dropping down
#     from mouth) -> `run` [2.64..3.48]: phase 1 chews while running, phase 2 smiles
#     with `run_fast` grin!)
# ---------------------------------------------------------------------------
def build_watermelon(skel, anatomies, run_anim=None):
    if run_anim is None:
        run_anim = build_run(skel, anatomies)

    t0 = RUN_BASE_T         # 0.84 s: start `bag_1` (watermelon appears immediately in hand, just like `bag`)
    t_hold = t0 + 0.36      # 1.20 s: begin windup AWAY from head
    t_away = t_hold + 0.26  # 1.46 s: peak away from head (mouth wide open)
    t1 = t_away + 0.22      # 1.68 s: slam ONTO open mouth -> instant cut to `stand` chewing!
    t2 = t1 + 0.96          # 2.64 s: exit `stand` -> 1 cycle `run` (phase 1 chew, phase 2 run_fast smile)

    ra, rc = "bag_1", "stand"
    anim, t_end_run, T = _init_run_bookended_anim(
        skel, anatomies, run_anim,
        [(ra, t0, t1), (rc, t1, t2)],
    )

    # -----------------------------------------------------------------------
    # Slot swaps for `bag_1` & `stand`
    # -----------------------------------------------------------------------
    t_mouth_open = round(t_hold + 0.08, 4)   # 1.28 s: mouth opens wide during windup away
    t_front = round(t_away + 0.08, 4)        # 1.54 s: swap watermelon above head as it reaches mouth

    bag_slot = next((sn for sn, att in skel["rig_slots"][ra] if att == "bag_straight"), None)
    face_slot = next((sn for sn, att in skel["rig_slots"][ra] if att == "face_grin"), None)
    if bag_slot:
        anim["slots"][bag_slot] = {"attachment": [
            {"time": 0.0, "name": None},
            {"time": round(t0, 4), "name": "watermelon_whole"},
            {"time": t_front, "name": None},
        ]}
    if "bag_1_s_wm_front" in anim["slots"]:
        anim["slots"]["bag_1_s_wm_front"] = {"attachment": [
            {"time": 0.0, "name": None},
            {"time": t_front, "name": "watermelon_whole"},
            {"time": round(t1, 4), "name": None},
        ]}
    if face_slot:
        anim["slots"][face_slot] = {"attachment": [
            {"time": 0.0, "name": None},
            {"time": round(t0, 4), "name": "face_grin"},
            {"time": t_mouth_open, "name": "face_scream_wink"},
            {"time": round(t1, 4), "name": None},
        ]}

    # Swap `stand` far arm to `arm_stand_nosiga` (same idle pose, no cigarette!) and face to chewing!
    stand_arm_slot = next((sn for sn, att in skel["rig_slots"][rc] if att == "arm_stand_siga"), None)
    stand_face_slot = next((sn for sn, att in skel["rig_slots"][rc] if att == "face_skeptic"), None)
    if stand_arm_slot:
        anim["slots"][stand_arm_slot] = {"attachment": [
            {"time": 0.0, "name": None},
            {"time": round(t1, 4), "name": "arm_stand_nosiga"},
            {"time": round(t2, 4), "name": None},
        ]}
    if stand_face_slot:
        anim["slots"][stand_face_slot] = {"attachment": [
            {"time": 0.0, "name": None},
            {"time": round(t1, 4), "name": "face_look_back"},
            {"time": round(t2, 4), "name": None},
        ]}
    if "stand_s_cheek" in anim["slots"]:
        anim["slots"]["stand_s_cheek"] = {"attachment": [
            {"time": 0.0, "name": None},
            {"time": round(t1, 4), "name": "eyes_squint"},
            {"time": round(t2, 4), "name": None},
        ]}

    # -----------------------------------------------------------------------
    # Phase A: `bag_1` (0.84 -> 1.68)
    #   - Do NOT key `prop_bag` translate/rotate/scale at all (exactly like `build_bag`):
    #     watermelon snaps straight into the palm/thumb at t0 at constant 100% scale,
    #     because Cocos flies the separate icon sprite to the player right before this clip!
    #   - 0.84..1.20: clean brake into `bag_1` stand holding watermelon like bag
    #   - 1.20..1.46: windup AWAY from head (arm swings right/CW, head leans back + opens mouth)
    #   - 1.46..1.68: fast snap ONTO head/open mouth (arm swings left/CCW, head leans into melon)
    # -----------------------------------------------------------------------
    set_keys(anim, skel, ra, "body", "translate", [
        (t0, 0.0, -16.0),
        (t0 + 0.18, 0.0, -1.5),    # crisp settle just like `bag_1`
        (t_hold, 0.0, -1.5),
        (t_away, 0.0, -5.0),       # windup coil
        (t1, 0.0, -7.5),           # crunch into bite
    ])
    set_keys(anim, skel, ra, "chest", "scale", [
        (t0, 1.02, 0.98),
        (t0 + 0.18, 0.98, 1.03),
        (t_hold, 0.99, 1.02),
        (t_away, 0.97, 1.04),
        (t1, 1.06, 0.94),
    ])
    set_keys(anim, skel, ra, "chest", "rotate", [
        (t0, -9.0),
        (t0 + 0.18, -2.0),
        (t_hold, -1.0),
        (t_away, 9.0),             # leans back AWAY from the watermelon hand
        (t1, -11.0),               # lunges forward INTO the watermelon
    ])
    set_keys(anim, skel, ra, "head", "rotate", [
        (t0, -5.0),
        (t0 + 0.18, 4.0),
        (t_hold, 3.0),
        (t_away, 16.0),            # head tilts back with wide-open mouth
        (t1, -10.0),               # snaps forward onto watermelon!
    ])

    # Lock `arm_far_hand` at 0 deg on hold (keyed before `arm_far_lower`) so watermelon rides hand rigidly like `bag`
    set_keys(anim, skel, ra, "arm_far_hand", "rotate", [
        (t0, 0.0), (t_hold, 0.0), (t_away, -6.0), (t1, 6.0),
    ])
    # Arm windup: negative (CW) pulls hand AWAY from head; positive (CCW) drives hand ONTO head/mouth!
    set_keys(anim, skel, ra, "arm_far", "rotate", [
        (t0, -6.0),
        (t0 + 0.16, 6.0),          # proud hold just like `bag_1`
        (t_hold, 4.0),
        (t_away, -22.0),           # OPPOSITE move: swings AWAY from head!
        (t1, 20.0),                # fast snap ONTO open mouth!
    ])
    set_keys(anim, skel, ra, "arm_far_lower", "rotate", [
        (t0, 0.0),
        (t0 + 0.16, -4.0),
        (t_hold, 0.0),
        (t_away, -24.0),           # extends forearm further AWAY from head
        (t1, 40.0),                # curls forearm right ONTO head/mouth!
    ])
    # Near arm stays planted on hip, shifts slightly during slam
    set_keys(anim, skel, ra, "arm_near", "rotate", [
        (t0, 0.0), (t_hold, 0.0), (t_away, -8.0), (t1, 12.0),
    ])

    # -----------------------------------------------------------------------
    # Phase B: `stand` (1.80 -> 2.76): near hand in pocket like `idle`, far arm
    #          in cigarette-free `arm_stand_nosiga` pose, 5 lively chews on `stand_cheek`,
    #          while 5 game-proportioned watermelon rinds drop straight down from his mouth!
    # -----------------------------------------------------------------------
    n_chews = 5
    dur_s = t2 - t1                 # 0.96 s
    n_s = 48

    bd_tr, ch_rot, ch_sc, hd_rot = [], [], [], []
    ck_tr, ck_rot, ck_sc = [], [], []
    af_rot, afl_rot = [], []

    for i in range(n_s + 1):
        u = i / n_s
        t = t1 + u * dur_s
        phi = 2.0 * math.pi * n_chews * u
        chomp = (0.5 * (1.0 - math.cos(phi))) ** 0.82
        side = math.sin(phi)
        in_env = _smoothstep((t - t1) / 0.06)
        out_lean = _smoothstep(max(0.0, (u - 0.78) / 0.22))

        ck_dx = (-5.0 + 10.5 * chomp + 3.4 * side) * in_env
        ck_dy = (7.5 - 21.5 * chomp) * in_env
        ck_a = (-7.5 + 22.5 * chomp) * in_env
        ck_sx = 1.0 + (0.14 - 0.28 * chomp) * in_env
        ck_sy = 1.0 + (-0.08 + 0.25 * chomp) * in_env

        # Relaxed gopnik chewing bounce (feet IK-locked to ground, body y <= 0)
        by = -2.5 - 3.5 * chomp - 9.0 * out_lean
        ca = 2.2 * math.sin(phi - 0.35) - 8.5 * out_lean
        csx = 1.0 + 0.020 * chomp
        csy = 1.0 - 0.020 * chomp
        ha = -4.2 * chomp + 1.5 * side - 3.0 * out_lean

        # Subtle natural bob on the cigarette-free far arm while chewing
        af_a = -2.0 + 3.5 * math.sin(phi - 0.50)
        afl_a = 3.0 + 5.0 * math.sin(phi - 0.85)

        bd_tr.append((t, 0.0, by))
        ch_rot.append((t, ca))
        ch_sc.append((t, csx, csy))
        hd_rot.append((t, ha))
        ck_tr.append((t, ck_dx, ck_dy))
        ck_rot.append((t, ck_a))
        ck_sc.append((t, ck_sx, ck_sy))
        af_rot.append((t, af_a))
        afl_rot.append((t, afl_a))

    set_keys(anim, skel, rc, "body", "translate", bd_tr, smooth=False)
    set_keys(anim, skel, rc, "chest", "rotate", ch_rot, smooth=False)
    set_keys(anim, skel, rc, "chest", "scale", ch_sc, smooth=False)
    set_keys(anim, skel, rc, "head", "rotate", hd_rot, smooth=False)
    set_keys(anim, skel, rc, "cheek", "translate", ck_tr, smooth=False)
    set_keys(anim, skel, rc, "cheek", "rotate", ck_rot, smooth=False)
    set_keys(anim, skel, rc, "cheek", "scale", ck_sc, smooth=False)
    set_keys(anim, skel, rc, "arm_far_lower", "rotate", afl_rot, smooth=False)
    set_keys(anim, skel, rc, "arm_far", "rotate", af_rot, smooth=False)

    # 5 game-proportioned eaten rinds tumbling down from `stand` mouth (y=668 -> ground y≈45..70, dy ≈ -605..-625)
    # Landing spread (~420px wide) matches `ObstacleWatermelon` (185x77) beside `Player` (347px)!
    rind_specs = [
        (1, "wm_rind_1", 0.04, 0.42,  45.0, -616.0,  -15.0,  195.0, 0.96),
        (2, "wm_rind_2", 0.13, 0.40, 128.0, -622.0,   18.0, -245.0, 1.00),
        (3, "wm_rind_3", 0.22, 0.40, -35.0, -618.0,  -28.0,  220.0, 1.00),
        (4, "wm_rind_2", 0.32, 0.38,  88.0, -624.0,   22.0, -185.0, 0.94),
        (5, "wm_rind_1", 0.42, 0.38, -82.0, -614.0,   10.0,  160.0, 0.90),
    ]
    for ri, r_att, delay, fdur, dx_end, dy_end, r0, spin, rsc in rind_specs:
        sname = f"stand_s_wm_rind{ri}"
        if sname not in anim["slots"]:
            continue
        ts = round(t1 + delay, 4)
        te = round(t2, 4)
        anim["slots"][sname] = {"attachment": [
            {"time": 0.0, "name": None},
            {"time": ts, "name": r_att},
            {"time": te, "name": None},
        ]}
        n_r = 12
        r_tr, r_rot, r_sc = [], [], []
        t_hit = min(te, ts + fdur)
        for k in range(n_r + 1):
            uk = k / n_r
            tk = ts + uk * (t_hit - ts)
            x_k = dx_end * (1.0 - (1.0 - uk) ** 1.6)
            y_k = 24.0 * math.sin(math.pi * min(1.0, uk * 2.5)) * (1.0 - uk) + dy_end * (uk * uk)
            ang_k = r0 + spin * uk
            r_tr.append((tk, x_k, y_k))
            r_rot.append((tk, ang_k))
            r_sc.append((tk, rsc, rsc))
        if t_hit + 0.06 < te:
            r_tr.append((t_hit + 0.05, dx_end * 1.03, dy_end + 22.0))
            r_tr.append((t_hit + 0.11, dx_end * 1.05, dy_end))
            r_tr.append((te, dx_end * 1.05, dy_end))
            r_rot.append((t_hit + 0.11, r0 + spin + (10.0 if spin >= 0 else -10.0)))
            r_rot.append((te, r0 + spin + (10.0 if spin >= 0 else -10.0)))
        else:
            r_tr.append((te, dx_end, dy_end))
            r_rot.append((te, r0 + spin))
        r_sc.append((te, rsc, rsc))
        role = f"wm_rind{ri}"
        set_keys(anim, skel, rc, role, "translate", r_tr, smooth=False)
        set_keys(anim, skel, rc, role, "rotate", r_rot, smooth=False)
        set_keys(anim, skel, rc, role, "scale", r_sc, smooth=False)

    # -----------------------------------------------------------------------
    # Phase C: Final `run` cycle (t2 .. T, 0.84s):
    #   - 1st half-phase (t2 .. t_half, 0.42s): CHEWING while running!
    #     (`run` face -> `face_look_back`, `run_s_cheek` -> `eyes_squint` pumping 2 chews)
    #   - 2nd half-phase (t_half .. T, 0.42s): SMILING with `run_fast` smile (`face_pain_grit`)!
    # -----------------------------------------------------------------------
    t_half = round(t_end_run + RUN_BASE_T * 0.5, 4)
    run_face_slot = next((sn for sn, att in skel["rig_slots"]["run"] if att == "face_skeptic"), None)
    if run_face_slot:
        anim["slots"][run_face_slot] = {"attachment": [
            {"time": 0.0, "name": "face_skeptic"},
            {"time": round(RUN_BASE_T, 4), "name": None},
            {"time": round(t_end_run, 4), "name": "face_look_back"},
            {"time": t_half, "name": "face_pain_grit"},
            {"time": T, "name": "face_skeptic"},
        ]}
    if "run_s_cheek" in anim["slots"]:
        anim["slots"]["run_s_cheek"] = {"attachment": [
            {"time": 0.0, "name": None},
            {"time": round(t_end_run, 4), "name": "eyes_squint"},
            {"time": t_half, "name": None},
        ]}
        # 2 crisp running chews on `run_cheek` during the first phase [t_end_run .. t_half]
        n_rc = 16
        rck_tr, rck_rot, rck_sc = [], [], []
        for i in range(n_rc + 1):
            u = i / n_rc
            t = t_end_run + u * (t_half - t_end_run)
            phi = 2.0 * math.pi * 2.0 * u
            chomp = (0.5 * (1.0 - math.cos(phi))) ** 0.82
            side = math.sin(phi)
            env = 1.0 - _smoothstep(max(0.0, (u - 0.82) / 0.18))
            rck_tr.append((t, (-4.5 + 9.5 * chomp + 3.0 * side) * env, (6.5 - 19.0 * chomp) * env))
            rck_rot.append((t, (-6.5 + 20.0 * chomp) * env))
            rck_sc.append((t, 1.0 + (0.13 - 0.25 * chomp) * env, 1.0 + (-0.07 + 0.22 * chomp) * env))
        set_keys(anim, skel, "run", "cheek", "translate", rck_tr, smooth=False)
        set_keys(anim, skel, "run", "cheek", "rotate", rck_rot, smooth=False)
        set_keys(anim, skel, "run", "cheek", "scale", rck_sc, smooth=False)

    # Meet-halfway transitions at entry (`run` -> `bag_1`) and exit (`seeds_3` -> `run`).
    # Keep `bag_1` -> `seeds_3` crisp & instant right as the watermelon slams into his open mouth!
    _apply_meet_halfway_transition(anim, skel, anatomies, "run", ra, t0, lead_in=0.16, lead_out=0.16, match_arms=False)
    _apply_meet_halfway_transition(anim, skel, anatomies, rc, "run", t2, lead_in=0.18, lead_out=0.16, match_arms=False)
    return anim


# ---------------------------------------------------------------------------
# 12. CAR (`car` victory getaway, 12.0s seamless loop):
#     - Base satisfied cruise (V3 hanging arm + steering wheel 2-bone IK + V2 troll grin looking back-left)
#     - Every couple driving cycles, plays one of 3 rotating taunts in sequence:
#         1) Taunt 1 [2.20..3.90s]: V1 Mocking Air-Kiss (`car_kep_head_kiss` + `car_kep_arm_l_kiss`)
#         2) Taunt 2 [6.00..7.70s]: V4 Cross-Eyed Tongue Wave (`car_kep_head_tongue` + `car_kep_arm_l_wave`)
#         3) Taunt 3 [9.80..11.40s]: V5 Double Finger-Gun "Pew-Pew" (`car_kep_head_gun` + `car_kep_arm_l_gun`)
#     - Continuous clockwise wheel spin (24 exact revolutions), suspension bounce, launch squat,
#       volume-preserving breath squash/stretch (`scaleX * scaleY = 1`), staggered fading exhaust puffs.
# ---------------------------------------------------------------------------
def build_car(skel, anatomies):
    T = 12.00
    anim = {"bones": {}, "slots": init_slots_hidden(skel, active_rigs=())}

    # Always-on car & base character slots:
    # underbody -> wheels -> interior_bg (semi-trans glass) -> arm_r (lower wheel) -> body -> torso (unclipped shoulder) -> door_sill!
    for sname, att_name in [
        ("car_s_shadow", "car_shadow"),
        ("car_s_underbody", "car_underbody"),
        ("car_s_wheel_rear", "car_wheel"),
        ("car_s_wheel_front", "car_wheel"),
        ("car_s_interior_bg", "car_interior_bg"),
        ("car_s_arm_r", "car_kep_arm_r"),
        ("car_s_body", "car_body"),
        ("car_s_kep_torso", "car_kep_torso_v2"),
        ("car_s_adidas_logo", "adidas_logo"),
        ("car_s_door_sill", "car_door_sill"),
    ]:
        if sname in anim["slots"]:
            anim["slots"][sname] = {"attachment": [{"time": 0.0, "name": att_name}]}

    # Exact taunt windows inside the 12.0s seamless cycle (separated by satisfied base cruising!)
    t_kiss_0, t_kiss_1 = 2.25, 3.85
    t_wave_0, t_wave_1 = 6.05, 7.65
    t_gun_0, t_gun_1 = 9.75, 11.35

    # Swappable head timeline (V2 troll grin base -> V1 kiss -> V2 -> V4 tongue -> V2 -> V5 gun -> V2)
    if "car_s_kep_head" in anim["slots"]:
        anim["slots"]["car_s_kep_head"] = {"attachment": [
            {"time": 0.0, "name": "car_kep_head_troll"},
            {"time": t_kiss_0, "name": "car_kep_head_kiss"},
            {"time": t_kiss_1, "name": "car_kep_head_troll"},
            {"time": t_wave_0, "name": "car_kep_head_tongue"},
            {"time": t_wave_1, "name": "car_kep_head_troll"},
            {"time": t_gun_0, "name": "car_kep_head_gun"},
            {"time": t_gun_1, "name": "car_kep_head_troll"},
        ]}

    # Swappable 2-piece elbow-split viewer-left arm timelines (upper + fore swap synchronously!)
    for part_sfx in ("upper", "fore"):
        sname = f"car_s_arm_l_hang_{part_sfx}"
        att_h = f"car_kep_arm_l_hang_{part_sfx}"
        if sname in anim["slots"]:
            anim["slots"][sname] = {"attachment": [
                {"time": 0.0, "name": att_h},
                {"time": t_kiss_0, "name": None},
                {"time": t_kiss_1, "name": att_h},
                {"time": t_wave_0, "name": None},
                {"time": t_wave_1, "name": att_h},
                {"time": t_gun_0, "name": None},
                {"time": t_gun_1, "name": att_h},
            ]}
    for tag, ta, tb in [
        ("kiss", t_kiss_0, t_kiss_1),
        ("wave", t_wave_0, t_wave_1),
        ("gun", t_gun_0, t_gun_1),
    ]:
        for part_sfx in ("upper", "hand", "fore"):
            sname = f"car_s_arm_l_{tag}_{part_sfx}"
            att_name = f"car_kep_arm_l_{tag}_{part_sfx}"
            if sname in anim["slots"]:
                anim["slots"][sname] = {"attachment": [
                    {"time": 0.0, "name": None},
                    {"time": ta, "name": att_name},
                    {"time": tb, "name": None},
                ]}

    # 20 fps dense sampling across 12.0s (240 steps -> 0.05s/keyframe; seamless t=0 == t=12.00!)
    n_steps = 240
    u_grid = [i / n_steps for i in range(n_steps + 1)]

    # Smooth periodic wheel speed (exact 24 full clockwise turns over 12.0s -> ~2 rev/sec, surge on rev kicks!)
    def _gauss_per(t_now, t_center, sigma):
        d = (t_now - t_center + T * 0.5) % T - T * 0.5
        return math.exp(-((d / sigma) ** 2))

    raw_spd = []
    for u in u_grid:
        t = u * T
        # Two punchy gas-pedal surges during base cruise segments (t=0.75s & t=8.45s)
        surge = 0.55 * _gauss_per(t, 0.75, 0.35) + 0.40 * _gauss_per(t, 8.45, 0.35)
        raw_spd.append(1.0 + surge)
    cum = [0.0]
    for i in range(1, len(u_grid)):
        du = u_grid[i] - u_grid[i - 1]
        cum.append(cum[-1] + 0.5 * (raw_spd[i - 1] + raw_spd[i]) * du)
    total_deg = 24.0 * 360.0
    wheel_angles = [-(c / cum[-1]) * total_deg for c in cum]

    car_tr = []
    shadow_sc = []
    wheel_rot = []
    chassis_tr, chassis_rot, chassis_sc = [], [], []
    breath_sc, breath_tr = [], []
    torso_rot = []
    head_tr, head_rot, head_sc = [], [], []
    # 4 left-arm geodesic chains (3 bones each: upper, lower, hand)
    hang_u, hang_l, hang_h = [], [], []
    kiss_u, kiss_l, kiss_h = [], [], []
    wave_u, wave_l, wave_h = [], [], []
    gun_u, gun_l, gun_h = [], [], []

    for i, u in enumerate(u_grid):
        t = round(u * T, 4)
        tau = 2.0 * math.pi * u

        # 1. Whole-car subtle horizontal punch on gas surges (periodic -> 0 at t=0 and t=T)
        surge1 = _gauss_per(t, 0.85, 0.42)
        surge2 = _gauss_per(t, 8.55, 0.40)
        car_x = 42.0 * surge1 + 30.0 * surge2 + 8.0 * math.sin(tau * 3.0)
        # Ensure exact 0.00px seam at endpoints
        if i == 0 or i == n_steps:
            car_x = 0.0
        car_tr.append((t, car_x, 0.0))

        # 2. Clockwise wheel angle (step ~ -36 deg << 180 deg -> silky continuous clockwise spin!)
        wa = wheel_angles[i] % 360.0
        if wa > 180.0:
            wa -= 360.0
        if i == 0 or i == n_steps:
            wa = 0.0
        wheel_rot.append((t, wa))

        # 3. Chassis suspension: engine purr + two launch nose-ups + rhythmic cartoon road bumps
        eng_vib = 1.4 * math.sin(tau * 48.0)
        road_bounce = 4.8 * math.sin(tau * 10.0) + 2.4 * math.sin(tau * 15.0 + 0.7)
        launch1 = _gauss_per(t, 0.68, 0.22)
        reb1 = _gauss_per(t, 1.12, 0.22)
        launch2 = _gauss_per(t, 8.38, 0.22)
        reb2 = _gauss_per(t, 8.80, 0.22)

        ch_y = eng_vib + road_bounce - 9.0 * launch1 + 6.5 * reb1 - 7.0 * launch2 + 5.0 * reb2
        ch_rot = 4.4 * launch1 - 1.7 * reb1 + 3.4 * launch2 - 1.3 * reb2 + 1.1 * math.sin(tau * 10.0 - 0.5)
        # Volume-preserving chassis squash/stretch (sx * sy = 1)
        ch_sy = 1.0 + 0.018 * launch1 - 0.013 * reb1 + 0.014 * launch2 + 0.006 * math.sin(tau * 10.0)
        ch_sx = 1.0 / ch_sy

        chassis_tr.append((t, 0.0, ch_y))
        chassis_rot.append((t, ch_rot))
        chassis_sc.append((t, ch_sx, ch_sy))
        shadow_sc.append((t, 1.0 - ch_y * 0.0025, 1.0))

        # 4. Dedicated `car_kep_breath` (volume-preserving breathing + taunt excitement squash!)
        taunt_pop = (
            0.030 * _gauss_per(t, 2.75, 0.16)  # kiss blow pop
            + 0.025 * _gauss_per(t, 6.45, 0.18)  # tongue wave pop
            + 0.028 * _gauss_per(t, 10.12, 0.10)  # gun shot 1
            + 0.032 * _gauss_per(t, 10.62, 0.10)  # gun shot 2
        )
        b_sy = 1.0 + 0.016 * math.sin(tau * 6.0) + taunt_pop
        b_sx = 1.0 / b_sy
        breath_sc.append((t, b_sx, b_sy))
        breath_tr.append((t, 0.0, 2.5 * math.sin(tau * 10.0 - 0.45)))

        # Subtle torso lean (right arm 2-bone IK keeps fist glued to steering wheel automatically!)
        t_lean = (
            2.2 * launch1 + 1.8 * launch2
            + 2.4 * math.sin(tau * 5.0)
            + 4.5 * _gauss_per(t, 2.85, 0.35)   # leans out slightly for air-kiss
            + 5.0 * _gauss_per(t, 6.80, 0.42)   # leans out playfully for tongue wave
            + 3.5 * _gauss_per(t, 10.40, 0.40)  # leans into finger-gun
        )
        torso_rot.append((t, t_lean))

        # 5. Head performance (looking back-left at policeman!)
        # Base smug joyful bobs + launch lag + dedicated acting during each of the 3 taunts!
        h_rot = 3.2 * math.sin(tau * 10.0 - 0.8) + 5.0 * launch1 + 3.8 * launch2
        h_x = -2.5 * launch1 - 2.0 * launch2
        h_y = 2.8 * math.sin(tau * 10.0 - 0.7)
        h_sy = 1.0 + 0.015 * math.sin(tau * 10.0 - 0.6)

        # Base cruise happy nods (around t=1.55, 4.85, 9.05)
        h_rot += -7.5 * _gauss_per(t, 1.55, 0.16) - 7.0 * _gauss_per(t, 4.85, 0.16) - 6.5 * _gauss_per(t, 9.05, 0.16)

        # Taunt 1 (Air-Kiss: 2.25..3.85s): tilts in toward hand, then pops chin back-left blowing kiss!
        if t_kiss_0 - 0.10 <= t <= t_kiss_1 + 0.10:
            tk = (t - t_kiss_0) / (t_kiss_1 - t_kiss_0)
            # Anticipation lean-in -> kiss pop -> smug wink hold
            h_rot += -7.0 * _gauss_per(t, 2.52, 0.14) + 11.0 * _gauss_per(t, 2.95, 0.22) + 4.0 * _gauss_per(t, 3.40, 0.20)
            h_x += -6.0 * _gauss_per(t, 2.95, 0.22)
            h_sy += 0.045 * _gauss_per(t, 2.90, 0.14) - 0.030 * _gauss_per(t, 2.52, 0.12)

        # Taunt 2 (Tongue Wave: 6.05..7.65s): joyful goofy head wobble in counter-phase with 3 waves!
        if t_wave_0 <= t <= t_wave_1:
            tw = (t - t_wave_0) / (t_wave_1 - t_wave_0)
            env_w = math.sin(math.pi * tw) ** 0.65
            h_rot += 11.5 * math.sin(2.0 * math.pi * 3.0 * tw) * env_w
            h_y += 5.0 * abs(math.sin(2.0 * math.pi * 3.0 * tw)) * env_w
            h_sy += 0.035 * math.sin(2.0 * math.pi * 3.0 * tw) * env_w

        # Taunt 3 (Finger-Gun: 9.75..11.35s): double "pew-pew!" smug head kick + cocky nod!
        if t_gun_0 <= t <= t_gun_1:
            shot1 = _gauss_per(t, 10.12, 0.09)
            shot2 = _gauss_per(t, 10.62, 0.09)
            h_rot += 10.5 * shot1 + 13.0 * shot2 - 4.5 * _gauss_per(t, 11.00, 0.16)
            h_x += 4.0 * shot1 + 5.0 * shot2
            h_sy += 0.04 * (shot1 + shot2)

        h_sx = 1.0 / h_sy
        head_tr.append((t, h_x, h_y))
        head_rot.append((t, h_rot))
        head_sc.append((t, h_sx, h_sy))

        # 6A. Base Hanging Left Arm (`arm_l_hang`): relaxed road-bump sway (smooth midpoint lift/lower applied below!)
        hang_u.append((t, 2.5 * math.sin(tau * 10.0 - 0.5)))
        hang_l.append((t, 3.8 * math.sin(tau * 10.0 - 0.9)))
        # Dangling 4-fingered hand trails lazily with road bumps!
        hang_h.append((t, 8.5 * math.sin(tau * 10.0 - 1.4) + 12.0 * launch1 + 10.0 * launch2))

        # 6B. Taunt 1 Arm (`arm_l_kiss`): pulls hand close to lips (-angle CW inward), then flicks palm OUT (+angle CCW) blowing kiss!
        if t_kiss_0 - 0.05 <= t <= t_kiss_1 + 0.05:
            in_curl = _gauss_per(t, 2.62, 0.14)
            blow_out = _gauss_per(t, 3.02, 0.22)
            kiss_u.append((t, -7.0 * in_curl + 8.5 * blow_out))
            kiss_l.append((t, -16.0 * in_curl + 18.0 * blow_out))
            kiss_h.append((t, -12.0 * in_curl + 16.0 * blow_out))
        else:
            kiss_u.append((t, 0.0))
            kiss_l.append((t, 0.0))
            kiss_h.append((t, 0.0))

        # 6C. Taunt 2 Arm (`arm_l_wave`): 3 joyful cartoon waves with wrist follow-through lag!
        if t_wave_0 - 0.05 <= t <= t_wave_1 + 0.05:
            tw = max(0.0, min(1.0, (t - t_wave_0) / (t_wave_1 - t_wave_0)))
            env_w = math.sin(math.pi * tw) ** 0.75
            wave_u.append((t, 8.0 * math.sin(2.0 * math.pi * 3.0 * tw) * env_w))
            wave_l.append((t, 20.0 * math.sin(2.0 * math.pi * 3.0 * tw - 0.35) * env_w))
            wave_h.append((t, 18.0 * math.sin(2.0 * math.pi * 3.0 * tw - 0.85) * env_w))
        else:
            wave_u.append((t, 0.0))
            wave_l.append((t, 0.0))
            wave_h.append((t, 0.0))

        # 6D. Taunt 3 Arm (`arm_l_gun`): snappy aim -> double "pew-pew!" upward recoil kick -> cool settle!
        if t_gun_0 - 0.05 <= t <= t_gun_1 + 0.05:
            s1 = _gauss_per(t, 10.16, 0.085)
            s2 = _gauss_per(t, 10.66, 0.095)
            gun_u.append((t, 6.0 * s1 + 8.0 * s2))
            gun_l.append((t, 14.0 * s1 + 18.0 * s2))
            gun_h.append((t, 14.0 * s1 + 18.0 * s2))
        else:
            gun_u.append((t, 0.0))
            gun_l.append((t, 0.0))
            gun_h.append((t, 0.0))

    # -----------------------------------------------------------------------
    # 6E. MIDPOINT ("Срединная точка") MORPH TRANSITIONS across all 6 left-arm
    #     skeleton swaps (`hang` <-> `kiss`/`wave`/`gun`) + head-center handoff:
    #     - Outgoing chain eases 50% toward incoming pose over `[t_swap - lead, t_swap]`
    #     - Incoming chain starts at exact 50% midpoint at `t_swap` and eases to 0 over `[t_swap, t_swap + lead]`
    #     - Half-cosine S-curve split at inflection point (`1 - cos(pi/2*u)` / `cos(pi/2*u)`) gives
    #       EXACT midpoint match AND continuous C1 peak motion velocity right through the swap!
    #     - Clamps shoulder/wrist deformation & upper-arm foreshortening `scaleX` so polygon tension
    #       stays low (0 inversions), while 2-piece elbow hinge absorbs forearm lift cleanly!
    # -----------------------------------------------------------------------
    arm_data = {
        "hang": {"u": hang_u, "l": hang_l, "h": hang_h, "sx": [(round(u * T, 4), 1.0, 1.0) for u in u_grid]},
        "kiss": {"u": kiss_u, "l": kiss_l, "h": kiss_h, "sx": [(round(u * T, 4), 1.0, 1.0) for u in u_grid]},
        "wave": {"u": wave_u, "l": wave_l, "h": wave_h, "sx": [(round(u * T, 4), 1.0, 1.0) for u in u_grid]},
        "gun":  {"u": gun_u,  "l": gun_l,  "h": gun_h,  "sx": [(round(u * T, 4), 1.0, 1.0) for u in u_grid]},
    }
    bones_by_name = {b["name"]: b for b in skel["bones"]}
    arm_bind = {}
    for tag in ("hang", "kiss", "wave", "gun"):
        b1 = bones_by_name.get(f"car_arm_l_{tag}")
        b2 = bones_by_name.get(f"car_arm_l_{tag}_lower")
        b3 = bones_by_name.get(f"car_arm_l_{tag}_hand")
        if b1 and b2 and b3:
            a1 = float(b1.get("rotation", 0.0))
            a2 = a1 + float(b2.get("rotation", 0.0))
            a3 = a2 + float(b3.get("rotation", 0.0))
            arm_bind[tag] = {
                "a1": a1, "a2": a2, "a3": a3,
                "l1": float(b1.get("length", 50.0)),
            }

    def _clamp_val(v, lo, hi):
        return max(lo, min(hi, float(v)))

    dt_step = T / n_steps  # 0.05 s
    car_swaps = [
        ("hang", "kiss", t_kiss_0, 0.25, 0.25),
        ("kiss", "hang", t_kiss_1, 0.25, 0.25),
        ("hang", "wave", t_wave_0, 0.25, 0.25),
        ("wave", "hang", t_wave_1, 0.25, 0.25),
        ("hang", "gun",  t_gun_0,  0.25, 0.25),
        ("gun",  "hang", t_gun_1,  0.25, 0.25),
    ]
    for tag_a, tag_b, t_sw, lead_in, lead_out in car_swaps:
        if tag_a not in arm_bind or tag_b not in arm_bind:
            continue
        idx_sw = int(round(t_sw / dt_step))
        ba, bb = arm_bind[tag_a], arm_bind[tag_b]

        # 1) Upper arm angle (50/50 split, clamped to protect shoulder-torso seam polygons)
        a1_a = ba["a1"] + arm_data[tag_a]["u"][idx_sw][1]
        a1_b = bb["a1"] + arm_data[tag_b]["u"][idx_sw][1]
        d1 = _wrap_deg(a1_b - a1_a)
        da1 = _clamp_val(0.5 * d1, -22.0, 22.0)
        db1 = _clamp_val(-0.5 * d1, -22.0, 22.0)

        # 2) Upper arm foreshortening `scaleX` toward geometric midpoint length (`noScale` on `_lower` prevents shear!)
        #    Clamped to [0.82, 1.18] so shoulder-to-sleeve mesh edge stretch stays safely <= ~35%!
        l_mid = math.sqrt(max(1.0, ba["l1"] * bb["l1"]))
        sx_a = _clamp_val(l_mid / max(1.0, ba["l1"]), 0.82, 1.18)
        sx_b = _clamp_val(l_mid / max(1.0, bb["l1"]), 0.82, 1.18)

        # 3) Forearm angle (50/50 split along natural CCW lift / CW lower arc; 2-piece elbow split = 0% elbow distortion!)
        a2_a = ba["a2"] + arm_data[tag_a]["u"][idx_sw][1] + da1 + arm_data[tag_a]["l"][idx_sw][1]
        a2_b = bb["a2"] + arm_data[tag_b]["u"][idx_sw][1] + db1 + arm_data[tag_b]["l"][idx_sw][1]
        d2 = _wrap_deg(a2_b - a2_a)
        if tag_a == "hang" and d2 < 0.0:
            d2 += 360.0
        elif tag_b == "hang" and d2 > 0.0:
            d2 -= 360.0
        da2 = 0.5 * d2
        db2 = -0.5 * d2

        # 4) Wrist/hand angle (50/50 split, clamped to +/-14 deg to keep wrist mesh polygon stretch <= ~38%!)
        a3_a = ba["a3"] + arm_data[tag_a]["u"][idx_sw][1] + da1 + arm_data[tag_a]["l"][idx_sw][1] + da2 + arm_data[tag_a]["h"][idx_sw][1]
        a3_b = bb["a3"] + arm_data[tag_b]["u"][idx_sw][1] + db1 + arm_data[tag_b]["l"][idx_sw][1] + db2 + arm_data[tag_b]["h"][idx_sw][1]
        d3 = _wrap_deg(a3_b - a3_a)
        da3 = _clamp_val(0.5 * d3, -14.0, 14.0)
        db3 = _clamp_val(-0.5 * d3, -14.0, 14.0)

        # Apply C1 velocity-matched half-cosine S-curve over outgoing `[t_sw - lead_in, t_sw]`
        for k_i in range(n_steps + 1):
            tk = arm_data[tag_a]["u"][k_i][0]
            if t_sw - lead_in - 1e-6 <= tk <= t_sw + 1e-6:
                uk = max(0.0, min(1.0, (tk - (t_sw - lead_in)) / lead_in))
                w_out = 1.0 - math.cos(0.5 * math.pi * uk)
                arm_data[tag_a]["u"][k_i] = (tk, arm_data[tag_a]["u"][k_i][1] + da1 * w_out)
                arm_data[tag_a]["l"][k_i] = (tk, arm_data[tag_a]["l"][k_i][1] + da2 * w_out)
                arm_data[tag_a]["h"][k_i] = (tk, arm_data[tag_a]["h"][k_i][1] + da3 * w_out)
                arm_data[tag_a]["sx"][k_i] = (tk, 1.0 + (sx_a - 1.0) * w_out, 1.0)

        # Apply C1 velocity-matched half-cosine S-curve over incoming `[t_sw, t_sw + lead_out]`
        for k_i in range(n_steps + 1):
            tk = arm_data[tag_b]["u"][k_i][0]
            if t_sw - 1e-6 <= tk <= t_sw + lead_out + 1e-6:
                uk = max(0.0, min(1.0, (tk - t_sw) / lead_out))
                w_in = math.cos(0.5 * math.pi * uk)
                arm_data[tag_b]["u"][k_i] = (tk, arm_data[tag_b]["u"][k_i][1] + db1 * w_in)
                arm_data[tag_b]["l"][k_i] = (tk, arm_data[tag_b]["l"][k_i][1] + db2 * w_in)
                arm_data[tag_b]["h"][k_i] = (tk, arm_data[tag_b]["h"][k_i][1] + db3 * w_in)
                arm_data[tag_b]["sx"][k_i] = (tk, 1.0 + (sx_b - 1.0) * w_in, 1.0)

    # 6F. Head midpoint center handoff (eliminates 5-6 px head-attachment offset pop across head swaps!)
    head_atts_skin = skel.get("skin_attachments", {}).get("car_s_kep_head", {})
    head_swaps = [
        ("car_kep_head_troll",  "car_kep_head_kiss",   t_kiss_0, 0.20, 0.20),
        ("car_kep_head_kiss",   "car_kep_head_troll",  t_kiss_1, 0.20, 0.20),
        ("car_kep_head_troll",  "car_kep_head_tongue", t_wave_0, 0.20, 0.20),
        ("car_kep_head_tongue", "car_kep_head_troll",  t_wave_1, 0.20, 0.20),
        ("car_kep_head_troll",  "car_kep_head_gun",    t_gun_0,  0.20, 0.20),
        ("car_kep_head_gun",    "car_kep_head_troll",  t_gun_1,  0.20, 0.20),
    ]
    head_tr_map = {round(t_k, 4): [hx, hy] for (t_k, hx, hy) in head_tr}
    head_pre_step_times = set()
    for ha, hb, t_sw, hl_in, hl_out in head_swaps:
        if ha not in head_atts_skin or hb not in head_atts_skin:
            continue
        dx_h = float(head_atts_skin[hb]["x"]) - float(head_atts_skin[ha]["x"])
        dy_h = float(head_atts_skin[hb]["y"]) - float(head_atts_skin[ha]["y"])
        # Outgoing `[t_sw - hl_in, t_sw)` eases +50% toward incoming head center
        for t_k in list(head_tr_map.keys()):
            if t_sw - hl_in - 1e-6 <= t_k < t_sw - 1e-6:
                uk = max(0.0, min(1.0, (t_k - (t_sw - hl_in)) / hl_in))
                w_out = 1.0 - math.cos(0.5 * math.pi * uk)
                head_tr_map[t_k][0] += 0.5 * dx_h * w_out
                head_tr_map[t_k][1] += 0.5 * dy_h * w_out
        # Pre-swap stepped key at `t_sw - 0.002` holds exact +50% right before attachment swap
        t_pre = round(t_sw - 0.002, 4)
        base_sw = head_tr_map[round(t_sw, 4)]
        head_tr_map[t_pre] = [base_sw[0] + 0.5 * dx_h, base_sw[1] + 0.5 * dy_h]
        head_pre_step_times.add(t_pre)
        # Incoming `[t_sw, t_sw + hl_out]` starts at exact -50% (0.0 px head center pop!) and eases to 0
        for t_k in list(head_tr_map.keys()):
            if t_sw - 1e-6 <= t_k <= t_sw + hl_out + 1e-6:
                uk = max(0.0, min(1.0, (t_k - t_sw) / hl_out))
                w_in = math.cos(0.5 * math.pi * uk)
                head_tr_map[t_k][0] += -0.5 * dx_h * w_in
                head_tr_map[t_k][1] += -0.5 * dy_h * w_in
    head_tr = [(tk, head_tr_map[tk][0], head_tr_map[tk][1]) for tk in sorted(head_tr_map.keys())]

    set_keys(anim, skel, "car", None, "translate", car_tr, smooth=False)
    set_keys(anim, skel, "car", "shadow", "scale", shadow_sc, smooth=False)
    set_keys(anim, skel, "car", "wheel_rear", "rotate", wheel_rot, smooth=False)
    set_keys(anim, skel, "car", "wheel_front", "rotate", wheel_rot, smooth=False)
    set_keys(anim, skel, "car", "chassis", "translate", chassis_tr, smooth=False)
    set_keys(anim, skel, "car", "chassis", "rotate", chassis_rot, smooth=False)
    set_keys(anim, skel, "car", "chassis", "scale", chassis_sc, smooth=False)
    set_keys(anim, skel, "car", "kep_breath", "scale", breath_sc, smooth=False)
    set_keys(anim, skel, "car", "kep_breath", "translate", breath_tr, smooth=False)
    set_keys(anim, skel, "car", "kep_torso", "rotate", torso_rot, smooth=False)
    set_keys(anim, skel, "car", "kep_head", "translate", head_tr, smooth=False)
    # Mark exact pre-swap head handoff keys as `stepped` so head center jumps 0.0 px across attachment swap!
    for k_rec in anim["bones"].get("car_kep_head", {}).get("translate", []):
        if round(float(k_rec["time"]), 4) in head_pre_step_times:
            k_rec["curve"] = "stepped"
    set_keys(anim, skel, "car", "kep_head", "rotate", head_rot, smooth=False)
    set_keys(anim, skel, "car", "kep_head", "scale", head_sc, smooth=False)

    # Key all 4 left-arm 3-bone geodesic chains (key `_hand` BEFORE `_lower` so auto-follow doesn't overwrite!)
    for tag in ("hang", "kiss", "wave", "gun"):
        set_keys(anim, skel, "car", f"arm_l_{tag}_hand", "rotate", arm_data[tag]["h"], smooth=False)
        set_keys(anim, skel, "car", f"arm_l_{tag}_lower", "rotate", arm_data[tag]["l"], smooth=False)
        set_keys(anim, skel, "car", f"arm_l_{tag}", "rotate", arm_data[tag]["u"], smooth=False)
        set_keys(anim, skel, "car", f"arm_l_{tag}", "scale", arm_data[tag]["sx"], smooth=False)

    # 7. WORLD-SPACE 2D CARTOON MULTI-PUFF EXHAUST TRAIL (`car_puff_1..10`, parented directly to `root`!)
    #    - Each puff snapshots the exact world position of the tailpipe tip at its birth (`t_spawn`)
    #      and then drifts/rises/breaks up purely in WORLD coordinates (ZERO car-pitch inheritance!).
    #    - 10 staggered puffs x 1.20s life = exact 10 integer cycles over T=12.0s -> 0.0000 px loop seam!
    #    - Stepped respawn while invisible guarantees zero flyback streaks!
    if "car_s_puff_1" in anim["slots"]:
        def _tailpipe_world_at(t_raw):
            t_m = t_raw % T
            tau_m = 2.0 * math.pi * (t_m / T)
            sg1 = _gauss_per(t_m, 0.85, 0.42)
            sg2 = _gauss_per(t_m, 8.55, 0.40)
            cx_w = 42.0 * sg1 + 30.0 * sg2 + 8.0 * math.sin(tau_m * 3.0)
            ev = 1.4 * math.sin(tau_m * 48.0)
            rb = 4.8 * math.sin(tau_m * 10.0) + 2.4 * math.sin(tau_m * 15.0 + 0.7)
            la1 = _gauss_per(t_m, 0.68, 0.22)
            re1 = _gauss_per(t_m, 1.12, 0.22)
            la2 = _gauss_per(t_m, 8.38, 0.22)
            re2 = _gauss_per(t_m, 8.80, 0.22)
            chy = ev + rb - 9.0 * la1 + 6.5 * re1 - 7.0 * la2 + 5.0 * re2
            chr_deg = 4.4 * la1 - 1.7 * re1 + 3.4 * la2 - 1.3 * re2 + 1.1 * math.sin(tau_m * 10.0 - 0.5)
            chsy = 1.0 + 0.018 * la1 - 0.013 * re1 + 0.014 * la2 + 0.006 * math.sin(tau_m * 10.0)
            chsx = 1.0 / chsy
            # Tailpipe tip local to `car_chassis` bind (0.0, 77.86): world rest (-534.0, 68.0)
            lx_p, ly_p = -534.0, 68.0 - 77.86
            sxl, syl = lx_p * chsx, ly_p * chsy
            rad_c = math.radians(chr_deg)
            wx_p = cx_w + (sxl * math.cos(rad_c) - syl * math.sin(rad_c))
            wy_p = 77.86 + chy + (sxl * math.sin(rad_c) + syl * math.cos(rad_c))
            gas_s = min(1.0, la1 + la2)
            return wx_p, wy_p, gas_s

        n_puffs = 10
        life = 1.20  # 12.0 / 1.20 = 10 exact cycles!
        stagger = life / n_puffs  # 0.12s between spawns
        n_frames_puff = 12  # 0.10s per frame = crisp 10 fps 2D cartoon animation!
        sub_dt = 0.05  # 24 smooth ballistic samples per 1.20s life

        def _eval_puff_state(p_idx, cyc_mod, t_spawn_mod, age):
            u_a = max(0.0, min(1.0, age / life))
            x0, y0, surge0 = _tailpipe_world_at(t_spawn_mod)
            # Rich deterministic hash per puff (periodic modulo n_cycles -> 0.0000 px loop seam, zero visible tiling!)
            h = ((p_idx + 1) * 73856093 ^ (cyc_mod + 1) * 19349663 ^ (p_idx * cyc_mod * 83492791)) & 0xFFFFFFFF
            vtag = ("a", "b", "c")[h % 3]
            flip_x = -1.0 if ((h >> 3) & 1) else 1.0  # Random horizontal reflection breaks tiling!
            r1 = ((h >> 5) & 0xFF) / 255.0
            r2 = ((h >> 13) & 0xFF) / 255.0
            r3 = ((h >> 21) & 0xFF) / 255.0
            r4 = ((h >> 2) & 0x3F) / 63.0

            sc_mul = 0.86 + 0.34 * r1
            aspect_x = 0.92 + 0.18 * r4
            rise_mul = 0.80 + 0.42 * r2
            turb_ph = r3 * 2.0 * math.pi
            rot_start = (r4 - 0.5) * 44.0  # Random -22..+22 deg starting orientation
            rot_dir = 1.0 if ((h >> 4) & 1) else -1.0

            # World X: punchy exhaust burst decaying via air drag + smooth road-wind trail
            v_road = 178.0 + 26.0 * (r1 - 0.5)
            v_jet = 230.0 + 150.0 * surge0
            k_drag = 3.2
            x_jit = (r3 - 0.5) * 10.0
            wx = x0 - 12.0 + x_jit - v_road * age - (v_jet / k_drag) * (1.0 - math.exp(-k_drag * age))

            # World Y: buoyant smoky rise + gentle vertical scatter, cushioned smoothly above asphalt
            y_jit = (r2 - 0.5) * 14.0 * (0.25 + 0.75 * u_a)
            rise = (100.0 + 45.0 * surge0) * rise_mul * (u_a ** 1.32)
            turb = (7.5 + 8.0 * u_a) * math.sin(2.0 * math.pi * 1.10 * u_a + turb_ph)
            wy_raw = y0 + y_jit + rise + turb
            floor_y = 44.0
            wy = floor_y + 12.0 * math.log1p(math.exp((wy_raw - floor_y) / 12.0))

            # World rotation: random starting angle + gentle organic roll (ZERO car-pitch coupling!)
            wrot = rot_start + rot_dir * (14.0 * u_a)

            # Scale: compact pop at muffler -> wide fluffy expanding round smoke cloud (with random flip_x!)
            base_sc = (1.04 + 0.42 * surge0) * sc_mul
            grow = 0.44 + 0.98 * (1.0 - math.exp(-4.6 * u_a)) + 0.42 * u_a
            ej = 1.0 + 0.10 * math.exp(-((u_a / 0.10) ** 2))
            scx = flip_x * base_sc * grow * ej * aspect_x
            scy = base_sc * grow / math.sqrt(ej * aspect_x)

            # Sprite frame (0..11) + warm-soot tint on gas kicks + smooth translucent alpha fade
            fi = min(n_frames_puff - 1, int(u_a * n_frames_puff))
            att_name = f"fx_smoke_{vtag}_{fi + 1:02d}"
            c_r = int(round(255 - 38 * surge0))
            c_g = int(round(255 - 36 * surge0))
            c_b = int(round(255 - 28 * surge0))
            # Soft translucent slot alpha (sprites already baked at ~0.54 peak -> airy real smoke!)
            base_a = 218 + int(round(24 * surge0))
            if u_a <= 0.76:
                c_a = base_a
            else:
                c_a = int(round(base_a * max(0.0, 1.0 - ((u_a - 0.76) / 0.24) ** 1.25)))
            col_hex = f"{c_r:02x}{c_g:02x}{c_b:02x}{c_a:02x}"
            return wx, wy, wrot, scx, scy, att_name, col_hex

        n_cycles = int(round(T / life))  # 10 exact cycles

        for p_idx in range(n_puffs):
            bname = f"car_puff_{p_idx + 1}"
            sname = f"car_s_puff_{p_idx + 1}"
            offset = (p_idx + 0.5) * stagger  # 0.06, 0.18, ..., 1.14 -> NEVER wraps at t=0 or t=12!

            tr_tl, rot_tl, sc_tl = [], [], []
            att_tl, col_tl = [], []
            last_att = "__UNSET__"

            # Cycle c=-1 covers [0.0, offset]; cycles 0..n_cycles-1 cover [offset + c*life, min(T, offset + (c+1)*life)]
            for c_idx in range(-1, n_cycles):
                t_birth_unclipped = offset + c_idx * life
                t_death_unclipped = t_birth_unclipped + life
                seg_a = max(0.0, t_birth_unclipped)
                seg_b = min(T, t_death_unclipped)
                if seg_b - seg_a < 1e-6:
                    continue

                cyc_mod = c_idx % n_cycles
                t_spawn_mod = t_birth_unclipped % T
                is_death_inside = (t_death_unclipped < T - 1e-6)
                t_end_live = (t_death_unclipped - 0.008) if is_death_inside else seg_b

                ts_set = {round(seg_a, 4), round(t_end_live, 4)}
                tk = seg_a + sub_dt
                while tk < t_end_live - 1e-4:
                    ts_set.add(round(tk, 4))
                    tk += sub_dt
                for fi in range(1, n_frames_puff):
                    tf = t_birth_unclipped + (fi / float(n_frames_puff)) * life
                    if seg_a + 1e-4 < tf < t_end_live - 1e-4:
                        ts_set.add(round(tf, 4))

                ts_sorted = sorted(ts_set)
                for idx_t, t_now in enumerate(ts_sorted):
                    age = t_now - t_birth_unclipped
                    wx, wy, wrot, scx, scy, att_name, col_hex = _eval_puff_state(
                        p_idx, cyc_mod, t_spawn_mod, age
                    )
                    is_last_before_respawn = is_death_inside and (idx_t == len(ts_sorted) - 1)

                    k_tr = {"time": t_now, "x": round(wx, 3), "y": round(wy, 3)}
                    k_rot = {"time": t_now, "angle": round(wrot, 3)}
                    k_sc = {"time": t_now, "x": round(scx, 4), "y": round(scy, 4)}
                    k_col = {"time": t_now, "color": col_hex if not is_last_before_respawn else col_hex[:6] + "00"}

                    if is_last_before_respawn:
                        k_tr["curve"] = "stepped"
                        k_rot["curve"] = "stepped"
                        k_sc["curve"] = "stepped"
                        k_col["curve"] = "stepped"
                        att_use = None
                    else:
                        att_use = att_name

                    tr_tl.append(k_tr)
                    rot_tl.append(k_rot)
                    sc_tl.append(k_sc)
                    col_tl.append(k_col)
                    if att_use != last_att or t_now == 0.0 or t_now == T:
                        att_tl.append({"time": t_now, "name": att_use})
                        last_att = att_use

            anim["bones"][bname] = {"translate": tr_tl, "rotate": rot_tl, "scale": sc_tl}
            anim["slots"][sname] = {"attachment": att_tl, "color": col_tl}

    return anim


def build_all_animations(skel, anatomies):
    run_anim = build_run(skel, anatomies)
    anims = {
        "idle": build_idle(skel, anatomies),
        "run": run_anim,
        "run_fast": build_run_fast(skel, anatomies, run_anim=run_anim),
        "run_police": build_run_police(skel, anatomies, run_anim=run_anim),
        "damage": build_damage(skel, anatomies, run_anim=run_anim),
        "crouch": build_crouch(skel, anatomies),
        "jump": build_jump(skel, anatomies, run_anim=run_anim),
        "glide": build_glide(skel, anatomies),
        "seeds": build_seeds(skel, anatomies, run_anim=run_anim),
        "bag": build_bag(skel, anatomies, run_anim=run_anim),
        "watermelon": build_watermelon(skel, anatomies, run_anim=run_anim),
    }
    if _bone_exists(skel, "car"):
        anims["car"] = build_car(skel, anatomies)
    return anims
