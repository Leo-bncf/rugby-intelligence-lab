# Unit tests: small made-up examples (not real match data), one behaviour per test.
#
#     python -m unittest discover tests

import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import analysis, data_cleaning, data_validation, event_analysis, events, feature_engineering, rag, tactics  # noqa: E402


def made_up_match(france_stats, other_stats):
    return {
        "match": {"matchId": "1", "teams": [{"name": "France", "abbreviation": "FRA"},
                                            {"name": "Testland", "abbreviation": "TST"}]},
        "teamStats": [{"stats": france_stats, "playerStats": []},
                      {"stats": other_stats, "playerStats": []}],
    }


DICTIONARY = pd.DataFrame([
    {"column": "points", "source_key": "Points", "kind": "count"},
    {"column": "possession", "source_key": "Possession", "kind": "share"},
    {"column": "turnovers_conceded", "source_key": "TurnoverOwnHalf+TurnoverOppHalf", "kind": "count"},
])


class CleaningTests(unittest.TestCase):
    def setUp(self):
        raw = made_up_match({"Points": 10, "Possession": 0.6, "TurnoverOwnHalf": 3, "TurnoverOppHalf": 2},
                            {"TurnoverOwnHalf": 4})
        self.long = data_cleaning.raw_to_long(raw)
        # long_to_wide also fills goal-kicking rates, so the test dictionary needs those columns
        dictionary = pd.concat([DICTIONARY, pd.DataFrame([
            {"column": "conversions", "source_key": "Conversions", "kind": "count"},
            {"column": "conversions_missed", "source_key": "MissedConversions", "kind": "count"},
            {"column": "penalty_goals", "source_key": "Penalties", "kind": "count"},
            {"column": "penalty_goals_missed", "source_key": "MissedPenalties", "kind": "count"},
            {"column": "goal_kick_success", "source_key": "KickPercentSuccess", "kind": "share"},
        ])], ignore_index=True)
        self.wide, self.filled = data_cleaning.long_to_wide(self.long, dictionary)
        self.france = self.wide[self.wide["team"] == "France"].iloc[0]
        self.other = self.wide[self.wide["team"] == "Testland"].iloc[0]

    def test_long_table_keeps_every_statistic(self):
        self.assertEqual(len(self.long), 5)

    def test_missing_count_becomes_zero_and_is_listed(self):
        self.assertEqual(self.other["points"], 0)
        self.assertIn("points", list(self.filled["column"]))

    def test_missing_share_stays_empty(self):
        self.assertTrue(np.isnan(self.other["possession"]))

    def test_two_feed_statistics_are_added(self):
        self.assertEqual(self.france["turnovers_conceded"], 5)
        self.assertEqual(self.other["turnovers_conceded"], 4)


class ZeroRateTests(unittest.TestCase):
    def test_rate_is_zero_only_with_attempts_and_no_success(self):
        wide = pd.DataFrame({"match_id": [1, 1, 2], "team": ["A", "B", "C"], "team_code": ["A", "B", "C"],
                             "opponent": ["B", "A", "D"], "side": [0, 1, 0],
                             "conversions": [0, 0, 1], "conversions_missed": [2, 0, 0],
                             "penalty_goals": [0, 0, 0], "penalty_goals_missed": [1, 0, 0],
                             "goal_kick_success": [np.nan, np.nan, np.nan]})
        lines = data_cleaning.fill_zero_success_rates(wide)
        self.assertEqual(wide.loc[0, "goal_kick_success"], 0.0)      # 0 out of 3 attempts
        self.assertTrue(np.isnan(wide.loc[1, "goal_kick_success"]))  # 0 / 0 stays empty
        self.assertTrue(np.isnan(wide.loc[2, "goal_kick_success"]))  # 1 success: I do not guess
        self.assertEqual(len(lines), 1)


