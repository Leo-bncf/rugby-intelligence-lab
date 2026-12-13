# Tactics from the match events: possessions, phases, kick or keep, exits from the own 22.
#
# Who has the ball at each event? The feed does not say it, so I checked each event type against the
# official team statistics (notebook 08):
#   Ruck, Kick, Offload, Defender beaten, Linebreak, Lineout throw, Try ... -> the team WITH the ball
#   Tackle   -> the DEFENDING team (the tackler)
#   Turnover -> the team that LOST the ball
# A possession is a run of events where the same team has the ball. It ends when the other team has it.
#
# For every possession I keep: the team, where it started (attack_x from that team's point of view:
# 0 = its own try line, 100 = the opponent's), the number of rucks (phases), how it ended, its points, and
# the furthest point the ball reached (max_x), counting where kicks landed.

import pandas as pd

WITH_BALL = ["Ruck", "Kick", "Offload", "Defender beaten", "Linebreak", "Lineout throw", "Try", "Penalty Try",
             "Conversion", "Missed Conversion", "Penalty", "Missed Penalty", "Drop goal", "Restart", "Turnover"]
NEXT_SECONDS = 60


def team_with_ball(event, teams):
    if event["type"] == "Tackle":
        for team in teams:
            if team != event["team"]:
                return team
    if event["type"] in WITH_BALL:
        return event["team"]
    return None   # substitutions, cards, match status...


def position_for(event, team):
    # attack_x of the event, seen from `team` (the feed's attack_x is from the event's own team).
    if pd.isna(event["attack_x"]):
        return None
    if event["team"] == team:
        return event["attack_x"]
    return 100 - event["attack_x"]


def zone_of(x):
    if x is None:
        return "unknown"
    if x < 22:
        return "own 22"
    if x < 50:
        return "own half"
    if x < 78:
        return "opponent half"
    return "opponent 22"


def possessions_of_match(match_events):
    match_events = match_events.sort_values("t_s").reset_index(drop=True)
    teams = [t for t in match_events["team"].dropna().unique()]
    rows = []
    current = None
    for _, e in match_events.iterrows():
        team = team_with_ball(e, teams)
        if team is None:
            if current is not None and e["points"] > 0:
                current["points"] += 0   # points always come with a scoring event, handled below
            continue
        if current is None or team != current["team"]:
            if current is not None:
                rows.append(current)
            current = {"match_id": e["match_id"], "team": team, "start_s": e["t_s"], "end_s": e["t_s"],
                       "start_x": position_for(e, team), "start_type": e["type"], "rucks": 0, "kicks": 0,
                       "points": 0, "tries": 0, "last_type": e["type"], "max_x": position_for(e, team)}
        current["end_s"] = e["t_s"]
        current["last_type"] = e["type"]
        if e["type"] == "Ruck":
            current["rucks"] += 1
        if e["type"] == "Kick":
            current["kicks"] += 1
        if e["points"] > 0 and e["team"] == team:
            current["points"] += e["points"]
            if e["type"] in ["Try", "Penalty Try"]:
                current["tries"] += 1
        x = position_for(e, team)
        if x is not None and (current["max_x"] is None or x > current["max_x"]):
            current["max_x"] = x
        # A kick moves the ball to where it lands: that also counts for "how far did the ball get".
        if e["type"] == "Kick" and pd.notna(e["end_x"]) and e["team"] == team:
            if e["attacks_high_x"] == True:  # noqa: E712
                landing = e["end_x"]
            else:
                landing = 100 - e["end_x"]
            if current["max_x"] is None or landing > current["max_x"]:
                current["max_x"] = landing
    if current is not None:
        rows.append(current)
    possessions = pd.DataFrame(rows)

    # How each possession ended.
    endings = []
    for _, p in possessions.iterrows():
        if p["tries"] > 0:
            endings.append("try")
        elif p["points"] > 0:
            endings.append("kick at goal")
        elif p["last_type"] == "Kick":
            endings.append("kick")
        elif p["last_type"] == "Turnover":
            endings.append("turnover")
        else:
            endings.append("other (penalty, lineout lost...)")
    possessions["ending"] = endings
    possessions["start_zone"] = [zone_of(x) for x in possessions["start_x"]]
    return possessions


def all_possessions(events):
    parts = []
    for match_id, match_events in events.groupby("match_id"):
        parts.append(possessions_of_match(match_events))
    return pd.concat(parts, ignore_index=True)


