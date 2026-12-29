"""Match phase 2 to the four original phase 1 limb layers in the layered PSD."""
from pathlib import Path
import base64, io, shutil
import numpy as np
from playwright.sync_api import sync_playwright
from psd_tools import PSDImage
from PIL import Image
from export_policeman_psd import make_layer,nested_layers,pytoshop

root=Path(__file__).resolve().parent/'v21_static'
psd=root/'v21_layers.psd'
backup=root/'v21_layers_before_leg_match.psd'
if not backup.exists(): shutil.copy2(psd,backup)
def read(file):
    return {g.name.strip('\0'):{layer.name.strip('\0'):layer for layer in g} for g in PSDImage.open(file)}
src=read(backup)
first,second='v21_phase_1','v21_phase_2'
def uri(im):
    stream=io.BytesIO()
    im.save(stream,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(stream.getvalue()).decode()
def decode(url):
    return Image.open(io.BytesIO(base64.b64decode(url.split(',')[1])))
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome')
    page=browser.new_page()
    textures={k:uri(l.topil()) for k,l in src[first].items() if k.startswith('leg_')}
    legs=page.evaluate((root.parent/'match_v21.js').read_text(encoding="utf-8"),textures)
    groups=[]
    for group in [first,second]:
        layers=[]
        for key,layer in reversed(src[group].items()):
            x,y=layer.left,layer.top
            im=layer.topil()
            if group==second and key.startswith(('leg_','boot_')):
                opposite=key.split('_')[0]+('_far' if key.endswith('near') else '_near')
                master=src[first][opposite]
                x,y=master.left+1000,master.top
                im=decode(legs[opposite]) if key.startswith('leg_') else master.topil()
                assert np.array_equal(np.asarray(im)[:,:,3],np.asarray(master.topil())[:,:,3])
            layers.append(make_layer(key,im,x,y))
        groups.append(nested_layers.Group(name=group,layers=layers,closed=True,visible=True))
    out=nested_layers.nested_layers_to_psd(groups,color_mode=pytoshop.enums.ColorMode.rgb,size=(1945,1263))
    tmp=root/'v21_matched_staging.psd'
    with tmp.open('wb') as fp:out.write(fp)
    saved=read(tmp)
    for group in src:
        assert list(saved[group])==list(src[group])
        for key,l in saved[group].items():
            old=src[group][key]
            if group==first or not key.startswith(('leg_','boot_')):
                assert l.bbox==old.bbox and np.array_equal(np.asarray(l.topil()),np.asarray(old.topil())),(group,key)
    def frame(file,i):
        canvas=PSDImage.open(file)
        return uri(canvas.composite(viewport=(i*1000,0,i*1000+945,1263),force=True))
    frames=[frame(tmp,0),frame(tmp,1),frame(backup,1)]
    previews=page.evaluate("""async src=>{
       const ims=await Promise.all(src.map(async url=>{let im=new Image();im.src=url;await im.decode();return im}))
       return [0,1].map(detail=>{
         const c=document.createElement('canvas'),g=c.getContext('2d')
         c.width=detail?2010:1600;c.height=detail?465:1100
         g.fillStyle='#f6f3eb';g.fillRect(0,0,c.width,c.height)
         const order=detail?[0,2,1]:[0,1],w=c.width/order.length
         g.font='600 29px Segoe UI';g.textAlign='center'
         order.forEach((v,j)=>{
           g.fillStyle='#1b293e';g.fillText(['Фаза 1  ·  эталон','Фаза 2  ·  после','Фаза 2  ·  до'][v],w*(j+.5),49)
           g.fillStyle='#dfe3e6';g.fillRect(j*w+10,76,w-20,c.height-94)
           if(detail)g.drawImage(ims[v],0,720,945,543,j*w+20,84,630,362)
           else g.drawImage(ims[v],j*w+32,89,736,736*1263/945)
         })
         return c.toDataURL()
       })
    }""",frames)
    for key,url in zip(['matched_poses','matched_legs'],previews):
        (root/(key+'.png')).write_bytes(base64.b64decode(url.split(',')[1]))
    browser.close()
    print('Layer positions, alpha and unchanged layers verified.')

