# Calibrate the camera of a clip: find the homography that links image pixels and pitch metres.
#
#     python video/calibrate_pitch.py data/video/calibration/italy_georgia_2024_config.json
#
# A homography is a 3x3 matrix H. A point (x, y) of the pitch in metres goes to the image point (u, v):
#       [u', v', w'] = H @ [x, y, 1],   u = u' / w',   v = v' / w'
# It is exact for a flat pitch and a camera without lens distortion. Its inverse does the opposite
# (pixels -> metres), which is what the 2D map needs.
#
# Pitch coordinates (metres):
#   x = along the pitch, 0 at the try line nearest to the posts I measured, growing into the field
#   y = across the pitch, 0 at one touchline, WIDTH at the other
#
# Method:
#   1. Painted lines are faint. A "top-hat" filter keeps thin strips brighter than the grass around them.
#   2. For each line I can name, the config gives a rough position (2 points, by hand); I fit a straight
#      line exactly through the white pixels near it.
#   3. Where two named lines cross, I know the point in metres AND in pixels. The goal-post bases
#      (measured by hand) add more points.
#   4. The Direct Linear Transform (DLT) finds the H that matches all these points best.
#   5. The width of a pitch is not always 70 m, so I try widths from 60 to 74 m and keep the best one.
#
# The config file (JSON) says, for one clip:
#   "clip", "reference_time_s", "length_m", "crop_top_px" (where the pitch starts in the image)
#   "posts": [[u, v, x, y_offset_from_middle], ...]   post bases: pixel position and place in metres
#   "lines": {name: [[u1, v1], [u2, v2], [u_min, u_max]]} rough line positions
#   "line_metres": {name: ["x", value] or ["y", value]}  x = 22 means "the 22 m line"; y can be
#                  a number (from the y = 0 touchline) or "W-5" (5 m from the other touchline)
#   "crossings": [[line_a, line_b], ...]                which line crossings to use
#   "extra_points": [[u, v, x, y], ...]                  optional points read by hand
#   "ignore_boxes": [[u1, v1, u2, v2], ...]              optional TV graphics (scoreboard...) that the
#                  camera-following step must ignore: they stay still when the camera moves or cuts

import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import rgb_to_hsv
from scipy import ndimage

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_frame(video, time_s, image_file):
    os.system(f'ffmpeg -v error -y -ss {time_s} -i "{video}" -frames:v 1 "{image_file}"')
    return plt.imread(image_file)[:, :, :3]


def painted_line_pixels(image, top):
    # Top-hat filter on the brightness: thin strips brighter than their surroundings stay.
    brightness = rgb_to_hsv(image)[:, :, 2] * 255
    tophat = ndimage.white_tophat(brightness, size=(15, 15))
    white = tophat > 22
    white[:top, :] = False   # above the pitch: stands, sky
    return white


def fit_line(white, p1, p2, x_range, band=7):
    # Least-squares straight line  y = a * x + b  through the white pixels close to the rough line.
    ys, xs = np.nonzero(white)
    (x1, y1), (x2, y2) = p1, p2
    distance = np.abs((y2 - y1) * xs - (x2 - x1) * ys + x2 * y1 - y2 * x1) / np.hypot(x2 - x1, y2 - y1)
    near = (distance < band) & (xs >= x_range[0]) & (xs <= x_range[1])
    a, b = np.polyfit(xs[near], ys[near], 1)
    close = np.abs(ys[near] - (a * xs[near] + b)) < 3     # second pass without players, logos...
    a, b = np.polyfit(xs[near][close], ys[near][close], 1)
    return a, b


def crossing(line1, line2):
    a1, b1 = line1
    a2, b2 = line2
    x = (b2 - b1) / (a1 - a2)
    return (x, a1 * x + b1)


def y_value(value, width):
    # A y position can be a number of metres, or "W-5" = 5 m from the other touchline.
    if isinstance(value, str) and value.startswith("W-"):
        return width - float(value[2:])
    return float(value)


def homography_from_points(pitch_points, image_points):
    # Direct Linear Transform: each pair of points gives 2 equations; the solution of A h = 0
    # is the last row of V in the singular value decomposition of A.
    rows = []
    for i in range(len(pitch_points)):
        x, y = pitch_points[i]
        u, v = image_points[i]
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    _, _, vt = np.linalg.svd(np.array(rows, dtype=float))
    H = vt[-1].reshape(3, 3)
    return H / H[2, 2]


