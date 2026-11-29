"""Publish the 360° views of Block A (floors 2, 3) and Block D (floors 1-3) with the real surroundings in their windows.

interior/hd/<scene>/<stop>.jpg is the stop's picture (the render repainted as a photograph) and
interior/hd/<scene>/mask/<stop>.png its outside-glass mask (podium_window_masks.py); outside_glass.py puts the
drone's photograph behind the glass. Writes public/tour-a/<floor>/ and public/tour-d/<floor>/ <stop>.webp and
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
        im = outside_glass.behind_glass(R, Image.open(f), f'{R}/interior/hd/{block}{floor}/mask/{stop}.png', turn)
        d = f'{R}/public/tour-{block.lower()}/{floor}/{stop}'
        im.save(d + '.webp', 'WEBP', quality=84, method=6)
        im.resize((1280, 640), Image.LANCZOS).save(d + '-lo.webp', 'WEBP', quality=80, method=6)
        print(block, floor, stop)
