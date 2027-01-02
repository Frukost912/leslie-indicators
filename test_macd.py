"""Synthetic tests only. No market history and no trading."""
import unittest
from dataclasses import replace
from pathlib import Path
import math
import re
from macd import SPOT, PERP, CloseMACD, Bar, EVENTS, WARMUP, _classify

S = 1704067200
def bar(i, price=1800, **kwargs):
    return replace(Bar(SPOT,1,S+i*60,price,1.0,True,10), **kwargs)

def push(obj,b):
    return obj.update(b,asof_ms=b.end_ms)

def ready(policy="skip"):
    obj=CloseMACD(SPOT,1,zero_volume=policy)
    for i in range(WARMUP):
        if push(obj,bar(i)) is not None:
            raise AssertionError("warm-up leak")
    return obj


class Tests(unittest.TestCase):
    def test_release_and_no_revision(self):
        obj=ready()
        b=bar(600,1801)
        before=vars(obj).copy()
        self.assertIsNone(obj.update(b,asof_ms=b.end_ms-1))
        self.assertIsNone(obj.update(replace(b,closed=False,close=1200),asof_ms=b.end_ms+1))
        self.assertEqual(before,vars(obj))
        p=push(obj,b)
        self.assertEqual(p.confirmed_ms,b.end_ms)
        self.assertEqual(p.events,("零上金叉","快线上穿零轴"))
        self.assertEqual(len(p.fields()),11)
        self.assertEqual(set(p.fields()),set(re.findall(r'"(收盘_[^"]+)"', (Path(__file__).parent/"pine"/"tideturn-macd-v2.3.zh-CN.pine").read_text())))
        self.assertNotIn("marker_open_utc",p.row())
        self.assertEqual(p.fields()["收盘_确认UTC毫秒"], b.end_ms)
        self.assertEqual(p.row()["收盘UTC"],p.row()["收盘确认UTC"])

    def test_prefix_independence(self):
        a,b=ready(),ready()
        def common(obj):
            return [push(obj,bar(i,1800+math.sin(i/23.0)*80)) for i in range(600,1450)]
        p,q=common(a),common(b)
        snapshot=[x.row() for x in p]
        for j in range(1450,1550):
            push(a,bar(j,3100))
            push(b,bar(j,950))
        self.assertEqual(snapshot,[x.row() for x in q])
        self.assertEqual(snapshot,[x.row() for x in p])
        self.assertNotEqual(a._fast,b._fast)

    def test_zero_volume(self):
        a,b,c,d=ready(),ready(),ready("chart"),ready("error")
        z=bar(600,1920,volume=0,trades=0)
        self.assertIsNone(push(a,z))
        self.assertEqual((a.count,a.skipped),(600,1))
        x,y=push(a,bar(601,1801)),push(b,bar(600,1801))
        self.assertEqual((x.fast,x.slow,x.hist,x.events),(y.fast,y.slow,y.hist,y.events))
        self.assertEqual(x.confirmed_ms-y.confirmed_ms,60000)
        self.assertNotEqual(push(c,z).fast,0.0)
        with self.assertRaises(ValueError):
            push(d,z)
        self.assertEqual(d.count,600)

    def test_low_precision_and_equal(self):
        p=push(ready(),bar(600,1800.01))
        self.assertEqual((round(p.fast,2),round(p.slow,2),round(p.hist,2)),(0,0,0))
        self.assertEqual(p.events,("零上金叉","快线上穿零轴"))
        self.assertEqual(_classify(0,0,0,0,0),(False,(False,)*6))
        self.assertFalse(_classify(-1,-1,1,0,1)[0])
        self.assertEqual(_classify(0,0,-1,0,-1)[1],(False,False,True,False,False,True))
        self.assertFalse(any(_classify(0,0,1e-12,0,1e-12)[1]))

    def test_six_types(self):
        samples=[(-3,-1,-1,-2,1),(1,-1,3,2,1),(3,1,1,2,-1),(-1,1,-3,-2,-1),
                 (-1,1,1,-1,2),(1,-1,-1,1,-2)]
        for idx,case in enumerate(samples):
            self.assertEqual([i for i,f in enumerate(_classify(*case)[1]) if f],[idx])

    def test_integrity(self):
        obj=ready()
        for bad in (bar(601),bar(599),bar(600,symbol=PERP),bar(600,minutes=5),
                    bar(600,volume=-1),bar(600,trades=0),bar(600,float("nan")),bar(600,0)):
            with self.assertRaises(ValueError):
                push(obj,bad)
        with self.assertRaises(TypeError):
            push(obj,bar(600,closed="false"))
        p=push(obj,bar(600))
        with self.assertRaises(ValueError):
            push(obj,bar(600))
        self.assertEqual(p.events,())

    def test_formats(self):
        def read(x):
            return Bar.from_row(x,symbol=SPOT,minutes=1,closed=True)
        for r in (dict(t=S,c=1800,v=1,n=10),dict(time=S,close=1800,Volume=1,count=10),
                  dict(收盘UTC="2024-01-01 00:01",收=1800,量=1,交易笔数=10),
                  dict(K线开始UTC="2024-01-01T00:00:00Z",收盘确认UTC="2024-01-01T00:01:00Z",收=1800,量=1,交易笔数=10),
                  dict(open_time=S*1000,close_time=(S+60)*1000-1,close=1800,volume=1,count=10),
                  dict(open_time=S*10**6,close_time=(S+60)*10**6-1,close=1800,volume=1,count=10)):
            self.assertEqual(read(r),bar(0))
        for bad in (dict(time=S,t=S+60),dict(收盘UTC="2024-01-01 00:00",time=S),
                    dict(time=S,close_time=(S+60)*1000),dict(symbol=PERP,time=S)):
            with self.assertRaises(ValueError):
                read(dict(bad,close=1800,volume=1))

    def test_visual_isolation(self):
        src=(Path(__file__).parent/"pine"/"tideturn-macd-v2.3.zh-CN.pine").read_text()
        body,visual=src.split("// 下方仅用于目视比对")
        self.assertNotRegex(src,r'request\.|lookahead|strategy\(|alert\(|\[\s*-')
        self.assertFalse("offset=" in body)
        self.assertEqual(visual.count("offset=shift"),6)
        self.assertEqual(body.count("plot(ready ?"),11)
        self.assertEqual(body.count("display=display.data_window"),11)
        self.assertIn("ready = closed and bar_index >= 600", body)
        self.assertIn("closed = barstate.isconfirmed", body)
        self.assertEqual(body.count("showLive"),2)
        self.assertEqual(body.count("showBar"),5)
        for idx,k in enumerate(EVENTS,1):
            self.assertIn('plotshape(e'+str(idx),visual)
            self.assertIn("仅图示_"+k,visual)


if __name__=="__main__":
    unittest.main(verbosity=2)
