"""Optional UER Chinese language prior. Score visual shortlists only."""
from pathlib import Path
import torch
from torch.nn import functional as F
from .network import heads,join

class MandarinLM:
    def __init__(self,model,folder):
        root=Path(folder)/'lm'
        self.w=torch.load(root/'pytorch_model.bin',map_location='cpu',weights_only=True,mmap=True)
        if model.device.type!='cpu':self.w={k:v.to(model.device) for k,v in self.w.items()}
        vocab={ch:i for i,ch in enumerate((root/'vocab.txt').read_text(encoding='utf8').splitlines())}
        self.mapping=torch.tensor([vocab.get(ch,vocab['[UNK]']) for ch in model.tokens],device=model.device)
        self.mapping[model.eos]=vocab['[CLS]']
        self.proj=self.w['lm_head.weight'].index_select(0,self.mapping)

    def linear(self,x,p):
        return torch.addmm(self.w[p+'bias'],x.flatten(0,1),self.w[p+'weight']).unflatten(0,x.shape[:2])

    def norm(self,x,p):
        return F.layer_norm(x,(768,),self.w[p+'weight'],self.w[p+'bias'],1e-5)

    def run(self,ids,history=None,offset=0):
        x=F.embedding(self.mapping[ids],self.w['transformer.wte.weight'])
        x=x+self.w['transformer.wpe.weight'][offset:offset+ids.shape[1]]
        cache=[]
        for j in range(12):
            p=f'transformer.h.{j}.'
            hidden=self.norm(x,p+'ln_1.')
            q,k,v=[heads(h) for h in self.linear(hidden,p+'attn.c_attn.').chunk(3,-1)]
            if history is not None:
                k=torch.cat([history[j][0],k],2)
                v=torch.cat([history[j][1],v],2)
            cache.append((k,v))
            att=F.scaled_dot_product_attention(q,k,v,is_causal=ids.shape[1]>1)
            x=x+self.linear(join(att),p+'attn.c_proj.')
            y=self.linear(self.norm(x,p+'ln_2.'),p+'mlp.c_fc.')
            x=x+self.linear(F.gelu(y,approximate='tanh'),p+'mlp.c_proj.')
        pred=F.linear(self.norm(x,'transformer.ln_f.'),self.proj)
        pred[...,0]=-torch.inf
        pred[...,1]=-torch.inf
        pred[...,-1]=-torch.inf
        return pred.log_softmax(-1),cache
