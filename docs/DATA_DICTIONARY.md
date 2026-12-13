# Data dictionary

> Generated from `data/reference/data_dictionary.csv` by `scripts/render_data_dictionary.py`.
> Edit the CSV, not this file. This project was built with the help of an AI assistant (Claude, by Anthropic).

Each line of the data is one team in one match (96 lines = 48 matches x 2 teams). Every variable comes from
the World Rugby match centre, with statistics supplied by Opta (see [PROVENANCE.md](PROVENANCE.md)).

## How sure I am of each definition (`basis` column)

| basis | meaning |
|---|---|
| `verified-in-data` | I checked the meaning with a rule that holds on every line (see [DATA_FINDINGS.md](DATA_FINDINGS.md)). |
| `inferred-from-data` | The obvious meaning was wrong; the definition given is the one the data supports. |
| `opta-convention` | The usual Opta meaning, in my own words. The feed comes with no glossary, so this is an informed reading, not an official definition. |
| `unclear` | I could not establish the meaning. Not used for conclusions. |

## Conventions

* Shares are fractions between 0 and 1 (0.49 = 49%), as in the feed.
* The feed leaves out zeros. A missing count or metres value is set to 0 (every case is listed in
  `data/processed/imputed_zeros.csv`); a missing share stays empty.
* `source_key` is the name in the feed; `A+B` means the column is the sum of two feed statistics.
* `data/processed/team_match_stats_long.csv` keeps every statistic of the feed; only the variables below are
  renamed and used in the analysis.


## Scoring

| column | feed key | kind | unit | definition | basis | caveat |
|---|---|---|---|---|---|---|
| `points` | `Points` | count | points | Points scored in the match. | verified-in-data | Absent for a team that scored 0 (feed omits zeros). |
| `tries` | `Tries` | count | tries | Tries scored, INCLUDING penalty tries. | verified-in-data | Penalty tries are inside this count; see penalty_tries. |
| `penalty_tries` | `PenaltyTries` | count | tries | Penalty tries awarded (7 points, no conversion). | verified-in-data |  |
| `conversions` | `Conversions` | count | kicks | Successful conversion kicks. | verified-in-data |  |
| `penalty_goals` | `Penalties` | count | kicks | Successful penalty kicks at goal (3 points). Despite its name this is NOT penalties conceded. | verified-in-data | Name is misleading; checked via the points identity. |
| `conversions_missed` | `MissedConversions` | count | kicks | Unsuccessful conversion attempts. | opta-convention |  |
| `penalty_goals_missed` | `MissedPenalties` | count | kicks | Unsuccessful penalty kicks at goal. | opta-convention |  |
| `drop_goals` | `DropGoals` | count | kicks | Successful drop goals (3 points). | verified-in-data | Needed to reconcile points in the 6 team rows with drop goals (e.g. ENG v ARG: 3 drop goals). |
| `drop_goals_missed` | `MissedDropGoals` | count | kicks | Unsuccessful drop-goal attempts. | opta-convention |  |
| `goal_kick_success` | `KickPercentSuccess` | share | 0-1 | Successful goal kicks / goal kick attempts. | verified-in-data | (conversions + penalty goals) / attempts, drop goals excluded; checked on every row with attempts. The feed omits a 0% rate (ROU, CHI): filled with 0 when attempts > 0 and no kick succeeded. Missing (0/0) when no goal kick was attempted. |

## Possession territory

| column | feed key | kind | unit | definition | basis | caveat |
|---|---|---|---|---|---|---|
| `possession` | `Possession` | share | 0-1 | Share of ball-in-play time in which the team had the ball. | opta-convention | The two teams sum to 1.00 in every match (verified). Measured in time, not in number of possessions. |
| `possession_1h` | `PcPossessionFirst` | share | 0-1 | Possession share, first half. | opta-convention |  |
| `possession_2h` | `PcPossessionSecond` | share | 0-1 | Possession share, second half. | opta-convention |  |
| `possession_last10` | `BallPossessionLast10Mins` | share | 0-1 | Possession share in the last 10 minutes. | opta-convention |  |
| `territory` | `Territory` | share | 0-1 | Share of ball-in-play time spent in the opposition half. | opta-convention | The two teams sum to 1.00 in every match (verified). |
| `territory_1h` | `PcTerritoryFirst` | share | 0-1 | Territory share, first half. | opta-convention |  |
| `territory_2h` | `PcTerritorySecond` | share | 0-1 | Territory share, second half. | opta-convention |  |
| `territory_last10` | `TerritoryLast10Mins` | share | 0-1 | Territory share in the last 10 minutes. | opta-convention |  |
| `attacking_events_own_22` | `AttackingEventsZoneA` | count | events | Attacking events in own 22 (zone A). | inferred-from-data | Zone mapping INFERRED: across 96 team rows, zone A/B shares fall as territory rises (rho -0.58/-0.60), C/D shares rise (rho 0.35/0.48). "Attacking event" is undocumented (likely carries, passes, rucks). |
| `attacking_events_own_half` | `AttackingEventsZoneB` | count | events | Attacking events between own 22 and halfway (zone B). | inferred-from-data | See attacking_events_own_22. |
| `attacking_events_opp_half` | `AttackingEventsZoneC` | count | events | Attacking events between halfway and opposition 22 (zone C). | inferred-from-data | See attacking_events_own_22. |
| `attacking_events_opp_22` | `AttackingEventsZoneD` | count | events | Attacking events inside the opposition 22 (zone D). | inferred-from-data | See attacking_events_own_22. |

