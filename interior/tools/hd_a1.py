"""Put the repainted photographs of Block A's 1st floor into its published 360° tour.

The tour's panoramas are renders of interior/A1.blend. interior/hd/A1/<stop>.jpg (4096 x 2048) is the same
panorama repainted as a photograph by an image model, every edge where the render has it. This swaps the
published pictures of each stop that has one (full size, 1280 px preview, strip thumbnail) in
public/tour/A1/, and leaves the page itself as it is: a rebuild from the plan-D tour (make_tour_a1.py) would
also bring along what that tour has gained since, the apartments' window views and evening light.
Run again after the tour is republished. Run: python3 -I hd_a1.py <repo root>
"""
import sys, os, re, io, json, hashlib
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import outside_glass

R = os.path.abspath(sys.argv[1])
HD = f'{R}/interior/hd/A1'
PAGE = f'{R}/public/tour/A1/index.html'
html = open(PAGE, encoding='utf-8').read()
m = re.search(r'window\.__PANOS__ = (\{.*?\}); window\.__PLAN__', html, re.S)
panos = json.loads(m.group(1))
before = {p for v in panos.values() for p in v.values()}

def put(im, quality):
    b = io.BytesIO(); im.save(b, 'WEBP', quality=quality, method=6)
    name = f'/tour/A1/img/{hashlib.sha1(b.getvalue()).hexdigest()[:16]}.webp'
    open(f'{R}/public{name}', 'wb').write(b.getvalue())
    return name

done = []
for key, v in panos.items():
    stop = key.removeprefix('A1_')
    f = f'{HD}/{stop}.jpg'
    if key == 'sample' or not os.path.exists(f): continue
    im = Image.open(f).convert('RGB')
    assert im.size == (4096, 2048), f'{f}: {im.size}'
    # the real surroundings behind the hall's and the shop's street glazing (podium_window_masks.py)
    im = outside_glass.behind_glass(R, im, f'{HD}/mask/{stop}.png')
    lo = im.resize((1280, 640), Image.LANCZOS); thumb = im.resize((384, 192), Image.LANCZOS)
    v.update(hi=put(im, 84), lo=put(lo, 82), thumb=put(thumb, 82))
    done.append(stop)
# the picture shown while the tour opens is the atrium's preview
panos['sample'] = {'lo': panos['A1_atrium']['lo'], 'thumb': panos['A1_atrium']['thumb']}
html = html[:m.start(1)] + json.dumps(panos) + html[m.end(1):]
open(PAGE, 'w', encoding='utf-8').write(html)
# pictures nothing points at any more
for p in before - {p for v in panos.values() for p in v.values()}:
    if p not in html and os.path.exists(f'{R}/public{p}'): os.remove(f'{R}/public{p}')
print('A1: photographs for', ', '.join(done) or 'no stop')
