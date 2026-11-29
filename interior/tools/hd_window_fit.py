"""Fit the photographic tours' window masks to the photos' own glass, so the view outside stays inside the frames.

The masks come from the rendered scenes (add_window_masks.py), but the repainted photos moved the windows a little:
sills, frames and the curtains beside them sit a few pixels off the render's. Where the mask ran over them the drone's
view was drawn on the sill and the curtain, outside the frame. The photos' glass is blown out to white (in every tour
at least 94% of the masked pixels are near pure white), so each mask is cut back to the white glass it covers:

- kept: masked pixels (the mask grown by a few pixels, for glass the render placed a little short) that are near white
  and grey, i.e. glass, not the warm curtain, the shaded sill or the dark frame;
- small holes inside the glass (a reflection, a speck) are closed; thin white strips (the lit edge of the sill, a
  curtain's lit fold) and specks outside the glass are dropped;
- up to the frame itself: the pixels where the white glass fades into the dark frame, and the lit edge of a mullion,
  are taken too, or they show as a thin white line round the view (only towards a dark frame, never onto a wall);
- a soft edge of a pixel, as the masks had.

    python3 -I interior/tools/hd_window_fit.py public [<git revision>]

mends public/tour-hd/<plan> for every plan in place: the default photos' masks (window.__WINDOW_MASKS__) and each
colour scheme's (window.__BAKED__ ... glass), written as lossless WebP named after their SHA-1 (as hd_tours.mjs names
them, so cached copies never go stale). A mask whose glass is not mostly white (an evening photo) is left as it is.
Run it after hd_tours.mjs and inner_glass.py. Run it once: to fit again (after a change here), name a git revision
whose tours still have the masks as hd_tours.mjs wrote them, and each mask is fitted afresh from that one rather than
from the fitted one, which would creep a few pixels further each time.
"""
import hashlib, io, json, os, re, subprocess, sys
import numpy as np
import cv2
from PIL import Image