## Attack

| column | feed key | kind | unit | definition | basis | caveat |
|---|---|---|---|---|---|---|
| `carries` | `Runs` | count | carries | Ball carries (a player running with the ball). | opta-convention | Feed key is 'Runs'. |
| `carry_metres` | `CarriesMetres` | metres | m | Metres gained by ball carriers. | verified-in-data | Identical to the feed's 'Metres' key in all 10 rows; one copy kept. |
| `carries_over_gainline` | `CarriesCrossedGainLine` | count | carries | Carries that crossed the gain line. | opta-convention | made + not made < carries: some carries are not classified. |
| `carries_short_of_gainline` | `CarriesNotMadeGainLine` | count | carries | Carries stopped before the gain line. | opta-convention |  |
| `carries_dominant` | `CarryDominant` | count | carries | Carries judged dominant (carrier wins the contact). | opta-convention | Subjective analyst coding. |
| `passes` | `Passes` | count | passes | Passes made. | opta-convention |  |
| `offloads` | `Offload` | count | passes | Passes made while being tackled. | opta-convention |  |
| `clean_breaks` | `CleanBreaks` | count | events | Carries that break through the defensive line. | opta-convention |  |
| `defenders_beaten` | `DefendersBeaten` | count | events | Defenders evaded or broken by a carrier. | verified-in-data | Equals the opponent's tackles_missed in every match (verified). |
| `try_assists` | `TryAssists` | count | events | Final pass or action leading directly to a try. | opta-convention |  |

## Defence

| column | feed key | kind | unit | definition | basis | caveat |
|---|---|---|---|---|---|---|
| `tackles_made` | `Tackles` | count | tackles | Completed tackles. | verified-in-data | Sum of player tackles equals the team total (verified). |
| `tackles_missed` | `MissedTackles` | count | tackles | Tackle attempts in which the carrier got away. | verified-in-data | Sum of player values equals the team total (verified). |
| `tackle_success_vendor` | `TackleSuccess` | share | 0-1 | Vendor's tackle success rate. Formula NOT published. | unclear | Not equal to made/(made+missed); use the derived tackle_completion instead. |
| `dominant_tackles` | `DominantTackles` | count | tackles | Tackles judged dominant (tackler drives the carrier back). | opta-convention | Subjective analyst coding. |
| `offloads_allowed` | `TackleOffloadAllowed` | count | tackles | Tackles in which the carrier still got an offload away. | opta-convention |  |

## Breakdown

| column | feed key | kind | unit | definition | basis | caveat |
|---|---|---|---|---|---|---|
| `rucks_total` | `RucksTotal` | count | rucks | Rucks where the team had the ball. | opta-convention |  |
| `rucks_won` | `RucksWon` | count | rucks | Own-ball rucks retained. | opta-convention |  |
| `rucks_0_3s` | `RuckSpeed03` | count | rucks | Own rucks where the ball was available in 0-3 seconds. | opta-convention | Speed buckets do not cover every ruck. |
| `rucks_3_6s` | `RuckSpeed36` | count | rucks | Own rucks with ball available in 3-6 seconds. | opta-convention |  |
| `rucks_6s_plus` | `RuckSpeed6Plus` | count | rucks | Own rucks with ball available after more than 6 seconds. | opta-convention |  |

## Turnovers

| column | feed key | kind | unit | definition | basis | caveat |
|---|---|---|---|---|---|---|
| `turnovers_won` | `TurnoversWon` | count | events | Possessions gained from the opponent in open play. | verified-in-data | Identical to the feed's 'TurnoverWon' key in all 10 rows. |
| `turnovers_conceded` | `TurnoverOwnHalf+TurnoverOppHalf` | count | events | Possessions lost to the opponent in open play (own half + opposition half). | verified-in-data | Sum matches ESPN 'turnoversConceded' in all 10 rows. |
| `turnovers_conceded_own_half` | `TurnoverOwnHalf` | count | events | Turnovers conceded in own half. | opta-convention |  |
| `turnovers_knock_on` | `TurnoverKnockOn` | count | events | Turnovers conceded through a knock-on. | opta-convention |  |

## Kicking

