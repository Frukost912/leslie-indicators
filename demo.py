"""Print confirmed indicators from synthetic bars, without running a portfolio."""
from datetime import datetime, timezone
from math import sin

from macd import Bar, CloseMACD, PERP
from leslie_lab.signals import Signals


def main():
    trend = Signals("D")
    macd = CloseMACD(PERP, 5)
    prior = 2000.0
    start = 1704067200
    seen = 0
    print("Synthetic 5m bars | UTC confirmation | side | MACD fast / slow")
    for i in range(6000):
        op = start + i * 300
        price = round(2000 + 34 * sin(i / 23) + 60 * sin(i / 177), 2)
        bar = Bar(PERP, 5, op, price, 1.0, True)
        point = macd.update(bar, asof_ms=bar.end_ms)
        result = trend.step(op, prior, max(prior, price), min(prior, price),
                            price, 1.0, i >= 5000)
        prior = price
        if i >= 5000 and result["opened"]:
            assert point is not None and point.confirmed_ms == (op + 300) * 1000
            assert (point.fast, point.slow) == (result["fast"], result["slow"])
            side = "long" if result["opened"] == 1 else "short"
            when = datetime.fromtimestamp(op + 300, timezone.utc)
            print(f"{when:%Y-%m-%d %H:%M} UTC | {side:5} | {point.fast:+.5f} / {point.slow:+.5f}")
            seen += 1
            if seen == 3:
                return
    raise RuntimeError("The synthetic sample did not produce the expected events")


if __name__ == "__main__":
    main()
