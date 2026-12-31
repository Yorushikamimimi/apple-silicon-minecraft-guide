"""Recompute the published BMC4 curves offline with Python 3.9+.

Only numeric samples are used. No Java, JavaScript execution or game files.
"""
import gzip
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
NS = 1_000_000_000
DURATIONS = {'explore': 210, 'return': 210, 'turn': 30}
ORDER = ('A1', 'B1', 'B2', 'A2')
LEGACY = ('native', 'ggtu', 'fsr')
SHORT = ('native', 'ggtu80', 'fsr80', 'ggtu85', 'fsr85', 'ggtu90', 'fsr90')


def check(ok, message):
    if not ok:
        raise ValueError(message)


def data(path, variable):
    """The three bundled assignments are numeric tables, never executable input."""
    prefix = 'window.' + variable + ' = '
    text = path.read_text('utf-8').split(prefix, 1)[1].rstrip().rstrip(';')
    if variable == 'BMC_DATA':  # Original table predates the JSON exporter.
        text = re.sub(r'\b([a-z][a-z0-9]*):', r'"\1":', text)
        text = re.sub(r',\s*([}\]])', r'\1', text)
    return json.loads(text)


def power(segment):
    # [new samples, sum in mW] between adjacent counter updates in this leg.
    updates = segment['updates']
    check(all(type(n) is int and n > 0 and type(mw) is int and mw > 0
              for n, mw in updates), 'invalid power increments')
    count = sum(n for n, _ in updates)
    return (round(sum(mw for _, mw in updates)/count/1000, 2), count) if count else (None, 0)


def score(parts):
    frames = [dt for part in parts for dt in part['ns']]
    n = len(frames)
    p99 = sorted(frames)[(99*n-1)//100]
    readings = [power(p) for p in parts]
    count = sum(size for _, size in readings)
    watts = sum(w*size for w,size in readings if size)
    return dict(fps=round(n*NS/sum(frames), 2), low1=round(NS/p99, 2),
                gt50=sum(dt > 50_000_000 for dt in frames),
                load_w=round(watts/count, 2) if count else None)


def trend(frames, seconds):
    buckets = seconds//5
    elapsed = sum(frames)
    totals, counts = [0]*buckets, [0]*buckets
    t = 0
    for dt in frames:
        index = t*buckets//elapsed
        totals[index] += dt
        counts[index] += 1
        t += dt
    check(all(counts), 'empty curve interval')
    return [round(n*NS/s, 2) for n,s in zip(counts, totals)]


def same(actual, reference, context):
    # bool, null and zero are distinct measurements.
    check(json.dumps(actual, sort_keys=True, allow_nan=False) ==
          json.dumps(reference, sort_keys=True, allow_nan=False), 'mismatch: '+context)


def verify(page=HERE):
    with gzip.open(page/'samples.json.gz', 'rt', encoding='utf-8') as f:
        runs = json.load(f)
    expected = {}
    for file, variable, order in [('measurements.js', 'BMC_DATA', LEGACY),
                                  ('scales.js', 'BMC_SCALES', SHORT)]:
        table = data(page/file, variable)
        check(set(table) == set(order), 'missing or extra setting')
        for key in order:
            entry = table[key]
            expected[entry['id']] = entry
    long_runs = data(page/'long-runs.js', 'BMC4_BUILTIN')['runs']
    check([r['id'] for r in long_runs] == list(ORDER), 'long test order changed')
    check(len(expected) == 10 and set(runs) == set(expected) | set(ORDER), 'wrong run IDs')
    n = segments = bins = 0
    for tag, parts in runs.items():
        legacy = tag not in ORDER and not tag.startswith('fly-')
        legs = list(DURATIONS)[:2 if legacy else 3]
        names = ([f'lap{i}_{leg}' for i in range(1,7) for leg in legs]
                 if tag in ORDER else legs)
        check(list(parts) == names, tag+' segment order')
        for name, part in parts.items():
            seconds = DURATIONS[name.split('_')[-1]]
            frames = part['ns']
            check(all(type(v) is int and v > 0 for v in frames)
                  and abs(sum(frames)/NS - seconds) < 0.5, tag+' duration or intervals')
            segments += 1
            n += len(frames)
            if tag in ORDER:
                continue
            row = score([part])
            curve = trend(frames, seconds)
            bins += len(curve)
            result = dict(fps=row['fps'], low=row['low1'], trend=curve,
                          gt33=sum(dt*30 > NS for dt in frames), watts=row['load_w'])
            if legacy:
                mw = part['mw']
                check(mw and all(type(v) is int and v > 0 for v in mw), 'invalid legacy power')
                result['watts'] = round(sum(mw)/len(mw)/1000, 2)
            else:
                result['gt50'] = row['gt50']
            same(result, expected[tag][name], tag+' '+name)
    for row in long_runs:
        tag = row['id']
        parts = list(runs[tag].values())
        same([score(parts[i:i+3]) for i in range(0,18,3)], row['laps'], tag+' laps')
        same(score(parts), row['overall'], tag+' overall')
    return n, segments, bins, long_runs


if __name__ == '__main__':
    intervals, segments, bins, rows = verify()
    print(f'OK: {intervals:,} intervals, {segments} segments, {bins} short curve points, 24 laps')
    for row in rows:
        tag = row['id']
        print(tag, 'swap affected' if tag.endswith('1') else 'reference', row['overall'])
