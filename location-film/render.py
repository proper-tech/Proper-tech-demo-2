"""Render the location film: a flight from the whole of Mongolia down onto the site, its roads, then a route to
each landmark, as glowing lines, pins and labels over satellite imagery (after the reference video).

python3 render.py out.mp4 [--frames 0,300,...] (stills only, to check)."""
import math
import subprocess
import sys
from multiprocessing import Pool

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import camera
import scene
import tiles
from camera import FPS, H, K, W, merc

u = lambda v: v * K  # a size in the 1080-short-side design, in pixels

# colours, BGR
CYAN = (232, 222, 54)
RED = (88, 56, 255)
BLUE = (255, 132, 40)
WHITE = (255, 255, 255)
PIN = (60, 45, 235)

INTER = '/usr/share/fonts/opentype/inter/'
F_REGION = ImageFont.truetype(INTER + 'InterDisplay-Bold.otf', int(96 * K))
F_TAG = ImageFont.truetype(INTER + 'InterDisplay-Bold.otf', int(40 * K))
F_TAG_SUB = ImageFont.truetype(INTER + 'Inter-SemiBold.otf', int(24 * K))
F_ROAD = ImageFont.truetype(INTER + 'Inter-SemiBold.otf', int(30 * K))
F_KM = ImageFont.truetype(INTER + 'InterDisplay-Bold.otf', int(36 * K))
F_END_T = ImageFont.truetype(INTER + 'InterDisplay-Bold.otf', int(88 * K))
F_END_S = ImageFont.truetype(INTER + 'Inter-Medium.otf', int(32 * K))
F_END_R = ImageFont.truetype(INTER + 'Inter-SemiBold.otf', int(38 * K))
F_NUM = ImageFont.truetype(INTER + 'InterDisplay-Bold.otf', int(28 * K))
F_CREDIT = ImageFont.truetype(INTER + 'Inter-Regular.otf', int(18 * K))


def ramp(t, a, b):
    """0 before a, 1 after b, eased between."""
    if t <= a:
        return 0.0
    if t >= b:
        return 1.0
    x = (t - a) / (b - a)
    return x * x * (3 - 2 * x)


def window(t, a, b, c, d):
    return ramp(t, a, b) * (1 - ramp(t, c, d))


def pop(t, a, d=0.45):
    """A little overshoot for things that appear (pins, tags)."""
    if t <= a:
        return 0.0
    x = min(1.0, (t - a) / d)
    return 1 + 1.7 * (x - 1) ** 3 + 0.7 * (x - 1) ** 2 if x < 1 else 1.0


# ---- geometry helpers ----

def merc_line(ll):
    return np.array([merc(lo, la) for lo, la in ll], np.float64)


def screen(cam, m):
    (cx, cy), z, _ = cam
    sc = 256 * 2 ** z
    return np.column_stack([W / 2 + (m[:, 0] - cx) * sc, H / 2 + (m[:, 1] - cy) * sc])


def partial(m, frac):
    """The first frac of a polyline, by length, and its end point."""
    if frac >= 1:
        return m, m[-1]
    seg = np.hypot(*np.diff(m, axis=0).T)
    cum = np.concatenate([[0], np.cumsum(seg)])
    L = cum[-1] * frac
    i = max(1, int(np.searchsorted(cum, L)))
    k = (L - cum[i - 1]) / max(seg[i - 1], 1e-15)
    end = m[i - 1] + (m[i] - m[i - 1]) * k
    return np.vstack([m[:i], end]), end


MONGOLIA = [merc_line(r) for r in scene.MONGOLIA]
UB = [merc_line(r) for r in scene.UB]
PARCEL = merc_line(scene.PARCEL + scene.PARCEL[:1])
BLOCKS = [merc_line(b) for b in [scene.PODIUM, scene.ANNEX, *scene.TOWERS]]
_near = lambda m: float(np.min(np.hypot(*(m - np.array(merc(*scene.SITE_CENTRE))).T)))
IKH = sorted((merc_line(p) for p in scene.IKH_TOIRUU), key=_near)
PEACE = sorted((merc_line(p) for p in scene.PEACE_AVE), key=_near)
ROUTES = [merc_line(lm['route']) for lm in scene.LANDMARKS]
SITE = np.array([merc(*scene.SITE_CENTRE)])
MARKS = [np.array([merc(*lm['at'])]) for lm in scene.LANDMARKS]
LM_START = [26.4, 30.9, 35.5]  # when each landmark's route starts drawing


