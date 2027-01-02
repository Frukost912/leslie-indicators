# TideTurn — Reading trend, momentum and confirmation time

**English** · [中文版](INDICATORS.zh-CN.md)

[Trend Following V4.4](pine/tideturn-trend-v4.4.en.pine) · [MACD V2.3](pine/tideturn-macd-v2.3.en.pine) · [Python MACD](macd.py) · [One-minute example](example.py)

TideTurn is a pair of Pine Script v6 indicators for studying trend changes and momentum on ETHUSDT charts. We built them by observing how charts changed from one bar to the next, then writing rules we could check against the same sequence of prices. Each indicator runs independently. Adding the MACD pane leaves the overlay's direction rules unchanged.

One question kept coming up during development. A finished chart shows exactly where a triangle sits. **When could someone watching the chart first have seen it?**

In the [synthetic example](example.py), 600 one-minute bars close at 1,800. The next bar opens at 10:00 UTC and closes at 1,801. The fast line crosses both the slow line and zero. Three different timestamps can describe that one move.

| UTC | What it means |
| --- | --- |
| 09:59 | Where the symbols appear if you select the optional one-bar visual shift |
| 10:00 | The opening timestamp of the bar whose close produces the crossings |
| 10:01 | The earliest time the two events can be confirmed |

The difference matters whenever you compare a chart with an alert or a Python calculation. Use the confirmation time to reconstruct what was knowable.

