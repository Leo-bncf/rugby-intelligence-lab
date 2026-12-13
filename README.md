# Rugby Intelligence Lab

I am a BSc Data Science student (Centrale Lyon and emlyon business school) and a rugby fan. I built this project to learn the
whole chain of a data project on a sport I know: collecting data and checking it, statistics, a small research assistant that
answers with its sources, and computer vision on match video. It started with France's five matches at the 2023 Rugby World Cup.

![Live view: players and teams in the video, and a 2D map of the pitch](docs/img/live_view.gif)

*Italy v Georgia 2024 (kick-off), video by Superchilum, Wikimedia Commons, CC BY-SA 4.0. My annotated version is under the same licence.*

> **Built with AI.** I built this project with the help of an AI assistant (Claude, by Anthropic), which wrote a large part of the
> code and of the text with me. I documented every data source, check and limit so that each result can be verified.

## The steps I went through

```mermaid
flowchart LR
    A[World Rugby match centre<br/>48 matches] --> B[Checks<br/>1,744 rugby rules]
    B --> C[Statistics<br/>France vs the tournament]
    A --> E[Match timelines<br/>35,000 events]
    E --> F[Pairs, timing,<br/>lineouts]
    E --> K[Tactics<br/>possessions, kick or keep]
    C --> D[Research assistant<br/>RAG with citations]
    F --> D
    K --> D
    V[Match video<br/>open-licence clips] --> Y[YOLO detection<br/>+ tracking]
    Y --> T[Teams<br/>K-means on shirt colours]
    T --> M[2D map<br/>pixels to metres]
```

Each step has its own notebook. Every notebook starts with why I did it, explains each piece of code before it runs, and ends with
what I learned.

### 1. Getting data I can trust (notebook 02)

I started by typing three of France's matches by hand, and two of my three possession values were wrong. So I switched to the
official statistics of the World Rugby match centre (collected by Opta): each file downloaded once, with a fingerprint to prove it
was not changed afterwards. Before any analysis I check the data with rules that must be true in rugby: the points must equal
5 × tries + 2 × conversions + 3 × kicks, both teams' possession must add up to 100%, a defender beaten by one team is a missed tackle
by the other... 1,744 checks in total.

Writing these rules taught me what the column names hide: `Penalties` means penalty goals kicked, `Tries` includes penalty tries,
the feed never stores zeros, and one match (Tonga v South Africa) has an error in the feed. Everything is in `docs/DATA_FINDINGS.md`.

### 2. Statistics (notebook 03)

I compared France with all 20 teams of the tournament. Two things made the comparison fair: adjusting for the opponent (Namibia is
not South Africa), and correcting for testing 24 metrics at once (Benjamini–Hochberg). What I found (`docs/RESEARCH_FINDINGS.md`):

* Territory is not linked to winning once team strength is taken into account: the world-ranking gap before the tournament
  explains about 69% of the winning margins on its own.
* France looked efficient, disciplined and fond of offloads, with a kicking plan that changed with the opponent. With five
  matches, none of this survives the correction: these are hypotheses, not proofs.

### 3. A research assistant that cites its sources (notebook 04)

![RAG pipeline](docs/img/rag_pipeline.png)

I wanted an assistant that cannot invent facts. It answers only from passages of my own checked documents and data (about 240 of them),
and must cite them. The search is BM25, plain arithmetic with no AI model, so it runs instantly on my laptop; the small local
language model that writes the answer is switched off by default. I measured the search with test questions, including questions
written after I had finished improving it, so the score is fair.

![A real search](docs/img/rag_example.png)

### 4. Players and teams in real match video (notebook 05)

YOLO, a convolutional neural network trained on everyday photos, finds the people in each frame; a tracker gives each one a
number; and K-means, which I wrote by hand, sorts the shirt colours into two teams.

![Teams by shirt colour](docs/img/teams_frame.png)

*Uruguay v Argentina XV 2016, video by NaBUru38, Wikimedia Commons, CC BY-SA 4.0.*

I counted players by hand to measure it: in open play it found 11 of the 12 players on the frame I counted; in a scrum it found
4 boxes for 16 players.

### 5. A live 2D map of the pitch (notebook 06)

To put players on a map I calibrated the camera with a homography, a 3×3 matrix that links pixels and metres. I found it from the
goal posts and the painted lines, which also told me this pitch is about 65 m wide, not the 70 m I had assumed. The dotted lines
below were not used to find it, and they still land on the painted lines.

![Calibration check](docs/img/calibration_check.png)

While the video plays, the program follows the camera's movement, finds the players on an enlarged view of the pitch (29 found
instead of 19), gives them a team, and turns their feet into metres on the map.