class Canvas:
    """A frame with an additive glow layer and an alpha-blended line layer on top of the picture."""

    def __init__(self, base):
        self.img = base.astype(np.float32)
        self.glow = np.zeros_like(self.img)
        self.col = np.zeros_like(self.img)
        self.a = np.zeros(self.img.shape[:2], np.float32)

    def line(self, pts, colour, width, alpha=1.0, glow=1.0, closed=False, fill=0.0):
        if alpha <= 0.01 or len(pts) < 2:
            return
        p = np.clip(pts, -30000, 30000)
        p = np.round(p * 16).astype(np.int32).reshape(-1, 1, 2)
        if fill > 0:
            f = np.zeros(self.a.shape, np.float32)
            cv2.fillPoly(f, [p], 1.0, cv2.LINE_AA, shift=4)
            self.img = self.img * (1 - f[..., None] * fill * alpha) + np.array(colour, np.float32) * f[..., None] * fill * alpha
        if glow > 0:
            cv2.polylines(self.glow, [p], closed, tuple(c * alpha * glow for c in colour), int(u(width) * 4), cv2.LINE_AA, shift=4)
        cv2.polylines(self.col, [p], closed, tuple(c * alpha for c in colour), max(1, int(u(width))), cv2.LINE_AA, shift=4)
        cv2.polylines(self.a, [p], closed, alpha, max(1, int(u(width))), cv2.LINE_AA, shift=4)

    def dot(self, xy, r, colour, alpha=1.0, glow=1.0):
        if alpha <= 0.01:
            return
        c = tuple(int(round(v * 16)) for v in xy)
        if glow > 0:
            cv2.circle(self.glow, c, int(u(r) * 3 * 16), tuple(v * alpha * glow for v in colour), -1, cv2.LINE_AA, shift=4)
        cv2.circle(self.col, c, int(u(r) * 16), tuple(v * alpha for v in colour), -1, cv2.LINE_AA, shift=4)
        cv2.circle(self.a, c, int(u(r) * 16), alpha, -1, cv2.LINE_AA, shift=4)

    def flatten(self):
        g = cv2.GaussianBlur(self.glow, (0, 0), u(14)) * 0.9
        a = np.clip(self.a, 0, 1)[..., None]
        col = self.col / np.maximum(self.a, 1e-4)[..., None]
        out = self.img + g
        out = out * (1 - a) + col * a
        return np.clip(out, 0, 255).astype(np.uint8)


# ---- text (PIL, for Cyrillic) ----

def text_box(d, xy, text, font, fill, anchor='mm', shadow=True, spacing=0):
    if shadow:
        for dx, dy, a in ((0, 3, 140), (0, 6, 70)):
            d.text((xy[0] + dx, xy[1] + dy), text, font=font, fill=(0, 0, 0, a), anchor=anchor)
    d.text(xy, text, font=font, fill=fill, anchor=anchor)


def region_label(layer, xy, text, alpha, scale=1.0):
    """Big white region names with letter spacing, as in the reference."""
    if alpha <= 0.01:
        return
    size = int(96 * scale * K)
    font = ImageFont.truetype(INTER + 'InterDisplay-Bold.otf', size)
    spaced = ' '.join(text) if False else text
    tmp = Image.new('RGBA', (W, int(u(300))), (0, 0, 0, 0))
    mid_y = u(150)
    d = ImageDraw.Draw(tmp)
    track = size * 0.06
    widths = [d.textlength(ch, font=font) for ch in spaced]
    total = sum(widths) + track * (len(spaced) - 1)
    x = W / 2 - total / 2
    for ch, w in zip(spaced, widths):
        for dy, a in ((4, 120), (9, 60)):
            d.text((x, mid_y + u(dy)), ch, font=font, fill=(0, 0, 0, a), anchor='lm')
        d.text((x, mid_y), ch, font=font, fill=(255, 255, 255, 255), anchor='lm')
        x += w + track
    tmp.putalpha(tmp.getchannel('A').point(lambda v: int(v * alpha)))
    layer.alpha_composite(tmp, (int(xy[0] - W / 2), int(xy[1] - mid_y)))


