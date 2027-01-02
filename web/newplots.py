"""
newplots.py — charts on the station pages that need more than one station's data, and the extra charts on Compare the stations.

Runs last (tools/build_all.py), when every station's data files are in the site folder: works each chart out from those files and
drops it in at the page's <!--xp:patterns--> or <!--xp:full--> marker. A chart whose data are missing is simply left out.
Every sentence with a number in it is written from the data, so it changes when they do.
"""
import json
import os
import sys
import traceback

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'shared'))
import theme  # noqa: E402
from xplots import C, L, NAVY, BLUE, SKY, CORAL, ORANGE, GREEN, LEAF, PURPLE, TEAL, GOLD, JS, box  # noqa: E402

EXT = os.path.join(ROOT, 'analysis', 'ext')
SEAS = {'winter': (12, 1, 2), 'spring': (3, 4, 5), 'summer': (6, 7, 8), 'fall': (9, 10, 11)}
DIRS = ['north', 'northeast', 'east', 'southeast', 'south', 'southwest', 'west', 'northwest']


class Data:
    def __init__(self, site):
        self.site, self._c = site, {}

    def h(self, slug, f='hourly.csv'):
        k = (slug, f)
        if k not in self._c:
            d = pd.read_csv(os.path.join(self.site, slug, 'data', f), parse_dates=['time_local']).set_index('time_local').sort_index()
            d = d[~d.index.duplicated()]
            p = os.path.join(self.site, slug, 'data', 'away.json')
            if f == 'hourly.csv' and os.path.exists(p):             # a wave buoy dragged off its spot was in different water
                for a, b in json.load(open(p)):
                    d = d[(d.index < pd.Timestamp(a)) | (d.index > pd.Timestamp(b))]
            self._c[k] = d
        return self._c[k]

    def sea(self, slug, which=0):
        """Water temperature on a wave buoy's mooring: 0 = near the surface, -1 = the deepest sensor."""
        d = self.h(slug, 'sensors_hourly.csv')
        return d[[c for c in d if 'Water temperature' in c][which]]

    def portland(self):
        if 'pwm' not in self._c:
            p = pd.read_csv(os.path.join(EXT, 'portland_hourly.csv'))
            p.index = pd.DatetimeIndex(pd.to_datetime(p.time_utc, utc=True)).tz_convert('America/New_York').tz_localize(None)
            self._c['pwm'] = p[~p.index.duplicated()]
        return self._c['pwm']

    def river(self):
        q = pd.read_csv(os.path.join(EXT, 'saco_daily.csv'), parse_dates=['date']).set_index('date').q_cfs
        return q[~q.index.duplicated()] * 0.0283168


def dT(c, d=0):
    return theme.uv(abs(c), 'dtemp', 1, d, f'{abs(c) * 1.8:.{d}f} °F')


def ln(m, d=1):
    return theme.uv(m, 'len', 1, d, f'{m * 3.28084:.{d}f} ft')


def clock(h):
    return 'midnight' if h == 0 else 'noon' if h == 12 else f'{h % 12 or 12} {"am" if h < 12 else "pm"}'


def day(t, y=False):
    return f'{t:%b %-d, %Y}' if y else f'{t:%b %-d}'


