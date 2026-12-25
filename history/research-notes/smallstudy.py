from freshdata import *
def small(root=Path('data')):
    already={group[0][0]['speaker'] for group in choose(root)}
    rows=sorted(csv.DictReader((root/'meta_train.csv').open(encoding='utf-8')),key=lambda r:r['ID'])
    random.Random(3614).shuffle(rows)
    fields=defaultdict(dict)
    for r in rows:
        k=r['ID'];s=k.split('_')[0]
        if s in already or re.search('[a-zA-Z0-9]',r['TEXT']):continue
        t=''.join(re.findall('[一-鿿]',r['TEXT']))
        if not 3<=len(t)<=18:continue
        p=root/'micro'/(k+'.mp4') if len(t)<=8 else root/'smallstudy'/(k+'.mp4')
        fields[s].setdefault(t,dict(key=k,speaker=s,ref=t,path=p))
    out=[]
    for s in sorted(fields):
        exam=[r for t,r in fields[s].items() if len(t)>8][:5]
        if len(exam)<5:continue
        hold=[v['ref'] for v in exam]
        candidates=sorted([r for t,r in fields[s].items() if t not in hold],key=lambda r:len(r['ref']))[:16]
        if len(candidates)<16:continue
        cal=[r for j,r in enumerate(candidates) if j%4!=0]
        valid=candidates[::4]
        out.append((cal,valid,exam))
    return out
def fetch_smalls():
    packs=small()
    allrows=[v for g in packs for part in g for v in part]
    print('speakers',len(packs),'total',len(allrows),'characters',*[sum(len(r['ref']) for pack in packs for r in pack[i]) for i in range(3)],flush=True)
    size=8730189641
    keys={r['key'] for r in allrows if not r['path'].exists()}
    a=Archive('processed_train',size)
    a.start=size-18*1024*1024
    a.block=a.grab(a.start,size)
    z=zipfile.ZipFile(a)
    infos=[i for i in z.infolist() if i.filename.endswith('.mp4') and Path(i.filename).stem in keys]
    print('new',len(infos),'bytes',sum(i.compress_size for i in infos),flush=True)
    dest=Path('data/smallstudy');dest.mkdir(exist_ok=True)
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
    assert all(row['path'].is_file() for row in allrows)
    print('all ready')
if __name__=='__main__':fetch_smalls()
