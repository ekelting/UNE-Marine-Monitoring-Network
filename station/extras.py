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
SPOTS = [('wl1_m', 'Tide gate, ocean side', '#0B2A4A'), ('wl2_m', 'Tide gate, marsh side', '#163E70'), ('wl3_m', 'Randall Ave', '#0096D6'),
         ('wl4_m', 'Ancona Ave', '#2E9B80'), ('wl5_m', 'Casco Ave', '#8FD9BF')]


def oob_tide(df, days=3):
    """Water level at the five spots over the last few days (above NAVD88)."""
    d = bc.naive(df)
    end = d.index.max()
    w = d[d.index > end - pd.Timedelta(days=days)]
    data = []
    for k, n, c in SPOTS:
        if k in w and w[k].notna().any():
            s = w[k]
            data.append(dict(type='scatter', mode='lines', name=n, x=[t.strftime('%Y-%m-%d %H:%M') for t in s.index], y=cl(s.values), meta='len',
                             connectgaps=False, line=dict(color=c, width=2.5), hovertemplate='%{y:.2f} LUNIT<extra>' + n + '</extra>'))
    if not data:
        return None
    return dict(data=data, layout=dict(height=360, margin=dict(l=60, r=20, t=50, b=40), hovermode='x unified', legend=dict(orientation='h', y=1.18, x=0),
                                       xaxis=dict(type='date'), yaxis=dict(title='Water level above NAVD88 (LUNIT)')))


def _dist_m(a, b):
    R = 6371000
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    return 2 * R * math.asin(math.sqrt(math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2))


def oob_distance():
    """How far each spot is from the tide gate, walking up the marsh (straight lines between neighbouring spots)."""
    P = bc.CFG.get('positions') or []
    if len(P) < 3:
        return None
    pts = [(p['lat'], p['lon']) for p in P]
    cum = [0.0]
    for i in range(1, len(pts)):
        cum.append(cum[-1] + _dist_m(pts[i - 1], pts[i]))
    cols = ['#0B2A4A', '#163E70', '#0096D6', '#2E9B80', '#8FD9BF', '#F26649']
    names = [p['label'].split('. ', 1)[-1] for p in P]
    what = ['water level · salinity · rain', 'water level', 'water level', 'water level', 'water level', 'salinity']
    return dict(data=[dict(type='scatter', mode='lines', x=[0, cum[-1]], y=[0, 0], line=dict(color='#C9C7BF', width=4), hoverinfo='skip', showlegend=False),
                      dict(type='scatter', mode='markers+text', x=cum, y=[0] * len(cum), text=[str(i + 1) for i in range(len(cum))], textposition='middle center',
                           textfont=dict(color='#fff', size=11), marker=dict(size=24, color=cols[:len(cum)], line=dict(color='#fff', width=2)), showlegend=False,
                           hoverinfo='skip')],
                layout=dict(height=200, margin=dict(l=10, r=10, t=10, b=10), xaxis=dict(showticklabels=False, zeroline=False, showgrid=False, range=[-cum[-1] * .1, cum[-1] * 1.1]),
                            yaxis=dict(visible=False, range=[-1.2, 1.6]),
                            annotations=[dict(x=k, y=(.5 if i % 2 == 0 else -.55), yanchor='bottom' if i % 2 == 0 else 'top', showarrow=False, align='center', font=dict(size=11),
                                              text=f"<b>{n.replace('New Salt Road tide gate, ', 'Tide gate, ')}</b><br>{'at the gate' if k < 1 else '{len:%.0f:9}' % k}<br>{w}")
                                         for i, (k, n, w) in enumerate(zip(cum, names, what))]))


def _daily(df):
    d = bc.naive(df)
    g = d.resample('1D')
    D = pd.DataFrame(index=g.size().index)
    for k, *_ in SPOTS:
        if k in d:
            D[k] = g[k].max()
    for k in ('sala_psu', 'salb_psu'):
        if k in d:
            D[k] = g[k].mean()
    if 'rain_mm' in d:
        D['rain_mm'] = g['rain_mm'].sum(min_count=1)
    return D.dropna(how='all')