# ------------------------------------------------------------------ wave buoys: which winds bring the big waves
def winds(D, slug):
    b = D.h(slug).hs.dropna()
    r = D.h('ram-island')[['wind_ms', 'wind_dir']].reindex(b.index).dropna()
    r = r[r.wind_ms > 6.7]
    g = b.reindex(r.index).groupby((((r.wind_dir + 22.5) // 45) % 8).astype(int))
    md, n = g.median(), g.size()
    md = md[n >= 15]
    if len(md) < 6:
        return ''
    hi, lo = int(md.idxmax()), int(md.idxmin())
    col = [ORANGE if v >= .66 * md.max() else '#F7C36B' if v >= .4 * md.max() else SKY for v in md]
    top = float(np.ceil(md.max() * 3.28084) / 3.28084)
    th = [45 * i for i in md.index]
    fig = dict(map=True, data=[dict(type='barpolar', theta=th, r=C('len', md), width=[38] * len(md), marker=dict(color=col, opacity=.88, line=dict(color='#fff', width=1)),
                                    customdata=[[DIRS[i], int(n[i])] for i in md.index], hovertemplate='wind from the %{customdata[0]}: typical waves %{r:.1f} {u:len} (%{customdata[1]} hours)<extra></extra>')],
               layout=dict(showlegend=False, margin=dict(l=36, r=36, t=30, b=30), polar=dict(
                   bgcolor='rgba(0,0,0,0)', radialaxis=dict(range=[0, C('len', top * 1.04)], tickvals=C('len', [.6096, 1.2192, 1.8288]), ticktext=['{v:len:0.6096:1:0}', '{v:len:1.2192:1:0}', '{v:len:1.8288:1:0}'], angle=157, tickangle=157, tickfont=dict(size=11), gridcolor='#C9D2D4', linecolor='#C9D2D4'),
                   angularaxis=dict(direction='clockwise', rotation=90, tickvals=[0, 45, 90, 135, 180, 225, 270, 315], ticktext=['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'], gridcolor='#D8DEDF'))))
    why = ('Wind builds bigger waves the more open water it crosses. Wind from that side has the whole Gulf of Maine to work with'
           + ('; wind off the land has only the bay.' if lo in (4, 5, 6, 7) else '.')) if hi in (0, 1, 2, 3) else ''
    lede = (f'The typical wave height here when the wind blows at least {theme.uv(6.7, "speed", 0, 0, "15 mph")} from each direction, measured at Ram Island. '
            f'Wind from the <b>{DIRS[hi]}</b> brings the biggest waves, typically {ln(md[hi])}. From the {DIRS[lo]} they are about {ln(md[lo])}, at much the same wind speed. {why}')
    return theme.panel('Which winds bring the big waves?', lede, box('xp-winds', fig, 400, label='Compass chart of typical wave height by wind direction'))


# ------------------------------------------------------------------ Fathom buoy
def fathom(D, slug):
    d = D.h(slug)[['water_temp_c', 'do_pct']]
    a = {k: d[k] - d[k].rolling(25, center=True, min_periods=20).mean() for k in d}
    o, t = (a[k].dropna().groupby(a[k].dropna().index.hour).mean() for k in ('do_pct', 'water_temp_c'))
    if len(o) < 24 or len(t) < 24:
        return ''
    n = d.do_pct.dropna().index
    hv = [clock(h) for h in range(24)]
    fig = dict(data=[dict(type='bar', x=list(range(24)), y=L(o, 1), customdata=hv, marker=dict(color=[NAVY if v >= 0 else SKY for v in o]), hovertemplate='%{customdata}: %{y:+.1f} points<extra>oxygen</extra>'),
                     dict(type='scatter', mode='lines+markers', x=list(range(24)), y=C('dtemp', t), customdata=hv, yaxis='y2', line=dict(color=CORAL, width=3), marker=dict(size=6), hovertemplate='%{customdata}: %{y:+.2f} {u:dtemp}<extra>water temperature</extra>')],
               layout=dict(showlegend=False, xaxis=dict(tickvals=[0, 6, 12, 18, 23], ticktext=['12 am', '6 am', 'noon', '6 pm', '11 pm'], anchor='y2'), yaxis=dict(domain=[.46, 1], title=dict(text='oxygen (% points)'), zeroline=True, zerolinecolor='#8A979C'),
                           yaxis2=dict(domain=[0, .36], title=dict(text='temperature ({u:dtemp})'), zeroline=True, zerolinecolor='#8A979C')))
    lede = (f'How far oxygen (top) and water temperature (bottom) run above or below the day’s average at each hour, {day(n.min())} to {day(n.max(), True)}. '
            f'Oxygen is lowest around {clock(int(o.idxmin()))} and highest around {clock(int(o.idxmax()))}, a swing of about {o.max() - o.min():.0f} points: '
            'algae make oxygen while the sun is out, and everything living uses it up overnight. The water warms through the afternoon.')
    return theme.panel('The daily rhythm', lede, box('xp-rhythm', fig, 430, label='Oxygen and temperature by hour of the day'), wide=True)


# ------------------------------------------------------------------ Biddeford Pool salt marsh
def marsh(D, slug):
    w, p = D.h(slug).water_temp_c, D.portland().obs_m
    hi = p.index[(p > p.shift(1)) & (p >= p.shift(-1)) & (p > 2)]
    w = w[~w.index.duplicated()]
    out = {}
    for s in ('summer', 'winter'):
        rows = []
        for t in hi[hi.month.isin(SEAS[s])]:
            v = w.reindex(pd.date_range(t - pd.Timedelta(hours=6), t + pd.Timedelta(hours=6), freq='h')).values
            if np.isfinite(v).all():
                rows.append(v - v.mean())
        if len(rows) >= 40:
            out[s] = (np.mean(rows, 0), len(rows))
    if len(out) < 2:
        return ''
    x = list(range(-6, 7))
    fig = dict(data=[dict(type='scatter', mode='lines+markers', x=x, y=C('dtemp', out[s][0]), name=s.capitalize(), line=dict(color=c, width=3, shape='spline', dash=q), marker=dict(size=8, symbol=m),
                          hovertemplate='%{y:+.1f} {u:dtemp}<extra>' + s + '</extra>') for s, c, q, m in (('summer', ORANGE, 'solid', 'circle'), ('winter', NAVY, 'dash', 'square'))],
               layout=dict(showlegend=True, xaxis=dict(title=dict(text='hours from the coast’s high tide'), tickvals=[-6, -3, 0, 3, 6], ticktext=['6 before', '3 before', 'high tide', '3 after', '6 after']),
                           yaxis=dict(title=dict(text='above or below average ({u:dtemp})'), zeroline=True, zerolinecolor='#8A979C')))
    s, v = out['summer'][0], out['winter'][0]
    cool, warm = s[5:8].mean() < 0, v[5:8].mean() > 0
    title = 'The tide cools the marsh in summer and warms it in winter' if cool and warm else 'What each tide does to the marsh’s temperature'
    say = lambda a, nm: f'In {nm} (June to August)' if nm == 'summer' else 'In winter (December to February)'  # noqa: E731
    lede = (f'Water temperature in the marsh creek through an average tide, against that tide’s own average. {say(s, "summer")} high tide brings in bay water that is {dT(s[5:8].min() if cool else s[5:8].max())} {"cooler" if cool else "warmer"}; '
            f'{say(v, "winter")[0].lower() + say(v, "winter")[1:]} it is {dT(v[5:8].max() if warm else v[5:8].min())} {"warmer" if warm else "cooler"}. '
            f'Shallow marsh water heats and chills quickly with the air, while the deep bay changes slowly. Averages of {out["summer"][1]} summer and {out["winter"][1]} winter tides.')
    return theme.panel(title, lede, box('xp-marsh', fig, 350, label=title), wide=True)


# ------------------------------------------------------------------ Old Orchard Beach marsh: when high water reaches each spot
SPOTS = [('wl1_m', 'Tide gate, ocean side'), ('wl2_m', 'Tide gate, marsh side'), ('wl3_m', 'Randall Ave'), ('wl4_m', 'Ancona Ave'), ('wl5_m', 'Casco Ave')]


def climb(D, slug):
    w, T = D.h(slug, 'readings_last30days.csv'), D.h(slug, 'high_tides.csv')
    lag = {k: [] for k, _ in SPOTS[1:]}
    for t in T.index:
        s = w.loc[t - pd.Timedelta(hours=1):t + pd.Timedelta(hours=5)]
        a = s.wl1_m.rolling(5, center=True).median()
        if a.notna().sum() < 40:
            continue
        for k in lag:
            y = s[k].rolling(5, center=True).median()
            if y.notna().sum() > 40 and y.max() - y.dropna().iloc[:5].mean() > .05:
                lag[k].append((y.idxmax() - a.idxmax()).total_seconds() / 60)
    md = {k: float(np.median(v)) for k, v in lag.items() if len(v) >= 8}
    if len(md) < 3:
        return ''
    f = lambda m: f'{int((m // 60 + 11) % 12 + 1)}:{int(m % 60):02d}'  # noqa: E731
    st = [(n, 0.0 if k == 'wl1_m' else md.get(k)) for k, n in SPOTS if k == 'wl1_m' or k in md]
    st = [(n, 5 * round(m / 5)) for n, m in st]

    def face(m):
        h, mi = 2 * np.pi * ((m / 60) % 12) / 12, 2 * np.pi * (m % 60) / 60
        ha = ''.join(f'<line x1="32" y1="32" x2="{32 + r * np.sin(a):.1f}" y2="{32 - r * np.cos(a):.1f}" stroke="{c}" stroke-width="{w_}" stroke-linecap="round"/>' for a, r, c, w_ in ((h, 13, '#231F20', 4), (mi, 21, GREEN, 3)))
        tk = ''.join(f'<circle cx="{32 + 26 * np.sin(i * np.pi / 6):.1f}" cy="{32 - 26 * np.cos(i * np.pi / 6):.1f}" r="{1.8 if i % 3 == 0 else 1}" fill="#8A979C"/>' for i in range(12))
        return f'<svg viewBox="0 0 64 64" width="64" height="64" aria-hidden="true"><circle cx="32" cy="32" r="30" fill="#fff" stroke="{GREEN}" stroke-width="2.5"/>{tk}{ha}<circle cx="32" cy="32" r="2.5" fill="#231F20"/></svg>'
    body = ''.join(f'<li>{face(m)}<div><b>{f(m) if m else "12:00"}</b><span>{n}</span></div></li>' for n, m in st)
    css = (f'<style>.hwm{{list-style:none;margin:18px 0 4px;padding:0;display:grid;grid-template-columns:repeat({len(st)},minmax(0,1fr));position:relative}}.hwm:before{{content:"";position:absolute;left:10%;right:10%;top:31px;border-top:3px solid #B9DDD0}}'
           '.hwm li{display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center;position:relative}.hwm b{display:block;font-size:24px;line-height:1.1;color:#1F6E5B}.hwm span{font-size:14px;color:var(--ink2)}'
           '@media(max-width:620px){.hwm{grid-template-columns:1fr;gap:16px}.hwm:before{left:31px;right:auto;top:20px;bottom:20px;border-top:0;border-left:3px solid #B9DDD0}.hwm li{flex-direction:row;text-align:left;gap:16px}}</style>')
    n = max(len(v) for v in lag.values())
    last = st[-1]
    lede = (f'If the tide peaks at noon on the ocean side of the gate, this is when the water usually peaks at each spot farther up the marsh. It takes about {last[1] // 60} hour{"s" if last[1] // 60 != 1 else ""}'
            + (f' and {last[1] % 60} minutes' if last[1] % 60 else '') + f' to reach {last[0]}, because the gate and the narrow channel let the water through slowly.')
    early = f' Based on {n} high tides so far ({len(lag["wl5_m"])} reached Casco Ave), and the timing varies from tide to tide, so these will settle as more come in.' if n < 120 else f' Typical times over the last {n} high tides.'
    return theme.panel('When does high water reach each spot?', lede, css + f'<ol class="hwm">{body}</ol><p class="t-sub" style="margin:14px 0 0">{early.strip()}</p>', wide=True)


# ------------------------------------------------------------------ frost-free season: woods, marsh, and island
def frost(D, slug):
    rows = []
    src = (('une-363-woods', '363 Acre Woods', GREEN), ('biddeford-pool-marsh', 'Salt marsh, Biddeford Pool', '#7FB8A6'), ('ram-island', 'Ram Island', BLUE))
    mn = {n: D.h(s).air_temp_c.dropna().resample('D').agg(['min', 'count']) for s, n, _ in src}
    yr = None
    for y in range(max(m.index.max().year for m in mn.values()), 2025, -1):      # the newest year with both a last spring freeze and a first fall freeze everywhere
        rows = []
        for s, n, c in src:
            m = mn[n]['min'].dropna()
            a, b = m[f'{y}-01-01':f'{y}-07-15'], m[f'{y}-07-16':f'{y}-12-31']
            if (a <= 0).any() and (b <= 0).any():
                rows.append((n, a[a <= 0].index.max(), b[b <= 0].index.min(), c))
        if len(rows) >= 2:
            yr = y
            break
    if not yr:
        return ''
    days = {n: (b - a).days - 1 for n, a, b, _ in rows}
    fig = dict(data=[dict(type='bar', orientation='h', base=[f'{a + pd.Timedelta(days=1):%Y-%m-%d}' for _, a, _, _ in rows], x=[days[n] * 864e5 for n, *_ in rows], y=[n.replace(', ', ',<br>') for n, *_ in rows], width=.56, marker=dict(color=[c for *_, c in rows]),
                          text=[f'<b>{days[n]} days</b><br>{day(a)} to {day(b)}' for n, a, b, _ in rows], textposition='inside', insidetextanchor='middle', constraintext='none', textfont=dict(color=['#231F20' if c == '#7FB8A6' else '#fff' for *_, c in rows], size=14), hovertemplate='%{text}<extra>last freeze to first freeze</extra>')],
               layout=dict(showlegend=False, margin=dict(l=120, r=14, t=6, b=34), xaxis=dict(type='date', range=[f'{yr}-03-01', f'{yr}-12-31'], tickformat='%b', dtick='M2'), yaxis=dict(autorange='reversed')))
    w, i = days.get('363 Acre Woods'), days.get('Ram Island')
    lede = f'The days between the last freeze of spring and the first freeze of fall in {yr}, when the air never dropped to {theme.uv(0, "temp", 0, 0, "32 °F")}. '
    if w and i:
        lede += (f'The island went {i} days without a freeze and the woods {w}, about {abs(i - w) / 7:.0f} weeks {"less" if i > w else "more"}. The sea around the island gives back its summer heat slowly and keeps frost away, '
                 'while on clear, still nights cold air settles in the woods.' if i > w else f'The woods went {w} days without a freeze and the island {i}.')
    return theme.panel('How long is the frost-free season?', lede, box('xp-frost', fig, 280, phone=dict(margin=dict(l=96, r=6)), label='Frost-free season at each place'), wide=True)


# ------------------------------------------------------------------ this year against last year
def _series(D, slug):
    h = lambda k: D.h(slug)[k]  # noqa: E731
    return {'ram-island': [('Air temperature', 'temp', lambda: h('air_temp_c')), ('Wind', 'speed', lambda: h('wind_ms'))],
            'une-363-woods': [('Air temperature', 'temp', lambda: h('air_temp_c'))],
            'camp-ellis': [('Water temperature', 'temp', lambda: D.sea(slug)), ('Wave height', 'len', lambda: h('hs'))],
            'biddeford-pool': [('Water temperature', 'temp', lambda: D.sea(slug)), ('Wave height', 'len', lambda: h('hs'))],
            'biddeford-pool-marsh': [('Air temperature', 'temp', lambda: h('air_temp_c')), ('Water temperature', 'temp', lambda: h('water_temp_c'))],
            'great-pond': [('Salinity', None, lambda: h('sal_psu')), ('Water level', 'len', lambda: h('water_level_m')), ('Water temperature', 'temp', lambda: h('water_temp_c'))]}.get(slug, [])


def years(D, slug):
    """The newest dates that also have readings a year earlier (it grows by a day each day, up to a full year)."""
    blocks = []
    for name, kind, f in _series(D, slug):
        r = f().dropna().resample('D').agg(['mean', 'count']); s = r['mean'][r['count'] >= 12]
        old = s.copy(); old.index = old.index + pd.DateOffset(years=1)
        old = old[~old.index.duplicated()]
        j = pd.concat([s.rename('a'), old.rename('b')], axis=1).sort_index(); both = j.dropna()
        both = both[both.index > both.index.max() - pd.Timedelta(days=365)] if len(both) else both
        if len(both) < 14:
            continue
        j = j[both.index.min():both.index.max()].asfreq('D')
        if len(j) > 120:
            j = j.rolling(7, center=True, min_periods=4).mean()
        a, b = both.a.mean(), both.b.mean(); t0, t1 = both.index.min(), both.index.max()
        u, wd = {'temp': (dT(a - b), ('warmer', 'colder')), 'len': (ln(abs(a - b)), ('higher', 'lower')), 'speed': (theme.uv(abs(a - b), 'speed', 1, 1, f'{abs(a - b) * 2.23694:.1f} mph'), ('stronger', 'lighter'))}.get(kind, (f'{abs(a - b):.1f} PSU', ('saltier', 'fresher')))
        if name == 'Wave height':
            wd = ('bigger', 'smaller')
        y1, y0 = f'{t1:%Y}', f'{t1.year - 1}'
        n1 = y1 if t0.year == t1.year else f'{t0.year}–{t1:%y}'
        n0 = y0 if t0.year == t1.year else f'{t0.year - 1}–{(t1.year - 1) % 100:02d}'
        un = ' {u:%s}' % kind if kind else ' PSU'
        y = lambda v: C(kind, v, 3) if kind else L(v, 2)  # noqa: E731
        x = [f'{t:%Y-%m-%d}' for t in j.index]
        fig = dict(data=[dict(type='scatter', mode='lines', x=x, y=y(j.b), name=n0, line=dict(color=SKY, width=2.5, dash='dash'), hovertemplate='%{x|%b %-d}: %{y:.1f}' + un + '<extra>' + n0 + '</extra>'),
                         dict(type='scatter', mode='lines', x=x, y=y(j.a), name=n1, line=dict(color=CORAL, width=3), hovertemplate='%{x|%b %-d}: %{y:.1f}' + un + '<extra>' + n1 + '</extra>')],
                   layout=dict(showlegend=True, xaxis=dict(type='date', tickformat='%b %-d'), yaxis=dict(title=dict(text=name.lower() + ' (' + un.strip() + ')'))))
        flat = abs(a - b) < {'temp': .15, 'len': .03, 'speed': .15}.get(kind, .2)
        same = f'almost the same as in {n0}' if flat else f'{u} {wd[0] if a > b else wd[1]} than in {n0}'
        blocks.append((name, f'<p class="wxq">From {day(t0)} to {day(t1)}, {n1} averaged {same}.</p>' + box(f'xp-yr-{len(blocks)}', fig, 340, label=f'{name}, {n1} against {n0}')))
    if not blocks:
        return ''
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{n}</button>' for i, (n, _) in enumerate(blocks))
    body = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}">{b}</div>' for i, (_, b) in enumerate(blocks))
    return theme.panel('This year against last year', 'Daily averages on the same dates, one year apart. The chart gets longer as the record does.', f'<div class="mpick" id="mp-yr"><div class="mpills-b">{pills}</div>{body}</div>', wide=True)


# ------------------------------------------------------------------ radar
def _collects(D):
    c = pd.read_csv(os.path.join(D.site, 'ram-island-radar', 'data', 'collects.csv'))
    c['t'] = pd.to_datetime(c.time_utc, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
    return c[c.status == 'ok']


def boats(D, slug):
    c = _collects(D); c = c[(c.t >= c.t[c.n_tracks > 0].min().normalize()) & c.t.dt.hour.between(7, 16)].copy()       # from the day boat tracking began
    c['hs'] = D.h('camp-ellis').hs.reindex(c.t.dt.round('h')).values
    c = c.dropna(subset=['hs', 'n_tracks'])
    e = np.array([0, 1, 2, 3, 5, 99]) / 3.28084
    g = c.groupby(pd.cut(c.hs, e, include_lowest=True), observed=False).n_tracks.agg(['sum', 'count'])
    if g['count'].sum() < 200 or g['count'].iloc[-1] < 10:
        return ''
    nm = ['under {v:len:%.4f:1:0}' % e[1]] + ['{v:len:%.4f:1:0} to {v:len:%.4f:1:0}' % (a, b) for a, b in zip(e[1:4], e[2:5])] + ['over {v:len:%.4f:1:0}' % e[4]]
    fig = dict(data=[dict(type='bar', x=[f'{n}<br>{k:,} scans' for n, k in zip(nm, g['count'])], y=[int(v) for v in g['sum']], marker=dict(color=PURPLE), text=[f'{int(v):,}' for v in g['sum']], textposition='outside', cliponaxis=False,
                          hovertemplate='%{y:,} boats in %{customdata:,} scans<extra></extra>', customdata=[int(v) for v in g['count']])],
               layout=dict(showlegend=False, xaxis=dict(title=dict(text='wave height at the Camp Ellis buoy')), yaxis=dict(title=dict(text='boats counted'), range=[0, float(g['sum'].max() * 1.12)])))
    a, z = g.iloc[0], g.iloc[-1]; r0, r1 = a['sum'] / a['count'], z['sum'] / z['count']
    lede = (f'Every boat the radar counted in its daytime scans since {day(c.t.min(), True)}, sorted by how big the waves were. '
            f'With waves under {ln(e[1], 0)} it counted {int(a["sum"]):,} boats in {int(a["count"]):,} scans. With waves over {ln(e[4], 0)}, it counted {int(z["sum"]):,} in {int(z["count"]):,}. '
            + ('Rough days are rarer, but that explains only part of the drop: scan for scan, boats are far scarcer in big waves. A boat seen in two scans counts twice.' if r1 < .4 * r0 else ''))
    return theme.panel('Do boats stay in when it’s rough?', lede, box('xp-boats', fig, 360, phone=dict(font=dict(size=11), margin=dict(l=48, r=4, t=16, b=60)), label='Boats counted by wave height'), wide=True)


SPEEDS = [(3, SKY, 'drifting'), (8, GREEN, 'slow'), (15, '#FFC425', 'cruising'), (25, ORANGE, 'fast'), (99, CORAL, 'very fast')]


def speed(D, slug):
    t = pd.read_csv(os.path.join(D.site, slug, 'data', 'tracks.csv')); v = t.speed_kn.dropna()
    if len(v) < 300:
        return ''
    e = np.arange(0, 46, 1); n, _ = np.histogram(v, e); mid = e[:-1] + .5
    data = []
    lo = 0
    for hi, c, nm in SPEEDS:
        k = (mid > lo) & (mid < hi)
        if n[k].sum():
            data.append(dict(type='bar', name=f'{nm} ({lo}–{hi} kn)' if hi < 99 else f'{nm} ({lo}+ kn)', x=L(mid[k]), y=[int(x) for x in n[k]], width=.9, marker=dict(color=c), customdata=[f'{int(m - .5)} to {int(m + .5)}' for m in mid[k]], hovertemplate='%{customdata} kn: %{y} boats<extra></extra>'))
        lo = hi
    s = pd.Series(n, index=mid).rolling(3, center=True, min_periods=1).mean()
    a, b = s[(s.index > 3) & (s.index < 13)].idxmax(), s[s.index > 18].idxmax(); dip = s[(s.index > a) & (s.index < b)].min()
    two = dip < .8 * min(s[a], s[b])
    start = pd.to_datetime(t.time_utc, utc=True).min()
    lede = (f'The speed of all {len(v):,} boat tracks since {day(start, True)}, in the same colors as the boat map. '
            + (f'There are two groups: boats moving slowly, most often around {a:.0f} knots, and a bigger group running fast, around {b:.0f} knots. ' if two else f'The most common speed is around {max(s[a], s[b]) and (a if s[a] > s[b] else b):.0f} knots. ')
            + 'A boat seen in two scans counts twice, and the radar cannot follow one that is barely moving.')
    fig = dict(data=data, layout=dict(showlegend=True, barmode='overlay', bargap=.05, xaxis=dict(title=dict(text='speed (knots)'), dtick=5, range=[0, 45]), yaxis=dict(title=dict(text='boat tracks'))))
    return theme.panel('How fast are the boats going?', lede, box('xp-speed', fig, 360, label='Boat speeds'), wide=True)


PLAN = [('camp-ellis', 'patterns', [winds]), ('biddeford-pool', 'patterns', [winds]), ('fathom-buoy', 'patterns', [fathom]), ('biddeford-pool-marsh', 'patterns', [marsh]), ('old-orchard-beach-marsh', 'patterns', [climb]),
        ('une-363-woods', 'patterns', [frost]), ('ram-island', 'patterns', [frost]), ('ram-island-radar', 'patterns', [boats, speed])]


# ------------------------------------------------------------------ Compare the stations
def _compare(D):
    """Daily numbers for the charts under the main one, worked out once per build."""
    S = {'t': {}, 'v': {}}
    sonde = [('old-orchard-beach', 'Old Orchard Beach'), ('jordan-point', 'Jordan Point'), ('wood-island', 'Wood Island'), ('goose-rocks-beach', 'Goose Rocks Beach')]
    get = lambda f: f()  # noqa: E731
    temps = [('Old Orchard Beach marsh', lambda: D.h('old-orchard-beach-marsh').wt1_c), ('Old Orchard Beach', lambda: D.h('old-orchard-beach').temp_c), ('Camp Ellis, surface', lambda: D.sea('camp-ellis')), ('Camp Ellis, sea floor', lambda: D.sea('camp-ellis', -1)),
             ('Ram Island air', lambda: D.h('ram-island').air_temp_c), ('Jordan Point', lambda: D.h('jordan-point').temp_c), ('363 Acre Woods air', lambda: D.h('une-363-woods').air_temp_c), ('Wood Island', lambda: D.h('wood-island').temp_c),
             ('Biddeford Pool marsh', lambda: D.h('biddeford-pool-marsh').water_temp_c), ('Great Pond', lambda: D.h('great-pond').water_temp_c), ('Goose Rocks Beach', lambda: D.h('goose-rocks-beach').temp_c)]      # north to south
    T = {}
    for n, f in temps:
        try:
            T[n] = get(f).dropna()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    end = max(s.index.max() for s in T.values()).normalize()
    ix = pd.date_range(end - pd.Timedelta(days=364), end)
    dm = lambda s: s.resample('D').mean().reindex(ix)  # noqa: E731
    S['days'] = [f'{d:%Y-%m-%d}' for d in ix]
    strip = {n: L(dm(s), 1) for n, s in T.items()}
    sw = []
    for n, s in T.items():
        a = s[s.index > end - pd.Timedelta(days=90)].resample('D').agg(['min', 'max', 'count']); a = a[a['count'] >= 20]
        if len(a) >= 30:
            sw.append((n, float((a['max'] - a['min']).median()), int(len(a))))
    sw.sort(key=lambda r: -r[1])
    ts = {n: (dm(D.h(k).temp_c), dm(D.h(k).sal_psu)) for k, n in sonde}
    V = {}

    def add(name, kind, f, d=3):
        try:
            V[name] = dict(k=kind, v=L(dm(f()), d))
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    for n, s in T.items():
        add(('Air temperature, ' + n.replace(' air', '')) if n.endswith(' air') else 'Water temperature, ' + n, 'temp', lambda s=s: s, 2)
    for k, n in sonde:
        add(f'Salinity, {n}', 'PSU', lambda k=k: D.h(k).sal_psu, 2); add(f'Oxygen, {n}', '% full', lambda k=k: D.h(k).do_pct, 1); add(f'Cloudiness of the water, {n}', 'NTU', lambda k=k: D.h(k).turb_ntu, 2)
    for k, n in (('camp-ellis', 'Camp Ellis'), ('biddeford-pool', 'Biddeford Pool')):
        add(f'Wave height, {n}', 'len', lambda k=k: D.h(k).hs)
    oc = [c for c in D.h('camp-ellis', 'sensors_hourly.csv') if 'oxygen saturation' in c]
    if oc:
        add('Oxygen, Camp Ellis sea floor', '% full', lambda: D.h('camp-ellis', 'sensors_hourly.csv')[oc[0]], 1)
    add('Wind, Ram Island', 'speed', lambda: D.h('ram-island').wind_ms, 2)
    add('Wind, 363 Acre Woods', 'speed', lambda: D.h('une-363-woods').wind_ms, 2)
    add('Air pressure, Biddeford Pool marsh', 'pres', lambda: D.h('biddeford-pool-marsh').pres_kpa * 10, 1)
    add('Salinity, Great Pond', 'PSU', lambda: D.h('great-pond').sal_psu, 2); add('Water level, Great Pond', 'len', lambda: D.h('great-pond').water_level_m)
    add('Surf rumble, Ram Island', 'µm/s', lambda: D.h('ram-island-seismometer').surf_rumble_ums, 2)
    add('Sea roughness, Ram Island radar', '%', lambda: D.h('ram-island-radar').echo_level, 2)
    add('Saco River flow', 'flow', lambda: D.river(), 1)
    V = {k: v for k, v in V.items() if sum(x is not None for x in v['v']) >= 15}
    return dict(days=S['days'], strip=strip, sw=sw, ts={n: [L(a, 2), L(b, 2)] for n, (a, b) in ts.items()}, V=V)


SYM = {'Jordan Point': (NAVY, 'circle'), 'Wood Island': (CORAL, 'square'), 'Old Orchard Beach': (BLUE, 'diamond'), 'Goose Rocks Beach': (ORANGE, 'triangle-up')}


def compare(D):
    K = _compare(D)
    br = lambda n: n.replace(', ', ',<br>').replace('Old Orchard Beach marsh', 'Old Orchard<br>Beach marsh').replace('363 Acre Woods air', '363 Acre<br>Woods air').replace('Biddeford Pool marsh', 'Biddeford<br>Pool marsh')  # noqa: E731
    names = list(K['strip'])
    strip = dict(data=[dict(type='heatmap', x=K['days'], y=[br(n) for n in names], z=[C('temp', K['strip'][n], 1) for n in names], ygap=3, zmin=C('temp', -8), zmax=C('temp', 27),
                            colorscale=[[0, NAVY], [.25, BLUE], [.45, '#B8DDF4'], [.6, '#FFE9A8'], [.8, ORANGE], [1, '#B8301B']], hovertemplate='%{x|%b %-d}: %{z:.0f} {u:temp}<extra>%{y}</extra>',
                            colorbar=dict(orientation='h', y=-.08, yanchor='top', thickness=10, len=.7, ticksuffix=' {u:temp}', nticks=5))],
                 layout=dict(showlegend=False, margin=dict(l=130, r=14, t=10, b=78), xaxis=dict(type='date', tickformat='%b', dtick='M1', showgrid=False), yaxis=dict(showgrid=False, autorange='reversed')))
    sw = K['sw']
    col = lambda n: CORAL if n.endswith(' air') else GREEN if 'marsh' in n or 'Pond' in n else NAVY  # noqa: E731
    swing = dict(data=[dict(type='bar', orientation='h', y=[n for n, *_ in sw], x=C('dtemp', [v for _, v, _ in sw]), marker=dict(color=[col(n) for n, *_ in sw]), customdata=[k for *_, k in sw], texttemplate='%{x:.1f} {u:dtemp}', textposition='outside', cliponaxis=False,
                            hovertemplate='%{y}: %{x:.1f} {u:dtemp} on a typical day (%{customdata} days)<extra></extra>')],
                 layout=dict(showlegend=False, margin=dict(l=170, r=20, t=6, b=44), xaxis=dict(title=dict(text='typical change in a day ({u:dtemp})'), range=[0, C('dtemp', sw[0][1] * 1.25)]), yaxis=dict(autorange='reversed', showgrid=False)))
    ts = dict(data=[dict(type='scatter', mode='markers', name=n, x=K['ts'][n][1], y=C('temp', K['ts'][n][0], 2), text=K['days'], marker=dict(color=c, symbol=s, size=8, opacity=.65), hovertemplate='%{text|%b %-d, %Y}<br>%{y:.0f} {u:temp}, %{x:.1f} PSU<extra>' + n + '</extra>') for n, (c, s) in SYM.items()],
              layout=dict(showlegend=True, xaxis=dict(title=dict(text='salinity (PSU), fresher to saltier'), range=[-1, 35]), yaxis=dict(title=dict(text='water temperature ({u:temp})'))))
    sal = {n: float(pd.Series(K['ts'][n][1], dtype=float).median()) for n in SYM}
    fr, sa = min(sal, key=sal.get), max(sal, key=sal.get)
    yr = [d for n in SYM for d, v in zip(K['days'], K['ts'][n][1]) if v is not None]
    where = {'Old Orchard Beach marsh': 'the Old Orchard Beach marsh', 'Biddeford Pool marsh': 'the Biddeford Pool marsh', '363 Acre Woods air': 'the air in the 363 Acre Woods', 'Ram Island air': 'the air on Ram Island', 'Camp Ellis, sea floor': 'the sea floor at Camp Ellis', 'Camp Ellis, surface': 'the water off Camp Ellis'}
    wn = lambda n: where.get(n, n)  # noqa: E731
    up = lambda s: s[:1].upper() + s[1:]  # noqa: E731
    sec = lambda h, p, b: f'<section class="cx"><h2>{h}</h2><p class="lede">{p}</p>{b}</section>'  # noqa: E731
    P = []
    P.append(sec('Pick any two and see if they move together', 'Choose one measurement for each direction. Each dot is one day in the past year, colored by season.',
                 '<div class="pick2"><label>Horizontal <select id="px"></select></label><label>Vertical <select id="py"></select></label></div><p class="prd" id="prd" aria-live="polite"></p><div id="cpick" class="chart" style="height:440px"></div>'
                 '<p class="note">Two things can rise and fall together without one causing the other. Warm water and warm air, for example, both follow the seasons.</p>'))
    P.append(sec('Every station’s temperature at a glance', 'One row per station, north at the top and south at the bottom, and one stripe per day for the past year. Blank stretches are before a station started or gaps in its readings.', box('cstrip', strip, 560, phone=dict(margin=dict(l=96, r=6), xaxis=dict(dtick='M3')), label='Daily temperature at every station')))
    P.append(sec('Which places change most in a day?', f'The middle day’s high minus its low over the past 90 days. {up(wn(sw[0][0]))} swings the most, about {dT(sw[0][1], 1)} on a typical day, and {wn(sw[-1][0])} barely moves. Deep water holds its heat; air and shallow marsh water do not.',
                 box('cswing', swing, 430, phone=dict(margin=dict(l=140, r=10)), label='Typical daily change in temperature')))
    P.append(sec('Each place’s water has a fingerprint', f'Temperature against salinity at the four water-quality buoys, one dot per day since {day(pd.Timestamp(min(yr)), True)}. {fr} sits apart because it is in the river: its water is a changing mix of river and ocean. '
                 f'The other three overlap, and {sa} is usually the saltiest. Dots that slide to the left are days when river water reached the buoy.', box('cts', ts, 430, label='Temperature against salinity')))
    css = ('<style>.cx{margin-top:54px;padding-top:26px;border-top:1px solid #E3E2DC}.cx h2{font-size:27px;font-weight:800;letter-spacing:-.01em;margin:0 0 6px}.cx .lede{max-width:780px}.cx .chart{background:#fff;border-radius:14px;overflow:hidden}'
           '.pick2{display:grid;grid-template-columns:1fr 1fr;gap:14px;max-width:780px}.pick2 label{font-weight:700;font-size:14px}.pick2 select{display:block;width:100%;min-height:44px;margin-top:4px;font:16px Figtree,sans-serif;border:1.5px solid #C9C7BF;border-radius:10px;background:#fff;color:#231F20;padding:0 8px}'
           '.prd{font-weight:800;font-size:19px;color:#00717A;margin:16px 0 8px}@media(max-width:620px){.pick2{grid-template-columns:1fr}}</style>')
    pick = ("""<script>(function(){const D=%s, X=window.XP, $=i=>document.getElementById(i), S={Winter:['#163E70','circle',[12,1,2]],Spring:['#6A9F2A','triangle-up',[3,4,5]],Summer:['#E0A100','square',[6,7,8]],Fall:['#F26649','diamond',[9,10,11]]};
const rank=v=>{const o=v.map((q,i)=>[q,i]).sort((p,q)=>p[0]-q[0]),r=[];for(let i=0;i<o.length;){let j=i;while(j<o.length&&o[j][0]===o[i][0])j++;for(let k=i;k<j;k++)r[o[k][1]]=(i+j-1)/2;i=j;}return r;};
const cor=(p,q)=>{const n=p.length,m=p.reduce((s,v)=>s+v,0)/n,w=q.reduce((s,v)=>s+v,0)/n;let t=0,e=0,f=0;p.forEach((v,i)=>{t+=(v-m)*(q[i]-w);e+=(v-m)**2;f+=(q[i]-w)**2});return t/Math.sqrt(e*f);};
function draw(){const a=$('px').value,b=$('py').value,A=D.V[a],B=D.V[b],m=X.metric(),u=K=>X.K[K]?(m?X.K[K][2]:X.K[K][1]):K,c=(K,v)=>X.K[K]?X.cv(K,v,m):v;
 const ok=D.days.map((_,i)=>i).filter(i=>A.v[i]!=null&&B.v[i]!=null),tr=[];
 for(const s in S){const k=ok.filter(i=>S[s][2].includes(+D.days[i].slice(5,7)));if(k.length)tr.push({type:'scatter',mode:'markers',name:s,x:k.map(i=>c(A.k,A.v[i])),y:k.map(i=>c(B.k,B.v[i])),text:k.map(i=>D.days[i]),marker:{color:S[s][0],symbol:S[s][1],size:8,opacity:.7},hovertemplate:'%%{text|%%b %%-d, %%Y}<br>%%{x:.1f} '+u(A.k)+', %%{y:.1f} '+u(B.k)+'<extra></extra>'});}
 const r=ok.length>19?cor(rank(ok.map(i=>A.v[i])),rank(ok.map(i=>B.v[i]))):NaN,z=Math.abs(r);
 $('prd').textContent=a===b?'Pick two different measurements.':!(ok.length>19)||isNaN(r)?'These two do not share enough days to say.':(z>.7?'They move together closely':z>.4?'They move together loosely':z>.2?'Only a faint link':'No clear link')+(z>.2&&r<0?': when one goes up, the other tends to go down':z>.2?': they tend to go up and down together':'')+' ('+ok.length+' days).';
 const nar=innerWidth<620, t=n=>nar?n.replace(', ',',<br>'):n;
 Plotly.react('cpick',tr,X.merge(X.BASE,{showlegend:true,height:$('cpick').clientHeight,xaxis:X.merge(X.AX,{title:{text:t(a)+' ('+u(A.k)+')'}}),yaxis:X.merge(X.AX,{title:{text:t(b)+' ('+u(B.k)+')'}})}),{displayModeBar:false,responsive:true});}
for(const[i,v]of[['px','Saco River flow'],['py','Salinity, Jordan Point']]){const s=$(i);Object.keys(D.V).sort((p,q)=>p.localeCompare(q)).forEach(k=>s.add(new Option(k,k,false,k===v)));s.onchange=draw;}
addEventListener('xp-units',draw);draw();})();</script>""" % json.dumps(dict(days=K['days'], V=K['V']), separators=(',', ':')).replace('<', '\\u003c'))
    return css + ''.join(P), JS + pick


# ------------------------------------------------------------------ putting them on the pages
def _safe(fn, *a):
    try:
        return fn(*a) or ''
    except Exception:  # noqa: BLE001  (a missing file or a short record leaves one chart out, never the page)
        print(f'::warning::chart "{fn.__name__}" for {a[1] if len(a) > 1 else "compare"} left out')
        traceback.print_exc()
        return ''


def inject(site):
    D = Data(site)
    plan = {}
    for slug, mark, fns in PLAN:
        plan.setdefault(slug, {}).setdefault(mark, []).extend(fns)
    for b in json.load(open(os.path.join(ROOT, 'buoys.json'))):
        plan.setdefault(b['slug'], {}).setdefault('full', []).append(years)
    for slug, marks in plan.items():
        p = os.path.join(site, slug, 'index.html')
        if not os.path.exists(p):
            continue
        s = open(p, encoding='utf-8').read(); n = 0
        for mark in ('patterns', 'full'):
            m = f'<!--xp:{mark}-->'
            if m not in s:
                continue
            h = ''.join(_safe(f, D, slug) for f in marks.get(mark, [])); n += h.count('data-xp=')
            s = s.replace(m, h, 1)
        if n:
            i = s.rindex('</body>') if '</body>' in s else len(s)
            s = s[:i] + JS + s[i:]
        open(p, 'w', encoding='utf-8').write(s)
        if n:
            print(f'  + {slug}: {n} chart{"s" if n != 1 else ""}')
    p = os.path.join(site, 'compare', 'index.html')
    if os.path.exists(p):
        s = open(p, encoding='utf-8').read(); m = '<!--xp:compare-->'
        if m in s:
            r = _safe(compare, D)
            s = s.replace(m, r[0] if r else '', 1)
            if r:
                i = s.rindex('</body>'); s = s[:i] + r[1] + s[i:]
                print('  + compare')
            open(p, 'w', encoding='utf-8').write(s)


if __name__ == '__main__':
    inject(sys.argv[1])
