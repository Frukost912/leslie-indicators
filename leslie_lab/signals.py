"""Closed 5m bars only. TideTurn Trend Following V4.4 C + MACD V2.3, strategy specification 1.0.

Feed one continuous stream per instance, UTC open seconds. Calling step means the
bar has been confirmed at t+300. An entry is an instruction for later execution.
Neither fills nor the account can change this indicator's direction or history.
"""
import math
from collections import deque


def _ema(x, prev, length):
    a = 2.0 / (length + 1)
    return x if prev is None else a * x + (1 - a) * prev


def _gate(value, threshold):
    return (math.floor(abs(value) * 1e12 + .5)
            > math.floor(threshold * 1e12 + .5) + 10000)


def _candidate(c, y, r, prev_y, gap, closes):
    if prev_y is None or len(closes) < 89 or abs(gap) > 5:
        return 0
    s = 1 if gap > 0 else -1
    slope = (y - prev_y) / prev_y * 100
    if (s * (c - y) <= 0 or s * (y - r) <= 0 or s * slope < 0
            or not _gate((y - r) * 100 / r, .001) or not _gate(slope, .006)):
        return 0
    mean = math.fsum(closes) / 89
    mad = math.fsum(abs(p - mean) for p in closes) / 89
    return s if mad and s * (c - mean) / (.015 * mad) > -100 else 0


class _Higher:
    """Only complete UTC buckets count. Ignore zero-volume placeholders."""

    def __init__(self, minutes):
        self.seconds = minutes * 60
        self.start = self.last = None
        self.w = self.y = self.r = None
        self.count = 0
        self.band = None

    def push(self, t, c, volume):
        if t % self.seconds == 0:
            self.start, self.last = t, None
        if self.start is None:  # Stream began part way through a bucket.
            return
        if volume:
            self.last = c
        if t + 300 != self.start + self.seconds or self.last is None:
            return
        self.count += 1
        self.w = _ema(self.last, self.w, 144)
        self.y = _ema(self.last, self.y, 169)
        self.r = _ema(self.last, self.r, 233)
        if self.w > self.y > self.r:
            self.band = (1, self.y, self.w)
        elif self.w < self.y < self.r:
            self.band = (-1, self.w, self.y)
        else:
            self.band = None


def _reclaim(bands, s, h, l, c):
    """Touch a pre-existing pairwise overlap, close past its trend-side edge."""
    zones = [b for b in bands if b and b[0] == s]
    for i, (_, low, high) in enumerate(zones):
        for _, other_low, other_high in zones[:i]:
            a, b = max(low, other_low), min(high, other_high)
            if a <= b and h >= a and l <= b and (c > b if s > 0 else c < a):
                return True
    return False


