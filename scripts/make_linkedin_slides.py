# Makes the LinkedIn carousel: 6 portrait slides (1080 x 1350) and one PDF with all of them.
#
#     python scripts/make_linkedin_slides.py
#
# Only pictures I am allowed to share: video clips under CC BY-SA 4.0 (credited on each slide) and my own
# diagrams. No chart made from World Rugby statistics (they need World Rugby's permission first).
# Output: data/linkedin/ (not in the repository: I post it myself).

import os
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "docs", "img")
OUT = os.path.join(ROOT, "data", "linkedin")
os.makedirs(OUT, exist_ok=True)

BLUE = "#257de0"
DARK = "#191919"
GREY = "#666666"
CREDIT_ITALY = "Video: Italy v Georgia 2024, Superchilum, Wikimedia Commons, CC BY-SA 4.0 (annotated version, same licence)"
CREDIT_URUGUAY = "Video: Uruguay v Argentina XV 2016, NaBUru38, Wikimedia Commons, CC BY-SA 4.0"


def make_slide_pictures():
    # Pictures re-framed for a portrait phone screen (saved in data/linkedin/).
    import json
    import numpy as np
    import pandas as pd

    # 1. live view: the pitch part of the video on top, the map turned sideways below
    frame = plt.imread(os.path.join(IMG, "live_view_frame.jpg"))
    video = frame[300:720, 0:1280]
    # The map is drawn again from the saved positions of the same moment (14 s), larger and sideways.
    calibration_file = os.path.join(ROOT, "data", "video", "calibration", "italy_georgia_2024.json")
    with open(calibration_file) as f:
        pitch = json.load(f)
    length = pitch["pitch_length_m"]
    width = pitch["pitch_width_m"]
    positions = pd.read_csv(os.path.join(ROOT, "data", "video", "live", "positions.csv"))
    moment = positions[(positions["frame"] == 14 * 30) & (positions["team"] != "ball")]

    fig, axes = plt.subplots(2, 1, figsize=(10, 9.2), gridspec_kw={"height_ratios": [420 / 1280 * 10, 0.75 * 10 * width / length]})
    axes[0].imshow(video)
    axes[0].axis("off")
    axes[0].set_title("the video, with the players and their team", loc="left", fontsize=13, color=GREY)
    ax = axes[1]
    ax.add_patch(plt.Rectangle((-6, -4), length + 12, width + 8, color="#2f7d32"))
    ax.plot([0, length, length, 0, 0], [0, 0, width, width, 0], color="white", linewidth=2)
    for x in [22, 50, length - 22]:
        ax.plot([x, x], [0, width], color="white", linewidth=1.2)
    for x in [5, 40, 60, length - 5]:
        ax.plot([x, x], [0, width], color="white", linewidth=0.8, linestyle="--")
    colours = {"A": "#2349c9", "B": "#d63a2f", "other": "#ffdc00"}
    names = {"A": "Italy", "B": "Georgia", "other": "referee and officials"}
    for team in ["A", "B", "other"]:
        group = moment[moment["team"] == team]
        ax.scatter(group["x_m"], width - group["y_m"], s=90, color=colours[team], edgecolor="white", linewidth=1.2,
                   zorder=3, label=names[team])
    ax.set_xlim(-6, length + 6)
    ax.set_ylim(-4, width + 4)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("the same moment on my 2D map (metres; the camera is behind the left try line)", loc="left", fontsize=13, color=GREY)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=3, frameon=False, fontsize=12)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "pic_live.png"), dpi=110)
    plt.close()

    # 3. calibration: full-resolution lines on the reference image, cut in two halves stacked
    calibration_folder = os.path.join(ROOT, "data", "video", "calibration")
    with open(os.path.join(calibration_folder, "italy_georgia_2024.json")) as f:
        calibration = json.load(f)
    H = np.array(calibration["H_pitch_to_reference"])
    length = calibration["pitch_length_m"]
    width = calibration["pitch_width_m"]
    reference = plt.imread(os.path.join(calibration_folder, "italy_georgia_2024_reference.png"))

    def to_image(points):
        points = np.array(points, dtype=float)
        result = (H @ np.column_stack([points, np.ones(len(points))]).T).T
        return result[:, :2] / result[:, 2:3]

    fig, axes = plt.subplots(2, 1, figsize=(10, 6.4))
    for k in range(2):
        ax = axes[k]
        ax.imshow(reference)
        for x in [0, 22, 50, length - 22, length]:
            line = to_image([(x, y) for y in np.linspace(0, width, 100)])
            ax.plot(line[:, 0], line[:, 1], color="yellow", linewidth=1.6)
        for y in [0, width]:
            line = to_image([(x, y) for x in np.linspace(0, length, 100)])
            ax.plot(line[:, 0], line[:, 1], color="yellow", linewidth=1.6)
        for x in [5, 40, 60, length - 5]:
            line = to_image([(x, y) for y in np.linspace(0, width, 100)])
            ax.plot(line[:, 0], line[:, 1], color="cyan", linewidth=1.2, linestyle=":")
        ax.set_xlim(0 if k == 0 else 960, 960 if k == 0 else 1920)
        ax.set_ylim(1080, 680)
        ax.axis("off")
    axes[0].set_title("yellow: the pitch lines computed from my calibration   dotted: lines it never saw",
                      loc="left", fontsize=12, color=GREY)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "pic_calibration.png"), dpi=110)
    plt.close()

    # 4. inside the network: 6 panels cut from the feature-map grid, large, with captions
    grid = plt.imread(os.path.join(IMG, "yolo_feature_maps.png"))[:, :, :3]
    rows = [(270, 471), (510, 711), (751, 951), (991, 1192), (1231, 1432)]       # layers 0, 2, 4, 6, 10
    cols = [(11, 212), (228, 429), (446, 646), (663, 864), (880, 1081), (1097, 1298)]
    ink = (grid[:260, 11:212] < 0.93).any(axis=2).mean(axis=1) > 0.8   # rows of the picture, not of its title
    first = int(np.argmax(ink))
    panels = [(grid[first:first + 200, 11:212], "the input image"),
              (grid[rows[0][0]:rows[0][1], cols[1][0]:cols[1][1]], "layer 0: grass vs not grass"),
              (grid[rows[1][0]:rows[1][1], cols[2][0]:cols[2][1]], "layer 2: outlines of players and lines"),
              (grid[rows[1][0]:rows[1][1], cols[3][0]:cols[3][1]], "layer 2: players and posts as blobs"),
              (grid[rows[3][0]:rows[3][1], cols[2][0]:cols[2][1]], "layer 6: tall vertical things (posts)"),
              (grid[rows[4][0]:rows[4][1], cols[4][0]:cols[4][1]], "layer 10: the cross shape of the posts")]
    fig, axes = plt.subplots(3, 2, figsize=(9, 12))
    for k in range(6):
        ax = axes[k // 2][k % 2]
        ax.imshow(panels[k][0])
        ax.set_title(panels[k][1], loc="left", fontsize=14, color=DARK)
        ax.axis("off")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "pic_network.png"), dpi=110)
    plt.close()

    # 5. the assistant: the 4 steps drawn vertically, big text
    fig, ax = plt.subplots(figsize=(9, 10))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    steps = [("1. My knowledge", "about 245 passages: my findings, my data notes,\nand fact cards written by code from checked tables", BLUE),
             ("2. Search (BM25)", "every passage gets a score: rare words count more\nplain arithmetic, instant, no AI model", BLUE),
             ("3. The prompt", "the question + the 5 best passages, numbered\nrules: use only these, cite them, say when unsure", BLUE),
             ("4. The answer", "a small model on my own computer writes it,\nwith a citation [1], [2]... for every fact", "#f47230")]
    for k in range(4):
        y = 7.6 - k * 2.45
        name, text, colour = steps[k]
        ax.add_patch(plt.Rectangle((0.3, y), 9.4, 1.9, facecolor=colour, alpha=0.12, edgecolor=colour, linewidth=2))
        ax.text(0.7, y + 1.45, name, fontsize=20, fontweight="bold", color=DARK, va="center")
        ax.text(0.7, y + 0.65, text, fontsize=14, color="#333333", va="center", linespacing=1.4)
        if k < 3:
            ax.annotate("", xy=(5, y - 0.5), xytext=(5, y), arrowprops={"arrowstyle": "->", "color": GREY, "lw": 2})
    plt.savefig(os.path.join(OUT, "pic_rag.png"), dpi=110, bbox_inches="tight")
    plt.close()