class ValidationTests(unittest.TestCase):
    def one_line(self, points, tries, penalty_tries, conversions, penalty_goals, drop_goals):
        return pd.DataFrame([{"match_id": 1, "team": "France", "points": points, "tries": tries,
                              "penalty_tries": penalty_tries, "conversions": conversions,
                              "penalty_goals": penalty_goals, "drop_goals": drop_goals}])

    def test_penalty_try_counts_seven(self):
        # 13 tries + 1 penalty try + 12 conversions = 65 + 7 + 24 = 96
        line = self.one_line(96, 14, 1, 12, 0, 0)
        self.assertTrue(data_validation.check_points_identity(line)[0]["passed"])

    def test_drop_goals_count_three(self):
        # England v Argentina: 6 penalty goals + 3 drop goals = 27
        line = self.one_line(27, 0, 0, 0, 6, 3)
        self.assertTrue(data_validation.check_points_identity(line)[0]["passed"])

    def test_wrong_points_are_caught(self):
        line = self.one_line(30, 2, 0, 1, 5, 0)  # the real total is 27
        self.assertFalse(data_validation.check_points_identity(line)[0]["passed"])

    def two_teams(self, france_possession, france_defenders_beaten):
        base = {"match_id": 1, "possession_1h": 0.5, "possession_2h": 0.5, "territory": 0.5,
                "territory_1h": 0.5, "territory_2h": 0.5, "tackles_missed": 10}
        a = dict(base, team="France", possession=france_possession, defenders_beaten=france_defenders_beaten)
        b = dict(base, team="Testland", possession=0.5, defenders_beaten=10)
        return pd.DataFrame([a, b])

    def test_shares_must_add_up_to_one(self):
        results = data_validation.check_shares_add_up(self.two_teams(0.7, 10))
        failed = [r["check"] for r in results if not r["passed"]]
        self.assertEqual(failed, ["possession: both teams sum to 1"])

    def test_mirror_events_are_compared(self):
        results = data_validation.check_mirror_events(self.two_teams(0.5, 11))
        failed = [r for r in results if not r["passed"]]
        self.assertEqual(len(failed), 1)


class FeatureTests(unittest.TestCase):
    def test_divide_by_zero_gives_empty(self):
        out = feature_engineering.divide([1, 1], [2, 0])
        self.assertEqual(out[0], 0.5)
        self.assertTrue(np.isnan(out[1]))


class AnalysisTests(unittest.TestCase):
    def test_benjamini_hochberg_by_hand(self):
        # p = 0.01, 0.04, 0.03 with m = 3: sorted 0.01, 0.03, 0.04 -> 0.03, 0.045, 0.04 -> 0.03, 0.04, 0.04
        q = analysis.benjamini_hochberg([0.01, 0.04, 0.03])
        self.assertTrue(np.allclose(q, [0.03, 0.04, 0.04]))


class RagTests(unittest.TestCase):
    def test_words_are_normalised(self):
        self.assertEqual(rag.tokenize("The French ranked Tonga's penalties"), ["france", "rank", "tonga", "penalty"])

    def test_bm25_rare_word_wins_and_idf_formula(self):
        chunks = [rag.make_chunk("A", "t", "France offload offload"),
                  rag.make_chunk("B", "t", "France kick"),
                  rag.make_chunk("C", "t", "Ireland ruck")]
        index = rag.build_index(chunks)
        self.assertAlmostEqual(index["idf"]["offload"], np.log((3 - 1 + 0.5) / (1 + 0.5) + 1))
        self.assertEqual(rag.search(index, "France offload", k=1).iloc[0]["chunk_id"], "A")

    def test_no_model_is_called_by_default(self):
        index = rag.build_index([rag.make_chunk("A", "source-a", "France offload")])
        answer = rag.ask(index, "offload")
        self.assertIsNone(answer["answer"])
        self.assertIn("[1] (source-a)", answer["messages"][1]["content"])


