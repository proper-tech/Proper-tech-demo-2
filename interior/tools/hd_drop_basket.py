"""Mend the kitchen baskets in the photographic tours: the basket stuck in the fridge unit in plan F (and A, its
mirror), and the cutting board that runs through the basket in plans D and E (and C and B, their mirrors).

upgrade_dress.py put a basket on the worktop corner next to the tall fridge unit, and in F it went half into the
unit's side. The repainted photos (interior/hd/F/kitchen*.jpg) kept it, so the HD tour showed a basket cut by the
fridge in every colour scheme. Re-rendering and repainting the room is the thorough fix; until then this paints
the basket out of the photos:
- the basket is found by its colour in the warm-neutral photo, round the same spot in all of them;
- the worktop and the tiled wall behind are filled with their own grain, copied from beside the hole, and the tall
  unit's side with its own colour; the light across each surface comes from the pixels round the hole, so the
  patch takes the photo's shading;
- a Poisson blend (OpenCV's seamless clone) hides the edge.

In D and E the basket stands in front of a cutting board leaning on the wall, and the board runs through it. Taking
the basket out there would mean drawing the hob, the board and the wall it hides (in D it sits half on the hob), so
the board goes instead: above the basket's rim all of it, below the rim only the wood showing between the wicker
strands (warm and smooth, where wicker is busy). The tiled wall comes back with its own grain, copied from beside
or above the board so the joints line up, under the light of the wall round it.

Run from the repository root, one of:
    python3 -I interior/tools/hd_drop_basket.py public      mend public/tour-hd/F and A in place
    python3 -I interior/tools/hd_drop_basket.py boards      take the boards out of public/tour-hd/D, C, E and B
    python3 -I interior/tools/hd_drop_basket.py files <neutral.jpg> [<scheme.jpg> ...]
                                                            mend repainted sources (interior/hd/F/kitchen*.jpg)
In place, each mended photo is written as hd_tours.mjs writes it (hi 4096, lo 1280 and thumb 384 px WebP at quality
82, named after the SHA-1 of the file, so cached copies never go stale), the tour's tables point at the new files and
the old ones are removed. A's photos are F's mended ones turned over left to right and half a turn round.
"""
import hashlib, io, json, os, re, sys
import numpy as np
import cv2
from PIL import Image

# The basket's neighbourhood, in the photo turned half a turn round (the basket sits on the picture's 360° join).
X0, Y0, SIZE = 750, 1100, 600


