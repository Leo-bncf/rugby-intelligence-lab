# Writes docs/DATA_DICTIONARY.md from data/reference/data_dictionary.csv.
#
#     python scripts/render_data_dictionary.py
#
# The CSV is the file the code reads; this script only makes it readable.
# Edit the CSV, then run this script.

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import data_loader, feature_engineering  # noqa: E402

HEADER = """# Data dictionary

> Generated from `data/reference/data_dictionary.csv` by `scripts/render_data_dictionary.py`.
> Edit the CSV, not this file. This project was built with the help of an AI assistant (Claude, by Anthropic).

Each line of the data is one team in one match (96 lines = 48 matches x 2 teams). Every variable comes from
the World Rugby match centre, with statistics supplied by Opta (see [PROVENANCE.md](PROVENANCE.md)).

## How sure I am of each definition (`basis` column)

| basis | meaning |
|---|---|
| `verified-in-data` | I checked the meaning with a rule that holds on every line (see [DATA_FINDINGS.md](DATA_FINDINGS.md)). |
| `inferred-from-data` | The obvious meaning was wrong; the definition given is the one the data supports. |
| `opta-convention` | The usual Opta meaning, in my own words. The feed comes with no glossary, so this is an informed reading, not an official definition. |
| `unclear` | I could not establish the meaning. Not used for conclusions. |

## Conventions

* Shares are fractions between 0 and 1 (0.49 = 49%), as in the feed.
* The feed leaves out zeros. A missing count or metres value is set to 0 (every case is listed in
  `data/processed/imputed_zeros.csv`); a missing share stays empty.
* `source_key` is the name in the feed; `A+B` means the column is the sum of two feed statistics.
* `data/processed/team_match_stats_long.csv` keeps every statistic of the feed; only the variables below are
  renamed and used in the analysis.

"""

dictionary = data_loader.load_data_dictionary()
lines = [HEADER]
for category, group in dictionary.groupby("category", sort=False):
    lines.append("## " + category.replace("_", " ").capitalize() + "\n")
    lines.append("| column | feed key | kind | unit | definition | basis | caveat |")
    lines.append("|---|---|---|---|---|---|---|")
    for _, r in group.iterrows():
        lines.append(f"| `{r['column']}` | `{r['source_key']}` | {r['kind']} | {r['unit']} | {r['definition']} "
                     f"| {r['definition_basis']} | {r['caveat']} |")
    lines.append("")

lines.append("## Computed features (`data/derived/`)\n")
lines.append("Computed in `src/feature_engineering.py`. A division by 0 gives an empty value.\n")
lines.append("| feature | formula |")
lines.append("|---|---|")
for name, formula in feature_engineering.FORMULAS:
    lines.append(f"| `{name}` | `{formula}` |")
lines.append("\nIn `france_vs_opponent.csv` each variable appears as `fra_x`, `opp_x` and "
             "`diff_x = fra_x - opp_x`; `points_margin = fra_points - opp_points`.\n")

out = os.path.join(data_loader.PROJECT_ROOT, "docs", "DATA_DICTIONARY.md")
with open(out, "w") as f:
    f.write("\n".join(lines))
print(f"wrote {out} ({len(dictionary)} variables)")
