"""Extra figures chosen in review round 6: the Ram Island sea breeze, the Biddeford Pool marsh against the coast's tide,
and Old Orchard Beach's own overview, distances, day-by-day calendar, and grouped month-by-month panel."""
from __future__ import annotations

import html
import math
import os
import sys

import numpy as np
import pandas as pd

import core as bc

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'shared'))
import theme  # noqa: E402

cl = lambda s: [None if (v is None or v != v) else round(float(v), 3) for v in s]  # noqa: E731
HOURS = dict(tickvals=[0, 6, 12, 18, 23], ticktext=['12 am', '6 am', 'noon', '6 pm', '11 pm'])


def sea_breeze(df):
    """Average wind by hour of day, summer against winter."""
    d = bc.naive(df)
    if 'wind_ms' not in d:
        return None, None
    w = d['wind_ms'].dropna()
    data, stats = [], {}
    for name, months, col in (('Summer (Jun–Aug)', (6, 7, 8), '#F79026'), ('Winter (Dec–Feb)', (12, 1, 2), '#0096D6')):
        s = w[w.index.month.isin(months)]
        if len(s) < 24 * 20:
            continue
        g = s.groupby(s.index.hour).mean()
        stats[name] = g
        data.append(dict(type='scatter', mode='lines+markers', name=name, x=list(g.index), y=cl(g.values), meta='speed',
                         line=dict(color=col, width=3), marker=dict(size=6), hovertemplate='%{y:.1f} SUNIT<extra>' + name + '</extra>'))
    if not data:
        return None, None
    fig = dict(data=data, layout=dict(height=320, margin=dict(l=60, r=20, t=40, b=40), legend=dict(orientation='h', y=1.14, x=0),
                                      xaxis=dict(title='time of day', **HOURS), yaxis=dict(title='Average wind (SUNIT)', rangemode='tozero')))
    s = stats.get('Summer (Jun–Aug)')
    info = None if s is None else dict(peak=int(s.idxmax()), low=int(s.idxmin()), ratio=float(s.max() / max(s.min(), .1)))
    return fig, info


def _portland():
    try:
        sys.path.insert(0, os.path.join(bc.HERE if hasattr(bc, 'HERE') else os.path.dirname(os.path.abspath(__file__)), '..', 'sonde'))
        import why as wy
        return wy._sources().get('pwm_tide')
    except Exception:
        return None


