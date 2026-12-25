from experiment import *
from collections import defaultdict

def enrollment(split,n=10,exclude_ref=True):
    fields=records(split)
    skip={t['key'] for t in fields}
    avoid={t['ref'] for t in fields} if exclude_ref else set()
    buckets=defaultdict(list)
    for row in records(split,'all'):
        if row['key'] in skip or row['ref'] in avoid or len(row['ref'])>48:continue
        buckets[row['speaker']].append(row)
    return [v[i] for i in range(n) for v in buckets.values() if len(v)>i]
@torch.inference_mode()
def save(split,n):
    m=Network('models');start=time.time()
    rows=enrollment(split,n)
    for i,row in enumerate(rows):
        h=hidden(m,row)
        if i%10==0:print(i,len(rows),round(time.time()-start,2),flush=True)
if __name__=='__main__':save(sys.argv[1],int(sys.argv[2]))
