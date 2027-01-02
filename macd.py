"""TideTurn MACD V2.3. Sequential, close-only features for ETHUSDT ordinary minute bars.

No chart coordinates, future samples, order logic, or I/O. Python 3.9+.
"""
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional, Tuple

VERSION = "V2.3"
SPOT = "BINANCE:ETHUSDT"
PERP = "BINANCE:ETHUSDT.P"
EVENTS = ("零下金叉", "零上金叉", "零上死叉", "零下死叉", "快线上穿零轴", "快线下穿零轴")
WARMUP = 600


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _stamp(value):
    """Integer Unix s/ms/us or explicitly named UTC field. Require whole seconds."""
    s = str(value).strip()
    if s.isdigit():
        unit = {10: 1, 13: 1000, 16: 1000000}.get(len(s))
        if not unit or int(s) % unit:
            raise ValueError("time must use Unix s/ms/us on a whole second")
        return int(s) // unit
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if d.microsecond:
        raise ValueError("fractional timestamp")
    if d.tzinfo is None:  # column contract is UTC
        d = d.replace(tzinfo=timezone.utc)
    return int(d.timestamp())


def _get(row, names, cast, optional=False):
    items = [cast(row[k]) for k in names if k in row and row[k] not in ("", None)]
    if not items and optional:
        return None
    if not items or len(set(items)) != 1:
        raise ValueError("missing or inconsistent columns: " + "/".join(names))
    return items[0]


@dataclass(frozen=True)
class Bar:
    symbol: str
    minutes: int
    open_s: int
    close: float
    volume: float
    closed: bool
    trades: Optional[int] = None

    @property
    def end_ms(self):
        return (self.open_s + self.minutes * 60) * 1000

    @classmethod
    def from_row(cls, row, *, symbol, minutes, closed):
        """TradingView, time/close/Volume, t/c/v/n, Binance zip or a project UTC row.
        closed is provided by the caller, never inferred from row position or OHLC.
        """
        for key in ("symbol", "交易对", "品种"):
            if key in row and row[key] not in (symbol, symbol.split(":")[-1]):
                raise ValueError("symbol mismatch or ambiguous market")
        for key in ("minutes", "周期分钟", "分钟"):
            if key in row and int(row[key]) != minutes:
                raise ValueError("timeframe mismatch")
        start = _get(row, ("time", "t", "open_time", "K线开始UTC", "open_utc"), _stamp, True)
        end = _get(row, ("收盘UTC", "收盘确认UTC", "close_utc", "收盘_确认UTC毫秒"), _stamp, True)
        if start is None:
            if end is None:
                raise ValueError("missing timestamp")
            start = end - 60 * minutes
        boundary = start + 60 * minutes
        if end is not None and end != boundary:
            raise ValueError("open and close disagree")
        if "close_time" in row:
            # Binance monthly file close_time is the inclusive last ms or microsecond.
            if int(row["close_time"]) not in (boundary * 1000 - 1, boundary * 1000000 - 1):
                raise ValueError("unexpected Binance close_time")
        price = _get(row, ("close", "c", "收", "收盘价"), float)
        volume = _get(row, ("Volume", "volume", "v", "量", "成交量"), float)
        trades = _get(row, ("n", "count", "交易笔数"), int, True)
        return cls(symbol, minutes, start, price, volume, closed, trades)