class EventTests(unittest.TestCase):
    def made_up_timeline(self):
        def event(phase, secs, label, team, player, x, y, ex=None, points=0):
            return {"phase": phase, "time": {"secs": secs}, "typeLabel": label, "teamIndex": team,
                    "playerId": player, "position": {"x": x, "y": y, "ex": ex, "ey": None, "m": None}, "points": points}
        return {"match": {"matchId": "1", "teams": [{"name": "France"}, {"name": "Testland"}]},
                "timeline": [event("L1", 100, "Kick", 0, "a", 30, 50, ex=60),      # France kicks towards high x
                             event("L1", 2460, "Lineout throw", 0, "a", 85, 0),     # 41:00, stoppage time
                             event("L1", 2470, "Try", 0, "b", 101, 40, points=5),
                             event("L2", 2410, "Kick", 0, "a", 70, 50, ex=40),      # 2nd half: towards low x
                             event("L2", 2500, "Replacement Off", 0, "b", None, None)]}

    def test_second_half_time_continues_after_stoppage_time(self):
        e = events.timeline_to_events(self.made_up_timeline())
        first_half_end = e[e["half"] == 1]["t_s"].max()
        second_half_start = e[e["half"] == 2]["t_s"].min()
        self.assertGreater(second_half_start, first_half_end)

    def test_attack_direction_is_flipped_in_the_second_half(self):
        e = events.timeline_to_events(self.made_up_timeline())
        kick_2 = e[(e["half"] == 2) & (e["type"] == "Kick")].iloc[0]
        self.assertEqual(kick_2["attack_x"], 30)        # 100 - 70: France now attacks towards low x

    def test_lineout_in_opponent_22_followed_by_try(self):
        e = events.timeline_to_events(self.made_up_timeline())
        lineouts = event_analysis.lineout_outcomes(e)
        self.assertEqual(lineouts.iloc[0]["zone"], "opponent 22")
        self.assertTrue(lineouts.iloc[0]["try_next_60s"])

    def test_overlap_of_two_intervals(self):
        self.assertEqual(event_analysis.overlap(0, 100, 60, 200), 40)
        self.assertEqual(event_analysis.overlap(0, 10, 20, 30), 0)


class TacticsTests(unittest.TestCase):
    def made_up_events(self):
        rows = [
            # France has the ball: a ruck, then a kick that lands at x = 70 (France attacks towards high x)
            ("Ruck", "France", 10, 15, None, 0),
            ("Kick", "France", 12, 18, 70, 0),
            # Testland has the ball: France tackles (the tackle belongs to the defending team)
            ("Tackle", "France", 20, 70, None, 0),
            ("Ruck", "Testland", 22, 30, None, 0),
            # Testland loses it (the turnover belongs to the team that lost the ball), France scores
            ("Turnover", "Testland", 30, 35, None, 0),
            ("Ruck", "France", 35, 60, None, 0),
            ("Try", "France", 40, 101, None, 5),
        ]
        lines = []
        for event_type, team, t, x, end_x, points in rows:
            attacks_high = team == "France"
            lines.append({"match_id": 1, "half": 1, "clock_s": t, "t_s": t, "type": event_type, "team": team,
                          "player_id": None, "x": x, "y": 50, "end_x": end_x, "end_y": None, "kick_metres": None,
                          "points": points, "attacks_high_x": attacks_high,
                          "attack_x": x if attacks_high else 100 - x})
        return pd.DataFrame(lines)

    def test_possessions_change_with_the_ball(self):
        p = tactics.possessions_of_match(self.made_up_events())
        self.assertEqual(list(p["team"]), ["France", "Testland", "France"])

    def test_points_and_endings(self):
        p = tactics.possessions_of_match(self.made_up_events())
        self.assertEqual(list(p["ending"]), ["kick", "turnover", "try"])
        self.assertEqual(p["points"].sum(), 5)

    def test_kick_landing_counts_for_how_far_the_ball_got(self):
        p = tactics.possessions_of_match(self.made_up_events())
        self.assertEqual(p.iloc[0]["start_zone"], "own 22")
        self.assertEqual(p.iloc[0]["max_x"], 70)


if __name__ == "__main__":
    unittest.main()
