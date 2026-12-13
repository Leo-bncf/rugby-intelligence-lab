# Questions answered with the match events (notebook 07).
#
#   1. pairs:      how many minutes two players of a team were on the pitch together, and how many points
#                  the team scored and conceded in those minutes (per 80 minutes)
#   2. try build-ups: which players had an event (carry, pass, offload, line break...) in the 30 seconds
#                  before each try, and which pairs appear together most often
#   3. timing:     points scored in each 10-minute window of the match
#   4. lineouts:   where they were thrown, and how often the throwing team scored in the next 60 seconds
#
# Time is the continuous match time t_s (see events.py). All rates are "per 80 minutes" so that pairs
# with different minutes can be compared. Small minutes = very uncertain rates: I always show the minutes.

import pandas as pd

TRY_TYPES = ["Try", "Penalty Try"]
BUILD_UP_SECONDS = 30
NEXT_SECONDS = 60


def overlap(start1, end1, start2, end2):
    return max(0, min(end1, end2) - max(start1, start2))


def pairs_of_team(intervals, events, team):
    # For every pair of players of the team: seconds together, points for and against while both were on.
    mine = intervals[intervals["team"] == team]
    scoring = events[events["points"] > 0]
    rows = []
    for match_id, match_intervals in mine.groupby("match_id"):
        match_scoring = scoring[scoring["match_id"] == match_id]
        lines = match_intervals.to_dict("records")
        for i in range(len(lines)):
            for j in range(i + 1, len(lines)):
                a = lines[i]
                b = lines[j]
                if a["player_id"] == b["player_id"]:
                    continue
                start = max(a["start_s"], b["start_s"])
                end = min(a["end_s"], b["end_s"])
                if end <= start:
                    continue
                during = match_scoring[(match_scoring["t_s"] >= start) & (match_scoring["t_s"] < end)]
                points_for = during[during["team"] == team]["points"].sum()
                points_against = during[during["team"] != team]["points"].sum()
                names = sorted([a["name"], b["name"]])
                rows.append({"player_1": names[0], "player_2": names[1], "match_id": match_id,
                             "seconds": end - start, "points_for": points_for, "points_against": points_against})
    per_match = pd.DataFrame(rows)

    # Opponent problem: a pair that only played Namibia looks great. So I compare each pair with what the
    # whole team did in the SAME matches: expected points = the team's points per second in that match,
    # times the seconds the pair spent together in it.
    match_rate_for = {}
    match_rate_against = {}
    for match_id in per_match["match_id"].unique():
        match_events = events[events["match_id"] == match_id]
        length = match_events["t_s"].max()
        match_rate_for[match_id] = match_events[match_events["team"] == team]["points"].sum() / length
        match_rate_against[match_id] = match_events[match_events["team"] != team]["points"].sum() / length
    per_match["expected_for"] = per_match["seconds"] * per_match["match_id"].map(match_rate_for)
    per_match["expected_against"] = per_match["seconds"] * per_match["match_id"].map(match_rate_against)

    pairs = per_match.groupby(["player_1", "player_2"]).agg(
        matches=("match_id", "nunique"), seconds=("seconds", "sum"),
        points_for=("points_for", "sum"), points_against=("points_against", "sum"),
        expected_for=("expected_for", "sum"), expected_against=("expected_against", "sum")).reset_index()
    pairs["minutes"] = (pairs["seconds"] / 60).round(1)
    pairs["for_per_80"] = (pairs["points_for"] / pairs["seconds"] * 4800).round(1)
    pairs["against_per_80"] = (pairs["points_against"] / pairs["seconds"] * 4800).round(1)
    pairs["margin_per_80"] = pairs["for_per_80"] - pairs["against_per_80"]
    expected_margin = (pairs["expected_for"] - pairs["expected_against"]) / pairs["seconds"] * 4800
    pairs["expected_margin_per_80"] = expected_margin.round(1)
    pairs["margin_vs_expected"] = (pairs["margin_per_80"] - pairs["expected_margin_per_80"]).round(1)
    return pairs.drop(columns=["seconds", "expected_for", "expected_against"])


