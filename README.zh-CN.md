# TideTurn 趋势主图 V4.4 与 MACD V2.3

[English](README.md) · [指标详解与研发历程](INDICATORS.zh-CN.md) · [五分钟研究与 Python 接口](RESEARCH.md)

**Pine Script v6**　[趋势主图 V4.4](pine/tideturn-trend-v4.4.zh-CN.pine) · [MACD V2.3](pine/tideturn-macd-v2.3.zh-CN.pine)　·　[English overlay](pine/tideturn-trend-v4.4.en.pine) · [English MACD](pine/tideturn-macd-v2.3.en.pine)

TideTurn 帮你在一张图上分辨两件事，**趋势什么时候换向，动能什么时候跟上**。主图和 MACD 副图都是独立的 Pine Script v6 指标，适用于 ETHUSDT 普通 K 线。Python 版 MACD 方便逐根核对收盘事件。可选的五分钟研究模块会继续筛选信号，并提供离线成交模拟。示例不需要账户或密钥。

![合成五分钟图。UTC 05:25 出现零上死叉，07:00 方向转空，07:15 快线下穿零轴。](docs/five-minute-example.svg)

*图中价格由 [demo.py](demo.py) 的公式生成，横轴为 UTC 收盘时刻。上半幅为收盘价与三条均线，下半幅为 MACD 快线、慢线和柱。*

**A 点**出现零上死叉，两条线都还在零轴上方。**B 点**主图方向转空，研究方案 D 还要求快线低于慢线、两线都在零轴下方且都在下降。到了 **C 点**，只有快线跌破零轴。三个时刻的 `enter` 都是 0。用[这段 Python 代码](RESEARCH.md#复现图中三个收盘时刻)可以逐个检查。

## 按用途选择文件

| 想看什么 | 打开哪个文件 | 重点 |
| --- | --- | --- |
| 趋势如何建立和结束 | [趋势主图 V4.4](pine/tideturn-trend-v4.4.zh-CN.pine) | EMA 144、169、233，CCI 89，RSI 14，双表和五档目标 |
| 动能何时变化 | [MACD V2.3](pine/tideturn-macd-v2.3.zh-CN.pine) | 两条线、四种柱色和[六种图标](INDICATORS.zh-CN.md#副图怎样读动能) |
| 新开、反手、清空怎么分别提醒 | [提醒设置](INDICATORS.zh-CN.md#选择提醒条件) | 十个独立条件，按收盘确认 |
| 图上的时间与导出时间为何不同 | [Python MACD V2.3](macd.py) · [一分钟示例](example.py) | 11 个收盘字段与 UTC 毫秒时间 |
| 五分钟方向如何变成模拟指令 | [信号代码](leslie_lab/signals.py) · [研究说明](RESEARCH.md) | 方向、指令、模拟成交各有自己的时间 |

## 在 TradingView 上加载

1. 先选择 `BINANCE:ETHUSDT` 现货普通 1 分钟 K 线。永续合约用 `BINANCE:ETHUSDT.P`，对照时分别使用各自的行情。
2. 打开[中文主图源码](pine/tideturn-trend-v4.4.zh-CN.pine)，将完整内容复制到 Pine 编辑器里的新指标，保存并添加到图表。在**另一个新指标**中对[副图源码](pine/tideturn-macd-v2.3.zh-CN.pine)重复上述操作。两者也可以单独加载。
3. 初次使用保留默认设置，至少加载 601 根 K 线。上表保留前一次有效收盘的状态，下表随当前价格变化。[双表与价签详解](INDICATORS.zh-CN.md#为什么有两张表)
4. 副图的「标记位置」先选「确认当根」。十字光标移到已收盘的 K 线上，打开数据窗口，核对「本根确认新开 C」「本根结束旧向 C」及「收盘_确认UTC毫秒」。「原图对照」会在确认后把图标向左移一根。

## 在本地复现

在仓库根目录用 Python 3.9 或以上版本运行，只用标准库。

```sh
python3 -B example.py
python3 -B demo.py
python3 -B -m unittest discover -v
```

[一分钟示例](example.py)先生成 600 根收盘价为 1800 的合成分钟线，再让最后一根收在 1801。该根于 UTC 10:00 开始，10:01 收盘时确认两个事件。

```text
2024-01-01 10:01:00 UTC
fast=0.021429  slow=0.001948  hist=0.019481
零上金叉 | 快线上穿零轴
```

[五分钟示例](demo.py)打印合成序列中的三次**方向变化**，第一条对应图中的 B 点。单元测试覆盖 Python 数值、输入、信号时点、模拟成交和部分 Pine 源码声明。实际图形需在 TradingView 中查看。

## 已知限制

这套指标由我们根据可观察的图表行为独立实现。在 ETHUSDT 永续合约 1 小时图的一次对照中，短线和中线的首次止损标记比对照图晚一根。画面价签、止损标记、方向清空和成交需要分别判断。脚本不连接交易账户，也不向交易所下单。

[常见问题](INDICATORS.zh-CN.md#常见问题) · [研发历程](INDICATORS.zh-CN.md#研发历程) · [指标文件校验值](SHA256SUMS) · [MIT 许可](LICENSE)
