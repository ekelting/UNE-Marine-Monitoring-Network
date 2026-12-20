"""make_hero_map.py — redraws the water, coastline and depth-style contours of the home-page map (web/img/hero-map.svg)
over a much larger area than the visible frame, so very wide or tall windows still show a real coastline.
Same projection as the original drawing (station markers keep their positions). Water comes from web/bands.json
(the trip-check distance bands, 24 nm around the boat launch) and web/river.json.   Usage: python tools/make_hero_map.py"""
import json, math, os, re
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lat0, lat1 = 43.385, 43.515
k = math.cos(math.radians(43.45)); Wd = (lat1 - lat0) * 2 / k
lon0 = -70.36 - 1030 / 1440 * Wd; lon1 = lon0 + Wd
X0, X1, Y0, Y1 = -1100, 2700, -700, 1420                      # drawn area, in map units (the frame is 0–1440 × 0–720)
proj = lambda x, y: ((x - lon0) / (lon1 - lon0) * 1440, (lat1 - y) / (lat1 - lat0) * 720)
unproj = lambda px, py: (lon0 + px / 1440 * (lon1 - lon0), lat1 - py / 720 * (lat1 - lat0))
mk = lambda ring: [(p[1], p[0]) for p in ring]

polys = []
for band in json.load(open(os.path.join(ROOT, 'web', 'bands.json')))['bands']:
    for poly in band:
        try:
            P = Polygon(mk(poly[0]), [mk(h) for h in poly[1:]]); polys.append(P if P.is_valid else P.buffer(0))
        except Exception:
            pass
r = json.load(open(os.path.join(ROOT, 'web', 'river.json')))
for key in ('outer', 'inner'):
    for poly in r[key]:
        try:
            polys.append(Polygon(mk(poly) if isinstance(poly[0][0], (int, float)) else mk(poly[0])).buffer(0))
        except Exception:
            pass
(ax, ay), (bx, by) = unproj(X0, Y1), unproj(X1, Y0)
water = unary_union(polys).intersection(box(ax, ay, bx, by))


def path(geom, closed=True):
    out = []
    for g in (geom.geoms if hasattr(geom, 'geoms') else [geom]):
        if g.geom_type == 'Polygon':
            for ring in [g.exterior] + list(g.interiors):
                out.append('M' + ' L'.join(f'{x:.1f} {y:.1f}' for x, y in (proj(*c) for c in ring.coords)) + ('Z' if closed else ''))
        elif g.geom_type in ('LineString', 'LinearRing'):
            out.append('M' + ' L'.join(f'{x:.1f} {y:.1f}' for x, y in (proj(*c) for c in g.coords)))
        elif hasattr(g, 'geoms'):
            out.append(path(g, closed))
    return ''.join(out)


W = path(water.simplify(0.0002))
cont = []
for d in [0.002, 0.005, 0.009, 0.014, 0.020, 0.027, 0.035]:
    g = water.buffer(-d, join_style=1).simplify(0.0004)
    if not g.is_empty:
        cont.append(path(g.boundary, False))

f = os.path.join(ROOT, 'web', 'img', 'hero-map.svg')
s = open(f, encoding='utf-8').read()
s = re.sub(r'<path d="[^"]*" fill="#86CFE3" fill-rule="evenodd"/>', lambda m: f'<path d="{W}" fill="#86CFE3" fill-rule="evenodd"/>', s, count=1)
s = re.sub(r'<path d="[^"]*" fill="none" stroke="#525D63" stroke-width="1.4"/>', lambda m: f'<path d="{W}" fill="none" stroke="#525D63" stroke-width="1.4"/>', s, count=1)
cp = re.compile(r'<path d="[^"]*" fill="none" stroke="#3F7F96" stroke-width="[\d.]+" opacity="[\d.]+"/>')
ms = list(cp.finditer(s))
allc = ''.join(f'<path d="{d}" fill="none" stroke="#3F7F96" stroke-width="{1 if i % 2 == 0 else .75}" opacity="{.5 if i % 2 == 0 else .3}"/>' for i, d in enumerate(cont))
s = s[:ms[0].start()] + allc + s[ms[-1].end():]
open(f, 'w', encoding='utf-8').write(s)
print(f'water {len(W):,} chars, {len(cont)} contours, frame x {X0}..{X1}, y {Y0}..{Y1}')