@dataclass(frozen=True)
class Point:
    symbol: str
    minutes: int
    open_s: int
    fast: float
    slow: float
    hist: float
    stronger: bool
    flags: Tuple[bool, ...]

    @property
    def confirmed_ms(self):
        return (self.open_s + 60 * self.minutes) * 1000

    @property
    def events(self):
        return tuple(name for name, flag in zip(EVENTS, self.flags) if flag)

    def fields(self):
        """Only unshifted close fields. Use confirmed_ms as time key, not the bar label."""
        out = {"收盘_快线": self.fast, "收盘_慢线": self.slow, "收盘_柱": self.hist,
               "收盘_增强": int(self.stronger)}
        out.update({"收盘_" + key: int(flag) for key, flag in zip(EVENTS, self.flags)})
        out["收盘_确认UTC毫秒"] = self.confirmed_ms
        return out

    def row(self):
        end = utc(self.confirmed_ms // 1000)
        return {"symbol": self.symbol, "minutes": self.minutes, "time": self.open_s,
                "K线开始UTC": utc(self.open_s), "收盘确认UTC": end, "收盘UTC": end,
                **self.fields()}


def _ema(x, prev, period):
    weight = 2.0 / (period + 1)
    return x if prev is None else weight * x + (1 - weight) * prev


def _classify(prev_fast, prev_hist, fast, slow, hist):
    # Compare as Pine floats (9 decimals). Do not round EMA or values for display here.
    pf, ph, f, s, h = (round(x, 9) for x in (prev_fast, prev_hist, fast, slow, hist))
    up, dn = ph <= 0 < h, ph >= 0 > h
    return (abs(h) > abs(ph),
            (up and s < 0, up and s >= 0, dn and s >= 0, dn and s < 0,
             pf <= 0 < f, pf >= 0 > f))


class CloseMACD:
    """One instance per feed. Explicit no-volume policy. Reject gaps and repeats."""
    def __init__(self, symbol, minutes, *, zero_volume="skip"):
        if symbol not in (SPOT, PERP):
            raise ValueError("use SPOT or PERP explicitly")
        if type(minutes) is not int or minutes <= 0 or 1440 % minutes:
            raise ValueError("use minute bars that align with UTC days")
        if zero_volume not in ("skip", "chart", "error"):
            raise ValueError("zero_volume: skip / chart / error")
        self.symbol = symbol
        self.minutes = minutes
        self.zero_volume = zero_volume
        self.count = self.skipped = 0
        self.next_open = None
        self._a = self._b = self._slow = self._fast = self._hist = None

    def update(self, bar: Bar, *, asof_ms: int) -> Optional[Point]:
        """No update before both a final bar and its right boundary. No future cache."""
        if (bar.symbol != self.symbol or type(bar.minutes) is not int or
                bar.minutes != self.minutes):
            raise ValueError("market or timeframe changed")
        if type(bar.open_s) is not int or bar.open_s < 0 or bar.open_s % (60 * self.minutes):
            raise ValueError("bar misaligned")
        if type(bar.closed) is not bool or type(asof_ms) is not int:
            raise TypeError("closed must be bool and asof_ms integer Unix ms")
        if not bar.closed or asof_ms < bar.end_ms:
            return None
        if self.next_open is not None and bar.open_s != self.next_open:
            raise ValueError("missing, duplicated or out-of-order bar")
        if (not math.isfinite(bar.volume) or bar.volume < 0 or
                not math.isfinite(bar.close) or bar.close <= 0):
            raise ValueError("invalid input")
        if bar.trades is not None and (type(bar.trades) is not int or bar.trades < 0
                                      or (bar.trades == 0) != (bar.volume == 0)):
            raise ValueError("volume and trade count inconsistent")
        if bar.volume == 0:
            if self.zero_volume == "error":
                raise ValueError("zero-volume row requires source check")
            if self.zero_volume == "skip":
                self.next_open = bar.end_ms // 1000
                self.skipped += 1
                return None
        a = _ema(bar.close, self._a, 34)
        b = _ema(bar.close, self._b, 55)
        fast = a - b
        slow = _ema(fast, self._slow, 21)
        hist = fast - slow
        point = None
        if self.count >= WARMUP:
            strength, flags = _classify(self._fast, self._hist, fast, slow, hist)
            point = Point(self.symbol, self.minutes, bar.open_s, fast, slow, hist, strength, flags)
        self._a, self._b, self._fast, self._slow, self._hist = a, b, fast, slow, hist
        self.count += 1
        self.next_open = bar.end_ms // 1000
        return point
