"""One synthetic price step. No feed, keys, network or orders."""
from macd import Bar, CloseMACD, SPOT, WARMUP, utc


def step_example():
    stream = CloseMACD(SPOT, minutes=1)
    start = 1704067200  # 2024-01-01 00:00 UTC
    for i in range(WARMUP + 1):
        price = 1800.0 if i < WARMUP else 1801.0
        bar = Bar(SPOT, 1, start + i * 60, price, 1.0, True)
        point = stream.update(bar, asof_ms=bar.end_ms)
        if point is not None:
            yield point


if __name__ == "__main__":
    for point in step_example():
        print(utc(point.confirmed_ms // 1000), "UTC")
        print(f"fast={point.fast:.6f}  slow={point.slow:.6f}  hist={point.hist:.6f}")
        print(" | ".join(point.events))