def kicks_with_outcome(events, possessions):
    # Every kick in open play with its zone, its length and whether the kicking team kept the ball
    # (the possession went on after the kick) or lost it.
    kicks = events[events["type"] == "Kick"].copy()
    kept = []
    for _, k in kicks.iterrows():
        mine = possessions[(possessions["match_id"] == k["match_id"]) & (possessions["team"] == k["team"])
                           & (possessions["start_s"] <= k["t_s"]) & (possessions["end_s"] >= k["t_s"])]
        if len(mine) == 0:
            kept.append(None)
        else:
            kept.append(bool(mine.iloc[0]["end_s"] > k["t_s"] or mine.iloc[0]["last_type"] != "Kick"))
    kicks["kept_ball"] = kept
    kicks["zone"] = [zone_of(x) for x in kicks["attack_x"]]
    return kicks


def own_22_exits(events, possessions):
    # Possessions that started in the team's own 22: how they ended, and whether the opponent scored
    # in the 60 seconds after the end of the possession.
    exits = possessions[possessions["start_zone"] == "own 22"].copy()
    scoring = events[events["points"] > 0]
    conceded = []
    for _, p in exits.iterrows():
        after = scoring[(scoring["match_id"] == p["match_id"]) & (scoring["team"] != p["team"])
                        & (scoring["t_s"] > p["end_s"]) & (scoring["t_s"] <= p["end_s"] + NEXT_SECONDS)]
        conceded.append(int(after["points"].sum()))
    exits["opponent_points_next_60s"] = conceded
    exits["reached_own_half_or_beyond"] = exits["max_x"] >= 22
    return exits


def team_match_tactics(possessions, events, matches):
    # One line per team and match with tactical numbers, so France can be compared with the tournament
    # (and adjusted for the opponent with analysis.france_profile, as in notebook 03).
    opponents = {}
    for _, m in matches.iterrows():
        opponents[(m["match_id"], m["team_1"])] = m["team_2"]
        opponents[(m["match_id"], m["team_2"])] = m["team_1"]
    kicks = kicks_with_outcome(events, possessions)
    linebreaks = events[events["type"] == "Linebreak"]
    scoring = events[events["points"] > 0]
    rows = []
    for (match_id, team), p in possessions.groupby(["match_id", "team"]):
        own_half = p[p["start_zone"].isin(["own 22", "own half"])]
        own_22 = p[p["start_zone"] == "own 22"]
        opp_22 = p[p["start_zone"] == "opponent 22"]
        my_kicks = kicks[(kicks["match_id"] == match_id) & (kicks["team"] == team)]
        # points in the 60 seconds after each of my line breaks
        lb_points = 0
        my_lb = linebreaks[(linebreaks["match_id"] == match_id) & (linebreaks["team"] == team)]
        for _, lb in my_lb.iterrows():
            after = scoring[(scoring["match_id"] == match_id) & (scoring["team"] == team)
                            & (scoring["t_s"] >= lb["t_s"]) & (scoring["t_s"] <= lb["t_s"] + NEXT_SECONDS)]
            lb_points += after["points"].sum()
        rows.append({
            "match_id": match_id, "team": team, "opponent": opponents[(match_id, team)],
            "possessions": len(p),
            "points_per_possession": p["points"].sum() / len(p),
            "try_per_possession": p["tries"].sum() / len(p),
            "rucks_per_possession": p["rucks"].mean(),
            "kick_end_own_half": (own_half["ending"] == "kick").mean() if len(own_half) else None,
            "kick_end_opp_half": (p[p["start_zone"].isin(["opponent half", "opponent 22"])]["ending"] == "kick").mean(),
            "turnover_end_share": (p["ending"] == "turnover").mean(),
            "own22_exit_share": (own_22["max_x"] >= 22).mean() if len(own_22) else None,
            "opp22_points_per_possession": opp_22["points"].sum() / len(opp_22) if len(opp_22) else None,
            "kick_kept_share": my_kicks["kept_ball"].mean() if len(my_kicks) else None,
            "points_per_linebreak": lb_points / len(my_lb) if len(my_lb) else None,
        })
    return pd.DataFrame(rows)


TACTICS_METRICS = {
    "possessions": "higher", "points_per_possession": "higher", "try_per_possession": "higher",
    "rucks_per_possession": "higher", "kick_end_own_half": "higher", "kick_end_opp_half": "lower",
    "turnover_end_share": "lower", "own22_exit_share": "higher", "opp22_points_per_possession": "higher",
    "kick_kept_share": "higher", "points_per_linebreak": "higher",
}
