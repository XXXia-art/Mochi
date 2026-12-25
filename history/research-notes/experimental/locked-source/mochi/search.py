"""Character search with CTC prefix constraints and bidirectional attention."""
from dataclasses import dataclass
import math
import torch
import torch.nn.functional as F

@dataclass
class PathScore:
    ids:tuple
    forward:float
    ctc:float
    backward:float=0.
    prior:float=0.
    def rank(self,ctc=.3,reverse=.25,bonus=0.):
        return ctc*self.ctc+(1-ctc)*((1-reverse)*self.forward+reverse*self.backward)+bonus*len(self.ids)+self.prior

class PrefixCTC:
    """Exact prefix probabilities before pruning. State contains P(y | first t frames)
    with separate masses for paths ending in a blank or a non-blank at t=0..T.
    """
    def __init__(self,logp):
        self.x=logp.double()
        self.blank_cum=self.x[:,0].cumsum(0)
        self.blank=F.pad(self.blank_cum,(1,0))[None]
        self.emit=torch.full_like(self.blank,-torch.inf)

    def complete(self):
        return torch.logaddexp(self.emit[:,-1],self.blank[:,-1]).float()

    def extensions(self,last,choices):
        # A repeated character must start after a blank.
        sources=torch.logaddexp(self.emit[:,:-1],self.blank[:,:-1])
        allowed=torch.where((last[:,None]==choices)[:,:,None],self.blank[:,None,:-1],sources[:,None,:])
        first=allowed+self.x.T[choices]
        return torch.logsumexp(first,-1).float(),first

    def advance(self,ids,first):
        acc=self.x.T[ids].cumsum(-1)
        run=acc+torch.logcumsumexp(first-acc,-1)
        prev=F.pad(run[:,:-1],(1,0),value=-torch.inf)
        gap=self.blank_cum+torch.logcumsumexp(prev-F.pad(self.blank_cum[:-1],(1,0)),-1)
        self.emit=F.pad(run,(1,0),value=-torch.inf)
        self.blank=F.pad(gap,(1,0),value=-torch.inf)

def prune_cache(cache,index):
    return [(k.index_select(0,index),v.index_select(0,index)) for k,v in cache]

def search(model,hidden,logits=None,beam=6,ctc_weight=.30,reverse=.25,bonus=0.,pool=24,prior=None,lm=None,lm_weight=.0):
    if not 1<=beam<=64 or not 0<ctc_weight<1:raise ValueError('beam/ctc_weight out of range')
    if hidden.ndim!=3 or hidden.size(0)!=1:raise ValueError('expected a single video sequence')
    device=hidden.device
    if logits is None:logits=model.ctc(hidden)[0]
    if logits.shape!=(hidden.size(1),model.eos+1):raise ValueError('CTC shape mismatch')
    p=PrefixCTC(logits.log_softmax(-1))
    dec=model.decoder(hidden)
    history=None
    lm_history=None
    lm_scores=hidden.new_zeros(1)
    ids=torch.full((1,1),model.eos,dtype=torch.long,device=device)
    sequences=[()]
    forward=hidden.new_zeros(1)
    done=[]
    max_steps=min(hidden.size(1),max(8,int(hidden.size(1)*.5)+5))
    for j in range(max_steps+1):
        pred,cache=dec.run(ids,history,j)
        pred=pred[:,-1,:]
        endf=forward+pred[:,model.eos]
        endc=p.complete()
        if j:
            for i,seq in enumerate(sequences):
                if math.isfinite(endc[i].item()):
                    done.append(PathScore(seq,endf[i].item(),endc[i].item(),prior=(prior(seq,True) if prior else 0.)+lm_scores[i].item()))
        if j>=max_steps:break
        shortlist=pred.clone()
        shortlist[:,0]=-torch.inf
        shortlist[:,model.eos]=-torch.inf
        if lm is not None and lm_weight:
            scores,lm_cache=lm.run(ids,lm_history,j)
            # Never propose anything absent from the decoder's top visual hypotheses.
            lm_delta=lm_weight*(scores[:,-1].clamp(-11.,0.)+5.)
        else:
            lm_delta=None
        if prior:
            for i,seq in enumerate(sequences):
                for ch,boost in prior.next(seq).items():
                    shortlist[i,ch]+=boost
        choices=shortlist.topk(max(beam,pool),dim=1).indices
        att=forward[:,None]+pred.gather(1,choices)
        prefix,first=p.extensions(ids[:,0],choices)
        joint=(1-ctc_weight)*att+ctc_weight*prefix+bonus*(j+1)
        if prior:
            joint+=torch.tensor([[prior(seq+(n,),False) for n in row] for seq,row in zip(sequences,choices.tolist())],device=device)
        if lm_delta is not None:
            language=lm_scores[:,None]+lm_delta.gather(1,choices)
            joint+=language
        value,selection=joint.flatten().topk(beam)
        if not torch.isfinite(value[0]):break
        if len(done)>=beam and j>=3:
            best=max(z.rank(ctc_weight,0,bonus) for z in done)
            if value[0].item()<best-8.:break
        rows=selection//choices.size(1)
        ids=choices.flatten()[selection,None]
        history=prune_cache(cache,rows)
        if lm_delta is not None:
            lm_history=prune_cache(lm_cache,rows)
            lm_scores=language.flatten()[selection]
        else:
            lm_scores=lm_scores[rows]
        p.advance(ids[:,0],first.flatten(0,1)[selection])
        sequences=[sequences[r]+(v,) for r,v in zip(rows.tolist(),ids[:,0].tolist())]
        forward=att.flatten()[selection]
    done.sort(key=lambda x:x.rank(ctc_weight,0,bonus),reverse=True)
    done=done[:max(beam*2,8)]
    if done and reverse:
        backward=model.decoder(hidden,reverse=True)
        scores=backward.score([tuple(reversed(z.ids)) for z in done])
        for z,score in zip(done,scores.tolist()):z.backward=score
        done.sort(key=lambda x:x.rank(ctc_weight,reverse,bonus),reverse=True)
    return done
