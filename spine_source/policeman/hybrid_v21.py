from pathlib import Path
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer
from playwright.sync_api import sync_playwright
from PIL import Image
import base64,io
import numpy as np
root=Path("v21_static")
target=root/"v21_both_phases_editable.psd"
def url(image):
 buf=io.BytesIO()
 image.save(buf,format="PNG")
 return "data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode()
def read(u):
 return base64.b64decode(u.split(',')[1])
def phase(d,n):
 return next(g for g in d if g.name.strip(chr(0))=="v21_phase_"+str(n))
doc=PSDImage.open(target)
group=phase(doc,2)
first={l.name:l for l in phase(doc,1)}
inputs={'torso':url(first['torso'].topil()),'gpt':url(Image.open(root/'v21_phase2_gpt_image.png'))}
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome')
 page=b.new_page()
 parts=page.evaluate(Path('hybrid_v21.js').read_text(encoding="utf-8"),inputs)
 for key in ['head','hat','belt','holster']:
    l=first[key]
    parts[key]=[url(l.topil()),l.left,l.top]
 for key,(uri,x,y) in parts.items():
    layer=next(l for l in group if l.name==key)
    index=group.index(layer)
    new=PixelLayer.frompil(Image.open(io.BytesIO(read(uri))),group,name=key,left=1000+x,top=y)
    group.remove(layer)
    group.remove(new)
    group.insert(index,new)
 staging=root/'v21_hybrid.psd'
 doc.save(staging)
 check=PSDImage.open(staging)
 for n in (1,2):
    original=phase(PSDImage.open(target),n)
    current=phase(check,n)
    assert len(current)==len(original)==13
    for a,z in zip(original,current):
        assert a.name==z.name
        if n==1 or a.name not in parts:
            assert a.bbox==z.bbox and a.topil().tobytes()==z.topil().tobytes()
        elif z.name in ['head','hat','belt','holster']:
            assert first[z.name].topil().tobytes()==z.topil().tobytes()
 comp=check.composite(force=True)
 preview=page.evaluate("""async src=>{let img=new Image();img.src=src;await img.decode();let c=document.createElement('canvas');c.width=2045;c.height=1410;let g=c.getContext('2d');g.fillStyle='#f6f3eb';g.fillRect(0,0,c.width,c.height);g.fillStyle='#dfe3e6';g.fillRect(24,93,993,1294);g.fillRect(1028,93,993,1294);g.drawImage(img,50,109);g.fillStyle='#1b283f';g.font='600 38px Segoe UI';g.textAlign='center';g.fillText('Фаза 1',522,63);g.fillText('Фаза 2',1522,63);return c.toDataURL()}""",url(comp))
 (root/'v21_hybrid.png').write_bytes(read(preview))
 b.close()
 print('Verified both groups and untouched layers')

