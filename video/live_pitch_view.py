# Live view: players, teams and ball in the video, and a 2D map of the pitch next to it.
# Runs on my PC with the graphics card.
#
#     python live_pitch_view.py clip.mp4 yolo11s.pt calibration.json out_folder [zoom] [show]
#
# zoom (default 2): how much the pitch part of the image is enlarged before detection. 2 for a wide view
# from far away (players 10 to 20 pixels tall), 1 for TV footage (players 60 to 150 pixels tall).
#
# Add "show" at the end to watch it live in a window (press q to stop). In this mode the program stays in
# step with the clock: when it is slower than the video (5 to 6 images per second on a GTX 1660 SUPER,
# against 30 in the video), it skips images instead of falling behind, like a live system would.
#
# For every frame:
#   1. CAMERA: the camera moves. I find the same points of the stands in this frame and in the
#      calibration image (ORB features), and compute the homography between the two images (RANSAC
#      ignores the points that moved, like players). Combined with the calibration, it gives the link
#      between this frame and the pitch in metres.
#   2. DETECTION + TRACKING: YOLO finds people (class 0) and balls (class 32); BoT-SORT keeps an ID per person.
#      Far-away players are only 10 to 20 pixels tall, so I cut out the pitch part of the image and enlarge
#      it 2 times before giving it to YOLO. On the calibration frame this finds 29 players instead of 19.
#   3. ON THE PITCH: the feet of each person are converted to metres. Only people inside the pitch
#      (with a 3 m margin) are players. Substitutes, photographers and stewards fall outside.
#   4. TEAMS: during the first 3 seconds I collect the shirt colours (in the Lab colour space) and group them
#      with K-means (3 groups:
#      two teams and "other", e.g. the referee). Then every player gets the closest group, and each ID keeps
#      the group it was given most often (majority vote).
#   5. DRAWING: the video with boxes on the left, the 2D map on the right (dots, short trails, the ball).
#
# Saved in out_folder: live_view.mp4 (the side-by-side video), positions.csv (metres per player per frame),
# run_info.json (speed).

import sys
import os
import json
import time
import csv

import cv2
import numpy as np
from ultralytics import YOLO

PERSON = 0
BALL = 32
MIN_MATCHES = 40     # fewer matching points than this = the camera shows another view (cut, close-up)
ORB_SCALE = 0.5      # the camera movement is measured on a half-size image (faster, precise enough)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def to_pitch(H_image_to_pitch, u, v):
    # pixels -> metres
    p = H_image_to_pitch @ np.array([u, v, 1.0])
    return p[0] / p[2], p[1] / p[2]


def shirt_colour(frame, x1, y1, x2, y2):
    # Median colour of the middle of the box, without grass pixels (same idea as track_players.py).
    top = int(y1 + (y2 - y1) * 0.15)
    bottom = int(y1 + (y2 - y1) * 0.5)
    left = int(x1 + (x2 - x1) * 0.25)
    right = int(x2 - (x2 - x1) * 0.25)
    shirt = frame[top:bottom, left:right]
    if shirt.size == 0:
        return None
    pixels = shirt.reshape(-1, 3).astype(int)
    blue, green, red = pixels[:, 0], pixels[:, 1], pixels[:, 2]
    not_grass = (green < red + 15) | (green < blue + 15)
    if not_grass.sum() < 3:
        return None
    return np.median(pixels[not_grass], axis=0)   # B, G, R


def colour_features(bgr):
    # The shirt colour in the Lab colour space: L = lightness, a = green to red, b = blue to yellow.
    # In RGB a white shirt in the shadow is "far" from a white shirt in the sun; in Lab the shadow mostly
    # changes L. So I give L half the weight: the teams are separated by their colour more than by light.
    lab = cv2.cvtColor(np.uint8([[bgr]]), cv2.COLOR_BGR2LAB)[0][0].astype(float)
    return np.array([lab[0] * 0.5, lab[1], lab[2]])


