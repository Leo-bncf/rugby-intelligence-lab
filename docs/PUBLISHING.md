# Before publishing (GitHub, LinkedIn)

> This project was built with the help of an AI assistant (Claude, by Anthropic).

## What can be published as it is

| Part | Why it is fine |
|---|---|
| All the code (`src/`, `scripts/`, `video/`, `tests/`) | my own work |
| `docs/` (findings, provenance, dictionary, this file) | my own text; a few figures derived from the statistics are quoted, with the source |
| `data/reference/` (list of matches, data dictionary) | public facts (dates, teams, scores) and my own definitions |
| `data/video/calibration/italy_georgia_2024.json` | my own numbers |
| `docs/img/` pictures, the GIF, notebooks 05 and 06 | made from CC BY-SA 4.0 clips: shared under CC BY-SA 4.0 with credit (`docs/VIDEO_CREDITS.md`) |

## What must NOT be published without World Rugby's permission

| Part | Where it is | What protects it |
|---|---|---|
| raw and processed statistics | `data/raw`, `data/processed`, `data/derived` | already excluded by `.gitignore` |
| tables and charts made from the statistics | the saved outputs of notebooks 02, 03, 04, 07 and 08 | cleared before every push (below) |
| World Rugby match footage | `data/video/private_world_rugby/` (a private 2-minute extract and its notebook) | already excluded by `.gitignore`; the permission request is in `docs/PERMISSION_REQUEST.md` |

## Steps for the first push

1. Clear the outputs of the notebooks that show statistics (the code and the explanations stay; anyone can run them
   again on their own machine):

   ```bash
   jupyter nbconvert --clear-output --inplace notebooks/02_official_match_stats.ipynb \
       notebooks/03_statistical_research.ipynb notebooks/04_rag_assistant.ipynb notebooks/07_match_events.ipynb \\
       notebooks/08_tactics.ipynb
   ```

2. Check what git will publish: no file from `data/raw`, `data/processed`, `data/derived` or `data/video` (except the
   calibration) must appear.

   ```bash
   git status --short --untracked-files=all
   ```

3. Choose a licence. A common choice: MIT for the code, and CC BY-SA 4.0 (required) for the pictures and videos made from
   the Wikimedia Commons clips.
4. Commit and push to a new GitHub repository.

If World Rugby gives permission, the notebook outputs can be restored by running the notebooks again.

## LinkedIn

* The video and the pictures come from CC BY-SA 4.0 clips: credit the authors in the post (see the draft in
  `docs/LINKEDIN_POST.md`).
* Say that the project was built with the help of AI.
* Quote at most a few figures from the statistics, with the source (World Rugby / Opta), until permission is given.
