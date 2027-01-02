"""Static Pine interface checks and an analytic MACD reference case."""
import re
import unittest
from pathlib import Path

from example import step_example


class Indicators(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = (Path(__file__).parent / "pine" / "tideturn-trend-v4.4.zh-CN.pine").read_text(
            encoding="utf-8"
        )

    def test_overlay_surface(self):
        self.assertTrue(self.src.startswith("//@version=6"))
        self.assertIn('indicator("TideTurn Trend Following V4.4"', self.src)
        self.assertEqual(self.src.count("display=display.data_window"), 37)
        self.assertNotRegex(self.src, r"\bstrategy\s*[(.]")
        self.assertIn('plot(cc, "最近新开确认时间 · 毫秒"', self.src)
        self.assertIn("confirmedAt := time_close", self.src)

    def test_alert_gates(self):
        expected = {"openedLong", "openedShort", "toLong", "toShort", "clearLong",
                    "clearShort", "cutLong", "cutShort", "cFirstMark", "modeFirst"}
        alerts = re.findall(r"^alertcondition\((\w+),", self.src, re.M)
        self.assertEqual(len(alerts), len(expected))
        self.assertEqual(set(alerts), expected)
        self.assertIn("bool commit = barstate.isconfirmed and traded", self.src)
        self.assertIn("bool traded = volume > 0", self.src)
        for name in alerts:
            self.assertRegex(self.src, rf"(?m)^bool {name} = (?:modeOn and )?commit and ")

    def test_prior_timeframe_inputs(self):
        # Check the two display/filter helpers that use lookahead_on.
        prior15 = self.src.split("confirmed15() =>")[1].split("bool eligible15")[0]
        band = self.src.split("priorBand() =>")[1].split("var boxes")[0]
        for period in (144, 169, 233):
            self.assertIn(f"ta.ema(src15, {period})[1]", prior15)
            self.assertIn(f"ta.ema(src, {period})[1]", band)
        calls = [line for line in self.src.splitlines() if "lookahead_on" in line]
        self.assertEqual(len(calls), 2)
        for call in calls:
            self.assertRegex(call, r"(confirmed15|priorBand)\(\)")

    def test_unit_price_step(self):
        point, = step_example()
        fast = 2/35 - 2/56
        slow = fast * 2/22
        self.assertAlmostEqual(point.fast, fast, places=10)
        self.assertAlmostEqual(point.slow, slow, places=10)
        self.assertAlmostEqual(point.hist, fast - slow, places=10)
        self.assertEqual(point.confirmed_ms, 1704103260000)
        self.assertEqual(point.events, ("零上金叉", "快线上穿零轴"))
