import re
import csv
from collections import defaultdict

CANONICAL = ['Sales-US', 'Mktg-US', 'Ops-EU', 'RnD', 'G&A']
CANONICAL_SET = set(CANONICAL)


def _norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


_ALIAS = {}


def _reg(canonical, *aliases):
    for a in aliases:
        _ALIAS[_norm(a)] = canonical


_reg('Sales-US', 'Sales-US', 'Sales US', 'Sales_US', 'SalesUS', 'SalesUSA',
     'Sales-America', 'Sales United States', 'Sales Dept', 'Sales')
_reg('Mktg-US', 'Mktg-US', 'Marketing-US', 'Marketing US', 'Marketing_US',
     'MarketingUS', 'MarketingUSA', 'Mktg_US', 'MktgUS', 'Marketing', 'Mktg')
_reg('Ops-EU', 'Ops-EU', 'Operations-EU', 'Operations EU', 'Operations_EU',
     'Ops_EU', 'OpsEU', 'OperationsEurope', 'Ops-Europe', 'Operations-Europe',
     'Operations')
_reg('RnD', 'RnD', 'R&D', 'R and D', 'R-and-D', 'R_and_D', 'RnD',
     'Research and Development', 'Research-Development', 'Research_Development',
     'Research & Development', 'Research')
_reg('G&A', 'G&A', 'G and A', 'G-and-A', 'G_and_A', 'GA', 'GeneralAdmin',
     'General and Administrative', 'General & Admin', 'General & Administrative',
     'GNA', 'G/A', 'GenAdmin', 'Admin')


def canonicalize(cc):
    if cc in CANONICAL_SET:
        return cc
    key = _norm(cc)
    if key in _ALIAS:
        return _ALIAS[key]
    for canon in CANONICAL:
        if _norm(canon) == key:
            return canon
    nkey = key.replace('and', '&').replace('marketing', 'mktg')
    if nkey in _ALIAS:
        return _ALIAS[nkey]
    raise ValueError(f"Cannot canonicalize cost center: {cc!r}")


def _scale(colname):
    if colname == 'amount_usd':
        return 1.0
    m = re.fullmatch(r'amount_usd(.*)', colname)
    if not m:
        raise ValueError(f"Unexpected amount column name: {colname!r}")
    suffix = m.group(1)
    table = {'': 1.0, '000': 1000.0, 'K': 1000.0, 'k': 1000.0,
             'M': 1_000_000.0, 'm': 1_000_000.0, 'MM': 1_000_000.0}
    if suffix not in table:
        raise ValueError(f"Unknown amount suffix: {suffix!r} (column {colname!r})")
    return table[suffix]


def _amount_col(header):
    for c in header:
        if c.startswith('amount_usd'):
            return c
    raise ValueError(f"No amount_usd* column found in header: {header}")


def load(path):
    with open(path, newline='') as fh:
        reader = csv.reader(fh)
        header = next(reader)
        idx = {name: i for i, name in enumerate(header)}
        amt_col = _amount_col(header)
        scale = _scale(amt_col)
        ai = idx[amt_col]
        ci, aci, pi = idx['cost_center'], idx['account'], idx['period']
        agg = defaultdict(float)
        for row in reader:
            if not row:
                continue
            cc = canonicalize(row[ci].strip())
            account = row[aci].strip()
            period = row[pi].strip()
            try:
                val = float(row[ai])
            except ValueError:
                continue
            agg[(cc, account, period)] += val * scale
    return agg


def to_int_or_float(x):
    if x == int(x):
        return int(x)
    return x


def main():
    gl = load('gl.csv')
    plan = load('plan.csv')
    keys = sorted(set(gl) | set(plan))
    with open('variance.csv', 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['cost_center', 'account', 'period', 'gl_amount',
                    'plan_amount', 'variance'])
        for (cc, account, period) in keys:
            g = gl.get((cc, account, period), 0.0)
            p = plan.get((cc, account, period), 0.0)
            v = g - p
            w.writerow([cc, account, period, to_int_or_float(g),
                        to_int_or_float(p), to_int_or_float(v)])
    print(f"Wrote {len(keys)} rows to variance.csv")


if __name__ == '__main__':
    main()
