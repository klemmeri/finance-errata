"""Build the Finance Errata site from the data files.

Writes: entries/<id>.html and entries.json (from data/register_rows.json and data/custom_entries.json),
checked.html, topics/*.html, updates.html, site-updates.xml, feed.xml, and every hand-written page in
pages/ wrapped in the shared header and footer (tools/head.html, tools/foot.html).

Run from anywhere:  python3 tools/build.py   (then python3 tools/sitemap.py, which also runs canonical.py)

Register rows (data/register_rows.json) are documented in data/SCHEMA.md.
"""
import json, re, html, pathlib, os
from urllib.parse import quote as _q
from email.utils import format_datetime as _fd
from datetime import datetime as _dt, timezone as _tz, date as _date

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE = "https://financeerrata.org"
NAME = "Finance Errata"
rows = json.load(open(ROOT / "data/register_rows.json"))
CUSTOM = json.load(open(ROOT / "data/custom_entries.json"))
ABOUT = json.load(open(ROOT / "data/about.json"))
DISPUTES = json.load(open(ROOT / "data/disputes.json"))  # our own summary of what the authors dispute (permission on file)
TOP = json.load(open(ROOT / "data/topics.json"))
CK = json.load(open(ROOT / "data/checked.json"))

e = html.escape
HEAD = open(ROOT / "tools/head.html").read()
FOOT = open(ROOT / "tools/foot.html").read()
GISCUS = open(ROOT / "tools/giscus.html").read()
if 'data-repo-id="TODO"' in GISCUS:
    # Discussions are not set up yet: show a plain note instead of a broken comment box.
    import re as _re
    GISCUS = _re.sub(r'<!-- GISCUS:.*?</script>', '', GISCUS, flags=_re.S)
    GISCUS = _re.sub(r'<p class="meta"[^>]*>.*?</p>', '<p class="meta" style="display:block">Public comments are not open yet. Until they are, questions, comments and author replies are welcome through <a href="/report.html">Write to us</a>.</p>', GISCUS, count=1, flags=_re.S)


def page(title, desc, body):
    return (HEAD.replace("%TITLE%", e(title)).replace("%DESC%", e(desc))
            + '\n<main><div class="wrap">\n' + body + "\n</div></main>\n" + FOOT)


PAPER_TYPE = {"journal": "Journal paper", "working": "Working paper"}
DATA_USED = {"original": "The paper's own data or code", "stand-in": "Public stand-in data"}
CONFLICT_NOTE = ("Conflict of interest: the maintainer writes books on covered calls, option income and tax-aware "
                 "retirement income, and runs a free strategy simulator. This paper was checked by the same process as every "
                 "other. See <a href=\"/policies.html#conflicts\">Conflicts of interest</a>.")


def status(r):
    """Short status code (for filters) and label. Outcomes: Reported, Acknowledged, Disputed, Fixed..., Withdrawn."""
    o = r.get("outcome", "Reported")
    if o.startswith("Fixed"):
        return "fixed", o
    if o == "Withdrawn":
        return "withdrawn", "Withdrawn"
    if o in ("Acknowledged", "Confirmed"):
        return "acknowledged", o
    if o == "Disputed":
        return "disputed", "Disputed"
    return "reported", "Open"


def status_text(label):
    m = re.match(r"Fixed \((.+)\)", label)
    if m:
        return f"Corrected by the authors ({m.group(1)})"
    return {
        "Fixed": "Corrected by the authors",
        "Acknowledged": "Acknowledged by the authors",
        "Confirmed": "Confirmed by the authors",
        "Disputed": "Disputed by the authors",
        "Withdrawn": "Withdrawn by us (see the entry)",
        "Reported (open)": "Sent to the authors, still open",
    }.get(label, label)


def sig(r):
    t = r["S"] + r["R"] + r["C"]
    if t < 3:
        raise SystemExit(f"Row {r['row']} scores {t}/6. Findings below Medium (3) are not recorded; "
                         "count the paper in data/checked.json instead.")
    return ("High" if t >= 5 else "Medium"), t


def slug(s):
    s = re.sub(r"\(.*?\)", "", s).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return "-".join(s.split("-")[:6])


DOI_RE = re.compile(r"10\.\d{4,9}/[^\s,;()\[\]<>\"']+")


def find_dois(r):
    text = " ".join(str(r.get(k) or "") for k in ("target_doi", "doi", "target", "found", "reported", "link", "verdict"))
    out = []
    for d in DOI_RE.findall(text):
        d = d.rstrip(".").lower()
        if d not in out:
            out.append(d)
    return out


def fix_rows(f):
    if not f:
        return ""
    return (f'<tr><th>Corrected on</th><td>{e(f["date"])}</td></tr>'
            f'<tr><th>Corrected in</th><td><a href="{e(f["fixed_in_url"])}">{e(f["fixed_in"])}</a></td></tr>')


def respond_box(target):
    url = "/report.html?kind=response&entry=" + _q(target, safe="")
    return ('<section class="respond" id="respond"><h2>Authors: respond or object</h2>'
            '<p>If you are an author of this paper and you disagree with this finding, or think we have misread something, '
            f'<a href="{url}">send us your response</a>. We review every response promptly. If it shows our finding is wrong, '
            'we correct or withdraw the entry openly (see <a href="/policies.html#corrections">Corrections</a>). '
            'If you would like your response shown on this page, it is published unedited, with or without your name as you prefer, '
            'and never without your permission. You can also reply publicly in the discussion below.</p></section>')


# ---------------------------------------------------------------- register entries
os.makedirs(ROOT / "entries", exist_ok=True)
entries, seen = [], set()
for r in rows:
    sid = slug(r["target"])
    while sid in seen:
        sid += "-2"
    seen.add(sid)
    st, label = status(r)
    cls, tot = sig(r)
    ptype = PAPER_TYPE[r["paper_type"]]
    dused = DATA_USED[r["data_used"]]
    conflict = bool(r.get("conflict"))
    entries.append(dict(id=sid, title=r["target"], target=r["target"], type=r["paper_type"], paper_type=ptype,
                        data_used=r["data_used"], conflict=conflict, status=st, status_label=label,
                        status_text=status_text(label), significance=cls, reported=r["sd"], updated=r.get("updated", r["sd"]),
                        summary=r["found"], verdict=r.get("verdict", ""), about=ABOUT.get(str(r["row"]), ""),
                        dispute=DISPUTES.get(str(r["row"]), ""), fixed=(r.get("fix") or {}).get("date", ""),
                        target_doi=(r.get("target_doi") or "").lower(), dois=find_dois(r)))
    links = []
    if r.get("link"):
        links.append(f'<a href="{e(r["link"])}">{e(r["link"])}</a>')
    if r.get("target_doi"):
        links.append(f'Discuss this DOI: <a href="/doi.html?doi={e(r["target_doi"])}">doi:{e(r["target_doi"])}</a>')
    if r.get("doi"):
        links.append(f'Our write-up and code: <a href="https://doi.org/{e(r["doi"])}">doi:{e(r["doi"])}</a>')
    scores = (f'<tr><th>Significance</th><td><strong>{cls}</strong> (Severity {r["S"]} · Reach {r["R"]} · '
              f'Confidence {r["C"]} = {tot} of 6)<div class="meta" style="margin-top:4px">Basis: {e(r["basis"])}</div></td></tr>')
    wf = ROOT / "data/writeups" / f"{sid}.html"
    writeup = (wf.read_text() if wf.exists() else
               '<p class="meta">A fuller write-up, with the evidence and the code to reproduce it, will be added to this page. '
               'Questions and corrections are welcome below.</p>')
    _st = status_text(label)
    _d = f"{_st}. {r['found']}"
    if len(_d) > 155:
        _d = _d[:154].rsplit(" ", 1)[0].rstrip(",;:–— ") + "…"
    body = f"""<p class="meta"><a href="/">← Register</a></p>
<h1>{e(r['target'])}</h1>
<div class="meta"><span class="pill status st-{st}">{e(_st)}</span><span class="pill type">{e(ptype)}</span><a class="pill sig" href="/about.html#significance" title="How significance is scored">Significance: {cls}</a></div>
{('<div class="coi">' + CONFLICT_NOTE + '</div>') if conflict else ''}
{('<h2>What the paper claims</h2>' + chr(10) + '<p>' + e(ABOUT[str(r["row"])]) + '</p>') if str(r["row"]) in ABOUT else ''}
<h2>What we found</h2>
<p>{e(r['found'])}</p>
{('<h2>What the authors dispute</h2>' + chr(10) + '<p class="dispute">' + e(DISPUTES[str(r['row'])]) + ' <span class="meta">(Our summary of their position, checked with them.)</span></p>') if str(r['row']) in DISPUTES else ''}
<table class="facts">
<tr><th>Verdict</th><td>{e(r['verdict'])}</td></tr>
{scores}
<tr><th>Status</th><td>{e(_st)}</td></tr>
{fix_rows(r.get("fix"))}
<tr><th>Paper type</th><td>{e(ptype)}{' (not peer reviewed; held to the same testing standard)' if r['paper_type'] == 'working' else ''}</td></tr>
<tr><th>Data used in our check</th><td>{e(dused)}{(': ' + e(r['data_note'])) if r.get('data_note') else ''}</td></tr>
<tr><th>Where reported</th><td>{e(r['reported'])}{'<br>' + '<br>'.join(links) if links else ''}</td></tr>
<tr><th>Date</th><td>{e(r['date'])}</td></tr>
</table>
{writeup}
<p class="note"><b>Not investment advice.</b> This entry says whether a published result holds up under our check. It is not a recommendation about any strategy, product or security.</p>
{respond_box(r["target"])}
{GISCUS}"""
    (ROOT / "entries" / f"{sid}.html").write_text(page(f"{r['target']} — {NAME}", _d, body))

