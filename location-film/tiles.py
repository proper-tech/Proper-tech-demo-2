"""Satellite mosaics, one per zoom level, covering only what the camera sees at that level.

A frame at zoom z is cut from level ceil(z) and shrunk by 2^(ceil(z) - z), between 1 and 2, so it is never
blown up. Tiles are Esri World Imagery, cached on disk."""
import concurrent.futures as cf
import math
import os
import urllib.request

import cv2
import numpy as np

import camera

URL = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
CACHE = 'tiles'
os.makedirs(CACHE, exist_ok=True)


def needed():
    """For each level, the bbox in that level's world pixels the frames using it will cut from."""
    boxes = {}
    n = int((camera.DURATION - camera.START) * camera.FPS) + 1
    for i in range(n):
        (cx, cy), z, _ = camera.at(camera.START + i / camera.FPS)
        lv = max(2, math.ceil(z - 1e-9))
        sc = 256 * 2 ** lv
        hw, hh = camera.W / 2 * 2 ** (lv - z) + 64, camera.H / 2 * 2 ** (lv - z) + 64
        b = (cx * sc - hw, cy * sc - hh, cx * sc + hw, cy * sc + hh)
        o = boxes.get(lv)
        boxes[lv] = b if o is None else (min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3]))
    return boxes


def fetch(z, x, y):
    p = f'{CACHE}/{z}_{x}_{y}.jpg'
    if not os.path.exists(p):
        req = urllib.request.Request(URL.format(z=z, x=x, y=y), headers={'User-Agent': 'Sebotse-location-film/0.1'})
        data = urllib.request.urlopen(req, timeout=60).read()
        open(p, 'wb').write(data)
    return p


def build():
    mosaics = {}
    jobs = []
    plan = {}
    for lv, (x0, y0, x1, y1) in sorted(needed().items()):
        n = 2 ** lv
        tx0, ty0 = max(0, int(x0 // 256)), max(0, int(y0 // 256))
        tx1, ty1 = min(n - 1, int(x1 // 256)), min(n - 1, int(y1 // 256))
        plan[lv] = (tx0, ty0, tx1, ty1)
        jobs += [(lv, x, y) for x in range(tx0, tx1 + 1) for y in range(ty0, ty1 + 1)]
    print('tiles needed:', len(jobs), {lv: (b[2] - b[0] + 1) * (b[3] - b[1] + 1) for lv, b in plan.items()})
    with cf.ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda j: fetch(*j), jobs))
    for lv, (tx0, ty0, tx1, ty1) in plan.items():
        img = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256, 3), np.uint8)
        for x in range(tx0, tx1 + 1):
            for y in range(ty0, ty1 + 1):
                t = cv2.imread(f'{CACHE}/{lv}_{x}_{y}.jpg')
                if t is not None and t.shape[:2] == (256, 256):
                    img[(y - ty0) * 256:(y - ty0 + 1) * 256, (x - tx0) * 256:(x - tx0 + 1) * 256] = t
        mosaics[lv] = (img, tx0 * 256, ty0 * 256)
    return mosaics


def view(mosaics, cam):
    """The satellite picture for one frame (BGR, W x H)."""
    (cx, cy), z, bearing = cam
    lv = max(2, math.ceil(z - 1e-9))
    img, ox, oy = mosaics[lv]
    k = 2 ** (z - lv)  # shrink factor, (0.5, 1]
    px, py = cx * 256 * 2 ** lv - ox, cy * 256 * 2 ** lv - oy
    # shrink a generous integer crop with INTER_AREA first (no shimmer), then place it exactly with warpAffine
    hw, hh = camera.W / 2 / k + 4, camera.H / 2 / k + 4
    x0, y0 = int(px - hw), int(py - hh)
    x1, y1 = int(px + hw) + 1, int(py + hh) + 1
    crop = img[max(0, y0):y1, max(0, x0):x1]
    if x0 < 0 or y0 < 0:
        crop = cv2.copyMakeBorder(crop, max(0, -y0), 0, max(0, -x0), 0, cv2.BORDER_REPLICATE)
    sw, sh = max(1, round(crop.shape[1] * k)), max(1, round(crop.shape[0] * k))
    small = cv2.resize(crop, (sw, sh), interpolation=cv2.INTER_AREA)
    fx, fy = sw / crop.shape[1], sh / crop.shape[0]
    m = cv2.getRotationMatrix2D(((px - x0) * fx, (py - y0) * fy), bearing, 1.0)
    m[0, 2] += camera.W / 2 - (px - x0) * fx
    m[1, 2] += camera.H / 2 - (py - y0) * fy
    return cv2.warpAffine(small, m, (camera.W, camera.H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


if __name__ == '__main__':
    for lv, b in sorted(needed().items()):
        print(lv, round((b[2] - b[0]) / 256 + 1), 'x', round((b[3] - b[1]) / 256 + 1), 'tiles')
