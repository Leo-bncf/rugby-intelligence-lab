# Where the data comes from

> This project was built with the help of an AI assistant (Claude, by Anthropic).

This file explains where every number of the project comes from, what I am allowed to do with it, and
which sources I looked at and did not use.

## 1. Main source: the World Rugby match centre (Opta)

| | |
|---|---|
| Publisher | World Rugby. The statistics are collected by Opta (Stats Perform), World Rugby's official data provider. |
| What it feeds | the match statistics pages of rugbyworldcup.com and world.rugby |
| Address used | `https://api.wr-rims-prod.pulselive.com/rugby/v3/match/{match_id}/stats` |
| Access | public, no key, but not documented: the format could change without warning |
| Content | match details, about 130 statistics per team, and statistics per player |
| Matches | all 48 matches of the 2023 World Cup (France: 28766 NZL, 28774 URU, 28783 NAM, 28799 ITA, 28809 RSA); see `data/reference/rwc2023_matches.csv` |
| Also downloaded | the list of matches (2 pages), the men's world ranking of 4 September 2023 (four days before the tournament, my measure of team strength), and the timeline of each match (`/rugby/v3/match/{match_id}/timeline`: every event with its time, player and position) |
| Date | 13 December 2026. The exact time, address and SHA-256 fingerprint of every file are in `data/raw/world_rugby/manifest.csv` |
| Reproducibility | downloading the same match twice gave exactly the same file. The build checks every fingerprint each time it runs. |

## 2. Terms of use, and what I decided

World Rugby's terms (https://www.world.rugby/terms-and-conditions, dated 18 November 2014) allow use
"for information purposes and for your own personal non-commercial private use". They explicitly cover
"data, statistics, live scoring services", and they forbid:

* using "a computer programme to collect or aggregate material from the site";
* copying or storing "in any medium (including … on any other website)";
* publishing or distributing.

"Any other use requires the prior written permission of World Rugby." In Europe the database as a whole
may also be protected by the database right (Directive 96/9/EC), even though a single fact like a score
is not.

My decision (13 December 2026): download locally, never publish.

* The downloads are as few as possible: 99 requests in total (48 match statistics, 48 match timelines,
  2 pages of the match list, 1 ranking), each made once, with a one-second pause between requests.
* `data/raw`, `data/processed` and `data/derived` are excluded from git and are never uploaded or shared.
* Before anything public (a GitHub repository with data, an online dashboard, a post or report showing
  more than a few figures) I will ask World Rugby for written permission.
* This is a judgement, not legal advice: the clause about computer programmes still applies to my script.

What I can share: the code, the documentation, the data dictionary and the list of matches (dates, teams
and final scores are public facts).

## 3. Cross-check source: ESPN

On 13 December 2026 I queried ESPN's public data once for the same five France matches
(`site.api.espn.com/apis/site/v2/sports/rugby/164205/summary?event=<id>`; the ESPN ids are in the France
match table). Its team statistics are identical to World Rugby's for every field I compared (possession,
territory, tackles, missed tackles, metres...).

Identical numbers to the decimal mean that both use the same Opta data. So ESPN confirms that I read the
data correctly, but it does not check independently that Opta's analysts recorded the matches correctly.
There is no second, independent source for these matches in the public domain.

I do not keep ESPN data. The only thing I took from it is a confirmation that `turnovers conceded` =
`TurnoverOwnHalf + TurnoverOppHalf` (true on all 10 lines).

## 4. Sources I looked at and did not use

| Source | Result |
|---|---|
| TheBreakdown (`thebreakdown.xyz`) | the site is now about Minecraft; no rugby data |
| rugbyworldcup.com match pages | the same Opta numbers as the address above; copying them by hand would be slower, with the same terms |
| ESPN | the same Opta numbers; used only as a cross-check (section 3) |
| An official rugby data source with an open licence | I did not find one. Rugby has nothing like football's open datasets. |

## 5. Video clips

The video work (notebooks 05 and 06) uses three clips from Wikimedia Commons under the CC BY-SA 4.0
licence, filmed by Wikimedia contributors (NaBUru38 and Superchilum): Uruguay v Argentina XV (2016),
Uruguay v Russia (2015) and Italy v Georgia (2024). The authors, links and licences are listed in
`docs/VIDEO_CREDITS.md`. Any edited version, such as my annotated videos and the pictures in `docs/img/`,
is shared under the same licence with credit to the authors. An earlier test used a Pexels clip (free licence).

I do not use World Rugby's own footage (for example the official "Rugby World Cup 2023 | Full Match
Replays" playlist on YouTube). YouTube's terms forbid downloading videos, and the footage belongs to
World Rugby: using it, even with my pipeline, needs their permission (see `docs/PERMISSION_REQUEST.md`).

## 6. Limits of the source

* The definitions are not published with the data (see the `definition_basis` column of the data dictionary).
* Some statistics are judgements: "dominant" carries and tackles, or "clean breaks", are decided by Opta
  analysts watching the video. They are not measured by sensors.
* The feed leaves out zeros (DATA_FINDINGS.md, section 1).
* Possession and territory are shares of time, not numbers of possessions or of entries.
* The feed is not documented and could change; keeping the raw files protects the project against that.
