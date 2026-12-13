"""Does it still hold? Whaley (2002): BXM vs S&P 500. Finance Errata, 13 Dec 2026.
Data (public): Cboe BXM month-end closes, archived file 1986-2003 (Internet Archive snapshot of Cboe's
historical BXM file, 31 Dec 2016) used through Mar 2002, current Cboe BXM file from Apr 2002;
Cboe SPX month-end closes; S&P 500 total return = SPX month-end change + Shiller monthly dividend/12
over the prior close (Shiller data file sha256 fbc16004...cf1d). Total returns, no risk-free rate.
Run: python3 -I bxm_still_holds.py <data dir>"""
import sys, os, numpy as np, pandas as pd
H = sys.argv[1] if len(sys.argv) > 1 else '.'
def lv(f):
    t = open(os.path.join(H, f)).read().split()
    s = pd.Series({pd.Timestamp(x.split(':')[0]): float(x.split(':')[1]) for x in t}).sort_index()
    s.index = s.index.to_period('M'); return s[~s.index.duplicated(keep='last')]
ba, bc = lv('BXM_archive_monthend_1986_2003.txt'), lv('BXM_monthend.txt')
sa, sc = lv('SPX_monthend_1986_2002.txt'), lv('SPX_monthend.txt')
print('Mar 2002 BXM archive vs current:', ba[pd.Period('2002-03','M')], bc[pd.Period('2002-03','M')])
print('SPX archive last month', sa.index[-1], 'current first month', sc.index[0])
cut = pd.Period('2002-03', 'M')
bxm = pd.concat([ba[ba.index <= cut], bc[bc.index > cut]])
spx = pd.concat([sa[sa.index < sc.index[0]], sc])  # archive SPX ends before Mar 2002; current file from Mar 2002
sh = pd.read_csv(os.path.join(H, 'shiller_sp500.csv'), parse_dates=['Date']).set_index('Date')
div = sh['Dividend']; div.index = div.index.to_period('M')
last_div = div.dropna().index[-1]
div = div.reindex(spx.index).ffill()
R = pd.DataFrame({'S&P 500 TR': (spx + div / 12) / spx.shift(1) - 1, 'BXM': bxm.pct_change()}).dropna()
R = R[R.index <= pd.Period('2026-11', 'M')]
print('Shiller dividends last observed:', last_div, '(carried forward after that)')
def st(x):
    w = (1 + x).cumprod(); dd = (w / w.cummax() - 1).min()
    return dict(months=len(x), mean_m=100 * x.mean(), sd_m=100 * x.std(), geo_ann=100 * ((1 + x).prod() ** (12 / len(x)) - 1),
                vol_ann=100 * x.std() * np.sqrt(12), max_dd=100 * dd)
def show(lab, a, b):
    w = R.loc[pd.Period(a, 'M'):pd.Period(b, 'M')]
    print(f'\n{lab}: {w.index[0]} to {w.index[-1]}')
    out = {}
    for c in R.columns:
        s = st(w[c]); out[c] = s
        print(f"  {c:11s} n={s['months']}  mean/month {s['mean_m']:.3f}%  sd/month {s['sd_m']:.3f}%  "
              f"compound/yr {s['geo_ann']:.2f}%  vol/yr {s['vol_ann']:.2f}%  max drawdown {s['max_dd']:.1f}%")
    b_, s_ = out['BXM'], out['S&P 500 TR']
    print(f"  BXM minus S&P compound/yr {b_['geo_ann'] - s_['geo_ann']:+.2f} pts; BXM vol / S&P vol {b_['vol_ann'] / s_['vol_ann']:.2f}; "
          f"return/vol BXM {b_['geo_ann'] / b_['vol_ann']:.2f} vs S&P {s_['geo_ann'] / s_['vol_ann']:.2f}")
    g = (1 + w).prod(); print(f"  growth of $1: BXM {g['BXM']:.2f}, S&P TR {g['S&P 500 TR']:.2f}")
show('Original window (Whaley 2002), returns Jun 1988-Dec 2001', '1988-06', '2001-12')
show('Original window, returns Jul 1988-Dec 2001', '1988-07', '2001-12')
show('After publication, Jan 2002-Nov 2026', '2002-01', '2026-11')
show('After publication, complete years 2002-2025', '2002-01', '2025-12')
print('\nCalendar years BXM beat S&P TR, 2002-2025:')
yr = (1 + R).groupby(R.index.year).prod() - 1
yr = yr.loc[2002:2025]
print('  ', int((yr['BXM'] > yr['S&P 500 TR']).sum()), 'of', len(yr), ':', [y for y in yr.index if yr.loc[y, 'BXM'] > yr.loc[y, 'S&P 500 TR']])