def oob_every_day(df):
    """Day by day: one square per day, with a pill per measurement."""
    import envfull
    import wxfull
    D = _daily(df)
    if not len(D):
        return ''
    get = lambda t, k: D.loc[t, k] if t in D.index and k in D and D.loc[t, k] == D.loc[t, k] else np.nan  # noqa: E731
    SEQ, TEAL = envfull.SEQ, envfull.TEAL
    blocks = []

    def block(title, note, col, ramp, word, conv, d, du, unit):
        if col not in D or not D[col].notna().any():
            return
        lo, hi = float(D[col].min()), float(D[col].max())
        fmt = lambda v: theme.uv(v, conv, d, du, f'{v:.{d}f} {unit}') if conv else f'{v:.{d}f} {unit}'  # noqa: E731
        uvt = lambda v: f'{{{conv}:{v:.3f}:{d}:{du}}}' if conv else f'{v:.{d}f} {unit}'  # noqa: E731

        def cell(t, dd):
            v = get(t, col)
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            return f'<span class="c" style="background:{theme.ramp_at(ramp, (v - lo) / ((hi - lo) or 1))}" data-uvt="{html.escape(dd + ": " + word + " " + uvt(v))}"></span>'
        k = f'<span>{fmt(lo)}</span><span class="gr" style="background:linear-gradient(90deg,{",".join(ramp)})"></span><span>{fmt(hi)}</span>'
        blocks.append((title, note, k, envfull._grid(D, cell)))
    groups = []
    for kk, n, _ in SPOTS:
        block(n, f'Each day’s highest water at {n}, above NAVD88.', kk, SEQ[1:], 'highest water', 'len', 2, 1, 'm')
    groups.append(('High water', blocks[:]))
    blocks.clear()
    block('Tide gate', 'Daily average salinity at the tide gate (ocean side).', 'sala_psu', TEAL, 'average', None, 1, 1, 'PSU')
    block('Tunis Ave', 'Daily average salinity up the marsh at Tunis Avenue.', 'salb_psu', TEAL, 'average', None, 1, 1, 'PSU')
    groups.append(('Salinity', blocks[:]))
    blocks.clear()
    block('Tide gate', 'Daily rain at the tide gate.', 'rain_mm', ['#E6F4FA', '#0096D6', '#163E70'], 'rain', 'rain', 1, 2, 'mm')
    groups.append(('Rain', blocks[:]))
    groups = [(g, b) for g, b in groups if b]
    if not groups:
        return ''

    def picker(bl, gid, hide):
        pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(t)}</button>' for i, (t, *_r) in enumerate(bl))
        body = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}"><p class="wxq">{q}</p><div class="wxkey">{k}</div>{g}</div>' for i, (_, q, k, g) in enumerate(bl))
        return f'<div class="mpick" id="{gid}"><div class="mpills-b"{" hidden" if hide else ""}>{pills}</div>{body}</div>'
    outer = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(g)}</button>' for i, (g, _) in enumerate(groups))
    inner = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}">{picker(b, f"mp-days{i}", len(b) < 2)}</div>' for i, (_, b) in enumerate(groups))
    return wxfull.CSS + f'<div class="mpick" id="mp-days" style="margin-top:18px"><div class="mpills-b">{outer}</div>{inner}</div>'


def oob_month_by_month(mmeas):
    """Month by month, grouped: water level, water temperature, salinity, rain; within each, a pill per spot."""
    groups = [('Water level', lambda n: n.startswith('Water level')), ('Water temperature', lambda n: n.startswith('Water temperature')),
              ('Salinity', lambda n: n.startswith('Salinity')), ('Rain', lambda n: n.startswith('Rain'))]
    blocks, names = [], []
    for g, test in groups:
        ms = [dict(m, name=(lambda x: x[:1].upper() + x[1:])(m['name'].split(', ', 1)[-1].replace('Rain (tide gate)', 'Tide gate'))) for m in mmeas if test(m['name']) and m['rows']]
        if not ms:
            continue
        names.append(g)
        blocks.append(theme.month_picker(f'mo{len(blocks)}', ms) if len(ms) > 1 else theme.month_picker(f'mo{len(blocks)}', ms).replace('<div class="mpills-b">', '<div class="mpills-b" hidden>', 1))
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(n)}</button>' for i, n in enumerate(names))
    body = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}">{b}</div>' for i, b in enumerate(blocks))
    return f'<div class="mpick mgroup" id="mp-mog"><div class="mpills-b">{pills}</div>{body}</div>'


