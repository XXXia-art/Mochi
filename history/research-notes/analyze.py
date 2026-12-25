import json,math,numpy as np,itertools
d=json.load(open('runs/diagnostics.json'))
def derive(d,exp=0,length=0,pen=0,bias=0):
 out=[]
 for row in d:
  L=row['L'];ll=row['ll']
  def cost(r):return (r['c']-ll)/r['l']**exp-bias*r['l']+pen*abs(r['l']-(L*(1-length)+row['soft']*length))
  l=sorted(row['scores'],key=cost)
  rank=next(i for i,r in enumerate(l) if r['r'])
  ns=[r for r in l if not r['r']]
  def params(a):
    r=a[0]
    return [r['x'],(cost(a[1])-cost(r))/r['l']**(1-exp),(r['c']-ll)/r['l'],L,r['l']]
  out.append((rank,params(l),params(ns)))
 return out
for exp in [0,.5,1]:
 for pen in [0,.5,1,2,3,4] if exp==0 else [0,.1,.2,.3,.4,.6]:
  s=derive(d,exp,0,pen)
  print(exp,pen,sum(a[0]==0 for a in s),sum(a[0]<3 for a in s))
print('misranked')
for r in d:
 ss=r['scores'];p=next(i for i,z in enumerate(ss) if z['r'])
 if p:print(p,ss[p]['l'],r['L'],round(r['soft'],2),ss[0]['l'],round(ss[p]['c']-ss[0]['c'],2),round(ss[p]['x'],2))
print('thresholds')
for e,pen in [(0,0),(.5,.25),(0,2),(1,.1)]:
 out=derive(d,e,0,pen)
 for th in [2,2.25,2.5,2.75,3.0]:
  def accept(x):return x[0]<=th and x[1]>.6
  print(e,pen,th,sum(accept(k) and r==0 for r,k,u in out),sum(accept(k) and r>0 for r,k,u in out),sum(accept(u) for r,k,u in out))
