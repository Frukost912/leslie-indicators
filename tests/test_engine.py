"""Synthetic only. No market history is loaded, no results are registered."""
import math
import unittest

from leslie_lab.settings import config
from leslie_lab.engine import Book, ladder
from leslie_lab.signals import Signals


BASE=dict(period='near',mode='D',initial=1000,leverage=10,margin=20,
          fee=0,limitFee=0,slip=0,targets=[.5,1,1.5,3,5],weights=[20,30,40,5,5],
          breakeven=3,stopMode='fixed',stop=1,redExit=True)


def event(side,prior):
    return dict(red=prior,prior_red=prior,opened=side,enter=side,end=0,blocked='',
                side=side,reason='direct',signal_ms=300000,fast=1,slow=1)


def entry(side=1,price=100,**kwargs):
    book=Book(config({**BASE,**kwargs}))
    book.close((0,100,100,100,100,1),event(side,100-side))
    assert not book.id and book.pending
    book.minute((300,price,price,price,price,1,price,price,price,price),None)
    return book


class Lab(unittest.TestCase):
    def test_fixed_uses_actual_fill_long_short(self):
        for side in (-1,1):
            b=entry(side,110)
            self.assertEqual((b.p,b.sl,b.n),(110,110-side*1.1,20000))
            b.close((300,110,110,110,110,1),event(0,110))
            self.assertEqual(b.sl,110-side*1.1)
            self.assertEqual(b.logs[0][0],300000)
    def test_ema_only_tightens(self):
        b=entry(stopMode='ema')
        self.assertEqual(b.sl,98.01)
        b.close((300,100,100,100,100,1),event(0,100))
        self.assertEqual(b.sl,99)
        b.close((600,100,100,100,100,1),event(0,98))
        self.assertEqual(b.sl,99)
    def test_leverage_and_risk(self):
        for side in (-1,1):
            a=entry(side,leverage=1,stop=10)
            b=entry(side,leverage=50,stop=10)
            self.assertEqual(b.n,50*a.n)
            self.assertFalse(a.risk(100-side*2))
            self.assertTrue(b.risk(100-side*2))
            b.path(102,98,100,102,98)
            self.assertEqual(b.cnt['LIQ_proxy'],1)
            self.assertAlmostEqual(b.cash,800)
    def test_reject_instead_of_overspend(self):
        for change in (dict(margin=100,fee=.05),dict(initial=1),dict(initial=10**8)):
            b=entry(**change)
            self.assertEqual((b.id,b.cnt['size_reject']),(0,1))
        self.assertEqual(entry(price=96,stopMode='ema').cnt['jump_reject'],1)
    def test_breakeven_and_exact_touch(self):
        for side in (-1,1):
            for k in (0,1,2,3):
                b=entry(side,breakeven=k)
                b.targets(100+side*.5)
                self.assertEqual(b.n,20000)
                b.targets(100+side*1.01)
                self.assertEqual(b.n,10000)
                self.assertEqual(b.sl,100 if k in (1,2) else 100-side)
    def test_ambiguous_path(self):
        b=entry(breakeven=1)
        b.path(101,98.9,100,101,98.9)
        self.assertEqual([x[2] for x in b.logs],['ENTRY','STOP'])
        b=entry(breakeven=1)
        b.path(100.6,99.9,100,100.6,99.9)
        self.assertEqual([x[2] for x in b.logs],['ENTRY','TP1','STOP'])
        self.assertEqual(b.issues[-1][2],'TP1_BE')
    def test_arbitrary_weights_and_one_target(self):
        b=entry(weights=[33.3,33.3,33.4],targets=[1,2,3])
        self.assertEqual([q for p,q,k in b.grid],[6660,6660,6680])
        b=entry(weights=[100],targets=[2],breakeven=0,limitFee=.1)
        b.targets(102.01)
        self.assertEqual((b.s,b.trades[0]['fee']),(0,2.04))
    def test_reject_input(self):
        for change in (dict(leverage=51),dict(fee=float('nan')),dict(weights=[20]*4),
                       dict(targets=[1]*5),dict(mode='E'),dict(breakeven=6),dict(extra=1),
                       dict(slip=True),dict(initial=0),dict(stopMode=[])):
            with self.assertRaises(ValueError):config({**BASE,**change})
    def test_future_replacement(self):
        # Record all locked values through the cut; change or truncate only the future.
        def feed(future):
            s=Signals('A')
            b=Book(config({**BASE,'mode':'A'}))
            events=[]
            for i in range(5400+len(future)):
                t=i*300
                price=100+math.sin(i/50)*3 if i<5400 else future[i-5400]
                for n in range(5):
                    b.minute((t+60*n,price,price,price,price,1,price,price,price,price),None)
                bar=(t,price,price,price,price,1)
                e=s.step(*bar,True)
                b.close(bar,e)
                if i<5400:events.append((e,b.pending,b.sl,b.n,b.cash))
            return events,[l for l in b.logs if l[0]<5400*300000]
        prefix=feed([])
        self.assertTrue(prefix[1])
        self.assertEqual(prefix,feed([140,150]))
        self.assertEqual(prefix,feed([60,55]))


if __name__=='__main__':unittest.main()
