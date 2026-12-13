# Builds data/reference/rwc2023_matches.csv: the 48 matches of the 2023 World Cup.
#
#     python scripts/build_reference.py
#
# The file only holds public facts (date, venue, teams, final score), so it can be shared.

import os
import sys
from datetime import datetime, timezone

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import data_loader  # noqa: E402


def stage_name(phase):
    # "Quarter-final 4" -> "Quarter-final". Pools ("Pool A") and finals keep their name.
    if phase.startswith("Pool"):
        return phase
    if phase[-1].isdigit():
        return phase.rsplit(" ", 1)[0]
    return phase


rows = []
for match in data_loader.fetch_match_list():
    if match.get("competition") != data_loader.COMPETITION:
        continue  # the list also contains other competitions
    team_1 = match["teams"][0]
    team_2 = match["teams"][1]
    kickoff = datetime.fromtimestamp(match["time"]["millis"] / 1000, timezone.utc)
    rows.append({
        "match_id": int(match["matchId"]),
        "date": match["time"]["label"],
        "kickoff_utc": kickoff.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stage": stage_name(match["eventPhase"]),
        "phase": match["eventPhase"],
        "match_number": int(match["description"].split()[-1]),
        "venue": match["venue"]["name"],
        "city": match["venue"]["city"],
        "team_1": team_1["name"], "team_1_code": team_1["abbreviation"],
        "team_2": team_2["name"], "team_2_code": team_2["abbreviation"],
        "score_1": match["scores"][0], "score_2": match["scores"][1],
    })

table = pd.DataFrame(rows).sort_values("match_number")
if len(table) != 48:
    print(f"ERROR: expected 48 matches, found {len(table)}")
    sys.exit(1)
table.to_csv(data_loader.TOURNAMENT_CSV, index=False)
print(f"wrote {data_loader.TOURNAMENT_CSV}: {len(table)} matches")
print(table["stage"].value_counts().to_string())
