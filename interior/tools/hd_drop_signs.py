"""Take the door plates ("WC D2" and the like) out of the photographic tours, at the owner's request.

The plan scenes have a small plate on each bathroom door (DoorV2_BathroomPlaque_* in D.blend, E.blend, F.blend),
and the repainted photos kept them, with made-up lettering ("WC 02", "WC D5"); the repaint of E's hall also put a
plate of its own on another door ("DW D1"). Each scene plate is projected into every stop's 360° picture from the
scene's own geometry (as inner_glass.py does: column u looks along the bearing u * 360 + 270 degrees, clockwise from
the scene's +y), and painted out in the stops that show it (SHOWN: walls and door leaves hide it from the rest). The hole is filled from the door or wall round it (OpenCV's
inpainting), which suits a plain painted surface. The mirrored plans (C from D, B from E, A from F) get the same
spots turned over left to right and half a turn round.

    python3 -I interior/tools/hd_drop_signs.py public

mends public/tour-hd/<plan> in place for D, E, F and their mirrors: every photo with a plate in it, default and
colour schemes, is written again as hd_tours.mjs writes it (hi, lo, thumb; WebP at quality 82, named after its
SHA-1, so cached copies never go stale), and the tour's tables point at the new files.
"""
import hashlib, io, json, math, os, re, sys
import numpy as np
import cv2
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))

# The plates, as (lowest corner, highest corner) in the scene's metres.
PLATES = {
    'D': [((15.337, -16.653, 1.64), (15.463, -16.647, 1.755)), ((16.987, -16.653, 1.64), (17.113, -16.647, 1.755))],
    'E': [((13.387, -11.353, 1.64), (13.513, -11.347, 1.755))],
    'F': [((15.447, -8.383, 1.64), (15.453, -8.257, 1.755))],
}
# The stops whose photos show the plates (the projection finds every stop that looks the plate's way, but walls and
# door leaves hide it from most of them, and a dark door frame there would be taken for it).
SHOWN = {'D': {'living', 'hall', 'bed_d3'}, 'E': {'entry'}, 'F': {'entry'}}
# Plates the repaint made up, with no plate in the scene: (stop, x0, x1, y0, y1) in the 4096 x 2048 photo.
EXTRA = {'E': [('entry', 966, 1022, 935, 994)]}
MIRRORS = {'D': 'C', 'E': 'B', 'F': 'A'}


def stop_cameras(plan):
    """The camera of each tour stop: plan D's tour uses its scene's stop names, E's and F's are mapped in
    build_tour.py (their tour reuses D's names, so E's 'bed_d3' is the scene's 'bed_e2')."""
    cams = json.load(open(os.path.join(HERE, '..', f'{plan}_cams.json')))
    if plan == 'D':
        return {k: k for k in cams}, cams
    src = open(os.path.join(HERE, 'build_tour.py')).read()
    b = src[src.index(f" '{plan}': dict("):]
    return dict(re.findall(r"\('(\w+)', '(\w+)', '", b[:b.index('nav=')])), cams


def _uv(cam, p):
    dx, dy, dz = p[0] - cam[0], p[1] - cam[1], p[2] - cam[2]
    az = math.degrees(math.atan2(dx, dy)) % 360
    el = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return ((az - 270) % 360) / 360 * 4096, (90 - el) / 180 * 2048


def spots(plan):
    """{stop: [(x0, x1, y0, y1), ...]}: where each plate falls in each stop's photo, a margin round it for its edge
    and its shadow."""
    keys, cams = stop_cameras(plan)
    out = {}
    for stop, cn in keys.items():
        if stop not in SHOWN[plan]:
            continue
        x, y, z = cams[cn]
        cam = (x, -y, z)  # the cameras file counts y southwards, the scene northwards
        for lo, hi in PLATES[plan]:
            pts = [_uv(cam, (a, b, c)) for a in (lo[0], hi[0]) for b in (lo[1], hi[1]) for c in (lo[2], hi[2])]
            us, vs = [p[0] for p in pts], [p[1] for p in pts]
            if max(us) - min(us) > 2048:
                continue
            w, h = max(us) - min(us), max(vs) - min(vs)
            g = max(4, 0.35 * max(w, h))
            out.setdefault(stop, []).append((int(min(us) - g), int(max(us) + g), int(min(vs) - g), int(max(vs) + g)))
    for stop, *box in EXTRA.get(plan, []):
        out.setdefault(stop, []).append(tuple(box))
    return out