for c in CUSTOM:
    c["fixed"] = (c.get("fix") or {}).get("date", "")
    c.setdefault("about", ABOUT.get(c["id"], ""))
    c.setdefault("target_doi", "")
    c.setdefault("dois", [c["target_doi"]] if c["target_doi"] else [])
    c["status_text"] = status_text(c.get("status_label", ""))
    c["topics"] = TOP["tags"].get(f"custom:{c['id']}", [])
for ent, r in zip(entries, rows):
    ent["topics"] = TOP["tags"].get(f"row:{r['row']}", [])
entries += CUSTOM

# ---------------------------------------------------------------- software entries (data/software_findings.json)
# A filed defect gets a register entry once the maintainers have replied or 21 days have passed since it was
# reported (the same three-week rule as for papers). Until then it is listed in the software directory only.
SW = json.load(open(ROOT / "data/software_findings.json"))
PK = json.load(open(ROOT / "data/packages.json"))
PKG = {p["name"]: p for p in PK["packages"]}
# anonymous commercial-use count (data/commercial_use.json); names and evidence stay in a private ledger
CU = json.load(open(ROOT / "data/commercial_use.json"))
_sw_pkgs = {f["package"] for f in SW["findings"]}
for _n in CU["by_package"]:
    if _n not in _sw_pkgs:
        raise SystemExit(f"commercial_use.json names {_n}, which has no defect in software_findings.json")
if max(CU["by_package"].values(), default=0) > CU["companies"]:
    raise SystemExit("commercial_use.json: a package count exceeds the company total")
# anonymous pending-paper list (data/pending_papers.json): category, significance and dates only, nothing identifying
PP = json.load(open(ROOT / "data/pending_papers.json"))
_PP_CATS = {"study design", "data", "statistics", "math", "assumptions"}
_PP_FIELDS = {"category", "significance", "contacted", "details_on"}
_pp_today = _date.today()
PENDING = []
for _r in PP["pending"]:
    if set(_r) != _PP_FIELDS:
        raise SystemExit(f"pending_papers.json: a row must have exactly {sorted(_PP_FIELDS)}, got {sorted(_r)}")
    if _r["category"] not in _PP_CATS or _r["significance"] not in ("Medium", "High"):
        raise SystemExit(f"pending_papers.json: bad category or significance in {_r}")
    _c, _d = _date.fromisoformat(_r["contacted"]), _date.fromisoformat(_r["details_on"])
    if (_d - _c).days != 21:
        raise SystemExit(f"pending_papers.json: details_on must be contacted + 21 days in {_r}")
    if _d <= _pp_today:
        print(f"WARNING: pending paper contacted {_r['contacted']} is due ({_r['details_on']}): publish its register entry and remove it from pending_papers.json")
    else:
        PENDING.append(_r)
PENDING.sort(key=lambda r: r["contacted"])
def _fmt_date(iso):
    d = _date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%B %Y')}"
def _pprow(r):
    return (f'<tr><td>{e(r["category"].capitalize())}</td><td>{e(r["significance"])}</td>'
            f'<td>{e(_fmt_date(r["contacted"]))}</td><td>{e(_fmt_date(r["details_on"]))}</td></tr>')
if PENDING:
    pending_html = f"""<h2 id="pending">Pending author reply</h2>
<p>These are findings in published papers that we have tested and rated Medium or High, and sent privately to the authors. We show only the kind of error and the dates, with nothing that identifies the paper, so the authors can respond first. They are <b>suspected</b> errors until the authors have had their say: they may reply that we are wrong, and if so we publish their reply. Each one moves to the register, with the paper named, when the authors reply or on the date shown, whichever comes first.</p>
<div class="tablewrap"><table class="data"><tr><th>Kind of error</th><th>Significance</th><th>Authors contacted</th><th>Details published by</th></tr>
{"".join(_pprow(r) for r in PENDING)}</table></div>
<p class="meta" style="display:block">Rated on our <a href="/about.html#significance">six-point scale</a>. Authors: if you were contacted and want your paper&rsquo;s entry handled differently, <a href="/report.html">write to us</a>.</p>"""
else:
    pending_html = ""
n_pending = len(PENDING)
pending_tile_html = (f'<a class="stat" href="/checked.html#pending"><b>{n_pending}</b><span>paper finding{"s" if n_pending != 1 else ""} awaiting author reply</span></a>' if n_pending else "")
CU_CAVEAT = ("We have not checked how they use it, so this is not a claim that they are affected.")
TODAY = _date.today()
WAIT_DAYS = 21
_UP = {"new": "Newly found (no earlier report found in the project's issues and pull requests)",
       "previously": "Previously reported by someone else; we added an independent reproduction",
       "rediscovered": "A symptom was reported before, without the cause or a reproduction",
       "fixed": "Reported by us on GitHub"}
_UPSHORT = {"new": "Newly found", "previously": "Previously reported", "rediscovered": "Rediscovered", "fixed": "Fixed"}


def sw_rating(f):
    s = str(f["score"])
    lo = int(s.replace("–", "-").split("-")[0])
    if lo < 3:
        raise SystemExit(f"{f['id']} scores {s}/6. Findings below Medium (3) are not recorded.")
    return ("High" if lo >= 5 else "Medium"), s


