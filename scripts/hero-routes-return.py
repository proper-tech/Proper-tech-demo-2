"""The hero film's routes draw back into the site, in one unbroken shot.

Over the map, the hero film showed the three routes and then crossfaded to a frame of the roads alone, which was
framed a little differently, so the picture visibly jumped. This replaces that crossfade (frames 644-659 of
hero-film-8.mp4, 21.47-21.97 s) with 60 frames made from the film's own pixels: from frame 643 (every route
drawn) the route labels fade, the cyan routes draw back along themselves into the site, and the camera eases onto
frame 660's framing, where the film was already at rest, so the shot runs on into the zoom onto the site.

How each frame is made:
  - Frame 660 is lined up with frame 643 by SIFT features and a similarity transform (scale ~1.036, no rotation).
  - The routes are found in frame 643 as pixels much more cyan than in the lined-up frame 660, and each route
    pixel gets its distance from the site along the routes (a geodesic distance), so a front can run back along them.
  - Each frame blends 643 (the routes, as far as they are still drawn; the labels while they fade) over 660 (the
    ground), in 643's pixels, then moves the result by a zoom-to-point camera from 643's framing to 660's.
  - The portrait cut is the same frames cropped to 720 x 1080, its window moving from where the portrait film
    has it at frame 643 (x 764) to frame 660 (x 668).

Run (Python 3 with OpenCV, NumPy, SciPy and scikit-image; ffmpeg):

    mkdir -p /tmp/hx && cd /tmp/hx
    ffmpeg -i hero-film-8.mp4 -vf "select='between(t,21.4,22.01)'" -fps_mode passthrough \
           -enc_time_base 1/30 -frame_pts 1 L%04d.png            # gives L0643.png ... L0660.png
    python3 scripts/hero-routes-return.py /tmp/hx /tmp/hx/out     # writes out/G0001.png ... G0060.png
    # then splice: hero-film-8 up to 21.45 s, the 60 frames at 30 fps, hero-film-8 from 21.99 s (ffmpeg concat
    # filter, -fps_mode vfr), two-pass x264 at 4.2 Mb/s (portrait: 1.85 Mb/s, frames cropped as above)

The label rectangles and stems below are frame 643's, in its pixels; a new cut needs them found again.
"""
import os
import sys

import cv2
import numpy as np
from scipy import ndimage
from skimage.graph import MCP_Geometric

SRC, OUT = sys.argv[1], sys.argv[2]
N = 60  # frames of the new shot, at 30 fps
A = cv2.imread(f'{SRC}/L0643.png').astype(np.float32)
B = cv2.imread(f'{SRC}/L0660.png').astype(np.float32)
H, W = A.shape[:2]


def register(a, b):
    """The similarity transform taking a's pixels to b's."""
    sift = cv2.SIFT_create(8000)
    ka, da = sift.detectAndCompute(cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_BGR2GRAY), None)
    kb, db = sift.detectAndCompute(cv2.cvtColor(b.astype(np.uint8), cv2.COLOR_BGR2GRAY), None)
    good = [m for m, n in cv2.BFMatcher().knnMatch(da, db, k=2) if m.distance < 0.75 * n.distance]
    pa = np.float32([ka[m.queryIdx].pt for m in good])
    pb = np.float32([kb[m.trainIdx].pt for m in good])
    return cv2.estimateAffinePartial2D(pa, pb, ransacReprojThreshold=3, maxIters=5000)[0]


M = register(A, B)
BA = cv2.warpAffine(B, cv2.invertAffineTransform(M), (W, H))

# the route labels (box and stem) and the site's label, which in frame 660 reads differently and sits elsewhere
RECTS = {'round': (140, 394, 780, 458), 'emb': (910, 314, 1430, 380), 'sq': (644, 920, 1196, 984)}
STEMS = {'round': ((464, 314), (464, 394)), 'emb': ((1166, 380), (1166, 572)), 'sq': ((920, 822), (920, 920))}
SITE_RECT, SITE_STEM = (480, 68, 1015, 184), ((748, 176), (748, 282))  # covers both frames' site labels
SITE = (282, 748)  # row, column: where the routes meet, under the site label
L = np.zeros((H, W), np.uint8)
S = np.zeros((H, W), np.uint8)
for k, (x0, y0, x1, y1) in RECTS.items():
    cv2.rectangle(L, (x0 - 16, y0 - 16), (x1 + 16, y1 + 16), 255, -1)
    cv2.line(L, *STEMS[k], 255, 10)
