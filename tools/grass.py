"""Swap the spiky grass blades in the instrument drawings for a calmer style, and give the islands a green top."""
import re, random, math
GR = ('7CC66B', '55A956', 'B6E08A')
BLADE = re.compile(r'<path d="M ?(-?[\d.]+) ([\d.]+) [QCqc][^"V]*"[^>]*fill="#(?:%s)"(?![^>]*opacity)[^>]*/>' % '|'.join(GR))
DARK, MID, LIGHT = '#5FA552', '#7DBF63', '#A6D57E'

def cub(p0, p1, p2, p3, n=200):
    return [tuple((1-t)**3*a + 3*(1-t)**2*t*b + 3*(1-t)*t*t*c + t**3*d for a, b, c, d in zip(p0, p1, p2, p3)) for t in [i/n for i in range(n+1)]]

def rows(bases, gap=14):
    """Group blade roots into runs along the ground."""
    bases = sorted(bases); out = []; cur = [bases[0]]
    for p in bases[1:]:
        if p[0] - cur[-1][0] > gap or abs(p[1] - cur[-1][1]) > 4: out.append(cur); cur = [p]
        else: cur.append(p)
    out.append(cur); return out

def yat(run, x):
    pts = sorted(run)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1: return y0 + (y1 - y0) * ((x - x0) / (x1 - x0) if x1 > x0 else 0)
    return pts[0][1] if x < pts[0][0] else pts[-1][1]

def tufts(runs, seed=3, scale=1.0):
    """A: small soft tufts of three round-tipped blades, spaced out."""
    rg = random.Random(seed); o = []
    for run in runs:
        x0, x1 = run[0][0], run[-1][0]; x = x0 + rg.uniform(0, 4)
        while x <= x1 + .1:
            y = yat(run, x) + .6; h = rg.uniform(4, 6.5) * scale; col = rg.choice([DARK, MID, MID])
            for dx, lean, hh in [(-1.4, -2.2, .75), (0, .3, 1), (1.4, 2.4, .8)]:
                o.append(f'<path d="M{x+dx:.1f} {y:.1f} q{lean*.3:.1f} {-h*hh*.6:.1f} {lean:.1f} {-h*hh:.1f}" stroke="{col}" stroke-width="1.5" stroke-linecap="round" fill="none"/>')
            x += rg.uniform(9, 15)
    return ''.join(o)

def scallop(runs, seed=3, scale=1.0):
    """B: a soft green band with a rounded, bumpy top: no single blades."""
    rg = random.Random(seed); o = []
    for col, lift, r0 in [(DARK, 2.2, 2.6), (MID, 0, 2.2)]:
        for run in runs:
            x0, x1 = run[0][0] - 2, run[-1][0] + 2
            d = f'M{x0:.1f} {yat(run, x0) + 2:.1f} '; x = x0
            while x < x1:
                r = rg.uniform(r0, r0 + 1.6) * scale; nx = min(x + 2 * r, x1)
                d += f'A{r:.1f} {r*.9:.1f} 0 0 1 {nx:.1f} {yat(run, nx) - lift + .4:.1f} '
                x = nx
            d += f'L{x1:.1f} {yat(run, x1) + 2:.1f}Z'
            o.append(f'<path d="{d}" fill="{col}"/>')
    return ''.join(o)

def strokes(runs, seed=3, scale=1.0):
    """C: an even row of smooth, round-ended blades in two greens."""
    rg = random.Random(seed); o = []
    for run in runs:
        x = run[0][0]
        while x <= run[-1][0] + .1:
            y = yat(run, x) + .6; h = rg.uniform(4.5, 7) * scale; lean = rg.uniform(-1.6, 1.6)
            o.append(f'<path d="M{x:.1f} {y:.1f} q{lean*.2:.1f} {-h*.6:.1f} {lean:.1f} {-h:.1f}" stroke="{rg.choice([DARK, MID, LIGHT])}" stroke-width="1.3" stroke-linecap="round" fill="none"/>')
            x += rg.uniform(3, 4.6)
    return ''.join(o)

FRONT, BACK = '#86C46B', '#6AAE58'
SHADES = ['#5E9F50', '#6AAE58', '#79BC62', '#86C46B', '#97CE76', '#A8D883']

def _pieces(run, rg, lift, scale, shades, gap, tuft_p, amp):
    """One row of overlapping clumps and tufts, rooted `lift` above the ground line."""
    o = []; x0, x1 = run[0][0], run[-1][0]; x = x0 + rg.uniform(0, 3); last = None
    while x < x1:
        a = amp(x)
        if a <= .08: x += 1; continue
        col = rg.choice([c for c in shades if c != last]); last = col
        if rg.random() < tuft_p and a > .95:
            w = 7 * scale; h = rg.uniform(5, 7.5) * scale * a
            g = max(yat(run, x), yat(run, x + w)) - lift * a      # root on the lower side, and only as high as the bed is there
            tips = [(x + 1 + rg.uniform(-1.6, -.4), g - h * .8), (x + w / 2, g - h), (x + w - 1 + rg.uniform(.4, 1.6), g - h * .75)]
            feet = [x + w * .3, x + w * .62, x + w]; prev = x; d = f'M{x:.1f} {g:.1f} '
            for (tx, ty), fx in zip(tips, feet):
                d += f'Q{prev + (tx - prev) * .35:.1f} {g - (g - ty) * .55:.1f} {tx:.1f} {ty:.1f} Q{fx - (fx - tx) * .4:.1f} {g - (g - ty) * .45:.1f} {fx:.1f} {g - 1.5:.1f} '
                prev = fx
            o.append(f'<path d="{d}L{x + w:.1f} {g:.1f}Z" fill="{col}"/>')
            vein = SHADES[max(SHADES.index(col) - 2, 0)]
            for (tx, ty), fx in zip(tips, feet):
                o.append(f'<path d="M{fx - w * .17:.1f} {g - 1:.1f} Q{(fx - w * .17 + tx) / 2:.1f} {(g + ty) / 2 + .6:.1f} {tx:.1f} {ty + 1.2:.1f}" stroke="{vein}" stroke-width=".55" stroke-linecap="round" fill="none"/>')
            x += w * rg.uniform(.9, 1.6) * gap
        else:
            r = rg.uniform(2.3, 3.8) * scale * (.45 + .55 * a); w = 2 * r
            g = max(yat(run, x), yat(run, x + w)) - lift * a
            top = g - r * rg.uniform(.9, 1.4)
            o.append(f'<path d="M{x:.1f} {g:.1f} L{x:.1f} {top + r * .8:.1f} A{r:.1f} {r * .85:.1f} 0 0 1 {x + w:.1f} {top + r * .8:.1f} L{x + w:.1f} {g:.1f}Z" fill="{col}"/>')
            x += r * rg.uniform(1.1, 1.6) * gap
    return o

