"""
make_dashboard.py - builds the dashboard page (index.html), a single self-contained
page (works offline, just double-click it). Called by update_buoy_report.py.
"""
import datetime as dt
import html
import json

import numpy as np
import pandas as pd

import buoy_core as bc
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'shared'))
import mapjs  # noqa: E402
import chartfit  # noqa: E402
import minipage  # noqa: E402
import wavefull  # noqa: E402
import explain  # noqa: E402
import theme  # noqa: E402
_sys.path.append(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'sonde'))
import why  # noqa: E402

# palette (validated reference palette from the dataviz method)
# Coastal modern chart colors: bright blues (no teal), the page's sun yellow and coral for accents
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    '#163E70', '#F26649', '#0096D6', '#F79026', '#9E3D96', '#2E9B80', '#675894', '#860038')
SEQ = ['#E6F3F8', '#BFE0EC', '#7DB7D2', '#3FA9D8', '#0096D6', '#0B6AA8', '#163E70']   # UNE blues, light to dark

VIBES = bc.VIBES


def vibe(hs):
    for lim, e, name, desc in VIBES:
        if hs < lim:
            return e, name, desc
    return VIBES[-1][1:]


def _clean(v):
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if isinstance(v, (float, np.floating)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, (np.integer,)):
        return int(v)
    return v


def _ts(idx):
    return [t.strftime('%Y-%m-%d %H:%M') for t in idx]


MORE_ROW = ' class="more hidden"'


def esc_js(t):
    return str(t).replace('<', '').replace('>', '')


def _fig(traces, layout):
    return {'data': traces, 'layout': layout}


def build_figs(S, bd):
    st, mo, ev, hr, dy = S['stats'], S['monthly'], S['storms'], S['hourly'], S['daily']
    mo = mo[~mo['partial']].reset_index(drop=True)
    figs = {}
    H = hr.copy()
    H = bc.naive(H)

    # 1) timeline --------------------------------------------------------------
    dmax = H['hs'].resample('1D').max()
    shapes = []
    for r in ev.itertuples() if len(ev) else []:
        shapes.append(dict(type='rect', xref='x', yref='paper', x0=r.start.strftime('%Y-%m-%d %H:%M'),
                           x1=(r.end + pd.Timedelta(hours=1)).strftime('%Y-%m-%d %H:%M'), y0=0, y1=1,
                           fillcolor=ORANGE, opacity=0.2, line=dict(width=0), layer='below'))
    figs['timeline'] = _fig([
        dict(type='scatter', mode='lines', name='Hourly wave height', x=_ts(H.index), y=_clean(H['hs'].tolist()),
             line=dict(color=BLUE, width=1.2), meta='len',
             hovertemplate='%{x|%b %d %Y, %H:%M}<br><b>%{y:.1f} UNIT</b><extra></extra>'),
        dict(type='scatter', mode='markers', name='Daily peak', x=[d.strftime('%Y-%m-%d 12:00') for d in dmax.index],
             y=_clean(dmax.tolist()), marker=dict(color=ORANGE, size=5), meta='len', visible='legendonly',
             hovertemplate='%{x|%b %d %Y}: peak %{y:.1f} UNIT<extra></extra>'),
    ], dict(shapes=shapes, yaxis=dict(title='Wave height, Hs (UNIT)', rangemode='tozero'), 
            xaxis=dict(rangeslider=dict(visible=True, thickness=0.07), type='date',
                       rangeselector=dict(buttons=[dict(count=7, label='1 wk', step='day', stepmode='backward'),
                                                   dict(count=1, label='1 mo', step='month', stepmode='backward'),
                                                   dict(count=3, label='3 mo', step='month', stepmode='backward'),
                                                   dict(step='all', label='All')])),
            legend=dict(orientation='h', y=1.12, x=1, xanchor='right'), height=430))

    # 2) calendar heatmap -------------------------------------------------------
    d = dy.loc[dy['n_waves_obs'] >= 8, 'hs_mean'].copy()
    d.index = pd.to_datetime(d.index)
    months = pd.period_range(d.index.min(), d.index.max(), freq='M')
    z, txt = [], []
    for p in months:
        row, trow = [], []
        for day in range(1, 32):
            try:
                t = pd.Timestamp(year=p.year, month=p.month, day=day)
            except ValueError:
                row.append(None)
                trow.append('')
                continue
            v = d.get(t, np.nan)
            row.append(None if pd.isna(v) else round(float(v), 3))
            trow.append(t.strftime('%a %b %d, %Y'))
        z.append(row)
        txt.append(trow)
    figs['calendar'] = _fig([dict(
        type='heatmap', z=z, x=list(range(1, 32)), y=[p.strftime('%b %Y') for p in months], text=txt,
        colorscale=[[i / (len(SEQ) - 1), c] for i, c in enumerate(SEQ)], xgap=2, ygap=2, meta='len',
        zmin=0, zmax=float(np.nanpercentile(d.values, 98)),
        colorbar=dict(title=dict(text='Daily average wave height (UNIT)', side='right'), thickness=10, len=0.9),
        hovertemplate='%{text}<br>average wave height <b>%{z:.1f} UNIT</b><extra></extra>')],
        dict(margin=dict(l=80, r=20, t=20, b=50), yaxis=dict(autorange='reversed', fixedrange=True, title='Month'), xaxis=dict(title='Day of the month', dtick=5, fixedrange=True),
             height=max(260, 34 * len(months) + 90)))

    # 3) monthly ---------------------------------------------------------------
    # Month by month: a box plot of every hourly wave height in the month (box = middle half of hours, line = median,
    # whiskers = 5th to 95th percentile), with the month's single biggest hour as an orange dot.
    Hm = H['hs'].dropna()
    per = Hm.index.to_period('M')
    lab_of = {pd.Period(r.month, 'M') if not isinstance(r.month, pd.Period) else r.month: r.label for r in mo.itertuples()} if 'month' in mo else {}
    bx = dict(x=[], q1=[], median=[], q3=[], lowerfence=[], upperfence=[], mean=[])
    mx_x, mx_y = [], []
    for p_, g in Hm.groupby(per):
        if len(g) < 24 * 7:
            continue
        lab = lab_of.get(p_) or p_.strftime('%b %Y')
        q = g.quantile([.05, .25, .5, .75, .95]).values
        for k_, v_ in zip(['lowerfence', 'q1', 'median', 'q3', 'upperfence'], q):
            bx[k_].append(round(float(v_), 3))
        bx['mean'].append(round(float(g.mean()), 3)); bx['x'].append(lab)
        mx_x.append(lab); mx_y.append(round(float(g.max()), 3))
    figs['monthly'] = _fig([
        dict(type='box', name='Hourly wave heights', marker=dict(color=BLUE), fillcolor=BLUE + '55', line=dict(color=BLUE, width=1.5),
             boxmean=True, meta='len', hoverinfo='y', **bx),
        dict(type='scatter', mode='markers', name='Biggest hour', x=mx_x, y=mx_y, meta='len',
             marker=dict(color=ORANGE, size=9, symbol='diamond'), hovertemplate='%{x}: biggest %{y:.1f} UNIT<extra></extra>'),
    ], dict(yaxis=dict(title='Wave height, Hs (UNIT)', rangemode='tozero'), xaxis=dict(type='category'),
            legend=dict(orientation='h', y=1.14, x=1, xanchor='right'), height=400))
    figs['energy'] = _fig([dict(
        type='bar', x=mo['label'].tolist(), y=_clean((mo['energy_mj_m'] / 3.6).tolist()), marker=dict(color=BLUE),
        text=[f"{v / 3.6:,.0f}" for v in mo['energy_mj_m']], textposition='outside', cliponaxis=False,
        customdata=_clean(mo['storms'].tolist()),
        hovertemplate='%{x}<br><b>%{y:,.0f} kWh</b> per meter of coastline<br>%{customdata} storm event(s)<extra></extra>')],
        dict(yaxis=dict(title='Wave energy (kWh per meter of coastline)'), height=340, showlegend=False))

    # 4) wave rose --------------------------------------------------------------
    ro = S['rose']
    rose_tr = []
    import re
    def _ftlabel(c):
        nums = [float(x) for x in re.findall(r'[\d.]+', c)]
        f = [f"{bc.ft(x):.0f}" if bc.ft(x) >= 3 else f"{bc.ft(x):.1f}".rstrip('0').rstrip('.') for x in nums]
        return f"{{rng:len:{nums[0]}:{nums[1]}}}" if len(nums) == 2 else f"{{rng:len:{nums[0]}:}}"
    for i, col in enumerate(ro.columns):
        rose_tr.append(dict(type='barpolar', name=_ftlabel(col), r=_clean(ro[col].tolist()), theta=list(ro.index),
                            marker=dict(color=SEQ[min(i + 1, len(SEQ) - 1)], line=dict(width=1, color='rgba(0,0,0,0)')),
                            hovertemplate='from %{theta}: %{r:.1f}% of the time<extra>' + _ftlabel(col) + '</extra>'))
    figs['rose'] = _fig(rose_tr, dict(
        polar=dict(domain=dict(x=[0, 0.62]), angularaxis=dict(direction='clockwise', rotation=90),
                   radialaxis=dict(ticksuffix='%', angle=90)),
        legend=dict(title=dict(text='Wave height'), orientation='v', x=0.72, y=0.5, yanchor='middle'), height=420))

    # 5) pressure + waves (stacked panels, shared time axis — no dual axis) -----
    P = bd.met['pres'].resample('1h').mean()
    P = bc.naive(P)
    W = H['wspd'] * 2.23694        # m/s → mph
    figs['pressure'] = _fig([
        dict(type='scattergl', mode='lines', name='Pressure', x=_ts(P.index), y=_clean(P.tolist()),
             line=dict(color=VIOLET, width=1.4), xaxis='x', yaxis='y3',
             meta='hpa', hovertemplate='%{x|%b %d %H:%M}<br>%{y:.PRESD} PRESU<extra></extra>'),
        dict(type='scattergl', mode='lines', name='Wind', x=_ts(H.index), y=_clean(W.tolist()),
             line=dict(color=AQUA, width=1.1), xaxis='x', yaxis='y2',
             meta='mph', hovertemplate='%{x|%b %d %H:%M}<br>%{y:.0f} SPDU wind (estimated)<extra></extra>'),
        dict(type='scattergl', mode='lines', name='Wave height', x=_ts(H.index), y=_clean(H['hs'].tolist()),
             line=dict(color=BLUE, width=1.1), xaxis='x', yaxis='y', meta='len',
             hovertemplate='%{x|%b %d %H:%M}<br>%{y:.1f} UNIT<extra></extra>'),
    ], dict(yaxis3=dict(title='Air pressure (PRESU)', domain=[0.70, 1], anchor='x'),
            yaxis2=dict(title='Wind speed* (SPDU)', domain=[0.36, 0.64], anchor='x', rangemode='tozero'),
            yaxis=dict(title='Wave height, Hs (UNIT)', domain=[0, 0.30]),
            showlegend=False, height=560))

    # 8) where is the buoy? live map (free OpenStreetMap/CARTO tiles — no account or key needed)
    M = bd.met[['lat', 'lon']].dropna()
    if len(M):
        lat0 = bc.CFG.get('mooring_lat') or float(M['lat'].median())
        lon0 = bc.CFG.get('mooring_lon') or float(M['lon'].median())
        last = M.iloc[-1]
        wk = M.loc[M.index[-1] - pd.Timedelta(days=7):].resample('1h').mean().dropna()
        tr = [dict(type='scattermap', mode='lines', name='Last 7 days of drift', lat=_clean(wk['lat'].tolist()),
                   lon=_clean(wk['lon'].tolist()), line=dict(color=BLUE, width=2), hoverinfo='skip'),
              dict(type='scattermap', mode='markers', name='Mooring (anchor)', lat=[lat0], lon=[lon0],
                   marker=dict(size=11, color=VIOLET), hovertemplate='⚓ Mooring<br>%{lat:.5f}, %{lon:.5f}<extra></extra>'),
              dict(type='scattermap', mode='markers', name='Buoy now', lat=[float(last['lat'])], lon=[float(last['lon'])],
                   marker=dict(size=16, color=ORANGE),
                   hovertemplate=f'🛟 {esc_js(bc.SITE_SHORT)} buoy — latest position<br>%{{lat:.5f}}, %{{lon:.5f}}<extra></extra>')]
        for sis in bc.SISTER_SITES:
            if sis.get('lat') and sis.get('lon'):
                tr.append(dict(type='scattermap', mode='markers+text', name=sis['label'], lat=[sis['lat']], lon=[sis['lon']],
                               text=[sis['label']], textposition='top center', marker=dict(size=10, color='#8a8984'),
                               hovertemplate=esc_js(sis['label']) + '<extra></extra>'))
        figs['_mapdata'] = mapjs.mapdata(
            dict(lat=float(last['lat']), lon=float(last['lon']), kind='wave', label=bc.SITE_SHORT,
                 sub=f'Sofar Spotter {bc.SPOTTER_ID} — latest position'),
            bc.SISTER_SITES, track=[[round(a_, 5), round(b_, 5)] for a_, b_ in zip(wk['lat'], wk['lon'])], anchor=[lat0, lon0])

    # 6) spectrum by season -----------------------------------------------------
    sp = bd.spec
    if len(sp):
        sp = sp.copy()
        sp.index = pd.DatetimeIndex(sp.index)
        f = np.array(sp.columns, float)
        keep = (f >= 0.04) & (f <= 0.5)
        seasons = {'Winter (Dec–Feb)': [12, 1, 2], 'Spring (Mar–May)': [3, 4, 5],
                   'Summer (Jun–Aug)': [6, 7, 8], 'Fall (Sep–Nov)': [9, 10, 11]}
        cols = [BLUE, '#6A9F2A', ORANGE, YELLOW]
        tr = []
        for (name, ms), c in zip(seasons.items(), cols):
            sub = sp[sp.index.month.isin(ms)]
            if len(sub) < 96:
                continue
            ok = (sub.notna().mean() >= 0.5).values      # ignore frequency bins most spectra don't have
            mean = np.where(ok, sub.mean().values, np.nan)[keep]
            tr.append(dict(type='scatter', mode='lines', name=name, x=_clean((1 / f[keep]).tolist()),
                           y=_clean(mean.tolist()), line=dict(color=c, width=2.2, shape='spline'),
                           meta='m2', hovertemplate='%{x:.1f}-second waves: %{y:.3f} M2U<extra>' + name + '</extra>'))
        figs['spectrum'] = _fig(tr, dict(
            xaxis=dict(title='Wave period — seconds between crests', range=[2, 25], dtick=2),
            yaxis=dict(title='Wave energy density (M2U)'), legend=dict(orientation='h', y=1.14, x=1, xanchor='right'),
            height=380))

    # 7) buoy health ------------------------------------------------------------
    M = bd.met[['humid', 'batt']].resample('6h').mean()
    M = bc.naive(M)
    figs['health'] = _fig([
        dict(type='scatter', mode='lines', name='Hull humidity', x=_ts(M.index), y=_clean(M['humid'].tolist()),
             line=dict(color=AQUA, width=2), yaxis='y2', hovertemplate='%{x|%b %d}: %{y:.0f}% humidity<extra></extra>'),
        dict(type='scatter', mode='lines', name='Battery', x=_ts(M.index), y=_clean(M['batt'].tolist()),
             line=dict(color=GREEN, width=2), yaxis='y', hovertemplate='%{x|%b %d}: %{y:.2f} V<extra></extra>'),
    ], dict(yaxis2=dict(title='Hull humidity (%)', domain=[0.55, 1], rangemode='tozero', anchor='x'),
            yaxis=dict(title='Battery voltage (V)', domain=[0, 0.45]), showlegend=False, height=380))
    return figs