| column | feed key | kind | unit | definition | basis | caveat |
|---|---|---|---|---|---|---|
| `kicks_from_hand` | `KicksFromHand` | count | kicks | Kicks in open play (not goal kicks or restarts). | verified-in-data | The feed's 'KickSuccess' and 'TotalKicks' are identical to this, so they are not 'successful' kicks. |
| `kick_metres` | `KickFromHandMetres` | metres | m | Total distance of kicks from hand. | opta-convention | Measurement method (flight vs. final ball position) not documented. |
| `kicks_to_touch` | `KickInTouch` | count | kicks | Kicks that found touch, INCLUDING penalty kicks to touch (not only kicks from hand). | inferred-from-data | URU v FRA: 16 kicks in touch from only 13 kicks from hand, with 274 m of penalty-kick-to-touch. Do not divide by kicks_from_hand. |
| `kicks_retained` | `KickPossessionRetained` | count | kicks | Kicks from hand after which the kicking team kept the ball. | opta-convention |  |
| `kicks_lost` | `KickPossessionLost` | count | kicks | Kicks from hand after which possession went to the opponent. | opta-convention | retained + lost < kicks: some outcomes are not classified (e.g. out of play). |
| `kick_return_carries` | `CarriesKickReturn` | count | carries | Carries returning an opposition kick. | opta-convention |  |
| `kick_return_metres` | `CarriesKickReturnMetres` | metres | m | Metres gained on kick returns. | opta-convention |  |

## Set piece

| column | feed key | kind | unit | definition | basis | caveat |
|---|---|---|---|---|---|---|
| `scrums_total` | `ScrumsTotal` | count | scrums | Scrums on own feed. | opta-convention | total >= won + lost (resets/other outcomes). |
| `scrums_won` | `ScrumsWon` | count | scrums | Own-feed scrums won. | opta-convention |  |
| `scrums_lost` | `ScrumsLost` | count | scrums | Own-feed scrums lost. | opta-convention |  |
| `lineouts_total` | `TotalLineouts` | count | lineouts | Lineouts on own throw. | verified-in-data | Equals lineouts_won + lineouts_lost in every row. |
| `lineouts_won` | `LineoutsWon` | count | lineouts | Own-throw lineouts won. | verified-in-data |  |
| `lineouts_lost` | `LineoutsLost` | count | lineouts | Own-throw lineouts lost. | verified-in-data |  |
| `lineout_steals` | `LineoutWonSteal` | count | lineouts | Opposition lineouts stolen. | opta-convention |  |
| `mauls_total` | `MaulsTotal` | count | mauls | Mauls formed in possession. | opta-convention |  |
| `mauls_won` | `MaulsWon` | count | mauls | Mauls in which possession was kept. | opta-convention |  |
| `maul_metres` | `MaulingMetres` | metres | m | Metres gained by mauls. | opta-convention |  |

## Discipline

| column | feed key | kind | unit | definition | basis | caveat |
|---|---|---|---|---|---|---|
| `penalties_conceded` | `PenaltiesConceded` | count | penalties | Penalties conceded. | opta-convention |  |
| `free_kicks_conceded` | `TotalFreeKicksConceded` | count | free kicks | Free kicks conceded. | opta-convention |  |
| `yellow_cards` | `YellowCards` | count | cards | Yellow cards. | opta-convention |  |
| `red_cards` | `RedCards` | count | cards | Red cards. | opta-convention |  |

## Computed features (`data/derived/`)

Computed in `src/feature_engineering.py`. A division by 0 gives an empty value.

| feature | formula |
|---|---|
| `metres_per_carry` | `carry_metres / carries` |
| `gainline_success` | `carries_over_gainline / (carries_over_gainline + carries_short_of_gainline)` |
| `offload_rate` | `offloads / carries` |
| `tackle_completion` | `tackles_made / (tackles_made + tackles_missed)` |
| `territory_minus_possession` | `territory - possession` |
| `kick_pass_ratio` | `kicks_from_hand / passes` |
| `metres_per_kick` | `kick_metres / kicks_from_hand` |
| `kick_retention` | `kicks_retained / kicks_from_hand` |
| `quick_ruck_share` | `rucks_0_3s / (rucks_0_3s + rucks_3_6s + rucks_6s_plus)` |
| `ruck_retention` | `rucks_won / rucks_total` |
| `scrum_success` | `scrums_won / scrums_total` |
| `lineout_success` | `lineouts_won / lineouts_total` |
| `dominant_tackle_share` | `dominant_tackles / tackles_made` |
| `opp22_event_share` | `attacking_events_opp_22 / all attacking events (zones A to D)` |
| `points_per_10_opp22_events` | `10 * points / attacking_events_opp_22` |
| `turnover_balance` | `turnovers_won - turnovers_conceded` |

In `france_vs_opponent.csv` each variable appears as `fra_x`, `opp_x` and `diff_x = fra_x - opp_x`; `points_margin = fra_points - opp_points`.
