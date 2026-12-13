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
    return "reported", "Reported (open)"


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

SW = json.load(open(ROOT / "data/software_findings.json"))
_UP = {"new": ("Newly found", "st-reported"), "previously": ("Previously reported", "st-known"),
       "rediscovered": ("Rediscovered", "st-acknowledged"), "fixed": ("Fixed", "st-fixed")}
def _sw(f):
    lab, cls = _UP[f["upstream"]]
    prev = f'<p class="meta" style="display:block;margin:6px 0 0">{e(f["previously_note"])}</p>' if f.get("previously_note") else ""
    return (f'<article class="entry"><h3>{e(f["package"])} <span class="meta">({e(f["lang"])})</span>: {e(f["where"])}</h3>'
            f'<div class="meta"><span class="pill status {cls}">{lab}</span>'
            f'<span class="pill sig">Rating: {e(f["rating"])} ({e(f["score"])}/6)</span>'
            f'<span>Reported {e(f["reported"])}</span><span>Versions: {e(f["versions"])}</span></div>'
            f'<p style="margin:6px 0 0">{e(f["what"])}</p>{prev}'
            f'<p style="margin:6px 0 0"><a href="{e(f["link"])}">{e(f["link_text"])}</a> · Upstream: {e(f["state"])}</p></article>')
n_sw = len(SW["findings"]); n_pk = len({f["package"] for f in SW["findings"]})
sw_html = f"""<h2 id="software-findings">Software defects we found</h2>
<p>Since then we have worked through more of the open-source libraries used for portfolio analysis and optimization. Below are the {n_sw} defects in {n_pk} packages that we have confirmed by rerunning the code ourselves, rated Medium or High on our <a href="/about.html#significance">six-point scale</a>, and reported to the maintainers on GitHub. Each entry links to the public issue, which has a runnable example.</p>
<div class="note"><p style="margin:0"><b>The maintainers have been told.</b> Every defect here was reported on the project&rsquo;s public GitHub page before it was listed, and the maintainers have time to look at it and fix it. We will update each entry when it is fixed or if the maintainers disagree. A listing says that one function gave a wrong result in the versions shown. It is not a verdict on the package as a whole, and these are volunteer projects that many people rely on. &ldquo;Newly found&rdquo; means we found no earlier report in the project&rsquo;s issues and pull requests.</p></div>
<p>We make no claim here about any paper, report or result that may have used these functions. (Some test data are option-income indexes; see our <a href="/policies.html#conflicts">conflicts of interest</a>.)</p>
{"".join(_sw(f) for f in SW["findings"])}
<p class="meta" style="display:block">List last updated {e(SW["updated"])}. Found something wrong here? <a href="/report.html?kind=comment">Write to us</a>.</p>"""
body = f"""<h1>What we checked</h1>
<p class="lede">A running count of the papers we have screened{since}. Papers with a tested finding rated Medium or High are named only on the <a href="/">register</a>, after the authors have replied or three weeks have passed. Papers where our checks found no substantive error are listed below, followed by the <a href="#software-findings">software defects we have found and reported</a>.</p>
<div class="counter">
<div class="stat"><b>{CK['screened']}</b><span>papers screened</span></div>
<div class="stat"><b>{CK['with_authors']}</b><span>findings with the authors, inside the three-week window</span></div>
<div class="stat"><b>{n_named}</b><span>entries on the register</span></div>
</div>
<p class="meta" style="display:block">Last updated {e(CK['updated'])}.</p>
<h2>What the count means</h2>
<p>We work down a fixed, ranked list of retirement and income papers, built from the open OpenAlex index before any paper is read (see <a href="/about.html#screen">How the screen works</a>). A paper counts as screened once we have read it in full and either found nothing to test, tested a concern and dropped it, or taken a finding forward.</p>
<p>Most papers pass. When nothing we test in a paper scores Medium (3 of 6) or higher, we list it below as &ldquo;No substantive error found&rdquo; and don&rsquo;t contact its authors. That means only that the things we tested held up. It is not an endorsement of the paper or its conclusions, and it doesn&rsquo;t rule out errors we didn&rsquo;t test for. A paper with a Medium or High finding is named only through its register entry; if we don&rsquo;t take such a finding forward, the paper is counted here but not named.</p>
<p>The numbers are small at first, so the share of papers with findings says little until the count grows. The list is weighted toward widely cited work, which is where an error matters most; it is not a random sample of the literature.</p>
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
    body = t[m.end():].replace("%SCREENED%", str(CK["screened"])).replace("%ENTRIES%", str(n_named)).replace("%TOPIC_OPTIONS%", tops_opts)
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