I did not train YOLO, but I opened it to see what it does: 24 blocks and 9.4 million learned numbers. The first layers react to
edges and to grass vs not-grass; deeper layers react to bigger shapes, and one of them has learned the cross shape of the goal posts.

![What the layers see](docs/img/yolo_feature_maps.png)

### 6. Who, when and where: the match events (notebook 07)

The match centre also has a timeline for each match: every tackle, ruck, kick, lineout, try and substitution, with its time,
player and place on the pitch (35,000 events for the tournament). I used it for the questions I most wanted to ask:

* **Pairs of players.** France scores more when some pairs are on the pitch, but mostly because of who they played. Compared with
  France in the same matches, the effect of a pair becomes small, and five matches cannot separate it from the line-up.
* **Timing.** France scored most in the last 10 minutes of their matches.
* **Lineouts.** France looked best of the 20 teams at turning lineouts near the opponent's line into tries (12 of 26), but 8 of
  those came against Namibia; without that match France is average. Breaking the result down by opponent stopped me from
  reporting a false finding.

### 7. Tactics: possessions, kick or keep, getting out of the 22 (notebook 08)

The feed does not say which team has the ball at each event, so I worked it out by comparing event counts with the official
statistics (a tackle belongs to the tackler, a turnover to the team that lost the ball). Then I cut every match into possessions
(about 50 per team) and looked at where they start, what the team does with the ball and how they end:

* Where a possession starts decides most of its value: about 2.3 points from the opponent's 22, almost nothing from a team's own 22.
* France were 2nd of 20 for points per possession, kept possessions short, lost the ball rarely, and got out of their own 22 safely
  (the opponent never scored just after). Against New Zealand they kicked 85% of their possessions from their own half: a
  "territory first" plan built for that match.
* From my 2D map I also measured each team's shape at a kick-off (width, depth, position): the events give the ball, the video gives
  the shape of the whole team.

### Events and video together

On a private extract of a World Cup match I also joined the events to the video with the match clock: the positions recorded by
Opta and the positions of my 2D map agree within about 2 metres. That footage belongs to World Rugby, so it is not in this
repository (see below).

## What does not work yet

| Part | Limit |
|---|---|
| Statistics | 5 France matches: descriptive, nothing statistically proven |
| Tracking | the number of a player is lost in rucks and for far-away players (median 1 to 1.5 s) |
| Ball | never found: too small for a general-purpose detector |
| Speed | 5 to 7 images per second on my GTX 1660 SUPER, against 25 to 30 in the video; the live mode skips images |
| Map | precise near the camera (8 pixels per metre), rough at the far end (1 pixel per metre); only for the main camera |
| Pairs of players | not measurable with 5 matches |

## Data and permissions

* The statistics and timelines come from the World Rugby match centre. Its terms allow personal, non-commercial use only, so the data
  is not in this repository, and the notebooks that show it (02, 03, 04, 07, 08) are published without their outputs: anyone can run
  them on their own machine. I have prepared a permission request (`docs/PERMISSION_REQUEST.md`).
* The video clips come from Wikimedia Commons under CC BY-SA 4.0 (`docs/VIDEO_CREDITS.md`); my pictures and videos made from them
  are under the same licence.
* World Rugby's own match footage is not used in this repository.

## How to run it

```bash
pip install -r requirements.txt
python scripts/build_reference.py        # the list of the 48 matches
python scripts/build_dataset.py          # statistics: download once, clean, check, features
python scripts/build_events.py           # match timelines: events, players, time on the pitch
python -m unittest discover tests        # unit tests
python video/calibrate_pitch.py data/video/calibration/italy_georgia_2024_config.json
# on a computer with an NVIDIA graphics card (see video/requirements-video.txt):
python video/live_pitch_view.py italy_georgia_2024.mp4 yolo11s.pt italy_georgia_2024.json out 2 show
```

## Folders

```
src/        loading, cleaning, checks, features, statistics, events, tactics, RAG (plain Python)
scripts/    build the dataset, the events, the data dictionary, the README pictures
video/      detection, tracking, calibration, live view, event captions, look inside YOLO (need a graphics card)
notebooks/  02 data · 03 statistics · 04 RAG · 05 video · 06 live map · 07 events · 08 tactics
docs/       where the data comes from, data dictionary, findings, credits, publishing notes, pictures
tests/      unit tests
```

## Credits

* Statistics and timelines: World Rugby match centre, collected by Opta (private study use, see `docs/PROVENANCE.md`).
* Video clips: Wikimedia Commons contributors NaBUru38 and Superchilum, CC BY-SA 4.0 (`docs/VIDEO_CREDITS.md`).
* YOLO11 and the trackers: Ultralytics (AGPL-3.0).
* Built with the help of Claude (Anthropic).