def kmeans(points, k, rounds=30):
    random = np.random.default_rng(0)
    centres = points[random.choice(len(points), k, replace=False)].astype(float)
    for _ in range(rounds):
        distances = np.zeros((len(points), k))
        for j in range(k):
            distances[:, j] = ((points - centres[j]) ** 2).sum(axis=1)
        groups = distances.argmin(axis=1)
        for j in range(k):
            if (groups == j).sum() > 0:
                centres[j] = points[groups == j].mean(axis=0)
    return groups, centres


# ---------------------------------------------------------------------------
# The 2D map
# ---------------------------------------------------------------------------
def make_map(length, width, height_px):
    # Everything needed to draw the map: sizes in metres and the number of pixels per metre.
    margin = 6                                    # metres shown around the pitch
    scale = height_px / (length + 2 * margin)     # pixels per metre
    return {"length": length, "width": width, "margin": margin, "scale": scale,
            "height": height_px, "width_px": int((width + 2 * margin) * scale)}


def map_point(m, x, y):
    # Metres -> map pixels. The near try line is at the bottom of the map, the far one at the top (like the video).
    px = int((m["margin"] + y) * m["scale"])
    py = int(m["height"] - (m["margin"] + x) * m["scale"])
    return px, py


def map_background(m):
    length = m["length"]
    width = m["width"]
    image = np.zeros((m["height"], m["width_px"], 3), np.uint8)
    image[:] = (40, 110, 40)
    white = (235, 235, 235)
    cv2.rectangle(image, map_point(m, 0, 0), map_point(m, length, width), white, 2)
    for x in [22, 50, length - 22]:
        cv2.line(image, map_point(m, x, 0), map_point(m, x, width), white, 1)
    for x in [5, 40, 60, length - 5]:
        for y in np.arange(0, width, 4):
            cv2.line(image, map_point(m, x, y), map_point(m, x, min(y + 2, width)), white, 1)
    for x, label in [(0, "try line"), (22, "22"), (50, "halfway"), (length - 22, "22"), (length, "try line")]:
        px, py = map_point(m, x, width)
        cv2.putText(image, label, (px - 52, py - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.35, white, 1)
    return image


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def main():
    video_file = sys.argv[1]
    model_file = sys.argv[2]
    calibration_file = sys.argv[3]
    out_folder = sys.argv[4]
    zoom = 2.0
    show = False
    for extra in sys.argv[5:]:
        if extra == "show":
            show = True
        else:
            zoom = float(extra)
    os.makedirs(out_folder, exist_ok=True)

    with open(calibration_file) as f:
        calibration = json.load(f)
    length = calibration["pitch_length_m"]
    width = calibration["pitch_width_m"]
    H_pitch_to_reference = np.array(calibration["H_pitch_to_reference"])

    video = cv2.VideoCapture(video_file)
    fps = video.get(cv2.CAP_PROP_FPS)

    # Reference image (the one used for the calibration) and its ORB features.
    video.set(cv2.CAP_PROP_POS_MSEC, calibration["reference_time_s"] * 1000)
    ok, reference = video.read()
    video.set(cv2.CAP_PROP_POS_FRAMES, 0)
    orb = cv2.ORB_create(nfeatures=2000)
    reference_grey = cv2.resize(cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY), None, fx=ORB_SCALE, fy=ORB_SCALE)
    # TV graphics (scoreboard, logos) never move: points on them would "match" in every shot.
    # The mask tells ORB to ignore them (0 = ignore, 255 = use).
    orb_mask = np.full(reference_grey.shape, 255, np.uint8)
    for u1, v1, u2, v2 in calibration.get("ignore_boxes", []):
        orb_mask[int(v1 * ORB_SCALE):int(v2 * ORB_SCALE), int(u1 * ORB_SCALE):int(u2 * ORB_SCALE)] = 0
    reference_points, reference_descriptors = orb.detectAndCompute(reference_grey, orb_mask)
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING)

    # Part of the image that contains the pitch: from just above the far try line to the bottom.
    corners = []
    for x, y in [(0, 0), (length, 0), (length, width), (0, width)]:
        p = H_pitch_to_reference @ np.array([x, y, 1.0])
        corners.append(p[1] / p[2])
    crop_top = max(0, int(min(corners)) - 60)
    # A half-size image is a "scaled" homography: S maps full-size pixels to half-size pixels.
    S = np.diag([ORB_SCALE, ORB_SCALE, 1.0])

    model = YOLO(model_file)
    pitch_map = make_map(length, width, 720)
    background = map_background(pitch_map)
    video_width = int(720 * reference.shape[1] / reference.shape[0])
    writer = cv2.VideoWriter(os.path.join(out_folder, "live_view.mp4"), cv2.VideoWriter_fourcc(*"mp4v"),
                             fps, (video_width + pitch_map["width_px"], 720))

    H_reference_to_frame = np.eye(3)
    colour_samples = []          # shirt colours (Lab) collected during the first 3 seconds
    colour_samples_bgr = []      # the same colours in BGR, to draw each team with its real colour
    team_centres = None          # K-means centres (Lab) once learned
    group_colours = None         # average BGR colour of each group, for drawing
    team_order = None            # which K-means group is team A, team B, other
    votes = {}                   # track id -> [votes for group 0, 1, 2]
    trails = {}                  # track id -> last positions on the map (metres)
    rows = []
    frame_number = 0      # position in the video
    processed = 0         # images actually analysed (fewer than frame_number in live mode)
    images_with_map = 0   # images where the camera view matched the calibration
    model_seconds = 0.0
    start = time.time()

    while True:
        if show and frame_number > 0:
            # Live mode: jump to the image that should be on screen now.
            should_be_at = int((time.time() - start) * fps)
            while frame_number < should_be_at:
                if not video.grab():
                    break
                frame_number = frame_number + 1
        ok, frame = video.read()
        if not ok:
            break
        clean = frame.copy()

        # 1. Camera movement since the reference image.
        grey = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), None, fx=ORB_SCALE, fy=ORB_SCALE)
        points, descriptors = orb.detectAndCompute(grey, orb_mask)
        map_ok = False
        if descriptors is not None:
            pairs = matcher.knnMatch(reference_descriptors, descriptors, k=2)
            good = []
            for pair in pairs:
                if len(pair) == 2 and pair[0].distance < 0.75 * pair[1].distance:   # Lowe's ratio test
                    good.append(pair[0])
            if len(good) > 30:
                source = np.float32([reference_points[m.queryIdx].pt for m in good])
                target = np.float32([points[m.trainIdx].pt for m in good])
                H, inliers = cv2.findHomography(source, target, cv2.RANSAC, 3.0)
                if H is not None and inliers.sum() >= MIN_MATCHES:
                    H_reference_to_frame = np.linalg.inv(S) @ H @ S   # back to full-size pixels
                    map_ok = True
        H_pitch_to_frame = H_reference_to_frame @ H_pitch_to_reference
        H_frame_to_pitch = np.linalg.inv(H_pitch_to_frame)

        # 2. Detection and tracking (people and balls).
        t0 = time.time()
        if map_ok:
            top = crop_top
        else:
            top = 0      # another view: look at the whole image
        pitch_part = cv2.resize(frame[top:, :], None, fx=zoom, fy=zoom)
        result = model.track(pitch_part, persist=True, classes=[PERSON, BALL], imgsz=pitch_part.shape[1], conf=0.15,
                             tracker="botsort.yaml", verbose=False)[0]
        model_seconds = model_seconds + time.time() - t0

        boxes = result.boxes.xyxy.tolist()
        classes = result.boxes.cls.int().tolist()
        scores = result.boxes.conf.tolist()
        if result.boxes.id is None:
            ids = [-1] * len(boxes)
        else:
            ids = result.boxes.id.int().tolist()

        players = []
        ball = None
        for i in range(len(boxes)):
            # back from the enlarged crop to the full image
            x1 = boxes[i][0] / zoom
            y1 = boxes[i][1] / zoom + top
            x2 = boxes[i][2] / zoom
            y2 = boxes[i][3] / zoom + top
            if classes[i] == BALL:
                if ball is None or scores[i] > ball[4]:
                    ball = (x1, y1, x2, y2, scores[i])
                continue
            if scores[i] < 0.25:
                continue
            # 3. Feet -> metres. Keep only people inside the pitch (3 m margin).
            if map_ok:
                x_m, y_m = to_pitch(H_frame_to_pitch, (x1 + x2) / 2, y2)
                if x_m < -3 or x_m > length + 3 or y_m < -3 or y_m > width + 3:
                    cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), (150, 150, 150), 1)
                    continue
            else:
                # No map for this view: no pitch test, so only keep the clearest detections.
                if scores[i] < 0.4:
                    continue
                x_m, y_m = None, None
            bgr = shirt_colour(clean, x1, y1, x2, y2)
            colour = None
            if bgr is not None:
                colour = colour_features(bgr)
            players.append([ids[i], x1, y1, x2, y2, x_m, y_m, colour])
            if team_centres is None and colour is not None:
                colour_samples.append(colour)
                colour_samples_bgr.append(bgr)

        # 4. Learn the teams after 3 seconds of video.
        if team_centres is None and frame_number >= int(3 * fps) and len(colour_samples) > 50:
            groups, team_centres = kmeans(np.array(colour_samples), 3)
            bgr_samples = np.array(colour_samples_bgr)
            group_colours = []
            for j in range(3):
                group_colours.append(bgr_samples[groups == j].mean(axis=0))
            sizes = [(groups == j).sum() for j in range(3)]
            team_order = list(np.argsort(sizes)[::-1])   # two biggest groups = the teams, smallest = other

        map_image = background.copy()
        for player in players:
            track_id, x1, y1, x2, y2, x_m, y_m, colour = player
            group = -1
            if team_centres is not None and colour is not None:
                distances = ((team_centres - colour) ** 2).sum(axis=1)
                if track_id not in votes:
                    votes[track_id] = [0, 0, 0]
                votes[track_id][int(distances.argmin())] += 1
            if track_id in votes:
                group = int(np.argmax(votes[track_id]))    # majority vote over the frames seen so far

            if group == -1:
                draw_colour = (255, 255, 255)
                team = "unknown"
            elif group == team_order[2]:
                draw_colour = (0, 220, 255)
                team = "other"
            else:
                draw_colour = tuple(int(c) for c in group_colours[group])
                team = "A" if group == team_order[0] else "B"

            cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), draw_colour, 2)
            cv2.putText(frame, str(track_id), (int(x1), int(y1) - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.5, draw_colour, 1)

            if x_m is None:
                # No map for this view: only the box, and the position is not known.
                rows.append([frame_number, round(frame_number / fps, 3), track_id, team,
                             None, None, int(x1), int(y1), int(x2), int(y2)])
                continue

            # Smooth the map position a little (players do not jump), and keep a short trail.
            if track_id in trails and len(trails[track_id]) > 0:
                last_x, last_y = trails[track_id][-1]
                x_m = 0.6 * last_x + 0.4 * x_m
                y_m = 0.6 * last_y + 0.4 * y_m
            trail = trails.get(track_id, [])
            trail.append((x_m, y_m))
            trails[track_id] = trail[-15:]

            for k in range(1, len(trails[track_id])):
                cv2.line(map_image, map_point(pitch_map, *trails[track_id][k - 1]), map_point(pitch_map, *trails[track_id][k]),
                         draw_colour, 1)
            # Dark shirts (black) get a white outline so they stay visible on the green map.
            if sum(draw_colour) < 200:
                outline = (235, 235, 235)
            else:
                outline = (20, 20, 20)
            cv2.circle(map_image, map_point(pitch_map, x_m, y_m), 6, draw_colour, -1)
            cv2.circle(map_image, map_point(pitch_map, x_m, y_m), 6, outline, 1)
            rows.append([frame_number, round(frame_number / fps, 3), track_id, team,
                         round(x_m, 2), round(y_m, 2), int(x1), int(y1), int(x2), int(y2)])

        if map_ok:
            images_with_map = images_with_map + 1
        if not map_ok:
            # Another camera view (cut, close-up, replay): the map is switched off, the trails start again.
            trails = {}
            cv2.putText(map_image, "map off: the camera", (20, 340), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (235, 235, 235), 2)
            cv2.putText(map_image, "shows another view", (20, 370), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (235, 235, 235), 2)

        if ball is not None and map_ok:
            x1, y1, x2, y2, score = ball
            cv2.circle(frame, (int((x1 + x2) / 2), int((y1 + y2) / 2)), 12, (0, 140, 255), 2)
            # The map shows where the ball's image point meets the ground. When the ball is in the air this
            # is NOT its real position (its height is unknown), so it is drawn as a ring, not a dot.
            x_m, y_m = to_pitch(H_frame_to_pitch, (x1 + x2) / 2, y2)
            if -5 < x_m < length + 5 and -5 < y_m < width + 5:
                cv2.circle(map_image, map_point(pitch_map, x_m, y_m), 7, (0, 140, 255), 2)
            rows.append([frame_number, round(frame_number / fps, 3), -1, "ball",
                         round(x_m, 2), round(y_m, 2), int(x1), int(y1), int(x2), int(y2)])

        # Legend of the map.
        if team_centres is not None:
            legend = [("team A", tuple(int(c) for c in group_colours[team_order[0]])),
                      ("team B", tuple(int(c) for c in group_colours[team_order[1]])),
                      ("other (referee...)", (0, 220, 255)), ("ball (ring)", (0, 140, 255))]
            cv2.rectangle(map_image, (4, 4), (150, 12 + 16 * len(legend)), (20, 50, 20), -1)
            for k in range(len(legend)):
                label, colour = legend[k]
                cv2.circle(map_image, (14, 16 + 16 * k), 5, colour, -1)
                cv2.putText(map_image, label, (24, 20 + 16 * k), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (235, 235, 235), 1)

        # Pitch outline on the video (checks that the calibration follows the camera).
        corners_px = []
        for x, y in [(0, 0), (length, 0), (length, width), (0, width)]:
            p = H_pitch_to_frame @ np.array([x, y, 1.0])
            corners_px.append((int(p[0] / p[2]), int(p[1] / p[2])))
        if map_ok:
            cv2.polylines(frame, [np.array(corners_px, np.int32)], True, (255, 255, 0), 1)

        # 5. Side by side.
        small = cv2.resize(frame, (video_width, 720))
        elapsed = time.time() - start
        processed = processed + 1
        cv2.putText(small, f"{processed / elapsed:.1f} images analysed per second", (10, 25), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (255, 255, 255), 2)
        combined = np.hstack([small, map_image])
        writer.write(combined)
        if show:
            cv2.imshow("live", combined)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
        frame_number = frame_number + 1

    video.release()
    writer.release()
    if show:
        cv2.destroyAllWindows()

    with open(os.path.join(out_folder, "positions.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "time_s", "track_id", "team", "x_m", "y_m", "x1", "y1", "x2", "y2"])
        w.writerows(rows)
    total = time.time() - start
    info = {"video": os.path.basename(video_file), "model": model_file, "frames": frame_number,
            "zoom": zoom, "crop_top_px": crop_top, "images_with_map": images_with_map,
            "video_fps": fps, "total_seconds": round(total, 1),
            "images_analysed": processed,
            "images_per_second_total": round(processed / total, 2),
            "images_per_second_model_only": round(processed / model_seconds, 2),
            "team_colours_bgr": None if group_colours is None else [[round(float(c)) for c in g] for g in group_colours],
            "team_centres_lab": None if team_centres is None else team_centres.round(1).tolist(),
            "team_order": None if team_order is None else [int(t) for t in team_order]}
    with open(os.path.join(out_folder, "run_info.json"), "w") as f:
        json.dump(info, f, indent=2)
    print(json.dumps(info))


main()