def _crop(a):
    return np.roll(a, a.shape[1] // 4, axis=1)[Y0:Y0 + SIZE, X0:X0 + SIZE]


def _put(a, c):
    q = a.shape[1] // 4
    r = np.roll(a, q, axis=1)
    r[Y0:Y0 + SIZE, X0:X0 + SIZE] = c
    return np.roll(r, -q, axis=1)


def basket_mask(neutral):
    """Where the basket is (uint8 0/1, crop coordinates), from the warm-neutral photo, where it stands out best."""
    c = _crop(neutral).astype(int)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    m = (((r + g + b) / 3 < 150) & (r > g) & (g >= b - 5)).astype(np.uint8)  # brown wicker
    box = np.zeros_like(m); box[105:315, 105:295] = 1
    m *= box
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    # The weave's gaps belong to the basket too: take the outline's convex hull.
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hull = np.zeros_like(m)
    cv2.drawContours(hull, [cv2.convexHull(max(cnts, key=cv2.contourArea))], -1, 1, -1)
    return cv2.dilate(hull, np.ones((9, 9), np.uint8))


def _mblur(img, valid, s):
    """Gaussian blur of img counting only the valid pixels."""
    v = valid.astype(np.float32)
    num = cv2.GaussianBlur(img * v[..., None], (0, 0), s)
    den = cv2.GaussianBlur(v, (0, 0), s)[..., None]
    return num / np.maximum(den, 1e-3)


def retouch(a, m):
    """The photo (RGB array, 4096 x 2048) with the basket in m painted out."""
    c = _crop(a).copy()
    H, W = m.shape
    yy, xx = np.mgrid[0:H, 0:W]
    t = m > 0
    junction = 186 - (xx - 180) * 0.03  # where the tiled wall meets the worktop
    # The tall unit's side: left of the wall's corner, and left of the line where the worktop meets it.
    side = (xx < 180) & (xx < 180 - (yy - 188) * (67 / 137)) & (yy < 330)
    f = c.astype(np.float32)
    hp = f - _mblur(f, ~t, 6)  # the surfaces' grain, without the light across them
    hp[t] = 0
    o = hp.copy()
    # Worktop: grain from the stone to the right, a band at a time, from right to left.
    for x0 in range(298, 100, -95):
        sel = t & (yy >= junction - 14) & (~side) & (xx > x0 - 95) & (xx <= x0)
        ys, xs = np.nonzero(sel)
        o[ys, xs] = o[ys, xs + 95]
    # Tiled wall: one tile (178 px) to the right, so the joints fall where they should.
    ys, xs = np.nonzero(t & (yy < junction - 14) & (~side))
    o[ys, xs] = hp[ys, xs + 178]
    # The strip where the wall meets the worktop: its shading across, averaged along the clean stretch beside the
    # hole, because a copy of any one stretch brings the small fitting at the wall's foot (or the hob) with it.
    ys, xs = np.nonzero(t & (yy >= junction - 14) & (yy < junction + 6) & (~side))
    rel = np.round(ys - junction[ys, xs]).astype(int)
    ref = np.arange(312, 390)
    prof = {d: hp[np.round(186 - (ref - 180) * 0.03 + d).astype(int), ref].mean(0) for d in range(-15, 8)}
    o[ys, xs] = np.array([prof[d] for d in rel])
    # The unit's side: from above it, a band at a time.
    for y0 in range(101, 331, 95):
        ys, xs = np.nonzero(t & side & (yy >= y0) & (yy < y0 + 95))
        o[ys, xs] = o[ys - 95, xs]
    # The light: carried in from round the hole, separately for the unit's side and for the stone.
    low = np.zeros_like(f)
    base = _mblur(f, ~t, 4).clip(0, 255).astype(np.uint8)
    for region in (side, ~side):
        unknown = (t | ~region).astype(np.uint8)
        fill = cv2.inpaint(base, unknown, 9, cv2.INPAINT_TELEA).astype(np.float32)
        low[region] = _mblur(fill, region, 8)[region]
    res = f.copy()
    res[t] = np.clip(low[t] + o[t], 0, 255)
    mm = cv2.dilate(m, np.ones((5, 5), np.uint8)) * 255
    ys, xs = np.nonzero(mm)
    centre = (int((xs.min() + xs.max()) / 2), int((ys.min() + ys.max()) / 2))
    return _put(a, cv2.seamlessClone(res.astype(np.uint8), c, mm, centre, cv2.NORMAL_CLONE))


def mirrored(a):
    """The picture as a mirrored plan shows it: turned over left to right, then half a turn round."""
    return np.roll(a[:, ::-1], a.shape[1] // 2, axis=1)


# --------------------------------------------------------------------------------------------- the HD tours
def _webp(a, w, h):
    im = Image.fromarray(a)
    if im.size != (w, h):
        im = im.resize((w, h), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, 'WEBP', quality=82, method=6)
    return buf.getvalue()


def _emit(plan, data):
    key = hashlib.sha1(data).hexdigest()[:16]
    open(os.path.join('public', 'tour-hd', plan, 'img', f'{key}.webp'), 'wb').write(data)
    return f'/tour-hd/{plan}/img/{key}.webp'


def _tables(html):
    p = re.search(r'window\.__PANOS__ = (\{.*?\}\});', html, re.S)
    b = re.search(r'window\.__BAKED__ = (\{.*?\});</script>', html, re.S)
    return p, json.loads(p.group(1)), b, json.loads(b.group(1))


def _entries(panos, baked):
    """The kitchen's pictures: the default one first, then one per colour scheme."""
    return [panos['D_kitchen']] + list(baked.get('D_kitchen', {}).values())


def mend_public():
    pics = {}
    for plan in ('F', 'A'):
        path = os.path.join('public', 'tour-hd', plan, 'index.html')
        html = open(path, encoding='utf-8').read()
        p, panos, b, baked = _tables(html)
        entries = _entries(panos, baked)
        if plan == 'F':
            load = lambda e: np.array(Image.open('public' + e['hi']).convert('RGB'))
            m = basket_mask(load(entries[0]))
            pics = [retouch(load(e), m) for e in entries]
            out = pics
        else:
            out = [mirrored(a) for a in pics]
        old = []
        for e, a in zip(entries, out):
            old += [e['hi'], e['lo'], e['thumb']]
            e['hi'] = _emit(plan, _webp(a, 4096, 2048))
            e['lo'] = _emit(plan, _webp(a, 1280, 640))
            e['thumb'] = _emit(plan, _webp(a, 384, 192))
        html = html[:p.start(1)] + json.dumps(panos) + html[p.end(1):]
        b = re.search(r'window\.__BAKED__ = (\{.*?\});</script>', html, re.S)
        html = html[:b.start(1)] + json.dumps(baked) + html[b.end(1):]
        open(path, 'w', encoding='utf-8').write(html)
        for url in old:
            if url not in html:
                os.remove('public' + url)
        print(f'public/tour-hd/{plan}: kitchen, {len(entries)} photos mended')


def mend_files(files):
    load = lambda f: np.array(Image.open(f).convert('RGB'))
    m = basket_mask(load(files[0]))
    for f in files:
        Image.fromarray(retouch(load(f), m)).save(f, quality=95)
        print('mended', f)


# --------------------------------------------------------------------------------- the boards in D and E
# Each plan's board: its rectangle (x0, x1, y0, y1) in the full-size photo, the basket's rim in front of it (a line
# from left to right; below it the basket hides the board), where the basket stops (x), and where the wall's grain
# comes from: `shift` (dx, dy) to a clean stretch of the same tiles.
BOARDS = {
    'D': dict(rect=(1334, 1506, 1105, 1302), rim=((1330, 1242), (1507, 1192), (1530, 1186)), x_end=9999, shift=(0, -58)),
    'E': dict(rect=(3564, 3668, 1089, 1223), rim=((3561, 1172), (3641, 1162)), x_end=3627, shift=(150, 0)),
}
MIRRORS = {'D': 'C', 'E': 'B'}


def board_mask(a, rect, rim, x_end, pad=24):
    """The board's pixels round rect: all of it above the rim, and below the rim (left of x_end, where the basket
    is) only the warm, smooth wood between the strands, so the wicker in front of it stays."""
    x0, x1, y0, y1 = rect
    c = a[y0 - pad:y1 + pad, x0 - pad:x1 + pad].astype(int)
    r, b = c[..., 0], c[..., 2]
    lum = c.mean(-1)
    yy, xx = np.mgrid[0:lum.shape[0], 0:lum.shape[1]]
    X, Y = xx + x0 - pad, yy + y0 - pad
    rx, ry = zip(*rim)
    below = (Y > np.interp(X, rx, ry)) & (X < x_end)
    inside = (X >= x0 - 3) & (X <= x1 + 3) & (Y >= y0 - 3) & (Y <= y1)
    l32 = lum.astype(np.float32)
    sd = np.sqrt(np.maximum(cv2.blur(l32 * l32, (7, 7)) - cv2.blur(l32, (7, 7)) ** 2, 0))
    wood = (r - b > 50) & (lum > 60) & (sd < 9)
    return (inside & (~below | wood)).astype(np.uint8), (x0 - pad, y0 - pad)


def wall_fill(a, m, at, shift):
    """The masked pixels painted as the wall behind: the light carried in from the wall round the hole (not from the
    wicker or the hob below it), the grain copied from `shift` away; a soft edge, not a Poisson blend, because a
    blend would bleed the wicker along the hole's lower edge into it."""
    ox, oy = at
    H, W = m.shape
    sx, sy = shift
    big = a[oy - 200:oy + H + 200, ox - 300:ox + W + 300].astype(np.float32)
    t = np.zeros(big.shape[:2], bool)
    t[200:200 + H, 300:300 + W] = m > 0
    hp = big - _mblur(big, ~t, 6)
    hp[t] = 0
    ys, xs = np.nonzero(t)
    if sy < 0 and sx == 0:
        # from above, a row at a time, so a hole taller than the shift copies from what it has just filled
        for row in np.unique(ys):
            cols = xs[ys == row]
            hp[row, cols] = hp[row + sy, cols]
        src = hp[ys, xs]
    else:
        src = hp[ys + sy, xs + sx]
        src[big[ys + sy, xs + sx].mean(-1) < 90] = 0   # no grain from the hob or the wicker
    o = np.zeros_like(big)
    o[ys, xs] = src
    known = ~t & (big.mean(-1) > 55) & (big[..., 0] - big[..., 2] < 45)   # the wall: not the wicker, not the wood
    base = _mblur(big, known, 3).clip(0, 255).astype(np.uint8)
    low = cv2.inpaint(base, (~known).astype(np.uint8), 9, cv2.INPAINT_TELEA).astype(np.float32)
    low = _mblur(low, np.ones(t.shape, bool), 4)
    res = big.copy()
    res[t] = np.clip(low[t] + o[t], 0, 255)
    alpha = np.where(t, 1.0, cv2.GaussianBlur(t.astype(np.float32), (0, 0), 1.2))[..., None]
    out = a.copy()
    out[oy - 200:oy + H + 200, ox - 300:ox + W + 300] = (res * alpha + big * (1 - alpha)).clip(0, 255).astype(np.uint8)
    return out


def drop_board(a, plan):
    spec = BOARDS[plan]
    m, at = board_mask(a, spec['rect'], spec['rim'], spec['x_end'])
    return wall_fill(a, m, at, spec['shift'])


def mend_boards():
    for plan, mirror in MIRRORS.items():
        pics = []
        for p in (plan, mirror):
            path = os.path.join('public', 'tour-hd', p, 'index.html')
            html = open(path, encoding='utf-8').read()
            pt, panos, b, baked = _tables(html)
            entries = _entries(panos, baked)
            if p == plan:
                pics = [drop_board(np.array(Image.open('public' + e['hi']).convert('RGB')), plan) for e in entries]
                out = pics
            else:
                out = [mirrored(x) for x in pics]
            old = []
            for e, x in zip(entries, out):
                old += [e['hi'], e['lo'], e['thumb']]
                e['hi'] = _emit(p, _webp(x, 4096, 2048))
                e['lo'] = _emit(p, _webp(x, 1280, 640))
                e['thumb'] = _emit(p, _webp(x, 384, 192))
            html = html[:pt.start(1)] + json.dumps(panos) + html[pt.end(1):]
            b = re.search(r'window\.__BAKED__ = (\{.*?\});</script>', html, re.S)
            html = html[:b.start(1)] + json.dumps(baked) + html[b.end(1):]
            open(path, 'w', encoding='utf-8').write(html)
            for url in old:
                if url not in html:
                    os.remove('public' + url)
            print(f'public/tour-hd/{p}: kitchen, {len(entries)} photos mended')


if __name__ == '__main__':
    if sys.argv[1] == 'public':
        mend_public()
    elif sys.argv[1] == 'boards':
        mend_boards()
    else:
        mend_files(sys.argv[2:])
