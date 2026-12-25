import sys,os,csv,re,json,random,time
from pathlib import Path
import cv2,torch,editdistance
import numpy as np
sys.path.insert(0,'mochi_zh')
from mochi.network import Network
from mochi.video import read_crops,prepare
torch.set_num_threads(int(os.getenv('THREADS',3)))
torch.set_num_interop_threads(1)
cv2.setNumThreads(1)
def records(split,mode='eval'):
    s='valid' if split=='val' else split
    rows=list(csv.DictReader(open('data/meta_'+s+'.csv')))
    rows=sorted(rows,key=lambda d:d['ID'])
    rng=random.Random(781)
    rng.shuffle(rows)
    counts={}
    result=[]
    for row in rows:
        key=row['ID']; speaker=key.split('_')[0]
        if re.search('[a-zA-Z0-9]',row['TEXT']):continue
        text=''.join(re.findall('[\u4e00-\u9fff]',row['TEXT']))
        L=len(text)
        if L<3:continue
        if L>15 and mode=='eval':
            if L>32 or counts.get(speaker,0)>=4:continue
            counts[speaker]=counts.get(speaker,0)+1
        result.append(dict(key=key,speaker=speaker,ref=text,path=Path('data/processed_'+split)/f'{key}.mp4',short=L<=15))
    return result
def metric(pred,ref):return editdistance.eval(pred,ref),len(ref),pred==ref
def summarize(rows,key='greedy'):
    if not rows:return '-'
    er,n,c=map(int,np.array([metric(d[key],d['ref']) for d in rows]).sum(0))
    return f'{len(rows)}句, CER {100*er/n:.2f}% ({er}/{n}), exact {c}'
def hidden(m,row,variant='base',store=True):
    cache=Path('features')/variant/(row['key']+'.npy')
    if cache.exists():return torch.from_numpy(np.load(cache)).float()
    crops=read_crops(row['path'])
    kw={'base':{},'flip':{},'in':{'zoom':1.1},'out':{'zoom':.90},'up':{'dy':-4},'down':{'dy':4}}
    if variant=='norm':
        crops=np.clip((crops.astype(float)-crops.mean())*(42/max(crops.std(),10))+107,0,255).astype(np.uint8)
    x=prepare(crops,m.device,**kw.get(variant,{}))
    if variant=='flip':x=x.flip(-1)
    h=m.encode(x[None])
    if store:
        cache.parent.mkdir(exist_ok=True,parents=True)
        np.save(cache,h.cpu().numpy())
    return h
@torch.inference_mode()
def main():
    split=sys.argv[1]
    rows=records(split)
    print(split,len(rows),len(set(d['speaker'] for d in rows)),sum(d['short'] for d in rows),len(records(split,'all')))
    m=Network('models');start=time.time()
    variant=sys.argv[2] if len(sys.argv)>2 else 'base'
    for i,row in enumerate(rows):
        h=hidden(m,row,variant)
        row['greedy']=m.text(m.greedy(m.ctc(h)[0]))
        if (i+1)%10==0:print(i+1,summarize(rows[:i+1]),round(time.time()-start,1),flush=True)
    print('short',summarize([r for r in rows if r['short']]))
    print('long',summarize([r for r in rows if not r['short']]))
    print('all',summarize(rows))
if __name__=='__main__':main()