def oob_highwater(df):
    """Each spot's highest water so far, placed along the marsh by distance from the tide gate, with a typical high tide."""
    P = bc.CFG.get('positions') or []
    d = bc.naive(df)
    ks = [k for k, _, _ in SPOTS if k in d and d[k].notna().any()]
    if len(P) < 5 or len(ks) < 3:
        return None, {}
    pts = [(p['lat'], p['lon']) for p in P[:5]]
    cum = [0.0]
    for i in range(1, 5):
        cum.append(cum[-1] + _dist_m(pts[i - 1], pts[i]))
    xp = [cum[0] - 12, cum[1] + 12] + cum[2:]
    dm = d[[k for k, _, _ in SPOTS]].resample('1D').max()
    full = dm.dropna()
    typ = [float(full[k].median()) if len(full) else float(dm[k].median()) for k, _, _ in SPOTS]
    tops = [(float(d[k].max()), d[k].idxmax()) for k, _, _ in SPOTS]
    data = [dict(type='scatter', mode='lines', x=xp, y=cl(typ), meta='len', line=dict(color='#9AA5AA', dash='dash', width=1.6), name='A typical day’s high tide',
                 hovertemplate='typical %{y:.1f} LUNIT<extra></extra>'),
            dict(type='scatter', mode='lines+markers+text', x=xp, y=cl([v for v, _ in tops]), meta='len', name='Highest so far',
                 line=dict(color='#7DB7D2', width=3), marker=dict(size=16, color=[c for _, _, c in SPOTS], line=dict(color='#fff', width=2)),
                 text=[f'{t:%b %-d}' for _, t in tops], textposition='top center', textfont=dict(size=11, color='#525D63'),
                 customdata=[f'{n}, {t:%b %-d %-I:%M %p}' for (_, n, _), (_, t) in zip(SPOTS, tops)],
                 hovertemplate='%{customdata}<br><b>%{y:.1f} LUNIT</b><extra></extra>', cliponaxis=False)]
    lo = min(typ) - (max(v for v, _ in tops) - min(typ)) * .35
    names = ['Ocean', 'Marsh', 'Randall', 'Ancona', 'Casco']
    ann = [dict(x=x, y=0, yref='paper', yanchor='bottom', showarrow=False, text=n, font=dict(size=11, color='#525D63'),
                xanchor='right' if i == 0 else ('left' if i == 1 else 'center')) for i, (x, n) in enumerate(zip(xp, names))]
    ann.append(dict(x=(cum[0] + cum[1]) / 2, y=.5, yref='paper', xanchor='left', xshift=6, showarrow=False, text='tide<br>gate', align='left', font=dict(size=10, color='#525D63')))
    lay = dict(height=380, margin=dict(l=60, r=30, t=70, b=30), legend=dict(orientation='h', y=1.25, x=0), hovermode='closest',
               xaxis=dict(showticklabels=False, showgrid=False, zeroline=False, range=[xp[0] - cum[-1] * .06, cum[-1] * 1.06]),
               yaxis=dict(title='Water level above NAVD88 (LUNIT)'), annotations=ann,
               shapes=[dict(type='line', x0=(cum[0] + cum[1]) / 2, x1=(cum[0] + cum[1]) / 2, y0=0, y1=1, yref='paper', line=dict(color='#525D63', width=4), opacity=.45)])
    return dict(data=data, layout=lay), dict(cut=tops[0][0] - tops[1][0])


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
