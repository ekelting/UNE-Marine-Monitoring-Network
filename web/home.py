"""
home.py — builds the network home page (site/index.html) in the Coastal modern design.

The page is static HTML; every live number on it (the headline box, the trip-check pill, the
reading pill on each station photo) is filled in the visitor's browser from each station's
data/latest.json, so it is always current even between hourly builds.
Usage: python web/home.py --out site
"""
import argparse
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'shared'))
import theme  # noqa: E402

# the places on the home page, with the reading chosen for each photo's pill
PLACES = [('camp-ellis', 'camp-ellis', 'hs_m', 'wave height', 'len', 'Waves, the Fathom buoy, and the jetty gauges'),
          ('wood-island', 'wood-island', 'water_temp_c', 'water', 'temp', 'Water quality, mouth of the bay'),
          ('jordan-point', 'jordan-point', 'sal_psu', 'salinity', 'psu', 'Water quality, Saco River Estuary'),
          ('old-orchard-beach', 'old-orchard-beach', 'water_temp_c', 'water', 'temp', 'Water-quality buoy and the West Grand marsh'),
          ('goose-rocks-beach', 'goose-rocks-beach', 'water_temp_c', 'water', 'temp', 'Water quality off the beach'),
          ('ram-island', 'ram-island', 'wind_ms', 'wind', 'wind', 'Weather, the wave radar, and the seismometer'),
          ('une-363-woods', 'une-363-woods', 'air_temp_c', 'air', 'temp', 'Weather and soil in the woods'),
          ('biddeford-pool', 'biddeford-pool-marsh', 'water_level_m', 'marsh level', 'len', 'Waves, the marsh, and Great Pond')]
PLACES.sort(key=lambda p: next((x['name'] for x in theme.buoys() if x['slug'] == p[0]), p[0]).lower())   # alphabetical on the page


INSTR = [('wave', 'Wave buoy'), ('wq', 'Water-quality buoy'), ('wx', 'Weather station'), ('marsh', 'Marsh &amp; pond station'), ('radar', 'Wave radar'), ('gauge', 'Jetty wave gauges'), ('seis', 'Seismometer')]


def card(slug, src, key, lbl, kind, detail):
    b = next((x for x in theme.buoys() if x['slug'] == slug), {'slug': slug, 'name': slug})
    c = theme.station_card(b, './', detail)
    return re.sub(r'data-live="[^"]*" data-lbl="[^"]*"', f'data-live="{src}|{key}|{kind}|./" data-lbl="{lbl}"', c, count=1)


def hero_map():
    svg = open(os.path.join(HERE, 'img', 'hero-map.svg'), encoding='utf-8').read()
    svg = svg.replace(' xmlns="http://www.w3.org/2000/svg"', '', 1)
    # land color and dots reach past the drawn map, for very wide or tall windows
    svg = svg.replace('<rect width="1440" height="720" fill="#F6F5F0"/>', '<rect x="-3000" y="-2000" width="4900" height="4720" fill="#ECE9E1"/>', 1)   # land: a few shades warmer than the page off-white
    svg = svg.replace('<rect width="1440" height="720" fill="url(#dots)"/>', '<rect x="-3000" y="-2000" width="4900" height="4720" fill="url(#dots)"/>', 1)
    svg = svg.replace('style="position:absolute;inset:0;width:100%;height:100%"', 'id="heromap" preserveAspectRatio="xMidYMid meet"', 1)
    svg = svg.replace('aria-label="Map of the Saco Bay coastline with each instrument marked and its latest reading"',
                      'aria-label="Map of the Saco Bay coastline with each instrument marked. Select one to open its page."')
    # station labels as pills (rounded ends, a little wider so the text clears the curve)
    def pill(m):
        x, w = float(m.group(1)), float(m.group(2))
        return f'<rect x="{x - 4:g}" y="{m.group(3)}" width="{w + 8:g}" height="26" rx="13" fill="#F6F5F0"'
    svg = re.sub(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="26" rx="0" fill="#F6F5F0"',
                 lambda m: pill(type('M', (), {'group': lambda self, i: [None, m.group(1), m.group(3), m.group(2)][i]})()), svg)
    names = {b['name']: b['slug'] for b in theme.buoys()}
    names['Ram Island'] = 'ram-island'
    for name, slug in sorted(names.items(), key=lambda x: -len(x[0])):
        pat = re.compile(r'(<g><rect[^>]*/><text[^>]*>' + re.escape(html.escape(name)) + r'</text></g><g transform="translate\([^)]*\)">'
                         r'<circle[^>]*/><g transform="translate\(-12 -12\)">.*?</g></g>)', re.S)
        svg = pat.sub(lambda m: f'<a href="./{slug}/" class="mk">{m.group(1)}</a>', svg, count=1)
    # Ram Island has two instruments on one spot: the label and the weather station (drawn a little off to the side)
    # link to the weather station; the wave radar's marker, on top, links to the radar
    svg = re.sub(r'(<g transform="translate\(1044\.8 265\.1\)"><circle[^>]*/><g transform="translate\(-12 -12\)">.*?</g></g>)',
                 lambda m: f'<a href="./ram-island-radar/" class="mk">{m.group(1)}</a>', svg, count=1, flags=re.S)
    # the seismometer (beside the radar) and the jetty wave gauges link to their own pages
    for xy, slug in (('1024\\.8 278\\.1', 'ram-island-seismometer'), ('976\\.1 288\\.6', 'camp-ellis-jetty-gauges')):
        svg = re.sub(r'(<g transform="translate\(' + xy + r'\)"><title>.*?</title><circle[^>]*/><g transform="translate\(-12 -12\)">.*?</g></g>)',
                     lambda m, slug=slug: f'<a href="./{slug}/" class="mk">{m.group(1)}</a>', svg, count=1, flags=re.S)
    # Old Orchard Beach: the label and the water-quality buoy link to the buoy; the marsh station's marker beside it links to the marsh
    svg = re.sub(r'(<g transform="translate\(916\.9 73\.7\)"><circle[^>]*/><g transform="translate\(-12 -12\)">.*?</g></g>)',
                 lambda m: f'<a href="./old-orchard-beach-marsh/" class="mk">{m.group(1)}</a>', svg, count=1, flags=re.S)
    return svg


