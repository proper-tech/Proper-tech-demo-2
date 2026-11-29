"""Frost the glass of block D's published 360° views (floors 1-3), so that nothing outside shows (the owner's request,
2026-11-29).

The drone's photograph was laid behind block D's glass by podium_outside.py (commit d82a946 has those pictures). The
glass is found in one of two ways:
- from the rendered outside-glass masks, interior/hd/D<floor>/mask/<stop>.png (render_d_masks.bat), which follow
  the frames, the plants and everything else in front of the glass exactly. This is the way to use.
- without them, by comparing each view with the picture from before the view was laid in (commit 03d2e0d^, as JPEG):
  the view is that picture with the photograph blended over its glass at 0.9 (outside_glass.KEEP), so a pixel of
  glass fits that blend closely and any other pixel does not. Where the photograph happens to look like the old
  picture this cannot tell them apart, so the edges along frames and plants come out rough.
Either way it starts from the pictures with the view (d82a946), so it can be run again. Needs numpy, Pillow and
OpenCV (cv2). Run from the repository root: python3 -I interior/tools/frost_blockd.py [floors] [stops]
"""
import io, math, os, subprocess, sys
import cv2
import numpy as np
from PIL import Image

BEFORE = '03d2e0d^'  # the pictures before the drone's view was laid in
VIEW = 'd82a946'  # the published pictures with the drone's view
SPHERE = 'public/views/4k/B-04.jpg'
TURN = 0.25 - (8.89 + 2.52) / 360  # outside_glass: plate north and block D's turn
FROST = np.array([238, 240, 243], np.float32)  # as outside_glass.FROST


def rgb(im):
    return np.asarray(im.convert('RGB')).astype(np.float32)


def line_kernel(length, degrees):
    """A mean along a line of the given length through the centre, at the given angle to the horizontal."""
    k = np.zeros((length, length), np.float32)
    c, t = length // 2, math.radians(degrees)
    for s in np.linspace(-c, c, 4 * length):
        k[int(round(c - s * math.sin(t))), int(round(c + s * math.cos(t)))] = 1
    return k / k.sum()


# Verticals stay vertical in a panorama, so an upright frame is checked along a vertical line only; transoms curve, so
# they are checked along lines up to 40 degrees either way.
UPRIGHT = line_kernel(161, 90)
ALONG = [line_kernel(121, a) for a in (0, 6, -6, 12, -12, 20, -20, 30, -30, 40, -40)]


def straighten(b, sure, reach=10):
    """Frames are straight bars, so the edge of the glass along them is made straight: within reach of the edge, a
    pixel is frame if most of a line through it is solid (not glass), upright or along a transom, and glass otherwise.
    The photograph's dark bits beside a frame, which the fit could not tell from it, become glass; glass the fit is
    sure of stays glass unless it is well inside a bar."""
    # only tall glazing (the shop front, the office windows): a strip window high in a car park wall is all wall
    # along an upright line, and its edges were clean to begin with
    n, lab, st, _ = cv2.connectedComponentsWithStats(b, 8)
    tall = np.zeros(n, bool)
    tall[1:] = st[1:, cv2.CC_STAT_HEIGHT] >= 150
    box = np.ones((2 * reach + 1, 2 * reach + 1), np.uint8)
    edge = (cv2.dilate(b, box) > 0) & ~(cv2.erode(b, box) > 0) & (cv2.dilate(tall[lab].astype(np.uint8), box) > 0)
    ys, xs = np.nonzero(edge)
    if not len(ys):
        return b
    y0, y1 = max(ys.min() - 90, 0), min(ys.max() + 91, b.shape[0])
    x0, x1 = max(xs.min() - 90, 0), min(xs.max() + 91, b.shape[1])
    solid = 1 - b[y0:y1, x0:x1].astype(np.float32)
    upright = cv2.filter2D(solid, -1, UPRIGHT, borderType=cv2.BORDER_REPLICATE)
    along = np.zeros_like(solid)
    for k in ALONG:
        along = np.maximum(along, cv2.filter2D(solid, -1, k, borderType=cv2.BORDER_REPLICATE))
    # along a slanted line a narrow pane between two bars (a door handle and its frame) is half solid too, so the
    # slanted lines need more
    frame = (upright >= 0.5) | (along >= 0.75)
    pane = ~frame | (sure[y0:y1, x0:x1] & (upright < 0.75) & (along < 0.9))
    out = b.copy()
    z = edge[y0:y1, x0:x1]
    out[y0:y1, x0:x1][z] = pane[z]
    return out


def enclosed(b, region, ring_share):
    """Yields (slice, mask) for each component of region whose border is at least ring_share glass."""
    n, lab, st, _ = cv2.connectedComponentsWithStats(region.astype(np.uint8), 8)
    for i in range(1, n):
        x, y, w, h, _a = st[i]
        sub = lab[y:y + h, x:x + w] == i
        pad = np.pad(sub, 2).astype(np.uint8)
        ring = cv2.dilate(pad, np.ones((5, 5), np.uint8)) - pad
        if (ring & np.pad(b[y:y + h, x:x + w], 2)).sum() >= ring_share * ring.sum():
            yield (slice(y, y + h), slice(x, x + w)), sub


