# Builds the whole dataset: download (once) -> clean -> check -> features.
#
#     python scripts/build_dataset.py
#
# It covers the 48 matches of the 2023 World Cup (96 lines, one per team per match),
# so France can be compared with the whole tournament.
# To download a file again, delete it from data/raw/world_rugby/ and run the script.
#
# Files written (private study only, never shared, see docs/PROVENANCE.md):
#   data/processed/team_match_stats_long.csv   every statistic of the feed, untouched
#   data/processed/team_match_stats.csv        my curated variables, 96 lines
#   data/processed/imputed_zeros.csv           every missing value I replaced by 0
#   data/processed/validation_report.csv       every check
#   data/derived/team_match_features.csv       + the computed features
#   data/derived/france_vs_opponent.csv        France against each opponent, 5 lines
#   data/derived/team_rankings.csv             World Rugby ranking on 4 Sep 2023
#
# The script stops with an error if a raw file changed or if a check fails.

import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import data_cleaning, data_loader, data_validation, feature_engineering  # noqa: E402

COMPARISON_COLUMNS = [
    "points", "tries", "possession", "territory", "carries", "carry_metres", "metres_per_carry",
    "gainline_success", "passes", "offloads", "clean_breaks", "defenders_beaten",
    "tackles_made", "tackles_missed", "tackle_completion", "turnovers_won", "turnovers_conceded",
    "kicks_from_hand", "kick_metres", "kick_pass_ratio", "kick_retention", "quick_ruck_share",
    "scrum_success", "lineout_success", "penalties_conceded",
]

matches = data_loader.load_tournament_matches()
dictionary = data_loader.load_data_dictionary()

print("1. Raw data")
for match_id in matches["match_id"]:
    data_loader.fetch_match_stats(int(match_id))
rankings = data_loader.fetch_rankings()
print(f"   {len(matches)} match files and the rankings ({len(rankings)} teams) are on disk")

hashes = data_loader.verify_raw_hashes()
if not hashes["unchanged"].all():
    print("   ERROR: a raw file is different from when it was downloaded:")
    print(hashes[~hashes["unchanged"]][["file", "sha256", "sha256_now"]])
    sys.exit(1)
print("   every file still matches its fingerprint")

print("2. Cleaning")
raws = []
long_tables = []
for match_id in matches["match_id"]:
    raw = data_loader.load_raw_match(int(match_id))
    raws.append(raw)
    long_tables.append(data_cleaning.raw_to_long(raw))
long = pd.concat(long_tables, ignore_index=True)
wide, imputed = data_cleaning.long_to_wide(long, dictionary)
wide = data_cleaning.add_match_context(wide, matches)
print(f"   long table: {len(long)} lines, {long['stat_key'].nunique()} different statistics")
print(f"   wide table: {len(wide)} lines x {len(dictionary)} variables")
print(f"   missing values replaced by 0: {len(imputed)}")

print("3. Checks")
results = data_validation.run_all_checks(wide, matches, dictionary, raws)
print(data_validation.summarise(results).to_string(index=False))

print("4. Features")
team_features = feature_engineering.add_team_features(wide)
comparison = feature_engineering.france_vs_opponent(team_features, COMPARISON_COLUMNS)

os.makedirs(data_loader.PROCESSED_DIR, exist_ok=True)
os.makedirs(data_loader.DERIVED_DIR, exist_ok=True)
long.to_csv(os.path.join(data_loader.PROCESSED_DIR, "team_match_stats_long.csv"), index=False)
wide.to_csv(os.path.join(data_loader.PROCESSED_DIR, "team_match_stats.csv"), index=False)
imputed.to_csv(os.path.join(data_loader.PROCESSED_DIR, "imputed_zeros.csv"), index=False)
results.to_csv(os.path.join(data_loader.PROCESSED_DIR, "validation_report.csv"), index=False)
team_features.to_csv(os.path.join(data_loader.DERIVED_DIR, "team_match_features.csv"), index=False)
comparison.to_csv(os.path.join(data_loader.DERIVED_DIR, "france_vs_opponent.csv"), index=False)
rankings.to_csv(os.path.join(data_loader.DERIVED_DIR, "team_rankings.csv"), index=False)
print("   files written to data/processed and data/derived")

known = results[(results["passed"] == False) & (results["known_issue"] != "")]  # noqa: E712
if len(known) > 0:
    print(f"\nKnown issues I investigated ({len(known)}):")
    for _, row in known.iterrows():
        print(f"   {row['check']} | {row['match_id']} {row['team']}: {row['known_issue']}")

failed = data_validation.unexpected_failures(results)
if len(failed) > 0:
    print(f"\nFAILED: {len(failed)} check(s):")
    print(failed.to_string(index=False))
    sys.exit(1)
print(f"\nOK: {len(results)} checks, no unexpected failure")
