"""Run with Python 3.9+ to recompute FPS from relative nanosecond timestamps."""
import csv
import gzip
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def metrics(stamps):
    dt = [b - a for a, b in zip(stamps, stamps[1:])]
    if not dt or min(dt) <= 0 or abs(sum(dt) / 1e9 - 30) > 0.4:
        raise ValueError("Invalid timestamp order or coverage")
    dt.sort()
    def low(q):
        return 1e9 / dt[math.ceil(q * len(dt)) - 1]

    return (len(dt), len(dt) * 1e9 / sum(dt), low(.99), low(.999),
            sum(v * 60 > 10**9 for v in dt), sum(v * 30 > 10**9 for v in dt),
            max(dt) / 1e6)


def replay(filename, groups):
    with gzip.open(ROOT / filename, "rt") as f:
        rows = csv.reader(f)
        for name, count in groups:
            results = []
            for i in range(1, count + 1):
                group, number, *stamps = next(rows)
                if (group, int(number)) != (name, i):
                    raise ValueError(f"Expected {name} round {i}")
                result = metrics(list(map(int, stamps)))
                results.append(result)
                print(group, i, *(round(v, 2) for v in result), sep=',')
            if count == 3:
                print(name, "median", *(statistics.median(round(v, 2) for v in col)
                                       for col in zip(*results)), sep=',')
        if next(rows, None) is not None:
            raise ValueError("Unexpected extra rounds")


if __name__ == "__main__":
    print("group,round,intervals,fps,low1,low0.1,over16.67,over33.33,max_ms")
    replay("frames.csv.gz", [('vulkan', 3), ('iris', 3), ('pm', 3), ('pmfx', 3),
                            ('daily', 4)])
    replay("endurance.csv.gz", [('endurance', 30)])
