# Turning the raw JSON files into tables.
#
# I make two tables:
#   1. a LONG table: one line per (match, team, statistic). It keeps every statistic
#      of the feed, untouched. It is my audit trail.
#   2. a WIDE table: one line per (match, team), with only the variables of my data
#      dictionary, renamed with readable names.
#
# Missing values
# --------------
# The feed never stores a zero: it just leaves the statistic out. For example Namibia
# scored 0 points against France and has no "Points" at all. So:
#   - a missing COUNT or METRES statistic means 0 (and I write down every time I do this);
#   - a missing SHARE (possession, a success rate...) stays empty, because 0% is not a
#     safe guess. One exception: a goal-kicking success rate is 0 when the team tried
#     goal kicks and missed them all (that is arithmetic, not a guess).

import numpy as np
import pandas as pd


def raw_to_long(raw):
    match = raw["match"]
    teams = match["teams"]
    team_stats = raw["teamStats"]

    rows = []
    # The two teams are in the same order in "teams" and in "teamStats".
    # I checked this: each team's "Points" equals the official score.
    for side in [0, 1]:
        team = teams[side]
        opponent = teams[1 - side]
        for key, value in team_stats[side]["stats"].items():
            rows.append({
                "match_id": int(match["matchId"]),
                "team": team["name"],
                "team_code": team["abbreviation"],
                "opponent": opponent["name"],
                "side": side,
                "stat_key": key,
                "value": float(value),
            })
    return pd.DataFrame(rows)


def long_to_wide(long, dictionary):
    # One column per feed statistic, one line per (match, team).
    id_columns = ["match_id", "team", "team_code", "opponent", "side"]
    by_key = long.pivot_table(index=id_columns, columns="stat_key", values="value", aggfunc="first")

    wide = pd.DataFrame(index=by_key.index)
    filled_with_zero = []

    for _, variable in dictionary.iterrows():
        column = variable["column"]
        # A dictionary line can add two feed statistics, e.g. "TurnoverOwnHalf+TurnoverOppHalf".
        keys = variable["source_key"].split("+")

        total = pd.Series(0.0, index=by_key.index)
        for key in keys:
            key = key.strip()
            if key in by_key.columns:
                values = by_key[key]
            else:
                values = pd.Series(np.nan, index=by_key.index)

            if variable["kind"] in ["count", "metres"]:
                # Write down every value I replace by 0.
                for index in values[values.isna()].index:
                    line = dict(zip(id_columns, index))
                    line["column"] = column
                    line["source_key"] = key
                    filled_with_zero.append(line)
                values = values.fillna(0.0)

            total = total + values
        wide[column] = total

    wide = wide.reset_index()
    wide = wide.sort_values(["match_id", "side"]).reset_index(drop=True)

    rate_lines = fill_zero_success_rates(wide)
    report = pd.DataFrame(filled_with_zero + rate_lines, columns=id_columns + ["column", "source_key"])
    return wide, report


def fill_zero_success_rates(wide):
    # Goal-kicking success = 0 when the team attempted goal kicks and none went over.
    attempts = (wide["conversions"] + wide["conversions_missed"]
                + wide["penalty_goals"] + wide["penalty_goals_missed"])
    successes = wide["conversions"] + wide["penalty_goals"]
    to_fill = wide["goal_kick_success"].isna() & (attempts > 0) & (successes == 0)

    lines = []
    for i in wide.index[to_fill]:
        lines.append({"match_id": wide.at[i, "match_id"], "team": wide.at[i, "team"],
                      "team_code": wide.at[i, "team_code"], "opponent": wide.at[i, "opponent"],
                      "side": wide.at[i, "side"], "column": "goal_kick_success",
                      "source_key": "KickPercentSuccess (0% left out by the feed)"})
    wide.loc[to_fill, "goal_kick_success"] = 0.0
    return lines


def add_match_context(wide, matches):
    # Add the date, stage and venue of each match.
    context = matches[["match_id", "date", "stage", "venue", "city"]]
    return context.merge(wide, on="match_id", how="right")
