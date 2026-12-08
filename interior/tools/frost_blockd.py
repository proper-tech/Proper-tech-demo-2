"""Frost the glass of block D's published 360° views (floors 1-3), so that nothing outside shows (the owner's request,
2026-11-29).

The drone's photograph was laid behind block D's glass by podium_outside.py (commit d82a946 has those pictures). The
glass is found in one of two ways:
- from the rendered outside-glass masks, interior/hd/D<floor>/mask/<stop>.png (render_d_masks.bat). The render's
  frames sit a few pixels off the repainted picture's, so panes() cuts the picture from before the view went in
  (commit 03d2e0d^, as JPEG), where the frames are crisp, along its own edges and frames, and takes as glass the pieces
  the render mostly calls glass. Around the windows that picture is frosted; elsewhere the published one is kept.
  This is the way to use.
- without them, by comparing each view with the picture from before the view was laid in: the view is that picture
  with the photograph blended over its glass at 0.9 (outside_glass.KEEP), so a pixel of glass fits that blend closely
  and any other pixel does not. Where the photograph happens to look like the old picture this cannot tell them
  apart, so the edges along frames and plants come out rough.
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


# Windows of the render that the repainted picture shows in other places, behind other things (the car lifts in the
# workshop): boxes (x0, y0, x1, y1) of the 4096 x 2048 picture where the mask is not used, and the picture is put back
# as it was before the photograph went in.
# Patches laid over a view after it is frosted, at (x, y) of the 4096 x 2048 picture: the two small windows behind the
# car lift in the lifts view, frosted by Magnific's retouch (classic, precise, 10 credits; 2026-11-30) and tidied by
# hand, since neither the render's mask nor the fit can find them behind the lift.
PATCHES = {
    (1, 'lifts'): [('interior/patches/d1_lifts.png', (128, 750))],
    # The waiting room emptied with Magnific (2026-12-07, the owner's request): the sofa, the round table and the
    # armchair taken out (a top-down view, its floor smoothed after), the steps by the lockers ending behind the open
    # door instead of across it, and then the locker room's two wooden benches taken out too. The workshop's view
    # through the door into it is emptied to match. Made in perspective views laid back into the panorama; RGBA,
    # opaque only where it changed.
    (1, 'waiting'): [('interior/patches/d1_waiting_room.png', (0, 1202))],
    (1, 'workshop'): [('interior/patches/d1_workshop_door.png', (2093, 1148))],
}

HIDDEN = {
    (1, 'workshop'): [(680, 960, 880, 1060)],
    (1, 'lifts'): [(480, 920, 800, 1070)],
    (1, 'pit'): [(700, 960, 890, 1060)],
}


def share(label, n, b):
    """For each labelled piece, how much of it the render calls glass."""
    size = np.bincount(label.ravel(), minlength=n)
    return np.bincount(label.ravel(), weights=b.ravel(), minlength=n) / np.maximum(size, 1)


def panes(old, b, reach=15):
    """The glass as the picture has it. The render's mask is a few pixels off the repainted picture's frames, so the
    picture is cut along its own edges and frames (straight dark lines near the render's frames) into pieces, and a
    piece is glass where the render mostly calls it glass. Within 7 pixels of a frame, slivers the render left are
    glass too; so is anything enclosed between glass and frames that the render calls glass (the city seen through
    it), and each pane is filled out to its convex shape strip by strip, since frames are straight."""
    hard = (b > 0.5).astype(np.uint8)
    region = cv2.dilate(hard, np.ones((2 * reach + 1, 2 * reach + 1), np.uint8))
    grey = cv2.cvtColor(old.clip(0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    dark = (grey < 100).astype(np.uint8)
    frame = np.zeros_like(dark)
    for degrees in range(0, 180, 10):
        frame |= cv2.morphologyEx(dark, cv2.MORPH_OPEN, (line_kernel(25, degrees) > 0).astype(np.uint8))
    frame &= cv2.dilate(1 - hard, np.ones((13, 13), np.uint8))
    edges = (cv2.Canny(cv2.GaussianBlur(grey, (3, 3), 0), 30, 80) > 0).astype(np.uint8)
    rim = cv2.morphologyEx(hard, cv2.MORPH_GRADIENT, np.ones((2, 2), np.uint8))
    cut = frame | edges | rim
    n, label = cv2.connectedComponents(((region > 0) & (cut == 0)).astype(np.uint8), connectivity=4)
    vote = share(label, n, b) > 0.5
    vote[0] = False
    g = vote[label].astype(np.uint8)
    # the cuts inside the glass (edges of what is seen through it) are glass, unless they are frame
    inside = cv2.erode(g | cut, np.ones((3, 3), np.uint8)) & cv2.dilate(g, np.ones((3, 3), np.uint8))
    g |= cut & (1 - frame) & inside
    # thin slivers between the glass and a frame
    other = (1 - g) & region
    thin = other & (1 - cv2.morphologyEx(other, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))) & (1 - frame)
    g |= thin & cv2.dilate(g, np.ones((7, 7), np.uint8))
    # enclosed between glass and frames, and glass to the render: the city seen through the glass
    rest = ((1 - g) & (1 - frame)).astype(np.uint8)
    rest[region == 0] = 1
    n, label = cv2.connectedComponents(rest, connectivity=4)
    outside = np.zeros(n, bool)
    outside[np.unique(label[region == 0])] = True
    seen = ~outside & (share(label, n, b) > 0.3)
    seen[0] = False
    g[seen[label] & (rest > 0)] = 1
    return hulls(g, b)


def hulls(g, b, size=48):
    """Each pane filled out to its convex shape, in strips of 48 pixels (a panorama curves its transoms), where the
    render calls it glass: the city seen through the glass along a frame leaves dents in a pane."""
    out = g.copy()
    n, label, stats, _ = cv2.connectedComponentsWithStats(g, connectivity=8)
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < 200:
            continue
        pane = (label[y:y + h, x:x + w] == i).astype(np.uint8)
        fill = np.zeros_like(pane)
        for across in (False, True):
            for s0 in range(0, h if across else w, size):
                part = pane[s0:s0 + size, :] if across else pane[:, s0:s0 + size]
                points = cv2.findNonZero(part)
                if points is None or len(points) < 3:
                    continue
                canvas = np.zeros_like(part)
                cv2.fillConvexPoly(canvas, cv2.convexHull(points), 1)
                if across:
                    fill[s0:s0 + size, :] |= canvas
                else:
                    fill[:, s0:s0 + size] |= canvas
        out[y:y + h, x:x + w] |= fill & (b[y:y + h, x:x + w] > 0.5)
    return out


def frost(new, b, crisp=False):
    # on the picture with the photograph, a pixel wider than the glass and softened as podium_outside.py laid the
    # photograph in (a blur of 1.2), so none of its blended edge is left; on the picture from before it, as cut
    if crisp:
        m = cv2.GaussianBlur(b.astype(np.float32), (0, 0), 0.6)[..., None]
    else:
        m = cv2.GaussianBlur(cv2.dilate(b.astype(np.float32), np.ones((3, 3), np.uint8)), (0, 0), 1.2)[..., None]
    pane = 0.06 * cv2.GaussianBlur(new, (0, 0), 150) + 0.94 * FROST
    pane = pane + np.random.default_rng(0).normal(0, 1.2, m.shape).astype(np.float32)
    return Image.fromarray((new * (1 - m) + pane * m).clip(0, 255).astype(np.uint8))


def signs(im, old, b):
    """The yellow floor numbers painted across a window's lower edge (the 3 on floor 3's ramp), put back as they were
    before the photograph went in: the frost, and Magnific's tiles, cut off the part over the glass. Only large yellow
    shapes that reach past the glass count, so nothing yellow seen through the glass comes back."""
    hsv = cv2.cvtColor(old.clip(0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV)
    yellow = ((hsv[..., 0] > 15) & (hsv[..., 0] < 35) & (hsv[..., 1] > 100) & (hsv[..., 2] > 100)).astype(np.uint8)
    n, label, stats, _ = cv2.connectedComponentsWithStats(yellow, connectivity=8)
    near = cv2.dilate((b > 0.3).astype(np.uint8), np.ones((9, 9), np.uint8))
    keep = np.zeros_like(yellow)
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < 1500:
            continue
        shape = label[y:y + h, x:x + w] == i
        over = near[y:y + h, x:x + w][shape]
        if over.any() and (1 - over).mean() > 0.3:
            keep[y:y + h, x:x + w] |= shape.astype(np.uint8)
    if not keep.any():
        return im, 0
    # a pixel wider, for the sign's own darker rim, and softened a little
    k = cv2.GaussianBlur(cv2.dilate(keep, np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 0.8)[..., None]
    out = rgb(im) * (1 - k) + old * k
    return Image.fromarray(out.clip(0, 255).astype(np.uint8)), int(keep.sum())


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
        before = subprocess.run(['git', 'show', f'{BEFORE}:{folder}/{stop}.jpg'], capture_output=True)
        old = rgb(Image.open(io.BytesIO(before.stdout))) if before.returncode == 0 else None
        if os.path.exists(mask):
            # the render's own mask: white is the outside glass, antialiased at its edges
            b = np.asarray(Image.open(mask).convert('L').resize((w, h), Image.LANCZOS)).astype(np.float32) / 255
            how = 'mask'
            rendered = (b > 0.5).astype(np.uint8)  # the hidden windows too, where the photograph went over the lifts
            for x0, y0, x1, y1 in HIDDEN.get((floor, stop), []):
                b[y0:y1, x0:x1] = 0
            if old is not None and old.shape == new.shape:
                # the picture from before the view went in has the frames crisp: frost it along its own glass. Only
                # around the windows, since the published pictures were mended elsewhere since (the ramps' zenith).
                near = cv2.dilate(rendered, np.ones((41, 41), np.uint8)).astype(np.float32)
                near = cv2.GaussianBlur(near, (0, 0), 3)[..., None]
                new, b, how = new * (1 - near) + old * near, panes(old, b), 'picture'
        else:
            if old is None:
                print('no earlier picture for', folder, stop, file=sys.stderr)
                continue
            sphere = cv2.resize(sphere0, (w, h), interpolation=cv2.INTER_LANCZOS4)
            sphere = np.roll(sphere, -int(round(TURN * w)), axis=1)
            b = glass(old, new, sphere).astype(np.float32)
            how = 'fit'
        im = frost(new, b, crisp=how == 'picture')
        for patch, at in PATCHES.get((floor, stop), []):
            patch = Image.open(patch)
            im.paste(patch.convert('RGB'), at, patch.getchannel('A') if patch.mode == 'RGBA' else None)
        if old is not None and old.shape == new.shape:
            im, kept = signs(im, old, b)
            if kept:
                print(folder, stop, f'{kept} pixels of painted sign put back')
        im.save(f'{folder}/{stop}.webp', 'WEBP', quality=84, method=6)
        im.resize((1280, 640), Image.LANCZOS).save(f'{folder}/{stop}-lo.webp', 'WEBP', quality=80, method=6)
        print(folder, stop, f'{b.mean():.1%} glass ({how})')
