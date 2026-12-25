from pathlib import Path
from collections import Counter,defaultdict
import csv,re,random,zipfile,copy
from zipfetch import Archive,cf
def choose(root=Path('data')):
    rows=sorted(csv.DictReader((root/'meta_train.csv').open(encoding='utf-8')),key=lambda r:r['ID'])
    random.Random(1207).shuffle(rows)
    fields=defaultdict(dict)
    excluded=set()
    for r in rows:
        if re.search('[a-zA-Z0-9]',r['TEXT']):continue
        ref=''.join(re.findall('[一-鿿]',r['TEXT'])); L=len(ref); k=r['ID']; s=k.split('_')[0]
        if 2<=L<=8:excluded.add(s)
        if 9<=L<=32:fields[s].setdefault(ref,dict(ref=ref,key=k,speaker=s,path=root/'fresh21'/(k+'.mp4')))
    result=[]
    for s in sorted(set(fields)-excluded):
        test=[v for t,v in fields[s].items() if len(t)<=18][:5]
        cal=[v for t,v in fields[s].items() if len(t)>=19][:16]
        if len(test)<5 or len(cal)<16:continue
        result.append((cal[:12],cal[12:],test))
    return result
def fetch():
    size=8730189641
    packs=choose()
    keys={v['key'] for group in packs for part in group for v in part}
    print('speakers',len(packs),'videos',len(keys),'refs', [sum(len(r['ref']) for g in packs for r in g[i]) for i in range(3)],flush=True)
    a=Archive('processed_train',size)
    a.start=size-18*1024*1024
    a.block=a.grab(a.start,size)
    z=zipfile.ZipFile(a)
    infos=[i for i in z.infolist() if i.filename.endswith('.mp4') and Path(i.filename).stem in keys]
    print('requested',len(infos),'bytes',sum(i.compress_size for i in infos),flush=True)
    dest=Path('data/fresh21');dest.mkdir(exist_ok=True)
    def get(info):
        p=dest/Path(info.filename).name
        if p.exists():return
        v=Archive('processed_train',size);v.start=info.header_offset;v.block=v.grab(v.start,min(v.size,v.start+info.compress_size+1024))
        private=copy.copy(z);private.fp=v
        tmp=p.with_suffix('.part')
        tmp.write_bytes(private.read(info));tmp.replace(p)
    with cf.ThreadPoolExecutor(4) as e:
        for i,_ in enumerate(e.map(get,infos),1):
            if i%50==0:print(i,flush=True)
    print('done',len(list(dest.glob('*.mp4'))))
if __name__=='__main__':fetch()
