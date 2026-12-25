from experiment import *
from collections import Counter
from torch.nn import functional as F
@torch.no_grad()
def main():
    rows=records('val')
    net=Network('models');t0=time.time(); output=[]
    dest=Path('runs/pace.jsonl')
    if dest.exists():output=list(map(json.loads,dest.open()))
    scales=[.80,.90,1.,1.10,1.20]
    for i,row in enumerate(rows):
        if i<len(output):continue
        store=Path('features/cnn')/(row['key']+'.npy')
        if not store.exists():
            f=net.frontend(prepare(read_crops(row['path']),net.device)[None])
            store.parent.mkdir(exist_ok=True,parents=True);np.save(store,f.numpy())
        else:f=torch.from_numpy(np.load(store))
        labels=net.labels(row['ref'])
        t=f.size(1)
        record={'chars':len(labels),'frames':t}
        for s in scales:
            if s==1.:h=hidden(net,row)
            else:
                x=F.interpolate(f.transpose(1,2),size=round(t*s),mode='linear',align_corners=False).transpose(1,2)
                h=net.encode_features(x)
            y=net.ctc(h)[0].log_softmax(-1)
            pred=net.text(net.greedy(y))
            ce=F.ctc_loss(y[:,None],torch.tensor(labels),torch.tensor([y.size(0)]),torch.tensor([len(labels)]),reduction='sum')
            p=y.exp()
            rec={'err':editdistance.eval(pred,row['ref']),'chars':len(pred),'ce':float(ce),'entropy':float(-(p*y).sum()/max(len(pred),1)),'perframe':float(-(p*y).sum()/len(y))}
            record[str(s)]=rec
        with dest.open('a') as f:f.write(json.dumps(record)+'\n')
        output.append(record)
        if (i+1)%10==0:print(i+1,len(rows),round(time.time()-t0,1),flush=True)
    for s in scales:
        print(s,sum((Counter(r[str(s)]) for r in output),Counter()))
    for name in ['entropy','perframe','ce','err']:
        print('best-by',name,sum((Counter(min([r[str(s)] for s in scales],key=lambda z:z[name])) for r in output),Counter()))
if __name__=='__main__':main()