CAT = [BLUE, AQUA, '#163E70', '#7DB7D2', ORANGE, GREEN, VIOLET, RED]


def build_sensor_figs(SS):
    """Figures + HTML for the Smart Mooring section. Returns (figs, html_block, tiles)."""
    import sensors as sn
    esc = html.escape
    if not SS or not SS.get('has'):
        block = ('<div class="card"><p style="margin:0">🔌 No Smart Mooring sensor data has arrived yet. Once Sofar reports '
                 'subsurface temperature, dissolved oxygen or current readings for this buoy, charts appear here automatically.</p></div>')
        return {}, block, [], {}
    figs, parts, tiles = {}, [], []
    gparts = {}
    H = SS['hourly'].copy()
    H = bc.naive(H)
    x = _ts(H.index)
    groups = []
    for s in SS['series']:
        if s['group'] not in groups:
            groups.append(s['group'])
    for g in groups:
        ser = [s for s in SS['series'] if s['group'] == g]
        if g in ('cur_dir', 'diag'):
            continue
        emoji, name, _ = sn.GROUPS[g]
        if g == 'other':
            name = ', '.join(sorted({s['name'] for s in ser}))[:80]
        units = ser[0]['units']
        tr = []
        unit_lbl = esc('cm/s' if g == 'cur_speed' else units)
        SCOL = ['#163E70', '#0096D6', '#F26649', '#2E9B80', '#675894']
        depths = bc.CFG.get('sensor_depths', {})          # optional: {"1": "2 m", ...} in site.json
        is_t = g == 'temp' and 'c' in units.lower()
        u_show = 'DEGU' if is_t else unit_lbl
        rank = {}
        if g == 'temp' and len(ser) > 1 and not depths:   # summer layering tells us the order on the line: warmest = shallowest
            summ = {s['col']: H[s['col']][H.index.month.isin([6, 7, 8])].mean() for s in ser}
            if all(v == v for v in summ.values()):
                tags = ['shallowest', 'middle', 'deepest'] if len(ser) == 3 else ['shallower', 'deeper'] if len(ser) == 2 else []
                for j, c in enumerate(sorted(summ, key=summ.get, reverse=True)):
                    if j < len(tags):
                        rank[c] = tags[j]
        for i, s in enumerate(ser):
            yy = H[s['col']] * (100 if g == 'cur_speed' else 1)
            dly = yy.resample('1D').mean()
            inst = sn.instrument(s['dtype'])
            nm = inst[:1].upper() + inst[1:]
            if str(s['pos']) in depths:
                nm += f" ({depths[str(s['pos'])]} down)"
            elif s['col'] in rank:
                nm += f" ({rank[s['col']]})"
            if g == 'other':
                nm += f" · {s['name']}"
            tr.append(dict(type='scatter', mode='lines', name=nm, legendgroup=nm, meta='temp' if is_t else None,
                           x=[d.strftime('%Y-%m-%d 12:00') for d in dly.index], y=_clean(dly.tolist()),
                           line=dict(color=SCOL[i % len(SCOL)], width=2), connectgaps=False,
                           hovertemplate='%{x|%b %d %Y}<br>daily average <b>%{y:.1f} ' + u_show + '</b><extra>' + esc(nm) + '</extra>'))
        shapes = []
        ul = units.lower()
        if g == 'do_conc' and ('mg' in ul or 'mol' in ul):
            k = 1 / sn.UMOL_TO_MGL if 'mol' in ul else 1
            for lvl, lab, col in [(sn.DO_STRESS_MGL * k, 'stress (5 mg/L)', YELLOW), (sn.DO_HYPOXIC_MGL * k, 'hypoxic (2 mg/L)', RED)]:
                shapes.append(dict(type='line', xref='paper', x0=0, x1=1, y0=lvl, y1=lvl,
                                   line=dict(color=col, width=1.5, dash='dash')))
                tr.append(dict(type='scatter', mode='lines', x=[None], y=[None], name=lab,
                               line=dict(color=col, width=1.5, dash='dash'), hoverinfo='skip'))
        fid = f'sens_{g}'
        figs[fid] = _fig(tr, dict(shapes=shapes, yaxis=dict(title=f"{name} ({'DEGU' if is_t else ('cm/s' if g == 'cur_speed' else units)})"),
                                  xaxis=dict(type='date'), margin=dict(l=60, r=20, t=80, b=40),
                                  legend=dict(orientation='h', y=1.02, yanchor='bottom', x=1, xanchor='right'),
                                  height=380, showlegend=True))
        LEDE = {'temp': ('Instruments clipped at different depths on the mooring line each record the water temperature. '
                         'When their lines pull apart, the water is layered (warm on top, cool below); when they come together, it has mixed from top to bottom.'),
                'do_conc': 'Oxygen that fish, crabs, and clams breathe. Dashed lines: 5 mg/L (stressful for many species) and 2 mg/L (hypoxia).',
                'do_sat': '100% means the water holds as much oxygen as it naturally can at its temperature and saltiness.',
                'cur_speed': 'How fast the water moves past the sensors.'}
        title = {'temp': 'Temperature at depth', 'do_conc': 'Dissolved oxygen', 'do_sat': 'Oxygen saturation',
                 'cur_speed': 'Current speed'}.get(g, name[:1].upper() + name[1:])
        gparts.setdefault(g, []).append(theme.panel(esc(title), LEDE.get(g, 'Daily averages from the Smart Mooring sensors.'),
            f'<div id="{fid}" class="chart"></div><p class="t-sub" style="margin:6px 0 0">Daily averages.</p>'))
        parts.append(gparts[g][-1])
        s0 = ser[0]
        if g == 'temp':
            tiles.append(('🌡️', f'Water temp ({sn.instrument(s0["dtype"])})', f'{s0["latest"]:.1f} °C', f'{s0["latest"] * 9 / 5 + 32:.0f} °F'))
        elif g == 'do_conc':
            mg = f'≈ {s0["latest"] * sn.UMOL_TO_MGL:.1f} mg/L · ' if 'mol' in units.lower() else ''
            tiles.append(('🫧', 'Dissolved oxygen', f'{s0["latest"]:.0f} {units}' if mg else f'{s0["latest"]:.1f} {units}',
                          mg + sn.instrument(s0['dtype'])))
        elif g == 'do_sat':
            tiles.append(('🫧', 'Oxygen saturation', f'{s0["latest"]:.0f}%', sn.instrument(s0['dtype'])))
        elif g == 'cur_speed':
            tiles.append(('🌀', 'Current speed', f'{s0["latest"] * 100:.0f} cm/s', f'{s0["latest"] * 1.944:.1f} knots'))
    # current rose
    spd = [s for s in SS['series'] if s['group'] == 'cur_speed']
    drs = [s for s in SS['series'] if s['group'] == 'cur_dir']
    if spd and drs:
        sp, dr = H[spd[0]['col']] * 100, (H[drs[0]['col']] - 14.4) % 360   # the ZPulse current meter reads from magnetic north (its compass has no declination setting): turn to true north, 14.4° W (NOAA WMM2025), as UNE's data site does
        ok = sp.notna() & dr.notna()
        if ok.sum() > 10:
            sector = ((dr[ok] % 360 + 11.25) // 22.5 % 16).astype(int).map(lambda i: bc.COMPASS16[i])
            bins = [0, 5, 10, 20, 40, 1e9]
            labs = ['{rng:cur:0:5}', '{rng:cur:5:10}', '{rng:cur:10:20}', '{rng:cur:20:40}', '{rng:cur:40:}']
            cut = pd.cut(sp[ok], bins=bins, labels=labs, right=False)
            tab = (pd.crosstab(sector, cut, normalize=True) * 100).reindex(bc.COMPASS16).fillna(0)
            tr = [dict(type='barpolar', name=c, r=_clean(tab[c].tolist()) if c in tab else [0] * 16, theta=bc.COMPASS16,
                       marker=dict(color=SEQ[min(i + 2, len(SEQ) - 1)]),
                       hovertemplate='%{theta}: %{r:.1f}% of hours<extra>' + c + '</extra>') for i, c in enumerate(labs)]
            figs['sens_rose'] = _fig(tr, dict(
                polar=dict(domain=dict(x=[0, 0.62]), angularaxis=dict(direction='clockwise', rotation=90),
                           radialaxis=dict(ticksuffix='%', angle=90)),
                legend=dict(title=dict(text='Current speed'), x=0.72, y=0.5, yanchor='middle'), height=380))
            gparts.setdefault('cur_speed', []).append(theme.panel('Current direction', 'Which way the water flows. Distance from the center = % of hours.',
                '<div id="sens_rose" class="chart"></div><p class="t-sub" style="margin:6px 0 0">The direction the water flows <i>toward</i>, from the current sensor, '
                'turned from magnetic to true north (14.4° west here), as UNE’s data site does, so it lines up with the faint map underneath.</p>'))
            parts.append(gparts['cur_speed'][-1])
    rng = f"{bc.local(pd.DatetimeIndex([SS['first']]))[0]:%b %d, %Y} → {bc.local(pd.DatetimeIndex([SS['last']]))[0]:%b %d, %Y}"
    table = ''.join(f"<tr><td>{s['emoji']} {esc(s['name'])}</td><td>{esc(s['pos_txt'])}</td><td>{esc(s['units'])}</td>"
                    f"<td>{s['latest']:.2f}</td><td>{s['mean']:.2f}</td><td>{s['min']:.2f}</td><td>{s['max']:.2f}</td>"
                    f"<td>{s['n']:,}</td><td>{s['removed']:,}</td><td><small>{esc(s['dtype'])}</small></td></tr>" for s in SS['series'])
    block = (f'<p class="lede">{SS["raw_n"]:,} sensor readings, {rng}. Hourly averages behind the charts.</p>'
             '<div class="tablewrap"><table><thead><tr><th>Measures</th>'
             '<th>Position</th><th>Units</th><th>Latest</th><th>Average</th><th>Min</th><th>Max</th><th>Readings</th><th>Outliers removed</th>'
             f'<th>Sofar name</th></tr></thead><tbody>{table}</tbody></table></div>')
    return figs, block, tiles, gparts


WAVE_MONTHS = False   # set True to show month by month in the wave buoys' full record


def _wave_months(S, SS=None):
    """Month by month for a wave buoy: wave height, period, wind, air pressure and, with a Smart Mooring,
    water temperature, oxygen, and current below the surface (one series each), from the hourly record."""
    H = S.get('hourly')
    if H is None or not len(H):
        return ''
    L = H.copy()
    if SS and SS.get('has'):
        import sensors as sn
        SH = SS['hourly']
        def pick(g):
            ser = [x for x in SS['series'] if x['group'] == g and x['col'] in SH]
            if not ser:
                return None
            if g == 'temp' and len(ser) > 1:   # the shallowest sensor = warmest in summer
                summ = {x['col']: SH[x['col']][pd.DatetimeIndex(SH.index).month.isin([6, 7, 8])].mean() for x in ser}
                ser.sort(key=lambda x: -(summ[x['col']] if summ[x['col']] == summ[x['col']] else -99))
            return ser[0]
        for g, key, k in [('temp', 'sub_temp', 1), ('do_conc', 'sub_do', 1), ('cur_speed', 'sub_cur', 100)]:
            x = pick(g)
            if x is not None:
                L[key] = SH[x['col']].reindex(L.index) * k if SH.index.equals(L.index) else (SH[x['col']] * k).reindex(L.index, method='nearest', tolerance=pd.Timedelta('40min'))
        if 'sub_temp' in L:   # sea water freezes near -1.8 °C: anything colder (or above 30 °C) is a sensor glitch
            L['sub_temp'] = L['sub_temp'].where(L['sub_temp'].between(-1.8, 30))
    idx = pd.DatetimeIndex(L.index)
    L.index = (idx.tz_convert('America/New_York') if idx.tz is not None else idx.tz_localize('UTC').tz_convert('America/New_York')).tz_localize(None)
    L = L[~L.index.duplicated(keep='first')].sort_index()
    ln = lambda m: f'<span class="len" data-m="{m:.4f}">{bc.ft(m):.1f} ft</span>'
    sp = lambda ms: f'<span class="spd" data-ms="{ms:.3f}">{ms * 2.23694:.0f} mph</span>'
    spec = [('hs', 'Wave height', ln, ['#E6F3F8', '#7DB7D2', '#0096D6', '#163E70']),
            ('tp', 'Wave period', lambda v: f'{v:.1f} s', ['#F0EEF6', '#A79FC9', '#675894']),
            ('wspd', 'Wind', sp, ['#E3F2EE', '#8DC9B8', '#2E9B80']),
            ('pres', 'Air pressure', lambda v: f'{v:.0f} hPa', ['#F26649', '#F79026', '#FCE6B6', '#7DB7D2', '#163E70']),
            ('sub_temp', 'Water temp below', lambda c: f'<span class="tmp" data-c="{c:.3f}">{c * 9 / 5 + 32:.1f} °F</span>',
             ['#163E70', '#0096D6', '#7DB7D2', '#FCE6B6', '#F79026', '#F26649']),
            ('sub_do', 'Oxygen below', lambda v: f'{v:.1f} mg/L', ['#E6F3F8', '#7DB7D2', '#0096D6', '#163E70']),
            ('sub_cur', 'Current', lambda v: f'{v:.0f} cm/s', ['#DDF0F1', '#8ECFD2', '#0097A0', '#00717A'])]
    meas = []
    for col, name, fm, ramp in spec:
        if col not in L or not L[col].notna().any():
            continue
        rows = []
        for per, g in L[col].dropna().groupby(L[col].dropna().index.to_period('M')):
            if len(g) < 24:
                continue
            days = g.index.normalize().nunique()
            rows.append(dict(month=per.strftime('%b %Y'), days=f'{days} of {per.days_in_month} days', lo=float(g.min()), mean=float(g.mean()),
                             hi=float(g.max()), text_html='', avg_html=fm(g.mean()), lo_html=fm(g.min()), hi_html=fm(g.max())))
        if rows:
            meas.append(dict(name=name, rows=rows[::-1], ramp=ramp, fmt=fm,
                             note=''
                                  + (' Low pressure (orange) means stormy weather.' if col == 'pres' else '')
                                  + (' From the Smart Mooring sensor nearest the surface.' if col == 'sub_temp' else '')))
    return theme.month_picker('wmo', meas)


_PRES = None       # the buoy's own barometer (hourly, local time), set when the page is built


def _storm_why(r):
    """What drove a storm (Ram Island wind, the buoy's barometer, Portland storm surge), for the flip side of its card."""
    try:
        t = pd.Timestamp(r.peak_time)
        t = (t.tz_convert('America/New_York') if t.tzinfo else t).tz_localize(None)
        return why.storm_reasons(t, getattr(r, 'tp_at_peak', None), _PRES)
    except Exception as e:   # context is a nice-to-have
        print(f'::warning::storm why: {e}')
        return []


def build_html(S, bd, path, plotly_js=None, SS=None, mode='local', plotly_src=None, downloads=None, notice='', tides=None):
    global _PRES
    _PRES = bc.naive(bd.met[['pres']])['pres'].resample('1h').mean() if 'pres' in bd.met else None
    st, ev, lt = S['stats'], S['storms'], S['stats']['latest']
    figs = build_figs(S, bd)
    sfigs, sensor_block, stiles, gparts = build_sensor_figs(SS)
    for _k in ('monthly', 'energy'):      # charts dropped in the redesign
        figs.pop(_k, None)
    figs.update(sfigs)
    WF = bool(bc.CFG.get('wave_full'))
    WD = wavefull.daily_table(bd, SS) if WF else None
    tide_note = ''
    if bc.CFG.get('shore_normal'):
        f1_, f2_, S['drift'] = wavefull.sand_drift(bd, bc.CFG['shore_normal'])
        if f1_:
            figs['driftmo'], figs['driftcum'] = f1_, f2_
    if _os.path.basename(_os.path.normpath(_os.environ.get('BUOY_DIR', ''))) == 'biddeford-pool':
        f_, S['vsce'] = wavefull.vs_camp_ellis(bd)
        if f_:
            figs['vsce'] = f_
    if WF:
        figs.pop('sens_cur_speed', None); figs.pop('calendar', None)
        tfig, tide_note = wavefull.tide_current(SS)
        if tfig:
            figs['tidecur'] = tfig
        for k_, f_ in (('wcol', wavefull.water_column(bd, SS)), ('wcola', wavefull.water_column(bd, SS, anomaly=True)), ('weekly', wavefull.swell_weekly(bd)), ('hp', wavefull.height_period(bd)),
                       ('power', wavefull.wave_power(bd) if bc.CFG.get('show_power') else None),   # on hold: Emily wants it tied to sand movement
                       ('plume', wavefull.plume() if bc.CFG.get('plume') else None), ('drift', wavefull.drifter(SS) if bc.CFG.get('drifter') else None)):
            if f_:
                figs[k_] = f_
    e, vname, vdesc = vibe(lt['hs'])
    now = pd.Timestamp.now(tz=bc.LOCAL_TZ)
    age_days = (now - lt['time']) / pd.Timedelta(days=1)
    stale = age_days > 1.5
    ptrend = lt['pres_3h_change']
    parrow = '⬇️ falling' if ptrend < -1 else ('⬆️ rising' if ptrend > 1 else '➡️ steady')
    esc = html.escape

    def tile(emoji, label, value, sub='', unit_attr=None):
        v = f'<span class="len" data-m="{unit_attr}">{value}</span>' if unit_attr is not None else value
        return (f'<div class="tile"><div class="t-emoji">{emoji}</div><div class="t-label">{esc(label)}</div>'
                f'<div class="t-value">{v}</div><div class="t-sub">{sub}</div></div>')

    now_tiles = ''.join([
        tile(e, 'Wave height', f'{bc.ft(lt["hs"]):.1f} ft', f'{vname} — {esc(vdesc)}', lt['hs']),
        tile('⏱️', 'Wave rhythm', f'{lt["tp"]:.0f} s' if np.isfinite(lt['tp']) else '—',
             'between the biggest crests' + (' — long swell 🏄' if lt['tp'] >= 10 else '')),
        tile(f'<span class="arrow" style="transform:rotate({(lt["dm"] + 180) % 360:.0f}deg)">⬆</span>',
             'Waves coming from', f'{lt["dir"]}', f'{lt["dm"]:.0f}° — heading toward {bc.compass((lt["dm"] + 180) % 360)}')
        if np.isfinite(lt['dm']) else tile('🧭', 'Waves coming from', '—'),
        tile('🌬️', 'Air pressure', f'{lt["pres"]:.0f} hPa', f'{parrow} over 3 h') if np.isfinite(lt['pres']) else tile('🌬️', 'Air pressure', '—'),
        tile('💨', 'Wind (estimated)', f'{lt["wspd"] * 2.23694:.0f} mph',
             f'from the {bc.compass(lt["wdir"])} · {lt["wspd"]:.1f} m/s') if np.isfinite(lt.get('wspd', np.nan)) else tile('💨', 'Wind (estimated)', '—'),
    ] + [tile(*t) for t in stiles] + [
        tile('🔋', 'Buoy battery', f'{lt["batt"]:.2f} V', 'full' if lt['batt'] >= 3.8 else ('mid-level' if lt['batt'] >= 3.6 else 'low ⚠️'))
        if np.isfinite(lt['batt']) else tile('🔋', 'Buoy battery', '—'),
    ])
    season_tiles = ''.join([
        tile('📆', 'Days on watch', f'{st["days"]:.0f}', f'since {st["first"]:%b %d, %Y}'),
        tile('📡', 'Wave readings', f'{st["n_wave_obs"]:,}', f'{st["coverage_pct"]:.0f}% of hours covered'),
        tile('🏆', 'Biggest waves', f'{bc.ft(st["hs_max"]):.1f} ft', f'{st["hs_max_time"]:%b %d, %Y}', st['hs_max']),
        tile('🌀', 'Storm events', f'{st["n_storms"]}', f'{st["storm_hours"]:.0f} stormy hours'),
        tile(st['top_vibe'][0], 'Usual wave vibe', st['top_vibe'][1], f'{st["top_vibe"][2]:.0f}% of the time'),
        tile('🏄', 'Waves ridden', f'{st["n_waves"] / 1e6:.1f} M', 'estimated, by the buoy itself'),
    ])
    cards = ''.join(f'<div class="card insight"><div class="i-emoji">{em}</div><div><h4>{theme.unitize(h)}</h4><p>{theme.unitize(t)}</p></div></div>'
                    for em, h, t in bc.insights(S) + (__import__('sensors').insights(SS, S) if SS else []))
    if len(ev):
        top = ev.sort_values('peak_hs', ascending=False).reset_index(drop=True)
        medals = ['1', '2', '3']
        srows = ''.join(
            f'<tr{MORE_ROW if i >= 10 else ""}><td>{medals[i] if i < 3 else i + 1}</td><td>{r.start:%b %d, %Y}</td><td>{r.hours:.0f} h</td>'
            f'<td><b class="len" data-m="{r.peak_hs}">{bc.ft(r.peak_hs):.1f} ft</b></td>'
            f'<td>{r.tp_at_peak:.0f} s</td><td>{r.dir}</td><td>{r.min_pres:.0f}</td><td>{r.energy_mj_m / 3.6:,.0f}</td></tr>'
            for i, r in enumerate(top.itertuples()))
    else:
        srows = '<tr><td colspan="8">No storm events yet 🎉</td></tr>'
    n_ev = len(ev)
    storm_btn = (f'<button class="more-btn" id="storm-more" aria-expanded="false">Show all {n_ev} storms ▾</button>'
                 if n_ev > 10 else '')
    storm_lede = (f'The 10 biggest storm events, ranked by peak wave height ({n_ev} in total).' if n_ev > 10
                  else 'Every storm event, ranked by peak wave height.')
    qc = ''.join(f'<li>{theme.unitize(n)}</li>' for n in bc.qc_notes(S))
    if mode == 'web':
        stale_banner = (f'<div class="banner">📡 The buoy hasn\'t reported new waves since <b>{lt["time"]:%b %d, %Y %I:%M %p}</b> '
                        f'({age_days:.1f} days). It may be offline for maintenance or a data delay — this page catches up automatically '
                        'once readings resume.</div>') if stale else ''
        howto = ('<li>This page updates itself <b>every hour</b> with the buoy\'s newest readings, delivered through Sofar Ocean\'s '
                 'data service. All times are Eastern (EST/EDT).</li><li>The full record from this and every other station is in <a href="https://une.box.com/s/6gm2pq078kwrdsxzy94zenltzu4gppmy">our Box folder</a>, and archived with a DOI on <a href="https://doi.org/10.5281/zenodo.25543061">Zenodo</a> for citing.</li>'
                 '<li>Want the numbers? Use the download buttons at the top: a spreadsheet plus CSV files (hourly, daily, storms, sensors).</li>'
                 '<li>Tip: to keep a Google Sheet that stays current on its own, type this into any cell: '
                 '<code>=IMPORTDATA("' + bc.SITE_URL + 'data/daily.csv")</code></li>')
    else:
        stale_banner = (f'<div class="banner">📦 These numbers run through <b>{lt["time"]:%b %d, %Y}</b> '
                        f'({age_days:.0f} days ago).</div>') if stale else ''
        howto = '<li>Built from the Spotter data files for this buoy. All times are Eastern (EST/EDT).</li><li>The full record from this and every other station is in <a href="https://une.box.com/s/6gm2pq078kwrdsxzy94zenltzu4gppmy">our Box folder</a>, and archived with a DOI on <a href="https://doi.org/10.5281/zenodo.25543061">Zenodo</a> for citing.</li>'
    if notice:   # friendly wording only — the technical details are kept for the site owner (see maintainer guide)
        stale_banner += ('<div class="banner">⚠️ Part of the latest hourly update didn\'t come through, so the newest readings may be '
                         'missing for a little while. It usually sorts itself out on the next update.</div>')
    dl = ''
    if downloads:
        dl = '<div class="chips" style="margin-top:12px">' + ''.join(
            f'<a class="chip dl" href="{esc(href)}" download>{esc(lbl)}</a>' for lbl, href in downloads) + '</div>'
    M = bd.met[['lat', 'lon', 'dist_m']].dropna()
    where = ''
    if len(M):
        lastp = M.iloc[-1]
        lt_where = bc.local(pd.DatetimeIndex([M.index[-1]]))[0]
        depth = bc.CFG.get('depth_m')
        rows = [('📍 Latest position', f'{lastp["lat"]:.5f}° N, {abs(lastp["lon"]):.5f}° W'),
                ('🕒 Position time', f'{lt_where:%b %d, %Y %I:%M %p}'),
                ('⚓ Distance from its anchor', theme.unitize(f'{lastp["dist_m"] * 3.28084:.0f} ft')),
                ('🌊 Water depth', theme.unitize(f'about {depth * 3.28084:.0f} ft' + (f' {bc.CFG.get("depth_note")}' if bc.CFG.get('depth_note') else ''))
                                  if depth else 'not recorded yet')]
        where = ''.join(f'<div class="kv"><span>{k}</span><b>{v}</b></div>' for k, v in rows)
    mp = ['wave height', 'wave period', 'wave direction']
    if 'sst' in bd.waves and bd.waves['sst'].notna().any():
        mp.append('surface water temperature')
    if SS and SS.get('has'):
        grp = {x['group'] for x in SS['series']}
        mp += [n for g, n in (('temp', 'temperature at depth'), ('cur_speed', 'current'), ('do_conc', 'oxygen')) if g in grp]
    where += theme.measure_pills(mp)
    live = bc.CFG.get('source_url') or f'https://spotters.sofarocean.com/?spotter-filter={bc.SPOTTER_ID}'
    tide_st = str(bc.CFG.get('tide_station') or '')
    if tide_st:
        if False:  # tides moved off the station pages (redesign); the home page shows them
          where += (f'<div class="tidebox"><h3>🌙 Tides today &amp; tomorrow</h3>'
                  f'<div class="tide-next" id="tide-next"></div>'
                  f'<div id="tide" class="tidechart"></div>'
                  f'<p class="t-sub" style="margin:4px 0 0">Predicted by NOAA for {esc(bc.CFG.get("tide_station_name") or tide_st)} '
                  f'(<a href="https://tidesandcurrents.noaa.gov/noaatidepredictions.html?id={esc(tide_st)}">station {esc(tide_st)}</a>). '
                  'Heights are above average low tide (MLLW). Real water levels can differ in storms.</p></div>')
    hh = bd.met['humid'].dropna()
    health_note = ''
    if len(hh):
        days = pd.date_range(bc.local(pd.DatetimeIndex([bd.waves.index.min()]))[0].normalize(),
                             bc.local(pd.DatetimeIndex([bd.met.index.max()]))[0].normalize(), freq='D')
        have = hh.copy()
        have.index = bc.local(have.index)
        got = have.resample('1D').count().reindex(days, fill_value=0) > 0
        wv = bd.waves['hs'].copy()
        wv.index = bc.local(wv.index)
        waves_on = wv.resample('1D').count().reindex(days, fill_value=0) > 0
        miss = waves_on & ~got                  # the buoy was reporting waves but we have no health readings
        runs = (miss != miss.shift()).cumsum()
        gaps = [(g.index[0], g.index[-1]) for _, g in miss[miss].groupby(runs[miss]) if len(g) >= 7]
        if gaps:
            span = '; '.join(f'{a:%b %d} – {b:%b %d, %Y}' for a, b in gaps)
            health_note = (' <i>Battery and humidity history only comes in the buoy\'s monthly data files, so there is no record for '
                           f'{span}. New readings are logged every hour.</i>')
    sisters = mapjs.nav_buttons(bc.SISTER_SITES)
    here = {'wave_height': f'typically {bc.ft(st["hs_median"]):.1f} ft; biggest so far {bc.ft(st["hs_max"]):.1f} ft.' if 'hs_median' in st else
            f'biggest so far {bc.ft(st["hs_max"]):.1f} ft.'}
    here['wave_height'] += f' A "storm event" on this page = waves ≥ {bc.ft(bc.STORM_HS_M):.1f} ft for {bc.STORM_MIN_HOURS}+ hours.'
    here['wave_height'] = theme.unitize(here['wave_height'])
    here['wind'] = 'this buoy has no wind vane — it estimates wind from the shape of the waves, so treat it as approximate, especially in light winds.'
    exp_keys = ['wave_height', 'wave_period', 'wave_dir', 'wave_energy', 'pressure', 'wind']
    if SS and SS.get('has'):
        grps = {x['group'] for x in SS['series']}
        exp_keys += [k for g, k in [('temp', 'water_temp'), ('do_conc', 'do'), ('do_sat', 'do'), ('cur_speed', 'current')] if g in grps]
    exp_keys += ['tide']
    explain_html = explain.SECTION.format(cards=explain.cards(exp_keys, here))
    if plotly_src:
        plotly_tag = f'<script src="{plotly_src}"></script>'
    else:
        plotly_tag = f'<script>{plotly_js}</script>'


    # ---------------- Coastal modern page body ----------------
    T_WH = tile(e, 'Wave height', f'{bc.ft(lt["hs"]):.1f} ft', 'typical size of the bigger waves', lt['hs'])
    T_TP = tile('', 'Wave period', f'{lt["tp"]:.0f} s' if np.isfinite(lt['tp']) else '—',
                'time between wave crests' + (' · long swell' if np.isfinite(lt['tp']) and lt['tp'] >= 10 else ''))
    T_DIR = (tile('', 'Waves from', f'{lt["dir"]}', f'{lt["dm"]:.0f}° · heading toward {bc.compass((lt["dm"] + 180) % 360)}')
             if np.isfinite(lt['dm']) else tile('', 'Waves from', '—'))
    hero_tiles = [T_WH, T_TP, T_DIR]
    temp_t = [t for t in stiles if t[1].startswith('Water temp')]
    if temp_t:
        _, lab, v, sub = temp_t[0]
        try:
            c = float(str(v).split()[0])
            hero_tiles.append(tile('', 'Water temperature', theme.unitize(f'{c * 9 / 5 + 32:.0f} °F'), esc(lab.split("(")[-1].rstrip(")"))))
        except Exception:
            hero_tiles.append(tile('', lab, v, sub))
    if np.isfinite(lt.get('wspd', np.nan)):
        hero_tiles.append(tile('', 'Wind (estimated)', theme.unitize(f'{lt["wspd"] * 2.23694:.0f} mph'), f'from the {bc.compass(lt["wdir"])}'))
    if np.isfinite(lt['pres']):
        hero_tiles.append(tile('', 'Air pressure', theme.unitize(f'{lt["pres"]:.0f} hPa'), f'{parrow.split(" ", 1)[-1]} over 3 h'))
    pills = theme.live_pill(lt['time'], stale)
    pills += f'<a class="pill" href="{html.escape(live)}">Live source: Sofar Spotter page ↗</a>'
    hero_extra = (f'<p class="latest">Latest reading: <b>{lt["time"]:%A, %b %d %Y at %I:%M %p}</b>.</p>'
                  f'<div style="margin-top:14px">{theme.units_ctl("u-m", "u-ft")}</div>{stale_banner}')
    intro = esc(bc.CFG.get('intro') or f'A Sofar Spotter wave buoy off {st["site"]}. It measures the waves every half hour'
                + (', and sensors on its mooring line measure the water below.' if SS and SS.get('has') else '.'))
    HERO = theme.hero(_os.path.basename(_os.path.normpath(_os.environ.get('BUOY_DIR', ''))) or 'camp-ellis',
                      'wave', bc.SITE_SHORT, 'Wave buoy · Sofar Spotter', intro, pills, ''.join(hero_tiles), len(hero_tiles), hero_extra)
    where_map = ('<div class="maptools"><button class="seg" data-map="street" aria-pressed="true">Map</button>'
                 '<button class="seg" data-map="satellite" aria-pressed="false">Satellite</button>'
                 '<button class="seg" data-map="chart" aria-pressed="false">Nautical chart</button></div>'
                 f'<div id="map" style="height:380px;border-radius:12px;overflow:hidden"></div>{mapjs.LEGEND}'
                 f'<div style="margin-top:10px">{where}</div>')
    ov = (theme.panel('The season so far', 'Big-picture numbers since the buoy went in the water.',
                      f'<div class="grid tiles season">{season_tiles}</div>'
                      + (f'<h3 style="font-size:18px;margin:18px 0 4px">A typical day lately</h3><p class="lede" style="margin:0 0 8px">The last 30 days the buoy reported.</p>'
                         + theme.insight_list(wavefull.typical(bd, SS, WD), 6) if WF else
                         f'<h3 style="font-size:18px;margin:18px 0 8px">What the data says</h3>' + theme.insight_list(cards))
)
          + theme.panel('Where is the buoy?', 'The blue line is where the buoy drifted around its anchor over the last week.', where_map))
    # tabs sorted by the question a visitor asks
    if 'pressure' in figs:
        theme.recent_range(figs['pressure'])
    rec = theme.panel('Storms leave a fingerprint', 'Up to the last 30 days. When air pressure (top) drops, the wind (middle) picks up and the waves (bottom) jump: '
                      'a storm passing. Wind is estimated by the buoy from the waves.',
                      '<div id="pressure" class="chart"></div>', wide=True)
    tabs = [('overview', 'overview', f'<div class="panels">{ov}</div>'), ('recent', 'recent', f'<div class="panels">{rec}</div>')]
    cur_parts = gparts.get('cur_speed', [])
    if WF:
        cur_parts = [x for x in cur_parts if 'id="sens_cur_speed"' not in x]
        if 'tidecur' in figs:
            cur_parts = [theme.panel('Current through the tide', f'Water speed past the current meter by hours from high tide at Portland. {tide_note}.',
                                     '<div id="tidecur" class="chart"></div>')] + cur_parts
    below = ''.join(gparts.get('temp', []) + cur_parts + ([] if WF else gparts.get('other', [])) + gparts.get('do_conc', []) + gparts.get('do_sat', []))
    if gparts.get('do_conc') or gparts.get('do_sat'):
        below += theme.panel('What to look for', '', '<div class="says">Oxygen is usually highest in cold, well-mixed water and lowest in late summer, '
                             'when the water is warm and still. A sudden drop near the bottom can mean the water has stopped mixing. Readings above '
                             '5 mg/L are healthy; 2–5 mg/L is stressful for many species; below 2 mg/L is hypoxic.</div>')
    if below:
        tabs.append(('below-the-surface', 'below the surface', f'<div class="panels">{below}</div>'))
    pat = (('' if WF else theme.panel('The wave calendar', 'Each square is one day. Darker = bigger waves. Blank = no data.', '<div id="calendar" class="chart"></div>', wide=True))
           + theme.panel('Where the waves come from', 'Each wedge shows how often waves arrive from that direction. Distance from the center = % of all readings.',
                         '<div id="rose" class="chart"></div>'))
    if 'spectrum' in figs:
        pat += theme.panel("The ocean's playlist", 'Which wave rhythms carry the most energy each season. Peaks on the right = long, powerful swell from far away.',
                           '<div id="spectrum" class="chart"></div>')
    if 'driftmo' in figs:
        d_ = S.get('drift') or {}
        pat += theme.panel('Sand carried along the beach', 'When waves reach the beach at an angle they push sand along the shore like a conveyor belt (littoral drift). '
                           'This estimates how much sand the waves measured here can carry along the beach from the jetty to Ferry Beach each month, counted in dump-truck loads '
                           '(10 cubic meters, about 13 cubic yards). The beach faces a little north of east (78°, from the Maine Geological Survey\'s shoreline survey), and on average waves arrive from just south of straight on, so the belt runs north.'
                           + (f" Over the past year the waves could carry about {d_['n']:,.0f} truckloads north and {d_['s']:,.0f} south, as measured." if d_ else '')
                           + (f" Treat that as rough. The buoy has sat in {d_['nspots']} spots, and the same swell reads a different direction from each, so the net could be anywhere from about {round(d_['rng'][0], -2):,.0f} to {round(d_['rng'][1], -2):,.0f} truckloads {'north' if d_['rng'][0] > 0 else '(+ north)'}." if d_ and d_.get('rng') else ''),
                           '<div id="driftmo" class="chart"></div>', wide=True)
        pat += theme.panel('The running total', 'The same estimate added up hour by hour: the line climbs when sand drifts north and dips when it drifts south. The steep steps are storms'
                           + (f"; the 10 biggest days did {d_['share']:.0f}% of the year\'s work." if d_ else '.')
                           + ' This matches the geological record: the Saco River\'s jetties cut off the river sand that used to feed this beach while the waves keep carrying sand north, '
                           'so Camp Ellis erodes and Pine Point, at the north end of the bay, has grown (Kelley and Brothers, 2009; US Army Corps of Engineers sediment budget, Morang, 2016). '
                           'These are estimates of what the waves can carry; the real amount is smaller where there is little sand to move.'
                           + (' The dotted lines mark when the buoy moved. Since the last move the same swell reads about '
                              f"{bc.CFG['wave_positions'][-1]['turn']}° farther south than at first, which makes the line climb faster than it would have from the first spot." if d_ and d_.get('rng') else ''),
                           '<div id="driftcum" class="chart"></div>', wide=True)
    if 'power' in figs:
        pw = figs['power'].pop('_s', {})
        pw_txt = ''
        if pw:
            u_top = theme.uv(pw['top_b'], 'bulb', 0, 0, '%.0f bulbs per foot' % (pw['top_b'] * .3048))
            u_home = theme.uv(pw['home_m'], 'len', 1, 1, '%.1f ft' % (pw['home_m'] * 3.28084))
            u_low = theme.uv(pw['low_b'], 'bulb', 0, 1, '%.1f bulbs per foot' % (pw['low_b'] * .3048))
            pw_txt = (f"The stormiest month, {pw['top']}, averaged {u_top}: enough to run a typical Maine home from every {u_home} of beach. "
                      f"The calmest, {pw['low']}, averaged {u_low}. ")
        pat += theme.panel('Wave power, month by month', 'The power the waves carry toward the beach, averaged over each month and counted in 100-watt light bulbs: '
                           'how many bulbs the waves could keep lit along each stretch of beach. ' + pw_txt
                           + 'Most of it comes in a few big days: storms, not ordinary waves, deliver the energy that moves sand.', '<div id="power" class="chart"></div>', wide=True)
    if 'vsce' in figs:
        v_ = S.get('vsce') or {}
        pat += theme.panel('Biddeford Pool against Camp Ellis, hour by hour', 'Each dot is one hour with readings at both wave buoys. Dots on the dashed line would mean the same wave height at both. '
                           + (f"Biddeford Pool's waves run about {v_['pct']:.0f}% of Camp Ellis's ({v_['n']:,} matching hours), "
                              + ('so the point and the islands off it shelter this buoy.' if v_['pct'] < 95 else ('so this buoy, out past the point and open to the Gulf of Maine, gets bigger waves than Camp Ellis, which sits in the shelter of the bay.' if v_['pct'] > 105 else 'so the two buoys see about the same sea.')) if v_ else ''),
                           '<div id="vsce" class="chart"></div>', wide=True)
    if WF and 'plume' in figs:
        pat += theme.panel('The Saco River and the bay', 'Saco River flow (pale bars) with salinity at the network\'s water-quality buoys. Jordan Point, in the river, freshens as soon as the river rises; '
                           'Wood Island and Goose Rocks dip after the biggest flows; Old Orchard Beach, north of the river mouth, changes only in a flood. This buoy has no salinity sensor, so the sondes tell the story.',
                           '<div id="plume" class="chart"></div>', wide=True)
    if WF and 'drift' in figs:
        pat += theme.panel('Where the water would go', 'The current added up hour by hour, as if a drifter left the buoy when it went in and kept moving with the water. '
                           'The tide sloshes it back and forth; what is left is a slow drift' + (lambda D: (f", about {theme.uv(D['perday'], 'dist', 1, 1, '%.1f mi' % (D['perday'] / 1.609))} a day, toward the {D['way']} over the whole record. "
                           + (f"It has not been steady: the monthly drift has pointed anywhere from {D['months'][0]} to {D['months'][-1]}. " if len(D['months']) > 2 else '')) if D else '. ')(wavefull.DRIFT) + 'Colored by Saco River flow.',
                           '<div id="drift" class="chart"></div>', wide=True)
    if WF and 'hp' in figs:
        pat += theme.panel('Wave height and period together', 'Share of the time at each wave height and period. Short periods on the left are wind chop; long ones on the right are swell.', '<div id="hp" class="chart"></div>', wide=True)
    if WF and 'weekly' in figs:
        pat += theme.panel('Swell or wind chop', 'Wave energy each week, split into swell from far away and chop raised by local wind.', '<div id="weekly" class="chart"></div>', wide=True)
    if WF and 'wcol' in figs:
        pat += theme.panel('The water column through the year', 'Each row is a temperature sensor on the mooring, from the bottom up. In spring and summer the top warms faster than the bottom '
                           'and the water layers; storms (orange, with a dotted line down through the column) and the fall cooling mix it again.', '<div id="wcol" class="chart"></div>', wide=True)
    if WF and 'wcola' in figs:
        pat += theme.panel('Layered or mixed', 'The same column, colored by how much warmer (red) or cooler (blue) each sensor was than the column\'s average that day. '
                           'White means well mixed, so the summer layering and the storms that break it up stand out.', '<div id="wcola" class="chart"></div>', wide=True)
    if WF and 'layers' in figs and 'wcol' not in figs:
        pat += theme.panel('The water layers in summer and mixes in fall', 'Water temperature at the shallow and deep sensors on the mooring. From spring into summer '
                           'the top warms faster and the water layers; fall storms stir it back together.', '<div id="layers" class="chart"></div>', wide=True)
    tabs.append(('patterns', 'patterns', f'<div class="panels">{pat}<!--xp:patterns--></div>'))
    scards = []
    if len(ev):
        for r in ev.sort_values('peak_hs', ascending=False).itertuples():
            scards.append(dict(date=f'{r.start:%b %-d, %Y}', peak_html=f'<span class="len" data-m="{r.peak_hs}">{bc.ft(r.peak_hs):.1f} ft</span>',
                               sub=f'{r.hours:.0f} hours · waves from {r.dir}',
                               lines=[('Wave period', f'{r.tp_at_peak:.0f} s'), ('Lowest pressure', theme.unitize(f'{r.min_pres:.0f} hPa')),
                                      ('Wave energy', theme.unitize(f'{r.energy_mj_m / 3.6:,.0f} kWh/m'))], why=_storm_why(r)))
    big = theme.storm_cards('Storm leaderboard', f'The biggest storm events, ranked by peak wave height ({n_ev} in total). '
                            + 'A storm here means waves above ' + theme.uv(1.0, 'len', 1, 1, '3.3 ft') + ' for 6 hours or more.', scards,
                            storm_note='What drove it, from the wind at UNE Ram Island, the barometer on this buoy, and the NOAA Portland tide gauge. Storm surge is how far the sea stood above the predicted tide, beyond what is usual.')
    if WF:
        big += theme.record_cards('Other days that stood out', 'The most extreme day for each, with the next two underneath. Calm means waves under '
                                  + wavefull.tokens('{len:0.3:1:0}') + '.', *wavefull.records(bd, SS, WD))
    tabs.append(('big-events', 'big events', f'<div class="panels">{big}</div>'))
    full = ''
    if 'timeline' in figs:
        full += theme.panel('Every wave since day one', 'Hourly wave height; orange bands are storms.',
                            '<div id="timeline" class="chart"></div>', wide=True)
    mp = _wave_months(S, SS) if WAVE_MONTHS else ''   # month by month: built, switched off for now
    if WF:
        full += theme.panel('Day by day', '', wavefull.every_day(WD), wide=True)
        full += theme.panel('Month by month', '', wavefull.month_by_month(WD, bd.waves), wide=True)
    elif mp:
        full += theme.panel('Month by month', ''
                            + (' Every sensor channel is in the Download data menu.' if SS and SS.get('has') else ''), mp, wide=True)
    elif SS and SS.get('has'):
        full += theme.panel('Every sensor channel', 'Every measurement the Smart Mooring sends, with simple statistics.', sensor_block, wide=True)
    if full:
        tabs.append(('full-record', 'full record', f'<div class="panels">{full}<!--xp:full--></div>'))
    dl_links = ''.join(f'<a href="{esc(href)}" download>{esc(lbl)} ↓</a>' for lbl, href in (downloads or []))
    first_day = pd.Timestamp(bc.CFG.get('deployed_utc', st['first'])).tz_convert(bc.LOCAL_TZ)
    DATA = (f'<section class="databand pad" id="data"><div class="inner"><div class="bandhead"><h2>The data</h2>'
            f'<span class="sub">Every reading since the buoy went in the water on {first_day:%B %-d, %Y}</span><span class="r">{theme.dl_menu(dl_links)}</span></div>'
            + theme.tabs('data', tabs) + '</div></section>')
    # buoy health: two current readings, history on hover
    Mh = bd.met[['humid', 'batt']].resample('1D').mean()
    Mh = Mh.loc[Mh.index[-1] - pd.Timedelta(days=120):] if len(Mh) else Mh
    labs = [Mh.index[0].strftime('%b %-d'), Mh.index[-1].strftime('%b %-d')] if len(Mh) else None
    b_ = lt['batt']
    h_ = bd.met['humid'].dropna()
    h_ = float(h_.iloc[-1]) if len(h_) else float('nan')
    health = '<div class="health">'
    health += theme.health_tile(f'{b_:.2f} V' if np.isfinite(b_) else '—',
                                ('Good' if b_ >= 3.8 else 'Mid' if b_ >= 3.6 else 'Low') if np.isfinite(b_) else '',
                                '' if (np.isfinite(b_) and b_ >= 3.8) else 'w' if (np.isfinite(b_) and b_ >= 3.6) else 'b', 'Battery',
                                theme.spark([None if pd.isna(v) else float(v) for v in Mh['batt']] if len(Mh) else [], labs, '#2E9B80', ' V'))
    health += theme.health_tile(f'{h_:.0f}%' if np.isfinite(h_) else '—',
                                ('Dry' if h_ < 50 else 'Damp' if h_ < 70 else 'Wet') if np.isfinite(h_) else '',
                                '' if (np.isfinite(h_) and h_ < 50) else 'w' if (np.isfinite(h_) and h_ < 70) else 'b', 'Humidity inside the hull',
                                theme.spark([None if pd.isna(v) else float(v) for v in Mh['humid']] if len(Mh) else [], labs, '#0096D6', '%'))
    health += ('</div><p class="t-sub" style="font-size:14px;margin-top:8px">Battery should stay above 3.7 V. Humidity creeping upward can mean '
               f'moisture is getting in.{health_note}</p>')
    how = ('<p>The Spotter is a small solar-powered float, about the width of a beach ball. As waves lift and drop it, its GPS tracks '
           'the movement many times a second. From that motion it works out how big the waves are, how often they come, and which way they travel.</p>'
           + ('<p>A cable below it, the Smart Mooring, holds it in place and carries sensors at different depths. ' if SS and SS.get('has') else '<p>')
           + 'Readings go out by cell signal, or by satellite when it is out of range.</p>'
           f'<h3 style="font-size:18px;margin:16px 0 4px">Buoy health</h3>{health}')
    data_html = (f'<ul>{howto}</ul><p><b>Data quality:</b> what was cleaned and why.</p><ul>{qc}</ul>'
                 f'<p><b>Where it comes from:</b> Sofar Ocean Spotter <b>{esc(st["spotter"])}</b>, copied hourly. '
                 f'Live source: <a href="{html.escape(live)}">Sofar Spotter page</a>.</p>' + theme.CREDITS
                 + f'<p class="gen">Page built {pd.Timestamp.now(tz=bc.LOCAL_TZ):%b %d, %Y %I:%M %p %Z}.</p>')
    gl = theme.glossary(exp_keys, here)
    slug_here = _os.path.basename(_os.path.normpath(_os.environ.get('BUOY_DIR', ''))) or 'camp-ellis'
    ABOUT = theme.about('wave', how, gl, data_html)
    BODY = theme.strip_emoji(theme.header('../') + f'<main id="main" style="{theme.kind_style("wave")}">' + HERO + DATA + ABOUT + theme.nearby(slug_here, '../') + '</main>' + theme.footer())
    mapdata = figs.pop('_mapdata', None) or mapjs.mapdata(dict(lat=bc.CFG.get('mooring_lat'), lon=bc.CFG.get('mooring_lon'), kind='wave',
                                                               label=bc.SITE_SHORT), bc.SISTER_SITES)
    fig_json = json.dumps(figs, default=str, ensure_ascii=False)
    # a real little map (coast, islands, jetties; OpenStreetMap) under the direction roses, made by tools/make_jetty_map.py
    mp_path = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'maps', slug_here + '.json')
    rosemaps = {}
    if _os.path.exists(mp_path):
        msvg = minipage.map_svg(json.load(open(mp_path)), dot='#A07612')
        rosemaps = {'rose': msvg, 'sens_rose': msvg}
        BODY = BODY.replace('<div id="rose" class="chart"></div>', '<div id="rose" class="chart"></div><p class="t-sub" style="margin:6px 0 0">'
                            'The faint map underneath shows the coast about 4 km (2.5 mi) around the buoy (dot), north up (OpenStreetMap).</p>', 1)
    page = TEMPLATE.replace('%%BODY%%', BODY)
    for k, v in {
        '%%MAPHEAD%%': mapjs.HEAD, '%%CHARTFIT%%': chartfit.JS, '%%MAPCSS%%': mapjs.CSS, '%%MAPJS%%': mapjs.JS.replace('%%MAPDATA%%', mapdata), '%%LEGEND%%': mapjs.LEGEND, '%%EXCSS%%': explain.CSS, '%%EXPLAIN%%': explain_html,
        '%%PLOTLY_TAG%%': plotly_tag, '%%FIGS%%': fig_json, '%%ROSEMAPS%%': json.dumps(rosemaps), '%%SENSORS%%': sensor_block, '%%HOWTO%%': howto,
        '%%DOWNLOADS%%': dl, '%%TIDES%%': json.dumps(tides or []), '%%TIDE_ST%%': json.dumps(str(bc.CFG.get('tide_station') or '')),
        '%%TZ%%': json.dumps(str(bc.LOCAL_TZ)), '%%WHERE%%': where, '%%HEALTH_NOTE%%': health_note, '%%SISTERS%%': sisters,
        '%%FOOTSRC%%': (f'from <a href="{bc.REPO_URL}">{bc.GITHUB_USER}/{bc.GITHUB_REPO}</a> on GitHub' if mode == 'web'
                        else 'by <code>buoy_tools/update_buoy_report.py</code>'), '%%NOW_TILES%%': now_tiles, '%%SEASON_TILES%%': season_tiles,
        '%%CARDS%%': cards, '%%STORM_ROWS%%': srows, '%%STORM_BTN%%': storm_btn, '%%STORM_LEDE%%': storm_lede, '%%QC%%': qc, '%%STALE%%': stale_banner,
        '%%SHORT%%': esc(bc.SITE_SHORT), '%%SPOTTER%%': esc(st['spotter']), '%%SITE%%': esc(st['site']),
        '%%LATEST%%': f'{lt["time"]:%A, %b %d %Y at %I:%M %p}',
        '%%GENERATED%%': f'{pd.Timestamp.now(tz=bc.LOCAL_TZ):%b %d, %Y %I:%M %p %Z}',
        '%%STORM_DEF%%': f'waves ≥ {bc.ft(bc.STORM_HS_M):.1f} ft ({bc.STORM_HS_M:g} m) for {bc.STORM_MIN_HOURS}+ hours',
        '%%VIBES%%': ''.join(f'<span class="chip">{v[1]} {v[2]} <small class="len" data-m="{v[0]}" data-lt="1">'
                             f'&lt;{bc.ft(v[0]):.0f} ft</small></span>' for v in VIBES[:-1])
                     + f'<span class="chip">{VIBES[-1][1]} {VIBES[-1][2]}</span>',
    }.items():
        page = page.replace(k, v)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(page)
    return path


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%%SHORT%% Buoy</title>
<script>/* one units choice for the whole site */
try{const u=localStorage.getItem('une-units'); if(u){ const m=u==='metric'; localStorage.setItem('buoy-unit', m?'m':'ft'); localStorage.setItem('wq-unit', m?'si':'us'); localStorage.setItem('net-unit', m?'si':'us'); }}catch(e){}
document.addEventListener('click',e=>{ const b=e.target.closest&&e.target.closest('#u-si,#u-m,#u-us,#u-ft'); if(b){ try{localStorage.setItem('une-units',(b.id==='u-si'||b.id==='u-m')?'metric':'imperial')}catch(_){} } },true);</script>

