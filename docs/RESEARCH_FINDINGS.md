# Research findings (statistics, first pass)

> This project was built with the help of an AI assistant (Claude, by Anthropic).

The analysis is in `notebooks/03_statistical_research.ipynb`. It uses all 48 matches of the 2023 World Cup
(96 lines, World Rugby / Opta data, checked as described in DATA_FINDINGS.md) and the World Rugby ranking
of 4 September 2023 as a measure of team strength. Every number below can be reproduced by running the
notebook again. Each finding gives its evidence, how sure I am, and its limits, because the research
assistant (notebook 04) also reads this file.

## Methods in one paragraph

For questions about the whole tournament I use one line per match (48), because the two lines of a match
are mirror images. I compare France with the other 19 teams on opponent-adjusted values: France's value
minus what the other teams achieved against the same opponent, leaving that match out. For France I give
t-intervals on 5 matches (t = 2.78). Because I test about 24 metrics, I correct the p-values with the
Benjamini–Hochberg method and only count q < 0.10 as a real result.

## F1. Territory is not associated with winning at whole-match level

* Over the 48 matches, the Spearman correlation between territory difference and points margin is
  0.11 (95% bootstrap interval −0.18 to 0.38). For possession difference it is 0.44 (0.16 to 0.65).
* The pre-tournament rating gap alone explains 69% of the variance of the margins (R² = 0.69). Adding
  territory and possession only brings R² to 0.70, and neither coefficient is different from 0
  (p = 0.52 and 0.23).
* My reading: the link between possession and winning is mostly team strength, and territory shows no link
  at all when whole matches are compared.
* Limits: these are associations only. A team that is ahead often kicks and defends, so the cause can go the
  other way. Totals over a whole match can hide moments where territory matters. One tournament only.

## F2. France's attack: efficient and offload-heavy, not high-volume

* France's ranks among the 20 teams (opponent-adjusted): 1st for offloads per carry, 2nd for points, 3rd
  for clean breaks, 5th for metres per carry, 6th for carries, 9th for gain-line success, 13th for passes.
* How sure: this describes five matches. Offload rate is the only adjusted result with p < 0.05 (p = 0.03),
  and it does not survive the correction for testing 24 metrics (q = 0.72).

## F3. France's kicking plan changed with the opponent

* Against New Zealand France kicked once every 2.4 passes (kick-to-pass ratio 0.41, 93rd percentile of the
  96 team-matches), with 62% territory and 49% possession. Against South Africa the ratio was 0.15
  (36th percentile) with 60% possession.
* Over the tournament France ranked 1st for kick retention (adjusted) and 3rd for the number of kicks.
* How sure: descriptive only (one match against each opponent, and the score during the match is not taken into account).

## F4. Territorial efficiency (rough measure): among the best

* Share of attacking events inside the opponent's 22: France 3rd. Points per 10 such events: 3rd
  (France 5.0, tournament average 3.7).
* How sure: low. The meaning of the zones is my inference, and "attacking event" is not defined by the
  feed. Real counts of entries into the 22 would need the match timeline.

## F5. Defence and discipline

* On average, France's opponents scored about 18 points fewer against France than in their other matches,
  had 7 fewer defenders beaten and made 2.6 fewer clean breaks (France 3rd or 4th of 20). Their metres per
  carry were not lower (13th).
* France conceded the fewest penalties of the 20 teams: 7.0 per match, against a tournament average of 10.0.
* How sure: low to moderate. The comparison with each opponent's other matches depends on who they played:
  New Zealand's usual score is inflated by 96–17 against Italy and 73–0 against Uruguay. No result
  survives the correction.

## F6. Set piece

* Lineout success 93% (2nd raw, 3rd adjusted). Scrum success 13th: the clearest weak point in the profile.

## F7. Match events: pairs of players, timing and lineouts

* Pairs of players: France scored 46.9 and conceded 12.0 points per 80 minutes over the tournament. Raw margins of pairs mostly
  reflect the opponents they played (pairs who played Namibia look best). Compared with France's own margin in the same matches,
  most pairs are within about 4 points per 80, and the extremes come from one player's minutes (the hooker Peato Mauvaka) or from
  replacements who come on late. With 5 matches, the effect of a pair cannot be separated from line-ups and the score.
* Timing: France scored in every part of their matches, most in the last 10 minutes (40 points), and conceded nothing between
  the 30th and 40th minutes.
* Lineouts: across the tournament about a quarter of lineouts in the opponent's 22 led to a try within 60 seconds. France were
  1st of 20 (12 tries from 26, against 22% for the other teams, p ≈ 0.007), but 8 of the 12 came against Namibia (8 from 10).
  Without Namibia France scored 4 from 16 (25%), close to the average. So this is not a France strength.
* How sure: descriptive; the lineout result is a lesson in checking by opponent before believing a small p-value.

## F8. Tactics: possessions, kick or keep, exits (notebook 08)

* I split the 48 matches into possessions (about 50 per team and match; a kick that gives the ball away ends one). All points belong
  to a possession of the scoring team in 96 of 96 team-matches.
* Where a possession starts decides most of its value: about 2.3 points per possession from the opponent's 22, 0.16 from a team's own 22.
* France: 0.98 points per possession against a tournament mean of 0.56 (2nd of 20, opponent-adjusted); 4.1 points per possession
  starting in the opponent's 22 (mean 2.3, 2nd); short possessions (13th for rucks per possession); few turnovers (4th lowest).
* Kick or keep: like every team, France kicked from deep and kept the ball near the opponent's line; against New Zealand it ended 85%
  of its possessions in its own half with a kick, much more than in any other match (the "territory first" plan of F3).
* Exits: France got the ball out of its own 22 after 86% of those possessions (other teams 78%), and the opponent never scored in the
  60 seconds after them (about 5% of the time for the other teams).
* How sure: descriptive; nothing survives the correction for testing many numbers.

## Overall conclusion

In 2023 France looked efficient, disciplined and fond of offloads, with a strong lineout, an average scrum
and a kicking plan that changed with the opponent. With 5 matches none of these traits is statistically
proven. They are hypotheses to test on France's other Test matches.

## Open questions and next steps

1. A model that estimates every team's attack and defence at the same time
   (`value = average + attack of the team + defence of the opponent`), to remove the schedule effect.
2. France's other 2023 matches, to see whether offloading is a stable trait.
3. The match timeline, to count real entries into the 22 and points per entry.