def team_rates(intervals, events, team):
    # The team's own points per 80 minutes over all its matches, to compare pairs with.
    match_ids = intervals[intervals["team"] == team]["match_id"].unique()
    seconds = 0
    points_for = 0
    points_against = 0
    for match_id in match_ids:
        match_events = events[events["match_id"] == match_id]
        seconds = seconds + match_events["t_s"].max()
        points_for = points_for + match_events[match_events["team"] == team]["points"].sum()
        points_against = points_against + match_events[match_events["team"] != team]["points"].sum()
    return {"minutes": round(seconds / 60), "for_per_80": round(points_for / seconds * 4800, 1),
            "against_per_80": round(points_against / seconds * 4800, 1)}


def try_build_ups(events, players, team):
    # Players of the team with at least one event in the 30 seconds before each of its tries.
    names = players.drop_duplicates("player_id").set_index("player_id")["name"]
    tries = events[(events["team"] == team) & (events["type"].isin(TRY_TYPES))]
    rows = []
    for _, t in tries.iterrows():
        before = events[(events["match_id"] == t["match_id"]) & (events["team"] == team)
                        & (events["t_s"] >= t["t_s"] - BUILD_UP_SECONDS) & (events["t_s"] <= t["t_s"])
                        & (events["player_id"].notna())]
        involved = []
        for player_id in before["player_id"].unique():
            if player_id in names.index:
                involved.append(names[player_id])
        rows.append({"match_id": t["match_id"], "t_s": t["t_s"], "scorer": names.get(t["player_id"], "?"),
                     "players_involved": sorted(involved)})
    return pd.DataFrame(rows)


def pairs_in_build_ups(build_ups):
    counts = {}
    for players in build_ups["players_involved"]:
        for i in range(len(players)):
            for j in range(i + 1, len(players)):
                key = (players[i], players[j])
                counts[key] = counts.get(key, 0) + 1
    rows = []
    for (a, b), n in counts.items():
        rows.append({"player_1": a, "player_2": b, "tries_built_together": n})
    return pd.DataFrame(rows).sort_values("tries_built_together", ascending=False).reset_index(drop=True)


def points_by_window(events, team=None):
    # Points in each 10-minute window of the match clock (70+ includes extra time).
    scoring = events[events["points"] > 0].copy()
    if team is not None:
        scoring = scoring[scoring["match_id"].isin(events[events["team"] == team]["match_id"].unique())]
        scoring["side"] = (scoring["team"] == team).map({True: team, False: "opponents"})
    else:
        scoring["side"] = "all teams"
    minute = (scoring["clock_s"] // 60).clip(upper=79)
    scoring["window"] = (minute // 10 * 10).astype(int).astype(str) + "-" + (minute // 10 * 10 + 10).astype(int).astype(str)
    return scoring.pivot_table(index="window", columns="side", values="points", aggfunc="sum", fill_value=0)


def lineout_outcomes(events):
    # For each lineout: zone (from the throwing team's attacking direction) and whether the throwing team
    # scored points / a try in the next 60 seconds of match time, before the other team scored.
    lineouts = events[events["type"] == "Lineout throw"].copy()
    scoring = events[events["points"] > 0]
    zones = []
    scored = []
    tried = []
    for _, lo in lineouts.iterrows():
        if lo["attack_x"] >= 78:
            zones.append("opponent 22")
        elif lo["attack_x"] >= 50:
            zones.append("opponent half")
        elif lo["attack_x"] >= 22:
            zones.append("own half")
        else:
            zones.append("own 22")
        after = scoring[(scoring["match_id"] == lo["match_id"]) & (scoring["t_s"] > lo["t_s"])
                        & (scoring["t_s"] <= lo["t_s"] + NEXT_SECONDS)]
        first = after.head(1)
        scored.append(len(first) > 0 and first["team"].iloc[0] == lo["team"])
        tried.append(len(first) > 0 and first["team"].iloc[0] == lo["team"] and first["type"].iloc[0] in TRY_TYPES)
    lineouts["zone"] = zones
    lineouts["scored_next_60s"] = scored
    lineouts["try_next_60s"] = tried
    return lineouts