def sw_status(f):
    """(filter code, short label, plain text) for a software defect."""
    stg = f.get("fix_stage", "none")
    if stg == "released":
        rel = f.get("fix_release") or "a release"
        return "fixed", "Fixed", f"Fixed in a released version ({rel})"
    if stg == "merged":
        return "fixed", "Fixed, not yet released", "Fixed in the code, not yet released"
    if f.get("maintainer_outcome") == "disputed":
        return "disputed", "Disputed", "Disputed by the maintainer"
    if f.get("maintainer_outcome") == "closed_nofix":
        return "acknowledged", "Closed, not fixed", "Closed by the maintainer without a fix"
    if f.get("maintainer_reply"):
        return "acknowledged", "Acknowledged", "Maintainers replied, not fixed yet"
    return "reported", "Open", "Maintainers told, no reply yet"


def sw_status_help(f):
    """One plain sentence saying what the status means for someone using the package."""
    stg = f.get("fix_stage", "none")
    if stg == "released":
        return "The maintainers corrected it in a released version. Older versions still give the wrong result."
    if stg == "merged":
        return ("The maintainers have corrected the code, but the version people normally install "
                "does not include the correction yet.")
    if stg == "proposed":
        return "A correction has been proposed but not yet accepted by the maintainers. Current versions still give the wrong result."
    if f.get("maintainer_outcome") == "disputed":
        return ("The maintainer does not consider this a defect and closed the report. Our test result stands; "
                "what the maintainer says is summarized below.")
    if f.get("maintainer_outcome") == "closed_nofix":
        return "The maintainer closed the report without changing the code. Current versions still give the wrong result."
    if f.get("maintainer_reply"):
        return "The maintainers have replied. Current versions still give the wrong result."
    return "We reported it to the maintainers on GitHub. They have not replied yet."


SIG_HELP = {"High": "High (5 or 6 out of 6): the wrong result can change a reported figure a lot, the package or function is widely used, and we are sure of the error.",
            "Medium": "Medium (3 or 4 out of 6): a real error that can change a reported figure, scored lower than High on how much, how widely used, or how sure we are."}


LABEL_KEY = """<details class="key"><summary>What the labels mean</summary><dl>
<dt>Open</dt><dd>We reported the problem to the people who wrote it (the authors of a paper, or the maintainers of a software package). They have not replied yet.</dd>
<dt>Acknowledged</dt><dd>They have replied. The problem is not corrected yet.</dd>
<dt>Closed, not fixed</dt><dd>The maintainers closed the report without correcting the code. Current versions still have the problem.</dd>
<dt>Disputed</dt><dd>The authors or maintainers disagree that it is an error. We say what they say, in our own words, next to our finding.</dd>
<dt>Fixed, not yet released</dt><dd>The software&rsquo;s code has been corrected, but the version people normally install does not include the correction yet.</dd>
<dt>Fixed, or Corrected</dt><dd>The correction is published: a new software version, or an erratum for a paper. Older versions still have the problem.</dd>
<dt>Medium and High</dt><dd>How significant the error is, scored out of 6 on how much it can change a result, how widely the paper or package is used, and how sure we are. Medium is 3 or 4, High is 5 or 6. Anything lower is not published. <a href="/about.html#significance">How we score</a>.</dd>
</dl></details>"""


def sw_legend(f, cls):
    """Short visible key under the labels on a software entry (no hover needed on a phone or iPad)."""
    return (f'<dl class="legend"><dt>Status</dt><dd>{e(sw_status_help(f))}</dd>'
            f'<dt>Significance</dt><dd>{e(SIG_HELP[cls])} <a href="/about.html#software-scoring">How we score</a></dd></dl>')


def sw_on_register(f):
    if f.get("maintainer_reply"):
        return True
    return (TODAY - _date.fromisoformat(f["reported"])).days >= WAIT_DAYS


def sw_eligible_date(f):
    from datetime import timedelta
    return (_date.fromisoformat(f["reported"]) + timedelta(days=WAIT_DAYS)).isoformat()


FIX_STAGE = {"none": "No fix yet", "proposed": "A fix has been proposed (not yet merged)",
             "merged": "Fix merged into the code, not yet in a release", "released": "Fix released"}
FIX_BY = {"maintainer": "the maintainers", "us": "Finance Errata", "contributor": "an outside contributor"}
FIX_BY_SHORT = {"maintainer": "Fix by the maintainers", "us": "Fix by Finance Errata", "contributor": "Fix by an outside contributor"}


def fix_by_text(f, link=True):
    """Who wrote the fix, as plain text or HTML. Empty when there is no fix."""
    b = f.get("fix_by")
    if f.get("fix_stage", "none") == "none" or b not in FIX_BY:
        return ""
    t = FIX_BY[b] if b != "us" else "Finance Errata (opened from our GitHub account)"
    if f.get("fix_author") and b != "us":
        t += f" ({f['fix_author']})"
    t = "Written by " + t
    if link and f.get("fix_url"):
        t = f'{e(t)} · <a href="{e(f["fix_url"])}">See the fix</a>'
    else:
        t = e(t)
    return t