def marsh_vs_coast(df, days=4):
    """The marsh's water level against NOAA's Portland tide gauge over the last few days (both as departures from their average)."""
    d = bc.naive(df)
    pt = _portland()
    if 'water_level_m' not in d or pt is None or 'obs_m' not in pt:
        return None, None
    m = d['water_level_m'].dropna()
    m = m[~m.index.duplicated()].resample('10min').mean()
    p = pt['obs_m'].dropna()
    p = p[~p.index.duplicated()].resample('10min').mean().interpolate(limit=6)
    end = min(m.dropna().index.max(), p.dropna().index.max())
    if not end == end:
        return None, None
    a = m[(m.index > end - pd.Timedelta(days=days)) & (m.index <= end)]
    b = p[(p.index > end - pd.Timedelta(days=days)) & (p.index <= end)]
    if a.notna().sum() < 100 or b.notna().sum() < 100:
        return None, None
    lags = list(range(-60, 61, 10))
    cc = [a.corr(b.shift(-L // 10)) for L in lags]
    lag = lags[int(np.nanargmax(cc))] if any(c == c for c in cc) else 0
    x = [t.strftime('%Y-%m-%d %H:%M') for t in a.index]
    fig = dict(data=[dict(type='scatter', mode='lines', name='NOAA Portland tide gauge (coast)', x=[t.strftime('%Y-%m-%d %H:%M') for t in b.index],
                          y=cl(b - b.mean()), meta='len', line=dict(color='#163E70', width=2.5), hovertemplate='%{y:.1f} LUNIT<extra>Portland</extra>'),
                     dict(type='scatter', mode='lines', name='Biddeford Pool marsh', x=x, y=cl(a - a.mean()), meta='len',
                          line=dict(color='#2E9B80', width=2.5), hovertemplate='%{y:.1f} LUNIT<extra>marsh</extra>')],
               layout=dict(height=320, margin=dict(l=60, r=20, t=40, b=40), hovermode='x unified', legend=dict(orientation='h', y=1.14, x=0),
                           xaxis=dict(type='date'), yaxis=dict(title='Water from its average (LUNIT)')))
    return fig, dict(lag=lag)


# ---------------- Old Orchard Beach ----------------
SPOT_COL = ['#163E70', '#0096D6', '#2E9B80', '#D98A00', '#B8417A', '#F26649']      # one color per spot, the same on the map, the legend, and every chart
SPOTS = [('wl1_m', 'Tide gate, ocean side', SPOT_COL[0]), ('wl2_m', 'Tide gate, marsh side', SPOT_COL[1]), ('wl3_m', 'Randall Ave', SPOT_COL[2]),
         ('wl4_m', 'Ancona Ave', SPOT_COL[3]), ('wl5_m', 'Casco Ave', SPOT_COL[4])]
SPOT_KEYS = [('Tide gate, ocean side', ['wl1_m', 'wt1_c', 'sala_psu', 'rain_mm']), ('Tide gate, marsh side', ['wl2_m', 'wt2_c']), ('Randall Ave', ['wl3_m', 'wt3_c']),
             ('Ancona Ave', ['wl4_m', 'wt4_c']), ('Casco Ave', ['wl5_m', 'wt5_c']), ('Tunis Ave', ['salb_psu'])]
KEY_WORD = {'wl': 'water level', 'wt': 'temperature', 'sa': 'salinity', 'ra': 'rain'}


def _along():
    """Distance of each spot from the tide gate, walking up the marsh (straight lines between neighboring spots), in meters."""
    pts = [(p['lat'], p['lon']) for p in (bc.CFG.get('positions') or [])]
    cum = [0.0]
    for i in range(1, len(pts)):
        cum.append(cum[-1] + _dist_m(pts[i - 1], pts[i]))
    return cum


SPOT_CSS = """<style>
.spotleg{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));margin:14px 0 18px;position:relative}
.spotleg::before{content:'';position:absolute;left:8.33%;right:8.33%;top:15px;height:4px;background:#C9C7BF;border-radius:2px}
.spotleg button{all:unset;box-sizing:border-box;cursor:pointer;position:relative;display:flex;flex-direction:column;align-items:center;text-align:center;gap:2px;padding:0 6px;font:600 12.5px/1.3 Figtree,system-ui,sans-serif;color:#525D63}
.spotleg button:focus-visible{outline:2px solid #0097A0;outline-offset:4px;border-radius:8px}
.spotleg i{display:block;width:34px;height:34px;border-radius:50%;background:var(--c);color:#fff;font:800 15px/34px Figtree,sans-serif;text-align:center;box-shadow:0 0 0 4px #fff;margin-bottom:5px}
.spotleg b{color:var(--ink);font-size:14px}
.spotleg button[aria-pressed=false]{opacity:.5}.spotleg button[aria-pressed=false] i{background:#fff;color:var(--c);box-shadow:inset 0 0 0 2.5px var(--c),0 0 0 4px #fff}
@media(max-width:640px){.spotleg{grid-template-columns:1fr;gap:10px}.spotleg::before{left:15px;right:auto;top:16px;bottom:16px;width:4px;height:auto}
.spotleg button{display:grid;grid-template-columns:34px 1fr;column-gap:12px;text-align:left;justify-items:start;padding:0}.spotleg i{grid-row:1/3;margin:0}.spotleg span{grid-column:2}}
</style>"""


def oob_spot_legend(df):
    """Where the spots are, doubling as the legend for every chart below: a numbered dot per spot, in order up the marsh; each one switches its lines on and off."""
    cum = _along()
    if len(cum) != len(SPOT_KEYS):
        return ''
    out = ''
    for i, ((name, keys), c, m) in enumerate(zip(SPOT_KEYS, SPOT_COL, cum)):
        keys = [k for k in keys if k in df and df[k].notna().any()]
        where = 'at the gate' if m < 1 else theme.uv(m, 'len', 0, 0, f'{m * 3.28084:,.0f} ft') + ' up the marsh'
        out += (f'<button type="button" aria-pressed="true" data-keys="{",".join(keys)}" style="--c:{c}"><i>{i + 1}</i><b>{name}</b>'
                f'<span>{where}<br>{" · ".join(KEY_WORD[k[:2]] for k in keys)}</span></button>')
    return SPOT_CSS + f'<div class="spotleg" role="group" aria-label="Spots up the marsh: show or hide">{out}</div>'


def oob_typical(df, gate):
    """An ordinary day at the marsh, from the last 30 days."""
    L = bc.naive(df)
    L = L[L.index > L.index.max() - pd.Timedelta(days=30)]
    full = L.groupby(L.index.normalize()).filter(lambda g: len(g) >= 260)
    g = full.resample('1D')
    hi, lo = g.max(), g.min()
    out = []
    swing = (hi - lo).median()
    if 'wl1_m' in full:
        out.append((f'The tide rises and falls about {_u(swing["wl1_m"])} at the gate',
                    f'On the ocean side the water usually peaks at {_u(hi["wl1_m"].median())} above NAVD88, the height used on flood maps.'))
    if gate:
        out.append((f'The gate holds back about {_u(gate["ordinary"])}', 'That is how much lower an ordinary high tide is on the marsh side of the gate than on the ocean side.'))
    if 'wl5_m' in full and 'wl3_m' in full:
        out.append((f'Farther up, the tide fades', f'The water moves about {_u(swing["wl3_m"])} a day at Randall Avenue, {_u(swing["wl4_m"])} at Ancona Avenue, and {_u(swing["wl5_m"])} at Casco Avenue.'))
    if 'sala_psu' in full and 'salb_psu' in full:
        q = full['sala_psu'].quantile([.1, .9])
        out.append((f'Salty at the gate, nearly fresh at Tunis Avenue', f'Salinity at the gate swings from about {q[.1]:.0f} to {q[.9]:.0f} PSU with the tide. At Tunis Avenue it stays near {full["salb_psu"].median():.1f} PSU.'))
    wt = [k for k in ('wt1_c', 'wt2_c', 'wt3_c', 'wt4_c', 'wt5_c') if k in full]
    if wt:
        m = full[wt].stack()
        out.append((f'Water about {_ut(m.median())}', f'Most days run from {_ut(lo[wt].stack().median())} to {_ut(hi[wt].stack().median())} across the five spots.'))
    if 'rain_mm' in full:
        r = g['rain_mm'].sum()
        out.append((f'Rain on {int((r >= .25).sum())} of {len(r)} days', f'{theme.uv(float(r.sum()), "rain", 0, 1, f"{r.sum() / 25.4:.1f} in")} altogether.'))
    return ''.join(f'<div class="card insight"><div class="i-emoji"></div><div><h4>{a}</h4><p>{b}</p></div></div>' for a, b in out)


def _u(v):
    return theme.uv(float(v), 'len', 1, 1, f'{float(v) * 3.28084:.1f} ft')


def _ut(v):
    return theme.uv(float(v), 'temp', 0, 0, f'{float(v) * 1.8 + 32:.0f} °F')


def _dist_m(a, b):
    R = 6371000
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    return 2 * R * math.asin(math.sqrt(math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2))


def _daily(df):
    d = bc.naive(df)
    g = d.resample('1D')
    D = pd.DataFrame(index=g.size().index)
    for k, *_ in SPOTS:
        if k in d:
            D[k] = g[k].max()
    for k in ('sala_psu', 'salb_psu', 'wt1_c', 'wt2_c', 'wt3_c', 'wt4_c', 'wt5_c'):
        if k in d:
            D[k] = g[k].mean()
    if 'rain_mm' in d:
        D['rain_mm'] = g['rain_mm'].sum(min_count=1)
    return D.dropna(how='all')


ROW_CSS = """<style>
.spotrows .wxkey{justify-content:center;width:fit-content;max-width:100%;margin:10px auto 16px;padding:8px 16px;background:var(--paper,#F6F5F0);border:1px solid var(--line);border-radius:10px;color:var(--ink);font-weight:600;font-size:12.5px;gap:8px 18px}
.spotrows .mo{font-weight:800;font-size:14px;margin:18px 0 6px}.spotrows .wxkey + .mo{margin-top:0}
.spotrows .sn{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600;white-space:nowrap;line-height:1}
.spotrows .sn i,.spotnames i{flex:none;width:20px;height:20px;border-radius:50%;color:#fff;font:800 11px/20px Figtree,sans-serif;text-align:center}
.spotrows .wxcal,.spotrows .wxdays{grid-template-columns:172px repeat(31,minmax(0,1fr))}
.spotrows .mrow.mc{grid-template-columns:172px minmax(0,1fr) 84px;min-height:40px}.spotrows .mrow.mc .mtip{left:172px}
.spotnames{display:none}
@media(max-width:640px){.spotrows .sn b{display:none}.spotrows .wxcal,.spotrows .wxdays{grid-template-columns:24px repeat(31,minmax(0,1fr))}.spotrows .mrow.mc{grid-template-columns:28px minmax(0,1fr) 72px}.spotrows .mrow.mc .mtip{left:0}
.spotnames{display:flex;flex-wrap:wrap;justify-content:center;gap:6px 14px;font-size:12.5px;font-weight:600;margin:0 0 12px}.spotnames span{display:flex;align-items:center;gap:6px}}
</style>"""
# measurement: (pill, daily note, [(spot number, column)], ramp, units, decimals in metric and US, unit, word in the label)
def _spot_measures():
    import envfull
    import wxfull  # noqa: F401 — its styles are used on this tab
    every = lambda pre, suf: [(i, f'{pre}{i + 1}{suf}') for i in range(5)]  # noqa: E731
    return [('High water', 'Each day’s highest water at each spot, above NAVD88.', every('wl', '_m'), envfull.SEQ[1:], 'len', 2, 1, 'm', 'highest water'),
            ('Rain', 'Daily rain at the tide gate.', [(0, 'rain_mm')], ['#E6F4FA', '#0096D6', '#163E70'], 'rain', 1, 2, 'mm', 'rain'),
            ('Salinity', 'Daily average salinity, at the tide gate and up the marsh at Tunis Avenue.', [(0, 'sala_psu'), (5, 'salb_psu')], envfull.TEAL, None, 1, 1, 'PSU', 'average'),
            ('Water temperature', 'Daily average.', every('wt', '_c'), envfull.TEMP, 'temp', 1, 0, '°C', 'average')]


def _spot(i):
    return f'<span class="sn"><i style="background:{SPOT_COL[i]}">{i + 1}</i><b>{SPOT_KEYS[i][0]}</b></span>'


def _spot_names(ids):
    return '<div class="spotnames">' + ''.join(f'<span><i style="background:{SPOT_COL[i]}">{i + 1}</i>{SPOT_KEYS[i][0]}</span>' for i in ids) + '</div>'


def _spot_picker(gid, blocks):
    """One row of pills (the measurement); blocks: [(name, html)]."""
    blocks = sorted(blocks, key=lambda x: x[0].lower())
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(n)}</button>' for i, (n, _) in enumerate(blocks))
    return (f'<div class="mpick spotrows" id="{gid}"><div class="mpills-b">{pills}</div>'
            + ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}">{h}</div>' for i, (_, h) in enumerate(blocks)) + '</div>')


def _fmt(v, conv, d, du, unit):
    us = {'len': (3.28084, 0, 'ft'), 'rain': (1 / 25.4, 0, 'in'), 'temp': (1.8, 32, '°F')}.get(conv)
    return theme.uv(float(v), conv, d, du, f'{v * us[0] + us[1]:.{du}f} {us[2]}') if us else f'{v:.{d}f} {unit}'


def _key(lo, hi, ramp, fm, dot=False):
    return (f'<div class="wxkey"><span>{fm(lo)}</span><span class="gr" style="background:linear-gradient(90deg,{",".join(ramp)})"></span><span>{fm(hi)}</span>'
            + (f'<span><span class="dt" style="background:{theme.ramp_at(ramp, .6)}"></span>average</span>' if dot else '') + '</div>')


def oob_every_day(df):
    """Day by day: pick a measurement; every spot is a row, in order up the marsh, on one shared color scale."""
    import wxfull
    D = _daily(df)
    if not len(D):
        return ''
    months, blocks = sorted({p for p in D.index.to_period('M')})[::-1], []
    days = '<div class="wxdays"><span></span>' + ''.join(f'<span>{i}</span>' for i in range(1, 32)) + '</div>'
    for name, note, cols, ramp, conv, d, du, unit, word in _spot_measures():
        cols = [(i, c) for i, c in cols if c in D and D[c].notna().any()]
        if not cols:
            continue
        V = D[[c for _, c in cols]]
        lo, hi = (0.0 if conv == 'rain' else float(V.min().min())), float(V.max().max())
        uvt = lambda v: f'{{{conv}:{v:.3f}:{d}:{du}}}' if conv else f'{v:.{d}f} {unit}'  # noqa: E731
        out = ''
        for p in months:
            out += f'<div class="mo">{p.strftime("%B %Y")}</div>' + days
            for i, c in cols:
                cells = ''
                for k in range(31):
                    if k >= p.days_in_month:
                        cells += '<span></span>'
                        continue
                    t = p.start_time.normalize() + pd.Timedelta(days=k)
                    v = D[c].get(t, np.nan)
                    cells += ('<span class="c x"></span>' if not np.isfinite(v) else
                              f'<span class="c" style="background:{theme.ramp_at(ramp, (v - lo) / ((hi - lo) or 1))}" '
                              f'data-uvt="{html.escape(f"{SPOT_KEYS[i][0]}, {t:%b %-d}: {word} {uvt(v)}")}"></span>')
                out += f'<div class="wxcal">{_spot(i)}{cells}</div>'
        blocks.append((name, f'<p class="wxq">{note}</p>' + _key(lo, hi, ramp, lambda v: _fmt(v, conv, d, du, unit)) + _spot_names([i for i, _ in cols]) + out))
    return wxfull.CSS + ROW_CSS + _spot_picker('mp-days', blocks)


def oob_month_by_month(df):
    """Month by month: the same pills and the same rows; each bar runs from the month's lowest reading to its highest, with a dot at the average."""
    L, blocks = bc.naive(df), []
    months = sorted({p for p in L.index.to_period('M')})[::-1]
    for name, _, cols, ramp, conv, d, du, unit, _w in _spot_measures():
        cols = [(i, c) for i, c in cols if c in L and L[c].notna().any()]
        if not cols:
            continue
        rain, g = conv == 'rain', L[[c for _, c in cols]].groupby(L.index.to_period('M'))
        mn, mx, av = (g.sum() * 0, g.sum(), None) if rain else (g.min(), g.max(), g.mean())
        n = L[[c for _, c in cols]].notna().groupby(L.index.normalize()).any().groupby(lambda t: t.to_period('M')).sum()
        lo, hi = float(mn.min().min()), float(mx.max().max())
        pos = lambda x: max(0.0, min(100.0, (x - lo) / ((hi - lo) or 1) * 100))  # noqa: E731
        fm = lambda v: _fmt(v, conv, d, du, unit)  # noqa: E731
        grad, out = f'linear-gradient(90deg,{",".join(ramp)})', ''
        for p in months:
            out += f'<div class="mo">{p.strftime("%B %Y")}</div>'
            for i, c in cols:
                if not np.isfinite(mx.loc[p, c]) or not n.loc[p, c]:
                    continue
                a, z = pos(mn.loc[p, c]), max(pos(mx.loc[p, c]), pos(mn.loc[p, c]) + .8)
                bar = f'<i class="g" style="left:0;width:100%;background:{grad};clip-path:inset(0 {100 - z:.1f}% 0 {a:.1f}% round 3px)"></i>'
                tip = f'{int(n.loc[p, c])} of {p.days_in_month} days'
                if not rain:
                    m = pos(av.loc[p, c])
                    bar += f'<b style="left:{m:.1f}%;background:{theme.ramp_at(ramp, m / 100)}"></b>'
                    tip += f' · low {fm(mn.loc[p, c])} · high {fm(mx.loc[p, c])}'
                out += (f'<div class="mrow mc" tabindex="0">{_spot(i)}<span class="mbar mg">{bar}</span>'
                        f'<span class="mt"><b>{fm(mx.loc[p, c] if rain else av.loc[p, c])}</b></span><span class="mtip">{tip}</span></div>')
        note = 'Monthly total at the tide gate.' if rain else 'Lowest to highest reading at each spot, with the monthly average.'
        blocks.append(('Water level' if name == 'High water' else name, f'<p class="wxq">{note}</p>' + _key(lo, hi, ramp, fm, not rain) + _spot_names([i for i, _ in cols]) + out))
    return _spot_picker('mp-mog', blocks)


def oob_highwater(df):
    """Each spot's highest water so far, in order up the marsh from the tide gate, with a typical high tide."""
    P = bc.CFG.get('positions') or []
    d = bc.naive(df)
    ks = [k for k, _, _ in SPOTS if k in d and d[k].notna().any()]
    if len(P) < 5 or len(ks) < 3:
        return None, {}
    xp = [0, 1, 2, 3, 4]      # evenly spaced, in order up the marsh, so the names and dates never run together
    dm = d[[k for k, _, _ in SPOTS]].resample('1D').max()
    full = dm.dropna()
    typ = [float(full[k].median()) if len(full) else float(dm[k].median()) for k, _, _ in SPOTS]
    tops = [(float(d[k].max()), d[k].idxmax()) for k, _, _ in SPOTS]
    data = [dict(type='scatter', mode='lines', x=xp, y=cl(typ), meta='len', line=dict(color='#9AA5AA', dash='dash', width=1.6), name='A typical day’s high tide',
                 hovertemplate='typical %{y:.1f} LUNIT<extra></extra>'),
            dict(type='scatter', mode='lines+markers+text', x=xp, y=cl([v for v, _ in tops]), meta='len', name='Highest so far',
                 line=dict(color='#7DB7D2', width=3), marker=dict(size=16, color=[c for _, _, c in SPOTS], line=dict(color='#fff', width=2)),
                 text=[f'{t:%b %-d}' for _, t in tops], textposition=['top center', 'bottom center'] + ['top center'] * 3, textfont=dict(size=11, color='#525D63'),
                 customdata=[f'{n}, {t:%b %-d %-I:%M %p}' for (_, n, _), (_, t) in zip(SPOTS, tops)],
                 hovertemplate='%{customdata}<br><b>%{y:.1f} LUNIT</b><extra></extra>', cliponaxis=False)]
    lo = min(typ) - (max(v for v, _ in tops) - min(typ)) * .35
    names = ['Ocean', 'Marsh', 'Randall', 'Ancona', 'Casco']
    ann = [dict(x=x, y=-.03, yref='paper', yanchor='top', showarrow=False, text=n, font=dict(size=12, color='#525D63')) for x, n in zip(xp, names)]
    ann.append(dict(x=.5, y=-.03, yref='paper', yanchor='top', yshift=-18, showarrow=False, text='tide gate', font=dict(size=12, color='#525D63')))
    lay = dict(height=380, margin=dict(l=60, r=30, t=70, b=56), legend=dict(orientation='h', y=1.14, yanchor='bottom', x=0), hovermode='closest',
               xaxis=dict(showticklabels=False, showgrid=False, zeroline=False, range=[-.45, 4.45]),
               yaxis=dict(title='Water level above NAVD88 (LUNIT)'), annotations=ann,
               shapes=[dict(type='line', x0=.5, x1=.5, y0=0, y1=1, yref='paper', line=dict(color='#525D63', width=4), opacity=.45)])
    return dict(data=data, layout=lay), dict(cut=tops[0][0] - tops[1][0])


def oob_records(d, groups, backs):
    """The marsh's own record days: the highest water at the gate and at the top of the marsh, the saltiest water at the gate, and the wettest day."""
    import why as wy
    groups = [g for g in groups if g[0] == 'Wettest day']
    src = 'What was going on, from the sensors on this page, the Camp Ellis buoy’s barometer, and the NOAA Portland tide gauge.'

    def add(key, label, conv):
        if key not in d or not d[key].notna().any():
            return None
        x = d[key].dropna()
        top = x.resample('1D').max().dropna().nlargest(3)
        fm = (lambda v: _u(v)) if conv else (lambda v: f'{v:.1f} PSU')
        groups.append((label, [(f'{t:%b %-d, %Y}', fm(v)) for t, v in top.items()]))
        return x.loc[top.index[0]:top.index[0] + pd.Timedelta('23h59min')].idxmax()
    t = add('wl1_m', 'Highest water, ocean side', True)
    if t is not None:
        L = [f'At {t:%-I:%M %p}.'] + wy.high_water_lines(t)
        m = d['wl2_m'].loc[t - pd.Timedelta('2h'):t + pd.Timedelta('3h')].max() if 'wl2_m' in d else np.nan
        if m == m:
            L.append(theme.H(f'The marsh side of the gate only reached {_u(m)}: the gate held back {_u(d["wl1_m"][t] - m)}.'))
        backs['Highest water, ocean side'] = (f'Why {t:%b %-d}?', L, src)
    t5 = add('wl5_m', 'Highest water, Casco Ave', True)
    if t5 is not None:
        L = [f'At {t5:%-I:%M %p}.']
        w = d['wl1_m'].loc[t5 - pd.Timedelta('8h'):t5].dropna() if 'wl1_m' in d else pd.Series(dtype=float)
        if len(w):
            lag = (t5 - w.idxmax()).total_seconds() / 3600
            L[0] = f'At {t5:%-I:%M %p}, {lag:.0f} hour{"" if round(lag) == 1 else "s"} after high water at the gate: it takes that long to work up the marsh.'
        r = d['rain_mm'].loc[t5 - pd.Timedelta('24h'):t5].sum() if 'rain_mm' in d else np.nan
        if r == r and r >= 6:
            L.append(f'{r / 25.4:.2f} in of rain had fallen in the day before, draining into the marsh from the land side too.')
        b = d['wl5_m'].loc[t5 - pd.Timedelta('72h'):t5 - pd.Timedelta('24h')].median()
        if b == b:
            L.append(theme.H(f'That was {_u(d["wl5_m"][t5] - b)} above where the water had been standing.'))
        backs['Highest water, Casco Ave'] = (f'Why {t5:%b %-d}?', L, src)
    if 'rain_mm' in d and groups and groups[0][0] == 'Wettest day':
        day = d['rain_mm'].resample('1D').sum().idxmax()
        r = d['rain_mm'].loc[day:day + pd.Timedelta('23h59min')]
        wet = r[r > 0]
        L = [f'Rain from {wet.index.min():%-I %p} to {wet.index.max():%-I %p}, with {r.resample("1h").sum().max() / 25.4:.2f} in in the heaviest hour.']
        pl = wy.pressure_line(wy._ce().get('pres'), day + pd.Timedelta('12h'))
        if pl:
            L.append(pl.replace('at the buoy', 'at the Camp Ellis buoy'))
        if 'wl5_m' in d:
            up = d['wl5_m'].loc[day + pd.Timedelta('1D'):day + pd.Timedelta('2D')].max() - d['wl5_m'].loc[day - pd.Timedelta('1D'):day].max()
            if up == up and up > .05:
                L.append(theme.H(f'The water at Casco Avenue peaked {_u(up)} higher the next day than the day before the rain.'))
        backs['Wettest day'] = (f'Why {day:%b %-d}?', L, src)
    return groups, backs


def _ram():
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sonde'))
        import why as wy
        return wy._sources().get('ram')
    except Exception:
        return None


def woods_vs_island(df):
    """How much warmer or colder the woods are than Ram Island at each hour of the day, by season."""
    d = bc.naive(df)
    ram = _ram()
    if 'air_temp_c' not in d or ram is None or 'ram_temperature' not in ram:
        return None, {}
    w = d['air_temp_c'].dropna()
    w = w[~w.index.duplicated()].resample('1h').mean()
    r = pd.to_numeric(ram['ram_temperature'], errors='coerce')
    r = r[~r.index.duplicated()].resample('1h').mean()
    j = (w - r).dropna()
    if len(j) < 24 * 30:
        return None, {}
    data, info = [], {}
    for name, months, col in (('Summer', (6, 7, 8), '#F79026'), ('Fall', (9, 10, 11), '#F26649'), ('Winter', (12, 1, 2), '#0096D6'), ('Spring', (3, 4, 5), '#2E9B80')):
        s = j[j.index.month.isin(months)]
        if len(s) < 24 * 20:
            continue
        g = s.groupby(s.index.hour).mean()
        info[name] = (float(g.max()), float(g.min()))
        data.append(dict(type='scatter', mode='lines+markers', name=name, x=list(g.index), y=cl(g.values), meta='dtemp',
                         line=dict(color=col, width=3), marker=dict(size=5), hovertemplate='%{y:+.1f} TUNIT<extra>' + name + '</extra>'))
    fig = dict(data=data, layout=dict(height=340, margin=dict(l=60, r=20, t=40, b=40), legend=dict(orientation='h', y=1.14, x=0),
                                      xaxis=dict(title='time of day', **HOURS),
                                      yaxis=dict(title='Woods minus Ram Island (TUNIT)', zeroline=True, zerolinecolor='#525D63', zerolinewidth=1.5)))
    return fig, info


def _oob_highs(df):
    """Each high tide at the ocean side of the gate, with the peak and the rise it caused at every spot."""
    d = bc.naive(df)
    if 'wl1_m' not in d:
        return pd.DataFrame()
    oc = d['wl1_m'].dropna()
    oc = oc[~oc.index.duplicated()]
    hi = oc[oc == oc.rolling('8h', center=True).max()]
    hi = hi[hi > oc.quantile(.6)]
    hi = hi[~(hi.index.to_series().diff() < pd.Timedelta(hours=6))]
    hi = hi[hi.index < oc.index.max() - pd.Timedelta(hours=2)]    # the latest tide may not have peaked yet
    rows = []
    for t in hi.index:
        r = {'t': t}
        for k, _, _ in SPOTS:
            s = d[k] if k in d else pd.Series(dtype=float)
            w = s[(s.index > t - pd.Timedelta(hours=2)) & (s.index < t + pd.Timedelta(hours=3))].dropna()
            pre = s[(s.index > t - pd.Timedelta(hours=7)) & (s.index <= t - pd.Timedelta(hours=2))].dropna()
            r[k] = float(w.max()) if len(w) else np.nan
            r[k + '_rise'] = float(w.max() - pre.min()) if len(w) and len(pre) else np.nan
        rows.append(r)
    return pd.DataFrame(rows).set_index('t') if rows else pd.DataFrame()


def oob_gate(df):
    """Each high tide on the ocean side of the gate (across) against the marsh side (up)."""
    T = _oob_highs(df)
    if len(T) < 3:
        return None, {}
    T = T.dropna(subset=['wl1_m', 'wl2_m'])
    x, y = T['wl1_m'], T['wl2_m']
    lo, hi_ = float(min(x.min(), y.min())) - .1, float(x.max()) + .1
    b = x.idxmax()
    gap = x - y
    fig = dict(data=[dict(type='scatter', mode='lines', x=[lo, hi_], y=[lo, hi_], xmeta='len', meta='len', line=dict(color='#F79026', dash='dash', width=1.5),
                          name='Same height on both sides', hoverinfo='skip'),
                     dict(type='scatter', mode='markers', x=cl(x), y=cl(y), xmeta='len', meta='len', marker=dict(size=12, color='#163E70'), name='One high tide',
                          customdata=[f'{t:%b %-d, %-I:%M %p}' for t in T.index], hovertemplate='%{customdata}<br>ocean side %{x:.1f} LUNIT · marsh side %{y:.1f} LUNIT<extra></extra>')],
               layout=dict(height=360, margin=dict(l=60, r=20, t=40, b=50), legend=dict(orientation='h', y=1.14, x=0),
                           xaxis=dict(title='High tide, ocean side (LUNIT above NAVD88)'), yaxis=dict(title='Marsh side (LUNIT)')))
    fig['data'].append(dict(type='scatter', mode='markers', x=[round(float(x[b]), 3)], y=[round(float(y[b]), 3)], xmeta='len', meta='len',
                            marker=dict(size=15, color='#F26649', line=dict(color='#fff', width=2)), name=f'Biggest tide so far ({b:%b %-d})', hoverinfo='skip'))
    small = gap[x < x.quantile(.6)]
    return fig, dict(ordinary=float(small.median()) if len(small) else float(gap.median()), big=float(gap[b]), when=f'{b:%b %-d}')


def oob_rise_table(df):
    """How much each high tide raised the water at each spot, as a shaded table."""
    T = _oob_highs(df)
    if len(T) < 3:
        return None
    T = T[T['wl3_m_rise'].notna()].tail(14)
    if len(T) < 2:
        return None
    z = [[None if v != v else round(float(v), 2) for v in T[k + '_rise'].clip(lower=0)] for k, _, _ in SPOTS]
    x = [f'{t:%b %-d}<br>{t:%-I %p}'.replace('AM', 'am').replace('PM', 'pm') for t in T.index]
    fig = dict(data=[dict(type='heatmap', z=z, x=x, y=['Gate, ocean side', 'Gate, marsh side', 'Randall Ave', 'Ancona Ave', 'Casco Ave'], meta='len', colorscale=[[0, '#F4F9FB'], [.5, '#7DB7D2'], [1, '#0B2A4A']],
                          zmin=0, texttemplate='%{z:.1f}', textfont=dict(size=11), showscale=False, xgap=2, ygap=2,
                          hovertemplate='%{y}, high tide %{x}: rose %{z:.1f} LUNIT<extra></extra>')],
               layout=dict(height=300, margin=dict(l=120, r=10, t=10, b=50), xaxis=dict(type='category', tickfont=dict(size=10)),
                           yaxis=dict(autorange='reversed')))
    return fig


TIDE_BEATS = [('M2', 12.4206012, 'M2 · main lunar (twice a day)'), ('S2', 12.0, 'S2 · main solar'), ('N2', 12.65834751, 'N2 · Moon’s distance'),
              ('K1', 23.93447213, 'K1 · daily'), ('O1', 25.81933871, 'O1 · daily lunar'), ('M4', 6.210300601, 'M4 · shallow water'), ('M6', 4.140200401, 'M6 · shallow water')]


def tide_fingerprint(df, col='water_level_m'):
    """Harmonic fit of the last 30 days of water level: the measured water against a tide-only prediction, and the strength of each tidal beat."""
    d = bc.naive(df)
    if col not in d:
        return None, None, {}
    y = pd.to_numeric(d[col], errors='coerce').dropna()
    y = y[~y.index.duplicated()].resample('15min').mean().dropna()
    y = y[y.index > y.index.max() - pd.Timedelta(days=30)]
    if len(y) < 4 * 24 * 10:
        return None, None, {}
    t = (y.index - pd.Timestamp('2026-01-01')).total_seconds() / 3600
    X = [np.ones(len(t))]
    for _, P, _ in TIDE_BEATS:
        X += [np.cos(2 * np.pi / P * t), np.sin(2 * np.pi / P * t)]
    X = np.array(X).T
    b, *_ = np.linalg.lstsq(X, y.values, rcond=None)
    fit = pd.Series(X @ b, index=y.index)
    amp = [float(np.hypot(b[1 + 2 * i], b[2 + 2 * i])) for i in range(len(TIDE_BEATS))]
    r2 = float(1 - ((y - fit) ** 2).sum() / ((y - y.mean()) ** 2).sum())
    seg = y[y.index > y.index.max() - pd.Timedelta(days=8)]
    x = [i.strftime('%Y-%m-%d %H:%M') for i in seg.index]
    f1 = dict(data=[dict(type='scatter', mode='lines', x=x, y=cl(seg.values), meta='len', name='Measured', line=dict(color='#163E70', width=2),
                         hovertemplate='%{y:.2f} LUNIT<extra>measured</extra>'),
                    dict(type='scatter', mode='lines', x=x, y=cl(fit.reindex(seg.index).values), meta='len', name='Tide-only prediction',
                         line=dict(color='#F26649', width=2, dash='dot'), hovertemplate='%{y:.2f} LUNIT<extra>tide only</extra>')],
              layout=dict(height=320, margin=dict(l=60, r=10, t=40, b=40), legend=dict(orientation='h', y=1.14, x=0), xaxis=dict(type='date'),
                          yaxis=dict(title='Water level (LUNIT)')))
    f2 = dict(data=[dict(type='bar', orientation='h', y=[n for _, _, n in TIDE_BEATS], x=[round(a, 4) for a in amp], xmeta='len', marker=dict(color='#2E9B80'),
                         hovertemplate='%{x:.2f} LUNIT<extra></extra>')],
              layout=dict(height=280, margin=dict(l=200, r=10, t=10, b=44), showlegend=False, yaxis=dict(autorange='reversed'),
                          xaxis=dict(title='Strength of each beat (LUNIT)', rangemode='tozero')))
    return f1, f2, dict(r2=r2, m4=amp[5] / amp[0] if amp[0] else 0)
