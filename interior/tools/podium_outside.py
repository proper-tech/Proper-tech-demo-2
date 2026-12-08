"""Publish the 360° views of Block A (floors 2, 3) with the real surroundings in their windows, and Block D's (floors
1-3) with frosted glass: the owner wants no view out of block D (2026-11-29).

interior/hd/<scene>/<stop>.jpg is the stop's picture (the render repainted as a photograph) and
interior/hd/<scene>/mask/<stop>.png its outside-glass mask (podium_window_masks.py); outside_glass.py puts the
drone's photograph behind the glass (block A) or frosts it (block D). Writes public/tour-a/<floor>/ and public/tour-d/<floor>/ <stop>.webp and
-lo.webp (WebP: about half a JPEG's weight for the same picture; the basement, D0, has no windows and passes
through unchanged); raise `rev` in src/data/podiumTour.ts and blockDTour.ts afterwards so browsers fetch the new pictures.
Run: python3 -I podium_outside.py <repo root>
"""
import sys, os, glob
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import outside_glass

R = os.path.abspath(sys.argv[1])
# Mended in perspective views with Magnific and laid back into the panorama (RGBA, opaque only where changed): block
# A's floors 2 and 3 had low-poly ivy along the window sills and up the mullions (2026-12-07, Magnific erase); the
# faint green it left beside the frames was inpainted after (OpenCV, only next to long dark frame lines), and the
# mullions the edit wiped drawn again whole (Magnific, Nano Banana Pro precise retouch, 2026-12-07);
# the far windows at the halls' ends got their head, sill and mullions drawn again, evenly spaced, by hand, and
# mullions left broken were joined (dark upright segments in one column, the gap drawn in their colour).
PATCHES = {
    ('A', 2, 'east'): [('interior/patches/a2_east_plants.png', (23, 16))],
    ('A', 2, 'escalator'): [('interior/patches/a2_escalator_ivy.png', (0, 75))],
    ('A', 2, 'hall'): [('interior/patches/a2_hall_ivy.png', (0, 523))],
    ('A', 2, 'north'): [('interior/patches/a2_north_ivy.png', (0, 45))],
    ('A', 2, 'south'): [('interior/patches/a2_south_ivy.png', (130, 123))],
    ('A', 2, 'west'): [('interior/patches/a2_west_ivy.png', (0, 0))],
    ('A', 3, 'east'): [('interior/patches/a3_east_ivy.png', (21, 37))],
    ('A', 3, 'escalator'): [('interior/patches/a3_escalator_ivy.png', (0, 919))],
    ('A', 3, 'hall'): [('interior/patches/a3_hall_ivy.png', (30, 806))],
    ('A', 3, 'north'): [('interior/patches/a3_north_ivy.png', (45, 12))],
    ('A', 3, 'south'): [('interior/patches/a3_south_ivy.png', (0, 745))],
    ('A', 3, 'west'): [('interior/patches/a3_west_ivy.png', (0, 36))],
}
for block, floor in (('A', 2), ('A', 3), ('D', 0), ('D', 1), ('D', 2), ('D', 3)):
    turn = outside_glass.TURN_D if block == 'D' else 0.0
    for f in sorted(glob.glob(f'{R}/interior/hd/{block}{floor}/*.jpg')):
        stop = os.path.basename(f)[:-4]
        mask = f'{R}/interior/hd/{block}{floor}/mask/{stop}.png'
        if block == 'D':
            im = outside_glass.frosted(Image.open(f), mask)
        else:
            im = outside_glass.behind_glass(R, Image.open(f), mask, turn)
        for patch, at in PATCHES.get((block, floor, stop), []):
            patch = Image.open(f'{R}/{patch}')
            im.paste(patch.convert('RGB'), at, patch.getchannel('A'))
        d = f'{R}/public/tour-{block.lower()}/{floor}/{stop}'
        im.save(d + '.webp', 'WEBP', quality=84, method=6)
        im.resize((1280, 640), Image.LANCZOS).save(d + '-lo.webp', 'WEBP', quality=80, method=6)
        print(block, floor, stop)
