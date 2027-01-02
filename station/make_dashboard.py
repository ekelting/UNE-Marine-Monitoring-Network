"""
make_dashboard.py — builds the page (index.html) for a UNE weather / environmental station.
Same look and behaviour as the buoy pages. Charts and tiles come from site.json → "vars".
"""
import html
import json
import os as _os
import sys as _sys

import numpy as np
import pandas as pd

import core as bc
import wxfull

_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'shared'))
import explain  # noqa: E402
import theme  # noqa: E402
import envfull  # noqa: E402
import mapjs  # noqa: E402
import chartfit  # noqa: E402
_sys.path.append(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'sonde'))
import why  # noqa: E402

# UNE colors for the measurement colors in each station's site.json (written before the palette change)
_UNE = {'#eb6834': '#F26649', '#2a78d6': '#0096D6', '#1baf7a': '#2E9B80', '#4a3aa7': '#675894', '#eda100': '#F79026',
        '#008300': '#C4D82E', '#8a6d3b': '#81720F', '#0d366b': '#163E70'}
for _v in bc.VARS:
    if _v.get('color'):
        _v['color'] = _UNE.get(_v['color'].lower(), _v['color'])
_TEMP_RAMP = ['#163E70', '#0096D6', '#7DB7D2', '#FCE6B6', '#F79026', '#F26649']


SOIL_T = [[0, '#163E70'], [.25, '#0096D6'], [.5, '#7DB7D2'], [.65, '#FCE6B6'], [.85, '#F79026'], [1, '#F26649']]


def month_ramp(v):
    """Color scale for a measurement's month bars: temperatures run cold to warm; others run from a pale tint to the chart color."""
    if v['key'].endswith('temp_c') or v['key'].startswith('soil_t') or v['key'] == 'dewpt_c':
        return _TEMP_RAMP
    col = v.get('color') or '#0096D6'
    return [theme.mix('#F6F5F0', col, .12), theme.mix('#F6F5F0', col, .55), col]

BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    '#163E70', '#F26649', '#0096D6', '#F79026', '#9E3D96', '#2E9B80', '#675894', '#860038')
CAT = [ORANGE, BLUE, AQUA, VIOLET, YELLOW, MAGENTA, GREEN, RED]
SEQ = ['#E6F3F8', '#BFE0EC', '#7DB7D2', '#3FA9D8', '#0096D6', '#0B6AA8', '#163E70']   # UNE blues, light to dark
UNITPH = {'temp': 'TUNIT', 'speed': 'SUNIT', 'rain': 'RUNIT', 'len': 'LUNIT', 'solar': 'WUNIT', 'kpa': 'KUNIT'}
esc = html.escape


def _clean(v):
    if isinstance(v, (list, tuple, np.ndarray)):
        return [_clean(x) for x in v]
    if isinstance(v, (float, np.floating)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, np.integer):
        return int(v)
    return v


def _ts(idx):
    return [t.strftime('%Y-%m-%d %H:%M') for t in idx]


def _loc(df):
    d = df.copy()
    d = bc.naive(d)
    return d


def ulabel(v):
    return UNITPH.get(v.get('conv'), v.get('unit', ''))


def cv(value, v, dec=None):
    """A number the page re-formats when the visitor switches units."""
    if value is None or not np.isfinite(value):
        return '—'
    d = v.get('dec', 1) if dec is None else dec
    return f'<span class="cv" data-v="{value}" data-c="{v.get("conv", "")}" data-u="{esc(v.get("unit", ""))}" data-d="{d}">{value:.{d}f} {esc(v.get("unit", ""))}</span>'