def glass(old, new, sphere):
    """Where new is old with the sphere blended in at 0.9: a 0/1 mask."""
    d, e = new - old, sphere - old
    ee = (e * e).sum(-1)
    k = (d * e).sum(-1) / np.maximum(ee, 1)
    fit = np.abs(d - 0.9 * e).mean(-1)
    g = cv2.medianBlur(((k > 0.6) & (k < 1.15) & (fit < 14) & (ee >= 300)).astype(np.uint8) * 255, 5)
    b = (g > 127).astype(np.uint8)
    b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    b = cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(b, 8)
    keep = np.zeros(n, bool)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] >= 1500
    b = keep[lab].astype(np.uint8)
    # Where the photograph happened to match the old picture the fit cannot tell glass from what is behind it, and
    # leaves holes in a pane. Those holes are glass too, unless they are dark (a handle, a frame) or plainly unlike the
    # photograph (a sign on the glass); dark frames count as a border, so a hole beside a mullion is still a hole.
    lum = new.mean(-1)
    light = ((1 - b) & (lum > 90)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(light, 4)
    edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    fill = (~np.isin(lab, edge) & (light > 0) & (ee < 3000)).astype(np.uint8)
    # a hole in a pane is mostly bordered by glass; a patch of wall or floor that frames happen to close off is not
    n, lab, st, _ = cv2.connectedComponentsWithStats(fill, 8)
    for i in range(1, n):
        x, y, w, h, _a = st[i]
        sub = (lab[y:y + h, x:x + w] == i).astype(np.uint8)
        pad = np.pad(sub, 2)
        ring = cv2.dilate(pad, np.ones((5, 5), np.uint8)) - pad
        if (ring & np.pad(b[y:y + h, x:x + w], 2)).sum() < 0.5 * ring.sum():
            fill[y:y + h, x:x + w][sub > 0] = 0
    b = cv2.morphologyEx(b | fill, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    # Specks of the photograph left in a pane (too dark to pass as glass above), and the pixel or two between a pane and
    # its frame: small holes surrounded by glass are glass, and the glass reaches up to anything dark.
    n, lab, st, _ = cv2.connectedComponentsWithStats((1 - b).astype(np.uint8), 4)
    small = np.zeros(n, bool)
    small[1:] = st[1:, cv2.CC_STAT_AREA] < 400
    for at, sub in enclosed(b, small[lab], 0.9):
        b[at][sub] = 1
    not_dark = (lum > 70).astype(np.uint8)
    for _ in range(3):
        b = b | (cv2.dilate(b, np.ones((3, 3), np.uint8)) & not_dark)
    sure = (k > 0.75) & (k < 1.05) & (fit < 8) & (ee > 1000)
    b = straighten(b, sure)
    # patches of the photograph still left in a pane: what it changed, closed in by glass
    changed = np.abs(d).mean(-1) > 10
    n, lab, st, _ = cv2.connectedComponentsWithStats((1 - b).astype(np.uint8), 4)
    small = np.zeros(n, bool)
    small[1:] = st[1:, cv2.CC_STAT_AREA] < 3000
    for at, sub in enclosed(b, small[lab], 0.9):
        if changed[at][sub].mean() > 0.5:
            b[at][sub] = 1
    return b


def frost(new, b):
    # a pixel wider than the glass and softened as podium_outside.py laid the photograph in (a blur of 1.2), so none
    # of the photograph's blended edge is left
    m = cv2.GaussianBlur(cv2.dilate(b.astype(np.float32), np.ones((3, 3), np.uint8)), (0, 0), 1.2)[..., None]
    pane = 0.06 * cv2.GaussianBlur(new, (0, 0), 150) + 0.94 * FROST
    pane = pane + np.random.default_rng(0).normal(0, 1.2, m.shape).astype(np.float32)
    return Image.fromarray((new * (1 - m) + pane * m).clip(0, 255).astype(np.uint8))


sphere0 = rgb(Image.open(SPHERE))
FLOORS = [int(a) for a in sys.argv[1:] if a.isdigit()] or (1, 2, 3)
STOPS = [a for a in sys.argv[1:] if not a.isdigit()]  # only these stops, if any are named
for floor in FLOORS:
    folder = f'public/tour-d/{floor}'
    for f in sorted(os.listdir(folder)):
        if not f.endswith('.webp') or f.endswith('-lo.webp') or f == 'top.webp':
            continue
        stop = f[:-5]
        if STOPS and stop not in STOPS:
            continue
        view = subprocess.run(['git', 'show', f'{VIEW}:{folder}/{f}'], capture_output=True)
        if view.returncode:
            print('no picture with the view for', folder, stop, file=sys.stderr)
            continue
        new = rgb(Image.open(io.BytesIO(view.stdout)))
        h, w = new.shape[:2]
        mask = f'interior/hd/D{floor}/mask/{stop}.png'
        if os.path.exists(mask):
            # the render's own mask: white is the outside glass, antialiased at its edges
            b = np.asarray(Image.open(mask).convert('L').resize((w, h), Image.LANCZOS)).astype(np.float32) / 255
            how = 'mask'
        else:
            before = subprocess.run(['git', 'show', f'{BEFORE}:{folder}/{stop}.jpg'], capture_output=True)
            if before.returncode:
                print('no earlier picture for', folder, stop, file=sys.stderr)
                continue
            old = rgb(Image.open(io.BytesIO(before.stdout)))
            sphere = cv2.resize(sphere0, (w, h), interpolation=cv2.INTER_LANCZOS4)
            sphere = np.roll(sphere, -int(round(TURN * w)), axis=1)
            b = glass(old, new, sphere).astype(np.float32)
            how = 'fit'
        im = frost(new, b)
        im.save(f'{folder}/{stop}.webp', 'WEBP', quality=84, method=6)
        im.resize((1280, 640), Image.LANCZOS).save(f'{folder}/{stop}-lo.webp', 'WEBP', quality=80, method=6)
        print(folder, stop, f'{b.mean():.1%} glass ({how})')