def tag(layer, anchor, title, sub, alpha, s=1.0, lead=150, km=None, down=False):
    """A cyan name tag on a white leader line from the point it names (as the reference's address tag). The
    box slides sideways to stay on screen while the line stays on the point; down hangs it below the point."""
    if alpha <= 0.01:
        return
    d = ImageDraw.Draw(layer)
    x, y = anchor
    lead = u(lead) * s
    tw = d.textlength(title, font=F_TAG)
    sw = d.textlength(sub, font=F_TAG_SUB) if sub else 0
    kw = d.textlength(km, font=F_KM) + u(32) if km else 0
    bw = max(tw, sw) + u(44) + (kw + u(12) if km else 0)
    bh = u(64) + (u(34) if sub else 0)
    top = y + lead if down else y - lead - bh
    bx = min(max(x, bw / 2 + u(28)), W - bw / 2 - u(28))
    a = int(255 * alpha)
    d.line([(x, y + (u(6) if down else -u(6))), (x, y + (lead if down else -lead))], fill=(255, 255, 255, a), width=int(u(4)))
    d.rounded_rectangle([bx - bw / 2 + u(4), top + u(6), bx + bw / 2 + u(4), top + bh + u(6)], u(10), fill=(0, 0, 0, int(90 * alpha)))
    d.rounded_rectangle([bx - bw / 2, top, bx + bw / 2, top + bh], u(10), fill=(40, 170, 190, a))
    tx = bx - (kw + u(12)) / 2 if km else bx
    d.text((tx, top + u(34)), title, font=F_TAG, fill=(255, 255, 255, a), anchor='mm')
    if sub:
        d.text((tx, top + u(76)), sub, font=F_TAG_SUB, fill=(225, 250, 252, a), anchor='mm')
    if km:
        kx = bx + bw / 2 - kw - u(10)
        d.rounded_rectangle([kx, top + u(9), kx + kw, top + bh - u(9)], u(22), fill=(255, 255, 255, a))
        d.text((kx + kw / 2, top + bh / 2), km, font=F_KM, fill=(30, 45, 70, a), anchor='mm')


def road_label(layer, pts, text, colour, alpha, prefer):
    """A road's name along it, at the visible segment nearest the preferred screen point."""
    if alpha <= 0.01:
        return
    best = None
    for p in pts:
        # a chord of at least 160 px along the road, however short its segments are
        for i in range(len(p) - 1):
            a = p[i]
            j = i + 1
            while j < len(p) - 1 and math.hypot(*(p[j] - a)) < u(160):
                j += 1
            b = p[j]
            if math.hypot(*(b - a)) < u(160):
                continue
            mid = (a + b) / 2
            if not (u(120) < mid[0] < W - u(120) and u(200) < mid[1] < H - u(300)):
                continue
            dist = math.hypot(mid[0] - prefer[0], mid[1] - prefer[1])
            if best is None or dist < best[0]:
                best = (dist, mid, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
    if best is None:
        return
    _, mid, ang = best
    if ang > 90:
        ang -= 180
    if ang < -90:
        ang += 180
    tw = int(ImageDraw.Draw(layer).textlength(text, font=F_ROAD) + u(40))
    th = int(u(60))
    tmp = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2), (0, 3)):
        d.text((tw / 2 + u(ox), th / 2 + u(oy)), text, font=F_ROAD, fill=(0, 0, 0, 200), anchor='mm')
    d.text((tw / 2, th / 2), text, font=F_ROAD, fill=(255, 255, 255, 255), anchor='mm')
    tmp = tmp.rotate(-ang, resample=Image.BICUBIC, expand=True)
    tmp.putalpha(tmp.getchannel('A').point(lambda v: int(v * alpha)))
    # sit beside the line, not on it
    n = (-math.sin(math.radians(ang)) * u(30), math.cos(math.radians(ang)) * u(30))
    layer.alpha_composite(tmp, (int(mid[0] - n[0] - tmp.width / 2), int(mid[1] - n[1] - tmp.height / 2)))


