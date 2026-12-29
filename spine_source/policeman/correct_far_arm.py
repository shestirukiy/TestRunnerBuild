from pathlib import Path
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer
from playwright.sync_api import sync_playwright
from PIL import Image
import base64,io
import numpy as np
root=Path("v21_static")
target=root/"v21_hybrid.psd"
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
layer=next(l for l in group if l.name=='arm_far')
inputs=url(layer.topil())
from pathlib import Path
import shutil
backup=root/'v21_hybrid_before_far_arm.psd'
if not backup.exists():shutil.copy2(target,backup)
assert target.read_bytes()==backup.read_bytes()
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome')
 page=b.new_page()
 uri=page.evaluate("""async src=>{
 const hand=new Image();hand.src=src;await hand.decode()
 const c=document.createElement('canvas'),g=c.getContext('2d')
 c.width=945;c.height=1263
 // Preserve hand, cuff and forearm as a single rigid unit.
 g.translate(246,659);g.rotate(.48);g.translate(-116,-263)
 // The elbow remains behind the body. Roll the upper sleeve back toward the hidden shoulder.
 g.save()
 g.translate(190,138);g.rotate(-.45);g.translate(-190,-138)
 g.lineWidth=9;g.strokeStyle='#090914';g.fillStyle='#192342'
 const cap=new Path2D('M209 71 C256 36 343 -1 391 6 C470 20 467 135 397 153 L259 188 L192 198Z')
 g.fill(cap);g.stroke(cap)
 g.clip(new Path2D('M195 42 L277 28 L272 175 L184 190Z'))
 g.drawImage(hand,0,0)
 g.restore()
 g.clip(new Path2D('M0 0 H170 Q228 88 209 194 L225 218 V410 H0Z'))
 g.drawImage(hand,0,0)
 return c.toDataURL()
}""",inputs)
 im=Image.open(io.BytesIO(read(uri)))
 left,top,right,bottom=im.getbbox()
 new=PixelLayer.frompil(im.crop((left,top,right,bottom)),group,name='arm_far',left=1000+left,top=top)
 group.remove(layer)
 group.remove(new)
 group.insert(0,new)
 staging=root/'hybrid_arm_review.psd'
 doc.save(staging)
 check=PSDImage.open(staging)
 original=PSDImage.open(backup)
 for i in [1,2]:
    a=phase(original,i)
    z=phase(check,i)
    assert len(a)==len(z)==13
    for u,v in zip(a,z):
        assert u.name==v.name
        if i==1 or u.name!='arm_far':
            assert u.bbox==v.bbox and u.topil().tobytes()==v.topil().tobytes()
 comp=check.composite(force=True)
 preview=page.evaluate("""async src=>{let img=new Image();img.src=src;await img.decode();let c=document.createElement('canvas');c.width=2045;c.height=1410;let g=c.getContext('2d');g.fillStyle='#f6f3eb';g.fillRect(0,0,c.width,c.height);g.fillStyle='#dfe3e6';g.fillRect(24,93,993,1294);g.fillRect(1028,93,993,1294);g.drawImage(img,50,109);g.fillStyle='#1b283f';g.font='600 38px Segoe UI';g.textAlign='center';g.fillText('Фаза 1',522,63);g.fillText('Фаза 2',1522,63);return c.toDataURL()}""",url(comp))
 (root/'hybrid_arm_review.png').write_bytes(read(preview))
 b.close()
 print('Verified both groups and untouched layers')

from math import dist
for a in [((405,502),(527,619),(753,561)),((578,518),(369,582),(246,659))]:
 print('projected', dist(*a[:2]), dist(*a[1:]))
for obj in [original,check]:
 group=phase(obj,2)
 l=group[0]
 alpha=np.array(l.topil())[:,:,3]/255
 l.visible=False
 cover=np.array(obj.composite(viewport=l.bbox,force=True))[:,:,3]/255
 print('visible fraction',np.sum(alpha*(1-cover))/alpha.sum())