sw_entries = []
for f in SW["findings"]:
    if f.get("fix_stage", "none") != "none" and f.get("fix_by") not in FIX_BY:
        raise SystemExit(f"{f['id']} has a fix but no valid fix_by (maintainer, us or contributor).")
    if not f.get("headline") or not f.get("plain"):
        raise SystemExit(f"{f['id']} needs a plain-language 'headline' and 'plain' summary (see data/SCHEMA.md).")
    cls, score = sw_rating(f)
    st, label, stext = sw_status(f)
    f["_status"] = (st, label, stext)
    f["_on_register"] = sw_on_register(f)
    if not f["_on_register"]:
        continue
    pk = PKG.get(f["package"], {})
    _verdict = ("Result confirmed by rerunning the code; the maintainer disputes that it is a defect"
                if f.get("maintainer_outcome") == "disputed" else "Software defect, confirmed by rerunning the code")
    _mpos = (f'<h2>What the maintainer says</h2>\n<p>{e(f["maintainer_position"])}</p>\n<h2>Our view</h2>\n<p>{e(f["our_view"])}</p>'
             if f.get("maintainer_position") and f.get("our_view") else "")
    title = f"{f['package']}: {f['headline']}"
    sid = f["slug"]
    ent = dict(id=sid, fe_id=f["id"], title=title, target=f["package"], type="software", paper_type="Software",
               data_used="", conflict=False, status=st, status_label=label, status_text=stext, significance=cls,
               reported=f["reported"], updated=f.get("maintainer_reply") or f["reported"], summary=f["plain"],
               tech=f["what"], where=f["where"], status_help=sw_status_help(f), lang=f["lang"],
               verdict=_verdict, about=pk.get("does", ""), dispute=f.get("maintainer_position", ""),
               fixed=f.get("maintainer_reply", "") if st == "fixed" else "", target_doi="", dois=[],
               topics=f.get("topics", []), package=f["package"], package_id=pk.get("id", ""))
    sw_entries.append(ent)
    prev = f'<p>{e(f["previously_note"])}</p>' if f.get("previously_note") else ""
    pklink = f'<a href="/software/{e(pk["id"])}.html">{e(f["package"])} in our software directory</a>' if pk else e(f["package"])
    body = f"""<p class="meta"><a href="/">← Register</a> · <a href="/software/">Software directory</a></p>
<h1>{e(title)}</h1>
<p class="lede">{e(f['plain'])}</p>
<div class="meta"><span class="pill status st-{st}">{e(stext)}</span><span class="pill type">Software</span><a class="pill sig" href="/about.html#software-scoring" title="{e(SIG_HELP[cls])}">Significance: {cls}</a><span>{e(f["id"])}</span></div>
{sw_legend(f, cls)}
{_mpos}
<h2>The package</h2>
<p>{e(f['package'])} is an open-source {e(f['lang'])} package{(': ' + e(pk['does'].rstrip('.')) + '.') if pk.get('does') else '.'} Open-source packages like this are free code that people and firms build their own tools and research on.</p>
<h2>Technical details</h2>
<p class="meta" style="display:block">For developers and anyone who wants to check the finding.</p>
<p>Where the problem is: <code>{e(f['where'])}</code></p>
<p>{e(f['what'])}</p>
{prev}
<table class="facts">
<tr><th>Entry</th><td>{e(f['id'])}</td></tr>
<tr><th>Verdict</th><td>{e(_verdict)}</td></tr>
<tr><th>Significance</th><td><strong>{cls}</strong> ({e(score)} of 6)<div class="meta" style="display:block;margin-top:4px">Scored on realistic inputs and default settings; see <a href="/about.html#software-scoring">how software is scored</a>.</div></td></tr>
<tr><th>Status</th><td>{e(stext)}<div class="meta" style="display:block;margin-top:4px">{e(sw_status_help(f))}</div></td></tr>
<tr><th>Fix</th><td>{e(FIX_STAGE.get(f.get('fix_stage', 'none'), ''))}{(' (' + e(f['fix_release']) + ')') if f.get('fix_release') else ''}{('<div class="meta" style="display:block;margin-top:4px">' + fix_by_text(f) + '</div>') if fix_by_text(f) else ''}</td></tr>
<tr><th>Upstream</th><td>{e(_UP[f['upstream']])}. {e(f['state'])}</td></tr>
<tr><th>Versions affected</th><td>{e(f['versions'])}</td></tr>
<tr><th>Where reported</th><td>GitHub, with a runnable example: <a href="{e(f['link'])}">{e(f['link_text'])}</a></td></tr>
<tr><th>Effect on published research</th><td>Not assessed. We make no claim about any paper, report or result that may have used this function.</td></tr>
<tr><th>Package</th><td>{pklink}</td></tr>
<tr><th>Date reported</th><td>{e(f['reported'])}</td></tr>
</table>
<p class="meta">A listing says that one function gave a wrong result in the versions shown. It is not a verdict on the package as a whole, and most of these are volunteer projects that many people rely on.</p>
<p class="note"><b>Not investment advice.</b> This entry says whether a calculation in a software package is correct. It is not a recommendation about any strategy, product or security.</p>
<section class="respond" id="respond"><h2>Maintainers: respond or object</h2>
<p>If you maintain this package and think we have misread something, reply on the GitHub issue or <a href="/report.html?kind=response&amp;entry={_q(title, safe='')}">send us your response</a>. If it shows our finding is wrong, we correct or withdraw the entry openly (see <a href="/policies.html#corrections">Corrections</a>).</p></section>
{GISCUS}"""
    _d = f"{f['plain']} {stext}."
    if len(_d) > 155:
        _d = _d[:154].rsplit(" ", 1)[0].rstrip(",;:–— ") + "…"
    (ROOT / "entries" / f"{sid}.html").write_text(page(f"{title} — {NAME}", _d, body))
entries += sw_entries
json.dump(entries, open(ROOT / "entries.json", "w"), indent=1, ensure_ascii=False)
print(len(entries), "entries")


def rss(title, link, desc, items):
    out = ['<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
           f'<title>{e(title)}</title><link>{link}</link><description>{e(desc)}</description><language>en</language>']
    for it in items:
        d = _fd(_dt.fromisoformat(it["date"] + "T00:00:00+00:00").astimezone(_tz.utc))
        out.append(f'<item><title>{e(it["title"])}</title><link>{it["link"]}</link><guid isPermaLink="false">{e(it["guid"])}</guid>'
                   f'<pubDate>{d}</pubDate><description>{e(it["text"])}</description></item>')
    out.append("</channel></rss>\n")
    return "".join(out)


# ---------------------------------------------------------------- register feed
feed_items = [dict(title=ent["title"], link=f"{SITE}/entries/{ent['id']}.html", guid=f"entry:{ent['id']}:{ent['updated']}",
                   date=ent["updated"], text=f"{ent['status_text']}. {ent['summary']}")
              for ent in sorted(entries, key=lambda x: x.get("updated", ""), reverse=True)]
(ROOT / "feed.xml").write_text(rss(f"{NAME}: register", SITE + "/", "New and updated entries on the Finance Errata register", feed_items))

# ---------------------------------------------------------------- site updates page and feed
UP = json.load(open(ROOT / "data/site_updates.json"))["updates"]
items = "".join(
    f'<article class="entry" id="u{i}"><h3>{e(u["title"])}</h3><div class="meta"><span>{e(u["date"])}</span></div>'
    f'<p style="margin:8px 0 0">{e(u["text"])}</p></article>' for i, u in enumerate(UP))
body = f"""<h1>Site updates</h1>
<p class="lede">Changes to the Finance Errata website itself: new pages, new features and changes to how it works. Changes to the errata are in the <a href="/">register</a> and its <a href="/feed.xml">feed</a>.</p>
<p class="meta" style="display:block"><a href="/site-updates.xml">RSS feed of site updates</a> · Suggestions for the site are welcome through <a href="/report.html?kind=comment">Write to us</a>.</p>
{items}"""
(ROOT / "updates.html").write_text(page(f"Site updates — {NAME}", "Changes to the Finance Errata website itself.", body))
(ROOT / "site-updates.xml").write_text(rss(f"{NAME}: site updates", SITE + "/updates.html", "Changes to the Finance Errata website itself",
    [dict(title=u["title"], link=f"{SITE}/updates.html#u{i}", guid=f"site:{u['date']}:{u['title']}", date=u["date"], text=u["text"])
     for i, u in enumerate(UP)]))
print(len(UP), "site updates")

# ---------------------------------------------------------------- What we checked (running count, cleared papers, software)
n_named = sum(1 for x in entries if x["status"] != "withdrawn")
since = f" since {e(CK['since'])}" if CK.get("since") else ""
def _cl(c):
    t = f'<a href="{e(c["url"])}">{e(c["title"])}</a>' if c.get("url") else e(c["title"])
    return f'<li>{e(c["authors"])} ({e(c["year"])}). {t}. <i>{e(c["venue"])}</i>. <span class="meta">Checked {e(c["checked"])}. No substantive error found.</span></li>'
cleared_html = ('<ul class="cleared">' + "".join(_cl(c) for c in CK.get("cleared", [])) + '</ul>') if CK.get("cleared") else '<p class="meta">None yet.</p>'

def _swrow(f):
    st, label, stext = f["_status"]
    pk = PKG.get(f["package"], {})
    name = f'<a href="/software/{e(pk["id"])}.html">{e(f["package"])}</a>' if pk else e(f["package"])
    what = (f'<a href="/entries/{e(f["slug"])}.html">{e(f["headline"])}</a>' if f["_on_register"] else e(f["headline"]))
    what += f'<div class="meta"><code>{e(f["where"])}</code></div>'
    return (f'<tr><td>{name}</td><td>{what}</td><td>{e(sw_rating(f)[0])} ({e(str(f["score"]))}/6)</td>'
            f'<td>{e(_UPSHORT[f["upstream"]])}</td><td><span class="pill status st-{st}" title="{e(stext)}">{e(label)}</span><div class="meta">{e(stext)}</div></td>'
            f'<td><a href="{e(f["link"])}">{e(f["link_text"])}</a></td></tr>')
