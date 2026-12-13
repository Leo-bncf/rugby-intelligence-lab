# Builds the event tables: download the 48 match timelines (once), then events, players, time on the
# pitch, and checks against the team statistics.
#
#     python scripts/build_events.py
#
# Files written (World Rugby data: private study only, never shared):
#   data/derived/events.csv            one line per event (type, time, team, player, place)
#   data/derived/players.csv           players of each match (name, number, position, starter)
#   data/derived/on_pitch.csv          when each player was on the pitch
#   data/processed/event_checks.csv    events compared with the team statistics

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import data_loader, events  # noqa: E402

matches = data_loader.load_tournament_matches()
for match_id in matches["match_id"]:
    data_loader.fetch_match_timeline(int(match_id))
print(len(matches), "timelines on disk")

all_events, players, on_pitch, checks = events.build_all()
all_events.to_csv(os.path.join(data_loader.DERIVED_DIR, "events.csv"), index=False)
players.to_csv(os.path.join(data_loader.DERIVED_DIR, "players.csv"), index=False)
on_pitch.to_csv(os.path.join(data_loader.DERIVED_DIR, "on_pitch.csv"), index=False)
checks.to_csv(os.path.join(data_loader.PROCESSED_DIR, "event_checks.csv"), index=False)

print(len(all_events), "events,", players["player_id"].nunique(), "players")
for a, b in [("points_events", "points_stats"), ("tries_events", "tries_stats"),
             ("linebreaks_events", "clean_breaks_stats"), ("lineouts_events", "lineouts_stats")]:
    same = (checks[a] == checks[b]).sum()
    print(f"   {a} = {b}: {same} of {len(checks)} team-matches")
print("   time with 15 players on the pitch (median over team-matches):", checks["share_of_time_with_15"].median())
if (checks["points_events"] != checks["points_stats"]).any():
    print("ERROR: the points of the events do not add up to the score")
    sys.exit(1)
