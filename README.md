# TideTurn Trend Following V4.4 & MACD V2.3

[中文首页](README.zh-CN.md) · [Indicator guide and development history](INDICATORS.md) · [中文详解与研发历程](INDICATORS.zh-CN.md) · [Python research guide](RESEARCH.en.md)

**Pine Script v6**　[Trend Following V4.4](pine/tideturn-trend-v4.4.en.pine) · [MACD V2.3](pine/tideturn-macd-v2.3.en.pine)　·　[中文主图](pine/tideturn-trend-v4.4.zh-CN.pine) · [中文副图](pine/tideturn-macd-v2.3.zh-CN.pine)

TideTurn tracks **when a trend changes and when momentum confirms it**. The trend overlay and MACD pane are independent Pine Script v6 indicators for standard ETHUSDT candles. A Python implementation lets you inspect the same MACD events one close at a time. The optional five-minute module adds entry filters and an offline execution model. No account or API key is needed to run the examples.

![Synthetic five-minute series. MACD crosses down at 05:25 UTC, the direction turns short at 07:00, and the fast line crosses below zero at 07:15.](docs/five-minute-example.svg)

*Generated from the prices in [demo.py](demo.py). Times are bar closes. The lower panel shows the fast line, slow line and signed histogram.*

At **A**, the fast line falls below the slow line while both are positive. At **B**, the direction turns short, but mode D still needs both MACD lines to be negative and falling, with fast below slow. At **C**, only the fast line is negative. All three closes have `enter = 0`. [Inspect the three events in Python](RESEARCH.en.md#trace-the-three-closes).

## Choose a starting point

| I want to… | Open | What to look for |
| --- | --- | --- |
| Read trend changes on the price chart | [Trend Following V4.4](pine/tideturn-trend-v4.4.en.pine) | EMA 144/169/233, CCI 89, RSI 14, two tables and five target levels |
| Identify a momentum event | [MACD V2.3](pine/tideturn-macd-v2.3.en.pine) | Two lines, four histogram colors and [six symbols](INDICATORS.md#read-the-macd-pane) |
| Set a TradingView alert | [Alert guide](INDICATORS.md#choose-an-alert) | Ten conditions, including distinct openings and reversals |
| Check a timestamp or a data export | [Python MACD V2.3](macd.py) · [Example](example.py) | Eleven close-confirmed fields, with the time in UTC milliseconds |
| Follow a five-minute signal through the filters | [Signal rules](leslie_lab/signals.py) · [Research guide](RESEARCH.en.md) | Direction, instruction and simulated fill recorded separately |

## Add the indicators to TradingView

1. Open a standard one-minute chart for `BINANCE:ETHUSDT` (spot). For a perpetual contract, select `BINANCE:ETHUSDT.P` and keep that series separate.
2. Open the [overlay source](pine/tideturn-trend-v4.4.en.pine), copy the full file into a new indicator in Pine Editor, save and add it to the chart. Repeat with the [MACD source](pine/tideturn-macd-v2.3.en.pine) in a **second** indicator. You can also use either script alone.
3. Start with the defaults and at least 601 bars. The links in these steps open the English scripts. Choose the Chinese files above for Chinese controls. The upper table shows the previous eligible close. The lower table can change before the current bar closes. [Read the tables](INDICATORS.md#read-the-two-tables).
4. Leave **Marker position** on **Confirmation bar**. In the Data Window, look for **C opening confirmed this bar** and **C prior direction ended this bar**. Check **Close_Confirmed UTC ms** for the MACD event time. The comparison view draws symbols one bar earlier after confirmation.

## Reproduce the examples

Use Python 3.9 or later and the standard library. Run from the repository root.

```sh
python3 -B example.py
python3 -B demo.py
python3 -B -m unittest discover -v
```

[example.py](example.py) holds 600 closes at 1,800, then raises the last close to 1,801. The bar opens at 10:00 UTC. The fast line crosses above the slow line and zero at its close.

```text
2024-01-01 10:01:00 UTC
fast=0.021429  slow=0.001948  hist=0.019481
零上金叉 | 快线上穿零轴
```

[demo.py](demo.py) prints three **direction changes** on a synthetic series. The first is point B above. The tests exercise Python calculations, input checks, signal timing, simulated fills and selected Pine source declarations. Run the Pine scripts in TradingView to inspect their actual rendering.

## Scope and known differences

We developed this implementation by observing chart behavior. In one hourly ETHUSDT perpetual comparison, the first short- and medium-mode stop markers appeared one bar late. A displayed price, a stop marker, a direction reset and a fill describe different events. The scripts do not place orders or connect to a trading account.

[Known limitations and troubleshooting](INDICATORS.md#troubleshooting) · [Development history](INDICATORS.md#development-history) · [Indicator checksums](SHA256SUMS) · [MIT license](LICENSE)
