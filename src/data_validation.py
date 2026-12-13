# Checking the data.
#
# Checking that a value "is a number" catches very little. Instead I check rugby
# rules that MUST be true if the data is right, for example:
#   - points = 5 x (tries - penalty tries) + 7 x penalty tries + 2 x conversions
#              + 3 x (penalty goals + drop goals)
#   - team A's possession + team B's possession = 100%
#   - a defender beaten by team A is a missed tackle by team B
# If a value is wrong, these rules usually break. (A mistake made in the same way
# on both teams would still pass, so this raises confidence but does not prove the data is true.)
#
# Every check adds lines to a list: (check, match_id, team, passed, detail).

import pandas as pd

SHARE_TOLERANCE = 0.02  # shares are rounded to 2 decimals in the feed

# Failures I investigated and accepted. They stay visible in the report but do not stop the build.
KNOWN_ISSUES = {
    ("tackles_made = sum of players", 28797, "Tonga"):
        "Error in the feed: Tonga's players add up to 163 tackles but the team total is 159. "
        "The team totals agree with South Africa's defenders beaten (16), so I trust the team totals.",
    ("tackles_missed = sum of players", 28797, "Tonga"):
        "Same match: the players add up to 17 missed tackles, the team total is 16.",
}


def result(check, match_id, team, passed, detail):
    return {"check": check, "match_id": match_id, "team": team, "passed": bool(passed), "detail": detail}


def check_coverage(wide, matches):
    results = []
    for _, match in matches.iterrows():
        rows = wide[wide["match_id"] == match["match_id"]]
        expected_teams = {match["team_1"], match["team_2"]}
        passed = len(rows) == 2 and set(rows["team"]) == expected_teams
        results.append(result("coverage: each fixture has its 2 teams", match["match_id"], "-",
                              passed, f"found {sorted(rows['team'])}"))
    extra = set(wide["match_id"]) - set(matches["match_id"])
    results.append(result("coverage: no unexpected matches", "all", "-", len(extra) == 0, f"unexpected: {sorted(extra)}"))
    return results


def check_official_score(wide, matches):
    results = []
    fixtures = matches.set_index("match_id")
    for _, row in wide.iterrows():
        match = fixtures.loc[row["match_id"]]
        if row["team"] == match["team_1"]:
            official = match["score_1"]
        else:
            official = match["score_2"]
        results.append(result("points = official score", row["match_id"], row["team"],
                              row["points"] == official, f"feed {row['points']:.0f} vs official {official}"))
    return results


def check_points_identity(wide):
    results = []
    for _, row in wide.iterrows():
        normal_tries = row["tries"] - row["penalty_tries"]
        computed = (5 * normal_tries + 7 * row["penalty_tries"] + 2 * row["conversions"]
                    + 3 * row["penalty_goals"] + 3 * row["drop_goals"])
        results.append(result("points = scoring events", row["match_id"], row["team"],
                              computed == row["points"], f"computed {computed:.0f} vs points {row['points']:.0f}"))
    return results


def check_shares_add_up(wide):
    results = []
    for column in ["possession", "possession_1h", "possession_2h", "territory", "territory_1h", "territory_2h"]:
        for match_id, pair in wide.groupby("match_id"):
            total = pair[column].sum(min_count=2)
            passed = pd.notna(total) and abs(total - 1) <= SHARE_TOLERANCE
            results.append(result(f"{column}: both teams sum to 1", match_id, "both", passed, f"sum = {total:.2f}"))
    return results


def check_mirror_events(wide):
    results = []
    for _, pair in wide.groupby("match_id"):
        team_a = pair.iloc[0]
        team_b = pair.iloc[1]
        for attacker, defender in [(team_a, team_b), (team_b, team_a)]:
            results.append(result("defenders_beaten = opponent tackles_missed", attacker["match_id"], attacker["team"],
                                  attacker["defenders_beaten"] == defender["tackles_missed"],
                                  f"{attacker['defenders_beaten']:.0f} vs {defender['tackles_missed']:.0f}"))
    return results


