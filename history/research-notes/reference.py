import sys,torch,yaml,time
from argparse import Namespace
sys.path[:0]=['lookup/cn25/VSR','mochi_zh']
from espnet.nets.pytorch_backend.e2e_asr_transformer import E2E
from mochi.network import Network
torch.set_num_threads(3)
torch.manual_seed(132)
m=Network('models')
cfg=yaml.safe_load(open('lookup/cn25/VSR/conf/test_cnvsrc-single.yaml'))['model']['visual_backbone']
cfg['ddim']=cfg['adim']
cfg['dheads']=cfg['aheads']
r=E2E(4470,Namespace(**cfg)).eval()
print(r.load_state_dict(m.w))
def check(t,x,y):
 print(t,(x-y).abs().mean().item(),(x-y).abs().max().item(),torch.nn.functional.cosine_similarity(x,y,dim=-1).mean().item())
with torch.inference_mode():
 x=torch.randn(1,54,88,88)
 start=time.perf_counter()
 a=m.frontend(x)
 print('cnn',time.perf_counter()-start)
 b=r.encoder.frontend(x.unsqueeze(2))
 check('cnn',a,b)
 start=time.perf_counter()
 c=m.encode_features(a)
 print('encoder',time.perf_counter()-start)
 d=r.encoder(x.unsqueeze(2),None)[0]
 check('encoder',c,d)
 check('ctc',m.ctc(c),r.ctc.ctc_lo(d))
 for rev in [False,True]:
  dec=m.decoder(c,rev)
  ref=r.r_decoder if rev else r.decoder
  targets=torch.randint(0,4470,(1,18))
  outputs=ref(targets,torch.ones(1,18,18,dtype=torch.bool).tril(),c,None)[0].log_softmax(-1)
  pred=dec.run(targets)[0]
  check('dec full',pred,outputs)
  history=None
  vv=[]
  for i in range(targets.size(1)):
   o,history=dec.run(targets[:,i:i+1],history,i); vv.append(o)
  check('dec step',torch.cat(vv,1),outputs)
