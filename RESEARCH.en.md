# Python guide · From a closed bar to a simulated instruction

[Overview](README.md) · [Chart guide](INDICATORS.md) · [中文研究说明](RESEARCH.md)

Start with [example.py](example.py) for one MACD event or [demo.py](demo.py) for a five-minute sequence. Both run offline with Python 3.9+ and the standard library. The snippets below run independently from the repository root.

```sh
python3 -B example.py
python3 -B demo.py
python3 -B -m unittest discover -v
```

## Check a MACD event

[CloseMACD](macd.py) processes one symbol and one interval per instance. The caller supplies both a closed-bar flag and the observation time. The example deliberately asks one millisecond early. That call returns `None` and leaves the bar available for the next update.

```python
from macd import Bar, CloseMACD, SPOT, utc

stream = CloseMACD(SPOT, minutes=1)
start = 1704067200
for i in range(600):
    b = Bar(SPOT, 1, start + 60*i, 1800.0, 1.0, True)
    warmup = stream.update(b, asof_ms=b.end_ms)
    assert warmup is None

b = Bar(SPOT, 1, start + 600*60, 1801.0, 1.0, True)
early = stream.update(b, asof_ms=b.end_ms - 1)
assert early is None
point = stream.update(b, asof_ms=b.end_ms)
assert point.confirmed_ms == 1704103260000
assert point.events == ("零上金叉", "快线上穿零轴")
print(utc(point.confirmed_ms // 1000), point.events)
```

- `Bar.open_s` is the UTC opening **second**. `end_ms`, `asof_ms` and `confirmed_ms` use **milliseconds**. A five-minute bar opened at 10:00 has a 10:05 boundary. Pass the observation time when the record was actually available.
- Supply `SPOT` or `PERP`, a positive whole number of minutes dividing 1,440, aligned nonnegative opening seconds, positive finite prices, nonnegative finite volume and a boolean `closed` flag. Keep the next eligible timestamp continuous. Gaps, duplicates and out-of-order closed bars raise errors.
- The default `zero_volume="skip"` advances the clock without updating the EMA or counting the row toward the 600-bar warm-up. Use `"chart"` to include bars retained by the chart, or `"error"` to investigate them. Keep zero-volume rows in the input sequence.
- `point.fields()` returns the eleven close fields using the Chinese Pine labels for compatibility. In the English pane these appear in the same order with the prefix `Close_`. The Python event names remain in Chinese. `point.events` lists the active names in `EVENTS` order. `point.row()` adds identifying fields. For example, `Bar.from_row` can read time, close and volume columns. Align symbols, history, bar boundaries and volume handling before comparing exports.

## Trace the three closes

![Synthetic close and MACD series with three highlighted events](docs/five-minute-example.svg)

This snippet uses the price formula from [demo.py](demo.py) and the [five-minute signal implementation](leslie_lab/signals.py). The time axis is synthetic. Each call represents a bar already closed at `t + 300`. This interface relies on the caller to withhold incomplete bars.

```python
from math import sin
from leslie_lab.signals import Signals
from macd import EVENTS, utc

signal = Signals("D")
previous = 2000.0
for i in range(5274):
    t = 1704067200 + 300*i
    c = round(2000 + 34*sin(i/23) + 60*sin(i/177), 2)
    row = signal.step(t, previous, max(previous, c), min(previous, c),
                      c, 1.0, i >= 5000)
    previous = c
    when = utc(t + 300)
    if when in ("2024-01-19 05:25:00", "2024-01-19 07:00:00", "2024-01-19 07:15:00"):
        events = [name for name, flag in zip(EVENTS, row["flags"]) if flag]
        print(when, row["opened"], row["side"], row["enter"],
              row["blocked"] or "-", ", ".join(events) or "-")
```

The output columns are UTC close time, `opened`, `side`, `enter`, `blocked` and MACD events. A dash means no reason or event in that column.

```text
2024-01-19 05:25:00 0 0 0 - 零上死叉
2024-01-19 07:00:00 -1 -1 0 macd -
2024-01-19 07:15:00 0 -1 0 macd 快线下穿零轴
```

