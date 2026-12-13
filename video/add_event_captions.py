# Adds the match events (from the World Rugby timeline) to a live-view video: a caption under the video,
# and a star on the 2D map where Opta recorded the event.
#
#     python add_event_captions.py live_view.mp4 captions.csv out.mp4
#
# captions.csv has one line per event: video_time_s, text, pitch_x_m, pitch_y_m (the last two can be empty),
# plus the pitch size in the columns length_m and width_m (same on every line).
# The map drawn by live_pitch_view.py is on the right of the video: 720 pixels high, with 6 m of margin
# around the pitch, so a point (x, y) in metres is at the same place as in live_pitch_view.py.

import sys
import csv

import cv2

video_file = sys.argv[1]
captions_file = sys.argv[2]
out_file = sys.argv[3]
SHOW_SECONDS = 2.5

captions = []
with open(captions_file) as f:
    for row in csv.DictReader(f):
        captions.append(row)
length = float(captions[0]["length_m"])
width = float(captions[0]["width_m"])
margin = 6
scale = 720 / (length + 2 * margin)

video = cv2.VideoCapture(video_file)
fps = video.get(cv2.CAP_PROP_FPS)
frame_width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
frame_height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
map_width = int((width + 2 * margin) * scale)
video_part_width = frame_width - map_width
writer = cv2.VideoWriter(out_file, cv2.VideoWriter_fourcc(*"mp4v"), fps, (frame_width, frame_height))

frame_number = 0
while True:
    ok, frame = video.read()
    if not ok:
        break
    t = frame_number / fps
    showing = []
    for c in captions:
        start = float(c["video_time_s"])
        if start <= t < start + SHOW_SECONDS:
            showing.append(c)
    for k in range(len(showing)):
        c = showing[k]
        y_text = frame_height - 20 - 30 * (len(showing) - 1 - k)
        cv2.rectangle(frame, (10, y_text - 24), (video_part_width - 10, y_text + 8), (0, 0, 0), -1)
        cv2.putText(frame, c["text"], (20, y_text), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        if c["pitch_x_m"] != "" and c["pitch_y_m"] != "":
            # same formula as map_point() in live_pitch_view.py, shifted by the width of the video part
            px = video_part_width + int((margin + float(c["pitch_y_m"])) * scale)
            py = int(720 - (margin + float(c["pitch_x_m"])) * scale)
            cv2.drawMarker(frame, (px, py), (0, 255, 255), cv2.MARKER_STAR, 22, 2)
    writer.write(frame)
    frame_number = frame_number + 1

video.release()
writer.release()
print(frame_number, "frames written with", len(captions), "events")
