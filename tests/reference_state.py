"""沿用大规模验证封版的默认 C 收盘核。只保留冻结函数和必要的标准库导入。"""
from decimal import Decimal as Dec, ROUND_HALF_UP
from collections import deque
from math import floor,fsum
from dataclasses import dataclass
def fmt(x,n=2):
    if x is None:return 'N/A'
    return str(Dec(str(x)).quantize(Dec(1).scaleb(-n),rounding=ROUND_HALF_UP))
def target(e,d,bps):
    return fmt(Dec(fmt(e))*(10000+d*bps)/10000) if d else 'N/A'
def flag(v):return '勾' if v else '叉'
def side(v):return {-1:'空',0:'无',1:'多'}[v]
def num(v):return {'空':-1,'无':0,'多':1}[v]
def gate(v,m):return floor(abs(v)*1e12+.5)>floor(m*1e12+.5)+10000
def stp(d,r,lp=.3,sp=.3):
    return r*(1-d*(lp if d==1 else sp)/100) if d and r is not None else None
class Inputs:
    def __init__(self):
        self.r=self.y=self.prev=self.r1=None
        self.last=deque(maxlen=89)
    def feed(self,c):
        py,pr,r2=self.y,self.r,self.r1
        self.y=c if py is None else py+(c-py)*2/170
        self.r=c if pr is None else pr+(c-pr)*2/234
        self.last.append(c)
        cci=None
        if len(self.last)==89:
            mu=fsum(self.last)/89
            md=fsum(abs(x-mu) for x in self.last)/89
            if md:cci=(c-mu)/(.015*md)
        values=(c,py,self.y,pr,self.r,r2,cci,self.prev)
        self.r1=pr;self.prev=c
        return values
@dataclass
class State:
    d:int=0
    ref:float=None
    marked:bool=False
    due:bool=False
def step(old,v,k=(.001,.17,.006,5.),so=True,go=True,lp=.3,sp=.3):
    c,py,y,pr,r,r2,ci,prev=v
    glue,buf,slope,cap=k
    g=(c-r)*100/r
    z=(y-r)*100/r
    s=(y-py)/py*100 if py else 0
    sign=1 if g>0 else -1
    yr=int(y>r)-int(y<r)
    base=yr if yr*(c-r)>0 and ci is not None and yr*ci>-100 else 0
    outside=c<min(y,r) or c>max(y,r)
    sg=not so or gate(s,slope)
    gg=not go or gate(z,glue)
    passed=py and ci is not None and abs(g)<=cap and sg and gg and (not so or sign*s>=0) and (not go or sign*z>=0) and base==sign and outside
    sig=sign if passed else 0
    crossed=bool(old.d and old.d*g<=-buf)
    # 0.3.3 上表取更新前快照。兼容保留的旧列是假定同一方向下立即显示，不用于代替旧版独立运算。
    d=sig if not old.d or crossed else old.d
    ref=(old.ref if old.d else c) if d else None
    stay=bool(d and d==old.d and old.ref is not None)
    mark=bool((d and old.marked) or (stay and old.due))
    due=stay and pr is not None and d*(c-stp(d,pr,lp,sp))<=0
    newer=State(d,ref,mark,due)
    if d==old.d:evt='持有' if d else '空白'
    else:evt='清空' if not d else '反手' if old.d else '新开'
    row={'收':fmt(c),'前收':fmt(prev),'原始距红%':g,'缓冲%':fmt(abs(g)),'乖离%':fmt(abs(g)),'缓冲箭头':'↘' if g<=-buf else '↗',
         '粘合%':fmt(abs(z)),'斜率%':fmt(abs(s),3),'斜粘基震':'/'.join([flag(sg),flag(gg),side(base) if base else '叉',flag(outside)]),
         '条件':side(sig),'下表':side(d),'事件':evt,'新开':side(d if d!=old.d else 0),'清空':int(evt=='清空'),
         '上表':side(old.d),'进场':fmt(old.ref),'上表报价':fmt(prev),'标签':fmt(stp(old.d,r2,lp,sp)),
         '止损':'已触发' if mark else '未触发','首次标记':int(mark and not old.marked),'复位':int(old.marked and not d),
         '下图参考':fmt(ref),'本收判别线':fmt(stp(d,pr,lp,sp),8) if stay else '',
         '旧上表':side(d),'旧进场':fmt(ref),'旧上表报价':fmt(c),'旧标签':fmt(stp(d,pr)),
         '旧越界':int(crossed),'旧止损':'已触发' if crossed else '未触发',
         '前收前红%':fmt(abs((prev-pr)*100/pr)) if pr else '', '本收前红%':fmt(abs((c-pr)*100/pr)) if pr else '',
         '本收分母%':fmt(abs((c-r)*100/c)), '前红':pr,'当红':r,'前黄':py,'当黄':y,'CCI89':ci}
    for i,b in enumerate((50,100,160,230,550),1):row[f'目标{i}']=target(old.ref,old.d,b)
    return newer,row