n_sw = len(SW["findings"]); n_pk = len({f["package"] for f in SW["findings"]})
sw_html = f"""<h2 id="software-findings">Software defects we found</h2>
<p>{n_sw} defects in {n_pk} open-source packages, each confirmed by rerunning the code ourselves, rated Medium or High on our <a href="/about.html#significance">six-point scale</a>, and reported to the maintainers on GitHub with a runnable example. <a href="/software/defects.html">Search and filter all defects</a>. Each package has a page in the <a href="/software/">software directory</a>, with what we tested and what passed. A defect gets its own register entry once the maintainers reply or three weeks pass; the linked rows below already have one.</p>
<div class="note"><p style="margin:0"><b>The maintainers have been told.</b> Every defect here was reported on the project&rsquo;s public GitHub page before it was listed. A listing says that one function gave a wrong result in the versions shown. It is not a verdict on the package as a whole. We make no claim here about any paper, report or result that may have used these functions. (Some test data are option-income indexes; see our <a href="/policies.html#conflicts">conflicts of interest</a>.)</p></div>
<div class="tablewrap"><table class="data swtable"><tr><th>Package</th><th>What goes wrong</th><th>Rating</th><th>Upstream</th><th>Status</th><th>Report</th></tr>
{"".join(_swrow(f) for f in SW["findings"])}</table></div>
<p class="meta" style="display:block">List last updated {e(SW["updated"])}. Found something wrong here? <a href="/report.html?kind=comment">Write to us</a>.</p>"""
body = f"""<h1>What we checked</h1>
<p class="lede">A running count of the papers we have screened{since}, and the software we have tested. Papers with a tested finding rated Medium or High are named only on the <a href="/">register</a>, after the authors have replied or three weeks have passed. Papers where our checks found no substantive error are listed below, followed by the <a href="#software-findings">software defects we have found and reported</a>.</p>
<div class="counter">
<div class="stat"><b>{CK['screened']}</b><span>papers screened</span></div>
<div class="stat"><b>{n_pending}</b><span>findings with the authors, inside the three-week window</span></div>
<div class="stat"><b>{n_named}</b><span>entries on the register</span></div>
<div class="stat"><b>{n_sw}</b><span>software defects reported</span></div>
<div class="stat"><b>{n_pk}</b><span>software packages checked</span></div>
</div>
<p class="meta" style="display:block">Last updated {e(CK['updated'])}.</p>
<h2>What the count means</h2>
<p>We work down a fixed, ranked list of retirement and income papers, built from the open OpenAlex index before any paper is read (see <a href="/about.html#screen">How the screen works</a>). A paper counts as screened once we have read it in full and either found nothing to test, tested a concern and dropped it, or taken a finding forward.</p>
<p>Most papers pass. When nothing we test in a paper scores Medium (3 of 6) or higher, we list it below as &ldquo;No substantive error found&rdquo; and don&rsquo;t contact its authors. That means only that the things we tested held up. It is not an endorsement of the paper or its conclusions, and it doesn&rsquo;t rule out errors we didn&rsquo;t test for. A paper with a Medium or High finding is named only through its register entry; if we don&rsquo;t take such a finding forward, the paper is counted here but not named.</p>
<p>The numbers are small at first, so the share of papers with findings says little until the count grows. The list is weighted toward widely cited work, which is where an error matters most; it is not a random sample of the literature.</p>
{pending_html}
<h2 id="cleared">No substantive error found</h2>
{cleared_html}
<h2 id="software">Software we checked</h2>
<p>Many papers and tools compute Sharpe ratios with shared open-source libraries, so we check those too. In December 2026 we tested the ordinary annualized Sharpe ratio in QuantStats 0.0.86, empyrical-reloaded 0.7.3, pyfolio-reloaded 0.10.3, ffn 1.4.1 and the R package PerformanceAnalytics 2.1.0, using monthly Cboe BXM and PUT index returns. All five matched a hand calculation to four decimal places. We also tested whether month-to-month serial correlation inflates these Sharpe ratios. On this data it does not. This was a check of one calculation, not a review of the libraries.</p>
{sw_html}"""
(ROOT / "checked.html").write_text(page(f"What we checked — {NAME}", "A running count of the retirement and income papers Finance Errata has screened, and the software defects we have found and reported.", body))

# ---------------------------------------------------------------- Topics pages
def entry_card(ent):
    return (f'<article class="entry"><h3><a href="/entries/{e(ent["id"])}.html">{e(ent["title"])}</a></h3>'
            f'<div class="meta"><span class="pill status st-{e(ent["status"])}">{e(ent.get("status_text") or ent["status_label"])}</span>'
            f'<span class="pill type">{e(ent.get("paper_type", ""))}</span><span class="pill sig">Significance: {e(ent["significance"])}</span>'
            f'<span>Reported {e(ent["reported"])}</span></div><p style="margin:6px 0 0">{e(ent["summary"])}</p></article>')


os.makedirs(ROOT / "topics", exist_ok=True)
SIGO = {"High": 2, "Medium": 1}
tiles = []
for k, name in TOP["topics"]:
    its = sorted([x for x in entries if k in {t.split("/")[0] for t in x.get("topics", [])}],
                 key=lambda x: (-SIGO.get(x["significance"], 0), x["reported"]), reverse=False)
    ne = len(its)
    nh = sum(1 for x in its if x["significance"] == "High")
    desc = TOP.get("descriptions", {}).get(k, "")
    tiles.append(f'<a class="tile" href="/topics/{k}.html"><b>{e(name)}</b><span>{e(desc)}</span>'
                 f'<span>{ne} register entr{"y" if ne == 1 else "ies"}{f" · <i>{nh} High</i>" if nh else ""}</span></a>')
    body = (f'<p class="meta"><a href="/topics/">← All topics</a></p><h1>{e(name)}</h1>'
            f'<p class="lede">{e(desc)}</p>'
            f'<p>{ne} register entr{"y" if ne == 1 else "ies"} on this topic, most significant first. '
            f'Papers where our checks found no substantive error are listed on <a href="/checked.html">What we checked</a>.</p>'
            + ("".join(entry_card(x) for x in its) or '<p class="meta">No entries yet.</p>'))
    (ROOT / "topics" / f"{k}.html").write_text(page(f"{name} — {NAME}", f"Finance Errata register entries on {name}.", body))
idx = ('<h1>Topics</h1><p class="lede">The register by subject. An entry can appear under up to two topics.</p>'
       '<div class="tiles">' + "".join(tiles) + "</div>")
(ROOT / "topics" / "index.html").write_text(page(f"Topics — {NAME}", "Finance Errata entries by topic.", idx))
print(len(TOP["topics"]), "topic pages")

# ---------------------------------------------------------------- software directory (data/packages.json)
os.makedirs(ROOT / "software", exist_ok=True)
def _pkdefect(f):
    st, label, stext = f["_status"]
    cls, score = sw_rating(f)
    if f["_on_register"]:
        head = f'<a href="/entries/{e(f["slug"])}.html">{e(f["headline"])}</a>'
        when = ""
    else:
        head = e(f["headline"])
        when = (f'<p class="meta" style="display:block;margin:6px 0 0">Maintainers notified on {e(f["reported"])}. '
                f'A full register entry follows when they reply, or on {sw_eligible_date(f)}.</p>')
    return (f'<article class="entry"><h3>{head}</h3>'
            f'<div class="meta"><span class="pill status st-{st}">{e(stext)}</span><span class="pill sig">Significance: {cls} ({e(str(score))}/6)</span>'
            f'<span>{e(f["id"])}</span><span>Reported {e(f["reported"])}</span><span>Versions: {e(f["versions"])}</span></div>'
            f'<p style="margin:6px 0 0">{e(f["plain"])}</p>'
            f'<details class="tech"><summary>Technical details</summary><p><code>{e(f["where"])}</code></p><p>{e(f["what"])}</p></details>'
            f'<p style="margin:6px 0 0"><a href="{e(f["link"])}">{e(f["link_text"])}</a> · {e(_UPSHORT[f["upstream"]])} · Fix: {e(FIX_STAGE.get(f.get("fix_stage", "none"), ""))}{(". " + fix_by_text(f)) if fix_by_text(f) else ""}. Upstream: {e(f["state"])}</p>{when}</article>')