def pin(layer, xy, s, alpha):
    """The red map pin of the reference, its tip on the point."""
    if alpha <= 0.01 or s <= 0.01:
        return
    d = ImageDraw.Draw(layer)
    x, y = xy
    r = u(22) * s
    a = int(255 * alpha)
    d.ellipse([x - u(14) * s, y - u(5) * s, x + u(14) * s, y + u(5) * s], fill=(0, 0, 0, int(90 * alpha)))
    d.polygon([(x, y), (x - r * 0.82, y - r * 1.45), (x + r * 0.82, y - r * 1.45)], fill=(235, 45, 60, a))
    d.ellipse([x - r, y - r * 2.55, x + r, y - r * 0.55], fill=(235, 45, 60, a))
    d.ellipse([x - r * 0.42, y - r * 1.97, x + r * 0.42, y - r * 1.13], fill=(120, 10, 25, a))


def number(layer, xy, n, alpha):
    if alpha <= 0.01:
        return
    d = ImageDraw.Draw(layer)
    x, y = xy
    a = int(255 * alpha)
    d.ellipse([x - u(26), y - u(26), x + u(26), y + u(26)], fill=(255, 255, 255, a))
    d.ellipse([x - u(21), y - u(21), x + u(21), y + u(21)], fill=(40, 170, 190, a))
    d.text((x, y + 1), str(n), font=F_NUM, fill=(255, 255, 255, a), anchor='mm')


def marker(layer, xy, s, alpha):
    """A landmark: a white ring with a cyan centre."""
    if alpha <= 0.01 or s <= 0.01:
        return
    d = ImageDraw.Draw(layer)
    x, y = xy
    a = int(255 * alpha)
    d.ellipse([x - u(22) * s, y - u(22) * s, x + u(22) * s, y + u(22) * s], fill=(255, 255, 255, a))
    d.ellipse([x - u(13) * s, y - u(13) * s, x + u(13) * s, y + u(13) * s], fill=(40, 170, 190, a))


# ---- the frame ----

VIGNETTE = None


def grade(img):
    global VIGNETTE
    if VIGNETTE is None:
        yy, xx = np.mgrid[0:H, 0:W]
        r = np.hypot((xx - W / 2) / (W * 0.75), (yy - H / 2) / (H * 0.75))
        VIGNETTE = (1 - 0.38 * np.clip(r, 0, 1) ** 2)[..., None].astype(np.float32)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * 1.18, 0, 255)
    img = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    img = (img - 128) * 1.08 + 120
    return np.clip(img * VIGNETTE * 0.92, 0, 255).astype(np.uint8)


MOSAICS = None


