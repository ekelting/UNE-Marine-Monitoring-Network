"""make_jetty_map.py: the little real map under the jetty gauge page's wave-direction chart (gauges/jetty_map.json).

Coastline and jetties from OpenStreetMap (analysis/ext/saco_coast.json, analysis/ext/saco_jetty.json, ODbL), the Saco
River from web/river.json. OSM closes the coastline across the river mouth, so the channel between the jetties is opened
up by hand. Coordinates are in units of the map radius (x east, y south, center between the two gauges).
Needs shapely (only here, not in the site build).   Usage: python tools/make_jetty_map.py"""
import json, math, os, sys
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'analysis'))
from sandmap import chains


def fit(x, y, t, k):
    """Keep a place name well inside the chart's circle."""
    r = math.hypot(x, y); lim = .80 - .012 * len(t)
    if r > lim:
        x, y = x * lim / r, y * lim / r
    return [round(x, 3), round(y, 3), t, k]


def make(LAT, LON, pts, labels, out_path, R=1300.0, island=False):
    CL = math.cos(math.radians(LAT))
    def xy(lon, lat):
        return ((lon - LON) * CL * 111320 / R, (LAT - lat) * 110540 / R)
    ch = chains()
    main = max(ch, key=len)
    ext = main + [[-70.197, 43.62], [-70.48, 43.62], [-70.48, 43.34], [-70.442, 43.34]]     # close the mainland to the west
    land = [Polygon([xy(*p) for p in ext]).buffer(0)] + [Polygon([xy(*p) for p in c]).buffer(0) for c in ch if c is not main and c[0] == c[-1] and len(c) > 3]
    land = unary_union(land)
    water = []
    r = json.load(open(os.path.join(ROOT, 'web', 'river.json')))
    for poly in r['outer']:
        ring = poly if isinstance(poly[0][0], (int, float)) else poly[0]
        water.append(Polygon([xy(p[1], p[0]) for p in ring]).buffer(0))
    water.append(Polygon([xy(-70.3835, 43.4630), xy(-70.3722, 43.4627), xy(-70.3722, 43.4602), xy(-70.3835, 43.4606)]))   # the river channel between the jetties
    disc = Point(0, 0).buffer(1.06, 64)
    land = land.difference(unary_union(water)).intersection(disc).simplify(.003)
    jet = [Polygon([xy(*p) for p in j['geom']]).buffer(0) for j in json.load(open(os.path.join(ROOT, 'analysis', 'ext', 'saco_jetty.json')))
           if j['tags'].get('man_made') == 'breakwater' and j['geom'][0] == j['geom'][-1]]
    jet = unary_union(jet).intersection(disc).simplify(.001)
    def rings(g):
        o = []
        for p in (g.geoms if hasattr(g, 'geoms') else [g]):
            if p.geom_type == 'Polygon' and not p.is_empty:
                o.append([[round(x, 4), round(y, 4)] for x, y in p.exterior.coords])
                o += [[[round(x, 4), round(y, 4)] for x, y in h.coords] for h in p.interiors]
        return o
    out = {'source': 'OpenStreetMap contributors (ODbL)', 'radius_m': R, 'land': rings(land), 'jetty': rings(jet),
           'gauges': [[round(v, 4) for v in xy(lo, la)] for la, lo in pts],
           'labels': [fit(*xy(lo, la), t, k) for la, lo, t, k in labels]}
    if island:
        # the island the instrument sits on, drawn to its true shape (meters from the instrument, so the page can enlarge it)
        c = min((c for c in ch if c[0] == c[-1]), key=lambda c: Point(0, 0).distance(Polygon([xy(*p) for p in c])))
        out['island_m'] = [[round(v * R, 1) for v in xy(*p)] for p in c]
    json.dump(out, open(out_path, 'w'))
    print('ok', out_path, len(out['land']), len(out['jetty']), out['gauges'])


g = json.load(open(os.path.join(ROOT, 'buoys', 'camp-ellis-jetty-gauges', 'site.json')))
make(g['mooring_lat'], g['mooring_lon'], [(x['lat'], x['lon']) for x in g['gauges']],
     [(43.4688, -70.3880, 'Camp Ellis', 'land'), (43.4570, -70.3870, 'Biddeford', 'land'), (43.4618, -70.3900, 'Saco River', 'water')],
     os.path.join(ROOT, 'gauges', 'jetty_map.json'))
s_ = json.load(open(os.path.join(ROOT, 'buoys', 'ram-island-seismometer', 'site.json')))
make(s_['mooring_lat'], s_['mooring_lon'], [(s_['mooring_lat'], s_['mooring_lon'])],
     [(43.4760, -70.3905, 'Camp Ellis', 'land'), (43.4480, -70.3700, 'Biddeford', 'land'),
      (43.4800, -70.3500, 'Saco Bay', 'water')],
     os.path.join(ROOT, 'seismo', 'ram_map.json'), R=3000.0, island=True)

# the two wave buoys: maps under their "Where the waves come from" and "Current direction" charts
make(43.47372, -70.36060, [(43.47372, -70.36060)],
     [(43.4805, -70.3905, 'Camp Ellis', 'land'), (43.4440, -70.3450, 'Biddeford Pool', 'land'), (43.4900, -70.3400, 'Saco Bay', 'water')],
     os.path.join(ROOT, 'wave', 'maps', 'camp-ellis.json'), R=4000.0)
make(43.43769, -70.34930, [(43.43769, -70.34930)],
     [(43.4500, -70.3620, 'Biddeford Pool', 'land'), (43.4300, -70.3780, 'Fortunes Rocks', 'land'), (43.4400, -70.3150, 'Atlantic', 'water')],
     os.path.join(ROOT, 'wave', 'maps', 'biddeford-pool.json'), R=4000.0)