def project(H, points):
    points = np.asarray(points, dtype=float)
    result = (H @ np.column_stack([points, np.ones(len(points))]).T).T
    return result[:, :2] / result[:, 2:3]


def matching_points(config, lines, width):
    pitch = []
    image = []
    for u, v, x, offset in config["posts"]:
        pitch.append((x, width / 2 + offset))
        image.append((u, v))
    for name_a, name_b in config["crossings"]:
        position = {}
        for name in [name_a, name_b]:
            axis, value = config["line_metres"][name]
            position[axis] = value
        pitch.append((float(position["x"]), y_value(position["y"], width)))
        image.append(crossing(lines[name_a], lines[name_b]))
    for u, v, x, y in config.get("extra_points", []):
        pitch.append((x, y_value(y, width)))
        image.append((u, v))
    return pitch, image


def main():
    config_file = sys.argv[1]
    with open(config_file) as f:
        config = json.load(f)
    folder = os.path.dirname(os.path.abspath(config_file))
    name = config["name"]
    clip = os.path.join(PROJECT, config["clip"])
    length = config["length_m"]

    image = read_frame(clip, config["reference_time_s"], os.path.join(folder, name + "_reference.png"))
    white = painted_line_pixels(image, config["crop_top_px"])

    lines = {}
    for line_name in config["lines"]:
        p1, p2, x_range = config["lines"][line_name]
        lines[line_name] = fit_line(white, p1, p2, x_range)
        print(f"{line_name:16s} y = {lines[line_name][0]:.5f} x + {lines[line_name][1]:.2f}")

    # Try every width and keep the one where the points agree best.
    results = []
    for width in np.arange(60, 74.01, 0.25):
        pitch, pixels = matching_points(config, lines, width)
        H = homography_from_points(pitch, pixels)
        errors = np.sqrt(((project(H, pitch) - np.array(pixels)) ** 2).sum(axis=1))
        results.append((np.sqrt((errors ** 2).mean()), width))
    best_error, best_width = min(results)
    pitch, pixels = matching_points(config, lines, best_width)
    H = homography_from_points(pitch, pixels)
    error_70 = [r[0] for r in results if r[1] == 70][0]
    print(f"best width: {best_width} m (error {best_error:.2f} pixels); with 70 m: {error_70:.2f} pixels")

    calibration = {"clip": os.path.basename(config["clip"]), "reference_time_s": config["reference_time_s"],
                   "pitch_length_m": length, "pitch_width_m": best_width,
                   "H_pitch_to_reference": H.tolist(), "rms_error_px": best_error,
                   "ignore_boxes": config.get("ignore_boxes", []),
                   "width_search": [[w, e] for e, w in results]}
    with open(os.path.join(folder, name + ".json"), "w") as f:
        json.dump(calibration, f, indent=2)

    # Picture to check by eye: every line of the pitch drawn with the calibration.
    plt.figure(figsize=(16, 9))
    plt.imshow(image)
    for x in [0, 22, 50, length - 22, length]:
        p = project(H, [(x, y) for y in np.linspace(0, best_width, 200)])
        plt.plot(p[:, 0], p[:, 1], color="yellow", linewidth=1)
    for x in [5, 40, 60, length - 5]:
        p = project(H, [(x, y) for y in np.linspace(0, best_width, 200)])
        plt.plot(p[:, 0], p[:, 1], color="cyan", linewidth=0.8, linestyle=":")
    for y in [0, best_width]:
        p = project(H, [(x, y) for x in np.linspace(0, length, 200)])
        plt.plot(p[:, 0], p[:, 1], color="yellow", linewidth=1)
    for y in [5, 15, best_width - 15, best_width - 5]:
        p = project(H, [(x, y) for x in np.linspace(0, length, 200)])
        plt.plot(p[:, 0], p[:, 1], color="cyan", linewidth=0.8, linestyle=":")
    for u, v in pixels:
        plt.scatter(u, v, s=25, color="red", zorder=3)
    plt.xlim(0, image.shape[1])
    plt.ylim(image.shape[0], config["crop_top_px"] - 50)
    plt.axis("off")
    plt.title(f"Calibration: solid = lines, dotted = dashed lines, red = matching points "
              f"(pitch {length:.0f} x {best_width} m)", loc="left")
    plt.savefig(os.path.join(folder, name + "_check.png"), dpi=80, bbox_inches="tight")
    print("saved", os.path.join(folder, name + ".json"))


main()
