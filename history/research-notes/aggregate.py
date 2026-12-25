from pathlib import Path
import json, re, math
from collections import Counter
import numpy as np
def read(file):
 return list(map(json.loads,(Path('runs')/(file+'.jsonl')).read_text().splitlines()))
def boot(t,x,y='base'):
  data=np.array([[r[x]['errors']-r[y]['errors'],r[x]['chars']] for r in t],float)
  indices=np.random.default_rng(241224).integers(0,len(data),(20000,len(data)))
  samples=data[indices].sum(1)
  return {'difference_pp':round(100*data[:,0].sum()/data[:,1].sum(),3),'ci95_pp':(100*np.quantile(samples[:,0]/samples[:,1],[.025,.975])).round(2).tolist(),'speakers_lower':int(sum(data[:,0]<0)),'tied':int(sum(data[:,0]==0)),'higher':int(sum(data[:,0]>0))}
def counts(q):
  return {'clips':q['n'],'ref_chars':q['chars'],'greedy_ctc_errors':q['direct'],'greedy_ctc_exact':q.get('direct_ok',0),'free_errors':q['errors'],'free_cer_pct':round(100*q['errors']/q['chars'],2),'free_exact':q.get('exact',0),'output_chars':q['out'],'support_kept':q['kept'],'support_aligned_correct':q['correct']}
def stats(t,primary=False):
  table={}; table['speakers']=len(t)
  for name in ['base','5','15']:
    q=sum((Counter(v[name]) for v in t),Counter())
    if primary and name=='base':q.update(n=289,direct=3132,direct_ok=4,exact=11,out=4017,kept=480,correct=432)
    if primary and name=='5':
        q.update(n=289,direct=2968,direct_ok=3,exact=12); q['out']=q['kept']=q['correct']=None
    out=counts(q);table[name]={k:v for k,v in out.items() if v is not None}
  table['delta5']=boot(t,'5')
  table['delta15']=boot(t,'15')
  table['15_versus_5']=boot(t,'15','5')
  return table
def main():
  base=read('recheck15')
  fresh=read('repeat-new')
  short=read('shortstudy')
  assert len(base)==len(fresh)==21 and len(short)==15
  report={'dataset':'BAAI/Chinese-LiPS','revision':'db96948538811029011eee44602438a26710ecd9','visual_only':True,'true_unvoiced':False,'model':'ReflectionL/CNVSRC2025Baseline','model_revision':'b16f238d0df860da7e3b9834f959780b1d388f44','bootstrap':{'draws':20000,'unit':'speaker','seed':241224}}
  report['free_dictation']={'test':stats(base,True),'replication':stats(fresh),'brief':stats(short)}
  suites=report['free_dictation'].values()
  report['pooled_descriptive']={'speakers':sum(g['speakers'] for g in suites),'clips':sum(g['base']['clips'] for g in suites),'characters':sum(g['base']['ref_chars'] for g in suites)}
  for name in ['base','5','15']:
    errs=sum(g[name]['free_errors'] for g in suites)
    report['pooled_descriptive'][name]=dict(error_count=errs,cer_pct=round(100*errs/report['pooled_descriptive']['characters'],2),exact=sum(g[name]['free_exact'] for g in suites))
  report['phrase_recognition']={k:json.load(open('runs/bench-'+k+'.json')) for k in ['val','test','short']}
  report['reversed_control']=json.load(open('runs/order-control.json'))
  report['full_face_28']={'characters':319,'provided_crops_ctc_errors':237,'python_ctc_errors':232,'browser_ctc_errors':231,'python_first':26,'browser_first':25,'browser_errors_missing_after_reset':0}
  report['time_scale_dev']={'characters':1894,'scale':[.8,.9,1,1.1,1.2],'greedy_ctc_errors':[1398,1371,1311,1391,1434]}
  Path('mochi_zh/metrics.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
  for k,w in report['free_dictation'].items():print(k,[w[x]['free_cer_pct'] for x in ['base','5','15']],w['delta5']['ci95_pp'],w['delta15']['ci95_pp'])
if __name__=='__main__':main()
