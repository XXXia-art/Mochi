from pool import *
from mochi.adapt import fit
def experiment():
 split='val'
 count=int(sys.argv[1])
 epochs=int(sys.argv[2])
 lr=float(sys.argv[3])
 aux=float(sys.argv[4]) if len(sys.argv)>4 else 0.
 width=int(sys.argv[5]) if len(sys.argv)>5 else 96
 name=f't{count}w{width}lr{lr}a{aux}'
 m=Network('models')
 rows=records(split)
 train=enrollment(split,count)
 assert {v['ref'] for v in train}.isdisjoint(x['ref'] for x in rows)
 cache=[(hidden(m,x)[0],x['ref']) for x in train]
 evals=[hidden(m,x)[0] for x in rows]
 print(name,len(cache),sum(len(z) for h,z in cache),flush=True)
 start=time.time()
 @torch.no_grad()
 def assess(epoch,model,trainloss):
  total=0.
  loss=[]
  for x,r in zip(evals,rows):
   logits=m.ctc(model(x))
   r['pred']=m.text(m.greedy(logits))
   target=torch.tensor(m.labels(r['ref']))
   loss.append(float(torch.nn.functional.ctc_loss(logits.log_softmax(-1)[:,None,:],target,torch.tensor([len(x)]),torch.tensor([len(target)]))))
  print(epoch,round(trainloss,3),'dev',summarize(rows,'pred'),round(float(np.mean(loss)),4),round(time.time()-start,2),flush=True)
  model.save('runs/'+name+'-e'+str(epoch)+'.pt')
 fit(m,cache,epochs=epochs,batch=6,lr=lr,width=width,callback=assess,aux=aux)
if __name__=='__main__':experiment()
