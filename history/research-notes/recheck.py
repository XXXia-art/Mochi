from experiment import *
from mochi.face import Tracker
for split in ['val','test']:
 for f in sorted(Path('data/full'+split).glob('*.mp4')):
  raw=Path('data/roi'+split)/(f.stem+'.npy')
  if raw.exists(): continue
  with Tracker('models') as tracker:
   try:
    x,stats=tracker.video(f)
    print(split,'new',len(x),stats,flush=True)
    np.save(raw,x)
   except ValueError as e:print(split,'rejected',str(e),flush=True)
