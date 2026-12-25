from experiment import *
from benchmark import report
from mochi.recognize import Reader
from argparse import Namespace
from mochi.phrase import PhraseBank
from collections import Counter
import contextlib
def main():
 reader=Reader('models')
 for suite in ['val','test','short']:
    args=Namespace(suite=suite,only='closed',full=False,personal=False,epochs=5,data=Path('data'))
    def feature(row):
        return torch.from_numpy(np.load('features/base/'+row[0]+'.npy'))
    res=report(args,reader,feature)
    print(suite,res['counts']['closed'],res['counts']['default_outside'],flush=True)
    Path('runs/bench-'+suite+'.json').write_text(json.dumps(res))
if __name__=='__main__':main()
