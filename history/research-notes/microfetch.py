from zipfetch import Archive,Path,cf,zipfile,csv,re,sys,random,json
import copy
def micro():
 out={}
 for x in csv.DictReader(open('data/meta_train.csv')):
    if re.search('[a-zA-Z0-9]',x['TEXT']):continue
    text=re.sub('[^一-鿿]','',x['TEXT'])
    if 2<=len(text)<=8:out[x['ID']]=text
 return out
def main():
 size=8730189641
 a=Archive('processed_train',size)
 a.start=size-18*1024*1024
 a.block=a.grab(a.start,size)
 z=zipfile.ZipFile(a)
 rows=micro()
 infos=[i for i in z.infolist() if i.filename.endswith('.mp4') and Path(i.filename).stem in rows]
 print(len(rows),len(infos),sum(i.compress_size for i in infos),flush=True)
 dest=Path('data/micro');dest.mkdir(exist_ok=True)
 def get(info):
    p=dest/Path(info.filename).name
    if p.exists():return
    v=Archive('processed_train',size);v.start=info.header_offset;v.block=v.grab(v.start,min(v.size,v.start+info.compress_size+1024))
    private=copy.copy(z);private.fp=v
    p.write_bytes(private.read(info))
 with cf.ThreadPoolExecutor(4) as e:list(e.map(get,infos))
 print('done',len(list(dest.glob('*.mp4'))),flush=True)
if __name__=='__main__':main()
