"""Does it still hold? Bengen (1994) 4% rule, frozen as published, on retirements that started after his data.
Finance Errata, 13 Dec 2026. Public Shiller monthly file (S&P Composite price, dividends, CPI, long rate):
https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv (we used sha256 fbc16004...cf1d).
Proxies (Bengen used the proprietary Ibbotson SBBI data): stocks = S&P monthly average price + dividend/12,
compounded Dec to Dec; CPI = Shiller CPI, Dec to Dec; bonds = 5-year par bond rebuilt from Shiller's long rate.
First payment = 4% of the starting balance, raised each year by CPI (the paper's conclusion wording);
50% S&P 500 / 50% 5-year Treasury proxy, rebalanced yearly; year-end payments.
Run: python3 -I bengen_still_holds.py shiller_sp500.csv"""
import csv, sys

def load(path):
    rows = [r for r in csv.DictReader(open(path)) if r["Dividend"]]
    return rows

def annual_series(rows):
    m = {r["Date"][:7]: r for r in rows}
    years = sorted({int(k[:4]) for k in m})
    stock, cpi, bond = {}, {}, {}
    for y in years:
        if f"{y-1}-12" not in m or f"{y}-12" not in m: continue
        g = 1.0
        for mo in range(1, 13):
            prev = m[f"{y-1}-12"] if mo == 1 else m[f"{y}-{mo-1:02d}"]
            cur = m[f"{y}-{mo:02d}"]
            g *= (float(cur["SP500"]) + float(cur["Dividend"]) / 12) / float(prev["SP500"])
        stock[y] = g - 1
        cpi[y] = float(m[f"{y}-12"]["Consumer Price Index"]) / float(m[f"{y-1}-12"]["Consumer Price Index"]) - 1
        y0 = float(m[f"{y-1}-12"]["Long Interest Rate"]) / 100
        y1 = float(m[f"{y}-12"]["Long Interest Rate"]) / 100
        # buy 5y par bond (annual coupon y0), sell a year later as 4y bond at yield y1
        price = sum(y0 / (1 + y1) ** k for k in range(1, 5)) + 1 / (1 + y1) ** 4
        bond[y] = y0 + price - 1
    return stock, cpi, bond

def life(start, rate, w_stock, S, I, B, first="A", last_year=None, cap=50, lag=False):
    """Full inflation-adjusted year-end payments made before money runs out.
    first='A': W1 = rate*(1+i1) (Appendix p.179); 'B': W1 = rate (conclusion wording).
    lag=True: indexes each payment by the prior year's inflation instead.
    Returns (years, status) status in {'capped','failed','unresolved'}."""
    bal, w = 1.0, None
    for k in range(cap):
        y = start + k
        if last_year is not None and y > last_year or y not in S:
            return k, "unresolved"
        r = w_stock * S[y] + (1 - w_stock) * B[y]
        infl = I.get(y - 1, 0) if lag else I[y]
        if w is None:
            w = rate * (1 + infl) if first == "A" else rate
        else:
            w *= 1 + infl
        bal = bal * (1 + r)
        if bal < w:
            return k, "failed"
        bal -= w
    return cap, "capped"

S, I, B = annual_series(load(sys.argv[1]))
last = max(y for y in S)
print('Last complete calendar year in the data:', last)

def path(start, rate, ws, years=30):
    bal, w = 1.0, rate
    for k in range(years):
        y = start + k
        if k: w *= 1 + I[y]
        bal = bal * (1 + ws * S[y] + (1 - ws) * B[y])
        if bal < w: return None
        bal -= w
    cpi = 1.0
    for k in range(years): cpi *= 1 + I[start + k]
    return bal / cpi  # real ending balance, as a multiple of the starting balance

def safemax(start, ws, years=30):
    lo, hi = 0.0, 0.2
    for _ in range(50):
        m = (lo + hi) / 2
        if path(start, m, ws, years) is None: hi = m
        else: lo = m
    return lo

for ws in (0.5, 0.75):
    print(f'\n=== {int(ws*100)}% stocks ===')
    orig = range(1926, 1977)
    L = {s: life(s, 0.04, ws, S, I, B, 'B')[0] for s in orig}
    mn = min(L.values())
    print(f'Original starts 1926-1976, realized history: shortest life {mn} years ({[s for s in orig if L[s]==mn]}); 1966 = {L[1966]}')
    sm = {s: safemax(s, ws) for s in orig if s + 29 <= last}
    w = min(sm, key=sm.get)
    print(f'  highest rate lasting 30 years for every 1926-{max(sm)} start: {100*sm[w]:.2f}% (worst start {w})')
    new = [s for s in range(1977, last - 28)]
    print(f'Later starts {new[0]}-{new[-1]} (30 full years observed):')
    res = {s: path(s, 0.04, ws) for s in new}
    fails = [s for s in new if res[s] is None]
    print('  failures within 30 years:', fails or 'none')
    ok = {s: v for s, v in res.items() if v is not None}
    lo = min(ok, key=ok.get)
    print(f'  lowest real ending balance: {ok[lo]:.2f} x start ({lo}); median {sorted(ok.values())[len(ok)//2]:.2f}')
    smn = {s: safemax(s, ws) for s in new}
    w2 = min(smn, key=smn.get)
    print(f'  highest rate lasting 30 years for every later start: {100*smn[w2]:.2f}% (worst start {w2})')
    print('  per start (real end balance at 4%, safemax):', {s: (round(res[s], 2) if res[s] else 'fail', round(100*smn[s], 2)) for s in new})
    part = [s for s in range(last - 28, 2001)]
    st = {s: life(s, 0.04, ws, S, I, B, 'B', last_year=last) for s in part}
    print(f'  starts {part[0]}-{part[-1]} (fewer than 30 years observed so far): failed so far:', [s for s in part if st[s][1]=='failed'] or 'none')
    for s in part:
        bal, wd = 1.0, 0.04
        for k in range(last - s + 1):
            y = s + k
            if k: wd *= 1 + I[y]
            bal = bal * (1 + ws*S[y] + (1-ws)*B[y]) - wd
        print(f'    {s}: {last-s+1} years observed, balance at end {last} = {bal:.2f} x start (nominal), current payment {wd:.3f}, covers {bal/wd:.1f} more payments at today\'s level')
