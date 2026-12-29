"""Render the static rig in the local project viewer, including isolated visible slots."""
from pathlib import Path
import base64, io
from PIL import Image
from export_policeman_psd import make_layer, nested_layers, pytoshop
dst=Path(__file__).resolve().parent/"fat_poses"
from playwright.sync_api import sync_playwright
pw=sync_playwright().start()
b=pw.chromium.launch(channel='chrome')
p=b.new_page(device_scale_factor=4)
p.on('pageerror',lambda e: print(str(e)))
p.goto('http://127.0.0.1:18938/Repo/TestRunnerBuild/tools/spine_viewer/index.html')
p.wait_for_selector('.card',timeout=6000)
p.select_option('#assetSelect',p.evaluate("String(state.assets.findIndex(a=>a.label.includes('fat_poses')))"))
p.wait_for_function("state.cards.length===8",timeout=6000)
p.wait_for_timeout(450)

print(p.evaluate("""()=>state.cards.map(({canvas:c,ctx:x,runner:r})=>{renderSkeleton(x,c,r.sk,state.bounds);let d=x.getImageData(0,0,c.width,c.height).data,k=d.length-1;while(d[k]<128)k-=4;let {scale,cy}=getCameraTransform(c,state.bounds,1,0,0);return [c.width,c.height,Math.round(cy+(c.height/2-Math.floor(k/4/c.width)-1)/scale/devicePixelRatio)]})"""))

def decode(url):
    return base64.b64decode(url.split(",")[1])
for detail in (False,True):
    url=p.evaluate("""detail=>{
      const a=document.createElement('canvas'),s=560,h=detail?390:486
      a.width=4*s;a.height=2*h+168
      const x=a.getContext('2d')
      x.fillStyle='#efece5';x.fillRect(0,0,a.width,a.height)
      x.fillStyle='#192439';x.font='bold 34px Segoe UI'
      x.fillText(detail?'Таз и ноги':'Толстый полицейский',38,51)
      x.textAlign='right';x.font='24px Segoe UI'
      x.fillText('Верхний ряд — ближняя нога впереди     /     Нижний ряд — дальняя',a.width-38,50)
      for(let i=0;i<8;i++){
        let {canvas:c,runner:r,ctx}=state.cards[i]
        let left=i%4*s,top=130+Math.floor(i/4)*(h+18)
        if(i<4){
           x.fillStyle='#43546a';x.font='600 25px Segoe UI';x.textAlign='center'
           x.fillText(['Широкий шаг','Касание пяткой','Опора','Перенос ноги'][i],left+s/2,104)
        }
        x.fillStyle='#d9dde1';x.fillRect(left+12,top,s-24,h)
        renderSkeleton(ctx,c,r.sk,state.bounds,detail?1.77:1,detail?-6:0,detail?-113:0)
        x.save();x.beginPath();x.rect(left+12,top,s-24,h);x.clip()
        x.drawImage(c,left,top+(h-s*c.height/c.width)/2,s,s*c.height/c.width);x.restore()
      }
      return a.toDataURL()
    }""",detail)
    (dst/("legs.png" if detail else "poses.png")).write_bytes(decode(url))
groups=[]
for i in range(8):
    layers=[]
    entries=p.evaluate("""i=>{
      const {canvas:c,ctx,runner:r}=state.cards[i], sk=r.sk, all=sk.drawOrder
      let entries=[]
      try{
        for(let slot of all){
          if(!slot.getAttachment())continue
          sk.drawOrder=[slot]
          renderSkeleton(ctx,c,sk,state.bounds)
          let d=ctx.getImageData(0,0,c.width,c.height).data
          let l=c.width,top=c.height,right=0,bot=0
          for(let k=3;k<d.length;k+=4)if(d[k]>40){
             const z=(k-3)/4,x=z%c.width,y=Math.floor(z/c.width)
             l=Math.min(l,x);top=Math.min(top,y);right=Math.max(right,x);bot=Math.max(bot,y)
          }
          if(right<=l)throw Error(slot.data.name)
          const out=document.createElement('canvas');out.width=right-l+1;out.height=bot-top+1
          const g=out.getContext('2d')
          const stroke=ctx.stroke
          try{
            ctx.stroke=()=>{}
            renderSkeleton(ctx,c,sk,state.bounds)
          }finally{ctx.stroke=stroke}
          g.drawImage(c,-l,-top)
          entries.push([slot.data.name.replace('pol_fat_s_',''),l,top,out.toDataURL()])
        }
      }finally{sk.drawOrder=all}
      return entries
    }""",i)
    for name,x,y,url in reversed(entries):
        layers.append(make_layer(name,Image.open(io.BytesIO(decode(url))),x+i%4*1200,y+i//4*1040))
    assert len(layers)==13
    groups.append(nested_layers.Group(name=f"{i+1:02d}_"+["stride","contact","support","pass"][i%4],layers=layers,closed=True,visible=True))
b.close()
pw.stop()
psd=nested_layers.nested_layers_to_psd(groups,color_mode=pytoshop.enums.ColorMode.rgb,size=(4800,2080))
with (dst/"Fat_Poses.psd").open("wb") as fp:
    psd.write(fp)
from psd_tools import PSDImage
doc=PSDImage.open(dst/"Fat_Poses.psd")
print(doc.size,[len(g) for g in doc])

