from pathlib import Path
import subprocess as sp,base64,sys
import cv2 as cv
import numpy as np
from playwright.sync_api import sync_playwright
root=Path('mochi_zh/collector')
source=(root/'app.mjs').read_text()
loader=source[source.index('function bytes('):source.index('function cancel(')]
source="""import {FaceLandmarker} from '@mediapipe/tasks-vision'
import {take,locate,resample,align} from './geometry.mjs'
const $=id=>document.getElementById(id)
"""+loader+"""
let detector,t=0;
window.crop=async(photos)=>{
 if(detector)detector.close();detector=await load()
 const frames=[];let mult=false
 t+=1500
 for(const q of photos){
  const i=new Image()
  i.src='data:image/jpeg;base64,'+q.image
  await i.decode()
  const face=detector.detectForVideo(i,t+=34).faceLandmarks
  if(face.length>1){mult=true;break}
  const p=face.length===1?locate(face[0],i.width,i.height):null
  if(p)frames.push(take(i,p,q.ms))
 }
 if(mult)return {error:'multi'}
 try{
   const hits=resample(frames,photos.at(-1).ms)
   const pixels=align(hits)
   let store=''
   for(let k=0;k<pixels.length;k+=16384)store+=String.fromCharCode(...pixels.subarray(k,k+16384))
   return {n:hits.length,pixels:btoa(store)}
 }catch(e){return {error:e.message}}
}"""
js=sp.check_output(['node_modules/.bin/esbuild','--bundle','--format=iife','--minify','--sourcefile=dev.js'],cwd=root,input=source.encode()).decode()
cv.setNumThreads(1)
def images(path):
 cap=cv.VideoCapture(str(path));fps=cap.get(cv.CAP_PROP_FPS); assert 15<=fps<=50
 rows=[]
 while True:
    ok,img=cap.read()
    if not ok:break
    width=640
    img=cv.resize(img,(width,round(width*img.shape[0]/img.shape[1])),interpolation=cv.INTER_AREA)
    q=cv.imencode('.jpg',img,[cv.IMWRITE_JPEG_QUALITY,91])[1].tobytes()
    rows.append(dict(image=base64.b64encode(q).decode(),ms=len(rows)*1000/fps))
 cap.release()
 return rows
def main():
 dest=Path('data/jsreset');dest.mkdir(exist_ok=True)
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium')
  a=b.new_page(viewport={'width':1024,'height':768})
  network=[]
  a.on('request',lambda r:network.append(r.url[:60]) if r.url.startswith(('https:','http:')) else None)
  a.goto('http://127.0.0.1:17625/')
  a.add_script_tag(content=js)
  errors=[]
  for i,p in enumerate(sorted(Path('data/fulltest').glob('*.mp4'))):
    out=dest/(p.stem+'.npy')
    if out.exists():continue
    res=a.evaluate('images=>window.crop(images)',images(p))
    if res.get('error'):
      print('reject',i,res['error'],flush=True)
      errors.append(i)
      continue
    np.save(out,np.frombuffer(base64.b64decode(res['pixels']),np.uint8).reshape(res['n'],96,96))
    if (i+1)%5==0:print('finished',i+1,flush=True)
  print('done',len(list(dest.glob('*.npy'))),'errors',len(errors))
  assert network==['http://127.0.0.1:17625/'],network
  b.close()
if __name__=='__main__':main()