cards = []
n_fixed_sw = sum(1 for f in SW["findings"] if f.get("fix_stage") in ("merged", "released"))
for pk in PK["packages"]:
    ds = [f for f in SW["findings"] if f["package"] == pk["name"]]
    nf = sum(1 for f in ds if f.get("fix_stage") in ("merged", "released"))
    passed = ("<ul>" + "".join(f"<li>{e(x)}</li>" for x in pk.get("passed", [])) + "</ul>") if pk.get("passed") else \
             '<p class="meta" style="display:block">No separate pass test recorded for this package yet; our checks so far targeted the functions listed below.</p>'
    down = ("<ul>" + "".join(f"<li>{e(x)}</li>" for x in pk.get("downstream", [])) + "</ul>") if pk.get("downstream") else \
           '<p class="meta" style="display:block">Not yet compiled. We list known users only from public information.</p>'
    body = f"""<p class="meta"><a href="/software/">← Software directory</a></p>
<h1>{e(pk['name'])}</h1>
<p class="lede">{e(pk['does'])}</p>
<table class="facts">
<tr><th>Language</th><td>{e(pk['lang'])}</td></tr>
<tr><th>Source</th><td><a href="{e(pk['repo'])}">{e(pk['repo'])}</a></td></tr>
<tr><th>Versions we tested</th><td>{e(pk['versions'])}</td></tr>
<tr><th>Last checked</th><td>{e(pk['last_checked'])}</td></tr>
<tr><th>Defects we reported</th><td>{len(ds)}{f" ({nf} fixed by the maintainers)" if nf else ""}</td></tr>
</table>
<h2 id="passed">What passed</h2>
<p>Calculations we tested that matched an independent hand calculation. A clean result is a result too.</p>
{passed}
<h2 id="defects">Defects we found and reported</h2>
{"".join(_pkdefect(f) for f in ds) or '<p class="meta">None found in what we tested.</p>'}
<h2 id="downstream">Known users</h2>
{down}
<p class="meta" style="display:block">We test only the functions named here, on realistic data with stated conventions (<a href="/about.html#software-scoring">how we test and score software</a>). This page is not a review of the package as a whole, and we make no claim about any research that used it.</p>
<p class="note"><b>Not investment advice.</b> This page says whether calculations in a software package are correct. It is not a recommendation about any strategy, product or security.</p>
{GISCUS}"""
    (ROOT / "software" / f"{pk['id']}.html").write_text(page(f"{pk['name']} — Software — {NAME}",
        f"What Finance Errata tested in {pk['name']}, what passed, and the defects we reported to its maintainers.", body))
    cards.append(f'<article class="entry"><h3><a href="/software/{e(pk["id"])}.html">{e(pk["name"])}</a></h3>'
                 f'<div class="meta"><span class="pill type">{e(pk["lang"])}</span><span>Versions tested: {e(pk["versions"])}</span><span>Last checked {e(pk["last_checked"])}</span></div>'
                 f'<p style="margin:6px 0 0">{e(pk["does"])}</p>'
                 f'<div class="meta" style="margin-top:6px"><span>{len(ds)} defect{"s" if len(ds) != 1 else ""} reported</span>'
                 f'{f"<span>{nf} fixed</span>" if nf else ""}<span>{len(pk.get("passed", []))} calculation{"s" if len(pk.get("passed", [])) != 1 else ""} passed</span></div></article>')
idx = f"""<h1>Software</h1>
<p class="lede">One page per open-source package we have checked: which versions and functions we tested, what passed, the defects we reported to the maintainers, and where each fix stands.</p>
<div class="counter">
<div class="stat"><b>{len(PK['packages'])}</b><span>packages checked</span></div>
<div class="stat"><b>{n_sw}</b><span>defects reported on GitHub</span></div>
<div class="stat"><b>{n_fixed_sw}</b><span>fixed by the maintainers</span></div>
</div>
<p class="disclose"><b>Looking for the defects themselves?</b> <a href="/software/defects.html">See all {n_sw} software defects</a>, newest first, with rating and fix status.</p>
<p>Many retirement and portfolio studies compute their results with shared libraries, so an error in one function can travel. We test the functions a paper would print as a result (returns, volatility, Sharpe-type ratios, drawdowns, betas, optimizers and withdrawal simulators) against hand calculations on public data. Every defect is reported on the project&rsquo;s public GitHub page with a runnable example before it is listed here. Fix status is kept in three steps: proposed, merged into the code, and in a released version.</p>
<p class="meta" style="display:block">A listing says that one function gave a wrong result in the versions shown. It is not a verdict on any package, and most of these are volunteer projects that many people rely on. Missing a package you use? <a href="/report.html?kind=comment">Suggest it</a>. Directory last updated {e(PK['updated'])}.</p>
{"".join(cards)}"""
(ROOT / "software" / "index.html").write_text(page(f"Software — {NAME}", "Open-source finance packages Finance Errata has tested: versions, what passed, defects reported and fix status.", idx))
print(len(PK["packages"]), "software package pages")

# ---------------------------------------------------------------- software defects: full list page + home-page panel
def _first_sentence(t):
    s0 = re.split(r'(?<=[a-z0-9)%\]])\.\s+(?=[A-Z(])', t.strip())[0].rstrip()
    return s0 if s0.endswith(".") else s0 + "."
SW_SORTED = sorted(SW["findings"], key=lambda f: (f["reported"], f["id"]), reverse=True)
n_high_sw = sum(1 for f in SW["findings"] if sw_rating(f)[0] == "High")
n_ack_sw = sum(1 for f in SW["findings"] if f.get("maintainer_reply"))
n_prop_sw = sum(1 for f in SW["findings"] if f.get("fix_stage") == "proposed")
def _pkname(f):
    pk = PKG.get(f["package"], {})
    return f'<a href="/software/{e(pk["id"])}.html">{e(f["package"])}</a>' if pk else e(f["package"])
def _fname(f):
    return f'<a href="/entries/{e(f["slug"])}.html">{e(f["headline"])}</a>' if f["_on_register"] else e(f["headline"])
def _latest(f):
    st, label, stext = f["_status"]
    cls, score = sw_rating(f)
    return (f'<li><div class="swl-top"><span class="swl-pkg">{_pkname(f)}</span><span class="swl-fn">{_fname(f)}</span></div>'
            f'<p>{e(f["plain"])}</p>'
            f'<div class="meta"><span class="pill status st-{st}" title="{e(sw_status_help(f))}">{e(stext)}</span><span class="pill sig" title="{e(SIG_HELP[cls])}">{cls} significance</span>'
            f'<span>{e(f["lang"])}</span><span>Reported {e(f["reported"])}</span><a href="{e(f["link"])}">{e(f["link_text"])} on GitHub</a></div></li>')
