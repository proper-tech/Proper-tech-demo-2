"""Fetch OpenMapTiles roads round the site from OpenFreeMap (z14) and keep the main named ones as lon/lat lines."""
import json
import math
import urllib.request

import mapbox_vector_tile

TILES = 'https://tiles.openfreemap.org/planet/20261122_124456_pt/{z}/{x}/{y}.pbf'
Z = 14


def tile_of(lon, lat, z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def to_lonlat(tx, ty, px, py, extent, z):
    n = 2 ** z
    x = (tx + px / extent) / n
    y = (ty + 1 - py / extent) / n  # tile y axis points up in decoded MVT
    lon = x * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y))))
    return [lon, lat]


lon0, lon1, lat0, lat1 = 106.885, 106.945, 47.905, 47.945
x0, y1 = tile_of(lon0, lat0, Z)
x1, y0 = tile_of(lon1, lat1, Z)
lines = []
for tx in range(int(x0), int(x1) + 1):
    for ty in range(int(y0), int(y1) + 1):
        req = urllib.request.Request(TILES.format(z=Z, x=tx, y=ty), headers={'User-Agent': 'Sebotse-location-film/0.1'})
        data = urllib.request.urlopen(req, timeout=30).read()
        t = mapbox_vector_tile.decode(data)
        names = {}
        for layer in ('transportation_name', 'transportation'):
            if layer not in t:
                continue
            ext = t[layer].get('extent', 4096)
            for f in t[layer]['features']:
                p = f['properties']
                cls = p.get('class')
                if cls not in ('motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'minor'):
                    continue
                g = f['geometry']
                parts = g['coordinates'] if g['type'] == 'MultiLineString' else [g['coordinates']] if g['type'] == 'LineString' else []
                for part in parts:
                    lines.append({
                        'layer': layer, 'class': cls,
                        'name': p.get('name:mn') or p.get('name') or '', 'name_en': p.get('name:en') or p.get('name_en') or '',
                        'coords': [to_lonlat(tx, ty, a, b, ext, Z) for a, b in part],
                    })
json.dump(lines, open('roads.json', 'w'), ensure_ascii=False)
from collections import Counter
c = Counter((l['name'], l['name_en'], l['class']) for l in lines if l['layer'] == 'transportation_name')
for k, v in c.most_common(30):
    print(v, k)
print(len(lines), 'lines')
