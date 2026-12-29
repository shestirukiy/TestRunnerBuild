"""Static review rig only. The game and both motion exports stay unchanged."""
import math
import json
from pathlib import Path
import numpy as np
import build_policeman_spine as p

folder=Path(__file__).resolve().parent / "fat_poses"
p.EXPORT_DIR=p.PARTS_DIR=folder
cfg=p.STAGE_CONFIGS[0]
p.STAGE_CONFIGS=[cfg]
extras=["pelvis","fold","belt","hat","holster","boot_near","boot_far"]
p.PART_NAMES=p.PART_NAMES+extras
rig=cfg["rig"]
sprites,atlas=p.pack_policeman_atlas()
(folder/"policeman.atlas").replace(folder/"fat_static.atlas")
a=p.build_stage_anatomy(cfg,sprites)
def point(q):
    return p._to_spine(q,a["center_x_px"],a["foot_y_px"])
for phase,front in [("p1","near"),("p2","far")]:
    for side in ("near","far"):
        role=f"{phase}_leg_{side}"
        xy=[(506,932),(631,1004),(715,1165)] if side==front else [(506,932),(358,1051),(196,1038)]
        hip,knee,ankle=map(point,xy)
        a["chains"][role]=[hip,knee,ankle]
        a["chain_segments"][role]=[(role,hip,knee),(role+"_lower",knee,ankle)]
sk=p.build_policeman_skeleton({rig:a},{rig:0})
bones=sk["bones"]
slots=sk["slots"]
skin=sk["skin_attachments"]
def name(s):return rig+"_"+s
def slot(s):return name("s_"+s)
def angle(s):return math.degrees(sk["world_angle"][rig,s])
for part in extras:
    layer=a["layers"][part]
    parent="head" if part=="hat" else "body"
    anchor={"hat":(565,206),"holster":(357,793),"boot_near":(715,1165),"boot_far":(715,1165)}.get(part)
    if anchor:
        xy=point(anchor)
        local=np.linalg.inv(sk["bind"][name(parent)]) @ np.r_[xy,1.]
        bones.append(dict(name=name(part),parent=name(parent),x=float(local[0]),y=float(local[1]),rotation=-angle(parent)))
        mat=p.bka.mat_rad(*xy,0)
        data=p.bka.build_region_attachment(layer,mat,0)
        parent=part
    else:
        data=p.bka.build_region_attachment(layer,sk["bind"][name(parent)],angle(parent))
    slots.append(dict(name=slot(part),bone=name(parent)))
    skin[slot(part)]={name(part):data}
order=["arm_far","pelvis","leg_far_front","leg_far_back","boot_far","fold","leg_near_front","leg_near_back","boot_near","torso","belt","holster","head","hat","arm_near"]
slots.sort(key=lambda s:order.index(s["name"][len(slot("")):]))
for s in slots:s.pop("attachment",None)

def vec(deg):
    r=math.radians(deg)
    return np.array([math.cos(r),math.sin(r)])
def pose(phase,front_leg,back_leg,lean,swing,height):
    front="near" if phase==1 else "far"
    tracks={}
    show={}
    def add(part,kind,**values):
        tracks.setdefault(name(part),{})[kind]=[dict(time=0,**{k:round(float(v),4) for k,v in values.items()})]
    def turn(part,deg):add(part,"rotate",angle=(deg+180)%360-180)
    for part in order:
        if part.startswith("leg_") and ((part.endswith("front")) != (front in part)):continue
        show[slot(part)]={"attachment":[dict(time=0,name=name(part))]}
    add("body","translate",x=0,y=height)
    turn("chest",-lean)
    turn("head",lean*.76)
    turn("holster",swing*5)
    turn("hat",-lean*.08)
    for side in ("near","far"):
        f=(1+(swing if side=="near" else -swing))/2
        arm="arm_"+side
        if side=="near":
            target=-151+108*f
            dx,dy=-9+74*f,4-9*f
            lower,hand=-9+21*f,-6+14*f
        else:
            target=-163+181*f
            dx,dy=-214*(1-f),-14*(1-f)
            lower,hand=-18+22*f,-11+12*f
        add(arm,"scale",x=1+.22*(1-f) if side=="far" else 1+.08*f,y=1)
        turn(arm,target-angle(arm)+lean)
        turn(arm+"_lower",lower)
        turn(arm+"_hand",hand)
        v=vec(angle("chest")-lean)
        add(arm,"translate",x=dx*v[0]+dy*v[1],y=dy*v[0]-dx*v[1])
        leg=f"p{phase}_leg_{side}"
        thigh,shin,foot=front_leg if side==front else back_leg
        turn(leg,thigh-angle(leg))
        turn(leg+"_lower",shin-thigh-angle(leg+"_lower")+angle(leg))
        hip,knee,ankle=a["chains"][leg]
        tip=hip+np.linalg.norm(knee-hip)*vec(thigh)+np.linalg.norm(ankle-knee)*vec(shin)
        diff=tip-point((715,1165))
        v=vec(angle("body"))
        add("boot_"+side,"translate",x=diff@v,y=diff@np.array([-v[1],v[0]]))
        turn("boot_"+side,foot)
    return dict(bones=tracks,slots=show)

poses={}
for phase in (1,2):
    sign=1 if phase==1 else -1
    for label,fg,bg,lean,swing,h in [
        ("Шаг",(-17,-53,7),(-147,-186,-124),4,-.92,90),
        ("Контакт",(-48,-81,-7),(-117,-183,-111),10,-.58,51),
        ("Опора",(-65,-112,-21),(-91,-194,-93),14,-.14,55),
        ("Перенос",(-14,-103,-46),(-108,-125,-48),12,-.46,89),
    ]:
        poses[f"pose_{phase} · {label}"]=pose(phase,fg,bg,lean,swing*sign,h)
out={"skeleton":{"spine":"3.8.75"},"bones":[{"name":"root"}]+bones,"slots":slots,"skins":[{"name":"default","attachments":skin}],"animations":poses}
(folder/"fat_static.json").write_text(json.dumps(out,ensure_ascii=False),encoding="utf-8")

