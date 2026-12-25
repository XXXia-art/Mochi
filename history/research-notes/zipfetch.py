"""Read selected Mandarin face videos from a remote ZIP, requiring standard range support."""
import io,zipfile,subprocess as sp,os,sys,shutil,json,re,csv,random,concurrent.futures as cf,hashlib
from pathlib import Path
class Archive(io.RawIOBase):
 def __init__(self,name,size):
    self.url='https://huggingface.co/datasets/BAAI/Chinese-LiPS/resolve/main/'+name+'.zip'
    self.size=size;self.pos=0
    self.root=Path('data')/('cache-'+name);self.root.mkdir(exist_ok=True)
 def seekable(self):return True
 def tell(self):return self.pos
 def seek(self,pos,whence=0):
    self.pos=pos+[0,self.pos,self.size][whence]
    return self.pos
 def grab(self,a,b):
    out=self.root/f'{a}-{b}'
    if out.exists():return out.read_bytes()
    body=sp.check_output(['curl','-fsLS','--max-time','45','--retry','2','--max-filesize',str(1024*1024*32),'-r',f'{a}-{b-1}',self.url])
    if len(body)!=b-a:raise ValueError((len(body),b-a))
    if a>self.size-6*1024*1024:out.write_bytes(body)
    return body
 def read(self,n=-1):
    a=self.pos;b=min(a+n,self.size) if n>=0 else self.size
    if b<=a:return b''
    if hasattr(self,'block') and a>=self.start and b<=self.start+len(self.block):result=self.block[a-self.start:b-self.start]
    else:result=self.grab(a,b)
    self.pos=b
    return result
def fetch(subset):
 size={'val':4323838539,'test':8445567915}[subset]
 a=Archive(subset,size)
 a.start=size-4*1024*1024
 a.block=a.grab(a.start,size)
 z=zipfile.ZipFile(a)
 infos=[x for x in z.infolist() if x.filename.endswith('_FACE.mp4')]
 print(subset,len(infos),infos[0].filename,infos[0].compress_size,flush=True)
 if len(sys.argv)<=2:return
 from experiment import records
 rows=records(subset)
 wanted={};N=int(sys.argv[2])
 for r in rows:
    if r['short']:wanted.setdefault(r['speaker'],[]).append(r['key'])
 ids={v for l in wanted.values() for v in l[:N]}
 infos=[x for x in infos if x.filename.split('/')[-1].removesuffix('_FACE.mp4') in ids]
 print('request',len(infos),sum(x.compress_size for x in infos),flush=True)
 dest=Path('data/full'+subset);dest.mkdir(exist_ok=True)
 def get(info):
    p=dest/info.filename.split('/')[-1].replace('_FACE','')
    if p.exists():return
    v=Archive(subset,size);v.start=info.header_offset;v.block=v.grab(v.start,min(v.size,v.start+info.compress_size+1024))
    # ZipExtFile uses a private file handle for this one range. Leave the original reader alone.
    import copy
    private=copy.copy(z);private.fp=v
    raw=private.read(info)
    p.write_bytes(raw)
 with cf.ThreadPoolExecutor(3) as e:list(e.map(get,infos))
if __name__=='__main__':fetch(sys.argv[1])
