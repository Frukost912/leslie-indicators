# 五分钟信号与模拟成交组件

[项目首页](README.zh-CN.md) · [图表指标详解](INDICATORS.zh-CN.md) · [English Python guide](RESEARCH.en.md)

想先看一根 K 线怎么确认，运行 [example.py](example.py)。想看五分钟方向变化，运行 [demo.py](demo.py)。两者只用 Python 3.9 及以上版本的标准库，无需联网、行情文件、账户或密钥。下文的代码片段都可以在仓库根目录独立运行。

```sh
python3 -B example.py
python3 -B demo.py
python3 -B -m unittest discover -v
```

## 核对一个 MACD 事件

每个 [CloseMACD](macd.py) 实例只接收一个品种和周期。调用时同时传入收盘标记和观察时间。下面故意提前 1 毫秒查询，此时应返回 `None`，等到收盘边界还能再次提交同一根。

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

- `Bar.open_s` 是 UTC 开盘**秒**。`end_ms`、`asof_ms` 和 `confirmed_ms` 是**毫秒**。10:00 开始的五分钟线到 10:05 才结束。观察时刻要填写实际拿到这条记录的时刻。
- 品种选 `SPOT` 或 `PERP`，分钟数为能整除 1,440 的正整数。开盘秒数非负并对齐周期，价格为有限正数，成交量为有限非负数，`closed` 为布尔值。确认后的输入必须连续，缺行、重复或乱序会报错。
- 默认 `zero_volume="skip"` 让零量行推进时钟，均线和预热根数保持不变。图表把零量行计入 EMA 时可用 `"chart"`，要逐条排查可用 `"error"`。请保留时间轴上的零量行。
- `point.fields()` 返回副图对应的 11 个收盘字段。`point.events` 按 `EVENTS` 顺序列出已触发事件，`point.row()` 另附品种、周期和时间。`Bar.from_row` 可读取时间、收盘价与成交量等列。对照导出文件前，先统一品种、历史起点、收盘边界和零量处理。

## 复现图中三个收盘时刻

![五分钟合成序列。A 点零上死叉，B 点方向转空，C 点快线下穿零轴。](docs/five-minute-example.svg)

下例使用 [demo.py](demo.py) 的价格公式和[五分钟信号实现](leslie_lab/signals.py)。日期取自合成时间轴。每次调用都代表这一根已在 `t + 300` 秒收盘，调用方要自行挡住未收完的 K 线。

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

各列依次为 UTC 收盘时间、`opened`、`side`、`enter`、`blocked` 和 MACD 事件。短横线表示相应列没有拦截原因或事件。

```text
2024-01-19 05:25:00 0 0 0 - 零上死叉
2024-01-19 07:00:00 -1 -1 0 macd -
2024-01-19 07:15:00 0 -1 0 macd 快线下穿零轴
```

| 收盘时刻 | 如何理解 |
| --- | --- |
| A · 05:25 | 快线 5.5685 刚低于慢线 5.5907，两线都在零轴上方。柱由正转负，主图仍无方向。 |
| B · 07:00 | 方向转空。快线 0.8664、慢线 3.1419 都为正，D 方案返回 `blocked="macd"`。这是示例打印的第一条方向变化。 |
| C · 07:15 | 快线为 −0.1027，慢线为 2.4107。快线下穿了零轴，慢线仍在零轴上方。空头方向延续，没有第二次新开。 |

## 从新方向到模拟指令

按 `step(t, open, high, low, close, volume, allow)` 输入连续五分钟线。开盘 UTC 秒数每次增加 300，预热时设 `allow=False`。零量占位行维持时间连续，主周期的有效根数不会增加。预热期间仍能看到方向变化，预热结束时已有的方向不会自动变成新开。

| 模式 | 已有至少 5,000 根有成交的五分钟线后，检查什么 |
| --- | --- |
| A | 只在方向新开的当根判断。 |
| B | 额外要求收盘价与 EMA 144、169、233 沿方向排列，三条均线都向相同方向移动。 |
| C | 再要求同根 MACD 同向。多头须快线 > 慢线 > 0 且两线都上升，空头须快线 < 慢线 < 0 且两线都下降。 |
| D | 允许等待后续确认。候选方向、三线趋势和 MACD 仍须同向。错过新开当根后，还需对应的三角形事件或满足下文的回踩条件。 |
| E | 实验性信号模式。额外要求触及并收复两个同向高周期带已形成的重叠区。15、30、60 分钟各需至少 600 根有效完整线。成交模拟参数仅接受 A 至 D。 |

多头对应的三角形是零上金叉，空头对应零下死叉。回踩要求此前已有收盘价越过白线、处于趋势一侧。本根高低区间要与上一根的白黄带相交，收盘时价格还要回到当前白线的趋势一侧。

D、E 等待期间，收盘落到红线的反方向会取消这次机会。方向结束会清除等待，直接反手可以启动新机会。每次信号至多发出一次指令，模拟拒单或超时不会重新激活它。

| 返回字段 | 读法 |
| --- | --- |
| `opened`、`end`、`side` | 本根新方向、结束的旧方向和保留的方向，1 多、−1 空、0 无。 |
| `candidate`、`trend`、`macd` | 当根候选、三线顺势与 MACD 双线同向。只出现交叉图形不足以判定同向。 |
| `flags`、`stronger`、`fast`、`slow`、`hist` | MACD 六类标志及强弱、快慢线和柱值。不可用时部分字段为 `None`。 |
| `signal_ms`、`enter`、`reason`、`blocked` | 最初信号时间、本根指令、触发原因及拦截原因。时间戳仍在时，要看 `enter` 才知道本根是否发出指令。 |

## 模拟成交从哪个时刻算起

假设 10:05 确认方向，10:15 才满足等待条件。`signal_ms` 保留 10:05，提交指令用 10:15。下一根一分钟线可在 10:15 这一边界开盘，不能把 10:05 的价格补作后续指令的成交价。

[Book](leslie_lab/engine.py) 用 `minute` 接收一分钟成交价与标记价，用 `close` 接收收完的五分钟线和信号。先按顺序处理组成这一根的五个分钟，再调用 `close`，最后输入下一分钟。待执行的入场指令 300 秒后失效，也可能因跳空或数量检查未通过而无法成交。[合成测试](tests/test_engine.py)中有完整的输入对象。

- [配置函数](leslie_lab/settings.py)中的费率、滑点、止损偏移和目标涨跌幅按百分数填写，`fee=0.05` 表示 0.05%。目标为一至五档、严格递增，正权重与各档一一对应且合计 100。模拟器从模拟成交价计算目标，主图使用自己的参考价。
- 触及目标后还需越过一个最小价格单位。默认配置先检查标记价风险。同一分钟同时越过止盈与原有止损、又缺乏明确先后顺序时，优先按原止损处理。部分止盈后也可能在同一分钟触发保本止损。
- 资金费处理、滑点、维持保证金档位和强平都是建模假设。项目不含历史行情、完整回放调度器、交易所客户端或实盘下单功能。参数中的日期是实验预设，示例的行情全部由程序生成。

[信号测试](tests/test_signals.py) · [MACD 测试](test_macd.py) · [Pine 静态检查](test_indicators.py) · [MIT 许可](LICENSE)
