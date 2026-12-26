"""Forward-only. Exchange filters and margin tiers are explicit proxies."""
from collections import Counter
from decimal import Decimal
import math

def rounded(price,side):
    return (math.ceil(price*100-1e-8) if side==1 else math.floor(price*100+1e-8))/100

def maintenance(n,tiers):
    x=last=0
    for limit,rate in tiers:
        x+=max(0,min(n,limit)-last)*rate
        if n<=limit:return x
        last=limit
    return x+(n-last)*.05

def ladder(a,side,units,opt):
    # Round down against the original quantity. Allocate any dust to the last leg.
    out=[]; rest=units
    for k,(b,w) in enumerate(zip(opt['targets'],opt['weights']),1):
        p=rounded(a*(1+side*b*.0001),side)
        last=k==len(opt['weights'])
        n=rest if last else min(rest,int(Decimal(str(w))*units//100))
        if n>0:
            out.append([p,n,k])
            rest-=n
    assert sum(q for _,q,_ in out)==units
    return out

class Book:
    def __init__(self,opt):
        self.opt=opt
        self.cash=self.eq=self.peak=self.day_start=opt['initial']
        self.dd=self.daydd=0.
        self.s=0;self.n=0;self.p=0.;self.mark=None;self.sl=None
        self.pending=None;self.exit='';self.grid=[]
        self.trades=[];self.logs=[];self.daily=[];self.events=[];self.issues=[]
        self.cnt=Counter();self.id=0;self.marks=0;self.total=0;self.bars=0;self.nzero=0
        self.loweq=self.eq;self.highn=0.;self.market0=None;self.market1=None
        self.prev_daily_market=None;self.ddt=None;self.top_t=opt['start'];self.dates=None
        self.t=0;self.phase='OPEN';self.tickms=None;self.prevday=None;self.mark_missing=0;self.fees_seen=0
    def audit(self,kind,base,px,q,gross,fee,slip,fund,ref=None,stamp=None):
        k=self.id if ref is None else ref
        self.cash+=gross-fee+fund
        r=self.trades[k-1]
        r['gross']+=gross;r['fee']+=fee;r['funding']+=fund;r['slip']+=slip
        r['net']+=gross-fee+fund
        when=self.t*1000 if self.tickms is None else self.tickms
        self.logs.append((when if stamp is None else stamp,k,kind,r['side'],base,px,q,gross,fee,slip,fund,self.cash,self.phase if stamp is None else 'FUND'))
    def fill_entry(self,op):
        born,side,n,level,why,signal,est=self.pending
        self.pending=None
        assert self.t>=born and signal<=born*1000 and not self.s
        a=rounded(op*(1+side*self.opt['slip']),side)
        if self.opt['stop_mode']=='fixed':
            level=rounded(a*(1-side*self.opt['offset']),side)
        if side*(op-level)<=0:self.cnt['jump_reject']+=1;return
        notional=a*n/1000
        fee=notional*self.opt['fee']
        margin=notional/self.opt['leverage']
        tiers=self.opt['tiers']
        if not (self.opt['min_value']<=notional<=tiers[-1][0]
                and 0<n<=self.opt['max_qty']*1000
                and margin+fee<=self.cash and margin>maintenance(notional,tiers)):
            self.cnt['size_reject']+=1;return
        grid=ladder(a,side,n,self.opt)
        if not grid:self.cnt['ladder_reject']+=1;return
        self.s=side;self.n=n;self.p=a;self.grid=grid;self.sl=level;self.id+=1
        self.highn=max(self.highn,notional)
        self.trades.append(dict(id=self.id,signal_ms=signal,order_s=born,entry_s=self.t,side=side,why=why,
            estimate=est,entry=a,qty=n/1000,stop0=level,tp=0,exit_s=None,exit='',gross=0.,fee=0.,slip=0.,funding=0.,net=0.))
        self.audit('ENTRY',op,a,n/1000,0.,fee,abs(a-op)*n/1000,0.)
        self.cnt[why]+=1
    def reduce(self,kind,base,units=None):
        n=self.n if units is None else units
        assert self.s and 0<n<=self.n
        qty=n/1000
        if kind.startswith('TP'):
            px=base;fee=px*qty*(self.opt['limit_fee'] if self.opt['limit_fee'] is not None else self.opt['fee']);slip=0.
            self.trades[-1]['tp']=int(kind[2:])
        elif kind=='LIQ_proxy':
            # Assume loss of the remaining isolated principal, fee included.
            px=self.p*(1-self.s/self.opt['leverage']);fee=slip=0.
        else:
            px=rounded(base*(1-self.s*self.opt['slip']),-self.s);fee=px*qty*self.opt['fee'];slip=abs(px-base)*qty
        self.audit(kind,base,px,qty,self.s*qty*(px-self.p),fee,slip,0.)
        self.cnt[kind]+=1
        self.n-=n
        if not self.n:
            self.trades[-1].update(exit_s=(self.tickms/1000 if self.tickms is not None else self.t),exit=kind)
            self.s=0;self.p=0.;self.sl=None;self.grid=[];self.exit=''
    def targets(self,extreme):
        while self.grid and self.s*(extreme-self.grid[0][0])>=.01-1e-8:
            px,n,k=self.grid.pop(0)
            self.reduce('TP'+str(k),px,n)
            if self.s and self.opt['breakeven'] and k>=self.opt['breakeven']:
                self.sl=self.s*max(self.s*self.p,self.s*self.sl)
    def risk(self,mark):
        n=mark*self.n/1000
        if not self.s:return False
        margin=self.p*self.n/(1000*self.opt['leverage'])
        return margin+self.s*self.n/1000*(mark-self.p)<=maintenance(n,self.opt['tiers'])
    def path(self,h,l,c,mh,ml):
        s=self.s; good,bad,mbad=(h,l,ml) if s==1 else (l,h,mh)
        hit=s*(bad-self.sl)<=1e-9
        tp=s*(good-self.grid[0][0])>=.01-1e-8
        if self.risk(mbad):
            self.issues.append((self.t-60,self.id,'mark_risk',self.sl,bad,good,c))
            if not self.opt['alt'] or not hit:
                self.reduce('LIQ_proxy',mbad);return
        if hit and tp:self.issues.append((self.t-60,self.id,'SL_TP',self.sl,bad,good,c))
        if hit and (not tp or not self.opt['alt']):
            self.reduce('STOP',self.sl);return
        if tp:
            self.targets(good)
            if self.s and s*(bad-self.sl)<=1e-9:
                if not hit:self.issues.append((self.t-60,self.id,f"TP{self.opt['breakeven']}_BE",self.sl,bad,good,c))
                if hit or not self.opt['alt'] or s*(c-self.sl)<=1e-9:self.reduce('STOP',self.sl)
    def fund(self,snap,event):
        d,s,n=snap
        if not s:return
        stamp,rate,mp=event
        if not mp:
            mp=self.mark;self.cnt['fund_approx']+=1
        assert mp and self.t*1000<=stamp<(self.t+60)*1000
        amount=-s*n/1000*mp*rate
        self.audit('FUND',mp,mp,n/1000,0.,0.,0.,amount,ref=d,stamp=stamp)
        self.cnt['funded']+=1
    def ticks(self,path):
        self.phase='TICK'
        self.cnt['priced_minutes']+=1
        for tm,px in path:
            if not self.s:break
            self.tickms=tm
            if self.s*(px-self.sl)<=1e-9:self.reduce('STOP',px)
            else:self.targets(px)
        self.tickms=None;self.phase='BAR_END'
    def minute(self,m,event,path=None):
        t,o,h,l,c,v,mo,mh,ml,mc=m
        self.t=t;self.phase='OPEN'
        if event:self.fees_seen+=1
        pre=(self.id,self.s,self.n)
        if not mo:
            self.mark_missing+=1
            if self.s:self.cnt['unpriced']+=1
            mo=mh=ml=mc=self.mark or o
        if self.pending and t>=self.pending[0]+300:
            self.cnt['expired']+=1;self.pending=None
        if self.s and self.risk(mo):
            self.reduce('LIQ_proxy',mo)
        if v>0:
            if self.s:
                if self.s*(o-self.sl)<=1e-9:self.reduce('GAP_STOP',o)
                elif self.exit:self.reduce(self.exit,o)
                else:self.targets(o)
            if self.pending and t>=self.pending[0]+self.opt['delay']:
                if self.s:raise AssertionError('unexpected position')
                self.fill_entry(o)
        post=(self.id,self.s,self.n)
        if event:
            if pre!=post:self.cnt['boundary']+=1
            self.fund(post if self.opt['fund_after'] else pre,event)
        self.t=t+60;self.phase='BAR_END'
        if self.s and v>0 and path and not event and not self.risk(ml if self.s>0 else mh):
            self.t=t
            self.ticks(path)
            self.t=t+60
        elif self.s and v>0:self.path(h,l,c,mh,ml)
        elif self.s and self.risk(ml if self.s>0 else mh):self.reduce('LIQ_proxy',ml if self.s>0 else mh)
        self.mark=mc
        self.eq=self.cash+self.s*self.n/1000*(mc-self.p)
        if self.eq>self.peak:self.peak=self.eq;self.top_t=t+60
        dd=1-self.eq/self.peak
        if dd>self.dd:self.dd=dd;self.dates=(self.top_t,t+60)
        self.daydd=max(self.daydd,dd)
        self.loweq=min(self.eq,self.loweq)
        if self.market0 is None:self.market0=o;self.prev_daily_market=o
        if v:self.market1=c
        self.total+=1;self.nzero+=int(v==0)
        if (t+60)%86400==0:
            self.daily.append((t+60,self.day_start,self.eq,self.cash,self.daydd,self.prev_daily_market,self.market1))
            self.day_start=self.eq;self.prev_daily_market=self.market1;self.daydd=0.
    def close(self,b,e):
        t,op,h,l,c,v=b
        self.bars+=1
        if self.pending and t+300>=self.pending[0]+300:
            self.cnt['expired']+=1;self.pending=None
        if not v:self.cnt['zero5']+=1;return
        if e['opened']:
            self.cnt['opened']+=1
            if e['blocked']:self.cnt['blocked_'+e['blocked']]+=1
        if e['end']:self.cnt['end']+=1
        if self.s:
            if self.s==e['end']:self.exit='C_END'
            elif self.opt['close_red'] and self.s*(c-e['red'])<0:self.exit='RED'
            if self.opt['stop_mode']=='ema':
                new=rounded(e['prior_red']*(1-self.s*self.opt['offset']),self.s)
                self.sl=self.s*max(self.s*self.sl,self.s*new)
        s=e['enter']
        if s:
            assert not self.s or self.exit
            n=math.floor(max(0,self.eq)*self.opt['exposure']*1000/c)
            sl=(rounded(e['prior_red']*(1-s*self.opt['offset']),s) if self.opt['stop_mode']=='ema' else None)
            self.pending=(t+300,s,n,sl,e['reason'],e['signal_ms'],c)
            self.cnt['submitted']+=1
        if s or e['opened'] or e['end'] or self.exit or e['blocked']=='red_cancel':
            self.events.append((t+300,c,e['opened'],e['end'],e['side'],s,e['reason'],e['blocked'],self.exit,self.pending[2] if s else 0,self.sl,e['red'],e['fast'],e['slow']))
