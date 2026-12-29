from pathlib import Path
import base64, json, cv2
import numpy as np
from psd_tools import PSDImage
dst=Path(__file__).resolve().parent/'v21_static'
from playwright.sync_api import sync_playwright
pw=sync_playwright().start()
b=pw.chromium.launch(channel='chrome')
p=b.new_page(device_scale_factor=1)
p.on('pageerror',lambda e: print(str(e)))
p.goto('http://127.0.0.1:18938/Repo/TestRunnerBuild/tools/spine_viewer/index.html')
p.wait_for_selector('.card',timeout=6000)
p.select_option('#assetSelect',p.evaluate("String(state.assets.findIndex(a=>a.label.includes('v21_static')))"))
p.wait_for_function("state.cards.length===2",timeout=6000)
p.wait_for_timeout(450)

def save(name,url):
    (dst/name).write_bytes(base64.b64decode(url.split(',')[1]))
def uri(name):
    return "data:image/png;base64,"+base64.b64encode((dst/name).read_bytes()).decode()
for i in [1,2]:
    rendered=p.evaluate("""i=>{
      const c=document.createElement('canvas')
      Object.assign(c.style,{width:'945px',height:'1263px',position:'fixed',left:'0',top:'0'})
      document.body.append(c)
      const g=c.getContext('2d'),card=state.cards[i-1]
      if(card.duration!==0) throw Error('Not static')
      const sk=card.runner.sk
      if(sk.drawOrder.filter(slot=>slot.getAttachment()).length!==13) throw Error('Missing part')
      g.stroke=()=>{} // suppress the ground guide only
      renderSkeleton(g,c,sk,{x:-472,y:0,w:945,h:1263},1/.84)
      c.remove()
      return c.toDataURL()
    }""",i)
    save(f'spine_{i}.png',rendered)
psd=PSDImage.open(dst/'v21_layers.psd')
print('Groups:',[g.name for g in psd])
for i in [1,2]:
    ref=cv2.imdecode(np.frombuffer((dst/f'ref_{i}.png').read_bytes(),dtype=np.uint8),-1)
    rig=cv2.imdecode(np.frombuffer((dst/f'spine_{i}.png').read_bytes(),dtype=np.uint8),-1)
    g=next(g for g in psd if g.name.rstrip('\x00').endswith(str(i)))
    print('Layer order:',[l.name for l in g])
    composite=np.asarray(g.composite(viewport=((i-1)*1000,0,(i-1)*1000+945,1263),force=True))
    for label,test in [('Spine',rig),('PSD',composite[:,:,[2,1,0,3]])]:
        d=np.abs(test.astype(int)-ref.astype(int))
        opaque=ref[:,:,3]==255
        print(i,label,'silhouette mismatches',np.sum((test[:,:,3]>=128)!=(ref[:,:,3]>=128)),'opaque count',opaque.sum(),'RGB mismatches',np.sum((d[:,:,:3].max(2)>0)&opaque),'alpha max',d[:,:,3].max())
images=[uri(f'{n}_{i}.png') for i in [1,2] for n in ('ref','spine')]
render=p.evaluate("""async urls=>{
 const images=await Promise.all(urls.map(async src=>{let im=new Image();im.src=src;await im.decode();return im}))
 function sheet(detail){
   const c=document.createElement('canvas'),s=620,h=detail?394:818
   c.width=3*s+96;c.height=h*2+238
   const x=c.getContext('2d')
   const text=(label,left,top,font,color)=>{x.font=font+'px Segoe UI';x.fillStyle=color;x.fillText(label,left,top)}
   x.fillStyle='#f7f5ef';x.fillRect(0,0,c.width,c.height)
   text(detail?'Таз, колени и обувь':'Полицейский   /   v21',32,56,'bold 38','#142237')
   x.textAlign='right';text('Одинаковые масштаб и положение во всех трёх колонках',c.width-32,54,'24','#46566a')
   x.textAlign='center'
   for(let j=0;j<3;j++){
     let left=32+j*(s+16)
     text(['Эскиз v21','Сборка Spine','Наложение 50 / 50'][j],left+s/2,115,'600 29','#22354d')
     for(let k=0;k<2;k++){
       let top=139+k*(h+32)
       x.fillStyle='#e2e6e9';x.fillRect(left,top,s,h)
       const put=im=> detail?x.drawImage(im,0,670,945,593,left+10,top+9,600,600*593/945):x.drawImage(im,left+10,top+8,600,600*1263/945)
       if(j<2)put(images[2*k+j])
       else{
          const a=document.createElement('canvas');a.width=s;a.height=h
          const t=a.getContext('2d');t.fillStyle='#e2e6e9';t.fillRect(0,0,s,h)
          if(detail)t.drawImage(images[2*k+1],0,670,945,593,10,9,600,600*593/945)
          else t.drawImage(images[2*k+1],10,8,600,600*1263/945)
          put(images[2*k]);x.globalAlpha=.5;x.drawImage(a,left,top);x.globalAlpha=1
       }
       if(!j){x.textAlign='left';text('0'+(k+1),left+14,top+36,'bold 24','#455970');x.textAlign='center'}
     }
   }
   return c.toDataURL()
 }
 return [sheet(false),sheet(true)]
}""",images)
for key,url in zip(['overlay','legs_overlay'],render):
    save(key+'.png',url)
b.close()
pw.stop()

