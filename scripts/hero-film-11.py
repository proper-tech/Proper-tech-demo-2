"""Cut 11 of the hero film: cut 10 (public/media/hero-film-10.mp4 and its portrait cut) with a new climb into the map.

In cut 10 the climb out of the courtyard into the map (frames 193-212, 8.0-8.7 s) was a radial zoom blur. Cut 11
replaces it with a MAGI-2 shot (Higgsfield, 1080p, 4 s, first and last frame) between frame 192 and frame 213,
retimed to 46 frames at 24 fps: the camera rises out of the courtyard, tilts down and climbs until the city is a
map, and the outline and the ULAANBAATAR label draw in. The shot is graded to the film (a per-channel gain matching
its first and last frame to the film's, interpolated) and crossfades from the film over its first three frames and
into it over its last three, as the model repaints texture. Every other frame is cut 10's own, at its own time;
frames with no duration in cut 10 (repeated timestamps) are dropped. The new frames sit in the middle of the
portrait cut (x 600), where cut 10's portrait cut has these frames too.

Run (Python 3 with OpenCV and NumPy; ffmpeg):

    cd /tmp/c10
    ffmpeg -i hero-film-10.mp4 -fps_mode passthrough L/%04d.png              # 805 frames
    ffmpeg -i hero-film-10-portrait.mp4 -fps_mode passthrough P/%04d.png
    ffprobe -v error -select_streams v -show_entries frame=pts_time -of csv=p=0 hero-film-10.mp4 \
        | sed 's/,$//' > pts.txt
    ffmpeg -i a48.mp4 a/%03d.png                                               # the MAGI-2 shot, 48 frames
    python3 scripts/hero-film-11.py /tmp/c10        # writes out/, outp/, land.txt, port.txt
    # then two-pass x264 from each list (ffmpeg -f concat, -fps_mode vfr): 4.6 Mb/s, portrait 1.85 Mb/s
"""
import os
import sys

import cv2
import numpy as np

W = sys.argv[1]
pts = [float(line) for line in open(f'{W}/pts.txt') if line.strip()]
N = len(pts)
STEP = 1 / 24
CENTRE = 600


def film(i):
    return cv2.imread(f'{W}/L/{i:04d}.png').astype(np.float32)


def part(name, k):
    return cv2.imread(f'{W}/{name}/{k:03d}.png').astype(np.float32)


def dur(i):
    return pts[i] - pts[i - 1] if i < N else 0.04


def gain(a, b):
    return b.reshape(-1, 3).mean(0) / np.maximum(a.reshape(-1, 3).mean(0), 1)


def sm(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def transition(name, before, after):
    """A MAGI-2 clip's frames 2-47 between film frames `before` and `after`, graded and crossfaded at its ends."""
    g0, g1 = gain(part(name, 1), film(before)), gain(part(name, 48), film(after))
    A, B = film(before), film(after)
    for k in range(2, 48):
        s = (k - 1) / 47
        img = np.clip(part(name, k) * ((1 - s) * g0 + s * g1), 0, 255)
        if k <= 4:
            img = img * ((k - 1) / 4) + A * (1 - (k - 1) / 4)
        if k >= 45:
            img = img * ((48 - k) / 4) + B * (1 - (48 - k) / 4)
        yield img


def frames():
    """(landscape frame, duration, portrait: a window x, or ('P', i) to copy cut 10's portrait frame i), in order."""
    for i in range(1, N + 1):
        if i == 193:
            for img in transition('a', 192, 213):
                yield img, STEP, CENTRE
        elif 194 <= i <= 212:
            continue
        else:
            yield film(i), dur(i), ('P', i)


os.makedirs(f'{W}/out', exist_ok=True)
os.makedirs(f'{W}/outp', exist_ok=True)
land, port = open(f'{W}/land.txt', 'w'), open(f'{W}/port.txt', 'w')
total, n = 0.0, 0
for img, d, x in frames():
    if d <= 1e-4:  # a repeated timestamp in cut 10: the next frame replaces it at once
        continue
    n += 1
    lp, pp = f'{W}/out/{n:04d}.png', f'{W}/outp/{n:04d}.png'
    u8 = img.astype(np.uint8)
    cv2.imwrite(lp, u8)
    cv2.imwrite(pp, cv2.imread(f'{W}/P/{x[1]:04d}.png') if isinstance(x, tuple) else u8[:, x:x + 720])
    for f, path in ((land, lp), (port, pp)):
        f.write(f"file '{path}'\nduration {d:.6f}\n")
    total += d
for f, path in ((land, lp), (port, pp)):
    f.write(f"file '{path}'\n")
    f.close()
old = pts[-1] + 0.04
print(f'{n} frames, {old:.3f} s -> {total:.3f} s (+{total - old:.3f} s)')
print(f'27.1 s in cut 10 -> {27.1 + total - old:.2f} s')