def turf(runs, seed=3, scale=1.2, front=FRONT, back=BACK):
    """The house grass, in three depths on one soft green bed that hugs the ground:
    a lighter, smaller back row, a middle row, and a darker, sparser front row.
    Everything stays on the bed (never below the ground line) and thins to nothing at the ends."""
    rg = random.Random(seed + 11); o = []
    for run in runs:
        x0, x1 = run[0][0], run[-1][0]
        def amp(x, x0=x0, x1=x1, run=run):
            if not x0 < x < x1: return 0
            slope = abs(yat(run, x + 2) - yat(run, x - 2)) / 4        # steep sides of an island get little or no grass,
            return min(1, (x - x0) / 9, (x1 - x) / 9) ** .7 * max(0, 1 - slope / .55)   # so nothing sticks out past the edge
        # the bed: a soft strip along the ground that every piece grows out of
        xs = [x0 + k for k in range(int(x1 - x0) + 1)] + [x1]
        top = ' L'.join(f'{x:.1f} {yat(run, x) - 3.2 * amp(x):.1f}' for x in xs)
        bot = ' L'.join(f'{x:.1f} {yat(run, x) + .6:.1f}' for x in reversed(xs))
        o.append(f'<path d="M{top} L{bot}Z" fill="{SHADES[2]}"/>')
        o += _pieces(run, rg, 3.0, scale * .8, SHADES[3:], 2.9, .25, amp)     # back
        o += _pieces(run, rg, 1.6, scale * .95, SHADES[1:5], 2.2, .3, amp)    # middle
        o += _pieces(run, rg, .2, scale, SHADES[:4], 3.0, .35, amp)           # front
    return ''.join(o)

def scatter(region, x0, x1, n, seed=21, scale=1.05):
    """A few small tufts and clumps dotted over a green area (and in front of the instrument),
    nearer ones lower, bigger and darker. region(x) gives the (top, bottom) of the green at x."""
    rg = random.Random(seed); o = []; pts = []
    for k in range(n):
        x = x0 + (x1 - x0) * (k + rg.uniform(.15, .85)) / n
        top, bot = region(x)
        if bot - top < 4: continue
        u = rg.uniform(.25, .95); g = top + (bot - top) * u
        w = 9 * scale * (.7 + .5 * u); t2, b2 = region(x + w)
        if not (t2 + 3 <= g <= b2 and top + 3 <= g): continue   # the whole piece must sit on the green
        pts.append((g, x, u))
    for g, x, u in sorted(pts):                         # far to near
        sc = scale * (.7 + .5 * u)
        sh = ['#5E9F50', '#6AAE58', '#79BC62'] if u > .5 else ['#6AAE58', '#79BC62', '#97CE76']   # never the green it sits on
        run = [(x, g), (x + 9 * sc, g)]
        o += _pieces(run, rg, 0, sc, sh, 1.3, .75, lambda _x: 1)
    return ''.join(o)


mixed = turf


STYLES = {'A': tufts, 'B': scallop, 'C': strokes, 'M': mixed}

def regrass(svg, style, extra_runs=None):
    bases = [(float(a), float(b)) for a, b in BLADE.findall(svg)]
    runs = rows(bases) if bases else []
    if extra_runs is not None: runs = extra_runs
    first = BLADE.search(svg)
    svg2 = BLADE.sub('', svg)
    new = STYLES[style](runs) if runs else ''
    pos = first.start() if first else None
    return svg2[:pos] + new + svg2[pos:] if pos is not None else svg2, runs

def green_cap(top_pts, x0, x1, depth=5, col=FRONT, seed=4):
    """A green top on an island: follows its top edge, with a soft wavy lower edge that thins out at both ends."""
    rg = random.Random(seed)
    pts = [p for p in top_pts if x0 <= p[0] <= x1]
    pts = pts[::4] + [pts[-1]]
    lower = []
    for x, y in reversed(pts):
        t = (x - x0) / (x1 - x0); taper = (4 * t * (1 - t)) ** .6
        lower.append((x, y + depth * taper * (1 + .06 * math.sin(x * .09 + seed))))
    d = 'M' + ' L'.join(f'{x:.1f} {y - .4:.1f}' for x, y in pts) + ' L' + ' L'.join(f'{x:.1f} {y:.1f}' for x, y in lower) + 'Z'
    return f'<path d="{d}" fill="{col}"/>'