| Close | Reading |
| --- | --- |
| A · 05:25 | Fast 5.5685 is just below slow 5.5907. Both are positive. The histogram turns negative while the direction stays flat. |
| B · 07:00 | A short direction begins. Fast 0.8664 and slow 3.1419 are still positive. Mode D reports `blocked="macd"`. This is the first event printed by the demo. |
| C · 07:15 | Fast is −0.1027 and slow is 2.4107. The fast line crossed zero, but short alignment still requires the slow line below zero. The original short persists without a second opening. |

## How the filters work

Feed consecutive five-minute bars as `step(t, open, high, low, close, volume, allow)`. Use UTC opening seconds, exactly 300 seconds apart. Pass `allow=False` during warm-up. A zero-volume placeholder keeps the clock aligned without advancing the main indicator count. State changes can appear while warming up. A direction already active at the end of warm-up does not become a fresh opening.

| Mode | Rule after at least 5,000 earlier positive-volume bars |
| --- | --- |
| A | Check a fresh direction on the opening bar. |
| B | Also require the close and EMA 144, 169, 233 to be ordered in that direction, with all three averages moving the same way. |
| C | Also require MACD alignment at that close. Long requires fast > slow > 0 and both rising. Short requires fast < slow < 0 and both falling. |
| D | Allow a later qualifying close. The candidate, trend and MACD must still agree. After the opening, require a matching triangle or a valid pullback, as defined below. |
| E | Experimental signal filter. Also require a touch and reclaim of an existing overlap between two matching higher-timeframe bands. Each of 15, 30 and 60 minutes needs 600 eligible completed bars. The simulator configuration accepts A–D only. |

A matching triangle is a bullish crossover at or above zero for a long, or a bearish crossover below zero for a short. A pullback requires a previous close beyond white in the signal direction. The current bar must overlap the previous white/yellow band and close beyond the current white line in that same direction.

For D and E, a close on the wrong side of red cancels the waiting opportunity. An ended direction clears the wait. A direct reversal can start a new one. A submitted signal cannot retry merely because a simulated order was rejected or expired.

| Field | Meaning |
| --- | --- |
| `opened`, `end`, `side` | New direction, direction that ended and retained state. Values are 1, −1 or 0. |
| `candidate`, `trend`, `macd` | Current direction check, three-EMA alignment and two-line MACD alignment. A crossing flag alone cannot establish alignment. |
| `flags`, `stronger`, `fast`, `slow`, `hist` | MACD event flags and values. Unavailable readings can be `None`. |
| `signal_ms`, `enter`, `reason`, `blocked` | Initial signal timestamp, instruction on this close, accepted trigger and blocking reason. A retained timestamp alone does not establish a new instruction. |

## Where execution starts

For a direction confirmed at 10:05 and a delayed instruction at 10:15, keep 10:05 in `signal_ms`. Use the 10:15 boundary for submission. The next one-minute bar can open at that same boundary. Never substitute a 10:05 price for that later instruction.

[Book](leslie_lab/engine.py) accepts one-minute trade and mark prices through `minute` and the completed five-minute bar plus its signal through `close`. Process the five component minutes first, call `close`, then supply the next minute. A pending entry expires after 300 seconds. A gap or a size check can prevent a fill. See [the synthetic execution cases](tests/test_engine.py) for complete input objects.

- [Configuration](leslie_lab/settings.py) takes percentages for fees, slippage, stop offsets and targets. For example, `fee=0.05` represents 0.05%. Supply one to five increasing targets and matching positive weights totaling 100. The simulator computes targets from the simulated fill. The Pine table uses its own reference price.
- A target requires one tick of penetration. With the standard configuration, an existing stop takes priority if both levels are reached in the same ambiguous minute, subject to mark-price risk checks. A partial target can also move the stop to entry within that minute.
- Funding timing, slippage, maintenance tiers and liquidation are model assumptions. The package supplies no market history, complete replay scheduler, exchange client or live order routing. Dates in the settings are presets. The examples generate their own inputs.

[Signal tests](tests/test_signals.py) · [MACD tests](test_macd.py) · [Static Pine checks](test_indicators.py) · [MIT license](LICENSE)
