from experiment import *
from mochi.recognize import difference
from benchmark import protocol
import math
@torch.inference_mode()
def run():
 m=Network('models')
 rows=list(map(json.loads,open('runs/test-free.jsonl')))
 bad=skips=0
 for r in rows:
    h=torch.from_numpy(np.load(f"features/base/{r['key']}.npy"));y=m.ctc(h)[0]
    direct=m.text(m.greedy(y))
    bad+=int(direct!=r['direct'])
    skips+=int(not direct and float(y.softmax(-1)[:,0].mean())>.97 and bool(r['final']))
 print('greedy changes',bad,'guard differences',skips)
 assert not bad and not skips
 speakers=set(); keys=set(); nrows=0; chars=0
 for split in ['test','replication','brief']:
    jobs=protocol(Path('data'),split)
    ids={s for _,__,te in jobs for k,s,t in te}
    assert speakers.isdisjoint(ids)
    speakers |= ids
    for tr,va,te in jobs:
        assert len(tr)==12 and len(va)==4
        assert {r[2] for r in te}.isdisjoint(r[2] for r in tr+va)
        for k,s,t in tr+va+te:
            assert k not in keys;keys.add(k)
        nrows+=len(te)
        chars+=sum(len(x[2]) for x in te)
 print('disjoint',len(speakers),nrows,chars,'overall calibration and test videos',len(keys))
 assert len(speakers)==57 and nrows==469 and chars==7008
 assert sum(1 for k in json.load(open('runs/support-test.json')) if k[-2] and sum(k[:3])>=math.log(.9)*3)==480
 print('verified')
run()
