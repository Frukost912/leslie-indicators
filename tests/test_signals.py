"""Synthetic, no I/O beyond importing the pinned indicator implementations."""
import copy
import math
import unittest
from leslie_lab.signals import Signals, _Higher, _reclaim
from tests.reference_mirror import Mirror
from macd import Bar, CloseMACD, PERP


def bar(i):
    p = round(2000 + 36 * math.sin(i / 21) + 29 * math.sin(i / 9)
              + 40 * math.sin(i / 200) + 100 * math.sin(i / 1010), 2)
    return i * 300, p, p + 300, p - 300, p, 1


class SignalTests(unittest.TestCase):
    def test_exact_indicator_values(self):
        state, mirror, osc = Signals(), Mirror(), CloseMACD(PERP, 5)
        seen = set()
        previous_red = None
        for i in range(8400):
            t, o, h, l, c, _ = bar(i)
            v = int(i % 181 != 0)
            out = state.step(t, o, h, l, c, v, i >= 7500)
            row = mirror.step((t + 300, o, h, l, c, v, v))
            direction, old = row[0], row[7]
            self.assertEqual((out['side'], out['opened'], out['end']),
                             (direction, direction if old != direction else 0,
                              old if old != direction else 0))
            self.assertEqual((out['red'], out['prior_red']), (row[-1], previous_red))
            previous_red = row[-1]
            if old != direction:
                seen.add((old, direction))
            point = osc.update(Bar(PERP, 5, t, c, v, True), asof_ms=(t + 300) * 1000)
            if point is None:
                self.assertIsNone(out['flags'])
            else:
                self.assertEqual((out['fast'], out['slow'], out['hist'],
                                  out['stronger'], out['flags']),
                                 (point.fast, point.slow, point.hist,
                                  point.stronger, point.flags))
        self.assertTrue({(1, 0), (0, 1), (-1, 0), (0, -1)} <= seen)

    def test_abc_and_delayed_entry(self):
        feeds = [Signals(k) for k in 'ABCD']
        used, cancelled, reasons = set(), set(), set()
        for i in range(11500):
            a, b, c, d = [z.step(*bar(i), i >= 7500) for z in feeds]
            if i < 7500:
                self.assertFalse(any(x['enter'] or x['signal_ms'] for x in (a, b, c, d)))
                continue
            self.assertEqual(a['enter'], a['opened'])
            self.assertEqual(b['enter'], a['enter'] if a['enter'] == a['trend'] else 0)
            self.assertEqual(c['enter'], b['enter'] if b['enter'] == b['macd'] else 0)
            if d['opened']:
                self.assertEqual(c['enter'], d['enter'])
            if d['blocked'] == 'red_cancel':
                cancelled.add(d['signal_ms'])
            if d['enter']:
                self.assertNotIn(d['signal_ms'], used | cancelled)
                self.assertEqual(d['enter'], d['candidate'])
                self.assertEqual(d['enter'], d['trend'])
                self.assertEqual(d['enter'], d['macd'])
                self.assertEqual(d['reason'] == 'direct', bool(d['opened']))
                if d['reason'] == 'triangle':
                    self.assertTrue(d['flags'][1 if d['enter'] > 0 else 3])
                reasons.add(d['reason'])
                used.add(d['signal_ms'])
        self.assertTrue(cancelled)
        self.assertEqual(reasons, {'direct', 'triangle', 'pullback'})

    def test_warmup_direction_is_not_a_new_signal(self):
        m = Signals('D')
        for i in range(7750):
            x = m.step(*bar(i), False)
            if i > 7500 and x['opened']:
                break
        self.assertTrue(x['opened'])
        for j in range(i + 1, i + 30):
            x = m.step(*bar(j), True)
            if x['opened']:
                break
            self.assertIsNone(x['signal_ms'])
            self.assertFalse(x['enter'])

    def test_htf_close_does_not_create_retroactive_touch(self):
        # This synthetic short signal coincides with three HTF bucket closes.
        state = Signals('E')
        for i in range(8015):
            state.step(*bar(i), i >= 7500)
        self.assertEqual((bar(8015)[0] + 300) % 3600, 0)
        for zone in state.higher:
            zone.w, zone.y, zone.r = 2090, 2100, 2110
            zone.band = None
        previous = copy.deepcopy(state)
        previous.higher[0].band = (-1, 2090, 2100)
        previous.higher[1].band = (-1, 2095, 2105)
        self.assertEqual(previous.step(*bar(8015), True)['enter'], -1)
        x = state.step(*bar(8015), True)
        self.assertEqual((x['enter'], x['blocked']), (0, 'overlap'))
        _, _, h, l, c, _ = bar(8015)
        self.assertTrue(_reclaim([z.band for z in state.higher], -1, h, l, c))

    def test_intersection_and_zero_volume(self):
        b = [(1, 99, 101), (1, 100, 103), (-1, 99, 101)]
        self.assertTrue(_reclaim(b, 1, 105, 101, 102))
        self.assertFalse(_reclaim(b, 1, 105, 102, 103))
        self.assertFalse(_reclaim(b, 1, 105, 99, 101))
        self.assertFalse(_reclaim(b, -1, 105, 99, 99))
        z = _Higher(15)
        for i in (1, 2):
            z.push(300 * i, 450, 1)
        self.assertEqual(z.count, 0)  # partial initial bucket
        z.push(900, 400, 1)
        z.push(1200, 401, 1)
        z.push(1500, 999, 0)
        self.assertEqual((z.count, z.w, z.y, z.r), (1, 401, 401, 401))

    def test_reversal_and_no_repeat_after_submission(self):
        state = Signals('A')
        for i in range(5000):
            state.step(i * 300, 2000, 2000, 2000, 2000, 1, False)
        state.side = -1
        x = state.step(5000 * 300, 2030, 2030, 2030, 2030, 1, True)
        self.assertEqual((x['end'], x['opened'], x['enter']), (-1, 1, 1))
        y = state.step(5001 * 300, 2030, 2030, 2030, 2030, 1, True)
        self.assertEqual((y['side'], y['enter']), (1, 0))

    def test_truncate_and_replace(self):
        def replay(rows):
            engine = Signals('D')
            return [engine.step(*row, i >= 5000) for i, row in enumerate(rows)]
        rows = [bar(i) for i in range(5700)]
        baseline = replay(rows)
        cut = next(i + 1 for i, x in enumerate(baseline) if x['enter'])
        prefix = replay(rows[:cut])
        changed = rows[:cut] + [(t, 1500, 1500, 1500, 1500, 1)
                                for t, *_ in rows[cut:]]
        self.assertEqual(prefix, baseline[:cut])
        self.assertEqual(prefix, replay(changed)[:cut])
        # Deliberately shift the next order into the previous decision.
        bad = baseline.copy()
        bad[cut - 2] = dict(bad[cut - 2], enter=baseline[cut - 1]['enter'])
        self.assertNotEqual(prefix, bad[:cut])

    def test_reject_gap_and_duplicate(self):
        m = Signals()
        m.step(*bar(1), True)
        for bad in (1, 3):
            with self.assertRaises(ValueError):
                m.step(*bar(bad), True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
