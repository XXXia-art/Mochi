from experiment import *
from mochi.face import Tracker
def extract(split):
 out=Path('data/fresh'+split);out.mkdir(exist_ok=True)
 start=time.time()
 rows=[r for r in records(split) if (Path('data/full'+split)/(r['key']+'.mp4')).exists()]
 print(len(rows))
 for i,r in enumerate(rows):
  with Tracker('models') as track:
    src=Path('data/full'+split)/(r['key']+'.mp4')
    try:
        x,stats=track.video(src)
        np.save(out/(r['key']+'.npy'),x)
        print(i,len(x),stats,round(time.time()-start,2),flush=True)
    except ValueError as e:print('skip',i,str(e))
if __name__=='__main__':extract(sys.argv[1])