%%MAPHEAD%%
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🌊</text></svg>">
<style>
:root{--bg:#f5f8fa;--card:#ffffff;--ink:#0b0b0b;--ink2:#52514e;--muted:#8a8984;--line:#e3e8ec;--accent:#163E70;
--hero1:#163E70;--hero2:#1d7a8c;--chip:#eef4fb;--chip2:#7DB7D2;--warn:#fff4e0;--warnline:#F79026;--grid:#e8ecef}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#111213;--card:#1a1a19;--ink:#ffffff;--ink2:#c3c2b7;
--muted:#8f8e86;--line:#2c2d2e;--accent:#86b6ef;--hero1:#0d2a4d;--hero2:#145a66;--chip:#23282e;--chip2:#163E70;--warn:#2d2616;--warnline:#c98500;--grid:#2a2b2c}}
:root[data-theme="dark"]{--bg:#111213;--card:#1a1a19;--ink:#ffffff;--ink2:#c3c2b7;--muted:#8f8e86;--line:#2c2d2e;--accent:#86b6ef;
--hero1:#0d2a4d;--hero2:#145a66;--chip:#23282e;--chip2:#163E70;--warn:#2d2616;--warnline:#c98500;--grid:#2a2b2c}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:0 16px 48px}
header.hero{background:linear-gradient(135deg,var(--hero1),var(--hero2));color:#fff;padding:36px 16px 70px;position:relative;overflow:hidden}
header.hero .wrap{padding-bottom:0}
header h1{margin:0;font-size:clamp(26px,4vw,40px);letter-spacing:-.5px}
header p{margin:6px 0 0;opacity:.88}
.waves{position:absolute;left:0;right:0;bottom:-2px;height:60px}
.toolbar{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}
.btn{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.35);color:#fff;border-radius:999px;padding:6px 14px;cursor:pointer;font:inherit;font-size:14px}
a.btn{text-decoration:none;display:inline-block}
.maptools{display:flex;gap:6px;flex-wrap:wrap;padding:10px 12px}
.seg{background:var(--chip);color:var(--ink);border:1px solid var(--line);border-radius:999px;padding:5px 12px;cursor:pointer;font:inherit;font-size:13px}
.seg[aria-pressed="true"]{background:var(--accent);color:#fff;border-color:var(--accent)}
.kv{display:flex;justify-content:space-between;gap:12px;padding:9px 0;border-bottom:1px solid var(--line);font-size:14px}
.kv:last-child{border-bottom:0}.wherecard{display:flex;flex-direction:column}.mapcard{display:flex;flex-direction:column}.mapcard #map{flex:1}.tidebox{margin-top:14px;padding-top:12px;border-top:1px solid var(--line);flex:1;display:flex;flex-direction:column}.tidebox h3{margin:0 0 6px;font-size:15px}.tidechart{min-height:250px}.tide-next{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:14px;color:var(--ink2)}.tide-next b{color:var(--ink)}.kv span{color:var(--ink2)}.kv b{text-align:right}
.btn[aria-pressed="true"]{background:#fff;color:#163E70;font-weight:600}
section{margin-top:28px}
h2{font-size:22px;margin:0 0 4px}
h3{font-size:17px;margin:14px 0 8px}
.lede{color:var(--ink2);margin:0 0 14px}
.grid{display:grid;gap:12px}
.tiles{grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}
.tile,.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px}
.now{margin-top:-52px;position:relative}
.t-emoji{font-size:26px;line-height:1.1}
.arrow{display:inline-block;font-size:24px;color:var(--accent)}
.t-label{color:var(--ink2);font-size:13px;margin-top:6px}
.t-value{font-size:28px;font-weight:700;letter-spacing:-.5px}
.t-sub{color:var(--muted);font-size:13px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
a.chip.dl{background:rgba(255,255,255,.14);color:#fff;text-decoration:none;border:1px solid rgba(255,255,255,.35)}
.chip{background:var(--chip);border-radius:999px;padding:3px 10px;font-size:13px;color:var(--ink2)}
.insights{grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}
.insight{display:flex;gap:12px}
.i-emoji{font-size:28px}
.insight h4{margin:0 0 4px;font-size:15px}
.insight p{margin:0;color:var(--ink2);font-size:14px}
.chart{width:100%;min-height:260px}
.two{grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr))}
.banner{background:#FDE9D2;border-left:4px solid #F79026;border-radius:10px;padding:10px 14px;margin-top:16px;color:var(--ink)}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
th{color:var(--ink2);font-weight:600;font-size:13px}
.tablewrap{overflow-x:auto}
details{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 16px;margin-top:12px}
summary{cursor:pointer;font-weight:600}
tr.hidden{display:none}
.more-btn{margin-top:10px;background:var(--chip);color:var(--ink);border:1px solid var(--line);border-radius:999px;padding:6px 14px;cursor:pointer;font:inherit;font-size:14px}
details li{color:var(--ink2);margin:6px 0;font-size:14px}
dl{display:grid;grid-template-columns:max-content 1fr;gap:6px 14px;font-size:14px}
dt{font-weight:600}dd{margin:0;color:var(--ink2)}
footer{color:var(--muted);font-size:13px;margin-top:36px}
a{color:var(--accent)}
code{background:var(--chip);padding:1px 5px;border-radius:5px}
%%MAPCSS%%
%%EXCSS%%
@media (max-width:560px){dl{grid-template-columns:1fr}.t-value{font-size:24px}}
.seggrp{display:inline-flex;align-items:center;gap:8px;margin-right:10px}
.seglbl{font-size:12px;font-weight:700;letter-spacing:.7px;text-transform:uppercase;opacity:.75}
.segctl{position:relative;display:inline-flex;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.3);border-radius:999px;padding:3px}
.segctl button{position:relative;z-index:1;background:none;border:0;color:#fff;font:inherit;font-size:14px;font-weight:600;padding:5px 15px;border-radius:999px;cursor:pointer;opacity:.85;transition:color .2s}
.segctl button[aria-pressed="true"]{color:#14304d;opacity:1}
.segctl .knob{position:absolute;z-index:0;top:3px;bottom:3px;border-radius:999px;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.25);transition:left .25s ease,width .25s ease}
@media (prefers-reduced-motion:reduce){.segctl .knob{transition:none}}
</style></head>
<body>
<header class="hero"><div class="wrap">
  <a class="backlink" href="https://ekelting.github.io/UNE-Marine-Monitoring-Network/" style="display:inline-block;color:#fff;opacity:.85;font-size:14px;text-decoration:none;margin-bottom:6px">← UNE Marine Monitoring Network</a>
  <h1>🌊 The %%SHORT%% Wave Buoy</h1>
  <p>What the ocean has been up to off %%SITE%% · Sofar Spotter <b>%%SPOTTER%%</b></p>
  <div class="toolbar">%%SISTERS%%</div>
  <div class="toolbar">
    <div class="seggrp"><span class="seglbl">Units:</span><div class="segctl" role="group" aria-label="Units"><span class="knob"></span><button id="u-m" aria-pressed="false">Metric</button><button id="u-ft" aria-pressed="true">Imperial</button></div></div>
    <div class="seggrp"><span class="seglbl">Theme:</span><div class="segctl" role="group" aria-label="Theme"><span class="knob"></span><button id="th-light" aria-pressed="true">Light</button><button id="th-dark" aria-pressed="false">Dark</button></div></div>
  </div>
  %%DOWNLOADS%%
</div>
<svg class="waves" viewBox="0 0 1200 60" preserveAspectRatio="none" aria-hidden="true">
<path d="M0,30 C150,60 300,0 450,30 C600,60 750,0 900,30 C1050,60 1150,15 1200,30 L1200,60 L0,60 Z" fill="var(--bg)"/></svg>
</header>
<div class="wrap">
  <section class="now" style="margin-top:-44px">
    <div class="grid tiles">%%NOW_TILES%%</div>
    <p class="lede" style="margin-top:10px">🕒 Latest reading: <b>%%LATEST%%</b>. How to read the wave vibe:</p>
    <div class="chips">%%VIBES%%</div>
    %%STALE%%
  </section>

  <section><h2>📍 Where is the buoy?</h2><p class="lede">Updates every hour. This buoy is highlighted in orange, at its latest position; the blue line is where it has drifted around its anchor (⚓) over the last week. The others are UNE's nearby wave buoys (yellow) and water-quality buoys (orange floats) — hover over one for its name, click to visit its page.</p>
    <div class="grid two"><div class="card mapcard" style="padding:0;overflow:hidden">
      <div class="maptools"><button class="seg" data-map="street" aria-pressed="true">🗺️ Street map</button><button class="seg" data-map="satellite" aria-pressed="false">🛰️ Satellite</button><button class="seg" data-map="chart" aria-pressed="false">⚓ Nautical chart (depths &amp; contours)</button></div>
      <div id="map"></div>%%LEGEND%%
      <p class="t-sub" style="margin:6px 12px 10px">Nautical chart: NOAA Office of Coast Survey — depths at low tide, in the units you pick at the top. Not for navigation.</p></div>
    <div class="card wherecard">%%WHERE%%</div></div></section>

  <section><h2>📊 The season so far</h2><p class="lede">Big-picture numbers since the buoy went in the water.</p>
    <div class="grid tiles">%%SEASON_TILES%%</div></section>

  <section><h2>💡 What the data says</h2><p class="lede">Written automatically from the numbers — it changes as new data arrives.</p>
    <div class="grid insights">%%CARDS%%</div></section>

  <section><h2>📈 Every wave, every hour</h2>
    <p class="lede">Drag the slider underneath to zoom. Orange bands are storm events (%%STORM_DEF%%).</p>
    <div class="card"><div id="timeline" class="chart"></div></div></section>

  <section><h2>🗓️ The wave calendar</h2><p class="lede">Each square is one day. Darker blue = bigger waves. Blank squares = no data.</p>
    <div class="card"><div id="calendar" class="chart"></div></div></section>

  <section class="grid two">
    <div><h2>📅 Month by month</h2><p class="lede">Average, rough-day and biggest wave heights.</p>
      <div class="card"><div id="monthly" class="chart"></div></div></div>
    <div><h2>⚡ Wave energy delivered</h2><p class="lede">How much push the waves carried toward shore each month.</p>
      <div class="card"><div id="energy" class="chart"></div></div></div>
  </section>

  <section class="grid two">
    <div><h2>🧭 Where the waves come from</h2><p class="lede">Each wedge shows how often waves arrive from that direction.</p>
      <div class="card"><div id="rose" class="chart"></div><p class="t-sub" style="margin:6px 0 0">Distance from the center = % of all wave readings from that direction.</p></div></div>
    <div><h2>🎵 The ocean's playlist</h2><p class="lede">Which wave “rhythms” carry the most energy each season. Peaks on the right = long, powerful swell.</p>
      <div class="card"><div id="spectrum" class="chart"></div></div></div>
  </section>

  <section><h2>🧪 Below the surface — Smart Mooring sensors</h2>
    <p class="lede">Instruments hanging under the buoy: water temperature, dissolved oxygen, currents and more.</p>
    %%SENSORS%%</section>

  <section><h2>🌬️ Storms leave a fingerprint</h2><p class="lede">When air pressure (top) drops sharply, the wind (middle) picks up and the waves (bottom) jump. That's a storm passing. *Wind is estimated by the buoy from the waves.</p>
    <div class="card"><div id="pressure" class="chart"></div></div></section>

  <section><h2>🌀 Storm leaderboard</h2><p class="lede">%%STORM_LEDE%%</p>
    <div class="card tablewrap"><table><thead><tr><th>Rank</th><th>Started</th><th>Lasted</th><th>Peak waves</th><th>Rhythm</th><th>From</th><th>Lowest pressure (hPa)</th><th>Energy (kWh/m)</th></tr></thead>
    <tbody>%%STORM_ROWS%%</tbody></table>%%STORM_BTN%%</div></section>

  <section><h2>🔧 Buoy health</h2><p class="lede">Battery (bottom) and the humidity inside the hull (top). Humidity creeping upward can mean moisture is getting in.%%HEALTH_NOTE%%</p>
    <div class="card"><div id="health" class="chart"></div></div></section>

  %%EXPLAIN%%

  <section>
    <details><summary>⚠️ Data-quality notes — what was cleaned and why</summary><ul>%%QC%%</ul></details>

    <details><summary>ℹ️ About this data</summary><ul>%%HOWTO%%</ul></details>
  </section>
  <footer>Generated %%GENERATED%% %%FOOTSRC%%. Data: Sofar Ocean Spotter %%SPOTTER%%, University of New England.</footer>
</div>
%%PLOTLY_TAG%%
<script>
const FIGS = %%FIGS%%;
const ROSEMAPS = %%ROSEMAPS%%;
// put the little map under a rose, lined up with its outer ring (re-done whenever Plotly redraws it)
function placeRoseMap(el, svg){
  const fl = el._fullLayout, sp = fl && fl.polar && fl.polar._subplot;
  if (!sp || !sp.radius) return;
  let m = el.querySelector(':scope > .rosemap');
  if (!m){ m = document.createElement('div'); m.className = 'rosemap'; m.innerHTML = svg.replaceAll('rmc', el.id + '-rmc');
           m.style.cssText = 'position:absolute;pointer-events:none;z-index:0'; el.style.position = 'relative'; el.prepend(m); }
  const r = sp.radius;
  Object.assign(m.style, {left:(sp.cx - r)+'px', top:(sp.cy - r)+'px', width:(2*r)+'px', height:(2*r)+'px'});
}
function unitKey(){ return unit==='m' ? 'metric' : 'us'; }
%%MAPJS%%
const M2FT = 3.28084;
let unit = 'ft';
try { unit = localStorage.getItem('buoy-unit') || 'ft'; } catch (e) {}
const ORIG = JSON.parse(JSON.stringify(FIGS));
function css(v){return getComputedStyle(document.documentElement).getPropertyValue(v).trim();}
const UCV={len:[v=>v*3.28084,'ft','m'],temp:[c=>c*9/5+32,'°F','°C'],dtemp:[c=>c*9/5,'°F','°C'],cur:[v=>v*0.0194384,'kn','cm/s'],wenergy:[v=>v*0.3048,'kWh/ft','kWh/m'],pres:[v=>v*0.02953,'inHg','hPa'],speed:[v=>v*2.23694,'mph','m/s']};
function sub(s,u){ if(typeof s!=='string') return s;
  s=s.replace(/\{rng:(\w+):([\d.]+):([\d.]*)\}/g,(m0,c,a,b)=>{ const k=UCV[c]; if(!k) return m0; a=+a;
    const f=v=>{ const x=u==='ft'?k[0](v):v; return x>=3? x.toFixed(0) : String(+x.toFixed(x<1&&u!=='ft'?2:1)); };
    return b===''? '≥'+f(a)+' '+(u==='ft'?k[1]:k[2]) : f(a)+'–'+f(+b)+' '+(u==='ft'?k[1]:k[2]); });
  s=s.replace(/\{(\w+):([-\d.]+):(\d):?(\d)?\}/g,(m0,c,v,d,du)=>{ const k=UCV[c]; if(!k) return m0; v=+v; return u==='ft'? k[0](v).toFixed(du===undefined?+d:+du)+' '+k[1] : v.toFixed(+d)+' '+k[2]; });
  return s.replaceAll('DEGU',u==='ft'?'°F':'°C').replaceAll('CURU',u==='ft'?'kn':'cm/s').replaceAll('SPDU',u==='ft'?'mph':'m/s').replaceAll('PRESU',u==='ft'?'inHg':'hPa').replaceAll('M2U',u==='ft'?'ft²/Hz':'m²/Hz').replaceAll('WENU',u==='ft'?'kWh/ft':'kWh/m').replaceAll('BULBU',u==='ft'?'foot':'meter').replaceAll('FLOWU',u==='ft'?'cfs':'m³/s').replaceAll('DISTU',u==='ft'?'miles':'km').replaceAll('PRESD',u==='ft'?'2f':'0f').replaceAll('UNIT',u); }
function scaleArr(a,k){return Array.isArray(a)? a.map(x=>Array.isArray(x)? scaleArr(x,k): (x==null? null: x*k)) : a;}
function themed(layout){
  const ink=css('--ink2'), grid=css('--grid');
  const L = Object.assign({}, layout, {paper_bgcolor:'rgba(0,0,0,0)', plot_bgcolor:'rgba(0,0,0,0)',
    font:{family:'system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif', color:ink, size:13},
    margin:layout.margin||{l:60,r:20,t:30,b:50}, hoverlabel:{font:{size:13}}});
  for (const k of Object.keys(L)) if (/^[xy]axis\d*$/.test(k)) {
    L[k]=Object.assign({gridcolor:grid, zerolinecolor:grid, linecolor:grid}, L[k]);
    if (typeof L[k].title === 'string') L[k].title = {text: L[k].title, standoff: 10};
    if (L[k].title) L[k].title.font = Object.assign({size: 13, color: ink}, L[k].title.font || {});
  }
  if (!L.xaxis) L.xaxis={gridcolor:grid}; if(!L.yaxis) L.yaxis={gridcolor:grid};
  if (L.polar){L.polar=Object.assign({bgcolor:'rgba(0,0,0,0)'},L.polar);
    L.polar.angularaxis=Object.assign({gridcolor:grid,linecolor:grid},L.polar.angularaxis);
    L.polar.radialaxis=Object.assign({gridcolor:grid,linecolor:grid},L.polar.radialaxis);
    if (typeof L.polar.radialaxis.title === 'string') L.polar.radialaxis.title = {text: L.polar.radialaxis.title, font:{size:12, color:ink}};}
  if (L.map) { const dark = getComputedStyle(document.body).backgroundColor.match(/\d+/g).slice(0,3).reduce((a,c)=>a+ +c,0) < 300;
    L.map = Object.assign({}, L.map, {style: dark ? 'carto-darkmatter' : 'carto-positron'}); delete L.xaxis; delete L.yaxis;
    if (L.legend) L.legend = Object.assign({}, L.legend, {bgcolor: dark ? 'rgba(26,26,25,0.8)' : 'rgba(255,255,255,0.8)'}); }
  if (L.xaxis && L.xaxis.rangeselector) L.xaxis.rangeselector=Object.assign({bgcolor:css('--chip'),activecolor:css('--chip2'),font:{color:ink}},L.xaxis.rangeselector);
  return L;
}

// ---------- tide chart (NOAA high/low predictions, smooth cosine curve between them) ----------
let TIDES = %%TIDES%%;                      // [{t:'YYYY-MM-DD HH:MM' local, v: ft, type:'H'|'L'}]
const TIDE_ST = %%TIDE_ST%%, SITE_TZ = %%TZ%%;
const tms = s => Date.parse(s.replace(' ','T')+':00Z');          // treat site-local clock times as plain numbers
const tstr = ms => new Date(ms).toISOString().slice(0,16).replace('T',' ');
function siteNow(){ const p=new Intl.DateTimeFormat('en-CA',{timeZone:SITE_TZ,year:'numeric',month:'2-digit',day:'2-digit',
  hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date()); const g=k=>p.find(x=>x.type===k).value;
  return `${g('year')}-${g('month')}-${g('day')} ${g('hour')}:${g('minute')}`; }
function clock(s){ const [h,m]=s.slice(11,16).split(':').map(Number); return `${(h%12)||12}:${String(m).padStart(2,'0')} ${h<12?'AM':'PM'}`; }
function fmtH(ft){ return unit==='ft'? ft.toFixed(1)+' ft' : (ft/M2FT).toFixed(2)+' m'; }
function renderTide(){
  const el=document.getElementById('tide'); if(!el || !TIDES.length) return;
  const now=siteNow(), nowMs=tms(now), day0=tms(now.slice(0,10)+' 00:00'), end=day0+48*3600e3;
  const ev=TIDES.map(e=>({ms:tms(e.t), t:e.t, v:+e.v, type:e.type})).sort((a,b)=>a.ms-b.ms);
  const k = unit==='ft'? 1 : 1/M2FT, xs=[], ys=[];
  for (let i=0;i<ev.length-1;i++){ const a=ev[i], b=ev[i+1];
    for (let ms=Math.max(a.ms,day0-3600e3); ms<b.ms && ms<=end+3600e3; ms+=10*60e3){
      const f=(ms-a.ms)/(b.ms-a.ms); xs.push(tstr(ms)); ys.push((a.v+(b.v-a.v)*(1-Math.cos(Math.PI*f))/2)*k); } }
  const vis=ev.filter(e=>e.ms>=day0 && e.ms<=end), ink=css('--ink2'), acc=css('--accent'), narrow=el.clientWidth<480;
  let cur=null; for (let i=0;i<ev.length-1;i++) if (ev[i].ms<=nowMs && nowMs<ev[i+1].ms){ const a=ev[i],b=ev[i+1],f=(nowMs-a.ms)/(b.ms-a.ms);
    cur={v:a.v+(b.v-a.v)*(1-Math.cos(Math.PI*f))/2, rising:b.type==='H', next:b}; }
  const data=[
    {x:xs,y:ys,type:'scatter',mode:'lines',line:{color:acc,width:2.5,shape:'spline'},fill:'tozeroy',fillcolor:'rgba(28,92,171,0.13)',
     hovertemplate:'%{x|%a %I:%M %p}<br>%{y:.1f} '+unit+'<extra></extra>',name:'tide'},
    {x:vis.map(e=>e.t),y:vis.map(e=>e.v*k),type:'scatter',mode:'markers+text',marker:{size:7,color:acc},
     text:vis.map(e=>(narrow?'':(e.type==='H'?'High ':'Low '))+clock(e.t)),textposition:vis.map(e=>(e.type==='H'?'top ':'bottom ')+(e.ms-day0<3*3600e3?'right':end-e.ms<3*3600e3?'left':'center')),
     cliponaxis:false,textfont:{size:11,color:ink},hovertemplate:vis.map(e=>(e.type==='H'?'High tide':'Low tide')+'<br>%{x|%a %I:%M %p}<br>'+fmtH(e.v)+'<extra></extra>'),name:'hi/lo'}];
  if (cur) data.push({x:[now],y:[cur.v*k],type:'scatter',mode:'markers',marker:{size:12,color:'#F79026',line:{color:'#fff',width:2}},
     hovertemplate:'Now: '+fmtH(cur.v)+(cur.rising?' and rising':' and falling')+'<extra></extra>',name:'now'});
  const lo=Math.min(...ys), hi=Math.max(...ys), pad=(hi-lo)*0.28;
  const L=themed({showlegend:false,height:250,margin:{l:46,r:14,t:22,b:30},
    xaxis:{type:'date',range:[tstr(day0-40*60e3),tstr(end+40*60e3)],tickformat:'%-I %p',dtick:(narrow?12:6)*3600e3,tickangle:0},
    yaxis:{title:'Tide ('+unit+')',range:[lo-pad,hi+pad],zeroline:true},
    shapes:[{type:'line',x0:now,x1:now,y0:0,y1:1,yref:'paper',line:{color:'#F79026',width:1.5,dash:'dot'}},
            {type:'line',x0:tstr(day0+24*3600e3),x1:tstr(day0+24*3600e3),y0:0,y1:1,yref:'paper',line:{color:css('--grid'),width:1}}],
    annotations:[{x:tstr(day0+12*3600e3),y:1.0,yref:'paper',yanchor:'bottom',text:'<b>Today</b>',showarrow:false,font:{size:12,color:ink}},
                 {x:tstr(day0+36*3600e3),y:1.0,yref:'paper',yanchor:'bottom',text:'<b>Tomorrow</b>',showarrow:false,font:{size:12,color:ink}}]});
  try{ Plotly.react(el,data,L,{responsive:true,displaylogo:false,displayModeBar:false}); }catch(e){ console.error('tide',e); }
  const nx=document.getElementById('tide-next');
  if (nx){ const up=ev.filter(e=>e.ms>nowMs).slice(0,2);
    nx.innerHTML=(cur? `<span>Now: <b>${fmtH(cur.v)}</b> ${cur.rising?'⬆️ rising':'⬇️ falling'}</span>`:'')+
      up.map(e=>`<span>Next ${e.type==='H'?'high':'low'}: <b>${clock(e.t)}</b> (${fmtH(e.v)})</span>`).join(''); }
}
async function refreshTides(){   // page left open for a while? fetch fresh predictions straight from NOAA
  if (!TIDE_ST) return; const now=siteNow(), last=TIDES.length? tms(TIDES[TIDES.length-1].t):0;
  if (last > tms(now)+36*3600e3) return;
  const d=new Date(tms(now)-86400e3).toISOString().slice(0,10).replaceAll('-','');
  try{ const r=await fetch(`https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=predictions&application=UNE_buoy&begin_date=${d}&range=96&datum=MLLW&station=${TIDE_ST}&time_zone=lst_ldt&units=english&interval=hilo&format=json`);
    const j=await r.json(); if (j.predictions && j.predictions.length){ TIDES=j.predictions; renderTide(); } }catch(e){ console.warn('tides',e); }
}
%%CHARTFIT%%
function render(){
  const k = unit==='ft'? M2FT:1;
  let chartLayers = [];
  for (const id of Object.keys(ORIG)){
    const el=document.getElementById(id); if(!el) continue;
    const f=JSON.parse(JSON.stringify(ORIG[id]));
    if ((id==='wcol'||id==='wcola') && innerWidth<640){ f.layout.annotations=[]; f.layout.margin.l=56; f.layout.margin.r=6;
      for (const t of f.data) if (t.colorbar){ t.colorbar.thickness=8; t.colorbar.title.text=''; } }
    for (const t of f.data){
      if (t.meta==='temp' && unit==='ft' && t.y && t.type!=='heatmap') t.y=t.y.map(v=>v==null?null:v*1.8+32);
      if (t.meta==='temp' && unit==='ft' && t.type==='heatmap') t.z=t.z.map(r=>r.map(v=>v==null?null:v*1.8+32));
      if (t.meta==='dtemp' && unit==='ft' && t.type==='heatmap'){ t.z=t.z.map(r=>r.map(v=>v==null?null:v*1.8)); t.zmin*=1.8; t.zmax*=1.8; }
      if (t.meta==='m2' && unit==='ft' && t.y) t.y=t.y.map(v=>v==null?null:v*10.7639);
      if (t.meta==='hpa' && unit==='ft' && t.y) t.y=t.y.map(v=>v==null?null:v*0.02953);
      if (t.meta==='wen' && unit==='ft' && t.y) t.y=t.y.map(v=>v==null?null:v*0.3048);
      const cb=t.marker&&t.marker.colorbar; if (cb&&cb.title){ cb.title.text=sub(cb.title.text,unit); }
      if (t.meta==='flow' && unit==='m' && t.y) t.y=t.y.map(v=>v==null?null:v*0.0283168);
      if (t.meta==='km' && unit==='m' && t.marker && Array.isArray(t.marker.color)){ t.marker.color=t.marker.color.map(v=>v==null?null:v*0.0283168); t.marker.cmin*=0.0283168; t.marker.cmax*=0.0283168; }
      if (t.meta==='km' && unit==='ft'){ if (t.x) t.x=t.x.map(v=>v==null?null:v*0.621371); if (t.y) t.y=t.y.map(v=>v==null?null:v*0.621371); }
      if (t.yft){ if (unit==='ft') t.y=t.yft; delete t.yft; }
      if (t.meta==='mph' && unit==='m' && t.y) t.y=t.y.map(v=>v==null?null:v/2.23694);
      if (t.meta==='cur' && unit==='ft'){ if (t.y) t.y=t.y.map(v=>v==null?null:v*0.0194384); }
      if (t.meta==='len2'){ if(t.x) t.x=scaleArr(t.x,k); if(t.y) t.y=scaleArr(t.y,k); }
      if (t.meta==='len'){ if(t.y && t.type!=='heatmap') t.y=scaleArr(t.y,k); if(t.type==='heatmap'){t.z=scaleArr(t.z,k); t.zmax=t.zmax*k;}
        if(t.type==='box') for (const q of ['q1','median','q3','lowerfence','upperfence','mean']) if(t[q]) t[q]=scaleArr(t[q],k); }
      t.hovertemplate=sub(t.hovertemplate,unit); if (t.name) t.name=sub(t.name,unit);
      if (t.colorbar&&t.colorbar.title) t.colorbar.title.text=sub(t.colorbar.title.text,unit);
    }
    const L=themed(JSON.parse(sub(JSON.stringify(f.layout),unit)));
    if (L.map && mapMode==='chart') {           // NOAA nautical chart: soundings + depth contours, in the page's units
      const dp=encodeURIComponent(JSON.stringify({ECDISParameters:{DynamicParameters:{Parameter:[{name:'DisplayDepthUnits',value: unit==='ft'?2:1}]}}}));
      L.map.style='white-bg';
      chartLayers=[{sourcetype:'raster', below:'traces', sourceattribution:'NOAA Office of Coast Survey — not for navigation',
        source:['https://gis.charttools.noaa.gov/arcgis/rest/services/MCS/NOAAChartDisplay/MapServer/exts/MaritimeChartService/WMSServer?service=WMS&request=GetMap&version=1.3.0&layers=0,1,2,3,4,5,6,7&styles=&format=image/png&transparent=false&crs=EPSG:3857&width=256&height=256&bbox={bbox-epsg-3857}&display_params='+dp]}];
    }
    if (L.map) L.height = Math.max(380, el.clientHeight || 0);
    const cfg = L.map ? {responsive:true,displaylogo:false,modeBarButtonsToRemove:['lasso2d','select2d']} : chartFit(el, f, L);
    if (id==='timeline') shadeByZoom(el, L);
    try {
      const p = Plotly.react(el,f.data,L,cfg);
      if (ROSEMAPS[id]) { Promise.resolve(p).then(()=>placeRoseMap(el, ROSEMAPS[id]));
        if (!el._rmHook && el.on){ el._rmHook = 1; el.on('plotly_afterplot', ()=>placeRoseMap(el, ROSEMAPS[id])); } }
      // raster layers must be added after the new base style has loaded, or MapLibre drops them
      if (L.map) { const lay = (mapMode==='chart') ? chartLayers : [];
        Promise.resolve(p).then(()=>setTimeout(()=>Plotly.relayout(el, {'map.layers': lay}), 150)); }
    } catch(e) { console.error('chart '+id, e); }
  }
  document.querySelectorAll('[data-map]').forEach(b=>b.setAttribute('aria-pressed', b.dataset.map===mapMode));
  document.querySelectorAll('.tmp').forEach(el=>{const c=parseFloat(el.dataset.c); if(isNaN(c))return;
    el.textContent = unit==='ft'? (c*9/5+32).toFixed(1)+' °F' : c.toFixed(1)+' °C';});
  document.querySelectorAll('.spd').forEach(el=>{const v=parseFloat(el.dataset.ms); if(isNaN(v))return;
    el.textContent = unit==='ft'? (v*2.23694).toFixed(0)+' mph' : v.toFixed(1)+' m/s';});
  document.querySelectorAll('.len').forEach(el=>{const m=parseFloat(el.dataset.m); if(isNaN(m))return;
    const v = unit==='ft'? m*M2FT : m; const lt = el.dataset.lt? '<':'';
    el.textContent = lt + (unit==='ft'? v.toFixed(el.dataset.lt?0:1)+' ft' : v.toFixed(el.dataset.lt?1:2)+' m');});
  try { renderMap(); } catch(e) { console.error('map', e); }
  renderTide();
  document.getElementById('u-ft').setAttribute('aria-pressed', unit==='ft');
  document.getElementById('u-m').setAttribute('aria-pressed', unit==='m');
}
document.getElementById('u-ft').onclick=()=>{unit='ft'; try{localStorage.setItem('buoy-unit',unit)}catch(e){} render();};
document.getElementById('u-m').onclick=()=>{unit='m'; try{localStorage.setItem('buoy-unit',unit)}catch(e){} render();};
function curTheme(){ const r=document.documentElement; return r.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); }
function slideKnobs(){ document.querySelectorAll('.segctl').forEach(g=>{ const on=g.querySelector('button[aria-pressed="true"]'), k=g.querySelector('.knob');
  if(on&&k){ k.style.left=on.offsetLeft+'px'; k.style.width=on.offsetWidth+'px'; } }); }
function syncTheme(){ const t=curTheme(); document.getElementById('th-light').setAttribute('aria-pressed', t==='light'); document.getElementById('th-dark').setAttribute('aria-pressed', t==='dark'); slideKnobs(); }
function setTheme(t){ document.documentElement.dataset.theme=t; try{localStorage.setItem('buoy-theme',t)}catch(e){} syncTheme(); render(); }
document.getElementById('th-light').onclick=()=>setTheme('light');
document.getElementById('th-dark').onclick=()=>setTheme('dark');
new MutationObserver(slideKnobs).observe(document.body,{subtree:true,attributes:true,attributeFilter:['aria-pressed']});
matchMedia('(prefers-color-scheme: dark)').addEventListener('change',syncTheme);
window.addEventListener('resize',slideKnobs);
setTimeout(syncTheme,0);
try{const t=localStorage.getItem('buoy-theme'); if(t) document.documentElement.dataset.theme=t;}catch(e){}
matchMedia('(prefers-color-scheme: dark)').addEventListener('change',render);
const sm=document.getElementById('storm-more');
if (sm) { sm.dataset.all = sm.textContent;
  sm.onclick=()=>{const open=sm.getAttribute('aria-expanded')==='true';
    document.querySelectorAll('tr.more').forEach(r=>{r.classList.toggle('hidden',open); r.hidden=open;});
    sm.setAttribute('aria-expanded',String(!open));
    sm.textContent = open? sm.dataset.all : 'Show top 10 only ▴';}; }
let mapMode='street';
try{ mapMode = localStorage.getItem('buoy-map') || 'street'; }catch(e){}
document.querySelectorAll('[data-map]').forEach(b=>b.onclick=()=>{mapMode=b.dataset.map; try{localStorage.setItem('buoy-map',mapMode)}catch(e){} render();});
render();
refreshTides(); setInterval(()=>{refreshTides(); renderTide();}, 10*60e3);
</script>
</body></html>
"""


# ---- Coastal modern (Dec 2026): new page head + body; the chart/map script above is kept as it was ----
_SCRIPT = TEMPLATE[TEMPLATE.index('%%PLOTLY_TAG%%'):]
TEMPLATE = ('<!doctype html>\n<html lang="en" data-theme="light"><head>' + theme.head('%%SHORT%% wave buoy · UNE Marine Monitoring Network')
            + theme.FORCE_LIGHT +
            """<script>try{const u=localStorage.getItem('une-units'); if(u){ const m=u==='metric'; localStorage.setItem('buoy-unit', m?'m':'ft'); localStorage.setItem('wq-unit', m?'si':'us'); localStorage.setItem('net-unit', m?'si':'us'); }}catch(e){}
document.addEventListener('click',e=>{ const b=e.target.closest&&e.target.closest('#u-si,#u-m,#u-us,#u-ft'); if(b){ try{localStorage.setItem('une-units',(b.id==='u-si'||b.id==='u-m')?'metric':'imperial')}catch(_){} } },true);</script>
%%MAPHEAD%%<style>""" + theme.CSS + '%%MAPCSS%%' + '</style></head>\n<body>%%BODY%%\n'
            + theme.restyle_script(_SCRIPT).replace('</body>', '<script>' + theme.JS + theme.LIVE_JS + '</script></body>', 1))
