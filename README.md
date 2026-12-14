# Finance Errata

Independent, tested checks of published research on retirement income and investing for retirees.
Adapted from [Climate Errata](https://github.com/klemmeri/climate-errata).

Not investment advice. The site checks whether published results hold up; it never recommends buying, selling or holding anything.

- Hosting: Netlify, static HTML, published from this repository. Netlify build command: none (the built pages are committed).
- Build: `python3 tools/build.py && python3 tools/sitemap.py` (sitemap.py also runs canonical.py).
- `pages/`: hand-written pages (Register home, How it works, Policies, Why backtests mislead, Write to us, Subscribe,
  Search, Discuss a DOI). Each starts with a `<!-- title: ... | desc: ... -->` line. build.py wraps them in
  `tools/head.html` and `tools/foot.html`, so the header, menu and "Not investment advice" notice are the same on
  every page. Edit the files in `pages/`, never the built copies at the top level.
- `data/register_rows.json`: the register. Fields are in `data/SCHEMA.md` (including paper type, data used and conflict flag).
- `data/checked.json`: the running "What we checked" count and the `cleared` list (papers where nothing reached Medium, 3 of 6, shown as "No substantive error found").
- `entries/<id>.html`, `entries.json`, `checked.html`, `topics/`, `updates.html`, `feed.xml`, `site-updates.xml`: built.
- `report.html` and `subscribe.html` use Netlify Forms (`contact`, `updates`). Turn on form detection once in the Netlify project.
- Comments: giscus on GitHub Discussions. Until the ids are filled in, every comment section shows a
  "comments not open yet, write to us" note instead. To switch comments on at launch:
  1. Make this repo public (Settings, General, Danger zone, Change visibility).
  2. Settings, General, Features: tick Discussions.
  3. Install the giscus app on the repo: https://github.com/apps/giscus
  4. At https://giscus.app enter `klemmeri/finance-errata`, choose the Announcements category, and copy
     `data-repo-id` and `data-category-id`.
  5. Replace both `TODO` values in `tools/giscus.html` and in `pages/doi.html`, run the build, and push.
- Visitor counts: Netlify Web Analytics (server-side, no script, no cookies). Turned on in the Netlify
  dashboard under Analytics & metrics > Analytics; no code change. The privacy section of policies.html
  describes it.
- `discussions.json` is refreshed by `.github/workflows/export-discussions.yml`.

Content: CC BY 4.0. Code: MIT. See LICENSE.md.

Maintained by Mark L. Morrissey, Ph.D.
