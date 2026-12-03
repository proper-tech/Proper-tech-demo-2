"""The hero film's sixteen-second move round the towers, after cut 9 (cut 12).

Cut 9 (28 s, variable frame rate) ends where it begins, on the sunset frame of the two towers. Cut 12 adds a move
after it: MAGI-2 (Higgsfield, 15 s, 1080p, no sound; 37.5 credits) made from cut 9's last frame as its start image
and cut 9's first as its end image, the camera rising and drawing back, going slowly round the towers and settling
back on the opening frame. So the film runs 43.8 s and still loops without a seam.

Cut 9 keeps every frame, at its own time, so the page's map timing (HERO_FILM_MAP) still holds. The move follows it
at 24 frames a second (made at 25, so a little slower). Both ends of the move are cut 9's own frames redrawn, so the
joins need no dissolve over moving pictures, which would show double: the move's first three frames are eased in from
cut 9's last frame, and its last four, where the camera has settled, eased onto cut 9's first, which the loop goes
back to. Over its last 2.5 s the move's colour is eased onto cut 9's opening too. The portrait cut takes cut 9's own
portrait frames and the middle 720 pixels of the move, where cut 9's portrait sits at both ends (x 600).

Run (Python 3 with PyAV and NumPy; ffmpeg):

    python3 scripts/hero-orbit-splice.py hero-film-9.mp4 hero-film-9-portrait.mp4 magi-move.mp4 \
            master.mp4 master-portrait.mp4                       # near-lossless masters (x264, crf 12)
    # then two-pass x264 at 4.2 Mb/s (portrait: 1.85 Mb/s), keeping every frame's time:
    #   ffmpeg -i master.mp4 -an -fps_mode passthrough -enc_time_base 1/90000 -video_track_timescale 90000 \
    #          -c:v libx264 -preset slow -profile:v high -pix_fmt yuv420p -b:v 4200k \
    #          -x264-params keyint=250:min-keyint=25:colorprim=bt709:transfer=bt709:colormatrix=bt709 \
    #          -pass 1 -f mp4 /dev/null    (and -pass 2 -movflags +faststart hero-film-12.mp4)
"""
import sys
from fractions import Fraction

import av
import numpy as np

HERO, HERO_P, NEW, OUT, OUT_P = sys.argv[1:6]
FPS = 24  # the move's rate here
EASE = 2.5  # seconds of colour easing at the move's end
X0 = 600  # the portrait's crop of the landscape frame at cut 9's ends
TB = Fraction(1, 90000)


def decode(path):
    with av.open(path) as c:
        s = c.streams.video[0]
        for f in c.decode(s):
            yield f, float(f.pts * s.time_base)


def arr(frame):
    return frame.to_ndarray(format='bgr24').astype(np.float32)


# the move, all of it (378 frames at 1080p, about 2.4 GB as bytes)
moves = [f.to_ndarray(format='bgr24') for f, _ in decode(NEW)]
n = len(moves)
length = n / FPS

# its colour at the end against cut 9's opening frame, per channel
first = next(iter(decode(HERO)))[0]
gain = arr(first).mean((0, 1)) / moves[-1].astype(np.float32).mean((0, 1))
print('move frames', n, 'length', length, 'end gain', gain)


def move(k):
    """The move's frame k, its colour eased onto cut 9's opening over the last EASE seconds."""
    m = moves[min(max(k, 0), n - 1)].astype(np.float32)
    s = k / FPS
    r = min(max((s - (length - EASE)) / EASE, 0.0), 1.0)
    r = r * r * (3 - 2 * r)
    return m * (1 + (gain - 1) * r)


def open_out(path, w, h, rate):
    c = av.open(path, 'w', options={'movflags': '+faststart'})
    s = c.add_stream('libx264', rate=rate)
    s.width, s.height, s.pix_fmt = w, h, 'yuv420p'
    s.time_base = TB
    s.codec_context.time_base = TB
    s.options = {'crf': '12', 'preset': 'slow', 'profile': 'high',
                 'x264-params': 'keyint=48:min-keyint=12:colorprim=bt709:transfer=bt709:colormatrix=bt709'}
    return c, s


outs = [open_out(OUT, 1920, 1080, 30), open_out(OUT_P, 720, 1080, 30)]
last_pts = [-1, -1]


def put(i, img_or_frame, t):
    c, s = outs[i]
    if isinstance(img_or_frame, np.ndarray):
        f = av.VideoFrame.from_ndarray(np.clip(img_or_frame + 0.5, 0, 255).astype(np.uint8), format='bgr24')
        f = f.reformat(format='yuv420p')
    else:
        f = img_or_frame.reformat(format='yuv420p')
    p = int(round(t / TB))
    assert p > last_pts[i], (i, t)
    last_pts[i] = p
    f.pts, f.time_base = p, TB
    for pkt in s.encode(f):
        c.mux(pkt)


with av.open(HERO) as c:
    T0 = float(c.duration / av.time_base)
IN, OUT_N = 3, 4  # frames eased in from cut 9's last frame, and onto its first
lastf = lastp = firstf = firstp = None
count = 0
for (fl, t), (fp, tp) in zip(decode(HERO), decode(HERO_P)):
    assert abs(t - tp) < 1e-6
    if count == 0:
        firstf, firstp = arr(fl), arr(fp)
    lastf, lastp = fl, fp
    put(0, fl, t)
    put(1, fp, t)
    count += 1
lastf, lastp = arr(lastf), arr(lastp)
print('cut 9 frames', count, 'ends', T0)

for k in range(n):
    t = T0 + k / FPS
    m = move(k)
    mp = m[:, X0:X0 + 720]
    if k < IN:
        w = (k + 1) / (IN + 1)
        m, mp = (1 - w) * lastf + w * m, (1 - w) * lastp + w * mp
    elif k >= n - OUT_N:
        v = (k - (n - OUT_N) + 1) / (OUT_N + 1)
        m, mp = (1 - v) * m + v * firstf, (1 - v) * mp + v * firstp
    put(0, m, t)
    put(1, mp, t)
print('move frames', n, 'film length', T0 + n / FPS)

for c, s in outs:
    for pkt in s.encode():
        c.mux(pkt)
    c.close()