def slide(number, title, subtitle, image_file, credit, bullets=None):
    # 1080 x 1350 pixels = 10.8 x 13.5 inches at 100 dots per inch.
    fig = plt.figure(figsize=(10.8, 13.5), dpi=100)
    fig.patch.set_facecolor("white")
    fig.text(0.07, 0.95, f"{number}/6", fontsize=16, color=BLUE, fontweight="bold", va="top")
    fig.text(0.07, 0.915, title, fontsize=30, color=DARK, fontweight="bold", va="top")
    fig.text(0.07, 0.855, textwrap.fill(subtitle, 62), fontsize=17, color=GREY, va="top", linespacing=1.4)
    if image_file is not None:
        if os.path.exists(os.path.join(OUT, image_file)):
            image = plt.imread(os.path.join(OUT, image_file))
        else:
            image = plt.imread(os.path.join(IMG, image_file))
        height, width = image.shape[0], image.shape[1]
        box_w, box_h = 0.88, 0.60
        # keep the picture's proportions inside the box
        if width / height > (box_w * 10.8) / (box_h * 13.5):
            w = box_w
            h = box_w * 10.8 * height / width / 13.5
        else:
            h = box_h
            w = box_h * 13.5 * width / height / 10.8
        ax = fig.add_axes([0.5 - w / 2, 0.76 - h, w, h])
        ax.imshow(image)
        ax.axis("off")
    if bullets is not None:
        y = 0.70
        for bullet in bullets:
            fig.text(0.09, y, "•", fontsize=20, color=BLUE, va="top")
            fig.text(0.13, y, textwrap.fill(bullet, 52), fontsize=19, color=DARK, va="top", linespacing=1.45)
            y = y - 0.035 * (1 + len(textwrap.fill(bullet, 52).splitlines()))
    fig.text(0.07, 0.07, "Rugby Intelligence Lab · github.com/Leo-bncf/rugby-intelligence-lab", fontsize=13, color=DARK)
    fig.text(0.07, 0.045, "Built with the help of AI (Claude, by Anthropic).", fontsize=11, color=GREY)
    if credit:
        fig.text(0.07, 0.025, credit, fontsize=10, color=GREY)
    return fig


