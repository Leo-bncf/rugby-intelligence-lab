# Makes the pictures used in the README (docs/img/). Only reads files that already exist: no AI model runs.
#
#     python scripts/make_readme_figures.py
#
# Every picture made from video comes from clips under the CC BY-SA 4.0 licence (credits in
# docs/VIDEO_CREDITS.md), so these pictures are under CC BY-SA 4.0 too.

import os
import shutil
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src import rag  # noqa: E402

IMG = os.path.join(ROOT, "docs", "img")
VIDEO = os.path.join(ROOT, "data", "video")
os.makedirs(IMG, exist_ok=True)
BLUE = "#257de0"
GREY = "#666666"


def box(ax, x, y, w, h, title, text, colour):
    ax.add_patch(plt.Rectangle((x, y), w, h, facecolor=colour, edgecolor="none", alpha=0.15))
    ax.add_patch(plt.Rectangle((x, y), w, h, facecolor="none", edgecolor=colour, linewidth=1.5))
    ax.text(x + w / 2, y + h - 0.18, title, ha="center", va="top", fontsize=10, fontweight="bold")
    ax.text(x + w / 2, y + h - 0.55, text, ha="center", va="top", fontsize=8, color="#333333")


def arrow(ax, x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops={"arrowstyle": "->", "color": GREY, "lw": 1.5})


# ---------------------------------------------------------------------------
# 1. The RAG pipeline
# ---------------------------------------------------------------------------
corpus = rag.build_corpus()
index = rag.build_index(corpus)
all_questions = rag.TUNING_QUESTIONS + rag.HOLDOUT_QUESTIONS + rag.EVENT_QUESTIONS
found = rag.evaluate_retrieval(index, all_questions)["hit@5"].sum()

fig, ax = plt.subplots(figsize=(12, 3.6))
ax.set_xlim(0, 12)
ax.set_ylim(0, 3.6)
ax.axis("off")
box(ax, 0.1, 1.0, 2.6, 2.2, "1. Corpus", f"{len(corpus)} checked passages:\nmy findings and data notes,\n+ fact cards written by code\nfrom the validated tables", BLUE)
box(ax, 3.2, 1.0, 2.6, 2.2, "2. Search (BM25)", "score every passage:\nrare words count more,\nlong passages count less\n(plain arithmetic, no AI)", BLUE)
box(ax, 6.3, 1.0, 2.6, 2.2, "3. Prompt", "question + the 5 best\npassages, numbered [1]..[5]\n+ rules: use only these,\ncite them, say when unsure", BLUE)
box(ax, 9.4, 1.0, 2.5, 2.2, "4. Answer", "a small local model\n(Ollama, switched off\nby default) writes the\nanswer with citations", "#f47230")
arrow(ax, 2.7, 2.1, 3.2, 2.1)
arrow(ax, 5.8, 2.1, 6.3, 2.1)
arrow(ax, 8.9, 2.1, 9.4, 2.1)
ax.text(6, 0.45, f"Tested with {len(all_questions)} questions: the right passage is in the top 5 for {found} of them.",
        ha="center", fontsize=9, color=GREY)
ax.set_title("A research assistant that answers only from my own validated documents (RAG)", loc="left", fontsize=12)
plt.savefig(os.path.join(IMG, "rag_pipeline.png"), dpi=150, bbox_inches="tight")
plt.close()

