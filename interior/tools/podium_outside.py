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
for block, floor in (('A', 2), ('A', 3), ('D', 0), ('D', 1), ('D', 2), ('D', 3)):
    turn = outside_glass.TURN_D if block == 'D' else 0.0
    for f in sorted(glob.glob(f'{R}/interior/hd/{block}{floor}/*.jpg')):
        stop = os.path.basename(f)[:-4]
        mask = f'{R}/interior/hd/{block}{floor}/mask/{stop}.png'
        if block == 'D':
            im = outside_glass.frosted(Image.open(f), mask)
        else:
            im = outside_glass.behind_glass(R, Image.open(f), mask, turn)
        d = f'{R}/public/tour-{block.lower()}/{floor}/{stop}'
        im.save(d + '.webp', 'WEBP', quality=84, method=6)
        im.resize((1280, 640), Image.LANCZOS).save(d + '-lo.webp', 'WEBP', quality=80, method=6)
        print(block, floor, stop)
