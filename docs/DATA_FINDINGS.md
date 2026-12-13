# What I learned by checking the data

> This project was built with the help of an AI assistant (Claude, by Anthropic).

I first found sections 1 to 8 on France's 5 matches (10 lines of data). Section 9 comes from extending
the work to all 48 matches of the tournament (96 lines). Every rule below now holds on all 96 lines and
is checked automatically in `src/data_validation.py` (1,744 checks). The build stops if a check fails,
unless it is a known issue I have investigated and written down.

## 1. The feed never stores zeros

None of the 1,309 values in France's matches is 0. Namibia, who scored 0 points against France, simply
has no `Points` value. So I set missing counts and metres to 0, and I list every case in
`data/processed/imputed_zeros.csv`. Missing shares stay empty.

There is a risk: if Opta did not record a statistic at all in a match, I would wrongly read it as 0.
Eight of my variables are missing for both teams in at least one of France's matches. For most of them
another rule confirms the zero:

| Missing for both teams | Matches | Zero confirmed by |
|---|---|---|
| `PenaltyTries` | all except NAM | the points rule (10/10) |
| `Penalties`, `MissedPenalties` | NAM | the points rule and the goal-kicking rate rule |
| `LineoutsLost` | RSA | lineouts_total = won + lost |
| `RedCards` | all except NAM | the match records (Namibia's red card is the only one in these matches) |
| `LineoutWonSteal`, `TotalFreeKicksConceded`, `YellowCards` | NAM / RSA / ITA | not confirmed: probably zeros, used with care |

## 2. Team order

`teamStats[i]` belongs to `match.teams[i]`. I confirmed this because each team's `Points` equals the
official score. France is listed first in all five of its matches.

## 3. Rules that hold exactly

| Rule | Cases | What it shows |
|---|---|---|
| points = 5 × (tries − penalty tries) + 7 × penalty tries + 2 × conversions + 3 × (penalty goals + drop goals) | 96/96 | the scoring statistics are complete and I read them correctly |
| points = official score | 96/96 | the feed agrees with the results |
| possession A + possession B = 1 (match and each half) | 144/144 | possession is a share of time |
| territory A + territory B = 1 (match and each half) | 144/144 | the same for territory |
| defenders beaten by A = tackles missed by B | 96/96 | the same event seen from both sides |
| team tackles (made, missed) = sum over the players | 190/192 | team and player tables agree, except one match (section 9) |
| lineouts_total = won + lost | 96/96 | the lineout statistics are complete |
| goal-kicking success = (conversions + penalty goals) / attempts | 92/92 | the formula of the rate (the other 4 lines are 0/0) |

## 4. Misleading key names

| Key | Looks like | Actually is | Evidence |
|---|---|---|---|
| `Penalties` | penalties conceded | penalty goals kicked | needed for the points rule; penalties conceded is `PenaltiesConceded` |
| `Tries` | normal tries | tries including penalty tries | France v Namibia: 14 tries, 1 penalty try, 12 conversions, 96 points |
| `KickSuccess` | successful kicks | all kicks from hand | equal to `KicksFromHand` and `TotalKicks` on every line |
| `KickInTouch` | kicks from hand to touch | all kicks to touch, penalty kicks included | Uruguay: 16 kicks to touch from 13 kicks from hand |
| `Metres` / `CarriesMetres` | two measures | the same number | identical on every line |
| `TurnoverWon` / `TurnoversWon` | two measures | the same number | identical on every line |

## 5. A feed rate I cannot reproduce: `TackleSuccess`

France v New Zealand: 135 tackles made and 32 missed gives 135 / 167 = 0.81, but the feed says 0.76.
For the feed's number to be right, about 10 more "tackle events" would be needed in the denominator, and
no combination of the available statistics gives it on every line. The formula is not published, so I
use my own `tackle_completion = made / (made + missed)` and keep the feed's value only for reference.

## 6. Categories that do not add up to the total

These are not errors, but the categories cannot be used as a complete breakdown:

* gain line: carries over + carries short < carries (6 to 17% of carries are not classified);
* carry dominance: dominant + neutral + ineffective < carries;
* kick outcome: retained + lost < kicks from hand (out of play, touch...);
* scrums: won + lost ≤ total (resets and free kicks).

## 7. Corrections to my first notebook

In `01_data_collection.ipynb` I typed France's possession by hand as 49 / 49 / 65 (NZL / URU / NAM).
The official values are 0.49 / 0.52 / 0.52, so two of my three values were wrong. Since then I only use
downloaded and checked data.

## 8. Things that look surprising but are real

* France beat Namibia 96–0 with only 38% territory. France scored quickly from far out (6.8 metres per
  carry, their best). Territory measures where the ball was, not how well a team used it.
* France conceded 15 penalties against Uruguay, against 4 to 6 in every other match.

## 9. Found when extending to all 48 matches

| Finding | Evidence | What I did |
|---|---|---|
| Drop goals were missing from my points rule | 6 lines were short by exactly 3, 6 or 9 points. England v Argentina: 3 drop goals = 9 points | added `drop_goals` and `drop_goals_missed`; the rule now holds on 96/96 lines |
| The feed also leaves out a 0% rate | Romania and Chile tried goal kicks, missed them all, and have no `KickPercentSuccess` | I set the rate to 0 only when there were attempts and no success (arithmetic, not a guess), and I list it in `imputed_zeros.csv` |
| An error in the feed, Tonga v South Africa (28797) | Tonga's players add up to 163 tackles and 17 missed; the team totals are 159 and 16 | the team totals agree with South Africa's defenders beaten (16), so I trust them. I recorded it as a known issue: it stays visible in the report but does not stop the build |
| The attacking-event zones A to D | over the 96 lines, zones A and B shrink when territory grows (ρ −0.58 and −0.60) and C and D grow (ρ 0.35 and 0.48) | I read A as own 22 and D as the opponent's 22, marked as `inferred-from-data`, and only use it for a rough measure of territorial efficiency |
| 15 more statistics appear across the tournament | 169 different statistics in France's matches, 184 in all 48 | kept in the long table; nothing else to change |

## 10. The match timelines (events)

I also downloaded the timeline of each match (about 700 events per match: tackles, rucks, kicks, lineouts, tries, cards,
substitutions), used in notebook 07. What checking them taught me:

| Finding | Evidence | What I did |
|---|---|---|
| Scoring events are complete | the points of the events add up to the score, and the tries match, in 96 of 96 team-matches | I use them for every question about points and tries |
| "Tackle" events are not the tackle statistic | they never match the team's tackles (about 31 apart on average), in either direction | I only use their positions, never to count tackles |
| Stoppage time repeats clock values | the first half can run past 40:00 while the second half starts at 40:00 (43 of 48 matches) | I built a continuous match time that always goes forward |
| Positions are fixed to the stadium | teams change ends at half-time (New Zealand's tries at x = 106 in the first half, x = −3 in the second) | I flip each team-half so every team attacks towards x = 100, using the direction of its kicks; all 323 tries with a position then sit at x ≥ 100 |
| Rebuilding who is on the pitch is imperfect | 15 players about 88% of the time (most of the rest is real yellow cards), a few substitutions missing; Tonga listed with 16 starters | I keep this in mind for the pairs of players, and Tonga v South Africa stays a known problem match |
| No scrum events, no lineout result | the timeline has lineout throws but no "won/lost", and no scrums at all | for lineouts I look at what followed (a try within 60 seconds) |
