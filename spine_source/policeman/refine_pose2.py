from pathlib import Path
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer
from playwright.sync_api import sync_playwright
from PIL import Image
import base64,io,shutil
import numpy as np
root=Path("v21_static")
target=root/"v21_both_phases_editable.psd"
backup=root/"v21_before_pose2_refinement.psd"
if not backup.exists(): shutil.copy2(target,backup)
def url(image):
 buf=io.BytesIO()
 image.save(buf,format="PNG")
 return "data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode()
def read(u):
 return base64.b64decode(u.split(',')[1])
def phase(d,n):
 return next(g for g in d if g.name.strip(chr(0))=="v21_phase_"+str(n))
doc=PSDImage.open(backup)
group=phase(doc,2)
inputs={l.name:url(l.topil()) for l in group}
inputs['badge']=url(next(l for l in phase(doc,1) if l.name=='arm_near').topil())
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome')
 page=b.new_page()
 parts=page.evaluate(Path('refine_pose2.js').read_text(encoding="utf-8"),inputs)
 for key,(uri,x,y) in parts.items():
    layer=next(l for l in group if l.name==key)
    index=group.index(layer)
    new=PixelLayer.frompil(Image.open(io.BytesIO(read(uri))),group,name=layer.name,left=1000+x,top=y)
    group.remove(layer)
    group.remove(new)
    group.insert(index,new)
 staging=root/'pose2_review.psd'
 doc.save(staging)
 check=PSDImage.open(staging)
 for n in (1,2):
    original=phase(PSDImage.open(backup),n)
    current=phase(check,n)
    assert len(current)==len(original)==13
    for a,z in zip(original,current):
        assert a.name==z.name
        if n==1 or a.name not in parts:
            assert a.bbox==z.bbox and a.topil().tobytes()==z.topil().tobytes()
 comp=check.composite(force=True)
 preview=page.evaluate("""async src=>{let img=new Image();img.src=src;await img.decode();let c=document.createElement('canvas');c.width=1945;c.height=1263;let g=c.getContext('2d');g.fillStyle='#dfe3e6';g.fillRect(0,0,c.width,c.height);g.drawImage(img,0,0);return c.toDataURL()}""",url(comp))
 (root/'both_phases_final.png').write_bytes(read(preview))
 b.close()
 print('Verified both groups and all untouched layers')
