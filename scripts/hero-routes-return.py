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

The site's label (cut 11). Both frames carry the SEBOTSE label, the same size but about 90 px apart, and blending
the two grounds showed both of them at once for most of the shot. Now each frame's label is taken out of its
ground (filled from the other frame where that has no label, inpainted where both do) and the shot draws one
label of its own: frame A's, cut out with its stem, carried by the camera at first and then eased onto frame B's
place, where for the last few frames it gives way to B's own label. The two boxes are found by colour.

To make the shot from any two frames (cut 11 uses cut 10's frames 596 and 657, at 21.48 s and 23.48 s):

    python3 scripts/hero-routes-return.py A.png B.png OUT [N]
"""
import os
import sys

import cv2
import numpy as np
from scipy import ndimage
from skimage.graph import MCP_Geometric

if len(sys.argv) >= 4:
    A_PATH, B_PATH, OUT = sys.argv[1:4]
    N = int(sys.argv[4]) if len(sys.argv) > 4 else 60
else:
    SRC, OUT = sys.argv[1], sys.argv[2]
    A_PATH, B_PATH, N = f'{SRC}/L0643.png', f'{SRC}/L0660.png', 60  # N: frames of the new shot, at 30 fps
A = cv2.imread(A_PATH).astype(np.float32)
B = cv2.imread(B_PATH).astype(np.float32)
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


def site_label(img):
    """The site label's box (x, y, w, h) and a soft mask of it and its stem: the largest teal patch near the top."""
    hsv = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 80) & (hsv[..., 0] <= 98) & (hsv[..., 1] > 90) & (hsv[..., 2] > 110)).astype(np.uint8)
    m[300:] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    x, y, w, h = st[1 + int(np.argmax(st[1:, 4]))][:4]
    mask = np.zeros(img.shape[:2], np.uint8)
    cv2.rectangle(mask, (int(x) - 6, int(y) - 6), (int(x + w) + 6, int(y + h) + 6), 255, -1)
    cx = int(x + w / 2)
    cv2.line(mask, (cx, int(y + h)), (cx, int(y + h) + 110), 255, 9)  # the stem down to the site
    return np.float32([x, y, w, h]), cv2.GaussianBlur(mask.astype(np.float32) / 255, (0, 0), 1.5)


boxA, mA = site_label(A)
boxB, mB = site_label(B)
AB = cv2.warpAffine(A, M, (W, H))  # A lined up in B's pixels
mA_in_B = cv2.warpAffine(mA, M, (W, H))
mB_in_A = cv2.warpAffine(mB, cv2.invertAffineTransform(M), (W, H))


def unlabelled(img, m_own, other, m_other):
    """img without its site label: the other frame's ground where that has none, inpainted where it has."""
    fill = other.copy()
    both = ((m_own > 0.05) & (m_other > 0.05)).astype(np.uint8) * 255
    if both.any():
        fill = cv2.inpaint(other.astype(np.uint8), cv2.dilate(both, np.ones((9, 9), np.uint8)), 9,
                           cv2.INPAINT_TELEA).astype(np.float32)
    return img * (1 - m_own[..., None]) + fill * m_own[..., None]


A_clean = unlabelled(A, mA, BA, mB_in_A)
B_clean = unlabelled(B, mB, AB, mA_in_B)
SPRITE = A * mA[..., None]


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
    back = sm(k, 0.92, 1.0)  # B's own label returns as the drawn one reaches it
    rA = cv2.remap(A_clean, ax, ay, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    rB = cv2.remap(B_clean * (1 - back) + B * back, bx, by, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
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
    wA = (1 - bg) + bg * np.maximum(route, labels)
    wA = cv2.remap(wA.astype(np.float32), ax, ay, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    wA = wA * inA  # outside 643, only 660
    wA = wA * inB + (1 - inB)  # outside 660, only 643
    img = rA * wA[..., None] + rB * (1 - wA[..., None])
    # the one site label: where the camera carries A's, eased onto B's place (same size, so a move and a scale)
    w = sm(k, 0.3, 0.92)
    p0 = c + (boxA[:2] - c) * se  # A's box corner on screen, and its scale
    pos = (1 - w) * p0 + w * boxB[:2]
    sc = (1 - w) * se + w * 1.0
    T = np.float32([[sc, 0, pos[0] - sc * boxA[0]], [0, sc, pos[1] - sc * boxA[1]]])
    spr = cv2.warpAffine(SPRITE, T, (W, H), flags=cv2.INTER_CUBIC)
    alpha = cv2.warpAffine(mA, T, (W, H), flags=cv2.INTER_LINEAR)[..., None] * (1 - back)
    img = img * (1 - alpha) + spr * (1 - back)  # the sprite is A's pixels already weighted by its mask
    return np.clip(img, 0, 255).astype(np.uint8)


os.makedirs(OUT, exist_ok=True)
for i in range(1, N + 1):
    cv2.imwrite(f'{OUT}/G{i:04d}.png', frame(i / (N + 1)))
