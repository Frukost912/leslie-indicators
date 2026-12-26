"""Offline ETH5LAB 1.1 parameter validation. Rates and contract limits are model assumptions."""
from datetime import datetime, timezone
import math

def epoch(date):return int(datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp())
PERIODS={'近段':('2024-09-01','2025-01-01'),'长段':('2019-12-01','2020-01-01')}
UNTIL='2026-12-19'
from decimal import Decimal
CASES={
    'A': '主图直接开仓',
    'B': '主图加三线顺势',
    'C': '三线加MACD只看当根',
    'D': '主方案·顺势与MACD，允许等确认',
}
FIELDS=set('period mode initial leverage margin fee limitFee slip targets weights breakeven stopMode stop redExit'.split())

def numeric(x, name, maximum, positive=True):
    if (type(x) not in (int,float) or not 0 <= x <= maximum
            or (positive and x == 0)):
        raise ValueError(f"{name} 必须在 {'(0' if positive else '[0'}, {maximum}] 范围内")
    return float(x)

def config(payload):
    if not isinstance(payload,dict) or set(payload)!=FIELDS:
        raise ValueError('模拟参数缺失或含额外字段')
    if payload['period'] not in ('near','long'):raise ValueError('请选择近段或长段')
    window='近段' if payload['period']=='near' else '长段'
    warm,start=PERIODS[window]
    key=payload['mode']
    if key not in tuple(CASES):raise ValueError('模式应为 A、B、C、D')
    initial=numeric(payload['initial'],'初始资金',1_000_000_000)
    if initial<1:raise ValueError('初始资金至少 1 USDT')
    leverage=numeric(payload['leverage'],'杠杆',50)
    if leverage<1:raise ValueError('杠杆至少 1 倍')
    margin=numeric(payload['margin'],'保证金比例',100)
    fee,limit_fee,slip=[numeric(payload[k],k,5,False)/100 for k in ('fee','limitFee','slip')]
    targets,weights=payload['targets'],payload['weights']
    if not (isinstance(targets,list) and isinstance(weights,list)
            and 1<=len(targets)==len(weights)<=5):
        raise ValueError('止盈目标和权重须一一对应，共 1 至 5 档')
    for t in targets:numeric(t,'目标涨跌幅',99)
    for w in weights:numeric(w,'权重',100)
    if any(a>=b for a,b in zip(targets,targets[1:])):
        raise ValueError('止盈目标须严格递增')
    if not math.isclose(math.fsum(weights),100,abs_tol=1e-8,rel_tol=0):
        raise ValueError('各档止盈权重之和应为 100%')
    be=payload['breakeven']
    if type(be) is not int or not 0<=be<=len(targets):
        raise ValueError('保本请选择有效的止盈档位，0 表示关闭')
    stop_mode=payload['stopMode']
    if stop_mode not in ('ema','fixed'):raise ValueError('止损模式应为 ema 或 fixed')
    offset=numeric(payload['stop'],'止损',99)/100
    red=payload['redExit']
    if type(red) is not bool:raise ValueError('红线退出须为布尔值')
    return dict(case=key,label=CASES[key],warm=epoch(warm),start=epoch(start),end=epoch(UNTIL),mode=key,
       initial=initial,exposure=margin*leverage/100,margin_percent=margin,leverage=leverage,
       fee=fee,limit_fee=limit_fee,slip=slip,close_red=red,delay=0,alt=False,fund_after=False,
       targets=[float(Decimal(str(t))*100) for t in targets],weights=weights,
       breakeven=be,stop_mode=stop_mode,offset=offset,
       step=.001,tick=.01,min_value=20.,max_qty=2000.,
       tiers=[[50000,.004],[600000,.005],[3000000,.0065],[12000000,.01],[50000000,.02],[65000000,.025]],
       execution='5m close signal. Next minute open with adverse slippage. Targets in bp from fill, require 1 tick through. Fees and offset in fractions. Funding at settlement for prior position, previous mark if missing.',
       revision='ETH5LAB 1.1 基于 Leslie 1.0R。开仓最低名义 20 USDT，仅减仓豁免。逐仓强平按标记价分钟极值检查，损失按剩余初始保证金估算。合约限制与维持保证金为代理，非逐日历史档位。',
       path_protocol='Fixed before scoring. Mark risk precedes ordinary intraminute exit. Optional user-supplied tick paths can resolve price order when there is no mark risk or funding conflict. Otherwise active stop first on two touches; allow TP then BE stop in same minute. No selecting order by subsequent PnL. Pending market close precedes ordinary TP if at same open.',
       tier_ref='https://www.binance.com/en/support/announcement/detail/aa735cd2d8bd4e7bb092179cf086e486',
       market='Binance USD-M ETHUSDT perpetual',interval='5m',timestamps='UTC; open seconds, instructions at close, [start,end); funding ms',sample=window)