cv2.rectangle(S, (SITE_RECT[0] - 8, SITE_RECT[1] - 8), (SITE_RECT[2] + 8, SITE_RECT[3] + 8), 255, -1)
cv2.line(S, *SITE_STEM, 255, 10)

# the routes: much more cyan in 643 than in the lined-up 660, outside the labels, joined to the site
cyan = lambda x: (x[..., 1] + x[..., 0]) / 2 - x[..., 2]
lum = lambda x: x.mean(2)
mask = (cyan(A) - np.maximum(cyan(BA), 0) > 35) | ((lum(A) > 200) & (lum(A) - lum(BA) > 60))
mask = cv2.morphologyEx(mask.astype(np.uint8) * 255, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
core = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
core[(L > 0) | (S > 0)] = 0
_, lab = cv2.connectedComponents(core)
ys, xs = np.nonzero(core)
i = np.argmin((ys - SITE[0]) ** 2 + (xs - SITE[1]) ** 2)
seed = (ys[i], xs[i])
core = np.where(lab == lab[seed], 255, 0).astype(np.uint8)
dist, _ = MCP_Geometric(np.where(core > 0, 1.0, np.inf)).find_costs([seed])
dist[~np.isfinite(dist)] = 0
_, (iy, ix) = ndimage.distance_transform_edt(core == 0, return_indices=True)
distf = dist[iy, ix].astype(np.float32)  # each glow pixel takes its route's distance
DMAX = float(dist.max())
R = cv2.GaussianBlur(cv2.dilate(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))).astype(np.float32) / 255, (0, 0), 7)
Lf = cv2.GaussianBlur(L.astype(np.float32) / 255, (0, 0), 3)
Sf = cv2.GaussianBlur(S.astype(np.float32) / 255, (0, 0), 3)


def sm(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


s = float(np.hypot(M[0, 0], M[1, 0]))
c = M[:, 2] / (1 - s)  # the point the move zooms about
gy, gx = np.mgrid[0:H, 0:W].astype(np.float32)


def frame(k):
    e = sm(k, 0, 1)
    se = s ** e
    ax = (c[0] + (gx - c[0]) / se).astype(np.float32)
    ay = (c[1] + (gy - c[1]) / se).astype(np.float32)
    bx = (M[0, 0] * ax + M[0, 1] * ay + M[0, 2]).astype(np.float32)
    by = (M[1, 0] * ax + M[1, 1] * ay + M[1, 2]).astype(np.float32)
    rA = cv2.remap(A, ax, ay, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    rB = cv2.remap(B, bx, by, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    # how far inside each frame a pixel lies, eased over 80 px so their edges (and vignettes) blend; at its own
    # end of the move each frame is the whole picture, edges included
    inA = np.clip(np.minimum(np.minimum(ax, W - 1 - ax), np.minimum(ay, H - 1 - ay)) / 80, 0, 1)
    inB = np.clip(np.minimum(np.minimum(bx, W - 1 - bx), np.minimum(by, H - 1 - by)) / 80, 0, 1)
    inA = inA + (1 - inA) * (1 - sm(e, 0.0, 0.5))
    inB = inB + (1 - inB) * sm(e, 0.5, 1.0)
    bg = sm(k, 0.0, 0.3)  # 643's ground gives way to 660's
    front = DMAX * (1 - sm(k, 0.12, 0.88)) + 1  # route pixels nearer the site than this still show
    route = R * np.clip((front - distf) / 45, 0, 1)
    labels = Lf * (1 - sm(k, 0.0, 0.28))
    site = Sf * (1 - sm(k, 0.80, 0.96))
    wA = (1 - bg) + bg * np.maximum(np.maximum(route, labels), site)
    wA = cv2.remap(wA.astype(np.float32), ax, ay, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    wA = wA * inA  # outside 643, only 660
    wA = wA * inB + (1 - inB)  # outside 660, only 643
    return np.clip(rA * wA[..., None] + rB * (1 - wA[..., None]), 0, 255).astype(np.uint8)


os.makedirs(OUT, exist_ok=True)
for i in range(1, N + 1):
    cv2.imwrite(f'{OUT}/G{i:04d}.png', frame(i / (N + 1)))
