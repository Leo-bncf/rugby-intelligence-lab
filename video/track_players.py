# Find and follow rugby players in a video.
# This script runs on my PC with the graphics card (GTX 1660 SUPER).
#
# How to run it:
#     python track_players.py my_clip.mp4 yolo11m.pt results_folder [tracker]
#
# tracker is "bytetrack.yaml" (default) or "botsort.yaml". BoT-SORT also measures how
# the whole image moved between two frames (the camera panning or zooming) and
# corrects for it, which matters when the camera follows the play.
#
# What it does, for every frame of the video:
#   1. YOLO finds every person in the image (players, referees, fans...).
#   2. ByteTrack gives each person a number (ID) and tries to keep the same
#      number for the same person from one frame to the next.
#   3. I find the pitch by its green colour. A person whose feet are on the
#      green is counted as a player. Everybody else (fans, staff) is ignored.
#   4. I save the average colour of the top half of each player's box (the shirt),
#      so I can later sort the players into two teams.
#
# What it saves in the results folder:
#   tracks.csv      one line per person per frame
#   annotated.mp4   the video with a box and a number on each player

import sys
import time
import csv
import os

import cv2
import numpy as np
from ultralytics import YOLO


def find_pitch(frame):
    # Turn the image into HSV colours: it is easier to say "green" in HSV than in RGB.
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    # Keep only the green pixels (hue between 35 and 90, not too dark, not grey).
    green = cv2.inRange(hsv, np.array([35, 60, 50]), np.array([90, 255, 255]))

    # Fill the small holes left by the white lines and by the players themselves.
    kernel = np.ones((25, 25), np.uint8)
    green = cv2.morphologyEx(green, cv2.MORPH_CLOSE, kernel)

    # Find the separate green areas. A flag in front of the camera can cut the pitch
    # in two, so I keep every big area, not just the biggest one.
    contours, _ = cv2.findContours(green, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    pitch = np.zeros(green.shape, np.uint8)
    if len(contours) == 0:
        return pitch

    biggest_area = 0
    for contour in contours:
        biggest_area = max(biggest_area, cv2.contourArea(contour))

    for contour in contours:
        if cv2.contourArea(contour) > 0.05 * biggest_area:
            # The "convex hull" is the outline with no dents: it also covers the players.
            outline = cv2.convexHull(contour)
            cv2.fillPoly(pitch, [outline], 255)
    return pitch


def shirt_colour(frame, x1, y1, x2, y2):
    # The shirt is roughly the middle of the box: below the head, above the shorts,
    # and away from the edges (the edges of the box are often grass).
    top = y1 + (y2 - y1) * 0.15
    bottom = y1 + (y2 - y1) * 0.5
    left = x1 + (x2 - x1) * 0.25
    right = x2 - (x2 - x1) * 0.25
    shirt = frame[int(top):int(bottom), int(left):int(right)]
    if shirt.size == 0:
        return [0, 0, 0]

    # Make a simple list of pixels (OpenCV stores colours as Blue, Green, Red).
    pixels = shirt.reshape(-1, 3).astype(int)
    blue = pixels[:, 0]
    green = pixels[:, 1]
    red = pixels[:, 2]

    # Remove grass pixels: clearly greener than both red and blue.
    not_grass = (green < red + 15) | (green < blue + 15)
    if not_grass.sum() > 5:
        pixels = pixels[not_grass]

    # The median is less affected by shadows and bright spots than the mean.
    blue, green, red = np.median(pixels, axis=0)
    return [int(red), int(green), int(blue)]


def main():
    video_file = sys.argv[1]
    model_file = sys.argv[2]
    out_folder = sys.argv[3]
    tracker = "bytetrack.yaml"
    if len(sys.argv) > 4:
        tracker = sys.argv[4]
    os.makedirs(out_folder, exist_ok=True)

    model = YOLO(model_file)
    video = cv2.VideoCapture(video_file)
    fps = video.get(cv2.CAP_PROP_FPS)
    width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
    writer = cv2.VideoWriter(os.path.join(out_folder, "annotated.mp4"),
                             cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))

    # Small videos are enlarged so that far-away players are big enough to be found.
    image_size = max(1280, width)

    lines = []
    frame_number = 0
    start = time.time()

    while True:
        ok, frame = video.read()
        if not ok:
            break  # end of the video

        pitch = find_pitch(frame)
        clean_frame = frame.copy()  # copy before drawing, to measure shirt colours

        # Steps 1 and 2: find people (class 0 = "person") and follow them.
        result = model.track(frame, persist=True, classes=[0], imgsz=image_size,
                             conf=0.25, tracker=tracker, verbose=False)[0]

        boxes = result.boxes.xyxy.tolist()
        scores = result.boxes.conf.tolist()
        if result.boxes.id is None:
            ids = [-1] * len(boxes)
        else:
            ids = result.boxes.id.int().tolist()

        for i in range(len(boxes)):
            x1, y1, x2, y2 = boxes[i]

            # Step 3: are the feet (bottom middle of the box) on the pitch?
            feet_x = int((x1 + x2) / 2)
            feet_y = int(y2)
            feet_x = min(feet_x, width - 1)
            feet_y = min(feet_y, height - 1)
            on_pitch = pitch[feet_y, feet_x] > 0

            # Step 4: shirt colour.
            red, green, blue = shirt_colour(clean_frame, x1, y1, x2, y2)

            lines.append([frame_number, round(frame_number / fps, 2), ids[i], round(scores[i], 2),
                          round(x1), round(y1), round(x2), round(y2), on_pitch, red, green, blue])

            # Draw: green box and number for players, thin grey box for everybody else.
            if on_pitch:
                cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)
                cv2.putText(frame, str(ids[i]), (int(x1), int(y1) - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            else:
                cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), (150, 150, 150), 1)

        # Draw the pitch outline in light blue, to check it by eye.
        contours, _ = cv2.findContours(pitch, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(frame, contours, -1, (255, 255, 0), 1)

        writer.write(frame)
        frame_number = frame_number + 1

    video.release()
    writer.release()

    # Save one line per person per frame.
    with open(os.path.join(out_folder, "tracks.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "time_s", "track_id", "confidence", "x1", "y1", "x2", "y2",
                    "on_pitch", "shirt_red", "shirt_green", "shirt_blue"])
        w.writerows(lines)

    seconds = time.time() - start
    print(f"{video_file} with {model_file} and {tracker}: {frame_number} frames in {seconds:.0f} s "
          f"({frame_number / seconds:.1f} frames per second), {len(lines)} people found")


main()
