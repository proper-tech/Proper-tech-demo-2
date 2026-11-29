"""Everything the film draws, as lon/lat: the site's parcel and blocks (from site.json, through the same
site-frame fit as src/lib/geo.ts), the routes (OSRM over OpenStreetMap), the roads (OpenFreeMap) and the
boundaries (Nominatim)."""
import json
import math

SITE_JSON = '../src/data/site.json'

# src/lib/geo.ts: UTM zone 48N round PIN, turned by TURN degrees and shifted by SHIFT.
PIN = (47.928253, 106.913053)
TURN = 10.31
SHIFT = (3.25, -1.0)


def utm48(lat, lon):
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996
    n = f / (2 - f)
    A = (a / (1 + n)) * (1 + n ** 2 / 4 + n ** 4 / 64)
    al = [n / 2 - (2 * n ** 2) / 3 + (5 * n ** 3) / 16, (13 * n ** 2) / 48 - (3 * n ** 3) / 5, (61 * n ** 3) / 240]
    p = math.radians(lat)
    dl = math.radians(lon - 105)
    c = (2 * math.sqrt(n)) / (1 + n)
    t = math.sinh(math.atanh(math.sin(p)) - c * math.atanh(c * math.sin(p)))
    xi = math.atan2(t, math.cos(dl))
    eta = math.atanh(math.sin(dl) / math.sqrt(1 + t * t))
    E, N = eta, xi
    for j in range(3):
        E += al[j] * math.cos(2 * (j + 1) * xi) * math.sinh(2 * (j + 1) * eta)
        N += al[j] * math.sin(2 * (j + 1) * xi) * math.cosh(2 * (j + 1) * eta)
    return 500000 + k0 * A * E, k0 * A * N


E0, N0 = utm48(*PIN)
ca, sa = math.cos(math.radians(TURN)), math.sin(math.radians(TURN))


def to_site(lat, lon):
    E, N = utm48(lat, lon)
    x, y = E - E0, N - N0
    return x * ca + y * sa + SHIFT[0], -x * sa + y * ca + SHIFT[1]


def to_lonlat(u, v):
    lat, lon = PIN
    h = 1e-6
    for _ in range(6):
        a, b = to_site(lat, lon)
        aL, bL = to_site(lat + h, lon)
        aO, bO = to_site(lat, lon + h)
        j11, j12, j21, j22 = (aL - a) / h, (aO - a) / h, (bL - b) / h, (bO - b) / h
        det = j11 * j22 - j12 * j21
        du, dv = u - a, v - b
        lat += (j22 * du - j12 * dv) / det
        lon += (-j21 * du + j11 * dv) / det
    return lon, lat


site = json.load(open(SITE_JSON))
SITE_CENTRE = to_lonlat(0, 0)
PARCEL = [to_lonlat(u, v) for u, v in site['boundary']]
PODIUM = [to_lonlat(u, v) for u, v in site['podium']]
ANNEX = [to_lonlat(u, v) for u, v in site['annex']]
TOWERS = [[to_lonlat(t[a], t[b]) for a, b in (('u0', 'v0'), ('u1', 'v0'), ('u1', 'v1'), ('u0', 'v1'))] for t in site['towers']]


def route(name):
    d = json.load(open(f'route-{name}.json'))
    return [tuple(p) for p in d['routes'][0]['geometry']['coordinates']]


# Names in English, distances as the owner gave them.
LANDMARKS = [
    {'id': 'roundabout', 'name': 'Bayanburd Roundabout', 'km': '0.6 km', 'at': (106.90522, 47.92834), 'route': route('roundabout')},
    {'id': 'square', 'name': 'Sükhbaatar Square', 'km': '1.5 km', 'at': (106.9176, 47.9189), 'route': route('square')},
    {'id': 'embassy', 'name': 'Embassy of China', 'km': '1.6 km', 'at': (106.92423, 47.92336), 'route': route('embassy')},
]
for lm in LANDMARKS:
    # the route starts on the road by the site and ends on the road by the landmark: join both ends to the points
    lm['route'] = [SITE_CENTRE] + lm['route'] + [lm['at']]


def _rings(geom):
    if geom['type'] == 'Polygon':
        return [geom['coordinates'][0]]
    return [p[0] for p in geom['coordinates']]


MONGOLIA = []  # the film opened on the whole country once; it now opens on the city
UB = _rings([f for f in json.load(open('ub.geojson'))['features'] if f['properties']['type'] == 'city'][0]['geometry'])

_roads = json.load(open('roads.json'))


def road(*names):
    return [l['coords'] for l in _roads if l['layer'] == 'transportation_name' and l['name'] in names]


IKH_TOIRUU = road('Их тойруу')
PEACE_AVE = road('Энх тайваны өргөн чөлөө', 'Энх тайвны өргөн чөлөө')

if __name__ == '__main__':
    print('site centre', SITE_CENTRE)
    print('parcel pts', len(PARCEL), 'mongolia rings', len(MONGOLIA), 'ub rings', len(UB))
    print('ikh toiruu parts', len(IKH_TOIRUU), 'peace parts', len(PEACE_AVE))
    for lm in LANDMARKS:
        print(lm['id'], len(lm['route']))
