from rep_eval import *
def main():
    original=list(map(json.loads,open('runs/perbeam.jsonl')))
    dest=Path('runs/recheck15.jsonl')
    s=list(map(json.loads,dest.open())) if dest.exists() else []
    m=Network('models'); start=time.time()
    for i,(tr,va,te) in enumerate(groups('test')):
        if i<len(s):continue
        states=learner(m,data(m,tr),data(m,va))
        check=direct_errors(m,data(m,te),states[5]['layer'])
        prev=original[i]['stats']
        assert check['errors']==prev['direct']
        tp=score(m,data(m,te),states[15]['layer'])
        item={'i':i,'base':dict(errors=prev['base'],chars=prev['chars']),'5':dict(errors=prev['final'],chars=prev['chars']),'15':tp,'epoch':states[15]['epoch']}
        s.append(item)
        with dest.open('a') as out:out.write(json.dumps(item)+'\n')
        print(i+1,'of 21',round(time.time()-start,1),flush=True)
    summary(s)
if __name__=='__main__':main()
