from experiment import *
@torch.inference_mode()
def run():
    m=Network('models')
    r=records('test')
    assert not set(x['speaker'] for x in r)&set(x['speaker'] for x in records('val'))
    print('test set',len(r),sum(d['short'] for d in r),'speakers',len(set(x['speaker'] for x in r)))
    print('short list',len(set(x['ref'] for x in r if x['short'])))
    start=time.time()
    for i,x in enumerate(r):
        h=hidden(m,x)
        if i%20==19:print(i+1,round(time.time()-start,2),flush=True)
run()