[Setup](#set-up-the-chart) · [Direction](#how-the-overlay-tracks-direction) · [Chart labels](#read-the-two-tables) · [Alerts](#choose-an-alert) · [MACD](#read-the-macd-pane) · [Development history](#development-history) · [Research](#five-minute-research) · [Example](#reproduce-the-opening-example) · [Troubleshooting](#troubleshooting)

## Set up the chart

1. Start with standard one-minute candles on `BINANCE:ETHUSDT`. Keep spot and perpetual data separate.
2. In TradingView's Pine Editor, create two indicators. Copy one complete Pine file into each, save them and add them to the chart.
3. Leave **Marker position** on **Confirmation bar**. MACD uses the first 600 bars for warm-up. Its confirmed event fields become available from bar 601.
4. Place the crosshair on a closed bar. In the Data Window, compare **C opening confirmed this bar** (new direction), **C prior direction ended this bar** (previous direction ended) and **Close_Confirmed UTC ms** (MACD confirmation in UTC milliseconds).

On a small screen, use **Table size** to choose **Compact**, hide one table or move both to the right. By default, the entry and target labels extend about 35 bars past the latest candle. The stop label sits about two bars ahead. Drag the chart left if you need more space for the text.

### How much history do I need?

| Component | Count | What changes |
| --- | ---: | --- |
| MACD pane | 600 earlier chart bars | Confirmed fields start at bar 601. Lines can appear sooner. |
| Overlay on standard Binance ETHUSDT spot candles | 2,400 positive-volume closes | The upper-table tooltip changes from warming up to a closed reference. This label does not block earlier direction events. Other symbols or nonstandard candles show a separate verification notice. |
| Five-minute Python research | 5,000 earlier positive-volume bars | With `allow=True`, new signals can start passing the instruction filters. Mode E has extra higher-timeframe requirements. |

## How the overlay tracks direction

The white line is the 144-period exponential moving average (EMA), the yellow line is EMA 169 and the red line is EMA 233. The default rule looks at the close and the yellow and red lines. The white line helps show the wider trend. A new direction can qualify before all three averages are in order.

| Default check | Long candidate | Short candidate |
| --- | --- | --- |
| Price and trend | Close above yellow, yellow above red | Close below yellow, yellow below red |
| CCI over 89 closes | Greater than −100 | Less than 100 |
| Separation between yellow and red | More than 0.001% above red | More than 0.001% below red |
| Change in yellow since the previous eligible close | Rise greater than 0.006% | Fall greater than 0.006% |
| Distance from red | At most 5% in absolute terms | At most 5% in absolute terms |

The price must clear the band between yellow and red. Both edges count as inside. The red line is the denominator for separation and distance. The slope uses the previous yellow value. At a boundary, check the six-decimal display and the `gate` function in the source. It applies a small tolerance at a higher precision than the table displays.

The **Trend** row shows the 15-minute trend by default and can change while a bar is forming. A separate experimental switch, off by default, allows the last completed 15-minute bar to block an opposing first entry on a one-minute chart when the overlay is flat. Changing the display interval leaves that filter's interval fixed.

### Opening, holding, clearing and reversing

The overlay remembers its direction. On each closed bar with positive volume, it evaluates the old direction before considering a new one. The default 0.17% buffer applies to ending an existing direction. A first entry from flat can occur inside that distance.

Suppose the overlay is long. A close 0.10% below the red line can leave that direction in place even though a fresh long would fail the filters. Now suppose a five-minute bar opens at 10:00 UTC and, at 10:05, closes at 1,996 with the red line at 2,000. The distance is −0.20%. The old long ends because price has reached or crossed the opposite buffer.

- If all short conditions pass at that close, the overlay reverses directly to short.
- If any required check fails, the overlay goes flat. A later qualifying bar can start a new direction.

The same logic applies in reverse to a short. This is how **C entry condition** (candidate) can read 0 while **C active direction** (retained direction) still reads 1. Direction values are 1 for long, −1 for short and 0 for flat.

### Decode one close

Read the fields in this order on a **closed bar with volume**. The first two columns record changes on that bar. The third is the state that remains. The table uses the exact names shown in the Data Window.

| C prior direction ended this bar | C opening confirmed this bar | C active direction | Interpretation |
| ---: | ---: | ---: | --- |
| 0 | 1 | 1 | Flat to long |
| 0 | −1 | −1 | Flat to short |
| 0 | 0 | 1 or −1 | Same direction continues |
| 0 | 0 | 0 | Still flat |
| 1 | 0 | 0 | Long cleared |
| −1 | 0 | 0 | Short cleared |
| 1 | −1 | −1 | Long reversed to short |
| −1 | 1 | 1 | Short reversed to long |

A reversal sets **C direct reversal** to 1. Count the row once even though it has two nonzero event fields. An empty opening or ending field means the bar was ineligible or still open. On the next eligible bar, a continued direction has two zeros in the event columns.

To audit the price inputs, inspect **Buffer · Signed gap to red (%)**, **Spread · Signed yellow-red gap (%)** and **Slope · Signed change in yellow (%)**. The table displays absolute magnitudes. These fields keep the signs.

## Read the two tables

**The upper table shows the last eligible close.** It holds the prior direction, a reference price, five targets and a momentum reading. The row labelled **Last close** uses the previous positive-volume close. For the live quote, use the price axis.

**The lower table follows the current bar.** Its checks can change as price moves through the band. Hover over a row to inspect the previous confirmed reading. On a reversal bar the lower table can already show the new direction while the upper table still shows the old one. Step forward one bar to see the update.

### Two prices and five targets

The overlay tracks the close that confirmed the signal and the reference price used for the displayed levels. They normally coincide on a fresh opening. A direct reversal keeps the old reference by default and records its own confirmation close in **C signal confirmation price**. A new opening after a clear resets the reference.

With a hypothetical reference of 2,000, the target distances are 0.5%, 1%, 1.6%, 2.3% and 5.5%.

| Direction | TP1 | TP2 | TP3 | TP4 | TP5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long | 2,010 | 2,020 | 2,032 | 2,046 | 2,110 |
| Short | 1,990 | 1,980 | 1,968 | 1,954 | 1,890 |

The progress checkmarks use favorable price extremes, including the entire signal bar. A bar may reach its high before the close confirms a long. A checkmark alone cannot establish that the target was available after confirmation. A fill requires a separate execution record.

### Stop labels, first markers and direction resets

The default stop reference is EMA 233, offset 0.30% below the average for a long and 0.30% above it for a short. The shorter display modes use EMA 24, 52 or 104. Changing the mode preserves the direction rules.

| Question | Data Window field |
| --- | --- |
| Which stop price is displayed? | Stop label value · For display |
| When did the first stop marker appear? | C first long-term marker · Alert or the corresponding shorter-mode field |
| When did the previous direction end? | C prior direction ended this bar. Check C opening confirmed this bar on the same bar for a reversal. |

On consecutive eligible bars the label and the close-based threshold use moving-average values one bar apart. A first marker also depends on the direction persisting. A triggered marker can remain visible while the old direction is still active. Some parameter combinations change only the label. The tooltip on **Stop** identifies the active behavior.

### Which stop mode is active?

| Label in the settings | EMA for the label | Supports its own first marker at a 0.17% buffer | At a 0.50% buffer |
| --- | ---: | --- | --- |
| Short-term | 24 | Yes | Yes |
| Medium-term | 52 | Yes | Yes |
| Medium-long | 104 | Yes | Label only |
| Long-term | 233 | Standard marker | Standard marker |

“Short” and “long” in this table describe the EMA period. Both can apply in either trading direction. For a shorter mode to drive its own marker, use a standard minute chart, 0.30% offsets on both sides, the default separation, slope, distance cap and tolerance, and keep both magnitude checks and the reversal reference enabled. Leave the 15-minute veto and **Change label only · Keep long-term marker** off. Outside those settings the shorter EMA can still supply the label, while the marker follows the long mode. The table describes the switches in V4.4. Coverage varies by market and timeframe.

With an active shorter mode, `Alternative close* · First 1 / Reset -1` reads 1 on the first marker, −1 on reset and 0 on other eligible closes. The stop label can disappear while a marker is lit. Hover over **Stop** to see its calculated value.

### RSI markers and alerts

The overlay can show a reduction marker when RSI 14 exceeds 70 during a long or falls below 30 during a short. Consecutive bars can qualify. The marker specifies no quantity.

In an alert template, `{{time}}` is the signal bar's opening time and `{{timenow}}` is the alert execution time. **Latest opening confirmed (UTC ms)** holds the latest opening confirmation time until the direction clears or a new direction opens.

## Choose an alert

Add the overlay, open **Create Alert**, select **TideTurn Trend Following V4.4** under **Condition**, choose one event below and set the frequency to **Once Per Bar Close**. All ten conditions require a confirmed close with positive volume. The MACD pane draws its six event types separately.

| What you want to detect | Conditions in the menu | When they fire |
| --- | --- | --- |
| Opening from flat | `C · Open long` / `C · Open short` | A new long or short starts without ending another direction on that bar |
| Reversal | `C · Reverse to long` / `C · Reverse to short` | The old direction ends and the opposite one starts at the same close |
| Return to flat | `C · Clear long` / `C · Clear short` | The corresponding direction ends with no replacement |
| RSI reduction marker | `C · Scale out long` / `C · Scale out short` | Each eligible close satisfying the RSI rule |
| First stop marker | `C · First stop marker` / `C · Alternative first stop marker` | The standard long-period marker or the enabled shorter mode first becomes active |

For every change **into** a long direction you need both `C · Open long` and `C · Reverse to long`. For every **end** of a long direction, use `C · Clear long` and `C · Reverse to short`. Set up each condition separately. No alert is created by loading the script.

TradingView runs a saved copy of the script, symbol, interval and inputs. Recreate an alert after changing those settings if you want it to follow the new setup. Historical markers do not send notifications retroactively. [TradingView alert documentation](https://www.tradingview.com/pine-script-docs/concepts/alerts/)

## Read the MACD pane

The fast line is white and the slow line is yellow. The four histogram colors encode sign and change in magnitude. A move from −0.4 to −0.7 indicates stronger negative momentum. Volume does not enter that comparison.

```text
fast      = EMA(close, 34) − EMA(close, 55)
slow      = EMA(fast, 21)
histogram = fast − slow
```

| Symbol | Event | Condition at the close |
| --- | --- | --- |
| Red circle below | Bullish cross below zero | Histogram moves from nonpositive to positive, slow below zero |
| Green triangle below | Bullish cross above zero | Same crossing, slow at or above zero |
| Green circle above | Bearish cross above zero | Histogram moves from nonnegative to negative, slow at or above zero |
| Red inverted triangle above | Bearish cross below zero | Same downward crossing, slow below zero |
| Green diamond on zero | Fast crosses above zero | Fast moves from nonpositive to positive |
| Red cross on zero | Fast crosses below zero | Fast moves from nonnegative to negative |

The first four events compare the two lines. The final two compare the fast line with zero. Both kinds can occur on one bar, as they do in the opening example.

The lines and histogram can update live. For confirmed values, use the eleven fields prefixed **Close_**. They contain three numerical readings, a strength flag, six event flags and a UTC timestamp in milliseconds. An empty event field means the result is unavailable. A 0 means the bar was checked without that event, and a 1 records the event.

### Why the two momentum displays can disagree

The upper table compares signed histogram values between eligible closes. The pane compares their absolute magnitudes. From −0.4 to −0.7, the signed value **falls**, while the magnitude **grows**. A falling table reading and a stronger red bar can therefore describe exactly the same move. The overlay skips zero-volume closes, while the pane calculates its EMAs on chart closes. Check for zero-volume bars when comparing the two.

For a concrete example, inspect the [annotated five-minute series](README.md) and [reproduce the three timestamps](RESEARCH.en.md#trace-the-three-closes). The fast line can cross below the slow line well before it becomes negative.

## Development history

Trend Following V4.4 and MACD V2.3 are the public names for the existing calculations. The English and Chinese editions use the same signal rules.

Our first attempts to reproduce the chart exposed a limitation of screenshots. A finished chart contains prices, labels and symbols, but it can hide the order in which they appeared. That observation shaped the way we built and checked each release.

### Following a change across adjacent bars

We began by recording the direction, moving averages, entry, stop and five targets visible at a given moment. At first, a touch of the stop line, the appearance of a marker and the loss of direction looked like one event. Looking one bar earlier and one bar later gave us a way to distinguish them.

For example, the lower table could go flat while the upper table still showed the previous entry. The entry disappeared on the next bar. We began saving the state before, during and after a change, along with the time of each close. Where the sequence was missing, we left the order unresolved.

An early branch, B, evaluated touches using the wick. Branch C advanced on the close. A bar that crossed a level and then recovered gave the two approaches different inputs. The current overlay uses C and retains B in the source for comparison.

### Stop markers and reversals

**We separated the stop display from the direction state.** Drawing the label, retaining a triggered marker, clearing the signal and removing the old price from the upper table became distinct operations. A price could remain visible after its direction ended.

**We fixed an early reset.** A direct reversal and a clear followed by a new opening can both turn a long into a short. In a direct reversal the old reference and an already active marker can carry over. A clear resets the state before the next reference is established.

**We corrected premature reversals.** We varied only the buffer on the same price sequence. An earlier implementation could still reverse on the same early bar when we raised the threshold. We changed the order of the checks. The old direction must first reach the opposing buffer. Only then can the opposite candidate cause a direct reversal.

### A standalone overlay and bar-by-bar checks

In side-by-side comparisons, overlapping chart elements made it difficult to tell which indicator supplied a label. We brought the lines, labels, tables and direction changes into a standalone overlay.

We then fixed the parameters, time window and expected sequence of closed-bar states before inspecting the comparison chart. Quiet stretches were useful too. A long period with the same direction can expose repeated opening events. We also kept the precision used for comparisons separate from the rounded display so that two identical-looking percentages could be checked against their actual thresholds.

### Trend Following V4.4

An earlier revision addressed the four stop modes. Previously, a different price label could appear while first-marker logic still followed the longest period. We separated the threshold, first marker and reset for supported settings and kept a label-only option for comparison.

The current overlay layout grew out of a readability problem. On smaller charts the tables could meet in the middle and labels could cover the latest candle. The controls now let users move the tables and adjust the font and row height. Entry and target labels extend farther to the right, with a separate offset for the stop label. Direction logic and alert conditions carry over from the previous revision.

**Known limitation.** In one comparison on an hourly ETHUSDT perpetual chart, the first stop markers in the short and medium modes appeared one bar later than the reference. Check the threshold, the first-marker field and the direction on adjacent bars when investigating a discrepancy. Exact equivalence across settings and markets remains unverified.

### MACD V2.3

We compared fast, slow and histogram values across intervals, then followed each of the six symbols across adjacent frames. Some symbols appeared on the previous bar only after the next one closed. The final image hid that delay.

That is why the default **Confirmation bar** setting draws each event when it is confirmed. **Compare (one bar earlier)** moves only the shapes back one bar for visual comparison. Both modes export the same confirmed values and timestamps. The Python implementation stores no chart coordinates.

## Five-minute research

The overlay's **C** refers to its close-based direction algorithm. The five-minute research module uses the letters A through D for a separate choice of filters. Read `opened` and `end` for changes in direction, then `enter` for a simulated instruction. A separate component models execution.

| Mode | Additional decision |
| --- | --- |
| A | Observe the new direction itself |
| B | Require the three averages to align with the trend |
| C | Require trend alignment and MACD alignment on the opening bar |
| D | Allow a later confirmation while the opportunity remains valid |

Suppose the direction starts at 10:05 but the filters first pass at 10:15. The original `signal_ms` stays at 10:05. The instruction in `enter` becomes available at 10:15. The earliest modeled execution is the following bar's open. Execution also depends on prices, fees, slippage and the ordering of events within a bar.

The research module requires at least 5,000 positive-volume five-minute bars of warm-up. Experimental mode E also waits for at least 600 eligible completed bars on each of the 15-, 30- and 60-minute intervals. The simulation settings currently accept A through D. These requirements apply to the research code. The Pine indicators run independently, and neither the scripts nor the examples send orders to an exchange.

To try the [five-minute module](RESEARCH.en.md), run `python3 -B demo.py` from the repository root. The first event line begins with `2024-01-19 07:00 UTC | short` on a synthetic timeline. It shows a direction change before entry filtering. To inspect your own data, feed one continuous series into each `Signals` instance. Call `step(t, o, h, l, c, v, allow)` after each close. The opening time `t` is in UTC seconds and must advance by 300. Set `allow=False` during warm-up. The resulting confirmation time is `t + 300` seconds, or `(t + 300) * 1000` in milliseconds.

## Reproduce the opening example

Run these commands from the repository root with Python 3.9 or later. The example uses synthetic prices and the standard library.

```sh
python3 -B example.py
python3 -B -m unittest discover -v
```

```text
2024-01-01 10:01:00 UTC
fast=0.021429  slow=0.001948  hist=0.019481
零上金叉 | 快线上穿零轴
```

You can check the numbers by hand. Both price averages start at 1,800. The last close rises by one unit, so EMA 34 rises by 2/35 and EMA 55 by 2/56. Subtracting gives about 0.021429. The slow line starts at zero and takes 2/22 of that change, about 0.001948. The fast line now sits above both the slow line and zero.

For your own series, create a `CloseMACD` instance for each symbol and interval. Supply a final-bar flag and the observation time in `asof_ms`. Python skips zero-volume rows by default. Use `zero_volume="chart"` if the chart includes them, and align the starting history and bar boundaries. The local tests cover synthetic inputs and static Pine checks. TradingView compilation and execution on a chart require separate verification.

Next time you see a symbol, move the crosshair back one bar and step forward. When did the upper table change direction? When did the corresponding MACD flag first read 1? Those two observations tell you what was visible at each close.

## Troubleshooting

| Observation | Check first |
| --- | --- |
| The upper table still shows the previous direction | Compare the current close in the Data Window with the upper table on the next bar. The lower table can preview a direction that disappears before the close. |
| The current direction differs from the buffer arrow | The arrow is a threshold display. Inspect `C active direction` for the retained state and `C opening confirmed this bar` for an opening event. |
| An opening time keeps repeating | Pair the latest confirmation timestamp with a nonzero opening event. The timestamp can persist on holding bars and clear on a reset. Table tooltips use Beijing time. The examples use UTC. |
| No MACD flags appear | Verify that at least 600 earlier chart bars are loaded and that the current bar has closed. Blank and zero carry different meanings. |
| A symbol looks one bar early | Set **Marker position** to **Confirmation bar** and inspect the `Close_` fields. The optional shift affects only the symbols. |
| A target is checked before an entry could have filled | The full signal bar contributes to the extreme. Inspect the event time and keep any execution record separate. |
| An alert misses a reversal | Opening from flat and reversing have separate conditions. Check the [alert pairs](#choose-an-alert) and the saved input settings. |
| Python and the chart disagree | Match the exchange, spot or perpetual symbol, candle type, interval, start time, UTC boundary and zero-volume policy. [Input contract](RESEARCH.en.md#check-a-macd-event) |

To report a discrepancy, include the two script versions, symbol, interval, UTC opening and closing times, relevant settings and the three adjacent bars' field values. Remove private chart links, account details and access tokens.

[Quick start](README.md) · [中文长版](INDICATORS.zh-CN.md) · [MIT license](LICENSE)
