"""Synthetic-test reference for state transitions only."""
from collections import deque
import math
from tests import reference_state as old
PER=(24,52,104,233)
def money(x):return 'NA' if x is None else '%.2f'%(math.floor(100*x+.5)/100)
def evt(old,d):return ('持有' if d else '空白') if old==d else '清空' if not d else '反手' if old else '新开'
def signal(s,prev_y,y,r,ci):
    g=(s-r)*100/r
    z=(y-r)*100/r
    a=(y-prev_y)/prev_y*100 if prev_y else 0
    side=1 if g>0 else -1
    yr=1 if y>r else -1 if y<r else 0
    ready=prev_y is not None and ci is not None
    good=ready and yr*(s-r)>0 and yr*ci>-100 and not min(y,r)<=s<=max(y,r)
    gate=lambda x,c:math.floor(abs(x)*1e12+.5)>math.floor(c*1e12+.5)+10000
    passed=good and abs(g)<=5 and gate(z,.001) and side*z>=0 and gate(a,.006) and side*a>=0 and yr==side
    return side if passed else 0,g
class Mirror:
    def __init__(self):
        self.x=old.Inputs();self.s=old.State();self.y=None;self.closes=deque(maxlen=89)
        self.e=[None]*4;self.prev=[None]*4;self.d=0;self.ref=None;self.mark=self.due=0
    def step(self,bar):
        t,o,h,l,c,v,n=bar
        prior=self.s;top=self.d;ref=self.ref;marked=self.mark
        if v:
            self.s,_=old.step(prior,self.x.feed(c))
            e=[c if x is None else x+(c-x)*2/(p+1) for p,x in zip(PER,self.e)]
            y=c if self.y is None else self.y+(c-self.y)*2/170
            self.closes.append(c);ci=None
            if len(self.closes)==89:
                avg=math.fsum(self.closes)/89
                mad=math.fsum(abs(q-avg) for q in self.closes)/89
                if mad:ci=(c-avg)/(.015*mad)
            sig,g=signal(c,self.y,y,e[3],ci)
            d=top;ended=False
            if d and d*g<=-.17:d=0;ended=True;self.ref=None
            if not d and sig and self.e[3] is not None:
                d=sig;self.ref=ref if ended and ref is not None else c
            stay=bool(top and d==top and ref is not None)
            self.mark=(self.mark if d else 0)|(self.due if stay else 0)
            self.due=sum(1<<j for j,x in enumerate(self.e) if stay and x is not None and d*(c-x*(1-d*.3/100))<=0)
            self.d=d;self.y=y
        tags=tuple(money(x*(1-top*.3/100)) if x is not None and top else 'NA' for x in self.prev)
        if v:self.prev,self.e=self.e,e
        return (self.d,self.ref,self.mark,self.due,self.mark&~marked,marked&~self.mark,tags,top,evt(top,self.d),self.s.d,self.s.ref,int(self.s.marked),evt(prior.d,self.s.d),self.e[3])
