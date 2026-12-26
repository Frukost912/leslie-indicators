# Leslie Indicators

**[Indicator guide and development history](INDICATORS.md)** · [中文详解与研发历程](INDICATORS.zh-CN.md)

Two independent Pine Script v6 indicators for ordinary ETHUSDT candles, plus a small Python reference for MACD. The charts use Chinese labels. [中文使用说明](README.zh-CN.md)

| File | Version | What it shows |
| --- | --- | --- |
| [Trend overlay](pine/leslie-overlay.pine) | 0.4.4 | EMA 144/169/233, CCI 89, direction changes, RSI 14 markers, five reference levels and two status tables |
| [MACD pane](pine/leslie-macd.pine) | 0.1.0 | EMA 34 minus EMA 55, a 21-period signal EMA and six kinds of crossing events |
| [Python MACD](macd.py) | 0.1.0 | The eleven unshifted MACD fields with UTC confirmation times |

## Use the charts

1. Start with standard one-minute candles on `BINANCE:ETHUSDT`. Allow at least 601 bars for the MACD event fields.
2. Open each Pine file separately. Copy its complete contents into a new TradingView Pine Editor indicator, save it and add it to the chart. The two scripts run independently.
3. For the overlay, the upper table shows the last accepted close. The lower table can change before the current bar closes. For new-direction events, inspect **本根确认新开 C** and **最近新开确认时间 · 毫秒** together. The time field keeps its last value between events.
4. Keep MACD in **确认当根** mode. The comparison mode draws shapes one bar to the left only after confirmation. Use the **收盘_** fields for analysis. A shape's horizontal position in comparison mode can precede the time the event became knowable.

## Reproduce one event offline

Python 3.9+ with the standard library only. From the repository root, run

```sh
python3 example.py
python3 -m unittest -v
```

[The example](example.py) feeds 600 flat one-minute bars at 1800 and a final close at 1801. The final bar opens at 10:00 UTC. Both events become available at 10:01.

```text
2024-01-01 10:01:00 UTC
fast=0.021429  slow=0.001948  hist=0.019481
零上金叉 | 快线上穿零轴
```

Use one `CloseMACD` instance per symbol and interval. Pass a final-bar flag and the observation time in Unix milliseconds. The Python stream rejects gaps, duplicates and out-of-order closed bars. It skips zero-volume rows by default. Choose `zero_volume="chart"` to include them in the EMA when the chart includes those candles. Both sources must use the same history and bar boundaries for comparison.

## Five-minute research

The optional [research module](INDICATORS.md#five-minute-research) separates a new direction, a filtered instruction and a simulated fill. See `RESEARCH.md` for the Chinese walkthrough. Run `python3 -B demo.py` to print three direction changes on generated data. The example uses no account or API key.

## Scope and known differences

- This independent implementation was reconstructed from chart observations. Exact parity with the reference indicator remains unverified. In one hourly ETHUSDT perpetual comparison, the first short- and medium-mode stop markers appeared one bar late.
- Alerts are conditions only. A stop marker, a displayed level and a direction reset have different meanings. The code places no orders and makes no performance claims.
- The indicator tests cover release timing, numerical examples, input validation, future-data independence of the MACD example stream and static checks of the Pine interfaces. The separate research tests exercise simulated fills. Pine execution requires TradingView. [SHA256SUMS](SHA256SUMS) identifies the three unmodified indicator files.

[MIT license](LICENSE)
