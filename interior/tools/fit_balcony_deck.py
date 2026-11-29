"""Fit the balcony's teak deck (and its rug) to the balcony's walls in a plan's scene.

The deck in E.blend and F.blend was copied from D.blend at D's size, so on E it ran 0.23-0.28 m into the end walls
and left a 0.19 m strip of bare floor along each side, and on F it left a 0.27 m strip along the inner wall. Plans B
and A are the mirror images of E and F, so their tours showed the same. This stretches the deck to the walls measured
round it and moves the rug back inside them, then saves the scene.

    python3 -I interior/tools/fit_balcony_deck.py interior/E.blend 20.35 21.85 -9.7 -7.15 0 0.30
    python3 -I interior/tools/fit_balcony_deck.py interior/F.blend 20.45 21.85 -3.15 0.0 0 0
(x0 x1 y0 y1: the balcony's inner wall faces in the scene's metres; then the rug's move in x and y.)
"""
import sys
import bpy
from mathutils import Vector

path, x0, x1, y0, y1, rx, ry = sys.argv[1], *map(float, sys.argv[2:8])
bpy.ops.wm.open_mainfile(filepath=path)
deck = next(o for o in bpy.data.objects if o.name.startswith('Balcony_Deck'))
rug = next((o for o in bpy.data.objects if o.name.startswith('Balcony_Rug')), None)

M, Mi = deck.matrix_world, deck.matrix_world.inverted()
world = [M @ v.co for v in deck.data.vertices]
ax0, ax1 = min(w.x for w in world), max(w.x for w in world)
ay0, ay1 = min(w.y for w in world), max(w.y for w in world)
for v, w in zip(deck.data.vertices, world):
    nx = x0 + (w.x - ax0) / (ax1 - ax0) * (x1 - x0)
    ny = y0 + (w.y - ay0) / (ay1 - ay0) * (y1 - y0)
    v.co = Mi @ Vector((nx, ny, w.z))
deck.data.update()
if rug is not None and (rx or ry):
    R, Ri = rug.matrix_world, rug.matrix_world.inverted()
    for v in rug.data.vertices:
        v.co = Ri @ ((R @ v.co) + Vector((rx, ry, 0)))
    rug.data.update()
bpy.ops.wm.save_mainfile(filepath=path)
print('fitted', deck.name, 'to', x0, x1, y0, y1)