def paint_out(a, boxes):
    """The plates in boxes filled from the surface round them; None if no box held anything darker than its door."""
    out, done = a.copy(), False
    for box in boxes:
        x0, x1, y0, y1 = box
        if x1 - x0 < 30:
            continue  # a far plate seen edge-on: a few pixels against a door frame, which a fill would smear
        # across the picture's 360° join: turn the picture half round for the fill, and back after
        turn = a.shape[1] // 2 if x1 > a.shape[1] - 40 or x0 < 40 else 0
        if turn:
            out = np.roll(out, turn, axis=1)
            a_ = np.roll(a, turn, axis=1)
            x0, x1 = (x0 + turn) % a.shape[1], (x0 + turn) % a.shape[1] + (x1 - x0)
        else:
            a_ = a
        out, hit = _fill(a_, out, (x0, x1, y0, y1))
        if turn:
            out = np.roll(out, -turn, axis=1)
        done |= hit
    return out if done else None


def _fill(a, out, box):
    """One plate painted out of `out`, judged on the untouched picture `a`; returns (picture, whether it held one)."""
    x0, x1, y0, y1 = box
    m = np.zeros(a.shape[:2], np.uint8)
    # only what is darker than the door: the plate, its lettering and its shadow, not the door round it
    lum = a[y0:y1, x0:x1].mean(-1)
    pad = max(6, (x1 - x0) // 3)
    door = np.median(a[y0 - pad:y1 + pad, x0 - pad:x1 + pad].mean(-1))
    sub = (lum < door - 12) | (np.abs(a[y0:y1, x0:x1].astype(int) - door).max(-1) > 40)
    if sub.mean() < 0.04:
        return out, False
    m[y0:y1, x0:x1] = cv2.dilate(sub.astype(np.uint8), np.ones((5, 5), np.uint8))
    return cv2.inpaint(out, m, max(5, (x1 - x0) // 6), cv2.INPAINT_TELEA), True


def mirror_box(box):
    """A box in a plan's photo as it falls in the mirrored plan's: turned over, then half a turn round."""
    x0, x1, y0, y1 = box
    n0 = (4096 - x1 + 2048) % 4096
    return (n0, n0 + (x1 - x0), y0, y1)   # x1 may pass 4096: the box then runs across the picture's join


# ------------------------------------------------------------------------------------------- the HD tours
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


def mend(plan, where):
    path = os.path.join('public', 'tour-hd', plan, 'index.html')
    html = open(path, encoding='utf-8').read()
    p = re.search(r'window\.__PANOS__ = (\{.*?\}\});', html, re.S)
    b = re.search(r'window\.__BAKED__ = (\{.*?\});</script>', html, re.S)
    panos, baked = json.loads(p.group(1)), json.loads(b.group(1))
    old, n = [], 0
    for stop, boxes in where.items():
        key = 'D_' + stop
        if key not in panos:
            continue
        for e in [panos[key]] + list(baked.get(key, {}).values()):
            a = np.array(Image.open('public' + e['hi']).convert('RGB'))
            new = paint_out(a, boxes)
            if new is None:
                continue
            old += [e['hi'], e['lo'], e['thumb']]
            e['hi'] = _emit(plan, _webp(new, 4096, 2048))
            e['lo'] = _emit(plan, _webp(new, 1280, 640))
            e['thumb'] = _emit(plan, _webp(new, 384, 192))
            n += 1
    html = html[:p.start(1)] + json.dumps(panos) + html[p.end(1):]
    b = re.search(r'window\.__BAKED__ = (\{.*?\});</script>', html, re.S)
    html = html[:b.start(1)] + json.dumps(baked) + html[b.end(1):]
    open(path, 'w', encoding='utf-8').write(html)
    for url in old:
        if url not in html:
            os.remove('public' + url)
    print(f'public/tour-hd/{plan}: {n} photos without plates')


if __name__ == '__main__' and sys.argv[1:] == ['public']:
    for plan, mirror in MIRRORS.items():
        where = spots(plan)
        mend(plan, where)
        mend(mirror, {s: [mirror_box(b) for b in bs] for s, bs in where.items()})
