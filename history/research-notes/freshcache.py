from freshdata import choose
from experiment import *
@torch.inference_mode()
def main():
    m=Network('models')
    packs=choose()
    seen=set(r['speaker'] for s in ['val','test'] for r in records(s))
    start=time.time()
    for i,g in enumerate(packs):
        for part in g:
            for r in part:
                assert r['speaker'] not in seen
                _=hidden(m,r)
        print('cached',i+1,len(packs),round(time.time()-start,1),flush=True)
if __name__=='__main__':main()
