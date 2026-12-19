"""Verify a local replay against the published summary and regenerate the comparison."""
import hashlib
import csv
import json
import math
import sys
from pathlib import Path
from html import escape

ROOT = Path(__file__).resolve().parent
TABLE = ROOT / "summary.csv"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def extract(path):
    data = json.loads(path.read_text())
    require(data['days'] == 1827 and data['event_site_days'] == 193, 'Holdout changed')
    rows = []
    for x in data['results']:
        if x['capacity'] != 2 or x['policy'] not in ('monthly','lag_bin','no_action'):
            continue
        value = (193 - x['hits'] + x['starts'] * x['cost_ratio']) / (4 * data['days'])
        require(math.isclose(value, x['mean_loss_per_site_day']), 'Cost arithmetic')
        label = {'monthly':'Monthly', 'lag_bin':'Lag rule', 'no_action':'No action'}[x['policy']]
        rows.append((f"{label}  /  {x['cost_ratio']:.2f}", value * 1000))
    return rows


MEASURE = 'Four USGS gauges | Simulated loss per 1,000 gauge-days, two response slots'


def render(rows):
    height = len(rows)*41 + 82
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 {height}" width="860" height="{height}" role="img">',
           f'<title>{escape(MEASURE)}</title>',
           '<rect width="100%" height="100%" rx="10" fill="#f2f7fa"/>',
           '<g font-family="Arial, sans-serif" fill="#10304b" font-size="16">',
           f'<text x="22" y="34" font-size="18" font-weight="bold">{escape(MEASURE)}</text>']
    scale = 486 / max(value for _, value in rows)
    for i, (label, value) in enumerate(rows):
        y = 60 + 41*i
        color = '#146c73' if i%2 == 0 else '#265487'
        svg += [f'<text x="22" y="{y+16}">{escape(label)}</text>',
                f'<rect x="262" y="{y}" width="{scale*value:.3f}" height="21" rx="3" fill="{color}"/>',
                f'<text x="831" y="{y+16}" text-anchor="end" font-weight="bold">{value:.2f}</text>']
    return '\n'.join(svg+['</g></svg>',''])


if __name__ == '__main__':
    require(hashlib.sha256(TABLE.read_bytes()).hexdigest() == "1f7471b54c113e0ddf45f5da3e16f4ba251d7c2feb46d822d6ec9d747ea0cc52", "Summary checksum mismatch")
    with TABLE.open() as f:
        rows = [(x['comparison'], float(x['value'])) for x in csv.DictReader(f)]
    require(len(dict(rows)) == len(rows) and all(math.isfinite(v) and v >= 0 for _,v in rows), 'Invalid table')
    if len(sys.argv) > 1:
        actual = extract(Path(sys.argv[1]))
        require(len(rows) == len(actual), 'Different number of rows')
        for (key, n), (name, val) in zip(rows, actual):
            require(key == name and math.isclose(n, val, abs_tol=1e-7), key)
        print('Replay agrees with the reference summary')
    (ROOT/'comparison.svg').write_text(render(rows), encoding='utf8')