def check_part_not_bigger_than_whole(wide):
    pairs = [("scrums_won", "scrums_total"), ("scrums_lost", "scrums_total"),
             ("lineouts_won", "lineouts_total"), ("rucks_won", "rucks_total"),
             ("mauls_won", "mauls_total"), ("carries_over_gainline", "carries"),
             ("penalty_tries", "tries")]
    results = []
    for _, row in wide.iterrows():
        for part, whole in pairs:
            results.append(result(f"{part} <= {whole}", row["match_id"], row["team"],
                                  row[part] <= row[whole], f"{row[part]:.0f} <= {row[whole]:.0f}"))
        won_plus_lost = row["lineouts_won"] + row["lineouts_lost"]
        results.append(result("lineouts_total = won + lost", row["match_id"], row["team"],
                              row["lineouts_total"] == won_plus_lost,
                              f"{row['lineouts_total']:.0f} vs {won_plus_lost:.0f}"))
    return results


def goal_kick_attempts(wide):
    return wide["conversions"] + wide["conversions_missed"] + wide["penalty_goals"] + wide["penalty_goals_missed"]


def check_goal_kick_success(wide):
    # The feed's success rate must equal (conversions + penalty goals) / attempts.
    results = []
    attempts = goal_kick_attempts(wide)
    for i, row in wide.iterrows():
        if attempts[i] == 0:
            continue  # 0 / 0: no rate to check
        computed = round((row["conversions"] + row["penalty_goals"]) / attempts[i], 2)
        results.append(result("goal_kick_success = goals / attempts", row["match_id"], row["team"],
                              abs(computed - row["goal_kick_success"]) < 0.006,
                              f"computed {computed} vs feed {row['goal_kick_success']}"))
    return results


def check_ranges(wide, dictionary):
    # Shares between 0 and 1; counts and metres are whole numbers, never negative.
    results = []
    for _, variable in dictionary.iterrows():
        values = wide[variable["column"]]
        if variable["kind"] == "share":
            missing = values.isna()
            if variable["column"] == "goal_kick_success":
                missing = missing & (goal_kick_attempts(wide) > 0)  # empty is fine when 0 / 0
            bad = missing | (values < 0) | (values > 1)
            rule = "share in [0, 1], missing only if 0/0"
        else:
            bad = values.isna() | (values < 0) | (values % 1 != 0)
            rule = "non-negative whole number"
        results.append(result(f"range: {variable['column']} {rule}", "all", "all",
                              not bad.any(), f"{int(bad.sum())} bad values"))
    return results


def check_player_totals(raws, wide):
    # The team's tackles must equal the sum of its players' tackles.
    results = []
    for raw in raws:
        match_id = int(raw["match"]["matchId"])
        for side in [0, 1]:
            team_name = raw["match"]["teams"][side]["name"]
            players = raw["teamStats"][side]["playerStats"]
            row = wide[(wide["match_id"] == match_id) & (wide["team"] == team_name)].iloc[0]
            for key, column in [("Tackles", "tackles_made"), ("MissedTackles", "tackles_missed")]:
                player_sum = 0
                for player in players:
                    player_sum = player_sum + player["stats"].get(key, 0)
                results.append(result(f"{column} = sum of players", match_id, team_name,
                                      player_sum == row[column], f"players {player_sum:.0f} vs team {row[column]:.0f}"))
    return results


def run_all_checks(wide, matches, dictionary, raws):
    results = []
    results = results + check_coverage(wide, matches)
    results = results + check_official_score(wide, matches)
    results = results + check_points_identity(wide)
    results = results + check_shares_add_up(wide)
    results = results + check_mirror_events(wide)
    results = results + check_part_not_bigger_than_whole(wide)
    results = results + check_goal_kick_success(wide)
    results = results + check_ranges(wide, dictionary)
    results = results + check_player_totals(raws, wide)
    results = pd.DataFrame(results)

    known = []
    for _, row in results.iterrows():
        known.append(KNOWN_ISSUES.get((row["check"], row["match_id"], row["team"]), ""))
    results["known_issue"] = known
    return results


def unexpected_failures(results):
    # Failures that are not in KNOWN_ISSUES: these must stop the build.
    failed = results["passed"] == False  # noqa: E712
    not_known = results["known_issue"] == ""
    return results[failed & not_known]


def summarise(results):
    # One line per rule: how many cases, how many failed, how many of those are known issues.
    rows = []
    for _, row in results.iterrows():
        rule = row["check"]
        if rule.startswith("range:"):
            rule = "range checks (all variables)"
        failed = 0 if row["passed"] else 1
        known = 1 if (not row["passed"] and row["known_issue"] != "") else 0
        rows.append({"rule": rule, "cases": 1, "failed": failed, "known_issues": known})
    rows = pd.DataFrame(rows)
    return rows.groupby("rule", sort=False, as_index=False).sum()