SW_LATEST_N = 5
sw_latest_html = f"""<section class="swfeature" aria-labelledby="swf-h">
<div class="swf-head"><h2 id="swf-h">Software defects we found</h2><a class="btn" href="/software/defects.html">See all {n_sw} defects</a></div>
<p class="swf-lede">Retirement and portfolio results are often computed with shared open-source libraries, so we test those too. Each defect below was confirmed by rerunning the code ourselves, rated Medium or High, and reported to the maintainers on the project&rsquo;s public GitHub page with a runnable example.</p>
<div class="stats swf-stats">
<a class="stat" href="/software/defects.html"><b>{n_sw}</b><span>defects reported</span></a>
<a class="stat" href="/software/"><b>{len(PK['packages'])}</b><span>packages tested</span></a>
<a class="stat" href="/software/defects.html?sig=High"><b>{n_high_sw}</b><span>rated High</span></a>
<a class="stat" href="/software/defects.html?status=proposed"><b>{n_prop_sw}</b><span>with a fix proposed</span></a>
<a class="stat" href="/software/defects.html?status=fixed"><b>{n_fixed_sw}</b><span>fixed in the code</span></a>
<a class="stat" href="/software/commercial-use.html"><b>{CU["companies"]}</b><span>companies list an affected package</span></a>
</div>
<p class="meta swf-cu">{CU["companies"]} companies publicly list a package with a defect on this register as a dependency of their software. {CU_CAVEAT} <a href="/software/commercial-use.html">How we count</a>.</p>
<h3>Latest filings</h3>
<ul class="swlatest">{"".join(_latest(f) for f in SW_SORTED[:SW_LATEST_N])}</ul>
{LABEL_KEY}
<p class="meta swf-note">A listing says that one function gave a wrong result in the versions shown. It is not a verdict on the package, and we make no claim about any paper or result that used it. <a href="/software/defects.html">All defects</a> · <a href="/software/">Software directory</a> · <a href="/about.html#software-scoring">How we test and score software</a></p>
</section>"""

# Front-page "Start here" block: a few clear, verified examples (data/start_here.json).
SH = json.loads((ROOT / "data" / "start_here.json").read_text())
_SWID = {f["id"]: f for f in SW["findings"]}
def _start_item(x):
    f = _SWID.get(x["id"])
    if not f:
        raise SystemExit(f"start_here.json: {x['id']} is not in software_findings.json")
    cls, score = sw_rating(f)
    if int(str(score).replace("–", "-").split("-")[0]) < 4:
        raise SystemExit(f"start_here.json: {x['id']} scores {score}/6; only filed defects (4/6 or more) can be featured")
    st, label, stext = f["_status"]
    pk = PKG.get(f["package"], {})
    does = f' <span class="sh-does">{e(pk["does"])}</span>' if pk.get("does") else ""
    if x["kind"] == "run":
        check = (f'<p class="sh-cl">Check it yourself (Python):</p><pre class="sh-code"><code>{e(x["install"])}\n{e(x["code"])}</code></pre>')
    else:
        check = (f'<p class="sh-cl">See it in the code (<a href="{e(x["code_link"])}">line on GitHub</a>):</p><pre class="sh-code"><code>{e(x["code"])}</code></pre>')
    return (f'<li><div class="sh-pkg">{_pkname(f)}{does}</div>'
            f'<h3>{_fname(f)}</h3><p>{e(f["plain"])}</p>{check}<p class="sh-res">{e(x["result"])}</p>'
            f'<div class="meta"><span class="pill status st-{st}" title="{e(sw_status_help(f))}">{e(stext)}</span>'
            f'<span class="pill sig" title="{e(SIG_HELP[cls])}">{cls} significance</span><span>Reported {e(f["reported"])}</span>'
            f'<a href="{e(f["link"])}">{e(f["link_text"])} on GitHub</a></div></li>')
start_here_html = f"""<p class="note"><a href="/known-problems.html">How we handle the known problems with AI checking</a>: false positives, maintainers&rsquo; time, black-box judgments and bias.</p>
<section class="starthere" aria-labelledby="sh-h">
<h2 id="sh-h">Start here: three errors you can check in a minute</h2>
<p class="sh-lede">We have reported {n_sw} defects in open-source finance software. These three are among the easiest to see. Each is a public GitHub issue that includes a script to reproduce it, and below each one is a short check you can run or a line of code you can read. We don&rsquo;t know which products, studies or people use these functions, or whether any real-world result was affected.</p>
<ol class="shlist">{"".join(_start_item(x) for x in SH["examples"])}</ol>
<p class="meta sh-note">Each example says that one function gave a wrong result in the version shown. It is not a verdict on the package or its authors. <a href="/software/defects.html">All {n_sw} defects</a> · <a href="/about.html#software-scoring">How we test and score software</a></p>
</section>"""

def _deflrow(f):
    st, label, stext = f["_status"]
    cls, score = sw_rating(f)
    pk = PKG.get(f["package"], {})
    return (f'<tr data-pkg="{e(f["package"])}" data-sig="{cls}" data-status="{st}" data-fix="{e(f.get("fix_stage", "none"))}" data-by="{e(f.get("fix_by", ""))}" data-q="{e((f["package"]+" "+f["headline"]+" "+f["plain"]+" "+f["where"]+" "+f["what"]+" "+f["id"]).lower())}">'
            f'<td class="nowrap">{e(f["reported"])}</td><td>{_pkname(f)}<div class="meta">{e(f["lang"])}</div></td>'
            f'<td><strong>{_fname(f)}</strong><div class="swwhat">{e(f["plain"])}</div><details class="tech"><summary>Technical details</summary><p><code>{e(f["where"])}</code></p><p>{e(f["what"])}</p></details><div class="meta">{e(f["id"])} · Versions: {e(f["versions"])} · {e(_UPSHORT[f["upstream"]])}</div></td>'
            f'<td>{cls}<div class="meta">{e(str(score))}/6</div></td>'
            f'<td><span class="pill status st-{st}">{e(label)}</span><div class="meta">{e(FIX_STAGE.get(f.get("fix_stage", "none"), ""))}</div>{('<div class="meta">' + fix_by_text(f) + '</div>') if fix_by_text(f) else ''}</td>'
            f'<td><a href="{e(f["link"])}">{e(f["link_text"])}</a></td></tr>')
