# Register rows (`data/register_rows.json`)

One object per finding. Only findings rated Medium or High (S + R + C of 3 or more) go here, and only after the
author has replied, the issue is already public, or three weeks have passed since first contact. `tools/build.py`
stops with an error if a row scores below 3.

| Field | Required | Meaning |
| --- | --- | --- |
| `row` | yes | Our row number (integer, never reused). Keys `about.json`, `disputes.json` and topic tags (`row:<n>`). |
| `target` | yes | Short citation shown as the title, e.g. `Smith and Jones (2024), Journal of Financial Planning`. |
| `target_doi` | no | The paper's own DOI. Links the entry to its Discuss-a-DOI page. |
| `paper_type` | yes | `journal` or `working` (SSRN or other working paper; shown with a "not peer reviewed" note). |
| `data_used` | yes | `original` (the paper's own data or code) or `stand-in` (public data in place of paid data). |
| `data_note` | no | Which stand-in, and how close our rebuild came to the paper's numbers. Expected whenever `data_used` is `stand-in`. |
| `conflict` | yes | `true` for papers on covered calls, cash-secured puts, the wheel, RMDs or Roth conversions. Adds the conflict-of-interest note. |
| `found` | yes | What we found, in one or two plain sentences. |
| `verdict` | yes | `Real error`, or a short phrase such as `Real error; headline weakened`. |
| `outcome` | yes | `Reported`, `Acknowledged`, `Disputed`, `Fixed` or `Fixed (<where>)`, `Withdrawn`. |
| `S`, `R`, `C` | yes | Severity, Reach, Confidence, 0 to 2 each (rubric on about.html#significance). |
| `basis` | yes | One line explaining the three scores. |
| `reported` | yes | How the authors were contacted, e.g. `Email to corresponding author`. |
| `sd` | yes | Date first contacted (YYYY-MM-DD). Used for sorting and "Reported" on the site. |
| `date` | yes | Date shown in the facts table (usually the date published here). |
| `updated` | no | Date of the last change to the entry (feeds). Defaults to `sd`. |
| `link` | no | Any public link: erratum, published comment. |
| `doi` | no | DOI of our own write-up and code (e.g. Zenodo). |
| `fix` | no | `{"date": ..., "fixed_in": "Erratum, FAJ 2027", "fixed_in_url": "https://..."}` once corrected. |

Other data files:

- `about.json`: `{"<row>": "What the paper claims, in one or two sentences."}`
- `disputes.json`: `{"<row>": "Our summary of the authors' position (only with their permission)."}`
- `topics.json`: topic list and `tags`, e.g. `"row:1": ["withdrawal", "backtests"]` (up to two).
- `checked.json`: the running screened count, plus `cleared` (papers with nothing at Medium or above, listed as "No substantive error found"). Papers with a Medium or High finding are never listed here.
- `site_updates.json`: changes to the website itself (newest first).
- `custom_entries.json`: hand-written entry pages (rarely needed).
- `writeups/<entry-id>.html`: optional longer write-up shown on the entry page.

## Software defects (`data/software_findings.json`): who wrote the fix

Every defect with `fix_stage` of `proposed`, `merged` or `released` must also carry:

| Field | Required | Meaning |
| --- | --- | --- |
| `fix_by` | yes, when a fix exists | `maintainer` (a maintainer or committer of the project wrote the fix), `us` (Finance Errata opened it, from the klemmeri GitHub account) or `contributor` (an outside contributor wrote it). `tools/build.py` stops with an error if it is missing or invalid. |
| `fix_url` | no | Link to the fix pull request or commit. |
| `fix_author` | no | GitHub name of the person who wrote the fix, for `maintainer` and `contributor`. |

How to fill it in: check the author of the linked fix pull request or commit upstream. A pull request opened from `klemmeri` is `us`. If a maintainer takes over or rewrites a contributor's fix, record who wrote the merged code. The site shows it in the Status column of the defects list, on each entry and package page, and as the "Who wrote the fix" filter.

## Software defects: plain-language fields (added 15 Dec 2026)

Every defect in `data/software_findings.json` must carry two fields for visitors who are not programmers. `tools/build.py` stops if either is missing.

| Field | Meaning |
| --- | --- |
| `headline` | A short title in everyday words, no function names (e.g. `Year-to-date return wrong when a month has no prices`). Shown after the package name as the entry title. |
| `plain` | One or two sentences saying what goes wrong and, where we verified it, by how much, with an everyday example. Shown first on the entry, the home page and the defects list. |

Keep both no broader than `what`: no claims about who uses the function, no claims about papers, no advice. `where` and `what` stay as the technical detail further down.

## Software defects: maintainers who disagree (added 15 Dec 2026)

| Field | Meaning |
| --- | --- |
| `maintainer_view` | Optional. `intended` when the maintainers reply that the behavior is by design, `declined` when they close the report without a change. The defect then shows as "Maintainers disagree" and stays listed, with their reply linked from the issue. Leave it out otherwise. If a maintainer shows that our finding is wrong, remove the row from the public list and record the withdrawal on the Site updates page instead. |
