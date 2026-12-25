from smallstudy import small
from personalbench import *
from microfetch import micro
from freshdata import choose
from benchmark import protocol,find_videos,verify
def origin(g):
    return [[[(row['key'],row['speaker'],row['ref']) for row in piece] for piece in pack] for pack in g]
for name in ['test','val','short','replication','brief']:
    g=protocol(Path('data'),name)
    for pack in g:verify(*pack)
    print(name,len(g),tuple(sum(len(gr[j]) for gr in g) for j in range(3)))
    if name in ('val','test'):assert [list(pack) for pack in g]==origin(groups(name))
    if name=='replication':assert [list(pack) for pack in g]==origin(choose())
    if name=='brief':assert [list(pack) for pack in g]==origin(small())
    if name=='short':assert {k:t for k,s,t in g[0][2]}==micro()
    assert all(k in find_videos(Path('data'),name,False) for k in [])
    if name in ('val','test'):
        full=find_videos(Path('data'),name,True)
        expected={k for _,__,te in g for k,s,t in [r for r in te if len(r[2])<=15][:2 if name=='test' else 3]}
        assert set(full)==expected
    vids=find_videos(Path('data'),name,False)
    assert all(k in vids for pack in g for part in pack for k,s,t in part)
print('all match')
