"""Cut 11 of the hero film, made from cut 10 (public/media/hero-film-10.mp4 and its portrait cut).

Five changes, everything else is cut 10's own frames and timing:

  1. The kitchen (frames 97-144, 4.0-6.0 s) was the one daylight shot in a sunset film. It is now golden hour: its
     first frame relit by GPT Image 2.6 (4K, every object kept), then a slow push-in made from it by MAGI-2
     (1080p, 4 s, retimed to the shot's 48 frames). It is cut in hard at both ends, as the old shot was.
  2. The climb out of the courtyard into the map (frames 193-212, 8.0-8.7 s) was a radial zoom blur. It is now a
     MAGI-2 shot between frame 192 and frame 213 (first and last frame), retimed to 46 frames at 24 fps.
  3. The routes drawing back into the site (frames 597-656) showed two SEBOTSE labels at once. They are made again
     by scripts/hero-routes-return.py from frames 596 and 657, which now draws one label.
  4. The zoom from the map onto the site (frames 682-709, 24.3-25.2 s) was blurred. It is now a MAGI-2 shot between
     frames 681 and 710, retimed to 46 frames at 24 fps.
  5. The descent onto the city (11.6-14 s) was flat and hazy: it gets local contrast, a little dehaze and
     saturation, eased in and out.

Each MAGI-2 transition is graded to the film (a per-channel gain matching its first and last frame to the film's,
interpolated) and crossfades from the film over its first three frames and into it over its last three, as the
model repaints texture. Frames with no duration in cut 10 (repeated timestamps) are dropped.

The portrait cut is cropped from the new frames at the same window as cut 10's portrait frame of the same index
(found by matching), and at the centre (x 600) for frames the transitions add.

Run (Python 3 with OpenCV and NumPy; ffmpeg):

    cd /tmp/c10
    ffmpeg -i hero-film-10.mp4 -fps_mode passthrough L/%04d.png              # 805 frames
    ffmpeg -i hero-film-10-portrait.mp4 -fps_mode passthrough P/%04d.png
    ffprobe -v error -select_streams v -show_entries frame=pts_time -of csv=p=0 hero-film-10.mp4 \
        | sed 's/,$//' > pts.txt
    ffmpeg -i a48.mp4 a/%03d.png ; ffmpeg -i b48.mp4 b/%03d.png ; ffmpeg -i k48.mp4 k/%03d.png
    python3 scripts/hero-routes-return.py L/0596.png L/0657.png G 60
    python3 scripts/hero-film-11.py /tmp/c10        # writes out/, outp/, land.txt, port.txt
    # encode as in README (two-pass x264; AV1 copies with SVT-AV1)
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


def window(i):
    """Where cut 10's portrait frame i sits in its landscape frame."""
    l = cv2.resize(cv2.imread(f'{W}/L/{i:04d}.png', 0), (960, 540))
    p = cv2.resize(cv2.imread(f'{W}/P/{i:04d}.png', 0), (360, 540))
    return int(cv2.minMaxLoc(cv2.matchTemplate(l, p, cv2.TM_CCOEFF_NORMED))[3][0] * 2)


def graded_city(img, t):
    """The descent onto the city: local contrast, dehaze and saturation, eased in and out."""
    w = city_weight(t)
    if w <= 0:
        return img
    f = img + (img - cv2.GaussianBlur(img, (0, 0), 25)) * 0.55 * w
    lo = cv2.GaussianBlur(f.min(2), (0, 0), 40)[..., None] * 0.35 * w
    f = (f - lo) / np.maximum(1 - lo / 255, 0.5)
    hsv = cv2.cvtColor(np.clip(f, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] *= 1 + 0.3 * w
    return cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)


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


def city_weight(t):
    return 0.8 * sm(t, 11.6, 12.1) * (1 - sm(t, 13.2, 14.0))


def frames():
    """(landscape frame, duration, portrait: a window x, or ('P', i) to copy cut 10's portrait frame i), in order."""
    for i in range(1, N + 1):
        d = dur(i)
        if 97 <= i <= 144:
            yield part('k', i - 96), d, CENTRE
        elif i == 193:
            for img in transition('a', 192, 213):
                yield img, STEP, CENTRE
        elif 194 <= i <= 212 or 683 <= i <= 709:
            continue
        elif 597 <= i <= 656:
            yield cv2.imread(f'{W}/G/G{i - 596:04d}.png').astype(np.float32), d, window(i)
        elif i == 682:
            for img in transition('b', 681, 710):
                yield img, STEP, CENTRE
        elif city_weight(pts[i - 1]) > 0:
            yield graded_city(film(i), pts[i - 1]), d, window(i)
        else:
            yield film(i), d, ('P', i)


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
print(f'film time 25.3 s (after the zoom) -> {25.3 + total - old:.2f} s')
