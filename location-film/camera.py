"""The camera: centre (lon, lat), zoom (web-map levels) and bearing, keyframed in seconds.

Between keyframes the move is a zoom-to-point, as a map app's flyTo: the zoom eases, and the centre moves in
step with the scale (w = 2^-zoom), so the place being zoomed into stays put on screen instead of sliding."""
import math

from scene import LANDMARKS, SITE_CENTRE

import os

# ORIENT=landscape renders the big-screen cut at 2560 x 1440. Its layout is designed as if 1920 x 1080 (the
# portrait cut's 1080 is the same short side), so every size is scaled by K and the zoom by log2(K).
LANDSCAPE = os.environ.get('ORIENT') == 'landscape'
W, H, FPS = (2560, 1440, 30) if LANDSCAPE else (1080, 1920, 30)
K = min(W, H) / 1080


def merc(lon, lat):
    return (lon + 180) / 360, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2


def unmerc(x, y):
    return x * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y))))


def ease(t):
    return t * t * (3 - 2 * t) if t < 1 else 1.0


def ease_io(t):  # a softer start and end than smoothstep, for the long flights
    t = min(max(t, 0.0), 1.0)
    return 0.5 - 0.5 * math.cos(math.pi * t)


S = SITE_CENTRE
mid = lambda a, b, k=0.5: (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
L = {lm['id']: lm['at'] for lm in LANDMARKS}

# (time, lon, lat, zoom, bearing)
KEYS = [
    (6.6, 106.89, 47.933, 10.15, 0),
    (8.6, 106.93, 47.93, 10.45, 0),
    (10.6, 106.925, 47.928, 10.55, 0),
    (15.6, S[0], S[1], 18.7, 0),
    (19.0, S[0], S[1], 19.0, 0),
    (22.0, S[0], 47.9235, 15.55, 0),
    (25.0, S[0], 47.9230, 15.45, 0),
    (26.4, *mid(S, L['roundabout']), 16.0, 0),
    (29.4, *mid(S, L['roundabout']), 16.1, 0),
    (30.9, *mid(S, L['square']), 15.35, 0),
    (34.0, *mid(S, L['square']), 15.42, 0),
    (35.5, *mid(S, L['embassy']), 15.45, 0),
    (38.6, *mid(S, L['embassy']), 15.52, 0),
    (41.0, 106.9147, 47.9180, 15.25, 0),
    (47.0, 106.9147, 47.9180, 15.18, 0),
]

# landscape: the same story, framed for a wide screen; the closing shot leaves the right third to the list
KEYS_LAND = [
    (6.6, 106.89, 47.933, 10.35, 0),
    (8.6, 106.93, 47.93, 10.65, 0),
    (10.6, 106.925, 47.928, 10.85, 0),
    (15.6, S[0], S[1], 18.2, 0),
    (19.0, S[0], S[1], 18.55, 0),
    (22.0, S[0] + 0.004, 47.9228, 15.4, 0),
    (25.0, S[0] + 0.004, 47.9226, 15.32, 0),
    (26.4, *mid(S, L['roundabout']), 16.0, 0),
    (29.4, *mid(S, L['roundabout']), 16.1, 0),
    (30.9, mid(S, L['square'])[0], mid(S, L['square'])[1] - 0.003, 15.45, 0),
    (34.0, mid(S, L['square'])[0], mid(S, L['square'])[1] - 0.003, 15.52, 0),
    (35.5, mid(S, L['embassy'])[0], mid(S, L['embassy'])[1] - 0.0018, 15.6, 0),
    (38.6, mid(S, L['embassy'])[0], mid(S, L['embassy'])[1] - 0.0018, 15.68, 0),
    (41.0, 106.9262, 47.9234, 15.3, 0),
    (47.0, 106.9262, 47.9234, 15.22, 0),
]
if LANDSCAPE:
    KEYS = KEYS_LAND

# The film opens on Ulaanbaatar; the times keep the original timeline, so the film runs START to DURATION.
START = KEYS[0][0]
DURATION = KEYS[-1][0]


def at(t):
    """Camera at time t: (mx, my) in mercator units, zoom, bearing."""
    for (t0, lo0, la0, z0, b0), (t1, lo1, la1, z1, b1) in zip(KEYS, KEYS[1:]):
        if t0 <= t <= t1:
            break
    k = ease_io((t - t0) / (t1 - t0))
    z = z0 + (z1 - z0) * k
    p0, p1 = merc(lo0, la0), merc(lo1, la1)
    w0, w1, w = 2 ** -z0, 2 ** -z1, 2 ** -z
    s = (w0 - w) / (w0 - w1) if abs(z1 - z0) > 0.3 else k
    return (p0[0] + (p1[0] - p0[0]) * s, p0[1] + (p1[1] - p0[1]) * s), z + math.log2(K), b0 + (b1 - b0) * k


def to_screen(cam, lon, lat):
    (cx, cy), z, _ = cam
    x, y = merc(lon, lat)
    sc = 256 * 2 ** z
    return W / 2 + (x - cx) * sc, H / 2 + (y - cy) * sc
