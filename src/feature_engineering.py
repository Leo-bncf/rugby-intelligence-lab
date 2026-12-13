# New variables computed from the statistics ("features").
#
# Counts mix STYLE and VOLUME: a team that has the ball 60% of the time naturally
# makes more carries and fewer tackles. Ratios such as "metres per carry" say more
# about HOW WELL a team did something. They do not remove the effect of the opponent
# (Namibia is not South Africa); that is handled later, in analysis.py.
#
# If a ratio would divide by 0, I leave it empty (NaN) instead of writing infinity.

import numpy as np
import pandas as pd

# The formula of every feature, written out so it can be checked by hand.
FORMULAS = [
    ("metres_per_carry", "carry_metres / carries"),
    ("gainline_success", "carries_over_gainline / (carries_over_gainline + carries_short_of_gainline)"),
    ("offload_rate", "offloads / carries"),
    ("tackle_completion", "tackles_made / (tackles_made + tackles_missed)"),
    ("territory_minus_possession", "territory - possession"),
    ("kick_pass_ratio", "kicks_from_hand / passes"),
    ("metres_per_kick", "kick_metres / kicks_from_hand"),
    ("kick_retention", "kicks_retained / kicks_from_hand"),
    ("quick_ruck_share", "rucks_0_3s / (rucks_0_3s + rucks_3_6s + rucks_6s_plus)"),
    ("ruck_retention", "rucks_won / rucks_total"),
    ("scrum_success", "scrums_won / scrums_total"),
    ("lineout_success", "lineouts_won / lineouts_total"),
    ("dominant_tackle_share", "dominant_tackles / tackles_made"),
    ("opp22_event_share", "attacking_events_opp_22 / all attacking events (zones A to D)"),
    ("points_per_10_opp22_events", "10 * points / attacking_events_opp_22"),
    ("turnover_balance", "turnovers_won - turnovers_conceded"),
]


def divide(a, b):
    # a / b, but empty (NaN) when b is 0.
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    out = np.full(len(a), np.nan)
    ok = b != 0
    out[ok] = a[ok] / b[ok]
    return out


def add_team_features(wide):
    d = wide.copy()
    d["metres_per_carry"] = divide(d["carry_metres"], d["carries"])
    d["gainline_success"] = divide(d["carries_over_gainline"],
                                   d["carries_over_gainline"] + d["carries_short_of_gainline"])
    d["offload_rate"] = divide(d["offloads"], d["carries"])
    d["tackle_completion"] = divide(d["tackles_made"], d["tackles_made"] + d["tackles_missed"])
    d["territory_minus_possession"] = d["territory"] - d["possession"]
    d["kick_pass_ratio"] = divide(d["kicks_from_hand"], d["passes"])
    d["metres_per_kick"] = divide(d["kick_metres"], d["kicks_from_hand"])
    d["kick_retention"] = divide(d["kicks_retained"], d["kicks_from_hand"])
    d["quick_ruck_share"] = divide(d["rucks_0_3s"], d["rucks_0_3s"] + d["rucks_3_6s"] + d["rucks_6s_plus"])
    d["ruck_retention"] = divide(d["rucks_won"], d["rucks_total"])
    d["scrum_success"] = divide(d["scrums_won"], d["scrums_total"])
    d["lineout_success"] = divide(d["lineouts_won"], d["lineouts_total"])
    d["dominant_tackle_share"] = divide(d["dominant_tackles"], d["tackles_made"])
    all_events = (d["attacking_events_own_22"] + d["attacking_events_own_half"]
                  + d["attacking_events_opp_half"] + d["attacking_events_opp_22"])
    d["opp22_event_share"] = divide(d["attacking_events_opp_22"], all_events)
    d["points_per_10_opp22_events"] = 10 * divide(d["points"], d["attacking_events_opp_22"])
    d["turnover_balance"] = d["turnovers_won"] - d["turnovers_conceded"]
    return d


def feature_formulas():
    return pd.DataFrame(FORMULAS, columns=["feature", "formula"])


def france_vs_opponent(team_features, columns):
    # One line per France match: fra_x (France), opp_x (opponent), diff_x = fra_x - opp_x.
    # The difference removes what both teams shared that day (weather, referee, pace of the game).
    france_rows = team_features[team_features["team"] == "France"]
    lines = []
    for _, fra in france_rows.iterrows():
        same_match = team_features[team_features["match_id"] == fra["match_id"]]
        opp = same_match[same_match["team"] != "France"].iloc[0]
        line = {"match_id": fra["match_id"], "date": fra["date"], "stage": fra["stage"],
                "venue": fra["venue"], "opponent": fra["opponent"]}
        for column in columns:
            line["fra_" + column] = fra[column]
            line["opp_" + column] = opp[column]
            line["diff_" + column] = fra[column] - opp[column]
        line["points_margin"] = fra["points"] - opp["points"]
        lines.append(line)
    return pd.DataFrame(lines)