def frame(i):
    t = camera.START + i / FPS
    cam = camera.at(t)
    z = cam[1]
    cv = Canvas(grade(tiles.view(MOSAICS, cam)))
    S = lambda m: screen(cam, m)
    site_xy = S(SITE)[0]

    # Mongolia: the border draws itself round, then fades as we dive into the city
    a = 0  # the film used to open on the whole of Mongolia; it now opens on the city
    if a > 0:
        f = ramp(t, 0.8, 2.8)
        for r in MONGOLIA:
            pts, _ = partial(r, f)
            cv.line(S(pts), CYAN, 4, a, fill=0.10 * ramp(t, 2.6, 3.2) if f >= 1 else 0, closed=f >= 1)
    # Ulaanbaatar's built-up area
    a = window(t, 6.8, 7.0, 11.6, 12.6)
    if a > 0:
        f = ramp(t, 7.0, 8.8)
        for r in UB:
            pts, _ = partial(r, f)
            cv.line(S(pts), CYAN, 4, a, closed=f >= 1, fill=0.08 * ramp(t, 8.6, 9.2) if f >= 1 else 0)
    # the parcel and the blocks on it
    pa = ramp(t, 15.0, 15.4)
    if pa > 0:
        f = ramp(t, 15.0, 16.3)
        pts, _ = partial(PARCEL, f)
        cv.line(S(pts), CYAN, 5, pa, closed=f >= 1, fill=0.16 * ramp(t, 16.0, 16.6) if f >= 1 else 0)
        ba = ramp(t, 16.2, 16.9) * (1 - 0.5 * ramp(t, 20, 22))
        for b in BLOCKS:
            cv.line(S(np.vstack([b, b[:1]])), WHITE, 2, ba * 0.9, glow=0.2, closed=True, fill=0.35)
    # the two main roads
    ra = ramp(t, 20.6, 21.6) * (1 - 0.35 * ramp(t, 25.5, 26.5))
    if ra > 0:
        # a road is many pieces in no order: they light up one by one from the site outwards
        for parts, colour, w, a0, a1 in ((IKH, RED, 9, 20.6, 22.2), (PEACE, BLUE, 11, 21.2, 22.8)):
            f = ramp(t, a0, a1) * len(parts)
            for k, p in enumerate(parts):
                cv.line(S(p), colour, w, ra * min(1.0, max(0.0, f - k)), glow=1.1)
    # routes to the landmarks, one after another
    for k, (m, t0) in enumerate(zip(ROUTES, LM_START)):
        if t < t0:
            continue
        f = ramp(t, t0, t0 + 2.0)
        pts, end = partial(m, f)
        dim = 1 - 0.35 * ramp(t, t0 + 4.4, t0 + 5.0)
        cv.line(S(pts), CYAN, 7, dim, glow=1.3)
        if f < 1:
            cv.dot(S(end[None])[0], 9, WHITE, 1.0, glow=1.5)
    # site glow dot under the pin while we fly in
    out = cv.flatten()

    # ---- text and pins ----
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    mg = merc(104.5, 46.6)
    ub_xy = screen(cam, np.array([merc(106.92, 47.885)]))[0]
    region_label(layer, (W / 2, ub_xy[1] + 40), 'ULAANBAATAR', window(t, 8.0, 8.6, 11.4, 12.2), scale=0.78)
    if ra > 0:
        road_label(layer, [S(p) for p in IKH], 'Ikh Toiruu', RED, ramp(t, 22.0, 22.6) * (1 - ramp(t, 25.4, 26.0)), (W * 0.30, site_xy[1] - u(40)))
        road_label(layer, [S(p) for p in PEACE], 'Peace Avenue', BLUE, ramp(t, 22.6, 23.2) * (1 - ramp(t, 25.4, 26.0)), (W * 0.5, site_xy[1] + u(380)))
    # the pin rides on the site from Mongolia down to the parcel, then the tag takes over
    pin(layer, site_xy, pop(t, 7.4) * (1 - ramp(t, 15.4, 15.9)), 1 - ramp(t, 15.4, 15.9))
    for k, lm in enumerate(scene.LANDMARKS):
        t0 = LM_START[k]
        if t < t0 + 1.8:
            continue
        xy = screen(cam, MARKS[k])[0]
        marker(layer, xy, pop(t, t0 + 1.8), 1.0)
        # in the closing shot the tags would crowd each other: they give way to numbers matching the list
        tag(layer, xy, lm['name'], None, ramp(t, t0 + 2.0, t0 + 2.4) * (1 - ramp(t, 40.0, 40.7)),
            lead=200 if lm['id'] == 'embassy' else 90, km=lm['km'], down=lm['id'] != 'embassy')
        number(layer, xy, k + 1, ramp(t, 40.4, 41.0))
    site_tag = ramp(t, 16.2, 16.7)
    tag(layer, site_xy, 'SEBOTSE', 'Chingeltei District, Ulaanbaatar', site_tag, s=pop(t, 16.2) if t < 16.7 else 1.0, lead=170 if t < 20 else 130)

    # end card: a panel at the foot of the portrait cut, down the right of the landscape one
    ea = ramp(t, 41.6, 42.6)
    if ea > 0:
        card = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(card)
        a = int(255 * ea)
        if W > H:
            x0 = int(W * 0.50)
            for xx in range(x0, W):
                k = (xx - x0) / (W - x0)
                d.line([(xx, 0), (xx, H)], fill=(8, 18, 34, int(240 * min(1, k * 2.2) * ea)))
            lx, rx, ty = W * 0.62, W - u(90), H / 2 - u(200)
        else:
            for yy in range(H - 760, H):
                k = (yy - (H - 760)) / 760
                d.line([(0, yy), (W, yy)], fill=(8, 18, 34, int(235 * min(1, k * 1.6) * ea)))
            lx, rx, ty = u(90), W - u(90), H - u(560)
        text_box(d, (lx, ty), 'SEBOTSE', F_END_T, (255, 255, 255, a), anchor='lm')
        d.text((lx + u(2), ty + u(72)), 'Chingeltei District · Ulaanbaatar', font=F_END_S, fill=(255, 255, 255, int(200 * ea)), anchor='lm')
        for r_, lm in enumerate(scene.LANDMARKS):
            yy = ty + u(180) + r_ * u(84)
            d.ellipse([lx - u(2), yy - u(21), lx + u(40), yy + u(21)], fill=(40, 170, 190, a))
            d.text((lx + u(19), yy + u(1)), str(r_ + 1), font=F_NUM, fill=(255, 255, 255, a), anchor='mm')
            d.text((lx + u(62), yy), lm['name'], font=F_END_R, fill=(255, 255, 255, a), anchor='lm')
            d.text((rx, yy), lm['km'], font=F_END_R, fill=(255, 255, 255, a), anchor='rm')
            if r_ < 2:
                d.line([(lx + u(62), yy + u(42)), (rx, yy + u(42))], fill=(255, 255, 255, int(50 * ea)), width=2)
        layer.alpha_composite(card)

    d = ImageDraw.Draw(layer)
    d.text((W - u(24), H - u(24)), 'Imagery © Esri, Maxar, Earthstar Geographics · Roads © OpenStreetMap', font=F_CREDIT, fill=(255, 255, 255, 150), anchor='rd')

    base = Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB)).convert('RGBA')
    base.alpha_composite(layer)
    rgb = np.asarray(base.convert('RGB'))
    fade = ramp(t, camera.START, camera.START + 0.6) * (1 - ramp(t, camera.DURATION - 0.8, camera.DURATION))
    return (rgb.astype(np.float32) * fade).astype(np.uint8)