def fit(mask, photo):
    """The mask (L image) cut back to the photo's white glass; None when the photo's glass is not white enough."""
    w, h = mask.size
    p = np.asarray(photo.convert('RGB').resize((w, h), Image.LANCZOS)).astype(np.int16)
    m = np.asarray(mask.convert('L')) > 127
    if not m.any():
        return None
    lum = p.mean(-1)
    sat = p.max(-1) - p.min(-1)
    glass = (lum >= 238) & (sat <= 10)
    if glass[m].mean() < 0.85:
        return None
    grow = max(3, w // 1024) * 2 + 1
    near = cv2.dilate(m.astype(np.uint8), np.ones((grow, grow), np.uint8)) > 0
    k = near & glass
    k = cv2.morphologyEx(k.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    # the sill's lit edge and the curtain's lit fold are white too, but thin: an opening (with a square, which keeps
    # the panes' square corners) takes off anything narrower than a few centimetres, then the panes' own edge
    # pixels come back
    o = max(7, w // 300) | 1
    core = cv2.morphologyEx(k, cv2.MORPH_OPEN, np.ones((o, o), np.uint8))
    k = (cv2.dilate(core, np.ones((5, 5), np.uint8)) & k).astype(np.uint8)
    # drop specks: white bits of wall or sill that only touch the grown mask
    n, lab, st, _ = cv2.connectedComponentsWithStats(k, 8)
    keep = np.zeros(n, bool)
    for i in range(1, n):
        area, bw, bh = st[i, cv2.CC_STAT_AREA], st[i, cv2.CC_STAT_WIDTH], st[i, cv2.CC_STAT_HEIGHT]
        # a pane is broad; a strip of sill left by the opening is long and thin (its area over its length)
        keep[i] = area >= 40 and area / max(bw, bh) >= 18 * w / 4096 and m[lab == i].mean() > 0.5
    k = keep[lab].astype(np.uint8)
    # right up to the frame: the photo's glass fades from white to the dark frame over a few pixels, and those would
    # show as a thin white line round the view, so the mask takes the first three pixels lighter than the frame, of
    # any colour
    lighter = (lum > 95) & near
    for _ in range(3):
        k = k | (cv2.dilate(k, np.ones((3, 3), np.uint8)) & lighter)
    # past those it goes on over the lit edge of a mullion: a grey strip up to eight pixels wide (at 4096) with the
    # glass on one side and the dark frame on the other, along a row or a column. A grey sill, a sofa's back or a
    # white curtain beside the glass is grey too, but has no dark frame straight across it, and is broad: whatever
    # survives an opening wider than the strip (and a pixel round it) is left alone
    reach = max(8, w // 512)
    grey = ((lum > 95) & (sat <= 24) & (k == 0)).astype(np.uint8)
    broad = cv2.morphologyEx(grey, cv2.MORPH_OPEN, np.ones((reach + 2, reach + 2), np.uint8))
    grey = grey.astype(bool) & (cv2.dilate(broad, np.ones((5, 5), np.uint8)) == 0)
    dark = lum < 80
    glass_k = k.astype(bool)

    def within(a, axis, sign):
        # whether a is set within reach pixels of each pixel, on one side along one axis
        out = np.zeros_like(a)
        for d in range(1, reach + 1):
            out |= np.roll(a, sign * d, axis)
        return out

    between = np.zeros_like(grey)
    for axis in (0, 1):
        between |= within(glass_k, axis, 1) & within(dark, axis, -1)
        between |= within(glass_k, axis, -1) & within(dark, axis, 1)
    strip = (grey & between).astype(np.uint8)
    grown = k.copy()
    for _ in range(reach):
        grown = grown | (cv2.dilate(grown, np.ones((3, 3), np.uint8)) & strip)
    # a mullion's edge is long; the odd few pixels taken off a rail's lit top would only fleck it with sky
    n, lab, st, _ = cv2.connectedComponentsWithStats((grown & (1 - k)).astype(np.uint8), 8)
    long_ = np.maximum(st[:, cv2.CC_STAT_WIDTH], st[:, cv2.CC_STAT_HEIGHT]) >= 3 * reach
    long_[0] = False
    k = k | long_[lab].astype(np.uint8)
    k = cv2.GaussianBlur(k.astype(np.float32), (0, 0), 0.6)
    return Image.fromarray((k * 255).clip(0, 255).astype(np.uint8), 'L')


def _emit(plan, im):
    buf = io.BytesIO(); im.save(buf, 'WEBP', lossless=True, method=6)
    data = buf.getvalue()
    key = hashlib.sha1(data).hexdigest()[:16]
    open(os.path.join('public', 'tour-hd', plan, 'img', f'{key}.webp'), 'wb').write(data)
    return f'/tour-hd/{plan}/img/{key}.webp'


def _git(ref, path):
    return subprocess.run(['git', 'show', f'{ref}:{path}'], capture_output=True, check=True).stdout


def mend(plan, ref=None):
    """Fits every window mask of the plan's tour. With a git revision, each mask is fitted afresh from the one the
    tour had there (as hd_tours.mjs wrote it) rather than from the current one, which was fitted already: the fit
    grows a mask by a few pixels, so fitting a fitted mask again would creep onto the sills and curtains."""
    path = os.path.join('public', 'tour-hd', plan, 'index.html')
    html = open(path, encoding='utf-8').read()
    tm = re.search(r'window\.__WINDOW_MASKS__ = (\{.*?\});', html, re.S)
    tp = re.search(r'window\.__PANOS__ = (\{.*?\}\});', html, re.S)
    tb = re.search(r'window\.__BAKED__ = (\{.*?\});</script>', html, re.S)
    masks, panos, baked = json.loads(tm.group(1)), json.loads(tp.group(1)), json.loads(tb.group(1))
    first_masks, first_baked = masks, baked
    if ref:
        first = _git(ref, path.replace(os.sep, '/')).decode('utf-8')
        first_masks = json.loads(re.search(r'window\.__WINDOW_MASKS__ = (\{.*?\});', first, re.S).group(1))
        first_baked = json.loads(re.search(r'window\.__BAKED__ = (\{.*?\});</script>', first, re.S).group(1))
    old, n = [], 0

    def one(mask_url, first_url, photo_url):
        nonlocal n
        if ref and first_url:
            mask = Image.open(io.BytesIO(_git(ref, 'public' + first_url)))
        else:
            mask = Image.open('public' + mask_url)
        new = fit(mask, Image.open('public' + photo_url))
        if new is None:
            return mask_url
        old.append(mask_url)
        n += 1
        return _emit(plan, new)

    for key, url in masks.items():
        if key in panos and 'hi' in panos[key]:
            masks[key] = one(url, first_masks.get(key), panos[key]['hi'])
    for key, schemes in baked.items():
        for name, e in schemes.items():
            if 'glass' in e:
                e['glass'] = one(e['glass'], first_baked.get(key, {}).get(name, {}).get('glass'), e['hi'])
    # replace from the end of the file backwards, so the earlier matches' positions still hold
    for t, value in sorted(((tm, masks), (tp, panos), (tb, baked)), key=lambda x: -x[0].start(1)):
        html = html[:t.start(1)] + json.dumps(value) + html[t.end(1):]
    open(path, 'w', encoding='utf-8').write(html)
    for url in set(old):
        if url not in html and os.path.exists('public' + url):
            os.remove('public' + url)
    print(f'public/tour-hd/{plan}: {n} window masks fitted to the glass')


if __name__ == '__main__' and sys.argv[1:2] == ['public'] and len(sys.argv) <= 3:
    for plan in 'ABCDEF':
        mend(plan, sys.argv[2] if len(sys.argv) == 3 else None)
