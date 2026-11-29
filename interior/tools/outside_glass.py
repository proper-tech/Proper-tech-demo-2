"""The drone's real photograph behind the facade glass of a Block A or Block D panorama.

Block A's floors lie below every sphere the drone took (the lowest is beside block B at about 4th-floor height,
public/views/4k/B-04.jpg), so that one is used on all three floors: the real surroundings, seen from higher up
than the hall itself. A sphere taken at each podium floor's height would replace it here.
Directions as in add_window_views.py: the panoramas put plate heading h at column (h + 90) / 360 and the plate's
north is 8.89 degrees west of true north, which the spheres have in their middle. Block D's scenes are built in
the block's own axes, TURN_D degrees anticlockwise of the plate's (blockDFrame in src/data/blockD.ts).
"""
import os
import numpy as np
from PIL import Image, ImageFilter

SPHERE = 'public/views/4k/B-04.jpg'
KEEP = 0.1  # of the picture's own glass, so the panes keep a trace of their reflections

TURN_D = 2.52

_sphere = {}
def outside(root, size, turn=0.0):
    if (size, turn) not in _sphere:
        im = Image.open(os.path.join(root, SPHERE)).convert('RGB').resize(size, Image.LANCZOS)
        a = np.asarray(im).astype(np.float32)
        _sphere[size, turn] = np.roll(a, -int(round((0.25 - (8.89 + turn) / 360) * size[0])), axis=1)
    return _sphere[size, turn]

def behind_glass(root, picture, mask_path, turn=0.0):
    """picture (PIL, 2:1) with the sphere wherever mask_path is white; unchanged if there is no mask."""
    if not os.path.exists(mask_path): return picture
    p = np.asarray(picture.convert('RGB')).astype(np.float32)
    m = Image.open(mask_path).convert('L').resize(picture.size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.2))
    k = (np.asarray(m).astype(np.float32) / 255 * (1 - KEEP))[..., None]
    return Image.fromarray((p * (1 - k) + outside(root, picture.size, turn) * k).clip(0, 255).astype(np.uint8))

# Block D's glass shows no view (the owner's request, 2026-11-29): frosted panes, a soft light grey with a trace of the
# room's own light, so nothing outside can be made out.
FROST = np.array([238, 240, 243], np.float32)

def frosted(picture, mask_path):
    """picture (PIL, 2:1) with frosted glass wherever mask_path is white; unchanged if there is no mask."""
    if not os.path.exists(mask_path): return picture
    p = np.asarray(picture.convert('RGB')).astype(np.float32)
    m = Image.open(mask_path).convert('L').resize(picture.size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.2))
    k = (np.asarray(m).astype(np.float32) / 255)[..., None]
    soft = np.asarray(picture.convert('RGB').filter(ImageFilter.GaussianBlur(150))).astype(np.float32)
    glass = 0.06 * soft + 0.94 * FROST + np.random.default_rng(0).normal(0, 1.2, k.shape).astype(np.float32)
    return Image.fromarray((p * (1 - k) + glass * k).clip(0, 255).astype(np.uint8))