def clean(t):
    """The graded satellite picture alone at time t, for Higgsfield's first frame."""
    return cv2.cvtColor(grade(tiles.view(MOSAICS, camera.at(t))), cv2.COLOR_BGR2RGB)


def init():
    global MOSAICS
    MOSAICS = tiles.build()


if __name__ == '__main__':
    out = sys.argv[1]
    if '--frames' in sys.argv:
        init()
        idx = [int(x) for x in sys.argv[sys.argv.index('--frames') + 1].split(',')]
        if '--full' in sys.argv:
            for i in idx:
                Image.fromarray(frame(i)).save(out.replace('.jpg', f'-{i}.png'))
            sys.exit()
        q = 3 if H > W else 5
        ims = [Image.fromarray(frame(i)).resize((W // q, H // q)) for i in idx]
        sheet = Image.new('RGB', (W // q * len(ims), H // q))
        for k, im in enumerate(ims):
            sheet.paste(im, (k * W // q, 0))
        sheet.save(out)
        sys.exit()
    init()
    n = int((camera.DURATION - camera.START) * FPS)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                           '-i', '-', '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-pix_fmt', 'yuv420p',
                           '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    with Pool(2) as pool:
        for k, f in enumerate(pool.imap(frame, range(n), chunksize=4)):
            ff.stdin.write(f.tobytes())
            if k % 150 == 0:
                print(k, '/', n, flush=True)
    ff.stdin.close()
    ff.wait()
    print('wrote', out)
