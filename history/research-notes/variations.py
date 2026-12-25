from experiment import *
@torch.inference_mode()
def run():
    m=Network('models')
    rows=records('val')
    mode=sys.argv[1]
    start=time.time()
    for i,row in enumerate(rows):
        a=hidden(m,row)
        b=hidden(m,row,mode)
        for name,h in [('base',a),(mode,b),('mix',(a+b)*.5)]:
            p=m.ctc(h)[0]
            row[name]=m.text(m.greedy(p))
            target=torch.tensor(m.labels(row['ref']))
            row['nll_'+name]=float(torch.nn.functional.ctc_loss(p.log_softmax(-1)[:,None,:],target,torch.tensor([p.size(0)]),torch.tensor([len(target)])))
        if (i+1)%20==0 or i==len(rows)-1:
            print(i+1,round(time.time()-start,1),[(summarize(rows[:i+1],k),round(float(np.mean([d['nll_'+k] for d in rows[:i+1]])),3)) for k in ('base',mode,'mix')],flush=True)
run()