def build_figs(S):
    df = S['df']
    figs = {}
    # ---------- timeline: stacked panels on one time axis ----------
    cut = df.index.max() - pd.Timedelta(days=60)
    old = bc.resample(df[df.index < cut], '1h') if (df.index < cut).any() else pd.DataFrame()
    recent = df[df.index >= cut]
    P = _loc(pd.concat([old, recent]) if len(old) else recent)
    gaps = P.index.to_series().diff() > pd.Timedelta(hours=3)
    if gaps.any():
        P = pd.concat([P, pd.DataFrame(index=P.index[gaps.values] - pd.Timedelta(minutes=1), columns=P.columns, dtype=float)]).sort_index()
    H = _loc(S['hourly'])

    def _own(frame, col):
        # one measurement's own readings: sensors on the same station report at different rates (soil every 10 min,
        # air every 5), so skip the empty slots between readings and break the line only at gaps over 3 hours
        c = frame[col].dropna()
        g = c.index.to_series().diff() > pd.Timedelta(hours=3)
        if g.any():
            c = pd.concat([c, pd.Series(np.nan, index=c.index[g.values] - pd.Timedelta(minutes=1))]).sort_index()
        return c
    panels = []
    for v in bc.VARS:
        if v['key'] not in df or v.get('agg') == 'dir' or not v.get('panel'):
            continue
        if v['panel'] not in [p for p, _ in panels]:
            panels.append((v['panel'], []))
        dict(panels)[v['panel']].append(v)
    n = len(panels)
    gap = 0.04
    wts = [1] * n
    hs_ = [(1 - gap * (n - 1)) * w / sum(wts) for w in wts]
    tops = [1 - sum(hs_[:i]) - gap * i for i in range(n)]
    lay = dict(showlegend=True, legend=dict(orientation='h', y=-0.03, yanchor='top', x=0, xanchor='left'),
               height=int(165 * sum(wts) + 150), margin=dict(l=70, r=20, t=50, b=40), hovermode='x unified',
               xaxis=dict(type='date', anchor=f'y{n if n > 1 else ""}',
                          rangeselector=dict(buttons=[dict(count=1, label='1 day', step='day', stepmode='backward'),
                                                      dict(count=3, label='3 days', step='day', stepmode='backward'),
                                                      dict(count=7, label='1 wk', step='day', stepmode='backward'),
                                                      dict(count=1, label='1 mo', step='month', stepmode='backward')], x=0, y=1.0, yanchor='bottom')))
    tr = []
    # Two versions of every line, swapped by the page as you zoom: zoomed out (more than ~5 weeks shown) each line is a
    # daily average with a light band from that day's low to high, and rain is daily totals; zoomed in it is every reading.
    D = _loc(df)
    def _daily(col):
        c = D[col].dropna()
        g = c.resample('1D')
        return g.min(), g.max(), g.mean()
    for i, (title, vs) in enumerate(panels):
        ax = '' if i == 0 else str(i + 1)
        top, h = tops[i], hs_[i]
        units = ulabel(vs[0])
        PEAK = {'gust_ms', 'solar_wm2', 'par'}   # drop to zero every night or are peaks already: show each day's peak
        band = len(vs) <= 2 and not any(x['key'] in PEAK for x in vs)   # bands only where they won't pile up
        lay['yaxis' + ax] = dict(title=f'{title} ({units})' if units else title, domain=[max(top - h, 0), top], anchor='x',
                                 rangemode='tozero' if vs[0].get('agg') == 'sum' or vs[0].get('conv') == 'speed' else 'normal')
        for j, v in enumerate(vs):
            col = v.get('color') or CAT[(i + j) % len(CAT)]
            k, dec, u = v['key'], str(v.get('dec', 1)), ulabel(v)
            if v.get('agg') == 'sum':
                dt = H[k].resample('1D').sum(min_count=1)
                tr.append(dict(type='bar', uid=f'd:{k}', name=v['label'] + ' (daily total)', x=_ts(dt.index), y=_clean(dt.values),
                               marker=dict(color=col), meta=v.get('conv'), xaxis='x', yaxis='y' + ax,
                               hovertemplate='%{x|%b %d}: %{y:.2f} ' + u + '<extra>' + esc(v['label']) + ', daily total</extra>'))
                tr.append(dict(type='bar', uid=f'r:{k}', name=v['label'] + ' (hourly total)', x=_ts(H.index), y=_clean(H[k].values),
                               marker=dict(color=col), meta=v.get('conv'), xaxis='x', yaxis='y' + ax,
                               hovertemplate='%{y:.2f} ' + u + '<extra>' + esc(v['label']) + '</extra>'))
            else:
                mn, mx, me = _daily(k); x = _ts(me.index)
                if band:
                    # one closed shape per unbroken run of days, so the band never stretches across a gap
                    ok = me.notna().values; bx, by = [], []
                    runs = np.split(np.arange(len(ok)), np.where(np.diff(ok.astype(int)) != 0)[0] + 1)
                    for r in runs:
                        if len(r) and ok[r[0]]:
                            xs = [x[j] for j in r]; bx += xs + xs[::-1] + [None]; by += list(mx.values[r]) + list(mn.values[r][::-1]) + [None]
                    tr.append(dict(type='scatter', uid=f'd:{k}:band', mode='lines', x=bx, y=_clean(np.array(by, dtype=float)), fill='toself',
                                   fillcolor=col + '30', line=dict(width=0, color=col), meta=v.get('conv'), xaxis='x', yaxis='y' + ax,
                                   hoverinfo='skip', showlegend=False))
                if k in PEAK:
                    tr.append(dict(type='scatter', uid=f'd:{k}', mode='lines', name=v['label'], x=x, y=_clean(mx.values),
                                   line=dict(color=col, width=1.6), connectgaps=False, meta=v.get('conv'), xaxis='x', yaxis='y' + ax,
                                   hovertemplate='%{x|%b %d}: peak %{y:.' + dec + 'f} ' + u + '<extra>' + esc(v['label']) + '</extra>'))
                else:
                    tr.append(dict(type='scatter', uid=f'd:{k}', mode='lines', name=v['label'], x=x, y=_clean(me.values),
                                   line=dict(color=col, width=1.8), connectgaps=False, meta=v.get('conv'), xaxis='x', yaxis='y' + ax,
                                   customdata=_clean(np.c_[mn.values, mx.values]),
                                   hovertemplate='%{x|%b %d}: average %{y:.' + dec + 'f} ' + u + ' (low %{customdata[0]:.' + dec + 'f}, high %{customdata[1]:.' + dec + 'f})<extra>' + esc(v['label']) + '</extra>'))
                tr.append(dict(type='scattergl', uid=f'r:{k}', mode='lines', name=v['label'], x=_ts(_own(P, k).index), y=_clean(_own(P, k).values),
                               line=dict(color=col, width=1.4), connectgaps=False, meta=v.get('conv'), xaxis='x', yaxis='y' + ax,
                               hovertemplate='%{y:.' + dec + 'f} ' + u + '<extra>' + esc(v['label']) + '</extra>'))
    # One small legend per panel, just above its top-right corner, instead of one long legend under the chart.
    # Panels with a single line need no legend (the axis title names it).
    lay.pop('legend', None)
    for i, (title, vs) in enumerate(panels):
        ax = '' if i == 0 else str(i + 1)
        mine = [t for t in tr if t.get('yaxis') == 'y' + ax]
        lname = 'legend' if i == 0 else f'legend{i + 1}'
        multi = len({(t.get('uid') or '').split(':')[1] if ':' in (t.get('uid') or '') else t.get('name')
                     for t in mine if t.get('showlegend', True) is not False}) > 1      # one entry per measurement
        for t in mine:
            t['legend'] = lname
            if not multi:
                t['showlegend'] = False
        if multi:
            lay[lname] = dict(orientation='h', x=1, xanchor='right', y=tops[i], yanchor='bottom', font=dict(size=11),
                              bgcolor='rgba(0,0,0,0)', itemsizing='constant', entrywidthmode='pixels')
    import extras
    if _os.path.basename(_os.path.normpath(_os.environ.get('BUOY_DIR', ''))) == 'old-orchard-beach-marsh':      # its spots are the legend: one strip on top for every panel
        for t in tr:
            t['showlegend'] = False
        for k in [k for k in lay if k.startswith('legend')]:
            lay.pop(k)
    figs['timeline'] = dict(data=tr, layout=lay)

    # ---------- day by day ----------
    dy = S['daily'].copy()
    dy.index = pd.to_datetime(dy.index)
    if len(dy):     # every calendar day, so days without readings show as gaps instead of straight lines across them
        dy = dy.reindex(pd.date_range(dy.index.min(), dy.index.max(), freq='D'))
    dkeys = [v for v in bc.VARS if v.get('daily') and (f'{v["key"]}_mean' in dy or f'{v["key"]}_total' in dy)]
    if dkeys and len(dy) > 1:
        n = len(dkeys)
        h = (1 - 0.06 * (n - 1)) / n
        tr, lay = [], dict(showlegend=False, height=200 * n + 70, margin=dict(l=70, r=20, t=20, b=40), xaxis=dict(type='date', anchor=f'y{n if n > 1 else ""}'))
        x = [d.strftime('%Y-%m-%d') for d in dy.index]
        for i, v in enumerate(dkeys):
            ax = '' if i == 0 else str(i + 1)
            top = 1 - i * (h + 0.06)
            col = v.get('color') or CAT[i % len(CAT)]
            k = v['key']
            if v.get('agg') == 'sum':
                tr.append(dict(type='bar', x=x, y=_clean(dy[f'{k}_total'].values), marker=dict(color=col), meta=v.get('conv'),
                               xaxis='x', yaxis='y' + ax, hovertemplate='%{x|%a %b %d}: <b>%{y:.2f} ' + ulabel(v) + '</b><extra>daily total</extra>'))
                ttl = f'Daily {v["label"].lower()} ({ulabel(v)})'
            else:
                # low-high band as one closed shape per unbroken run of days, so it never stretches across a gap
                lo_, hi_ = dy[f'{k}_min'].values, dy[f'{k}_max'].values
                ok = np.isfinite(np.asarray(dy[f'{k}_mean'].values, float)); bx, by = [], []
                for r in np.split(np.arange(len(ok)), np.where(np.diff(ok.astype(int)) != 0)[0] + 1):
                    if len(r) and ok[r[0]]:
                        xs = [x[j] for j in r]; bx += xs + xs[::-1] + [None]; by += list(hi_[r]) + list(lo_[r][::-1]) + [None]
                tr.append(dict(type='scatter', mode='lines', x=bx, y=_clean(np.array(by, dtype=float)), fill='toself',
                               fillcolor=col + '40', line=dict(width=0, color=col), meta=v.get('conv'), xaxis='x', yaxis='y' + ax,
                               hoverinfo='skip', showlegend=False))
                tr.append(dict(type='scatter', mode='lines', x=x, y=_clean(dy[f'{k}_mean'].values), line=dict(width=2, color=col),
                               customdata=_clean(np.c_[dy[f'{k}_min'].values, dy[f'{k}_max'].values]), meta=v.get('conv'),
                               xaxis='x', yaxis='y' + ax,
                               hovertemplate='%{x|%a %b %d}: average <b>%{y:.1f}</b> ' + ulabel(v) + '<extra></extra>'))
                ttl = f'{v["label"]} ({ulabel(v)})'
            lay['yaxis' + ax] = dict(title=ttl, domain=[max(top - h, 0), top], anchor='x')
        figs['days'] = dict(data=tr, layout=lay)

    # ---------- soil profile pictures: depth down the side, days across, color = temperature or wetness ----------
    st_k = sorted([v['key'] for v in bc.VARS if v['key'].startswith('soil_t_') and f'{v["key"]}_mean' in dy], key=lambda k: int(k.split('_')[-1]))
    sm_k = sorted([v['key'] for v in bc.VARS if v['key'].startswith('soil_moist_') and f'{v["key"]}_mean' in dy], key=lambda k: int(k.split('_')[-1]))
    if len(dy) > 1 and (len(st_k) > 1 or len(sm_k) > 1):
        x = [d.strftime('%Y-%m-%d') for d in dy.index]
        PX = 130 / 47.5            # pixels per cm of soil, the same in both pictures
        def _hdate(): return '%{x|%b %-d, %Y}'
        WXD = S.get('wxD')
        sunp = wxfull.sunshine(WXD) if WXD is not None else None
        if len(st_k) > 1:
            dep = [int(k.split('_')[-1]) for k in st_k]
            edges = [0] + [(a + b) / 2 for a, b in zip(dep, dep[1:])] + [dep[-1] + (dep[-1] - dep[-2]) / 2]
            air = _clean(dy['air_temp_c_mean'].values) if 'air_temp_c_mean' in dy else None
            z = [_clean(dy[f'{k}_mean'].values) for k in st_k]
            allv = [v for row in z + ([air] if air else []) for v in row if v is not None]
            sun = None
            if sunp is not None and len(sunp) and sunp.notna().any():
                sun = [None if not np.isfinite(sunp.get(pd.Timestamp(d), np.nan)) else round(float(sunp.get(pd.Timestamp(d))))
                       for d in dy.index]
            dpx = edges[-1] * PX; airpx, gap = (22, 12) if air else (0, 0); sunpx, gap2 = (22, 4) if sun else (0, 0)
            plot = dpx + airpx + gap + sunpx + gap2
            tr = []
            if sun:
                tr.append(dict(type='heatmap', x=x, y=['sun'], z=[sun], zmin=0, zmax=100, showscale=False, yaxis='y3', meta='soilsun',
                               colorscale=[[0, '#231F20'], [.2, '#5B4A2E'], [.55, '#E8B04B'], [1, '#FFE89A']],
                               hovertemplate=_hdate() + ' · sunshine: %{z}% of a clear day<extra></extra>'))
            if air:
                tr.append(dict(type='heatmap', x=x, y=['air'], z=[air], colorscale=SOIL_T, zmin=min(allv), zmax=max(allv), showscale=False,
                               yaxis='y2', meta='soilz-temp', hovertemplate=_hdate() + ' · air: %{z:.1f} TUNIT<extra></extra>'))
            tr.append(dict(type='heatmap', x=x, y=edges, z=z, colorscale=SOIL_T, zmin=min(allv), zmax=max(allv), meta='soilz-temp',
                           colorbar=dict(title=dict(text='TUNIT'), thickness=10, len=.85, y=.42),
                           hovertemplate=_hdate() + ' · %{text}: %{z:.1f} TUNIT<extra></extra>'))
            lay = dict(height=round(plot) + 36, margin=dict(l=70, r=20, t=6, b=30), showlegend=False, hovermode='closest',
                       meta=dict(soil=dict(depths=dep, edges=edges)), xaxis=dict(type='date', showgrid=False),
                       yaxis=dict(domain=[0, dpx / plot], showgrid=False, ticks='outside', zeroline=False))
            if air:
                lay['yaxis2'] = dict(domain=[(dpx + gap) / plot, (dpx + gap + airpx) / plot], showgrid=False, zeroline=False)
            if sun:
                lay['yaxis3'] = dict(domain=[(plot - sunpx) / plot, 1], showgrid=False, zeroline=False)
            figs['soilt'] = dict(data=tr, layout=lay)
        if len(sm_k) > 1:
            bot = [int(k.split('_')[-1]) for k in sm_k]
            edges = [0] + bot
            z = [_clean(dy[f'{k}_mean'].values) for k in sm_k]
            rain = _clean(dy['rain_mm_total'].values) if 'rain_mm_total' in dy else None
            dpx = edges[-1] * PX; rpx, gap = (50, 16) if rain else (0, 0); plot = dpx + rpx + gap
            tr = []
            if rain:
                tr.append(dict(type='bar', x=x, y=rain, yaxis='y2', marker=dict(color='#0096D6'), meta='soilrain'))
            tr.append(dict(type='heatmap', x=x, y=edges, z=z, meta='soilz-moist',
                           colorscale=[[0, '#F6EBD6'], [.4, '#BFE0EC'], [.75, '#0096D6'], [1, '#163E70']],
                           colorbar=dict(title=dict(text='%'), thickness=10, len=.7, y=.33),
                           hovertemplate=_hdate() + ' · %{text}: %{z:.1f}% water<extra></extra>'))
            lay = dict(height=round(plot) + 36, margin=dict(l=70, r=20, t=6, b=30), showlegend=False, hovermode='closest', bargap=0,
                       meta=dict(soil=dict(layers=edges)), xaxis=dict(type='date', showgrid=False),
                       yaxis=dict(domain=[0, dpx / plot], showgrid=False, ticks='outside', zeroline=False))
            if rain:
                lay['yaxis2'] = dict(domain=[(dpx + gap) / plot, 1], nticks=3, ticks='outside', showgrid=False, zeroline=False, title=dict(font=dict(size=11)))
            figs['soilm'] = dict(data=tr, layout=lay)

    # ---------- wind calendar: one arrow per day, bigger = windier ----------
    if 'wind_dir' in df and 'wind_ms' in df:
        d = _loc(df[['wind_dir', 'wind_ms']].dropna())
        if len(d):
            th = np.deg2rad(d['wind_dir'])
            g = pd.DataFrame({'u': -d['wind_ms'] * np.sin(th), 'v': -d['wind_ms'] * np.cos(th), 's': d['wind_ms'],
                              'h': d.index.floor('h')}, index=d.index).groupby(d.index.normalize())
            dd = pd.DataFrame({'u': g['u'].mean(), 'v': g['v'].mean(), 's': g['s'].mean(), 'n': g['h'].nunique()})
            dd = dd[dd['n'] >= 12]                                  # need at least half a day of readings
            if len(dd) >= 7:
                frm = (np.degrees(np.arctan2(-dd['u'], -dd['v'])) + 360) % 360
                c16 = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']
                mon = [t.strftime('%b %Y') for t in dd.index]
                months = list(dict.fromkeys(mon))
                # biggest arrow = this station's windy days (top 5%), so a sheltered station still shows its variety
                cap = max(float(dd['s'].quantile(0.95)), 1.0)
                rel = (dd['s'] / cap).clip(upper=1).values
                figs['windcal'] = dict(data=[dict(
                    type='scatter', mode='markers', x=[t.day for t in dd.index], y=mon, meta='speed',
                    customdata=_clean(dd['s'].round(2).values),
                    text=[f"{t.strftime('%a %b %d')}: from the {c16[int((f + 11.25) // 22.5) % 16]}" for t, f in zip(dd.index, frm)],
                    marker=dict(symbol='arrow-wide', angle=_clean(((frm + 180) % 360).round(0).values),
                                size=_clean((15 * (0.25 + rel)).round(1)), color='#163E70', line=dict(width=0)),
                    hovertemplate='%{text}, %{customdata:.0f} SUNIT average<extra></extra>')],
                    layout=dict(height=max(260, 36 * len(months) + 70), margin=dict(l=80, r=20, t=10, b=44), showlegend=False,
                                hovermode='closest', meta=dict(months=months, cap=round(cap, 2)),
                                xaxis=dict(title='Day of the month', dtick=5, range=[0.4, 31.6], fixedrange=True, showgrid=False),
                                yaxis=dict(type='category', categoryorder='array', categoryarray=months, fixedrange=True, showgrid=False)))

    # ---------- wind rose ----------
    if S.get('wxD') is not None and 'wind_dir' in df and 'gust_ms' in df:   # steady wind and gusts on one rose: two slim wedges per direction
        comp = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']
        B = wxfull.WIND_BINS
        labs = [wxfull.wind_label(i, lambda v: '{speed:%.3f:9}' % v) for i in range(len(B))]
        edges = [0] + [b_[0] * 2.23694 for b_ in B[:-1]] + [1e9]
        tr = []
        for i, (col_, what) in enumerate((('wind_ms', 'steady wind'), ('gust_ms', 'gusts'))):
            if col_ not in df:
                continue
            d = df[['wind_dir', col_]].dropna()
            n_all = len(d)
            d = d[d[col_] >= 0.45]            # under 1 mph the vane has no clear direction
            if len(d) < 100:
                continue
            sector = ((d['wind_dir'] % 360 + 11.25) // 22.5 % 16).astype(int).map(lambda j: comp[j])
            cut_ = pd.cut(d[col_] * 2.23694, bins=edges, labels=labs, right=False)
            tab = (pd.crosstab(sector, cut_) / n_all * 100).reindex(comp).fillna(0)
            base = np.zeros(16)
            for (lab_, b_) in zip(labs, B):
                rr = tab[lab_].values if lab_ in tab else np.zeros(16)
                tr.append(dict(type='barpolar', name=lab_, r=_clean(rr), base=_clean(base.copy()), theta=[j * 22.5 for j in range(16)],
                               customdata=comp, width=10, offset=-10.5 if i == 0 else 0.5, legendgroup=lab_, showlegend=(i == 0),
                               marker=dict(color=b_[1], line=dict(color='#fff' if i == 0 else '#6B6A66', width=.5 if i == 0 else .9)),
                               hovertemplate=what + ' from %{customdata}: %{r:.1f}% of the time<extra>' + lab_ + '</extra>'))
                base = base + rr
            rtop = max(locals().get('rtop', 0), float(base.max()))
        if tr:
            figs['rose'] = dict(data=tr, layout=dict(
                polar=dict(domain=dict(x=[0, 0.62]), bgcolor='rgba(0,0,0,0)', bargap=0, barmode='overlay',
                           angularaxis=dict(direction='clockwise', rotation=90, linecolor='#E3E2DC', gridcolor='#E3E2DC', thetaunit='degrees',
                                            tickmode='array', tickvals=[j * 22.5 for j in range(16)], ticktext=comp),
                           radialaxis=dict(ticksuffix='%', angle=90, linecolor='#E3E2DC', gridcolor='#E3E2DC', range=[0, rtop * 1.08])),
                legend=dict(title=dict(text='Strength'), x=0.7, y=0.5, yanchor='middle'), height=460, margin=dict(l=30, r=20, t=30, b=30)))
    elif 'wind_dir' in df and 'wind_ms' in df:
        d = df[['wind_dir', 'wind_ms']].dropna()
        d = d[d['wind_ms'] > 0.3]
        if len(d) > 100:
            comp = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']
            sector = ((d['wind_dir'] % 360 + 11.25) // 22.5 % 16).astype(int).map(lambda i: comp[i])
            mph = d['wind_ms'] * 2.23694
            bins, labs = [0, 5, 10, 15, 20, 1e9], ['under {speed:2.2352:9}', '{speed:2.2352:9} to {speed:4.4704:9}', '{speed:4.4704:9} to {speed:6.7056:9}', '{speed:6.7056:9} to {speed:8.9408:9}', '{speed:8.9408:9}+']
            cut_ = pd.cut(mph, bins=bins, labels=labs, right=False)
            tab = (pd.crosstab(sector, cut_, normalize=True) * 100).reindex(comp).fillna(0)
            tr = [dict(type='barpolar', name=c, r=_clean(tab[c].values) if c in tab else [0] * 16, theta=comp,
                       marker=dict(color=SEQ[min(i + 2, len(SEQ) - 1)]), hovertemplate='from %{theta}: %{r:.1f}% of the time<extra>' + c + '</extra>')
                  for i, c in enumerate(labs)]
            figs['rose'] = dict(data=tr, layout=dict(
                polar=dict(domain=dict(x=[0, 0.62]), angularaxis=dict(direction='clockwise', rotation=90), radialaxis=dict(ticksuffix='%', angle=90)),
                legend=dict(title=dict(text='Wind speed'), x=0.72, y=0.5, yanchor='middle'), height=400, margin=dict(l=30, r=20, t=30, b=30)))
    return figs


def _wq_reasons(key, how, t0, value, dfl):
    """Fathom buoy: reuse the sonde explanations (tide, Saco River, rain, air, offshore sea)."""
    k = {'water_temp_c': 'temp', 'sal_psu': 'sal', 'do_pct': 'do', 'cdom_ppb': 'cdom'}.get(key)
    d = dfl.rename(columns={'water_temp_c': 'temp_c'})
    ph = why._sources().get('pwm_tide')
    tide = bc.naive(ph[['pred_m']])['pred_m'] if ph is not None and ph.index.tz is not None else (ph['pred_m'] if ph is not None else None)
    if k == 'cdom':
        day = pd.Timestamp(t0).normalize()
        out = [f'{pd.Timestamp(t0):%-I:%M %p}.']
        riv, mix = why._river(day), why._mix(d, pd.Timestamp(t0))
        if mix and mix[0] < mix[1] - 1:
            out.append(f'Salinity was {mix[0]:.0f} PSU, fresher than that week\'s usual {mix[1]:.0f}: river water, stained like weak tea by marshes and forests, had reached the buoy.')
            if riv:
                out.append(riv[1] + '.')
        else:
            out.append('The water was not fresher than usual' + (f' ({mix[0]:.0f} PSU)' if mix else '') + ', so this was probably not river water. Algae and stirred-up bottom can also add organic matter.')
            if riv and riv[0] > 1.2:
                out.append(riv[1] + ', though.')
        return out[:4]
    out = why.reasons(f'{k}_{how}', t0, value, d, tide, estuary=False)
    if k == 'do' and how == 'min':
        p = _os.path.join(_os.environ.get('SITE_OUT', ''), 'camp-ellis', 'data', 'sensors_hourly.csv')
        if _os.path.exists(p):
            x = pd.read_csv(p, parse_dates=['time_local']).set_index('time_local')
            c = [n for n in x if 'oxygen saturation' in n.lower()]
            if c:
                m = x[c[0]].resample('1D').min().dropna()
                day = pd.Timestamp(t0).normalize()
                w = m.loc[day - pd.Timedelta('2D'):day + pd.Timedelta('2D')]
                if len(w):
                    out.append(f'The oxygen sensor on the Camp Ellis buoy, about half a mile away, also hit its lowest of the record that week ({w.min():.0f}% full), so oxygen really was low then.' if w.min() <= m.nsmallest(5).max()
                               else f'The oxygen sensor on the Camp Ellis buoy, about half a mile away, only fell to {w.min():.0f}% full that week, so this reading may be off.')
    return out


def _pill_names(df):
    """One pill per kind of measurement: depths folded together, housekeeping channels left out."""
    import re as _re
    out, n = {}, {}
    for v in bc.VARS:
        if v['key'] not in df or v.get('agg') == 'dir':
            continue
        lab = v['label'].lower()
        if bc.CFG.get('positions') and len(bc.CFG['positions']) > 4:      # many spots: name the measurement once, not once per spot
            lab = _re.sub(r'(,| \().*$', '', lab)
        if _re.search(r'battery|volt|diag', lab):
            continue
        lab = _re.sub(r'\s+[\d.–-]+\s*(cm|in|m)\s*$', '', lab).strip()
        lab = {'soil temp': 'soil temperature', 'cdom (dissolved organic matter)': 'dissolved organic matter', 'dissolved oxygen': 'oxygen'}.get(lab, lab)
        if lab.startswith('vernal pool'):
            lab = 'vernal pool depth and temperature'
            n[lab] = 0
        n[lab] = n.get(lab, 0) + 1
        out.setdefault(lab, None)
    many = 'spots' if len(bc.CFG.get('positions') or []) > 4 else 'depths'
    return [f'{k} at {n[k]} {many}' if n[k] > 1 else k for k in out]


def build_html(S, path, plotly_src, downloads=None, notice='', archive_url=None, source_url=None):
    st = S['stats']
    lt = st['latest']
    df = S['df']
    if bc.CFG.get('wx_full'):
        S['wxD'] = wxfull.daily_table(S['df'])
    ENV = bool(bc.CFG.get('env_full'))
    ekind = 'pond' if 'do_mgl' in S['df'] else 'marsh'
    if ENV:
        S['envD'] = envfull.daily_table(S['df'])
    WQ = bool(bc.CFG.get('wq_full'))
    figs = build_figs(S)
    if ENV or WQ:
        figs.pop('days', None)
        if ekind == 'marsh':
            sn_ = envfull.spring_neap(S['df'])
            if sn_:
                figs['springneap'] = sn_
        else:
            sl_ = envfull.sal_level(S['df'])
            if sl_:
                figs['sallevel'] = sl_
            pr_, S['pond_rain'] = envfull.pond_rain(S['df'])
            if pr_:
                figs['pondrain'] = pr_
            pa_, S['pond_lag'] = envfull.pond_air(S['df'])
            if pa_:
                figs['pondair'] = pa_
    if S.get('wxD') is not None:     # the day-by-day calendar covers the daily lines and the wind arrows
        figs.pop('days', None); figs.pop('windcal', None)
        sh_fig, sh_stats = wxfull.soil_heat(df)
        if sh_fig:
            figs['soilheat'] = sh_fig
        pf_ = wxfull.pools_fig(df)
        if pf_:
            figs['pools'] = pf_
    import extras
    _slug = _os.path.basename(_os.path.normpath(_os.environ.get('BUOY_DIR', ''))) or 'ram-island'
    if _slug == 'ram-island':
        f_, S['breeze'] = extras.sea_breeze(df)
        if f_:
            figs['breeze'] = f_
    if _slug == 'biddeford-pool-marsh':
        f1_, f2_, S['fp'] = extras.tide_fingerprint(df)
        if f1_:
            figs['fp2'] = f2_
        f_, S['coast'] = extras.marsh_vs_coast(df)
        if f_:
            figs['coast'] = f_
    OOB = _slug == 'old-orchard-beach-marsh'
    if OOB:
        figs.pop('days', None)
        f_, S['oobhw'] = extras.oob_highwater(df)
        if f_:
            figs['oobhw'] = f_
        f_, S['oobgate'] = extras.oob_gate(df)
        if f_:
            figs['oobgate'] = f_
        f_ = extras.oob_rise_table(df)
        if f_:
            figs['oobrise'] = f_
    if _slug == 'une-363-woods':
        f_, S['woodsisl'] = extras.woods_vs_island(df)
        if f_:
            figs['woodsisl'] = f_
    now = pd.Timestamp.now(tz=bc.LOCAL_TZ)
    age_h = (now - st['last']) / pd.Timedelta(hours=1)

    def tile(v):
        k = v['key']
        if k not in lt:
            return ''
        val = lt[k][0]
        sub = ''
        if v.get('agg') == 'sum':
            today, last24 = st['today'].get(k, {}).get('total'), st['last24'].get(k, {}).get('total')
            value = cv(today if today is not None and np.isfinite(today) else 0.0, v, 2)
            sub = f'today so far · last 24 h: {cv(last24, v, 2)}'
            label = v['label'] + ' today'
        elif k == 'wind_ms':
            g = lt.get('gust_ms', (np.nan,))[0]
            dr = lt.get('wind_dir', (np.nan,))[0]
            value = cv(val, v, 0 if v.get('conv') == 'speed' else 1)
            sub = (f'gusting {cv(g, bc.VBY.get("gust_ms", v), 0)}' if np.isfinite(g) else '') + (
                f' · from the {mapjs_compass(dr)}' if np.isfinite(dr) else '')
            label = v['label']
        else:
            value = cv(val, v)
            t = st['today'].get(k, {})
            if t and np.isfinite(t.get('min', np.nan)) and v.get('today_range', True):
                sub = f'today {cv(t["min"], v)} – {cv(t["max"], v)}'
            if v.get('note'):
                sub = (sub + ' · ' if sub else '') + esc(v['note'])
            label = v['label']
        ek = explain.FOR_KEY.get(k)
        info = f' <a class="ti" href="#ex-{ek}" title="What is this?">ⓘ</a>' if ek else ''
        return (f'<div class="tile"><div class="t-emoji">{v.get("emoji", "📍")}</div><div class="t-label">{theme.unitize(label)}{info}</div>'
                f'<div class="t-value">{value}</div><div class="t-sub">{sub}</div></div>')

    now_tiles = ''.join(tile(v) for v in bc.VARS if v.get('tile'))
    cards = ''.join(f'<div class="card insight"><div class="i-emoji">{em}</div><div><h4>{theme.unitize(h)}</h4><p>{theme.unitize(t)}</p></div></div>'
                    for em, h, t in bc.insights(S))

    # month by month
    mo = S['monthly']
    mvars = [v for v in bc.VARS if v.get('month', True) and v.get('agg') != 'dir' and v['key'] in df and not v['key'].startswith('soil_')]
    cols = []
    for v in mvars:
        if v.get('agg') == 'sum':
            cols.append((f'{v["key"]}_total', f'{v["label"]} total', v))
        else:
            cols.append((f'{v["key"]}_mean', f'{v["label"]} avg', v))
            if v.get('month_range', True):
                cols += [(f'{v["key"]}_min', 'low', v), (f'{v["key"]}_max', 'high', v)]
    cols = [c for c in cols if c[0] in mo]
    mhead = '<th>Month</th><th>Days</th>' + ''.join(f'<th>{esc(l)}</th>' for _, l, _ in cols)
    mrows = ''.join('<tr><td><b>' + esc(r['label']) + f'</b></td><td>{int(r["days_with_data"])}/{int(r["days_in_month"])}</td>'
                    + ''.join(f'<td>{cv(r.get(c, np.nan), v)}</td>' for c, _, v in cols) + '</tr>'
                    for r in mo.to_dict('records')[::-1])

    stale = ''
    if bc.CFG.get('status_note') and age_h > 3:
        stale = f'<div class="banner">{esc(bc.CFG["status_note"])} Last reading: <b>{st["last"]:%b %d, %Y}</b>.</div>'
    elif age_h > 3:
        stale = (f'<div class="banner">📡 This station hasn\'t reported since <b>{st["last"]:%b %d, %Y %I:%M %p}</b> '
                 f'({age_h / 24:.1f} days). It may be down for maintenance — this page catches up automatically once readings resume.</div>')
    if notice:
        stale += ('<div class="banner">⚠️ Part of the latest hourly update didn\'t come through, so the newest readings may be '
                  'missing for a little while. It usually sorts itself out on the next update.</div>')
    dl = ''
    if downloads:
        dl = '<div class="chips" style="margin-top:12px">' + ''.join(
            f'<a class="chip dl" href="{esc(h)}" download>{esc(lbl)}</a>' for lbl, h in downloads) + '</div>'
    rows = [('📍 Position', f'{bc.CFG["mooring_lat"]:.5f}° N, {abs(bc.CFG["mooring_lon"]):.5f}° W'),
            ('🕒 Reports', 'every 5 minutes')]
    where = ''.join(f'<div class="kv"><span>{k}</span><b>{v}</b></div>' for k, v in rows) + theme.measure_pills(_pill_names(df))
    me = dict(lat=bc.CFG['mooring_lat'], lon=bc.CFG['mooring_lon'], kind=bc.CFG.get('kind', 'wx'), label=bc.SITE_SHORT,
              sub=bc.CFG.get('station_desc', 'UNE monitoring station'))
    _pp = theme.POSITION_PHOTOS.get(_slug, [])
    pieces = [dict(p, color=(extras.SPOT_COL[i] if len(bc.CFG['positions']) == len(extras.SPOT_COL) else ''), photo=(f'../img/instr/{_pp[i]}.jpg' if i < len(_pp) and _pp[i] else '')) for i, p in enumerate(bc.CFG.get('positions') or [])]
    mapdata = mapjs.mapdata(me, bc.SISTER_SITES, zoom=11, pieces=pieces)
    here = {}
    for v in bc.VARS:
        k, ek = v['key'], explain.FOR_KEY.get(v['key'])
        if ek and k in st and 'median' in st[k] and ek not in here and ek != 'solar':
            v_ = bc.VBY[k]; d_ = 0 if v_.get('conv') in ('temp', 'speed') else None
            here[ek] = wxfull.Safe(f'typically {cv(st[k]["median"], v_, d_)}; {cv(st[k]["min"], v_, d_)} to {cv(st[k]["max"], v_, d_)} so far.')
    if 'solar_wm2' in st:
        here['solar'] = wxfull.Safe(f'brightest so far {cv(st["solar_wm2"]["max"], bc.VBY["solar_wm2"], 0)}.')
    if 'rain_mm' in st:
        here['rain'] = wxfull.Safe(f'{cv(st["rain_mm"]["total"], bc.VBY["rain_mm"], 1)} since {st["first"]:%b %Y}.')
    exp_keys = [explain.FOR_KEY[v['key']] for v in bc.VARS if v['key'] in df and v['key'] in explain.FOR_KEY]
    explain_html = explain.SECTION.format(cards=explain.cards(exp_keys, here))
    emoji = bc.CFG.get('emoji', '🌦️')

    # ---------------- Coastal modern page body ----------------
    has = lambda k: k in figs  # noqa: E731
    slug = _os.path.basename(_os.path.normpath(_os.environ.get('BUOY_DIR', ''))) or 'ram-island'
    tkind = theme.KIND_OF.get(slug, 'wx')
    n_tiles = sum(1 for v in bc.VARS if v.get('tile') and v['key'] in lt)
    pills = theme.live_pill(st['last'], age_h > 3)
    if source_url:
        pills += f'<a class="pill" href="{esc(source_url)}">Live source: {esc(bc.CFG.get("source_label") or "LI-COR station dashboard")} ↗</a>'
    hero_extra = (f'<p class="latest">Latest reading: <b>{st["last"]:%A, %b %d %Y at %I:%M %p}</b>.</p>'
                  f'<div style="margin-top:14px">{theme.units_ctl("u-si", "u-us")}</div>{stale}')
    sub_lab = {'wx': 'Weather station', 'marsh': 'Salt marsh station', 'pond': 'Pond station', 'wq': 'Water sensors + fish-tag receiver'}[tkind]
    intro = esc(bc.CFG.get('intro') or bc.CFG.get('station_desc') or '')
    if intro and not intro.endswith('.'):
        intro += '.'
    intro += ' ' + esc(f'Live conditions {bc.SITE_PHRASE}, every 5 minutes.')
    HERO = theme.hero(slug, tkind, bc.SITE_SHORT, sub_lab, intro, pills, now_tiles, n_tiles, hero_extra)
    where_map = ('<div class="maptools"><button class="seg" data-map="street" aria-pressed="true">Map</button>'
                 '<button class="seg" data-map="satellite" aria-pressed="false">Satellite</button>'
                 '<button class="seg" data-map="chart" aria-pressed="false">Nautical chart</button></div>'
                 f'<div id="map" style="height:380px;border-radius:12px;overflow:hidden"></div>{mapjs.LEGEND}<div style="margin-top:10px">{where}</div>')
    if S.get('wxD') is not None:     # the extremes live in big events; the overview describes an ordinary day
        ov = theme.panel('A typical day lately', 'The last 30 days.', theme.insight_list(theme.unitize(theme.H(wxfull.typical(S['df'], S['wxD']))), 6))
    elif ENV:
        ov = theme.panel('A typical day lately', 'The last 30 days.', theme.insight_list(theme.H(envfull.typical(S['df'], S['envD'], ekind)), 6))
    elif WQ:
        import wqfull
        e_, s_ = S['df'].index.max(), S['df'].index.max() - pd.Timedelta(days=30)
        ov = theme.panel('A typical day lately' if not bc.CFG.get('offline') else 'A typical day, last month on the water',
                         f'{s_:%b %-d} – {e_:%b %-d, %Y}.' if bc.CFG.get('offline') else 'The last 30 days.', theme.insight_list(theme.H(wqfull.typical(S['df'])), 6))
    elif OOB:
        days_ = (S['df'].index.max() - S['df'].index.min()).days
        ov = theme.panel('A typical day lately', 'The last 30 days.' if days_ >= 29 else f'{st["first"]:%B %-d}, when it started, to today.',
                         theme.insight_list(theme.unitize(theme.H(extras.oob_typical(S['df'], S.get('oobgate') or {}))), 6))
    else:
        ov = theme.panel('What the data says', '', theme.insight_list(cards, 5))
    ov = (ov
          + theme.panel('Where is the station?', '', where_map))
    # tabs sorted by the question a visitor asks
    if 'timeline' in figs:
        theme.recent_range(figs['timeline'])
    tabs = [('overview', 'overview', f'<div class="panels">{ov}</div>'),
            ('recent', 'recent', '<div class="panels">' + theme.panel('Every reading',
                ('The last 30 days.' if (S['df'].index.max() - S['df'].index.min()).days >= 29 else f'{st["first"]:%B %-d}, when it started, to today.')
                + (' The spots run up the marsh from the tide gate, and each color is the same spot in every chart.' if OOB else '')
                + (' Rain bars are hourly totals.' if 'rain_mm' in df and df['rain_mm'].notna().any() else ''), (extras.oob_spot_legend(S['df']) if OOB else '') + '<div id="timeline" class="chart"></div>', wide=True) + '</div>')]
    pat = ''
    if has('windcal'):
        pat += theme.panel('Wind, day by day', 'One arrow per day, newest month at the top. Each arrow points the way the wind blew, and the bigger the arrow, the windier the day: '
                           f'calm days shrink to a dot, and the biggest arrows are days averaging <span class="cv" data-v="{figs["windcal"]["layout"]["meta"]["cap"]}" data-c="speed" data-d="0" data-u="m/s"></span> or more.',
                           '<div id="windcal" class="chart"></div><button type="button" class="seg" id="wc-all" hidden style="margin-top:8px"></button>', wide=True)
    if has('rose'):
        pat += theme.panel('Where the wind comes from', ('How often the steady wind (left wedge) and the gusts (right wedge) come from each direction. Wind under ' + wxfull._cv(0.447, 'speed', 9, 'm/s') + ' has no clear direction and is left out. '
                           if S.get('wxD') is not None else 'Each wedge shows how often the wind blows from that direction; colors show how strong. ')
                           + 
                           'Distance from the center = % of the time.', '<div id="rose" class="chart"></div>', wide=True)
    if has('pools'):
        pat += theme.panel('The vernal pools', 'Daily water depth in vernal pools 23 and 24, with daily rain hanging from the top. Vernal pools fill with rain and snowmelt '
                           'and usually dry out in summer, which keeps fish out and makes them nurseries for frogs and salamanders.', '<div id="pools" class="chart"></div>', wide=True)
    if has('soilheat'):
        pat += theme.panel('How heat moves through the soil', 'An average summer day, twice over. Each row runs from its own coolest (blue) to warmest (red) hour, '
                           'so the daily warm-up shows as a band that tilts later with depth; the line marks when it arrives.',
                           sh_stats + '<div id="soilheat" class="chart" style="min-height:0"></div>', wide=True)
    if has('springneap'):
        pat += theme.panel('Spring and neap tides', "Each day's highest water on the marsh. The biggest floods come every two weeks, a day or two after the new and full moons "
                           '(spring tides); in between, the tide barely reaches the marsh (neap tides).', '<div id="springneap" class="chart"></div>', wide=True)
    if has('pondair'):
        pat += theme.panel('The pond follows the air, a few days behind', 'Daily pond temperature against the air at the UNE Ram Island weather station. '
                           f"The pond smooths out cold snaps and warm spells and lags the air by about {S['pond_lag']} days. "
                           'In winter it stays near ' + theme.unitize('40 °F') + ' while the air drops well below freezing, likely under ice.', '<div id="pondair" class="chart"></div>', wide=True)
    if has('pondrain'):
        b_ = S['pond_rain']
        pat += theme.panel('How much the pond rises for its rain, by season', 'All the rainstorms in each season added up: how many times the rain the pond rose. '
                           'In summer dry ground and plants soak up much of the rain; in fall and winter more runs off the land into the pond. '
                           f'The biggest jump was {b_["big_day"]:%b %-d}: ' + theme.unitize(f'{b_["big_rise"] * 3.28084 * 12:.0f} in after {b_["big_rain"] / 25.4:.1f} in of rain.'),
                           '<div id="pondrain" class="chart"></div>', wide=True)
    if has('sallevel'):
        pat += theme.panel('Salinity and water level, by season', 'Each dot is a day. Over the year the pond got higher and fresher; within a season the link is weaker, '
                           'and in summer higher water was slightly saltier.', '<div id="sallevel" class="chart"></div>', wide=True)
    if has('woodsisl'):
        wi_ = S.get('woodsisl') or {}
        sm_ = wi_.get('Summer')
        pat += theme.panel('The woods against the island, hour by hour', 'How much warmer (above the line) or colder (below) the air in the woods is than on Ram Island at each hour of the day, by season. '
                           'The sea keeps the island steady; inland, the woods heat up by day and lose heat fast on clear nights.'
                           + (f" On summer afternoons the woods run about {theme.uv(sm_[0], 'dtemp', 1, 0, '%.0f °F' % (sm_[0] * 1.8))} warmer; before dawn about {theme.uv(abs(sm_[1]), 'dtemp', 1, 0, '%.0f °F' % (abs(sm_[1]) * 1.8))} colder." if sm_ and sm_[1] < 0 else ''),
                           '<div id="woodsisl" class="chart"></div>', wide=True)
    if has('oobgate'):
        g_ = S.get('oobgate') or {}
        pat += theme.panel('How much the tide gate holds back', 'Each dot is one high tide: the ocean side of the New Salt Road gate across, the marsh side up. Dots on the dashed line would mean the gate holds nothing back; '
                           'the farther below the line, the more it cut that tide.'
                           + (f" Ordinary tides lose about {theme.uv(g_['ordinary'], 'len', 1, 1, '%.1f ft' % (g_['ordinary'] * 3.28084))} at the gate; the biggest so far ({g_['when']}) lost {theme.uv(g_['big'], 'len', 1, 1, '%.1f ft' % (g_['big'] * 3.28084))}." if g_ else ''),
                           '<div id="oobgate" class="chart"></div>', wide=True)
    if has('oobrise'):
        pat += theme.panel('How far up the marsh each tide reaches', 'How much each high tide raised the water at each spot, from the gate down to Casco Avenue. Darker squares are a bigger rise. '
                           'Every tide shrinks at the gate and fades as it works up the marsh; Casco Avenue sits in standing water and only stirs on the biggest tides.',
                           '<div id="oobrise" class="chart"></div>', wide=True)
    if has('breeze'):
        b_ = S.get('breeze') or {}
        pat += theme.panel('The afternoon sea breeze', 'Average wind at each hour of the day, summer against winter. On summer afternoons the land heats up faster than the sea, '
                           'the warm air rises, and cooler sea air flows in to replace it' + (f": the wind peaks around {b_['peak'] % 12 or 12} {'pm' if b_['peak'] >= 12 else 'am'}, about {b_['ratio']:.0f}× the early-morning calm." if b_ else '.')
                           + ' In winter the wind comes from big weather systems instead, so it barely changes through the day.', '<div id="breeze" class="chart"></div>', wide=True)
    if has('coast'):
        c_ = S.get('coast') or {}
        lag = c_.get('lag', 0)
        when = 'at about the same time as' if abs(lag) < 10 else (f'about {abs(lag)} minutes before' if lag < 0 else f'about {lag} minutes after')
        pat += theme.panel('The tide in the marsh and on the coast', 'The last 4 days of water level in the marsh against NOAA\'s tide gauge in Portland, each shown as the distance from its own average. '
                           f'High tide reaches the marsh {when} Portland. At low tide the marsh line flattens out: the channel drains below the sensor, so the marsh never sees the bottom of the tide.'
                           + (f" Every tide is also a mix of regular “beats” set by the Moon and Sun (bars below); together they explain {(S.get('fp') or {}).get('r2', 0) * 100:.0f}% of the marsh’s ups and downs. "
                              'The shallow-water beats (M4, M6) show the narrow channel squeezing the tide, so it rises faster than it falls.' if has('fp2') else ''),
                           '<div id="coast" class="chart"></div>' + ('<div id="fp2" class="chart" style="min-height:0"></div>' if has('fp2') else ''), wide=True)
    pat += '<!--xp:patterns-->'          # charts that need more than one station's data are added here by web/newplots.py
    if pat:
        tabs.append(('patterns', 'patterns', f'<div class="panels">{pat}</div>'))
    # big events: the days that stood out
    groups, backs = [], {}
    dfl = bc.naive(df).sort_index()
    for key, label, how in ([('air_temp_c', 'Hottest day', 'max'), ('air_temp_c', 'Coldest day', 'min'), ('rain_mm', 'Wettest day', 'sum'),
                            ('gust_ms', 'Strongest gust', 'max'), ('water_level_m', 'Highest water', 'max'), ('water_temp_c', 'Warmest water', 'max'),
                            ('do_mgl', 'Lowest oxygen', 'min')] + ([('sal_psu', 'Freshest water', 'min'), ('sal_psu', 'Saltiest water', 'max'),
                                                                   ('water_level_m', 'Lowest water', 'min')] if ENV and ekind == 'pond' else [])
                           + ([('water_temp_c', 'Coldest water', 'min'), ('sal_psu', 'Saltiest water', 'max'), ('sal_psu', 'Freshest water', 'min'),
                               ('do_pct', 'Lowest oxygen', 'min'), ('cdom_ppb', 'Most organic matter', 'max')] if WQ else [])):
        v = bc.VBY.get(key)
        if v is None or key not in df or not df[key].notna().any():
            continue
        ser = dfl[key].dropna()
        for q in bc.CFG.get('doubtful', []):              # readings that cannot be trusted for a record (the note says why)
            if key in q['vars']:
                ser = ser[ser.index < pd.Timestamp(q['from']).tz_localize(None)] if q.get('from') else ser.iloc[:0]
        if not len(ser):
            continue
        d = getattr(ser.resample('1D'), how)().dropna()   # Maine calendar days
        top = d.nsmallest(3) if how == 'min' else d.nlargest(3)
        groups.append((label, [(f'{t:%b %-d, %Y}', cv(x, v, 2) if how == 'sum' else cv(x, v)) for t, x in top.items()]))
        if len(top):   # the record card flips over to show what was going on that day
            day0 = top.index[0]
            dayser = ser.loc[day0:day0 + pd.Timedelta('23h59min')]
            t0 = dayser.idxmin() if how == 'min' else dayser.idxmax()
            try:
                lines = (_wq_reasons(key, how, t0, float(top.iloc[0]), dfl) if WQ else
                         wxfull.forest_reasons(f'{key}_{how}', t0, dfl, S['wxD']) if S.get('wxD') is not None
                         else envfull.reasons(f'{key}_{how}', t0, dfl, S['envD']) if ENV
                         else [])
            except Exception as e:   # context is a nice-to-have: never break the page over it
                print(f'::warning::why {label}: {e}')
                lines = []
            if lines:
                backs[label] = (f'Why {day0:%b %-d}?', lines, ('What was going on, from this station\'s own sensors, the Camp Ellis buoy, and NOAA Portland weather.' if wxfull.self_sky() else 'What was going on, from this station\'s own sensors, the Camp Ellis buoy’s barometer, and the weather at '
                                + bc.CFG['open_sky'].get('name', 'a nearby station') + '.') if S.get('wxD') is not None else envfull.SOURCES if ENV else why.SOURCES)
                if WQ:
                    backs[label] = (backs[label][0], backs[label][1], why.SOURCES)
    if ENV and ekind == 'marsh' and 'tide_range' in S['envD']:
        tr_ = S['envD']['tide_range'].dropna().nlargest(3)
        if len(tr_):
            groups.append(('Biggest tide range', [(f'{t:%b %-d, %Y}', cv(x, bc.VBY['water_level_m'])) for t, x in tr_.items()]))
            try:
                lines = envfull.reasons('tide_range_max', tr_.index[0], dfl, S['envD'])
                if lines:
                    backs['Biggest tide range'] = (f'Why {tr_.index[0]:%b %-d}?', lines, envfull.SOURCES)
            except Exception as e:
                print(f'::warning::why tide range: {e}')
    if OOB:
        groups, backs = extras.oob_records(dfl, groups, backs)
    big = theme.record_cards('Days that stood out', 'The most extreme day for each measurement since the station started, with the next two underneath (daily highs, lows, and totals).'
                             + (' Tap a card to see why.' if backs else ''), groups, backs)
    if OOB and 'oobhw' in figs:
        cut_ = (S.get('oobhw') or {}).get('cut')
        big = theme.panel('Highest water so far, all the way up the marsh', 'Each dot is a spot\'s highest water since the station started, in order up the marsh from the tide gate, with a typical day\'s high tide dashed underneath. '
                          + (f'The gate took {theme.uv(cut_, "len", 2, 1, "%.1f ft" % (cut_ * 3.28084))} off the biggest tide; ' if cut_ else '')
                          + 'past the gate the high water is nearly level all the way up the marsh.', '<div id="oobhw" class="chart"></div>', wide=True) + big
    if big and bc.CFG.get('doubtful'):
        big += theme.panel('Left out of the record days', '', ''.join(f'<p>{esc(q["note"])}</p>' for q in bc.CFG['doubtful']), wide=True)
    if big:
        tabs.append(('big-events', 'big events', f'<div class="panels">{big}</div>'))
    full = ''
    if has('days'):
        full += theme.panel('Day by day', "Every day since the station started: each day's range (shaded) and average (line)"
                            + ("; bars are daily totals." if any(v.get('agg') == 'sum' and v.get('daily') for v in bc.VARS if v['key'] in df and df[v['key']].notna().any()) else "."),
                            '<div id="days" class="chart"></div>', wide=True)
    if S.get('wxD') is not None:
        full += theme.panel('Day by day', '',
                            wxfull.every_day(S['wxD'], month_ramp(bc.VBY['air_temp_c']), theme.ramp_at), wide=True)
    if has('soilt'):
        full += theme.panel('Air and soil temperature by depth', 'Daily average temperature by depth. ' + ('Top strips: sunshine at ' + bc.CFG['open_sky'].get('name', 'a nearby station') + ' (dark = overcast) and air temperature.'
                             if has('soilt') and any(t.get('meta') == 'soilsun' for t in figs['soilt']['data']) else 'Top strip: air temperature.'), '<div id="soilt" class="chart" style="min-height:0"></div>', wide=True)
    if has('soilm'):
        full += theme.panel('Rain and soil moisture by depth', 'Share of the soil that is water, by depth, with daily rain on top.', '<div id="soilm" class="chart" style="min-height:0"></div>', wide=True)
    mmeas = []
    for v in mvars:
        k = v['key']; tot = v.get('agg') == 'sum'
        if (f'{k}_total' if tot else f'{k}_mean') not in mo:
            continue
        rows = []
        for r in mo.to_dict('records')[::-1]:
            if tot:
                x = r.get(f'{k}_total')
                if x is None or pd.isna(x):
                    continue
                rows.append(dict(month=r['label'], days=f'{int(r["days_with_data"])} of {int(r["days_in_month"])} days', lo=0, mean=None, hi=float(x),
                                 text_html=f'<b>{cv(x, v, 2)}</b> total', avg_html=cv(x, v, 2)))
            else:
                m_, lo_, hi_ = r.get(f'{k}_mean'), r.get(f'{k}_min'), r.get(f'{k}_max')
                if m_ is None or pd.isna(m_):
                    continue
                rng = (f' <small>({cv(lo_, v)} to {cv(hi_, v)})</small>'
                       if v.get('month_range', True) and lo_ is not None and hi_ is not None and not (pd.isna(lo_) or pd.isna(hi_)) else '')
                lo_ = None if (lo_ is None or pd.isna(lo_) or not v.get('month_range', True)) else float(lo_)
                hi_ = None if (hi_ is None or pd.isna(hi_) or not v.get('month_range', True)) else float(hi_)
                rows.append(dict(month=r['label'], days=f'{int(r["days_with_data"])} of {int(r["days_in_month"])} days',
                                 lo=lo_, mean=float(m_), hi=hi_, text_html=f'<b>{cv(m_, v)}</b> avg{rng}', avg_html=cv(m_, v),
                                 lo_html='' if lo_ is None else cv(lo_, v), hi_html='' if hi_ is None else cv(hi_, v)))
        mmeas.append(dict(name=v['label'], rows=rows, total=tot, ramp=month_ramp(v), fmt=(lambda x, v=v: cv(x, v, 2 if tot else None)),
                          note=''))
    if S.get('wxD') is not None:
        full += theme.panel('Month by month', '',
                            wxfull.month_by_month(S['wxD'], month_ramp(bc.VBY['air_temp_c']), month_ramp(bc.VBY['rain_mm']), theme.ramp_at), wide=True)
    elif WQ:
        import wqfull
        full += theme.panel('Day by day', '', wqfull.every_day(S['df']), wide=True)
        full += theme.panel('Month by month', '', theme.month_picker('mo', mmeas), wide=True)
    elif ENV:
        full += theme.panel('Day by day', '', envfull.every_day(S['envD'], ekind), wide=True)
        full += theme.panel('Month by month', '', envfull.month_by_month(S['envD']), wide=True)
    elif OOB:
        full += theme.panel('Day by day', '', extras.oob_every_day(df), wide=True)
        full += theme.panel('Month by month', '', extras.oob_month_by_month(df), wide=True)
    else:
        full += theme.panel('Month by month', '', theme.month_picker('mo', mmeas), wide=True)
    tabs.append(('full-record', 'full record', f'<div class="panels">{full}<!--xp:full--></div>'))
    dl_links = ''.join(f'<a href="{esc(h)}" download>{esc(lbl)} ↓</a>' for lbl, h in (downloads or []))
    DATA = (f'<section class="databand pad" id="data"><div class="inner"><div class="bandhead"><h2>The data</h2>'
            f'<span class="sub">Every reading since {st["first"]:%B %-d, %Y}</span><span class="r">{theme.dl_menu(dl_links)}</span></div>'
            + theme.tabs('data', tabs) + '</div></section>')
    HOW = {'wx': '<p>A weather station on a mast: a wind vane and cup anemometer on top, a rain gauge, a shielded sensor for air temperature and humidity, '
                 'and a light sensor for sunlight. A solar-powered logger records every 5 minutes and sends the readings over the cell network.</p>',
           'marsh': '<p>A post driven into the marsh holds a pipe with a pressure sensor inside. The weight of the water above it tells us how deep the water is, '
                    'so we can watch the tide flood and drain the marsh. Other sensors record the water and air temperature, humidity, and air pressure. A solar-powered logger records every 5 minutes and sends the readings over the cell network.</p>',
           'pond': '<p>Sensors in a pipe at the edge of Great Pond measure the water level, temperature, saltiness, and how much oxygen the water holds. A solar-powered logger records '
                   'every 5 minutes and sends the readings over the cell network.</p>',
           'wq': '<p>The Fathom buoy carries water sensors and an acoustic receiver that logs tagged fish swimming past.</p>'}[tkind]
    if slug == 'old-orchard-beach-marsh':
        HOW = ('<p>Five pressure sensors sit in the marsh channel, from both sides of the New Salt Road tide gate up to Casco Avenue. The weight of the water above '
               'each one tells us how deep the water is, and adding the sensor\'s surveyed height gives the height of the water surface, so all five can be compared. '
               'Two conductivity sensors measure how salty the water is at the tide gate and up the marsh at Tunis Avenue, and a rain gauge sits at the gate. '
               'A cellular logger at the tide gate collects everything every 5 minutes.</p>'
               '<p>The gate\'s flaps open to let the marsh drain and close when the tide outside rises above the water behind them, so comparing the two sides '
               'of the gate with the spots up the marsh shows how much tide gets through and how fast the marsh drains.</p>')
    howto = ('<li>This page updates itself <b>every hour</b> from the UNE monitoring data service. All times are Eastern (EST/EDT).</li><li>The full record from this and every other station is in <a href="https://une.box.com/s/6gm2pq078kwrdsxzy94zenltzu4gppmy">our Box folder</a>, and archived with a DOI on <a href="https://doi.org/10.5281/zenodo.25543061">Zenodo</a> for citing.</li>'
             '<li>Use the download links above for CSV files and a spreadsheet. Google Sheets: <code>=IMPORTDATA("' + bc.SITE_URL + 'data/daily.csv")</code></li>'
             + (f'<li>The complete raw archive (one file per day) is on <a href="{esc(archive_url)}">UNE Box</a>.</li>' if archive_url else '')
             + ''.join(f'<li>{esc(n)}</li>' for n in bc.CFG.get('notes', [])))
    data_html = (f'<ul>{howto}</ul>' + theme.CREDITS
                 + f'<p class="gen">Page built {now:%b %d, %Y %I:%M %p %Z} from <a href="{bc.REPO_URL}">{bc.GITHUB_USER}/{bc.GITHUB_REPO}</a>.</p>')
    ABOUT = theme.about(tkind, HOW, theme.glossary(exp_keys, here), data_html, title='About this station', slug=slug)
    BODY = theme.strip_emoji(theme.header('../') + f'<main id="main" style="{theme.kind_style(tkind)}">' + HERO + DATA + ABOUT + theme.nearby(slug, '../') + '</main>' + theme.footer())
    page = TEMPLATE.replace('%%BODY%%', BODY)

    for k, val in {
        '%%PLOTLY_TAG%%': f'<script src="{plotly_src}"></script>', '%%FIGS%%': json.dumps(figs, default=str, ensure_ascii=False),
        '%%MAPHEAD%%': mapjs.HEAD, '%%CHARTFIT%%': chartfit.JS, '%%MAPCSS%%': mapjs.CSS, '%%MAPJS%%': mapjs.JS.replace('%%MAPDATA%%', mapdata), '%%LEGEND%%': mapjs.LEGEND,
        '%%EXCSS%%': explain.CSS, '%%EXPLAIN%%': explain_html, '%%WHERE%%': where, '%%SISTERS%%': mapjs.nav_buttons(bc.SISTER_SITES),
        '%%DOWNLOADS%%': dl, '%%NOW_TILES%%': now_tiles, '%%CARDS%%': cards, '%%MHEAD%%': mhead, '%%MROWS%%': mrows, '%%STALE%%': stale,
        '%%DAYS%%': ('<section><h2>📅 Day by day</h2><p class="lede">Each day\'s range (shaded) and average (line); bars are daily totals.</p>'
                     '<div class="card"><div id="days" class="chart"></div></div></section>') if has('days') else '',
        '%%WINDCAL%%': ('<section><h2>🌬️ Wind, day by day</h2><p class="lede">One arrow per day, newest month at the top. Each arrow points '
                        'the way the wind blew (like a weather map), and the bigger the arrow, the windier the day: calm days shrink to a dot, and '
                        f'the biggest arrows are days averaging <span class="cv" data-v="{figs["windcal"]["layout"]["meta"]["cap"] if has("windcal") else 0}" data-c="speed" data-d="0" data-u="m/s"></span> or more. '
                        'Hover or tap an arrow for the date, where the wind came from and its average speed.</p>'
                        '<div class="card"><div id="windcal" class="chart"></div>'
                        '<button type="button" class="seg" id="wc-all" hidden style="margin-top:8px"></button></div></section>') if has('windcal') else '',
        '%%ROSE%%': ('<section><h2>🧭 Where the wind comes from</h2><p class="lede">Each wedge shows how often the wind blows from that '
                     'direction; colors show how strong. Distance from the center = % of the time.</p>'
                     '<div class="card"><div id="rose" class="chart"></div></div></section>') if has('rose') else '',
        '%%HOWTO%%': (('<li>This page updates itself <b>every hour</b> from LI-COR Cloud, where the station sends its readings. All times are Eastern (EST/EDT).</li><li>The full record from this and every other station is in <a href="https://une.box.com/s/6gm2pq078kwrdsxzy94zenltzu4gppmy">our Box folder</a>, and archived with a DOI on <a href="https://doi.org/10.5281/zenodo.25543061">Zenodo</a> for citing.</li>'
                       if bc.CFG.get('licor') else
                       '<li>This page updates itself <b>every hour</b> from the UNE monitoring data service (the same data behind UNE\'s '
                       'ArcGIS dashboards). All times are Eastern (EST/EDT).</li><li>The full record from this and every other station is in <a href="https://une.box.com/s/6gm2pq078kwrdsxzy94zenltzu4gppmy">our Box folder</a>, and archived with a DOI on <a href="https://doi.org/10.5281/zenodo.25543061">Zenodo</a> for citing.</li>')
                      + '<li>Use the download buttons at the top for CSV files and a spreadsheet. '
                      'Google Sheets: <code>=IMPORTDATA("' + bc.SITE_URL + 'data/daily.csv")</code></li>'
                      + (f'<li>The complete raw archive (one file per day) is on <a href="{esc(archive_url)}">UNE Box</a>.</li>' if archive_url else '')
                      + ''.join(f'<li>{esc(n)}</li>' for n in bc.CFG.get('notes', []))),
        '%%FOOTSRC%%': f'from <a href="{bc.REPO_URL}">{bc.GITHUB_USER}/{bc.GITHUB_REPO}</a> on GitHub',
        '%%SHORT%%': esc(bc.SITE_SHORT), '%%TITLE%%': esc(bc.CFG.get('page_title', f'The {bc.SITE_SHORT} Station')),
        '%%SITE%%': esc(bc.SITE_PHRASE), '%%EMOJI%%': emoji, '%%KINDTXT%%': esc(bc.CFG.get('station_desc', '')),
        '%%LATEST%%': f'{st["last"]:%A, %b %d %Y at %I:%M %p}', '%%GENERATED%%': f'{now:%b %d, %Y %I:%M %p %Z}',
    }.items():
        page = page.replace(k, val)
    page = theme.fix_title(page)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(page)


def mapjs_compass(deg):
    comp = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']
    return comp[int((deg % 360 + 11.25) // 22.5) % 16]


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%%SHORT%% Station</title>
<script>/* one units choice for the whole site */
try{const u=localStorage.getItem('une-units'); if(u){ const m=u==='metric'; localStorage.setItem('buoy-unit', m?'m':'ft'); localStorage.setItem('wq-unit', m?'si':'us'); localStorage.setItem('net-unit', m?'si':'us'); }}catch(e){}
document.addEventListener('click',e=>{ const b=e.target.closest&&e.target.closest('#u-si,#u-m,#u-us,#u-ft'); if(b){ try{localStorage.setItem('une-units',(b.id==='u-si'||b.id==='u-m')?'metric':'imperial')}catch(_){} } },true);</script>

%%MAPHEAD%%
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>%%EMOJI%%</text></svg>">
<style>
:root{--bg:#f5f8fa;--card:#ffffff;--ink:#0b0b0b;--ink2:#52514e;--muted:#8a8984;--line:#e3e8ec;--accent:#163E70;
--hero1:#24425e;--hero2:#3c7a6a;--chip:#eef4fb;--chip2:#7DB7D2;--warn:#fff4e0;--warnline:#F79026;--grid:#e8ecef}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#111213;--card:#1a1a19;--ink:#ffffff;--ink2:#c3c2b7;
--muted:#8f8e86;--line:#2c2d2e;--accent:#86b6ef;--hero1:#162a3c;--hero2:#24564a;--chip:#23282e;--chip2:#163E70;--warn:#2d2616;--warnline:#c98500;--grid:#2a2b2c}}
:root[data-theme="dark"]{--bg:#111213;--card:#1a1a19;--ink:#ffffff;--ink2:#c3c2b7;--muted:#8f8e86;--line:#2c2d2e;--accent:#86b6ef;
--hero1:#162a3c;--hero2:#24564a;--chip:#23282e;--chip2:#163E70;--warn:#2d2616;--warnline:#c98500;--grid:#2a2b2c}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:0 16px 48px}
header.hero{background:linear-gradient(135deg,var(--hero1),var(--hero2));color:#fff;padding:36px 16px 70px;position:relative;overflow:hidden}
header.hero .wrap{padding-bottom:0}
header h1{margin:0;font-size:clamp(26px,4vw,40px);letter-spacing:-.5px}
header p{margin:6px 0 0;opacity:.88}
.waves{position:absolute;left:0;right:0;bottom:-2px;height:60px}
.toolbar{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.btn{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.35);color:#fff;border-radius:999px;padding:6px 14px;cursor:pointer;font:inherit;font-size:14px}
a.btn{text-decoration:none;display:inline-block}
.btn[aria-pressed="true"]{background:#fff;color:#24425e;font-weight:600}
.maptools{display:flex;gap:6px;flex-wrap:wrap;padding:10px 12px}
.seg{background:var(--chip);color:var(--ink);border:1px solid var(--line);border-radius:999px;padding:5px 12px;cursor:pointer;font:inherit;font-size:13px}
.seg[aria-pressed="true"]{background:var(--accent);color:#fff;border-color:var(--accent)}
.kv{display:flex;justify-content:space-between;gap:12px;padding:9px 0;border-bottom:1px solid var(--line);font-size:14px}
.kv span{color:var(--ink2);white-space:nowrap}.kv b{text-align:right}
.mapcard{display:flex;flex-direction:column}
section{margin-top:28px}
h2{font-size:22px;margin:0 0 4px}
.lede{color:var(--ink2);margin:0 0 14px}
.grid{display:grid;gap:12px}
.tiles{grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}
.tile,.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px}
.now{margin-top:-52px;position:relative}
.t-emoji{font-size:26px;line-height:1.1}
.t-label{color:var(--ink2);font-size:13px;margin-top:6px}
.t-value{font-size:28px;font-weight:700;letter-spacing:-.5px}
.t-sub{color:var(--muted);font-size:13px}
a.ti{text-decoration:none;font-size:12px;opacity:.75;margin-left:2px}a.ti:hover{opacity:1}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
a.chip.dl{background:rgba(255,255,255,.14);color:#fff;text-decoration:none;border:1px solid rgba(255,255,255,.35)}
.chip{background:var(--chip);border-radius:999px;padding:3px 10px;font-size:13px;color:var(--ink2)}
.insights{grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))}
.insight{display:flex;gap:12px}.i-emoji{font-size:28px}
.insight h4{margin:0 0 4px;font-size:15px}.insight p{margin:0;color:var(--ink2);font-size:14px}
.chart{width:100%;min-height:260px}
.two{grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr))}
.banner{background:#FDE9D2;border-left:4px solid #F79026;border-radius:10px;padding:10px 14px;margin-top:16px;color:var(--ink)}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th,td{text-align:left;padding:6px 7px;border-bottom:1px solid var(--line);white-space:nowrap}
th{color:var(--ink2);font-weight:600;font-size:13px;white-space:normal;vertical-align:bottom;line-height:1.25}
.tablewrap{overflow-x:auto}
details{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 16px;margin-top:12px}
summary{cursor:pointer;font-weight:600}
details li{color:var(--ink2);margin:6px 0;font-size:14px}
footer{color:var(--muted);font-size:13px;margin-top:36px}
a{color:var(--accent)}
code{background:var(--chip);padding:1px 5px;border-radius:5px;word-break:break-all}
%%MAPCSS%%
%%EXCSS%%
@media (max-width:560px){.t-value{font-size:24px}.kv{flex-direction:column;gap:2px}.kv b{text-align:left}}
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
  <h1>%%EMOJI%% %%TITLE%%</h1>
  <p>Live conditions %%SITE%% · %%KINDTXT%%</p>
  <div class="toolbar">%%SISTERS%%</div>
  <div class="toolbar">
    <div class="seggrp"><span class="seglbl">Units:</span><div class="segctl" role="group" aria-label="Units"><span class="knob"></span><button id="u-si" aria-pressed="false">Metric</button><button id="u-us" aria-pressed="true">Imperial</button></div></div>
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
    <p class="lede" style="margin-top:10px">🕒 Latest reading: <b>%%LATEST%%</b>. Tap ⓘ on any box to learn what it means.</p>
    %%STALE%%
  </section>

  <section><h2>📍 Where is the station?</h2><p class="lede">This station is highlighted in orange. Hover over any other icon for its name, or click it to visit UNE's nearby buoys and stations.</p>
    <div class="grid two"><div class="card mapcard" style="padding:0;overflow:hidden">
      <div class="maptools"><button class="seg" data-map="street" aria-pressed="true">🗺️ Map</button><button class="seg" data-map="satellite" aria-pressed="false">🛰️ Satellite</button><button class="seg" data-map="chart" aria-pressed="false">⚓ Nautical chart</button></div>
      <div id="map"></div>%%LEGEND%%</div>
    <div class="card">%%WHERE%%</div></div></section>

  <section><h2>💡 What the data says</h2><p class="lede">Written automatically from the numbers — it changes as new data arrives.</p>
    <div class="grid insights">%%CARDS%%</div></section>

  <section><h2>📈 Every reading</h2><p class="lede">All measurements on one shared timeline. Zoomed out, most lines are daily averages with a light band from that day's low to its high; gusts and sunlight show each day's peak, and rain shows daily totals. Zoom to five weeks or less (use the buttons, or drag across any panel) to see every reading. Click a name in a legend to hide or show it.</p>
    <div class="card"><div id="timeline" class="chart"></div></div></section>

  %%WINDCAL%%
  %%DAYS%%
  %%ROSE%%

  <section><h2>🗓️ Month by month</h2><p class="lede">Averages, lows, and highs for each month (newest first).</p>
    <div class="card tablewrap"><table><thead><tr>%%MHEAD%%</tr></thead><tbody>%%MROWS%%</tbody></table></div></section>

  %%EXPLAIN%%

  <section><details><summary>ℹ️ About this data</summary><ul>%%HOWTO%%</ul></details></section>
  <footer>Generated %%GENERATED%% %%FOOTSRC%%. Data: University of New England School of Marine and Environmental Programs.</footer>
</div>
%%PLOTLY_TAG%%
<script>
const FIGS = %%FIGS%%;
let unit = 'us';
try { unit = localStorage.getItem('wq-unit') || 'us'; } catch (e) {}
const ORIG = JSON.parse(JSON.stringify(FIGS));
const CONV = {kpa:v=>v*0.29530, temp:c=>c*9/5+32, dtemp:c=>c*9/5, speed:v=>v*2.23694, rain:v=>v/25.4, len:v=>v*3.28084, depth:v=>v/2.54, solar:v=>v*0.3170, energy:v=>v*317.1, diff:v=>v*5.580};
const UNITS = {us:{kpa:'inHg', temp:'°F', dtemp:'°F', speed:'mph', rain:'in', len:'ft', depth:'in', solar:'BTU/ft²/h', energy:'BTU/ft²', diff:'in²/h'}, si:{kpa:'kPa', temp:'°C', dtemp:'°C', speed:'m/s', rain:'mm', len:'m', depth:'cm', solar:'W/m²', energy:'kWh/m²', diff:'mm²/s'}};
function unitKey(){ return unit==='si' ? 'metric' : 'us'; }
function css(v){return getComputedStyle(document.documentElement).getPropertyValue(v).trim();}
function sub(s){ if (typeof s!=='string') return s; const u=UNITS[unit];
  s=s.replace(/\{(temp|dtemp|speed|rain|len|depth|solar|energy|diff):([-\d.]+):(\d)\}/g,(_,c,v,d)=>{ v=+v; return (unit==='us'&&CONV[c]) ? CONV[c](v).toFixed(c==='rain'?2:(d==='9'?0:+d))+' '+UNITS.us[c] : v.toFixed(d==='9'?1:+d)+' '+UNITS.si[c]; });
  if (unit==='us') s=s.replace(/(^|[^\w.])(\d+)–(\d+) cm\b/g,(_,p,a,b)=>p+Math.round(a/2.54)+'–'+Math.round(b/2.54)+' in').replace(/(^|[^\w.–])(\d+) cm\b/g,(_,p,a)=>p+Math.round(a/2.54)+' in');
  return s.replaceAll('KUNIT',u.kpa).replaceAll('DUNIT',u.dtemp).replaceAll('WUNIT',u.solar).replaceAll('TUNIT',u.temp).replaceAll('SUNIT',u.speed).replaceAll('RUNIT',u.rain).replaceAll('LUNIT',u.len); }
function conv(a,f){return Array.isArray(a)? a.map(x=>Array.isArray(x)? conv(x,f) : (x==null? null: f(x))) : a;}
function themed(layout){
  const ink=css('--ink2'), grid=css('--grid');
  const L = Object.assign({}, layout, {paper_bgcolor:'rgba(0,0,0,0)', plot_bgcolor:'rgba(0,0,0,0)',
    font:{family:'system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif', color:ink, size:13}, hoverlabel:{font:{size:13}}});
  for (const k of Object.keys(L)) if (/^[xy]axis\d*$/.test(k)) {
    L[k]=Object.assign({gridcolor:grid, zerolinecolor:grid, linecolor:grid}, L[k]);
    if (typeof L[k].title === 'string') L[k].title = {text: L[k].title, standoff: 10};
    if (L[k].title) L[k].title.font = Object.assign({size: 12, color: ink}, L[k].title.font || {});
  }
  if (L.polar){L.polar=Object.assign({bgcolor:'rgba(0,0,0,0)'},L.polar); L.polar.angularaxis=Object.assign({gridcolor:grid,linecolor:grid},L.polar.angularaxis); L.polar.radialaxis=Object.assign({gridcolor:grid,linecolor:grid},L.polar.radialaxis);}
  if (L.xaxis && L.xaxis.rangeselector) L.xaxis.rangeselector=Object.assign({bgcolor:css('--chip'),activecolor:css('--chip2'),font:{color:ink}},L.xaxis.rangeselector);
  if (L.legend) L.legend=Object.assign({font:{color:ink}},L.legend);
  return L;
}
%%MAPJS%%
let mapMode='street';
try{ mapMode = localStorage.getItem('buoy-map') || 'street'; }catch(e){}
// "Every reading": more than ~5 weeks on screen shows daily averages (with each day's low-high band) and daily rain
// totals; zooming in to 5 weeks or less shows every reading. Flipping is just a visibility change, so it is instant.
let TL_RANGE=(ORIG.timeline&&ORIG.timeline.layout.xaxis&&ORIG.timeline.layout.xaxis.range||null), TL_MODE=TL_RANGE?'raw':'daily';
if (TL_RANGE) TL_RANGE=TL_RANGE.slice();
const TL_OFF=new Set();      // measurements switched off in the legend above the chart (stations with several spots)
const tlOn=(t,mode)=> !(t.uid && /^[dr]:/.test(t.uid)) || ((t.uid[0]==='d')===(mode==='daily') && !TL_OFF.has(t.uid.split(':')[1]));
const tParse=x=>Date.parse(String(x).replace(' ','T'));
function tlZoom(el, ev){
  let span;
  if (ev['xaxis.autorange'] || ev['xaxis.showspikes']!==undefined && Object.keys(ev).length===1) { span=Infinity; TL_RANGE=null; }
  else if (ev['xaxis.range']) { TL_RANGE=ev['xaxis.range'].slice(); }
  else if ('xaxis.range[0]' in ev) { TL_RANGE=[ev['xaxis.range[0]'], ev['xaxis.range[1]']]; }
  else return;
  if (TL_RANGE) span=(tParse(TL_RANGE[1])-tParse(TL_RANGE[0]))/864e5;
  const mode = span>35 ? 'daily' : 'raw';
  if (mode!==TL_MODE){
    TL_MODE=mode;
    Plotly.restyle(el, {visible: el.data.map(t=> t.uid && /^[dr]:/.test(t.uid) ? tlOn(t,mode) : (t.visible===undefined ? true : t.visible))});
  }
  tlFitY(el);
}
// rescale each panel's vertical axis to the readings on screen (zoomed in, a whole year's range flattens the lines)
function tlFitY(el){
  const upd={}, lim={};
  if (!TL_RANGE){ for (const k of Object.keys(el.layout)) if (/^yaxis\d*$/.test(k)) upd[k+'.autorange']=true; Plotly.relayout(el, upd); return; }
  const a=tParse(TL_RANGE[0]), b=tParse(TL_RANGE[1]);
  for (const t of el.data){
    if (t.visible===false || t.visible==='legendonly' || !t.x) continue;
    const ax='yaxis'+(t.yaxis||'y').slice(1), xs=t.x, ys=t.y;
    let lo=Infinity, hi=-Infinity;
    for (let i=0;i<xs.length;i++){ const y=ys[i]; if (y==null || xs[i]==null) continue; const x=tParse(xs[i]); if (x<a || x>b) continue; if (y<lo) lo=y; if (y>hi) hi=y; }
    if (lo<=hi){ const L_=lim[ax]||(lim[ax]=[Infinity,-Infinity]); L_[0]=Math.min(L_[0],lo); L_[1]=Math.max(L_[1],hi); }
  }
  for (const [ax,[lo,hi]] of Object.entries(lim)){
    const zero = el.layout[ax] && el.layout[ax].rangemode==='tozero';
    const l = zero ? Math.min(0, lo) : lo, pad=Math.max((hi-l)*0.08, Math.abs(hi)*0.02, 0.5);
    upd[ax+'.range'] = [zero && l===0 ? 0 : l-pad, hi+pad];
  }
  if (Object.keys(upd).length) Plotly.relayout(el, upd);
}
%%CHARTFIT%%
// soil profile pictures: temperatures, depths, and rain all follow the unit choice (inches rounded to whole numbers)
function soilUnits(f, L, us){
  const lu=us?'in':'cm', D=v=>us?v/2.54:v, rd=v=>us?Math.round(v):Math.round(v*10)/10, M=L.meta.soil;
  for (const t of f.data){
    if (t.meta==='soilz-temp' && us) t.z=t.z.map(r=>r.map(v=>v==null?null:v*9/5+32));
    if (t.meta==='soilz-temp' && us){ t.zmin=t.zmin*9/5+32; t.zmax=t.zmax*9/5+32; }
    if (t.colorbar && t.colorbar.title) t.colorbar.title.text=sub(t.colorbar.title.text);
    if (t.meta==='soilrain'){ t.y=t.y.map(v=>v==null?null:(us?v/25.4:v/10));
      t.hovertemplate='%{x|%b %-d, %Y} · rain: %{y:'+(us?'.2f':'.1f')+'} '+lu+'<extra></extra>'; }
    if (/^soilz/.test(t.meta) && Array.isArray(t.y) && typeof t.y[0]==='number'){
      const lab = M.depths ? M.depths.map(d=>rd(D(d))+' '+lu) : M.layers.slice(1).map((b,i)=>rd(D(M.layers[i]))+'–'+rd(D(b))+' '+lu);
      t.text=lab.map(l=>t.x.map(()=>l)); t.y=t.y.map(D); }
  }
  const ticks=(M.depths||M.layers).map(D), bottom=D((M.edges||M.layers).slice(-1)[0]);
  Object.assign(L.yaxis,{tickvals:ticks, ticktext:ticks.map(v=>String(rd(v))), range:[bottom,0], autorange:false, title:{text:'depth ('+lu+')'}});
  if (M.layers && L.yaxis2) L.yaxis2.title=Object.assign({}, L.yaxis2.title||{}, {text:'rain ('+lu+')'});
}
document.querySelectorAll('.spotleg button').forEach(b=>b.onclick=()=>{ const on=b.getAttribute('aria-pressed')!=='true', el=document.getElementById('timeline'); b.setAttribute('aria-pressed',on);
  b.dataset.keys.split(',').forEach(k=>on?TL_OFF.delete(k):TL_OFF.add(k));
  Plotly.restyle(el,{visible:el.data.map(t=>tlOn(t,TL_MODE))}).then(()=>tlFitY(el)); });
function render(){
  for (const id of Object.keys(ORIG)){
    const el=document.getElementById(id); if(!el) continue;
    const f=JSON.parse(JSON.stringify(ORIG[id]));
    for (const t of f.data){
      const fn = unit==='us' ? CONV[t.meta] : null;
      if (fn && t.type==='heatmap'){ t.z=conv(t.z,fn); if (t.zmax!=null) t.zmax=fn(t.zmax); }
      else if (fn){ if (!(Array.isArray(t.y) && typeof t.y[0]==='string')) t.y=conv(t.y,fn); if (t.customdata && typeof t.customdata[0]!=='string') t.customdata=conv(t.customdata,fn); }
      if (t.xmeta){ if (unit==='us' && CONV[t.xmeta]) t.x=conv(t.x,CONV[t.xmeta]); delete t.xmeta; }
      if (t.meta==='dtempz' && unit==='us' && t.customdata) t.customdata=conv(t.customdata,CONV.dtemp);
      t.hovertemplate=sub(t.hovertemplate); if (t.name) t.name=sub(t.name);
    }
    const L=themed(JSON.parse(sub(JSON.stringify(f.layout))));
    if (id==='timeline'){   // daily averages when zoomed out, every reading when zoomed in (see tlZoom below)
      for (const t of f.data) if (t.uid && /^[dr]:/.test(t.uid)) t.visible = tlOn(t,TL_MODE);
      if (TL_RANGE) { L.xaxis.range=TL_RANGE.slice(); L.xaxis.autorange=false; } }
    if (id==='windcal'){   // wind calendar: show the latest 12 months unless "show all" is on
      if (curTheme()==='dark') f.data[0].marker.color='#7fb2f0';
      const ms=L.meta.months, keep=wcAll? ms : ms.slice(-12), b=document.getElementById('wc-all');
      if (ms.length>12){ b.hidden=false; b.textContent= wcAll? 'Show the last 12 months' : `Show all ${ms.length} months`; }
      const t=f.data[0], idx=t.y.map((m,i)=>keep.includes(m)? i : -1).filter(i=>i>=0);
      for (const k of ['x','y','text','customdata']) t[k]=idx.map(i=>t[k][i]);
      for (const k of ['angle','size']) t.marker[k]=idx.map(i=>t.marker[k][i]);
      L.yaxis.categoryarray=keep;
      if (el.clientWidth<700){ const k=Math.max(0.55, el.clientWidth/760); t.marker.size=t.marker.size.map(v=>v*k); } L.height=Math.max(260, 36*keep.length+70); el.style.height=L.height+'px'; }
    if (Object.keys(L).some(k=>/^legend\d*$/.test(k)) && el.clientWidth < 600){
      // phones: keep each panel's legend with its own panel, in a band just above it sized for the rows it wraps to
      const W=el.clientWidth, panelPx=140, gapPx=24;
      const mt=(L.margin&&L.margin.t)||50, mb=(L.margin&&L.margin.b)||40;
      const ax=Object.keys(L).filter(k=>/^yaxis\d*$/.test(k)).sort((a,b)=>(+a.slice(5)||1)-(+b.slice(5)||1));
      const lg=k=>k==='yaxis'?'legend':'legend'+k.slice(5);
      const avail=W-((L.margin&&L.margin.l)||70)-((L.margin&&L.margin.r)||20);   // legends wrap at the plotting width
      const bands=ax.map(k=>{ const nm=lg(k); if(!L[nm]) return 0;
        const names=f.data.filter(t=>(t.legend||'legend')===nm && t.showlegend!==false && t.visible!==false).map(t=>String(t.name||''));
        let rows=names.length?1:0, used=0; for (const nmx of names){ const w=60+nmx.length*6.8; if(used && used+w>avail){ rows++; used=0; } used+=w; }
        return rows*19+6; });
      const plotPx=ax.reduce((sum,k,i)=>sum+panelPx+bands[i]+(i?gapPx:0),0);
      let y=plotPx;
      ax.forEach((k,i)=>{ if(i) y-=gapPx; y-=bands[i]; const top=y, bot=y-panelPx; L[k].domain=[Math.max(0,bot/plotPx), top/plotPx];
        const nm=lg(k); if(L[nm]) Object.assign(L[nm],{x:0, xanchor:'left', y:top/plotPx, yanchor:'bottom', font:{size:10.5}}); y=bot; });
      L.height=plotPx+mt+mb; el.style.height=L.height+'px'; }
    if (L.meta && L.meta.soil){ soilUnits(f, L, unit==='us'); el.style.height=L.height+'px'; }
    const cfg = L.map ? {responsive:true,displaylogo:false,modeBarButtonsToRemove:['lasso2d','select2d']} : chartFit(el, f, L);
    try { Plotly.react(el,f.data,L,cfg); } catch(e){ console.error(id,e); }
    if (id==='timeline' && TL_RANGE) tlFitY(el);
    if (id==='timeline' && !el._tlHook && el.on){ el._tlHook=true; el.on('plotly_relayout', ev=>tlZoom(el, ev)); }
  }
  document.querySelectorAll('.cv').forEach(el=>{ const v=parseFloat(el.dataset.v), c=el.dataset.c, d9=el.dataset.d==='9', d=d9?(unit==='us'?0:1):+(el.dataset.d||1); if(isNaN(v)) return;
    if (unit==='us' && CONV[c]) el.textContent = CONV[c](v).toFixed(c==='rain'? 2 : (c==='len'? 1 : d)).replace(/^-(0\.?0*)$/,'$1') + ' ' + UNITS.us[c];
    else el.textContent = v.toFixed(d).replace(/^-(0\.?0*)$/,'$1') + ' ' + (UNITS.si[c] || el.dataset.u); });
  document.querySelectorAll('[data-tt]').forEach(el=>{ el.title=el.dataset.tt.replace(/\{(\w+):([-\d.]+):(\d)\}/g,(_,c,v,d)=>{ v=+v;
    return (unit==='us' && CONV[c]) ? CONV[c](v).toFixed(c==='rain'?2:+d)+' '+UNITS.us[c] : v.toFixed(+d)+' '+UNITS.si[c]; }); });
  document.querySelectorAll('[data-map]').forEach(b=>b.setAttribute('aria-pressed', b.dataset.map===mapMode));
  try { renderMap(); } catch(e){ console.error('map', e); }
  document.getElementById('u-us').setAttribute('aria-pressed', unit==='us');
  document.getElementById('u-si').setAttribute('aria-pressed', unit==='si');
}
document.getElementById('u-us').onclick=()=>{unit='us'; try{localStorage.setItem('wq-unit',unit)}catch(e){} render();};
document.getElementById('u-si').onclick=()=>{unit='si'; try{localStorage.setItem('wq-unit',unit)}catch(e){} render();};
let wcAll=false;
{ const b=document.getElementById('wc-all'); if(b) b.onclick=()=>{ wcAll=!wcAll; render(); }; }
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
document.querySelectorAll('[data-map]').forEach(b=>b.onclick=()=>{mapMode=b.dataset.map; try{localStorage.setItem('buoy-map',mapMode)}catch(e){} render();});
render();
</script>
</body></html>
"""


# ---- Coastal modern (Dec 2026): new page head + body; the chart/map script is kept as it was ----
_SCRIPT = TEMPLATE[TEMPLATE.index('%%PLOTLY_TAG%%'):]
TEMPLATE = ('<!doctype html>\n<html lang="en" data-theme="light"><head>' + theme.head('%%SHORT%% · UNE Marine Monitoring Network')
            + theme.FORCE_LIGHT +
            """<script>try{const u=localStorage.getItem('une-units'); if(u){ const m=u==='metric'; localStorage.setItem('buoy-unit', m?'m':'ft'); localStorage.setItem('wq-unit', m?'si':'us'); localStorage.setItem('net-unit', m?'si':'us'); }}catch(e){}
document.addEventListener('click',e=>{ const b=e.target.closest&&e.target.closest('#u-si,#u-m,#u-us,#u-ft'); if(b){ try{localStorage.setItem('une-units',(b.id==='u-si'||b.id==='u-m')?'metric':'imperial')}catch(_){} } },true);</script>
%%MAPHEAD%%<style>""" + theme.CSS + '%%MAPCSS%%' + '</style></head>\n<body>%%BODY%%\n'
            + theme.restyle_script(_SCRIPT).replace('</body>', '<script>' + theme.JS + theme.LIVE_JS + '</script></body>', 1))