cu_rows = "".join(f'<tr><td>{_pkname({"package": n})}</td><td>{c}</td></tr>' for n, c in sorted(CU["by_package"].items(), key=lambda kv: (-kv[1], kv[0].lower())))
cu_page_body = f"""<p class="meta"><a href="/">← Register</a> · <a href="/software/defects.html">Software defects</a> · <a href="/software/">Software directory</a></p>
<section id="commercial-use" class="cu">
<h1>Commercial use</h1>
<p><b>{CU["companies"]} companies publicly list a package with a defect on this register as a dependency of their software.</b> {CU_CAVEAT}</p>
<p>We count a company once if its own public code lists the package (in a requirements, pyproject, setup or package file, or in the published package metadata), or, for a hosted platform, its documentation lists the package as installed, and if the version listed or allowed is one in which we confirmed the defect. Development-only and examples-only dependencies, tutorials, discontinued releases and individuals&rsquo; projects are not counted. Software that is not public is invisible to us, so the real number is likely higher. We do not name the companies: a listed dependency says nothing about whether the defective function is ever called, and we have not tested their products. The evidence for each count is kept on file. Counted as of {e(CU["as_of"])}.</p>
<div class="tablewrap"><table class="data cutable"><thead><tr><th>Package</th><th>Companies listing it</th></tr></thead><tbody>{cu_rows}</tbody></table></div>
<p class="meta" style="display:block">A company that lists several of these packages appears once in the total and once on each package&rsquo;s row.</p>
</section>
<p class="note"><b>Not investment advice.</b> This page counts public software dependencies. It is not a recommendation about any company, product, strategy or security.</p>"""
(ROOT / "software" / "commercial-use.html").write_text(page(f"Commercial use of affected software — {NAME}", f"{CU['companies']} companies publicly list a package with a defect on the Finance Errata register as a dependency; how we count, by package. Anonymous.", cu_page_body))
cu_html = f"""<section id="commercial-use" class="cu">
<h2>Commercial use</h2>
<p><b>{CU["companies"]} companies publicly list a package with a defect on this register as a dependency of their software.</b> {CU_CAVEAT} <a href="/software/commercial-use.html">How we count, and which packages</a>.</p>
</section>"""
pk_opts = "".join(f'<option>{e(n)}</option>' for n in sorted({f["package"] for f in SW["findings"]}, key=str.lower))
defl = f"""<p class="meta"><a href="/">← Register</a> · <a href="/software/">Software directory</a></p>
<h1>Software defects</h1>
<p class="lede">Every defect we have found in open-source finance software, newest first. Each was confirmed by rerunning the code ourselves, rated Medium or High on our <a href="/about.html#significance">six-point scale</a>, and reported to the maintainers on the project&rsquo;s public GitHub page with a runnable example before it was listed here.</p>
<div class="counter">
<div class="stat"><b>{n_sw}</b><span>defects reported</span></div>
<div class="stat"><b>{len(PK['packages'])}</b><span>packages tested</span></div>
<div class="stat"><b>{n_high_sw}</b><span>rated High</span></div>
<div class="stat"><b>{n_prop_sw}</b><span>fix proposed</span></div>
<div class="stat"><b>{n_fixed_sw}</b><span>fixed in the code</span></div>
<a class="stat" href="/software/commercial-use.html"><b>{CU["companies"]}</b><span>companies list an affected package</span></a>
</div>
<p class="meta swf-cu">{CU["companies"]} companies publicly list a package with a defect on this register as a dependency of their software. {CU_CAVEAT} <a href="/software/commercial-use.html">How we count, and which packages</a>.</p>
<div class="note"><p style="margin:0"><b>The maintainers have been told.</b> A listing says that one function gave a wrong result in the versions shown. It is not a verdict on the package as a whole, and most of these are volunteer projects that many people rely on. We make no claim here about any paper, report or result that may have used these functions. A defect gets its own register entry, linked from the function name, once the maintainers reply or three weeks pass. (Some test data are option-income indexes; see our <a href="/policies.html#conflicts">conflicts of interest</a>.)</p></div>
<div class="controls">
  <input id="q" type="search" placeholder="Search defects" aria-label="Search defects">
  <select id="pkg" aria-label="Package"><option value="">All packages</option>{pk_opts}</select>
  <select id="sig" aria-label="Significance"><option value="">All significance</option><option>High</option><option>Medium</option></select>
  <select id="status" aria-label="Status"><option value="">All statuses</option><option value="reported">Reported, open</option><option value="acknowledged">Acknowledged</option><option value="disputed">Disputed</option><option value="proposed">Fix proposed</option><option value="fixed">Fixed in the code</option></select>
  <select id="by" aria-label="Who wrote the fix"><option value="">Anyone wrote the fix</option><option value="maintainer">Fix by the maintainers</option><option value="us">Fix by Finance Errata</option><option value="contributor">Fix by an outside contributor</option></select>
</div>
{LABEL_KEY}
<p class="meta" id="shown" style="display:block"></p>
<div class="tablewrap"><table class="data swtable" id="swt"><thead><tr><th>Reported</th><th>Package</th><th>What goes wrong</th><th>Rating</th><th>Status</th><th>Report</th></tr></thead><tbody>
{"".join(_deflrow(f) for f in SW_SORTED)}</tbody></table></div>
{cu_html}
<p class="meta" style="display:block">List last updated {e(SW["updated"])}. Found something wrong here? <a href="/report.html?kind=comment">Write to us</a>.</p>
<p class="note"><b>Not investment advice.</b> This page says whether calculations in software packages are correct. It is not a recommendation about any strategy, product or security.</p>
<!--SCRIPT-->
<script>
const P=new URLSearchParams(location.search);['pkg','sig','status','by','q'].forEach(k=>{{if(P.get(k))document.getElementById(k).value=P.get(k);}});
function f(){{const q=document.getElementById('q').value.toLowerCase(),p=document.getElementById('pkg').value,g=document.getElementById('sig').value,s=document.getElementById('status').value,by=document.getElementById('by').value;let n=0;
document.querySelectorAll('#swt tbody tr').forEach(r=>{{const ok=(!p||r.dataset.pkg===p)&&(!g||r.dataset.sig===g)&&(!s||(s==='proposed'?r.dataset.fix==='proposed':r.dataset.status===s))&&(!by||r.dataset.by===by)&&(!q||r.dataset.q.includes(q));r.hidden=!ok;if(ok)n++;}});
document.getElementById('shown').textContent=`Showing ${{n}} of {n_sw} defects.`;}}
['q','pkg','sig','status','by'].forEach(id=>document.getElementById(id).addEventListener('input',f));f();
</script>
<!--/SCRIPT-->"""
_dp = page(f"Software defects — {NAME}", f"All {n_sw} defects Finance Errata has found in open-source finance software and reported to the maintainers on GitHub, with rating and fix status.", defl)
_m, _sc = _dp.split("<!--SCRIPT-->", 1); _sc, _rest = _sc.split("<!--/SCRIPT-->", 1)
(ROOT / "software" / "defects.html").write_text((_m + _rest).replace("</body></html>", _sc.strip() + "\n</body></html>"))

# ---------------------------------------------------------------- hand-written pages in pages/
# Each file starts with:  <!-- title: Page title | desc: One-line description -->
# %SCREENED% and %ENTRIES% are replaced with the current counts.
HDR = re.compile(r"^<!--\s*title:\s*(.*?)\s*\|\s*desc:\s*(.*?)\s*-->\n", re.S)
tops_opts = "".join(f'<option value="{e(k)}">{e(n)}</option>' for k, n in TOP["topics"])
n_pages = 0
for src in sorted((ROOT / "pages").rglob("*.html")):
    t = src.read_text()
    m = HDR.match(t)
    if not m:
        raise SystemExit(f"{src} has no title/desc header")
    title, desc = m.group(1), m.group(2)
    n_paper_entries = sum(1 for x in entries if x.get("type") != "software" and x["status"] != "withdrawn")
    n_sw_entries = sum(1 for x in entries if x.get("type") == "software")
    body = (t[m.end():].replace("%SW_DEFECTS%", str(n_sw)).replace("%SW_PACKAGES%", str(len(PK["packages"])))
            .replace("%SW_FIXED%", str(n_fixed_sw)).replace("%SW_ENTRIES%", str(n_sw_entries)).replace("%PAPER_ENTRIES%", str(n_paper_entries))
            .replace("%SW_PENDING%", str(n_sw - n_sw_entries)).replace("%SW_LATEST%", sw_latest_html).replace("%START_HERE%", start_here_html).replace("%LABEL_KEY%", LABEL_KEY).replace("%PENDING_TILE%", f'<div class="stats">{pending_tile_html}</div>' if pending_tile_html else ""))
    if n_sw == n_sw_entries:
        body = re.sub(r"; 0 more software defects join it[^.]*\.", ".", body)
    body = body.replace("%SCREENED%", str(CK["screened"])).replace("%N_PENDING%", str(n_pending)).replace("%ENTRIES%", str(n_named)).replace("%TOPIC_OPTIONS%", tops_opts)
    full_title = NAME if title == NAME else f"{title} — {NAME}"
    out = page(full_title, desc, body)
    # page scripts go after the footer so they run once the page exists
    if "<!--SCRIPT-->" in out:
        main_part, script = out.split("<!--SCRIPT-->", 1)
        script, rest = script.split("<!--/SCRIPT-->", 1)
        out = (main_part + rest).replace("</body></html>", script.strip() + "\n</body></html>")
    dest = ROOT / src.relative_to(ROOT / "pages")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(out)
    n_pages += 1
print(n_pages, "hand-written pages")