class Signals:
    def __init__(self, mode='D'):
        if mode not in ('A', 'B', 'C', 'D', 'E'):
            raise ValueError('mode must be A, B, C, D or E')
        self.mode = mode
        self.next_t = None
        self.count = self.side = 0
        self.w = self.y = self.r = None
        self.closes = deque(maxlen=89)
        self.a = self.b = self.fast = self.slow = self.hist = None
        self.higher = [_Higher(m) for m in (15, 30, 60)] if mode == 'E' else []
        self.signal_ms = None
        self.waiting = self.was_outside = False

    def _macd(self, c):
        # Keep the V2.3 EMA update order and classify H separately from F,L.
        pf, ps, ph = self.fast, self.slow, self.hist
        self.a = _ema(c, self.a, 34)
        self.b = _ema(c, self.b, 55)
        self.fast = self.a - self.b
        self.slow = _ema(self.fast, ps, 21)
        self.hist = self.fast - self.slow
        if self.count < 600:
            return 0, None, None
        pf, ps, ph = round(pf, 9), round(ps, 9), round(ph, 9)
        f, slow, h = round(self.fast, 9), round(self.slow, 9), round(self.hist, 9)
        up, dn = ph <= 0 < h, ph >= 0 > h
        flags = (up and slow < 0, up and slow >= 0, dn and slow >= 0,
                 dn and slow < 0, pf <= 0 < f, pf >= 0 > f)
        aligned = (1 if f > slow > 0 and f > pf and slow > ps else
                   -1 if f < slow < 0 and f < pf and slow < ps else 0)
        return aligned, flags, abs(h) > abs(ph)

    def _decide(self, t, opened, candidate, h, l, c, pw, py, trend, macd, flags, ready):
        s = self.side
        if not ready or not s:
            self.signal_ms = None
            self.waiting = self.was_outside = False
            return '', 'warmup' if opened else ''
        if opened:  # Also replaces the old opportunity on a direct reversal.
            self.signal_ms = (t + 300) * 1000
            self.waiting, self.was_outside = True, False
        if not self.waiting:
            return '', ''
        if s * (c - self.r) < 0:
            self.waiting = False
            return '', 'red_cancel'
        pullback = (self.was_outside and l <= max(pw, py) and h >= min(pw, py)
                    and s * (c - self.w) > 0)
        self.was_outside |= s * (c - self.w) > 0
        triangle = flags[1] if s == 1 else flags[3]
        reason = 'direct' if opened else 'triangle' if triangle else 'pullback'
        blocked = ''
        if candidate != s:
            blocked = 'candidate'
        elif self.mode != 'A' and trend != s:
            blocked = 'trend'
        elif self.mode in ('C', 'D', 'E') and macd != s:
            blocked = 'macd'
        elif not (opened or triangle or pullback):
            blocked = 'wait'
        elif self.mode == 'E' and not _reclaim((b.band for b in self.higher), s, h, l, c):
            blocked = 'overlap'
        # A-C only inspect fresh signals. D/E allow at most one instruction;
        # a later rejection or expiry cannot revive an already submitted ID.
        self.waiting = bool(blocked) and self.mode in ('D', 'E')
        return ('' if blocked else reason), blocked

    def step(self, t, o, h, l, c, v, allow):
        """Return confirmed raw events and at most one order request. No fills."""
        if (type(t) is not int or t < 0 or t % 300 or
                (self.next_t is not None and t != self.next_t)):
            raise ValueError('expected consecutive 5m UTC open seconds')
        if not (math.isfinite(v) and v >= 0 and math.isfinite(h)
                and 0 < l <= o <= h and l <= c <= h):
            raise ValueError('invalid OHLCV')
        self.next_t = t + 300
        pw, py, pr = self.w, self.y, self.r
        opened = end = candidate = trend = macd = 0
        flags = stronger = None
        reason = blocked = ''
        if not allow:
            self.signal_ms = None
            self.waiting = self.was_outside = False
        if v:
            self.w = _ema(c, pw, 144)
            self.y = c if py is None else py + (c - py) * 2 / 170
            self.r = c if pr is None else pr + (c - pr) * 2 / 234
            self.closes.append(c)
            gap = (c - self.r) * 100 / self.r
            candidate = _candidate(c, self.y, self.r, py, gap, self.closes)
            if self.side and self.side * gap <= -.17:
                end, self.side = self.side, 0
            if not self.side and candidate:
                opened = self.side = candidate
            macd, flags, stronger = self._macd(c)
            if pw is not None:
                if c > self.w > self.y > self.r and self.w > pw and self.y > py and self.r > pr:
                    trend = 1
                elif c < self.w < self.y < self.r and self.w < pw and self.y < py and self.r < pr:
                    trend = -1
            ready = allow and self.count >= 5000 and all(b.count >= 600 for b in self.higher)
            reason, blocked = self._decide(t, opened, candidate, h, l, c, pw, py,
                                           trend, macd, flags, ready)
            self.count += 1
        # Never judge this bar's intrabar touches against a zone born at its close.
        for series in self.higher:
            series.push(t, c, v)
        return dict(enter=self.side if reason else 0, end=end, opened=opened,
                    side=self.side, red=self.r, prior_red=pr, reason=reason,
                    signal_ms=self.signal_ms, blocked=blocked, candidate=candidate,
                    trend=trend, macd=macd, flags=flags, stronger=stronger,
                    fast=self.fast if flags else None, slow=self.slow if flags else None,
                    hist=self.hist if flags else None)
