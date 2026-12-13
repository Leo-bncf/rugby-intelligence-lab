# A look inside the neural network (YOLO11s) used to find the players.
# Runs on my PC with the graphics card.
#
#     python look_inside_yolo.py yolo11s.pt clip.mp4 time_in_seconds out_folder
#
# YOLO is a convolutional neural network (CNN). I did not train it: it was trained by Ultralytics on the
# COCO dataset (330,000 images, 80 kinds of objects). This script shows:
#   1. its layers: what each one is and how many numbers (parameters) it learned;
#   2. the first layer's filters: small 3x3 patterns the network compares with every part of the image;
#   3. what some layers "see" on a real frame of the match (their feature maps);
#   4. the final result: the boxes.
#
# A convolution layer slides each of its filters over the image and writes, at each position, how much
# the patch looks like the filter. Early layers find edges and colours; later layers combine them into
# bigger shapes (legs, bodies...). Every layer also makes the image smaller, so later layers look at
# larger parts of the picture.

import sys
import os
import csv

import cv2
import numpy as np
import torch
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from ultralytics import YOLO

model_file = sys.argv[1]
video_file = sys.argv[2]
time_s = float(sys.argv[3])
out_folder = sys.argv[4]
os.makedirs(out_folder, exist_ok=True)

yolo = YOLO(model_file)
network = yolo.model            # the PyTorch network inside
layers = network.model          # the list of its blocks

# ---------------------------------------------------------------------------
# 1. The layers
# ---------------------------------------------------------------------------
explanations = {
    "Conv": "convolution + normalisation + activation: finds patterns",
    "C3k2": "several small convolution blocks with a shortcut: richer patterns",
    "SPPF": "pooling at several sizes: looks at small and large areas at once",
    "C2PSA": "attention: lets far-apart parts of the image talk to each other",
    "Upsample": "makes the feature map 2 times bigger again (no learning)",
    "Concat": "glues two feature maps together (no learning)",
    "Detect": "the head: turns features into boxes and class scores",
}
rows = []
total = 0
for i in range(len(layers)):
    name = type(layers[i]).__name__
    count = 0
    for p in layers[i].parameters():
        count = count + p.numel()
    total = total + count
    rows.append([i, name, count, explanations.get(name, "")])
with open(os.path.join(out_folder, "yolo_layers.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["layer", "type", "parameters", "what it does"])
    w.writerows(rows)
print("layers:", len(layers), " parameters:", total)

# ---------------------------------------------------------------------------
# 2. The filters of the first layer: 32 filters of 3 x 3 pixels on 3 colours
#    (32 x 3 x 3 x 3 = 864 weights, + 64 numbers of the normalisation = the 928 parameters of layer 0).
#    I show all 32.
# ---------------------------------------------------------------------------
first_filters = layers[0].conv.weight.detach().cpu().numpy()   # shape: (32, 3, 3, 3)
fig, axes = plt.subplots(4, 8, figsize=(8, 4.4))
for k in range(len(first_filters)):
    f = first_filters[k].transpose(1, 2, 0)                       # 3 x 3 x colour
    f = (f - f.min()) / (f.max() - f.min() + 1e-9)                # stretch to 0..1 to display it
    ax = axes[k // 8][k % 8]
    ax.imshow(f[:, :, ::-1], interpolation="nearest")             # BGR -> RGB
    ax.axis("off")
fig.suptitle(f"The {len(first_filters)} filters of the first layer (3 x 3 pixels each, shown as colours)", fontsize=9)
plt.savefig(os.path.join(out_folder, "yolo_first_filters.png"), dpi=150, bbox_inches="tight")
plt.close()

# ---------------------------------------------------------------------------
# 3. Feature maps on a real frame
# ---------------------------------------------------------------------------
video = cv2.VideoCapture(video_file)
video.set(cv2.CAP_PROP_POS_MSEC, time_s * 1000)
ok, frame = video.read()
# A square part of the pitch with players (400 x 400 pixels), enlarged to 640 x 640 (x 1.6).
crop = frame[640:1040, 450:850]
crop = cv2.resize(crop, (640, 640))

# "Hooks" let me keep the output of chosen layers while the network runs.
saved = {}
watched = [0, 2, 4, 6, 10]


def make_hook(index):
    def hook(module, inputs, output):
        saved[index] = output.detach().cpu()
    return hook


for index in watched:
    layers[index].register_forward_hook(make_hook(index))

image = torch.from_numpy(crop[:, :, ::-1].copy()).permute(2, 0, 1).float().unsqueeze(0) / 255.0
device = next(network.parameters()).device
with torch.no_grad():
    network.eval()
    network(image.to(device))

fig, axes = plt.subplots(len(watched) + 1, 6, figsize=(12, 2.2 * (len(watched) + 1)))
axes[0][0].imshow(crop[:, :, ::-1])
axes[0][0].set_title("input (640 x 640)", fontsize=8)
for k in range(6):
    axes[0][k].axis("off")
for row in range(len(watched)):
    index = watched[row]
    maps = saved[index][0]                 # channels x height x width
    # The 5 channels that react the most on this image, plus the average of all channels.
    strength = maps.mean(dim=(1, 2))
    best = torch.argsort(strength, descending=True)[:5]
    ax = axes[row + 1][0]
    ax.imshow(maps.mean(dim=0), cmap="magma")
    ax.set_title(f"layer {index} ({type(layers[index]).__name__}): average\n{maps.shape[0]} maps of "
                 f"{maps.shape[1]} x {maps.shape[2]}", fontsize=7)
    ax.axis("off")
    for k in range(5):
        ax = axes[row + 1][k + 1]
        ax.imshow(maps[best[k]], cmap="magma")
        ax.set_title(f"map {int(best[k])}", fontsize=7)
        ax.axis("off")
plt.tight_layout()
plt.savefig(os.path.join(out_folder, "yolo_feature_maps.png"), dpi=110, bbox_inches="tight")
plt.close()

# ---------------------------------------------------------------------------
# 4. The final result on the same image
# ---------------------------------------------------------------------------
result = yolo.predict(crop, classes=[0], conf=0.25, imgsz=640, verbose=False)[0]
drawing = crop.copy()
for (x1, y1, x2, y2), score in zip(result.boxes.xyxy.tolist(), result.boxes.conf.tolist()):
    cv2.rectangle(drawing, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)
    cv2.putText(drawing, f"{score:.2f}", (int(x1), int(y1) - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1)
cv2.imwrite(os.path.join(out_folder, "yolo_detections.png"), drawing)
print("people found on the crop:", len(result.boxes))