# ---------------------------------------------------------------------------
# 2. A real search
# ---------------------------------------------------------------------------
question = "Does territory go with winning matches?"
passages = rag.search(index, question, k=3)
fig, ax = plt.subplots(figsize=(12, 3.3))
ax.axis("off")
ax.text(0, 1.0, "Question:  " + question, fontsize=12, fontweight="bold", va="top", transform=ax.transAxes)
y = 0.86
for _, p in passages.iterrows():
    text = p["text"].replace("\n", " ")
    if len(text) > 230:
        text = text[:230] + " ..."
    words = text.split(" ")
    lines = []
    line = ""
    for word in words:
        if len(line) + len(word) > 125:
            lines.append(line)
            line = ""
        line = line + word + " "
    lines.append(line)
    ax.text(0, y, f"[{p['rank']}]  score {p['score']:.1f}   source: {p['source']}", fontsize=9, color=BLUE,
            fontweight="bold", va="top", transform=ax.transAxes)
    ax.text(0.03, y - 0.08, "\n".join(lines), fontsize=8.5, va="top", transform=ax.transAxes, family="monospace")
    y = y - 0.11 - 0.075 * len(lines)
ax.text(0, 0.02, "The language model would get these passages and must answer only from them, citing [1], [2]...",
        fontsize=9, color=GREY, transform=ax.transAxes)
plt.savefig(os.path.join(IMG, "rag_example.png"), dpi=150, bbox_inches="tight")
plt.close()

# ---------------------------------------------------------------------------
# 3. Pictures made by the video scripts, copied with clear names
# ---------------------------------------------------------------------------
copies = [
    ("calibration/calibration_check.png", "calibration_check.png"),
    ("inside_yolo/yolo_feature_maps.png", "yolo_feature_maps.png"),
    ("inside_yolo/yolo_first_filters.png", "yolo_first_filters.png"),
    ("inside_yolo/yolo_detections.png", "yolo_detections.png"),
]
for source, target in copies:
    path = os.path.join(VIDEO, source)
    if os.path.exists(path):
        shutil.copy(path, os.path.join(IMG, target))
    else:
        print("missing:", path)

# ---------------------------------------------------------------------------
# 4. One frame of the live view (Italy v Georgia)
# ---------------------------------------------------------------------------
os.system(f'ffmpeg -v error -y -ss 14 -i "{VIDEO}/live/live_view.mp4" -frames:v 1 "{IMG}/live_view_frame.jpg"')

# 5. Teams by shirt colour on the Uruguay v Argentina XV clip (frame at 75 s)
tracks = pd.read_csv(os.path.join(VIDEO, "uruguay_argentina_2016_botsort", "tracks.csv"))
players = tracks[tracks["on_pitch"] == True]
frame_file = os.path.join(VIDEO, "frame_75s.png")
if not os.path.exists(frame_file):
    os.system(f'ffmpeg -v error -y -ss 75 -i "{VIDEO}/clips/uruguay_argentina_2016.mp4" -frames:v 1 "{frame_file}"')
# K-means with 2 groups on the shirt colours of the whole clip (same method as notebook 05).
colours = players[["shirt_red", "shirt_green", "shirt_blue"]].to_numpy(dtype=float)
random = np.random.default_rng(0)
centres = colours[random.choice(len(colours), 2, replace=False)]
for _ in range(50):
    distances = np.zeros((len(colours), 2))
    for j in range(2):
        distances[:, j] = ((colours - centres[j]) ** 2).sum(axis=1)
    groups = distances.argmin(axis=1)
    for j in range(2):
        centres[j] = colours[groups == j].mean(axis=0)
players = players.copy()
players["group"] = groups
in_frame = players[players["frame"] == 2250]
fig, ax = plt.subplots(figsize=(9, 6.8))
ax.imshow(plt.imread(frame_file))
for i, b in in_frame.iterrows():
    colour = "yellow" if b["group"] == 0 else "magenta"
    ax.add_patch(plt.Rectangle((b["x1"], b["y1"]), b["x2"] - b["x1"], b["y2"] - b["y1"], fill=False,
                               edgecolor=colour, linewidth=2))
ax.axis("off")
ax.set_title("Players found by YOLO, coloured by shirt group (Uruguay v Argentina XV, 2016)", loc="left", fontsize=10)
plt.savefig(os.path.join(IMG, "teams_frame.png"), dpi=100, bbox_inches="tight")
plt.close()
print("pictures written to", IMG)