make_slide_pictures()
slides = [
    slide(1, "Rugby, data and computer vision",
          "A student project: I find the players in match video, give them a team, and put them on a 2D map of the pitch, in metres.",
          "pic_live.png", CREDIT_ITALY),
    slide(2, "Who is who: teams by shirt colour",
          "YOLO finds the people; K-means, which I wrote by hand, groups the shirt colours into two teams. Good in open play, "
          "lost in scrums and rucks.",
          "teams_frame.png", CREDIT_URUGUAY),
    slide(3, "From pixels to metres",
          "A homography (a 3x3 matrix) links the image and the pitch. I found it from the goal posts and the painted lines; "
          "it also showed that this pitch is 65 m wide, not 70.",
          "pic_calibration.png", CREDIT_ITALY),
    slide(4, "Inside the neural network",
          "I opened YOLO (9.4 million learned numbers). Early layers react to edges and grass; deeper ones to bigger shapes, "
          "one even to the goal posts. Nobody programmed that.",
          "pic_network.png", CREDIT_ITALY),
    slide(5, "An assistant that cites its sources",
          "It answers only from my own checked documents and data, and must cite them. The search is plain arithmetic (BM25): "
          "instant, no AI model needed.",
          "pic_rag.png", ""),
    slide(6, "What I learned", "Mostly about limits, and about checking before believing.", None, "",
          bullets=["Check the data with rules that must be true: it revealed errors in the official feed.",
                   "Compare like with like: a 'great' pair of players had mostly played Namibia.",
                   "A small p-value can still be one match: 8 of France's 12 'lineout tries' came against Namibia.",
                   "Finding players is easy; keeping their identity in a ruck is hard.",
                   "My GTX 1660 does 6 images per second, not 30: live is a hardware question."]),
]

pdf_path = os.path.join(OUT, "rugby_intelligence_lab_carousel.pdf")
with PdfPages(pdf_path) as pdf:
    for i in range(len(slides)):
        slides[i].savefig(os.path.join(OUT, f"slide_{i + 1}.png"), dpi=100)
        pdf.savefig(slides[i])
        plt.close(slides[i])
print("slides and PDF written to", OUT)