def _flood_decades():
    """Average days a year Portland's water reached 12 ft (MLLW), by decade, from NOAA's daily highs (as in the analyses)."""
    import pandas as pd
    p = os.path.join(HERE, '..', 'analysis', 'ext', 'portland_daymax.csv')
    try:
        d = pd.read_csv(p, parse_dates=['date']).set_index('date').max_m
    except Exception:
        return None
    thr = 12 * 0.3048
    g = d.groupby(d.index.year); n = g.count(); days = g.apply(lambda x: int((x >= thr).sum()))
    yrs = days[n >= 330]
    dec = yrs.groupby((yrs.index // 10) * 10).mean()
    first = yrs[yrs.index < 1950].mean(); last = yrs[yrs.index >= yrs.index.max() - 9].mean()
    return dict(dec=[(int(k), float(v)) for k, v in dec.items()], first=float(first), last=float(last))


def _sea_anomaly():
    """Past year's sea temperature at NOAA buoy 44007 against the 1991–2020 normal (as in the analyses)."""
    import numpy as np, pandas as pd
    try:
        sys.path.insert(0, os.path.join(HERE, '..', 'analysis'))
        from compute import doy_window_stats
        d = pd.read_csv(os.path.join(HERE, '..', 'analysis', 'ext', 'ndbc44007_daily.csv')); d.index = pd.to_datetime(d.date); w = d.wtmp_c
        cl = doy_window_stats(w, (1991, 2020), 5, 31, {'clim': np.mean})
        end = w.dropna().index.max(); cur = w[w.index > end - pd.Timedelta(days=365)]
        an = pd.Series(cur.values - cl['clim'].loc[cur.index.dayofyear].values, index=cur.index)
        ma = an.resample('ME').mean().dropna()
        return dict(mean=float(np.nanmean(an)), months=[(k.strftime('%b'), float(v)) for k, v in ma.items()][-12:])
    except Exception:
        return None


def _river_series(out):
    """Last five months of daily salinity at Wood Island and Old Orchard Beach, with Saco River flow (USGS Cornish)."""
    import pandas as pd
    try:
        rd = lambda s: pd.read_csv(os.path.join(out, s, 'data', 'daily.csv'), parse_dates=['date']).set_index('date').sal_psu_mean
        q = pd.read_csv(os.path.join(HERE, '..', 'analysis', 'ext', 'saco_daily.csv'), parse_dates=['date']).set_index('date').q_cfs
        j = pd.concat([rd('wood-island').rename('wi'), rd('old-orchard-beach').rename('fb'), q.rename('q')], axis=1, sort=True).dropna(subset=['wi', 'fb'])
        j = j[j.index >= j.index.max() - pd.Timedelta(days=150)]
        return j if len(j) > 20 else None
    except Exception:
        return None


def _stripes():
    """Yearly mean sea temperature at NOAA buoy 44007 since 1990 (years with 330+ days)."""
    import pandas as pd
    try:
        d = pd.read_csv(os.path.join(HERE, '..', 'analysis', 'ext', 'ndbc44007_daily.csv')); d.index = pd.to_datetime(d.date)
        ya = d.wtmp_c.groupby(d.index.year).agg(['mean', 'count']); ya = ya[ya['count'] > 330]['mean']
        return ya[ya.index >= 1990]
    except Exception:
        return None


def _seabed(out):
    """Hours waves stir fine sand at the Camp Ellis buoy over the past year (same method as the analyses):
    the share of each season's hours, and each month's share of all the hours the sand moved."""
    import numpy as np, pandas as pd
    try:
        sys.path.insert(0, os.path.join(HERE, '..', 'analysis'))
        import compute
        C = compute.Ctx(out); d = compute.waves_ce(C); g = compute.g
        D50, s, nu, h = 0.0002, 2.65, 1.36e-6, 11.3 + 1.4
        Hs, T = d.hs.values, d.tp.values; k = compute.kvec(T, np.full(len(T), h))
        ub = np.pi * Hs / (T * np.sinh(k * h)); A = ub * T / (2 * np.pi)
        Ds = D50 * (g * (s - 1) / nu ** 2) ** (1 / 3); thcr = 0.3 / (1 + 1.2 * Ds) + 0.055 * (1 - np.exp(-0.02 * Ds))
        fw = 1.39 * (A / (2.5 * D50 / 30)) ** -0.52
        th = pd.Series(0.5 * fw * ub ** 2 / ((s - 1) * g * D50), index=d.index).dropna()
        th = th[th.index > th.index.max() - pd.Timedelta(days=365)]
        mv = th > thcr
        season = lambda m: 'Winter' if m in (12, 1, 2) else 'Spring' if m in (3, 4, 5) else 'Summer' if m in (6, 7, 8) else 'Fall'
        ss = pd.Series([season(m) for m in th.index.month], index=th.index)
        within = {k: float(mv[ss == k].mean() * 100) for k in ('Winter', 'Spring', 'Summer', 'Fall')}
        bym = th[mv].groupby(th[mv].index.month).size().reindex(range(1, 13), fill_value=0)
        share = [(m, float(bym[m] / max(1, bym.sum()) * 100)) for m in (12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)]
        return dict(within=within, share=share)
    except Exception:
        return None


def finds_band(out):
    """'What the data show': the deep-ocean band whose wave rises over the bottom of the map."""
    T = 'font-family="Figtree,system-ui,sans-serif"'
    W = 'fill="#FFFFFF" font-weight="700"'
    rj = _river_series(out)
    if rj is not None:
        n = len(rj); xs = [220 * i / (n - 1) for i in range(n)]
        lo = min(rj.wi.min(), rj.fb.min()) - .3; hi = max(rj.wi.max(), rj.fb.max()) + .3
        Y = lambda v: 54 - (v - lo) / (hi - lo) * 38
        qq = rj.q.fillna(0); qmax = max(qq.max(), 1)
        area = 'M0 58 ' + ' '.join(f'L{x:.1f} {58 - 16 * v / qmax:.1f}' for x, v in zip(xs, qq)) + ' L220 58Z'
        line = lambda col, ser: '<path d="M' + ' L'.join(f'{x:.1f} {Y(v):.1f}' for x, v in zip(xs, ser)) + f'" fill="none" stroke="{col}" stroke-width="1.8" stroke-linejoin="round"/>'
        river = (f'<svg class="mini" viewBox="0 0 220 70" {T} role="img" aria-label="Salinity at Wood Island and Old Orchard Beach over the last five months, with Saco River flow">'
                 f'<text x="0" y="8" font-size="10" fill="#AFC3D6">salinity</text>'
                 f'<text x="220" y="8" font-size="9.5" font-weight="700" text-anchor="end"><tspan fill="#F9A08A">Wood Island</tspan><tspan fill="#8FD3F5" dx="6">Old Orchard Beach</tspan></text>'
                 f'<path d="{area}" fill="#2C6A9A" opacity=".6"/>{line("#0096D6", rj.fb)}{line("#F26649", rj.wi)}'
                 f'<text x="2" y="68" font-size="9" fill="#AFC3D6">Saco River flow, last 5 months</text></svg>')
    else:
        river = ''
    sa = _sea_anomaly()
    if sa:
        ya = _stripes()
        if ya is not None and len(ya) > 5:
            c = ya - ya.mean(); mm = max(abs(c.max()), abs(c.min())) or 1; bw = 220 / len(ya)
            def col(v):
                t = v / mm
                if t >= 0: return f'rgb({int(255-40*t)},{int(240-130*t)},{int(220-180*t)})'
                t = -t; return f'rgb({int(230-150*t)},{int(240-90*t)},{int(250-30*t)})'
            st = ''.join(f'<rect x="{i*bw:.2f}" y="16" width="{bw+.3:.2f}" height="38" fill="{col(v)}"><title>{y}</title></rect>' for i, (y, v) in enumerate(c.items()))
            warm = (f'<svg class="mini" viewBox="0 0 220 66" {T} role="img" aria-label="Warming stripes: yearly sea temperature at NOAA buoy 44007, {ya.index[0]} to {ya.index[-1]}">'
                    f'<text x="0" y="9" font-size="10" fill="#AFC3D6">warming stripes: one per year</text>{st}'
                    f'<text x="0" y="65" font-size="9" fill="#AFC3D6">{ya.index[0]}</text><text x="220" y="65" font-size="9" fill="#AFC3D6" text-anchor="end">{ya.index[-1]}</text></svg>')
        else:
            warm = ''
        warm_n = theme.uv(sa['mean'], 'dtemp', 1, 1, f'{sa["mean"]*9/5:.1f} °F')
    else:
        warm, warm_n = '', 'Warmer'
    sbd = _seabed(out)
    SH = {12: '#7FCBEF', 1: '#0096D6', 2: '#006A9C', 3: '#C7EEE0', 4: '#8FD9BF', 5: '#4FB494', 6: '#FFE9A3', 7: '#FFD866', 8: '#E6B422',
          9: '#FCC6B6', 10: '#F9A08A', 11: '#E0735A'}
    MN = ['', 'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
    if sbd:
        x = 0; rects = ''; spans = {}
        for m, v in sbd['share']:
            w = 220 * v / 100
            if w > 0: rects += f'<rect x="{x:.2f}" y="18" width="{w:.2f}" height="22" fill="{SH[m]}"><title>{MN[m]}: {v:.0f}% of the hours the sand moved</title></rect>'
            sname = 'Winter' if m in (12, 1, 2) else 'Spring' if m in (3, 4, 5) else 'Summer' if m in (6, 7, 8) else 'Fall'
            a0, _ = spans.get(sname, (x, x)); spans[sname] = (a0, x + w); x += w
        labs = ''.join(f'<text x="{(p+q)/2:.1f}" y="53" font-size="9.5" fill="#AFC3D6" text-anchor="middle">{k}</text>' for k, (p, q) in spans.items())
        seabed = (f'<svg class="mini" viewBox="0 0 220 60" {T} role="img" aria-label="When the sand moved at Camp Ellis this year, by month and season">'
                  f'<text x="0" y="9" font-size="10" fill="#AFC3D6">when the sand moved this year</text>{rects}{labs}</svg>')
        win, summ = sbd['within']['Winter'], sbd['within']['Summer']
    else:
        seabed, win, summ = '', 22, 4
    fl = _flood_decades()
    if fl:
        dec = fl['dec']; mx = max(v for _, v in dec) or 1; bw = 220 / len(dec)
        bars = ''.join(f'<rect x="{i*bw+2:.1f}" y="{52-40*v/mx:.1f}" width="{bw-4:.1f}" height="{max(1,40*v/mx):.1f}" rx="2" fill="{"#8FD9BF" if y >= 2010 else "#4F8F86"}"/>' for i, (y, v) in enumerate(dec))
        labs = f'<text x="0" y="63" font-size="9" fill="#AFC3D6">{dec[0][0]}s</text><text x="220" y="63" font-size="9" fill="#AFC3D6" text-anchor="end">{dec[-1][0]}s</text>'
        sea = (f'<svg class="mini" viewBox="0 0 220 66" {T} role="img" aria-label="Days a year Portland reached 12 feet, by decade, {dec[0][0]}s to {dec[-1][0]}s">'
               f'<text x="0" y="8" font-size="10" fill="#AFC3D6">days a year at 12 ft, by decade</text>{bars}{labs}</svg>')
        ratio = fl['last'] / fl['first'] if fl['first'] > 0 else 0
        sea_n, sea_u = (f'{ratio:.0f}×', 'as often') if ratio >= 2 else (f'{fl["last"]:.0f}', 'days a year')
        sea_a = (f'Before 1950 Portland’s water reached 12 ft, where low wharves flood, on under {max(1, round(fl["first"]))} day a year. '
                 f'The last ten years averaged about {fl["last"]:.0f}.')
    else:
        sea, sea_n, sea_u = '', '12', 'ft'
        sea_a = 'Count the days each year Portland’s water reached 12 ft, the level where low wharves start to flood, back to 1912.'
    try:        # how much fresher Wood Island is when the river runs high (same numbers as the analysis card)
        sys.path.insert(0, os.path.join(HERE, '..', 'analysis'))
        import compute
        rb = {b['n']: b for b in compute.reach_stats(out)[3]}; wi, oo = rb['Wood Island']['d'], rb['Old Orchard Beach']['d']
        rv = (f'{abs(wi):.1f}', 'PSU fresher' if wi < 0 else 'PSU saltier', f'When the river runs high, Wood Island is typically {abs(wi):.1f} PSU {"fresher" if wi < 0 else "saltier"} than when it runs low. '
              + ('Old Orchard Beach, north of the river mouth, barely changes.' if abs(oo) < 1 else f'Old Orchard Beach changes by {abs(oo):.1f} PSU.'))
    except Exception:
        rv = ('', 'Wood Island freshens', 'When the river runs high, Wood Island gets fresher.')
    FULL = dict(Jan='January', Feb='February', Mar='March', Apr='April', May='May', Jun='June', Jul='July', Aug='August', Sep='September', Oct='October', Nov='November', Dec='December')
    if sa:
        w_ = sa['mean'] >= 0; far = (max if w_ else min)(sa['months'], key=lambda kv: kv[1])[0]
        sea_say, sea_w = f'Over the past year the sea off Portland ran {"warmer" if w_ else "cooler"} than its 1991–2020 normal, most of all in {FULL.get(far, far)}.', 'warmer' if w_ else 'cooler'
        warm_n = theme.uv(abs(sa['mean']), 'dtemp', 1, 1, f'{abs(sa["mean"])*9/5:.1f} °F')
    else:
        sea_say, sea_w = 'How the sea off Portland compares with its 1991–2020 normal.', ''
    cards = [('#F9A08A', 'RIVER AND BAY', rv[0], rv[1], 'Does the Saco reach the beaches?', river, rv[2], './analysis/#a-does-the-saco-river-reach-the-beaches'),
             ('#FFD866', 'WARMING SEA', warm_n, sea_w, 'Was the sea warmer than normal?', warm,
              sea_say, './analysis/#a-was-the-sea-warmer-than-normal'),
             ('#8FD3F5', 'SAND AND SEABED', f'{win:.0f}%', 'of winter hours', 'When does the seabed move?', seabed,
              f'Winter waves stir the sand on the bottom at the Camp Ellis buoy about {win:.0f}% of the time; in summer, {summ:.0f}%.', './analysis/#a-when-does-the-seabed-move'),
             ('#8FD9BF', 'SEA LEVEL', sea_n, sea_u, 'Is flooding becoming routine?', sea, sea_a, './analysis/#a-flooding-is-becoming-routine')]
    cc = ''.join(f'<a class="fcard" href="{href}"><span class="k" style="color:{col}">{k}</span><span class="n" style="color:{col}">{n}'
                 + (f'<small>{u}</small>' if u else '') + f'</span><span class="q">{q}</span>{svg}<span class="a">{a}</span><span class="go">Read the analysis →</span></a>'
                 for col, k, n, u, q, svg, a, href in cards)
    wave = ('<svg class="wv" viewBox="0 0 1440 132" preserveAspectRatio="none" aria-hidden="true">'
            '<path d="M0 66 C180 14 360 14 540 66 S900 118 1080 66 S1320 24 1440 50 V132 H0Z" fill="#0097A0"/>'
            '<path d="M0 80 C180 28 360 28 540 80 S900 132 1080 80 S1320 38 1440 64 V132 H0Z" fill="#0B2A4A"/></svg>')
    return (f'<section class="finds pad" aria-labelledby="finds-h">{wave}<div class="deep"></div><div class="inner" style="max-width:1440px">'
            '<div style="display:flex;align-items:baseline;gap:18px;flex-wrap:wrap"><h2 id="finds-h">What the data show</h2>'
            '<span class="fsub">Questions about our coast answered with UNE instruments</span></div>'
            f'<div class="car"><div class="fgrid">{cc}</div><div class="carnav"><button class="p" aria-label="Previous finding">‹</button><span class="cd"></span><button class="n" aria-label="Next finding">›</button></div></div>'
            '<div class="flinks"><a href="./analysis/">Connecting the Data →</a></div>'
            '</div></section>')


def _uri(svg):
    return 'data:image/svg+xml;utf8,' + svg.replace('#', '%23').replace('"', "'")


def _contours(col, op, w=600, h=300):
    """A seamless tile of soft depth contour lines, like the sea floor on the home map. The wiggles use whole
    numbers of waves per tile and the lines are evenly spaced, so neighboring tiles join with no seams."""
    import math
    paths = ''
    n = 9
    for k in range(n):
        y0 = (k + .5) * h / n
        ph1, ph2 = k * .7, k * 1.3
        pts = ' '.join(f'L{x} {y0 + 9 * math.sin(2 * math.pi * x / w + ph1) + 6 * math.sin(2 * math.pi * 3 * x / w + ph2):.2f}'
                       for x in range(0, w + 1, 10))
        paths += f'<path d="M0 {y0 + 9 * math.sin(ph1) + 6 * math.sin(ph2):.2f} {pts}" fill="none" stroke="{col}" stroke-opacity="{op}" stroke-width="1.3"/>'
    return _uri(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{paths}</svg>')


def map_bands_css():
    """The home page bands borrow the map's look: the storybook band in the map's aqua, the findings in matte deep blue
    with faint contours, the stations on the map's light water with contours, Meet the instruments on its dotted land.
    Waves join each band; every edge sits inside the lower band so it never covers the cards above."""
    curve = 'M0 14 C120 0 240 0 360 12 S600 28 720 12 S960 -2 1080 10 S1320 26 1440 8'
    # the band's picture runs right up to the top of the wave edge: a mask cuts it to the wave shape,
    # and a teal crest line is drawn over it along the wave
    edge_mask = _uri(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -2 1440 42" preserveAspectRatio="none"><path d="{curve} V40 H0Z" fill="#000"/></svg>')
    edge_top = _uri(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -2 1440 42" preserveAspectRatio="none">'
                    f'<path d="{curve}" transform="translate(0 4)" fill="none" stroke="#0097A0" stroke-width="7" vector-effect="non-scaling-stroke"/></svg>')
    teal_navy = _uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 90" preserveAspectRatio="none">'
                     '<path d="M0 40 C180 6 360 6 540 40 S900 74 1080 40 S1320 12 1440 30 V90 H0Z" fill="#0097A0"/>'
                     '<path d="M0 54 C180 20 360 20 540 54 S900 88 1080 54 S1320 26 1440 44 V90 H0Z" fill="#0B2A4A"/></svg>')
    navy_teal = _uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 70" preserveAspectRatio="none">'
                     '<path d="M0 0 H1440 V42 C1320 62 1080 70 900 52 S540 22 360 42 S120 68 0 52Z" fill="#0097A0"/>'
                     '<path d="M0 0 H1440 V30 C1320 50 1080 58 900 40 S540 10 360 30 S120 56 0 40Z" fill="#0B2A4A"/></svg>')
    teal_land = _uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 60" preserveAspectRatio="none">'
                     '<path d="M0 0 H1440 V33 C1300 51 1100 55 900 39 S520 17 340 35 S100 53 0 41Z" fill="#0097A0"/>'
                     '<path d="M0 0 H1440 V22 C1300 40 1100 44 900 28 S520 6 340 24 S100 42 0 30Z" fill="#9fd6d8"/></svg>')
    return (f'.sbband{{background:transparent}}.sbband::before{{background-image:url("{edge_top}");filter:none}}'
            f'.sbband .art{{top:-32px;-webkit-mask:url("{edge_mask}") top/100% 34px no-repeat,linear-gradient(#000,#000) bottom/100% calc(100% - 33px) no-repeat;'
            f'mask:url("{edge_mask}") top/100% 34px no-repeat,linear-gradient(#000,#000) bottom/100% calc(100% - 33px) no-repeat}}'
            f'.sbband::after{{content:"";position:absolute;left:0;right:0;bottom:-1px;height:44px;background:url("{teal_navy}") center/100% 100% no-repeat;z-index:1}}'
            f'.finds.mid{{margin-top:0;padding-top:40px;background-color:#0B2A4A;background-image:url("{_contours("#8FD3F5", .07)}");background-size:600px 300px}}.finds.mid .wv,.finds.mid .deep{{display:none}}'
            f'.stband.deepest{{position:relative;background-color:#9fd6d8;background-image:url("{_contours("#0B6F78", .16)}");background-size:600px 300px;color:#173a4c;padding-top:96px}}'
            f'.stband.deepest::before{{content:"";position:absolute;left:0;right:0;top:-1px;height:64px;background:url("{navy_teal}") center/100% 100% no-repeat}}'
            '.stband.deepest .wv2{display:none}.stband.deepest .inner{position:relative}.stband.deepest h2{color:#173a4c}.stband.deepest .bandhead .sub{color:#2f5560!important}'
            '.stband.deepest .bandhead{border-color:#173a4c}.stband.deepest .cmpl{color:#173a4c;border-color:#173a4c}.stband.deepest .carnav{color:#173a4c}'
            '.stband.deepest .cards4>*{box-shadow:0 3px 0 rgba(23,58,76,.14),0 8px 18px rgba(23,58,76,.14)}body.fitbands .stband.deepest{padding-top:76px}'
            f'.meet.mapland{{position:relative;padding-top:88px}}.meet.mapland::before{{content:"";position:absolute;left:0;right:0;top:-1px;height:52px;background:url("{teal_land}") center/100% 100% no-repeat}}'
            '.meet.mapland .inner{position:relative}body.fitbands .meet.mapland{padding-top:88px}'
            '@media (max-width:760px){.stband.deepest{padding-top:72px}.meet.mapland{padding-top:64px}.stband.deepest::before{height:46px}.meet.mapland::before{height:38px}}')


def build(out, order='story-findings-stations'):
    stations = ''.join(card(*p) for p in PLACES)
    MAPCSS = map_bands_css()
    FINDS = finds_band(out)
    sys.path.insert(0, os.path.join(HERE, '..', 'analysis'))
    import story_cover
    BOOK = ('<section class="sbband" aria-labelledby="sb-h"><div class="art">' + story_cover.band_svg(sky=[(0, '#d8eeef'), (.6, '#e9f4f2'), (1, '#f6f5f0')], waves=('#0097A0', '#4FB3BA', '#8ECFD2')) + '</div>'
            '<div class="inner sbin"><div><div class="k">A Saco Bay storybook</div><h2 id="sb-h">Once Upon a Tide</h2>'
            '<p>A short picture book about our coast, told with moving pictures and our own instruments.</p></div>'
            '<a class="sbgo" href="./saco-bay/">Open the book →</a></div></section>')
    if order == 'story-findings-stations':
        # map, then the storybook, then the findings, then the stations: still a descent from sky into deep water
        TOP, AFTER = BOOK + FINDS.replace('<section class="finds pad"', '<section class="finds pad mid"', 1), ''
    elif order == 'story-first':
        TOP, AFTER = BOOK, FINDS.replace('<section class="finds pad"', '<section class="finds pad after"', 1)
    else:
        TOP, AFTER = FINDS + BOOK, ''
    deep = order == 'story-findings-stations'
    STCLS = ' deepest' if deep else ''
    STWAVE = ('<svg class="wv2" viewBox="0 0 1440 70" preserveAspectRatio="none" aria-hidden="true">'
              '<path d="M0 34 C180 6 360 6 540 34 S900 62 1080 34 S1320 12 1440 26 V70 H0Z" fill="#4a9dbd" opacity=".28"/>'
              '<path d="M0 46 C180 18 360 18 540 46 S900 74 1080 46 S1320 24 1440 38 V70 H0Z" fill="#0B2A4A"/></svg>') if deep else ''
    instr = ''
    for k, nm in INSTR:
        svg = open(os.path.join(HERE, 'img', f'instr-{k}.svg'), encoding='utf-8').read().replace(' xmlns="http://www.w3.org/2000/svg"', '', 1)
        if k == 'marsh':   # this card stands for both the salt marsh and the Great Pond stations
            svg = svg.replace('>air temp · humidity · pressure<', '>oxygen · salinity · weather<')
        svg = svg.replace('width="220" height="314"', 'width="100%"', 1)
        instr += f'<figure><div class="ic">{svg}</div></figure>'
    page = f"""<!doctype html>
<html lang="en"><head>{theme.head('Current Analysis: Saco Bay',
                                   'Live waves, weather and water quality from University of New England instruments in Saco Bay and southern Maine.')}
<link rel="stylesheet" href="./theme.css">
<script src="./tripcheck.js"></script>
<style>
.sbband{{position:relative;overflow:visible;background:#dff1f4;height:clamp(230px,19vw,300px)}}.sbband .art{{position:absolute;inset:0;overflow:hidden}}.sbband::before{{content:"";position:absolute;left:0;right:0;top:-32px;height:34px;z-index:4;background:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 -2 1440 42' preserveAspectRatio='none'><path d='M0 14 C120 0 240 0 360 12 S600 28 720 12 S960 -2 1080 10 S1320 26 1440 8 V40 H0Z' fill='%230097A0'/><path d='M0 24 C120 8 240 8 360 22 S600 38 720 22 S960 6 1080 20 S1320 36 1440 18 V40 H0Z' fill='%23c4e5ec'/></svg>") center/100% 100% no-repeat;filter:drop-shadow(0 -3px 3px rgba(23,58,76,.22));pointer-events:none}}.sbband .art svg{{width:100%;height:100%;display:block}}
.sbband .sbin{{position:relative;z-index:2;margin:0 auto;padding-inline:clamp(16px,3vw,40px);height:72%;display:flex;align-items:center;justify-content:space-between;gap:20px}}
.sbband .k{{font-weight:800;font-size:12.5px;letter-spacing:.22em;text-transform:uppercase;color:#00626A}}
.sbband h2{{font:800 clamp(30px,3.2vw,48px)/1 Figtree,system-ui,sans-serif;color:#173a4c;margin:6px 0 8px;letter-spacing:-.02em}}
.sbband p{{margin:0;font-size:16px;color:#2f4b59;max-width:460px}}
.sbgo{{flex:none;background:#0097A0;color:#fff!important;text-decoration:none;font-weight:800;font-size:16px;border-radius:999px;padding:12px 22px;box-shadow:0 3px 8px rgba(23,58,76,.2)}}.sbgo:hover{{background:#00717A}}
@media(max-width:640px){{.sbband{{height:auto}}.sbband .sbin{{height:auto;flex-direction:column;align-items:flex-start;padding-top:26px;padding-bottom:96px}}.sbband p{{font-size:15px}}}}
.hero{{position:relative;height:clamp(440px,40vw,640px);overflow:hidden;background:#F6F5F0}}
#heromap{{position:absolute;inset:0;width:100%;height:100%;display:block;background:linear-gradient(90deg,#ECE9E1 0 52%,#8ECFD2 52%)}}
.mzoom{{position:absolute;right:14px;bottom:14px;display:flex;flex-direction:column;gap:6px;z-index:3}}.mzoom button{{font:700 18px/1 Figtree,system-ui,sans-serif;min-width:36px;height:36px;padding:0 10px;border:0;border-radius:999px;background:#F6F5F0;color:#231F20;box-shadow:0 1px 4px rgba(35,31,32,.18);cursor:pointer}}.mzoom button:hover{{background:#fff}}.mzoom #mz-reset{{font-size:13px}}.mzoom button[hidden]{{display:none}}
#heromap{{-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}}#heromap a.mk{{cursor:pointer}}#heromap a.mk:hover circle,#heromap a.mk:focus circle{{stroke-width:6}}
.hbox{{position:absolute;left:clamp(16px,3vw,40px);top:28px;width:min(430px,calc(100% - 32px));background:rgba(246,245,240,.93);padding:16px 18px}}
.hbox .kick{{font-weight:700;font-size:13px;letter-spacing:.2em;color:var(--live,#0097A0);text-transform:uppercase}}
.hbox h1{{margin:6px 0 12px;font-weight:800;font-size:clamp(32px,3.3vw,50px);line-height:.98;letter-spacing:-.02em;color:var(--ink)}}
.hbox h1 span{{display:block;white-space:nowrap}}
.htide{{border-top:3px solid #525D63;padding:10px 14px 0;margin-top:2px}}
.htide .htop{{display:flex;justify-content:space-between;gap:8px;align-items:baseline}}
.htide .l{{font-weight:700;font-size:11.5px;letter-spacing:.1em;color:#525D63;text-transform:uppercase}}
.htide .tnow{{font-weight:800;font-size:15px;color:var(--ink)}}
#tide{{display:block;width:100%;height:78px;margin-top:4px;overflow:visible}}
.ttip{{position:absolute;background:var(--ink);color:#fff;font:700 12px Figtree,sans-serif;padding:4px 9px;border-radius:999px;white-space:nowrap;pointer-events:none}}
.tev{{cursor:pointer}}
.tnext{{font-size:13px;color:#525D63;margin-top:2px}}.tnext b{{color:var(--ink)}}
/* big monitors: the headline box grows with the screen so it fills the open land beside the map */
@media (min-width:1800px){{.hbox{{zoom:1.25;left:48px;top:36px}}}}
@media (min-width:2200px){{.hbox{{zoom:1.5}}}}
@media (min-width:2900px){{.hbox{{zoom:1.8}}}}
@media (min-width:761px) and (max-width:1000px){{.hbox{{width:min(400px,48%);padding:16px 18px}}.hbox h1{{font-size:clamp(30px,4.2vw,40px)}}.hcell .v{{font-size:clamp(22px,2.8vw,28px)}}}}
.hcells{{display:grid;grid-template-columns:repeat(6,minmax(0,1fr))}}.hcells .hcell{{grid-column:span 2}}.hcells .hcell.half{{grid-column:span 3}}
.hcell .nl-long{{}}@media (max-width:1080px){{.hcell .nl-long{{display:none}}}}
.hcell{{padding:10px 12px;border-top:3px solid #525D63;min-width:0}}
.hcell .v{{font-weight:800;font-size:clamp(22px,2vw,30px);line-height:1;color:var(--ink);white-space:nowrap}}
.hcell .l{{font-weight:700;font-size:11.5px;letter-spacing:.1em;color:#525D63;margin-top:6px;text-transform:uppercase}}
.hcell a{{text-decoration:none}}
.trip{{display:inline-block;font-weight:800;font-size:clamp(16px,1.4vw,20px);line-height:1;color:var(--ink);background:#D9DEE0;padding:7px 14px 9px;border-radius:999px;white-space:nowrap;margin-top:4px}}
.trip.l0{{background:#2E9B80}}.trip.l1{{background:#FFC425}}.trip.l2{{background:#F26649}}
.stband{{background:linear-gradient(180deg,#2d7a9c 0%,#14395a 100%);color:var(--paper);padding-top:48px;padding-bottom:52px}}
.sbband::after{{content:"";position:absolute;left:0;right:0;bottom:-1px;height:46px;background:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1440 60' preserveAspectRatio='none'><path d='M0 30 C180 0 360 0 540 30 S900 60 1080 30 S1320 6 1440 22 V60 H0Z' fill='%232d7a9c'/></svg>") center/100% 100% no-repeat;z-index:1}}
.everyrow{{margin-top:30px;display:flex;flex-wrap:wrap;gap:8px 10px;align-items:center}}
.everyrow .t{{font-weight:700;font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:#B9C7CE;margin-right:6px}}
.ichip{{display:inline-flex;align-items:center;gap:7px;background:rgba(246,245,240,.12);color:var(--paper);text-decoration:none;border-radius:999px;padding:4px 14px 4px 4px;font-weight:600;font-size:15px}}
.ichip:hover{{background:rgba(246,245,240,.22);opacity:1}}
.meet{{padding-top:48px;padding-bottom:56px}}
.meet.darkband{{position:relative;padding-top:104px;background-color:#231F20;background-image:radial-gradient(rgba(255,255,255,.07) 1px,transparent 1.2px),linear-gradient(180deg,#0B2A4A 0,#0B2A4A 46px,#172435 46px,#231F20 100%);background-size:9px 9px,100% 100%;color:#F6F5F0}}.meet .wv3{{position:absolute;left:0;top:0;width:100%;height:70px;display:block}}.meet.darkband .inner{{position:relative}}@media (max-width:760px){{.meet.darkband{{padding-top:76px}}.meet .wv3{{height:50px}}}}body.fitbands .meet.darkband{{padding-top:104px}}.meet.darkband h2{{color:#fff}}.meet.darkband .carnav{{color:#fff}}
.meet h2{{margin:0;font-weight:800;font-size:clamp(24px,2.1vw,32px);letter-spacing:-.02em;line-height:1}}
.instr{{margin-top:22px;display:flex;flex-wrap:wrap;justify-content:center;gap:14px;align-items:flex-start}}.instr figure{{flex:0 0 calc((100% - 42px)/4)}}
.instr figure{{margin:0}}.instr .ic{{border-radius:12px;overflow:hidden;box-shadow:0 6px 18px rgba(11,60,79,.16)}}.instr svg{{display:block;height:auto}}
@media (max-width:1000px){{.instr figure{{flex-basis:calc((100% - 28px)/3)}}}}@media (max-width:600px){{.car .instr{{flex-wrap:nowrap;justify-content:flex-start}}}}
.stband .bandhead{{display:flex;align-items:baseline;gap:18px;flex-wrap:wrap}}.cmpl{{margin-left:auto;color:var(--paper);font-weight:700;font-size:15px;text-decoration:none;border:2px solid rgba(246,245,240,.6);border-radius:999px;padding:6px 14px}}.cmpl:hover{{background:rgba(246,245,240,.12);opacity:1}}
.finds{{position:relative;z-index:3;margin-top:-118px;padding-top:150px;padding-bottom:60px;background:transparent;color:#fff}}
.finds .wv{{position:absolute;left:0;top:0;width:100%;height:132px;display:block}}
.finds .deep{{position:absolute;left:0;right:0;top:128px;bottom:0;background:#0B2A4A;z-index:-1}}
.finds .wv{{z-index:-1}}
.finds.mid{{margin-top:0;padding-top:56px;background:linear-gradient(180deg,#2d7a9c 0%,#14395a 100%)}}.finds.mid .wv,.finds.mid .deep{{display:none}}
.stband.deepest{{position:relative;background:linear-gradient(180deg,#14395a 0,#14395a 50px,#0B2A4A 50px);padding-top:96px}}.stband .wv2{{position:absolute;left:0;top:0;width:100%;height:70px;display:block}}.stband.deepest .inner{{position:relative}}
.finds.after{{margin-top:0;padding-top:120px;background:#14395a}}.finds.after .wv path:first-child{{fill:#4a9dbd;opacity:.28}}.finds.after .deep{{top:110px}}
.finds h2{{margin:0;font-weight:800;font-size:clamp(24px,2.1vw,32px);letter-spacing:-.02em;line-height:1;color:#fff}}
.finds .fsub{{font-size:16px;color:#B8C9DA}}
.fgrid{{margin-top:26px;display:grid;grid-template-columns:repeat(4,minmax(0,1fr))}}
.fcard{{display:flex;flex-direction:column;gap:6px;padding:4px 22px;text-decoration:none;color:#fff;border-left:1px solid rgba(255,255,255,.2)}}.fcard:first-child{{border-left:0;padding-left:0}}

.fcard:hover{{opacity:1}}.fcard:hover .q{{text-decoration:underline;text-underline-offset:3px}}
.fcard .k{{font-weight:700;font-size:11.5px;letter-spacing:.14em}}.fcard .n{{font-weight:800;font-size:clamp(44px,4vw,60px);line-height:1;letter-spacing:-.02em;margin-top:6px}}
.fcard .n small{{font-size:18px;font-weight:700;margin-left:6px;letter-spacing:0}}.fcard .q{{font-weight:800;font-size:18px;line-height:1.2;margin-top:4px}}
.fcard svg.mini{{width:100%;height:auto;margin:6px 0 2px;overflow:visible}}.fcard .a{{font-size:13.5px;line-height:1.5;color:#C9D6E2}}.fcard .go{{margin-top:auto;font-weight:700;font-size:13.5px;padding-top:8px}}
.flinks{{margin-top:24px;display:flex;flex-wrap:wrap;gap:10px 22px;font-weight:700;font-size:15px}}.flinks a{{color:#8FD3F5;text-decoration:none}}
@media (max-width:1000px){{.fgrid{{grid-template-columns:repeat(2,minmax(0,1fr));row-gap:28px}}.fcard:nth-child(3){{border-left:0;padding-left:0}}}}
@media (max-width:760px){{.finds.mid{{padding-top:44px}}.stband.deepest{{padding-top:72px}}.stband .wv2{{height:50px}}.finds{{margin-top:0;padding-top:88px}}.finds.after{{padding-top:80px}}.finds .wv{{height:74px}}.finds .deep{{top:70px}}.hero .mzoom{{bottom:14px}}.fcard svg.mini{{max-width:340px}}}}
@media (max-width:560px){{.fgrid{{grid-template-columns:1fr}}.fcard{{border-left:0;padding-left:0}}}}.finds .carnav{{color:#fff}}
.hero .mzoom{{bottom:132px}}
@media (min-width:2100px){{html .finds .inner{{max-width:1720px!important}}}}
.duo{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}}
.duo a{{color:var(--ink);padding:22px clamp(16px,3vw,40px);text-decoration:none;min-height:0;display:flex;flex-direction:column;justify-content:center;align-items:flex-start}}
.duo a:hover{{opacity:.92}}
.duo .k{{font-weight:700;letter-spacing:.14em;font-size:11.5px}}
.duo .h{{font-weight:800;font-size:clamp(18px,1.6vw,24px);white-space:nowrap;line-height:1.05;margin:16px 0 4px}}
.duo .s{{font-size:14px;margin-top:10px}}
/* the stations band and "Meet the instruments" are as tall as the map (set by the script on wide windows) */
body.fitbands .stband{{height:calc(var(--mapH) + var(--hh,58px));display:flex;flex-direction:column;padding-top:clamp(18px,3vh,36px);padding-bottom:clamp(18px,3vh,36px)}}body.fitbands .stband.deepest{{padding-top:76px}}
body.fitbands .stband .inner{{flex:1;display:flex;flex-direction:column;min-height:0;width:100%}}
body.fitbands .stband .car{{flex:1;min-height:0}}
@media (min-width:1001px){{.stband .cards4{{grid-template-columns:repeat(4,minmax(0,1fr))}}}}
body.fitbands .stband .cards4{{height:100%;grid-template-columns:repeat(4,minmax(0,1fr));grid-template-rows:repeat(2,minmax(0,1fr))}}
body.fitbands .scard{{min-height:0}}
body.fitbands .scard .ph{{aspect-ratio:auto;flex:1;min-height:0}}
body.fitbands .meet{{padding-top:40px;padding-bottom:44px}}
body.fitbands .meet .inner{{width:100%}}

body.fitbands .instr figure{{display:flex;justify-content:center}}
@media (max-width:760px){{
 .hero{{height:auto;background:transparent}}
 #heromap{{position:relative}}
 .hbox{{position:relative;left:auto;top:auto;width:auto;margin:0;padding:20px 16px 58px;background:var(--paper)}}   /* bottom room: the storybook band's wave edge rises 32px over it */
 .duo .h{{white-space:normal}}
}}
@media (max-width:760px){{.duo{{grid-template-columns:1fr}}.duo a{{min-height:0;padding:40px 16px}}}}
{MAPCSS}
</style></head>
<body>
<a class="skip" href="#main">Skip to the content</a>
{theme.header('./')}
<main id="main">
<section class="hero" aria-label="Saco Bay right now">
{hero_map()}
<div class="hbox">
 <div class="kick" id="kick">Saco Bay · Live</div>
 <h1 id="headline"><span>Saco Bay,</span><span>right now.</span></h1>
 <div class="hcells">
  <div class="hcell"><div class="v" id="h-water">—</div><div class="l">Water</div></div>
  <div class="hcell"><div class="v" id="h-air">—</div><div class="l">Air</div></div>
  <div class="hcell"><div class="v" id="h-wind">—</div><div class="l" id="h-wind-l">Wind</div></div>
  <div class="hcell half"><div class="v" id="h-waves">—</div><div class="l" id="h-waves-l">Waves</div></div>
  <div class="hcell half"><a href="./trip-check/"><span class="trip" id="h-trip">Checking…</span><div class="l" style="white-space:nowrap;letter-spacing:.02em;font-size:10.5px"><span class="nl-long">NOAA alerts · </span>trip check →</div></a></div>
 </div>
 <div class="htide"><div class="htop"><span class="l">Tide at Camp Ellis</span><span class="tnow" id="t-now"></span></div>
  <div style="position:relative"><svg id="tide" role="img" aria-label="Tide today at Camp Ellis"></svg><div class="ttip" id="t-tip" hidden></div></div><div class="tnext" id="t-next">Loading NOAA tide predictions…</div></div>
</div>
</section>

{TOP}
<section class="stband pad{STCLS}" id="stations">{STWAVE}<div class="inner">
 <div class="bandhead"><h2>The stations</h2><span class="sub" style="color:#B9C7CE">Eight places around Saco Bay, fifteen instruments</span><a class="cmpl" href="./compare/">Compare the stations →</a></div>
 <div class="car"><div class="cards4">{stations}</div><div class="carnav"><button class="p" aria-label="Previous station">‹</button><span class="cd"></span><button class="n" aria-label="Next station">›</button></div></div>
</div></section>
{AFTER}

<section class="meet dots pad mapland"><div class="inner" style="max-width:1440px">
 <div style="display:flex;align-items:baseline;gap:18px;flex-wrap:wrap"><h2>Meet the instruments</h2><span style="font-size:16px;opacity:.85">What each one is, and what it measures</span></div>
 <div class="car"><div class="instr">{instr}</div><div class="carnav"><button class="p" aria-label="Previous instrument">‹</button><span class="cd"></span><button class="n" aria-label="Next instrument">›</button></div></div>
</div></section>


</main>
{theme.footer('<span id="foot"></span>')}
<script src="./theme.js"></script>
<script>
{HOME_JS}
</script>
</body></html>
"""
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8') as fh:
        fh.write(page)


HOME_JS = r"""
(function(){
  const fin=v=>v!==null&&v!==undefined&&isFinite(v);
  let si=false; try{ si=(localStorage.getItem('une-units')==='metric'); }catch(e){}
  const COMP=['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];
  const compass=d=>fin(d)?COMP[Math.round(((d%360)+360)%360/22.5)%16]:'';
  const $=id=>document.getElementById(id);
  const tm=d=>d.toLocaleTimeString([], {hour:'numeric', minute:'2-digit'});
  const D={}, slugs=['camp-ellis','biddeford-pool','wood-island','jordan-point','old-orchard-beach','goose-rocks-beach','ram-island','une-363-woods','biddeford-pool-marsh'];
  const fresh=(d,h)=>d&&Date.now()-Date.parse(d.last_obs)<h*36e5;
  const get=s=>fetch('./'+s+'/data/latest.json?t='+Math.floor(Date.now()/300000),{cache:'no-store'}).then(r=>r.ok?r.json():null).then(j=>{D[s]=j;}).catch(()=>{});

  // ---- fit every station marker into the open part of the map, beside or below the headline box, at any window size
  const map=$('heromap'), box=document.querySelector('.hbox'), hero=document.querySelector('.hero');
  let labelsDone=false;
  function tidyLabels(){       // label pills sized to their text, text centered, the end next to the icon kept in place
    map.querySelectorAll('a.mk').forEach(a=>{ const r=a.querySelector('rect'), t=a.querySelector('text'); if(!r||!t) return;
      const tw=t.getComputedTextLength(), x=+r.getAttribute('x'), w=+r.getAttribute('width'), anc=t.getAttribute('text-anchor');
      const nw=tw+18, nx= anc==='end' ? x+w-nw : anc==='middle' ? x+w/2-nw/2 : x;
      r.setAttribute('x',nx.toFixed(1)); r.setAttribute('width',nw.toFixed(1));
      t.setAttribute('text-anchor','middle'); t.setAttribute('x',(nx+nw/2).toFixed(1)); });
    labelsDone=true;
  }
  // station markers keep about the same size on screen however far the map is zoomed
  function markScale(k){
    map.querySelectorAll('a.mk').forEach(a=>{ const g=a.querySelector('g[transform^="translate"]'); if(!g) return;
      const m=g.getAttribute('transform').match(/translate\(([-\d.]+)[ ,]+([-\d.]+)\)/); if(!m) return;
      const cx=+m[1], cy=+m[2]; a.setAttribute('transform',`translate(${cx} ${cy}) scale(${k.toFixed(3)}) translate(${-cx} ${-cy})`); });
  }
  // map size follows the window width; it is just tall enough to reach from above Old Orchard Beach to below Goose Rocks Beach
  let MK=1;
  function fit(pass){
    if(!map) return;
    if(!labelsDone) tidyLabels();
    markScale(MK);
    const over = innerWidth>760;
    const marks=[...map.querySelectorAll('a.mk')]; if(!marks.length) return;
    let x1=1e9,y1=1e9,x2=-1e9,y2=-1e9;
    marks.forEach(m=>{ const b=m.getBBox(), t=m.transform.baseVal.consolidate(), k=t?t.matrix.a:1, e=t?t.matrix.e:0, f=t?t.matrix.f:0;
      const bx=b.x*k+e, by=b.y*k+f, bw=b.width*k, bh=b.height*k;
      x1=Math.min(x1,bx); y1=Math.min(y1,by); x2=Math.max(x2,bx+bw); y2=Math.max(y2,by+bh); });
    const PX=16, PY=12; x1-=PX; x2+=PX; y1-=PY; y2+=PY;
    if(over) y2+=130*1440/Math.max(600,(map.getBoundingClientRect().width||innerWidth));   // room for the band's wave, which rises over the map's bottom edge
    const W=map.getBoundingClientRect().width || innerWidth;
    const clamp=(lo,hi,v)=>Math.min(hi,Math.max(lo,v));
    let s, H, x0, y0;
    if(over){
      const q=box.getBoundingClientRect(), left=q.right-hero.getBoundingClientRect().left+20;
      // first screen = header + map: fill the window's height unless the window is tall, then the map follows the width
      const head=document.querySelector('header.site'), Hmax=Math.max(box.offsetHeight+56+130, innerHeight-(head?head.offsetHeight:0));
      const tall = innerHeight/innerWidth > .8;                // portrait or near-square window
      if(!tall){                                                // fill the first screen; stations span its height where they can
        s=Math.min((W-12-left)/(x2-x1), Hmax/(y2-y1)); H=Hmax;
      } else {                                                  // tall window: map follows the width, the stations band shows below
        s=Math.min(W/1440, (W-12-left)/(x2-x1)); H=Math.max((y2-y1)*s, box.offsetHeight+56+130);
      }
      const vw=W/s, vh=H/s;
      x0=clamp(x2-(W-12)/s, x1-left/s, (x1+x2)/2-(left+W-12)/(2*s));
      y0=(y1+y2)/2-vh/2;
      hero.style.height=H+'px'; map.style.height=H+'px';
      setBase(x0, y0, vw, vh);
      const nk=Math.min(1.35,Math.max(.8,1/s)); if(!pass && Math.abs(nk-MK)>.02){ MK=nk; fit(1); }
    } else {
      hero.style.height=''; s=(W-24)/(x2-x1); H=(y2-y1)*s; map.style.height=H+'px';
      const vw=W/s; x0=(x1+x2)/2-vw/2;
      setBase(x0, y1, vw, H/s);
    }
  }

  // ---- zoom and pan. The map loads fitted to the screen (zoom 1); people can zoom in, or out only as far as the
  // drawn coastline reaches (tools/make_hero_map.py draws x -1100…2700, y -700…1420), so the edge never shows.
  const EXT={x1:-1100, y1:-700, x2:2700, y2:1420};
  let BASE=null, Z=1, CX=0, CY=0, MOVED=false;          // MOVED: the visitor has zoomed or dragged since the last fit
  function zmin(){ return BASE ? Math.max(BASE.w/(EXT.x2-EXT.x1), BASE.h/(EXT.y2-EXT.y1), .5) : 1; }   // at most twice as far out as the start
  function setBase(x,y,w,h){
    const first=!BASE; BASE={x,y,w,h};
    if(first || !MOVED){ Z=1; CX=x+w/2; CY=y+h/2; }
    view();
  }
  function view(){
    if(!BASE) return;
    Z=Math.min(8, Math.max(zmin(), Z));
    const w=BASE.w/Z, h=BASE.h/Z;
    CX=Math.min(EXT.x2-w/2, Math.max(EXT.x1+w/2, CX)); CY=Math.min(EXT.y2-h/2, Math.max(EXT.y1+h/2, CY));
    map.setAttribute('viewBox', `${(CX-w/2).toFixed(1)} ${(CY-h/2).toFixed(1)} ${w.toFixed(1)} ${h.toFixed(1)}`);
    markScale(MK/Math.sqrt(Z));                                              // markers grow a little as you zoom in, not with the map
    map.style.touchAction = Z>1.001 ? 'none' : 'pan-y';                      // phones: zoomed in, one finger pans; at the start, up/down still scrolls the page
    if(!map.classList.contains('dragging')) map.style.cursor='grab';
    const r=$('mz-reset'); if(r) r.hidden = !MOVED;
  }
  function toMap(px,py){ const r=map.getBoundingClientRect(), vb=map.viewBox.baseVal, k=Math.max(vb.width/r.width, vb.height/r.height);
    return {x: vb.x+vb.width/2+(px-r.left-r.width/2)*k, y: vb.y+vb.height/2+(py-r.top-r.height/2)*k, k}; }
  function zoomAt(f, px, py){                                                // zoom by f, keeping the point under the cursor still
    if(!BASE) return; const old=Z; Z=Math.min(8, Math.max(zmin(), Z*f)); if(Z===old) return; MOVED=true;
    if(px!=null){ const p=toMap(px,py); CX=p.x+(CX-p.x)*old/Z; CY=p.y+(CY-p.y)*old/Z; }
    view();
  }
  (function zoomUI(){
    if(!map) return;
    const ctl=document.createElement('div'); ctl.className='mzoom';
    ctl.innerHTML='<button type="button" id="mz-in" aria-label="Zoom in">+</button><button type="button" id="mz-out" aria-label="Zoom out">−</button>'
      +'<button type="button" id="mz-reset" aria-label="Fit the map to the screen" hidden>Fit</button>';
    map.parentNode.appendChild(ctl);
    $('mz-in').onclick=()=>zoomAt(1.5); $('mz-out').onclick=()=>zoomAt(1/1.5); $('mz-reset').onclick=()=>{ MOVED=false; Z=1; CX=BASE.x+BASE.w/2; CY=BASE.y+BASE.h/2; view(); };
    // trackpad pinch and Ctrl/⌘ + scroll zoom; a plain scroll still scrolls the page
    map.addEventListener('wheel', e=>{ if(!(e.ctrlKey||e.metaKey)) return; e.preventDefault(); zoomAt(Math.min(1.25, Math.max(.8, Math.exp(-e.deltaY*0.004))), e.clientX, e.clientY); }, {passive:false});
    map.addEventListener('dblclick', e=>{ if(e.target.closest('a.mk')) return; e.preventDefault(); zoomAt(e.shiftKey?1/1.8:1.8, e.clientX, e.clientY); });
    // drag to pan (when zoomed in) and two-finger pinch on touch screens
    const pts=new Map(); let drag=null, pinch=null, moved=false;
    map.addEventListener('pointerdown', e=>{ pts.set(e.pointerId,{x:e.clientX,y:e.clientY}); moved=false;
      if(pts.size===2){ const [a,b]=[...pts.values()]; pinch={d:Math.hypot(a.x-b.x,a.y-b.y), z:Z}; drag=null; }
      else if(e.button===0 && !e.target.closest('.mzoom')){ drag={x:e.clientX,y:e.clientY,cx:CX,cy:CY,k:toMap(0,0).k}; } });
    map.addEventListener('pointermove', e=>{ if(!pts.has(e.pointerId)) return; pts.set(e.pointerId,{x:e.clientX,y:e.clientY});
      if(pinch && pts.size===2){ const [a,b]=[...pts.values()], d=Math.hypot(a.x-b.x,a.y-b.y); zoomAt(pinch.z*d/pinch.d/Z, (a.x+b.x)/2, (a.y+b.y)/2); moved=true; return; }
      if(drag){ const dx=e.clientX-drag.x, dy=e.clientY-drag.y;
        if(!moved && Math.abs(dx)+Math.abs(dy)<=4) return;
        if(!moved){ moved=true; MOVED=true; map.classList.add('dragging'); map.style.cursor='grabbing'; try{ map.setPointerCapture(e.pointerId); }catch(_){} }
        CX=drag.cx-dx*drag.k; CY=drag.cy-dy*drag.k; view(); } });
    const up=e=>{ pts.delete(e.pointerId); if(pts.size<2) pinch=null; if(!pts.size){ drag=null; map.classList.remove('dragging'); map.style.cursor='grab'; } };
    map.addEventListener('pointerup', up); map.addEventListener('pointercancel', up);
    map.addEventListener('click', e=>{ if(moved){ e.preventDefault(); e.stopPropagation(); moved=false; } }, true);   // a drag is not a click on a station
  })();

  // ---- tide today at Camp Ellis (NOAA predictions; smooth curve between highs and lows)
  let TIDES=null;
  async function loadTides(){
    if(window.TC){ try{ TIDES=await TC.fetchTides(); return; }catch(e){} }
    try{ const j=await (await fetch('./tides.json?t='+Math.floor(Date.now()/36e5))).json();
      TIDES=(j.predictions||j).map(e=>({t:new Date(String(e.t).replace(' ','T')), v:+e.v, type:e.type})); }catch(e){}
  }
  function at(t){ if(window.TC) return TC.tideAt(TIDES,t);
    for(let i=0;i<TIDES.length-1;i++){ const a=TIDES[i],b=TIDES[i+1]; if(a.t<=t&&t<b.t){ const f=(t-a.t)/(b.t-a.t); return {v:a.v+(b.v-a.v)*(1-Math.cos(Math.PI*f))/2, rising:b.type==='H'}; } } return null; }
  function drawTide(){
    const svg=$('tide'); if(!svg) return;
    if(!TIDES||!TIDES.length){ $('t-next').textContent='Tide predictions are not available right now.'; svg.innerHTML=''; return; }
    const W=Math.max(200,svg.clientWidth), H=78, now=new Date(), t0=new Date(now); t0.setHours(0,0,0,0); const t1=new Date(+t0+864e5);
    const k=si?1/3.28084:1, u=si?' m':' ft', pts=[];
    for(let t=+t0;t<=+t1;t+=15*60e3){ const v=at(new Date(t)); if(v) pts.push([t,v.v*k]); }
    if(pts.length<2){ $('t-next').textContent='Tide predictions are not available right now.'; return; }
    const lo=Math.min(...pts.map(p=>p[1])), hi=Math.max(...pts.map(p=>p[1])), pad=(hi-lo)*.18+.1;
    const X=t=>(t-t0)/(t1-t0)*W, Y=v=>H-14-(v-lo+pad)/(hi-lo+2*pad)*(H-34);
    const line=pts.map((p,i)=>(i?'L':'M')+X(p[0]).toFixed(1)+' '+Y(p[1]).toFixed(1)).join('');
    let g=`<path d="${line} L${W} ${H-14} L0 ${H-14}Z" fill="#0097A0" fill-opacity=".28"/><path d="${line}" fill="none" stroke="#0097A0" stroke-width="2.2"/>`;
    for(const h of [6,12,18]){ const x=X(+t0+h*36e5); g+=`<line x1="${x}" x2="${x}" y1="0" y2="${H-14}" stroke="#231F20" stroke-opacity=".12"/><text x="${x}" y="${H-2}" font-size="10.5" fill="#525D63" text-anchor="middle" font-family="Figtree,sans-serif">${h===12?'noon':(h%12)+(h<12?' am':' pm')}</text>`; }
    for(const e of TIDES.filter(e=>e.t>=t0&&e.t<=t1)){ const x=X(+e.t), y=Y(e.v*k);
      const lab=(e.type==='H'?'High tide ':'Low tide ')+tm(e.t)+' · '+(e.v*k).toFixed(1)+u;
      g+=`<g class="tev" data-x="${x}" data-y="${y}" data-l="${lab}"><circle cx="${x}" cy="${y}" r="3.2" fill="#0097A0"/><circle cx="${x}" cy="${y}" r="11" fill="transparent"><title>${lab}</title></circle></g>`; }
    const c=at(now);
    if(c){ const x=X(+now), y=Y(c.v*k); g+=`<line x1="${x}" x2="${x}" y1="0" y2="${H-14}" stroke="#F79026" stroke-width="1.5" stroke-dasharray="3 3"/><circle cx="${x}" cy="${y}" r="5.5" fill="#F79026" stroke="#fff" stroke-width="2"/>`;
      $('t-now').textContent=(c.v*k).toFixed(1)+u+(c.rising?' · rising':' · falling'); }
    svg.setAttribute('viewBox',`0 0 ${W} ${H}`); svg.innerHTML=g;
    const tip=$('t-tip');
    svg.querySelectorAll('.tev').forEach(el=>{ const show=()=>{ tip.textContent=el.dataset.l; tip.hidden=false;
        const x=+el.dataset.x, y=+el.dataset.y; tip.style.left=Math.min(W-tip.offsetWidth, Math.max(0, x-tip.offsetWidth/2))+'px'; tip.style.top=(y-30+4)+'px'; };
      el.addEventListener('pointerenter',e=>{ if(e.pointerType==='mouse') show(); }); el.addEventListener('focus',e=>{ if(el.matches(':focus-visible')) show(); });
      el.addEventListener('click',e=>{ e.stopPropagation(); if(!tip.hidden && tip.textContent===el.dataset.l){ tip.hidden=true; return; }   // tap again to close
        show(); clearTimeout(tip._t); tip._t=setTimeout(()=>tip.hidden=true, 4000); });
      el.addEventListener('pointerleave',e=>{ if(e.pointerType==='mouse') tip.hidden=true; }); el.addEventListener('blur',()=>tip.hidden=true); });
    if(!svg._closer){ svg._closer=1; document.addEventListener('click',()=>{ tip.hidden=true; });          // tap anywhere else to close
      document.addEventListener('scroll',()=>{ tip.hidden=true; }, {passive:true}); }
    const nx=TIDES.filter(e=>e.t>now).slice(0,2);
    $('t-next').innerHTML=nx.map(e=>`Next ${e.type==='H'?'high':'low'} <b>${tm(e.t)}</b> (${(e.v*k).toFixed(1)}${u})`).join(' · ')+'. NOAA predictions; storms can push the water higher.';
  }

  // ---- headline box: newest readings, refreshed every 10 minutes while the page is open
  async function refresh(){
    await Promise.all(slugs.map(get));
    let newest=0;
    const pick=(list,key,h=6)=>{ for(const s of list){ const d=D[s]; if(fresh(d,h)&&d.now&&fin(d.now[key])){ newest=Math.max(newest,Date.parse(d.last_obs)); return [d.now,s]; } } return [null,null]; };
    const [w]=pick(['wood-island','jordan-point','old-orchard-beach','goose-rocks-beach','camp-ellis'],'water_temp_c');
    const [v]=pick(['camp-ellis','biddeford-pool'],'hs_m');
    let [wd]=pick(['ram-island','une-363-woods'],'wind_ms'); let est=false;
    if(!wd){ [wd]=pick(['camp-ellis','biddeford-pool'],'wind_ms'); est=!!wd; }
    const [ar]=pick(['ram-island','biddeford-pool-marsh','une-363-woods'],'air_temp_c');
    if(ar) $('h-air').textContent= si? ar.air_temp_c.toFixed(1)+'°C' : (ar.air_temp_c*9/5+32).toFixed(0)+'°F';
    let seas='', water='';
    if(w){ const f=w.water_temp_c*9/5+32; $('h-water').textContent= si? w.water_temp_c.toFixed(1)+'°C' : f.toFixed(0)+'°F';
      water = f<45?'Cold water.':f<55?'Chilly water.':f<65?'Cool water.':f<72?'Mild water.':'Warm water.'; }
    if(v){ const ft=v.hs_m*3.28084; $('h-waves').textContent= si? v.hs_m.toFixed(1)+' m' : ft.toFixed(1)+' ft';
      $('h-waves-l').textContent='Waves'+(fin(v.tp_s)?' · '+v.tp_s.toFixed(0)+' s':'')+(v.wave_dir?' · from '+v.wave_dir:'');
      seas = ft<1.5?'Calm seas.':ft<3?'Gentle seas.':ft<5?'Choppy seas.':'Rough seas.'; }
    if(wd){ $('h-wind').textContent= si? wd.wind_ms.toFixed(1)+' m/s' : (wd.wind_ms*2.23694).toFixed(0)+' mph';
      $('h-wind-l').textContent='Wind'+(fin(wd.wind_dir)?' · '+compass(wd.wind_dir):'')+(est?' · estimated':''); }
    if(seas||water){ $('headline').innerHTML=(seas?'<span>'+seas+'</span>':'')+(water?'<span>'+water+'</span>':''); }
    if(newest) $('kick').textContent='Saco Bay · Live · '+tm(new Date(newest));
    await loadTides(); drawTide(); fit(); bands(); trip();
  }
  async function trip(){
    const el=$('h-trip'); if(!window.TC){ el.textContent='Trip check'; return; }
    let alerts=[], alertErr=false, ndbc=null;
    await Promise.all([TC.fetchAlerts().then(a=>alerts=a).catch(()=>alertErr=true),
      fetch('./ndbc-44007.json?t='+Math.floor(Date.now()/600000)).then(r=>r.ok?r.json():null).then(j=>ndbc=j).catch(()=>{})]);
    const {inp}=TC.liveInputs({local:D['camp-ellis'], wind:D['ram-island'], ndbc, alerts, tides:TIDES});
    const res=TC.rate(inp); let lvl=Math.max(res.bands[0].lvl, res.bands[1].lvl);
    if(alertErr && lvl<1) lvl=1;
    el.className='trip l'+lvl; el.textContent=['All clear',"Captain's call",'Stay ashore'][lvl];
    el.title = alertErr ? 'NOAA alerts could not be checked' : res.bands[0].why.join('; ');
  }
  // the stations band takes the map's height on wide windows
  function bands(){
    const H=hero.offsetHeight, ok=innerWidth>900 && H>=520 && H<=1000;   // very tall windows: let the bands take their natural height
    document.body.classList.toggle('fitbands', ok);
    document.documentElement.style.setProperty('--mapH', H+'px');
    const meet=document.querySelector('.meet'), ics=[...document.querySelectorAll('.instr .ic')];
    ics.forEach(ic=>ic.style.width='');
    if(!ok) return;
    if(window.fitCards) fitCards();
  }
  fit(); bands(); addEventListener('resize',()=>{ fit(); bands(); drawTide(); if(window.fitCards) fitCards(); }); if(document.fonts) document.fonts.ready.then(()=>{ labelsDone=false; fit(); bands(); });
  refresh(); setInterval(refresh, 10*60e3); setInterval(drawTide, 60e3);
})();
"""


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, '..', 'site'))
    build(ap.parse_args().out)
