"""Build the two original v21 poses only. All positions are in sheet pixels."""
import base64, json, io
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
from export_policeman_psd import make_layer, nested_layers, pytoshop
from psd_tools import PSDImage

base=Path(__file__).resolve().parent
dst=base/'v21_static'
dst.mkdir(exist_ok=True)
def url(path):
    return 'data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()
def data(uri):
    return base64.b64decode(uri.split(',')[1])

bones=[dict(name='root')]
slots=[]
skin={}
poses={}
groups=[]
tiles=[]
layout={}
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome')
    page=browser.new_page()
    for i in [1,2]:
        source=base/("militsiya_run_3stages_v21"+("_phase2" if i==2 else "")+".png")
        silhouette=base/"parts"/"stage1_fat"/f"full_phase{i}.png"
        result=page.evaluate((base/"cut_v21.js").read_text(encoding="utf-8"),dict(sheet=url(source),silhouette=url(silhouette),phase=i))
        (dst/f'ref_{i}.png').write_bytes(data(result['reference']))
        group=[]
        layout[i]=[]
        pose={}
        folder=dst/f'phase_{i}'
        folder.mkdir(exist_ok=True)
        for part in result["layers"]:
            raw=data(part.pop('url'))
            layout[i].append(part)
            key=part['id']
            name=f'v21_{i}_{key}'
            (folder/(key+'.png')).write_bytes(raw)
            im=Image.open(io.BytesIO(raw))
            x,y=part['x'],part['y']
            w,h=im.size
            group.append(make_layer(key,im,x+(i-1)*1000,y))
            tiles.append((name,im))
            px,py=part['pivot']
            if i==1:
                bones.append(dict(name=key,parent='root',x=px-472,y=1263-py))
                slots.append(dict(name=key,bone=key))
                skin[key]={}
            else:
                px,py=layout[1][len(group)-1]['pivot']
            skin[key][name]=dict(path=name,x=x+w/2-px,y=py-y-h/2,width=w,height=h)
            pose[key]=dict(attachment=[dict(time=0,name=name)])
        groups.append(nested_layers.Group(name=f'v21_phase_{i}',layers=group[::-1],closed=True,visible=True))
        poses[f'pose_v21_{i}']=dict(slots=pose)
    browser.close()
(dst/'layout.json').write_text(json.dumps(layout,indent=2))
psd=nested_layers.nested_layers_to_psd(groups,color_mode=pytoshop.enums.ColorMode.rgb,size=(1945,1263))
with (dst/'v21_layers.psd').open('wb') as fp:
    psd.write(fp)
print([len(g) for g in PSDImage.open(dst/'v21_layers.psd')])
# Shelf pack at source resolution using the same transparent spacing as the project.
w=2048
x=y=4
row=0
positions=[]
for name,im in sorted(tiles,key=lambda v:-v[1].height):
    if x+im.width+4>w:
        y+=row+4
        x=4
        row=0
    positions.append((name,im,x,y))
    row=max(row,im.height)
    x+=im.width+4
h=(y+row+7)//4*4
atlas=Image.new('RGBA',(w,h))
lines=['v21_static.png',f'size: {w},{h}','format: RGBA8888','filter: Linear,Linear','repeat: none']
for name,im,x,y in positions:
    atlas.paste(im,(x,y))
    size=f'{im.width}, {im.height}'
    lines.extend([name,'  rotate: false',f'  xy: {x}, {y}',f'  size: {size}',f'  orig: {size}','  offset: 0, 0','  index: -1'])
atlas.save(dst/'v21_static.png')
(dst/'v21_static.atlas').write_text('\n'.join(lines)+'\n')
doc=dict(skeleton={'spine':'3.8.75'},bones=bones,slots=slots,skins=[dict(name='default',attachments=skin)],animations=poses)
(dst/'v21_static.json').write_text(json.dumps(doc,indent=2))
print('Atlas',w,h)

