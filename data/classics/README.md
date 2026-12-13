# Does it still hold? Scripts and data

Code and inputs behind https://financeerrata.org/classics.html. Not investment advice.

| File | What it is |
| --- | --- |
| `bengen_still_holds.py` | Bengen (1994) 4% rule, frozen as published, on retirements starting 1926–2000. Run: `python3 -I bengen_still_holds.py shiller.csv` |
| `bxm_still_holds.py` | Whaley (2002) BXM vs S&P 500, original window and after publication. Run: `python3 -I bxm_still_holds.py data/classics` (needs `shiller_sp500.csv` in the same folder) |
| `output_*.txt` | Full output of each script as run on 13 Dec 2026 (Python 3.13, pandas 3.1, numpy 2.5). |

## Inputs

- Shiller monthly S&P data (not stored here; save it as `shiller_sp500.csv`): https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv, the copy we used has SHA-256 `fbc16004c823bea62372940ca733ead0a84a1f24d8a55862ef059f63551ecf1d` (fetched 12 Dec 2026).
- `BXM_monthend.txt`, `SPX_monthend.txt`: month-end closes extracted from Cboe's daily history files, https://cdn.cboe.com/api/global/us_indices/daily_prices/BXM_History.csv and SPX_History.csv (fetched 12 Dec 2026). The SPX file also gave `SPX_monthend_1986_2002.txt`.
- `BXM_archive_monthend_1986_2003.txt`: month-end closes from Cboe's former BXM archive file as saved by the Internet Archive on 31 Dec 2016, https://web.archive.org/web/20161231192946/http://www.cboe.com/publish/scheduledtask/mktdata/datahouse/bxmarchive.csv. Used through March 2002 only; Cboe later restated May 2002 to February 2003, so the current file is used from April 2002.

Format of the month-end files: `YYYYMMDD:close` separated by spaces. SHA-256 of the files as committed is in `SHA256SUMS`.
