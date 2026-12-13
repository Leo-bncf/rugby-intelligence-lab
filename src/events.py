# Match events: who did what, when and where (the World Rugby match timeline).
#
# Each match timeline lists about 700 events: tackles, rucks, kicks, lineouts, tries, cards,
# substitutions... Each event has a time (match clock), a player, a team and a place on the pitch.
#
# Pitch coordinates of the feed:
#   x = along the pitch, about 0 to 100 between the try lines (a little below 0 or above 100 in the in-goal)
#   y = across the pitch, 0 to 100 (a percentage of the width)
#   They are fixed to the stadium: teams change ends at half-time. To compare attacks I "flip" each
#   team-half so that every team attacks towards x = 100 (attack_x). I find the direction of a team in a
#   half from its kicks: most kicks go forwards, so the median of (landing x - start x) tells the direction.
#
# From the substitutions and cards I rebuild who was on the pitch at every moment, and check it:
# each team should have 15 players (14 or 13 while players are sin-binned).

import numpy as np
import pandas as pd

from src import data_loader

SIN_BIN_SECONDS = 600   # a yellow card = 10 minutes off the pitch


def timeline_to_events(raw):
    match = raw["match"]
    match_id = int(match["matchId"])
    teams = [match["teams"][0]["name"], match["teams"][1]["name"]]
    rows = []
    for e in raw["timeline"]:
        if e["phase"] not in ["L1", "L2"]:
            continue   # half-time and full-time markers
        team = None
        if e["teamIndex"] is not None:
            team = teams[e["teamIndex"]]
        position = e["position"] or {}
        rows.append({
            "match_id": match_id,
            "half": 1 if e["phase"] == "L1" else 2,
            "clock_s": e["time"]["secs"],
            "type": e["typeLabel"],
            "team": team,
            "player_id": e["playerId"],
            "x": position.get("x"),
            "y": position.get("y"),
            "end_x": position.get("ex"),
            "end_y": position.get("ey"),
            "kick_metres": position.get("m"),
            "points": e["points"] or 0,
        })
    events = pd.DataFrame(rows)
    events = events.sort_values(["half", "clock_s"]).reset_index(drop=True)
    # Continuous match time. The clock can pass 40:00 in the first half (stoppage time) while the second
    # half starts again at 40:00, so the same clock value can exist in both halves. t_s adds the first
    # half's extra time to every second-half event, so time always goes forward.
    first_half_end = events[events["half"] == 1]["clock_s"].max()
    extra = max(0, first_half_end - 2400)
    events["t_s"] = np.where(events["half"] == 1, events["clock_s"], events["clock_s"] + extra)
    events["attacks_high_x"] = None   # True, False, or None when the team made no kick in that half
    for (half, team), group in events[events["type"] == "Kick"].groupby(["half", "team"]):
        forward = (group["end_x"] - group["x"]).median()
        events.loc[(events["half"] == half) & (events["team"] == team), "attacks_high_x"] = bool(forward > 0)
    events["attack_x"] = np.where(events["attacks_high_x"] == True, events["x"], 100 - events["x"])  # noqa: E712
    return events


def players_of_match(raw):
    # Name, number and position of every player, from the match statistics file.
    match = raw["match"]
    rows = []
    for side in [0, 1]:
        team = match["teams"][side]["name"]
        for p in raw["teamStats"][side]["playerStats"]:
            if p["number"] is None:
                continue  # the head coach is listed too
            rows.append({"match_id": int(match["matchId"]), "team": team, "player_id": p["player"]["id"],
                         "name": p["player"]["name"]["display"], "number": int(p["number"]),
                         "position": p["positionLabel"], "starter": int(p["number"]) <= 15})
    return pd.DataFrame(rows)


def on_pitch_intervals(events, players):
    # Time intervals (continuous match time t_s, seconds) when each player was on the pitch.
    # Starters are on from 0. "Replacement Off" ends an interval, "Replacement On" starts one.
    # A yellow card removes the player for 10 minutes, a red card until the end.
    match_end = events["t_s"].max() + 1
    lines = []
    for _, player in players.iterrows():
        mine = events[events["player_id"] == player["player_id"]]
        on_since = 0 if player["starter"] else None
        for _, e in mine.iterrows():
            t = e["t_s"]
            if e["type"].startswith("Replacement Off") and on_since is not None:
                lines.append([player["player_id"], on_since, t])
                on_since = None
            elif e["type"].startswith("Replacement On") and on_since is None:
                on_since = t
            elif e["type"] == "Yellow Card" and on_since is not None:
                lines.append([player["player_id"], on_since, t])
                on_since = min(t + SIN_BIN_SECONDS, match_end)
            elif e["type"] == "Red Card" and on_since is not None:
                lines.append([player["player_id"], on_since, t])
                on_since = None
        if on_since is not None:
            lines.append([player["player_id"], on_since, match_end])
    intervals = pd.DataFrame(lines, columns=["player_id", "start_s", "end_s"])
    intervals = intervals[intervals["end_s"] > intervals["start_s"]]
    return intervals.merge(players, on="player_id")


def players_on_pitch_check(intervals, events):
    # How many players each team has on the pitch, every 30 seconds. Should be 15 (or 13-14 with cards).
    rows = []
    for t in range(0, int(events["t_s"].max()), 30):
        on = intervals[(intervals["start_s"] <= t) & (intervals["end_s"] > t)]
        for team, group in on.groupby("team"):
            rows.append({"clock_s": t, "team": team, "players": len(group)})
    return pd.DataFrame(rows)


def build_all():
    # Events, players and intervals of the 48 matches, with checks against the team statistics.
    matches = data_loader.load_tournament_matches()
    all_events = []
    all_players = []
    all_intervals = []
    checks = []
    for match_id in matches["match_id"]:
        match_id = int(match_id)
        raw_timeline = data_loader.load_raw_timeline(match_id)
        raw_stats = data_loader.load_raw_match(match_id)
        events = timeline_to_events(raw_timeline)
        players = players_of_match(raw_stats)
        intervals = on_pitch_intervals(events, players)
        counts = players_on_pitch_check(intervals, events)

        for side in [0, 1]:
            team = raw_stats["match"]["teams"][side]["name"]
            stats = raw_stats["teamStats"][side]["stats"]
            mine = events[events["team"] == team]
            team_counts = counts[counts["team"] == team]["players"]
            checks.append({
                "match_id": match_id, "team": team,
                "points_events": int(mine["points"].sum()), "points_stats": int(stats.get("Points", 0)),
                "tries_events": int(mine["type"].isin(["Try", "Penalty Try"]).sum()), "tries_stats": int(stats.get("Tries", 0)),
                "tackles_events": int((mine["type"] == "Tackle").sum()), "tackles_stats": int(stats.get("Tackles", 0)),
                "linebreaks_events": int((mine["type"] == "Linebreak").sum()), "clean_breaks_stats": int(stats.get("CleanBreaks", 0)),
                "lineouts_events": int((mine["type"] == "Lineout throw").sum()), "lineouts_stats": int(stats.get("TotalLineouts", 0)),
                "share_of_time_with_15": round((team_counts == 15).mean(), 3),
                "min_players": int(team_counts.min()), "max_players": int(team_counts.max()),
            })
        all_events.append(events)
        all_players.append(players)
        all_intervals.append(intervals)
    return (pd.concat(all_events, ignore_index=True), pd.concat(all_players, ignore_index=True),
            pd.concat(all_intervals, ignore_index=True), pd.DataFrame(checks))
