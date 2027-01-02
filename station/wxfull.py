"""
wxfull.py — the weather station's full record, laid out as three questions instead of one picker:
  month by month : air temperature with dew point, where the sunlight went, and rain totals (one row per month)
  every day      : a square, arrow, or dot for every day: how sticky, how cloudy, how gusty, how wet
Turned on per station with "wx_full" in site.json. Cloud cover and the clouds' share of the sunlight come from a
nearby open-sky station ("open_sky": {"dir": "../ram-island", "field": "ram_par", "name": "Ram Island"}).
"""
from __future__ import annotations

import glob
import html
import os

import numpy as np
import pandas as pd

import core as bc
sys_path_shared = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "shared")
import sys as _sys
if sys_path_shared not in _sys.path: _sys.path.insert(0, sys_path_shared)
import theme  # noqa: E402

WORDS = ['north', 'north-northeast', 'northeast', 'east-northeast', 'east', 'east-southeast', 'southeast', 'south-southeast',
         'south', 'south-southwest', 'southwest', 'west-southwest', 'west', 'west-northwest', 'northwest', 'north-northwest']
# wind and gust strength classes, shared by the gust arrows and the wind rose (upper limit in m/s: 2 / 4 / 7 / 10 / 13 mph)
WIND_BINS = [(0.894, '#E3E2DC', 'still', .45), (1.788, '#C9C7BF', 'calm', .55), (3.129, '#7DB7D2', 'light', .68),
             (4.470, '#0096D6', 'breezy', .8), (5.811, '#163E70', 'windy', .92), (99, '#675894', 'very windy', 1)]


def forest():
    """True for a station under trees (363 Acre Woods); False for an open site such as Ram Island."""
    return bc.CFG.get('wx_setting', 'forest') == 'forest'


def self_sky():
    """True when the open-sky sunlight is this station's own sensor."""
    return (bc.CFG.get('open_sky') or {}).get('dir') in ('.', './')


def wind_label(i, tok):
    """Legend text for class i; tok(v) renders a unit-switching speed."""
    up, _, name, _ = WIND_BINS[i]
    if i == 0:
        return f'{name} (under {tok(up)})'
    if i == len(WIND_BINS) - 1:
        return f'{name} ({tok(WIND_BINS[i - 1][0])}+)'
    return f'{name} (to {tok(up)})'


COMP = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']


def clear_sky(idx_utc, lat, lon):
    """Clear-sky sunlight (W/m²) at the middle of each hour (Haurwitz model; sun position from NOAA's formulas)."""
    t = pd.DatetimeIndex(idx_utc) + pd.Timedelta(minutes=30)
    doy = t.dayofyear.values
    hr = (t.hour + t.minute / 60).values
    g = 2 * np.pi / 365 * (doy - 1 + (hr - 12) / 24)
    dec = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g) - 0.006758 * np.cos(2 * g) + 0.000907 * np.sin(2 * g)
           - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    eqt = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g) - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    ha = np.radians((hr * 60 + eqt + 4 * lon) / 4 - 180)
    la = np.radians(lat)
    cz = np.sin(la) * np.sin(dec) + np.cos(la) * np.cos(dec) * np.cos(ha)
    return np.where(cz > 0.01, 1098 * cz * np.exp(-0.057 / np.clip(cz, 0.01, None)), 0.0)


def open_sky_hourly(field=None, cap=1500):
    """Hourly sunlight (or, with field=, another light channel) at the open-sky station named in site.json, or None."""
    o = dict(bc.CFG.get('open_sky') or {})
    if not o:
        return None
    if field:
        o['field'] = field
    d = os.path.normpath(os.path.join(bc.ROOT, o['dir'], 'data', 'obs'))
    fs = sorted(glob.glob(os.path.join(d, 'obs_*.csv')))
    if not fs:
        return None
    raw = pd.concat([pd.read_csv(f, usecols=lambda c: c in ('time_utc', o['field'])) for f in fs])
    if o['field'] not in raw:
        return None
    raw.index = pd.to_datetime(raw.pop('time_utc'), utc=True)
    s = pd.to_numeric(raw[o['field']], errors='coerce')
    s = s[~s.index.duplicated(keep='last')].sort_index()
    s = s.where((s >= 0) & (s < cap))
    day = s.index.tz_convert(bc.LOCAL_TZ).normalize()
    s = s.where((s.groupby(day).transform('max') > 1).values | (s.groupby(day).transform('count') < 200).values)     # a sensor reading zero all day has stopped: missing, not dark
    return s.resample('1h').mean()


def daily_table(df):
    """One row per local day with everything the full record needs (metric units)."""
    L = bc.naive(df)
    g = L.resample('1D')
    D = pd.DataFrame({'tmin': g['air_temp_c'].min(), 'tmax': g['air_temp_c'].max(), 'tmean': g['air_temp_c'].mean(),
                      'dew': g['dewpt_c'].mean() if 'dewpt_c' in L else np.nan,
                      'gust': g['gust_ms'].max() if 'gust_ms' in L else np.nan,
                      'rain': g['rain_mm'].sum(min_count=1) if 'rain_mm' in L else np.nan})
    # direction of each day's strongest gust
    if 'gust_ms' in L and 'wind_dir' in L:
        gd = L[['gust_ms', 'wind_dir']].dropna()
        if len(gd):
            D['gdir'] = gd.groupby(gd.index.normalize()).apply(lambda x: x.loc[x['gust_ms'].idxmax(), 'wind_dir'])
    # sunlight: forest floor (this station), open sky (nearby station), and a clear sky, summed over full days only
    if 'solar_wm2' in df:
        h = df[['solar_wm2']].resample('1h').mean()
        h['clear'] = np.where(h['solar_wm2'].notna(), clear_sky(h.index, bc.CFG['mooring_lat'], bc.CFG['mooring_lon']), np.nan)
        o = open_sky_hourly()
        h['open'] = o.reindex(h.index) if o is not None else np.nan
        hl = bc.naive(h)
        n = hl['solar_wm2'].resample('1D').count()
        full = n >= 22
        D['sol'] = hl['solar_wm2'].resample('1D').sum().where(full) / 1000
        D['clear'] = hl['clear'].resample('1D').sum().where(full) / 1000
        both = full & (hl['open'].resample('1D').count() >= 22)
        D['open'] = hl['open'].resample('1D').sum().where(both) / 1000
        D['open_clear'] = hl['clear'].where(hl['open'].notna()).resample('1D').sum().where(both) / 1000
    # daily light integral: all the plant-usable light in a day (µmol/m²/s → mol/m² per day), full days only
    if 'par' in df:
        h = df[['par']].resample('1h').mean()
        op = open_sky_hourly(bc.CFG['open_sky'].get('par_field'), 3000) if bc.CFG.get('open_sky', {}).get('par_field') else None
        h['opar'] = op.reindex(h.index) if op is not None else np.nan
        hl = bc.naive(h)
        full = hl['par'].resample('1D').count() >= 22
        D['dli'] = (hl['par'].resample('1D').mean() * 0.0864).where(full)
        D['odli'] = (hl['opar'].resample('1D').mean() * 0.0864).where(full & (hl['opar'].resample('1D').count() >= 22))
    D = D[D['tmean'].notna() | D['rain'].notna()]
    D.index = pd.to_datetime(D.index)
    return D


def sunshine(D):
    """Share of a clear day's sunlight that reached the open-sky station (0–100), by date."""
    if 'open' not in D:
        return pd.Series(dtype=float)
    return (D['open'] / D['open_clear'] * 100).clip(0, 100)


def cloud_cover(k):
    """Kasten and Czeplak: sunlight = clear sky × (1 − 0.75 × cloud^3.4), turned around to give cloud cover (0–100)."""
    return (((1 - np.clip(k, 0, 1)) / 0.75).clip(0, 1)) ** (1 / 3.4) * 100


def _cv(x, c, d=0, u=''):
    if x is None or not np.isfinite(x):
        return '—'
    return f'<span class="cv" data-v="{x:.4g}" data-c="{c}" data-u="{u}" data-d="{d}">{x:.{1 if d == 9 else d}f} {u}</span>'


def _tt(x, c, d=0):
    return '' if x is None or not np.isfinite(x) else f'{{{c}:{x:.3f}:{d}}}'


CSS = """<style>
.wxsub{font-size:15px;font-weight:800;margin:22px 0 2px}.wxsub:first-child{margin-top:0}.wxq{font-size:13px;color:var(--ink2);margin:0 0 6px}
.mpick#mp-days{margin-top:14px}.wxkey{display:flex;gap:14px;flex-wrap:wrap;font-size:12.5px;color:var(--ink2);margin:4px 0 6px}#mp-days .wxkey,.wxm .wxkey{justify-content:center;width:fit-content;max-width:100%;margin:10px auto 14px;padding:8px 16px;background:var(--paper,#F6F5F0);border:1px solid var(--line);border-radius:10px;color:var(--ink);font-weight:600;gap:8px 18px}.wxkey .gr{display:inline-block;width:150px;height:8px;border-radius:4px;align-self:center}.wxkey .dt{display:inline-block;width:12px;height:12px;border-radius:50%;vertical-align:-1px;margin-right:5px;border:2px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.18)}.wxkey i{display:inline-block;width:11px;height:11px;border-radius:3px;vertical-align:-1px;margin-right:5px}
.mbar.mg b.dw{width:11px;height:11px;margin-left:-5.5px;top:2.5px;background:#0097A0;box-shadow:0 0 0 2px #fff}
.mbar .stk{position:absolute;top:4px;left:0;height:8px;display:flex;border-radius:4px;overflow:hidden}.mbar .stk span{display:block;height:100%}
.mrow.mc .mt small{display:block;font-size:11.5px;font-weight:400;line-height:1.2;white-space:nowrap}.wxm .mrow.mc{grid-template-columns:96px minmax(0,1fr) 118px}.wxm .mrow.mc .mtip{left:96px}@media (max-width:640px){.wxm .mrow.mc{grid-template-columns:64px minmax(0,1fr) 72px;gap:8px}.wxm .mrow.mc .mm{font-size:12.5px}.wxm .mrow.mc .mtip{left:0}}
.wxcal{display:grid;grid-template-columns:44px repeat(31,minmax(0,1fr));gap:3px;align-items:center;margin-bottom:3px;font-size:13px}
.wxcal .m{font-weight:700}.wxcal .c{aspect-ratio:1;border-radius:3px;display:flex;align-items:center;justify-content:center}.wxcal .c.x{border:1px dashed var(--line)}
.wxcal .c svg{display:block}.wxcal .c i{display:block;border-radius:50%;background:#0096D6}
.wxdays{display:grid;grid-template-columns:44px repeat(31,minmax(0,1fr));gap:3px;font-size:10.5px;color:var(--ink2);margin-bottom:4px}.wxdays span{text-align:center}
@media (max-width:640px){.wxcal,.wxdays{grid-template-columns:32px repeat(31,minmax(0,1fr));gap:1.5px;font-size:11px}.wxdays span:not(:nth-child(5n+2)){visibility:hidden}}
.wxstats{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 10px}.wxstats>div{background:var(--paper,#F6F5F0);border-radius:12px;padding:10px 14px;min-width:170px;flex:1}.wxstats b{display:block;font-size:24px;font-weight:800;line-height:1.15}.wxstats>div>span{font-size:12.5px;color:var(--ink2)}.wxstats b span{font-size:inherit;color:inherit}
</style>"""


def month_by_month(D, ramp_t, ramp_r, ramp_at):
    if not len(D):
        return ''
    D = D.copy()
    D['m'] = D.index.to_period('M')
    groups = [(p, g) for p, g in D.groupby('m')][::-1]
    lab = lambda p: p.strftime('%b %Y')  # noqa: E731
    days = lambda p, g: f'{int(g["tmean"].notna().sum())} of {p.days_in_month} days'  # noqa: E731
    out = CSS
    # --- air temperature with dew point ---
    lo, hi = float(D['tmin'].min()), float(D['tmax'].max())
    span = (hi - lo) or 1
    pos = lambda x: max(0.0, min(100.0, (x - lo) / span * 100))  # noqa: E731
    grad = f'linear-gradient(90deg,{",".join(ramp_t)})'
    rows = ''
    for p, g in groups:
        if not g['tmean'].notna().any():
            continue
        a, b = pos(g['tmin'].min()), max(pos(g['tmax'].max()), pos(g['tmin'].min()) + .8)
        av, dw = g['tmean'].mean(), g['dew'].mean()
        bar = f'<i class="g" style="left:0;width:100%;background:{grad};clip-path:inset(0 {100 - b:.1f}% 0 {a:.1f}% round 3px)"></i>'
        if np.isfinite(dw):
            bar += f'<b class="dw" style="left:{pos(dw):.1f}%"></b>'
        bar += f'<b style="left:{pos(av):.1f}%;background:{ramp_at(ramp_t, pos(av) / 100)}"></b>'
        tip = f'{days(p, g)} · low {_cv(g["tmin"].min(), "temp", 0, "°C")} · high {_cv(g["tmax"].max(), "temp", 0, "°C")} · dew point {_cv(dw, "temp", 0, "°C")}'
        rows += (f'<div class="mrow mc" tabindex="0"><span class="mm">{lab(p)}</span><span class="mbar mg">{bar}</span>'
                 f'<span class="mt"><b>{_cv(av, "temp", 0, "°C")}</b><small>dew {_cv(dw, "temp", 0, "°C")}</small></span><span class="mtip">{tip}</span></div>')
    out += ('<p class="wxsub">Air temperature and dew point</p><p class="wxq">Coldest to warmest reading, with the average temperature and average dew point. The closer the two dots, the damper the air.</p>'
            f'<div class="wxkey"><span>{_cv(lo, "temp", 0, "°C")}</span><span class="gr" style="background:{grad}"></span><span>{_cv(hi, "temp", 0, "°C")}</span>'
            f'<span><span class="dt" style="background:{ramp_at(ramp_t, .6)}"></span>average air</span><span><span class="dt" style="background:#0097A0;width:9px;height:9px"></span>average dew point</span></div>' + rows)
    # --- where the sunlight went ---
    if 'clear' in D and D['clear'].notna().any():
        rows, cmax = '', 0
        split = []
        for p, g in groups:
            ok = g[g['open'].notna() & g['clear'].notna()] if 'open' in g else g.iloc[0:0]
            if not len(ok):
                continue
            c, o, f = ok['clear'].sum(), ok['open'].sum(), ok['sol'].sum()
            q = dict(clear=c / len(ok), floor=round(f / c * 100), trees=round((o - f) / c * 100), clouds=round((1 - o / c) * 100), n=len(ok))
            q['trees'] = max(q['trees'], 0)
            q['clouds'] = 100 - q['floor'] - q['trees']
            split.append((p, q))
            cmax = max(cmax, q['clear'])
        for p, q in split:
            w = q['clear'] / cmax * 100
            seg = ''.join(f'<span style="width:{q[k]}%;background:{c}"></span>' for k, c in (('floor', '#FFC425'), ('trees', '#5E8C31'), ('clouds', '#C9C7BF')))
            tip = f'{q["n"]} full days · clear sky {_cv(q["clear"], "energy", 1, "kWh/m²")} a day · trees {q["trees"]}% · clouds {q["clouds"]}%'
            rows += (f'<div class="mrow mc" tabindex="0"><span class="mm">{lab(p)}</span><span class="mbar"><span class="stk" style="width:{w:.1f}%">{seg}</span></span>'
                     f'<span class="mt"><b>{q["floor"]}%</b><small>reached the floor</small></span><span class="mtip">{tip}</span></div>')
        if rows and not forest():
            rows = rows.replace('reached the floor', 'got through')
            out += ('<p class="wxsub">Where the sunlight went</p><p class="wxq">Clear-sky sunlight on an average day, split into what got through and what clouds blocked.</p>'
                    '<div class="wxkey"><span><i style="background:#FFC425"></i>got through</span><span><i style="background:#C9C7BF"></i>blocked by clouds</span>'
                    f'<span style="color:var(--ink2);font-weight:400">longest bar = {_cv(cmax, "energy", 1, "kWh/m²")} a day</span></div>' + rows)
        elif rows:
            nm = html.escape(bc.CFG.get('open_sky', {}).get('name', 'a nearby station'))
            out += ('<p class="wxsub">Where the sunlight went</p>' f'<p class="wxq">Clear-sky sunlight on an average day, split into what clouds blocked (from {nm}, in the open), what trees blocked, and what reached the forest floor.</p>'
                    '<div class="wxkey"><span><i style="background:#FFC425"></i>reached the forest floor</span><span><i style="background:#5E8C31"></i>blocked by trees</span>'
                    '<span><i style="background:#C9C7BF"></i>blocked by clouds</span>'
                    f'<span style="color:var(--ink2);font-weight:400">longest bar = {_cv(cmax, "energy", 1, "kWh/m²")} a day</span></div>'
                    + rows)
    # --- rain totals ---
    if D['rain'].notna().any():
        tot = [(p, g['rain'].sum()) for p, g in groups if g['rain'].notna().any()]
        rmax = max(t for _, t in tot) or 1
        grad = f'linear-gradient(90deg,{",".join(ramp_r)})'
        rows = ''
        for (p, t), (_, g) in zip(tot, [x for x in groups if x[1]['rain'].notna().any()]):
            w = max(t / rmax * 100, .8)
            big = g['rain'].idxmax()
            tip = f'{int((g["rain"] >= 1).sum())} rainy days · wettest {_cv(g["rain"].max(), "rain", 1, "mm")} on {big:%b %-d}'
            rows += (f'<div class="mrow mc" tabindex="0"><span class="mm">{lab(p)}</span><span class="mbar mg"><i class="g" style="left:0;width:100%;background:{grad};'
                     f'clip-path:inset(0 {100 - w:.1f}% 0 0 round 4px)"></i></span><span class="mt"><b>{_cv(t, "rain", 1, "mm")}</b></span><span class="mtip">{tip}</span></div>')
        out += ('<p class="wxsub">Rain</p><p class="wxq">Monthly total.</p>'
                f'<div class="wxkey"><span>0</span><span class="gr" style="background:{grad}"></span><span>{_cv(rmax, "rain", 1, "mm")}</span></div>'
                + rows)
    return '<div class="wxm">' + theme.pillify('mm', out) + '</div>'


def every_day(D, ramp_t=None, ramp_at=None):
    if not len(D):
        return ''
    D = D.copy()
    D['m'] = D.index.to_period('M')
    months = [p for p in D['m'].unique()][::-1]
    sun = sunshine(D)
    head = '<div class="wxdays"><span></span>' + ''.join(f'<span>{i}</span>' for i in range(1, 32)) + '</div>'

    def grid(cell):
        rows = ''
        for p in months:
            cells = ''
            for i in range(31):
                if i >= p.days_in_month:
                    cells += '<span></span>'
                    continue
                t = p.start_time.normalize() + pd.Timedelta(days=i)
                cells += cell(t, f'{t:%b %-d}')
            rows += f'<div class="wxcal"><span class="m">{p.strftime("%b")}</span>{cells}</div>'
        return head + rows

    def row(t, k):
        return D.loc[t, k] if t in D.index and k in D else np.nan

    blocks = []
    # warm: each day's average air temperature, on the same color scale as the month-by-month bars
    if ramp_t and ramp_at and D['tmean'].notna().any():
        lo, hi = float(D['tmin'].min()), float(D['tmax'].max())
        span = (hi - lo) or 1

        def c_warm(t, d):
            v = row(t, 'tmean')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            return f'<span class="c" style="background:{ramp_at(ramp_t, (v - lo) / span)}" data-tt="{d}: average {_tt(v, "temp")} (low {_tt(row(t, "tmin"), "temp")}, high {_tt(row(t, "tmax"), "temp")})"></span>'
        key = (f'<span>{_cv(lo, "temp", 0, "°C")}</span><span style="display:inline-block;width:160px;height:8px;border-radius:4px;align-self:center;'
               f'background:linear-gradient(90deg,{",".join(ramp_t)})"></span><span>{_cv(hi, "temp", 0, "°C")}</span>')
        blocks.append(('How warm', 'Daily average air temperature.', key, grid(c_warm)))
    # sticky: daily average dew point (°F thresholds 50 / 60 / 65)
    DC = [(10, '#BFE0EC', 'dry'), (15.56, '#A7CE3F', 'comfortable'), (18.33, '#F7B05B', 'sticky'), (99, '#F26649', 'muggy')]

    def c_dew(t, d):
        v = row(t, 'dew')
        if not np.isfinite(v):
            return '<span class="c x"></span>'
        c = next(x for x in DC if v < x[0])
        return f'<span class="c" style="background:{c[1]}" data-tt="{d}: {c[2]}, dew point {_tt(v, "temp")}"></span>'
    if D['dew'].notna().any():
        key = (f'<span><i style="background:#BFE0EC"></i>dry (dew point under {_cv(10, "temp", 0, "°C")})</span><span><i style="background:#A7CE3F"></i>comfortable</span>'
               f'<span><i style="background:#F7B05B"></i>sticky (over {_cv(15.56, "temp", 0, "°C")})</span><span><i style="background:#F26649"></i>muggy (over {_cv(18.33, "temp", 0, "°C")})</span>')
        blocks.append(('How sticky', 'Daily average dew point, the best measure of how muggy the air feels.', key, grid(c_dew)))
    # clouds: estimated from the open-sky station
    CC = [(30, '#FFC425', 'mostly sunny'), (70, '#F5E2A0', 'partly cloudy'), (90, '#C9C7BF', 'mostly cloudy'), (101, '#86847E', 'overcast')]

    def c_cloud(t, d):
        k = sun.get(t, np.nan)
        if not np.isfinite(k):
            return '<span class="c x"></span>'
        v = float(cloud_cover(k / 100))
        c = next(x for x in CC if v < x[0])
        return f'<span class="c" style="background:{c[1]}" title="{d}: {c[2]} (about {v:.0f}% cloud cover)"></span>'
    if len(sun) and sun.notna().any():
        nm = html.escape(bc.CFG.get('open_sky', {}).get('name', 'a nearby station'))
        key = ''.join(f'<span><i style="background:{c}"></i>{n}</span>' for _, c, n in CC)
        blocks.append(('How cloudy', 'Estimated from the station\'s own sunlight sensor.' if self_sky() else f'Estimated from sunlight at {nm}.', key, grid(c_cloud)))
    # gusts: arrowhead pointing the way the day's strongest gust blew
    GC = WIND_BINS
    head_svg = lambda col, sz, rot: (f'<svg viewBox="-10 -10 20 20" style="width:{sz}%;height:{sz}%;transform:rotate({rot}deg)">'  # noqa: E731
                                     f'<path d="M0 -8 L7 7 L0 3 L-7 7 Z" fill="{col}"/></svg>')

    def c_gust(t, d):
        v = row(t, 'gust')
        if not np.isfinite(v):
            return '<span></span>'
        c = next(x for x in GC if v < x[0])
        dr = row(t, 'gdir')
        if not np.isfinite(dr):
            return f'<span class="c" data-tt="{d}: strongest gust {_tt(v, "speed")}"><i style="width:22%;height:22%;background:{c[1]}"></i></span>'
        frm = COMP[int(round(dr / 22.5)) % 16]
        return f'<span class="c" data-tt="{d}: strongest gust {_tt(v, "speed")} from the {frm}">{head_svg(c[1], round(c[3] * 90), round((dr + 180) % 360))}</span>'
    if D['gust'].notna().any():
        sw = lambda c: head_svg(c, 100, 0).replace('width:100%;height:100%', 'width:13px;height:13px;vertical-align:-2px;margin-right:4px;display:inline-block')  # noqa: E731
        key = ''.join(f'<span>{sw(c)}{wind_label(i, lambda v: _cv(v, "speed", 9, "m/s"))}</span>' for i, (_, c, _n, _z) in enumerate(GC))
        blocks.append(('How gusty', 'Each day\'s strongest gust, pointing the way it blew.', key, grid(c_gust)))
    # rain: dot sized by the day's total
    if D['rain'].notna().any():
        rmax = float(D['rain'].max()) or 1

        def c_rain(t, d):
            v = row(t, 'rain')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            if v < 0.3:
                return f'<span class="c" title="{d}: dry"><i style="width:3px;height:3px;background:#D6D4CC"></i></span>'
            s = max(18, np.sqrt(v / rmax) * 100)
            return f'<span class="c" data-tt="{d}: {_tt(v, "rain", 1)}"><i style="width:{s:.0f}%;height:{s:.0f}%"></i></span>'
        blocks.append(('How wet', 'Daily rain.', '', grid(c_rain)))
    # light on the forest floor: daily light integral, in the bands plant growers use
    LC = [(5, '#C9DDB0', 'enough for shade plants (under 5)'), (20, '#86B84E', 'part shade (5–20)'), (999, '#3F7A1E', 'full-sun plants (20 or more)')]

    def c_light(t, d):
        v = row(t, 'dli')
        if not np.isfinite(v):
            return '<span class="c x"></span>'
        c = next(x for x in LC if v < x[0])
        o = row(t, 'odli')
        extra = f', {v / o * 100:.0f}% of the open sky' if np.isfinite(o) and o > 1 and not self_sky() else ''
        return f'<span class="c" style="background:{c[1]}" title="{d}: {v:.1f} mol/m² of plant-usable light{extra}"></span>'
    if 'dli' in D and D['dli'].notna().any():
        key = ''.join(f'<span><i style="background:{c}"></i>{n}</span>' for _, c, n in LC)
        if forest():
            blocks.append(('Light on the forest floor', 'All the plant-usable light (PAR) that reached the forest floor each day, in mol/m² per day.', key, grid(c_light)))
        else:
            blocks.append(('Light for plants', 'All the plant-usable light (PAR) each day, in mol/m² per day.', key, grid(c_light)))
    if not blocks:
        return ''
    blocks.sort(key=lambda b: b[0].lower())      # pills in alphabetical order
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(n)}</button>' for i, (n, *_r) in enumerate(blocks))
    body = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}"><p class="wxq">{q}</p>' + (f'<div class="wxkey">{k}</div>' if k else '') + f'{g}</div>'
                   for i, (_, q, k, g) in enumerate(blocks))
    return CSS + f'<div class="mpick" id="mp-days" style="margin-top:18px"><div class="mpills-b">{pills}</div>{body}</div>'


def _hour(h):
    return 'midnight' if h == 0 else 'noon' if h == 12 else f'{h % 12} {"AM" if h < 12 else "PM"}'


def typical(df, D, days=30):
    """'A typical day lately': what an ordinary day over the last few weeks looked like (the big events tab has the extremes)."""
    end = df.index.max()
    L = bc.naive(df[df.index > end - pd.Timedelta(days=days)])
    R = D[D.index > (bc.naive(df.iloc[-1:]).index[0] - pd.Timedelta(days=days))]
    cards = []

    def card(h, t):
        cards.append(f'<div class="card insight"><div class="i-emoji"></div><div><h4>{h}</h4><p>{t}</p></div></div>')
    if 'air_temp_c' in L and L['air_temp_c'].notna().any():
        hr = L['air_temp_c'].groupby(L.index.hour).mean()
        lo, hi = R['tmin'].mean(), R['tmax'].mean()
        card(f'Usually {_cv(lo, "temp", 0, "°C")} at dawn, {_cv(hi, "temp", 0, "°C")} in the afternoon',
             f'On an ordinary day lately {"the woods are" if forest() else "it is"} coldest around {_hour(int(hr.idxmin()))} and warmest around {_hour(int(hr.idxmax()))}, '
             f'a swing of about {_cv(hi - lo, "dtemp", 0, "°C")}.')
    deep = [k for k in L.columns if k.startswith('soil_t_')]
    if deep and 'air_temp_c' in L:
        k = max(deep, key=lambda k: int(k.split('_')[-1]))
        dg = L[k].resample('1D').agg(['min', 'max', 'mean']).dropna()
        if len(dg):
            card(f'Deep soil holds steady near {_cv(dg["mean"].mean(), "temp", 0, "°C")}',
                 f'{int(k.split("_")[-1])} cm down, the soil changes by about {_cv((dg["max"] - dg["min"]).mean(), "dtemp", 1, "°C")} in a day, '
                 f'while the air above swings {_cv((R["tmax"] - R["tmin"]).mean(), "dtemp", 0, "°C")}.')
    if 'open' in R and R['open'].notna().sum() >= 5:
        cc = cloud_cover((R['open'] / R['open_clear']).dropna())
        sunny, n = int((cc < 30).sum()), int(cc.notna().sum())
        fl = R['sol'].sum() / R['clear'].sum() * 100 if R['clear'].sum() else np.nan
        if forest():
            card(f'{sunny} of {n} days mostly sunny',
                 f'Cloud cover estimated from {html.escape(bc.CFG["open_sky"].get("name", "a nearby station"))}. On a typical day about {fl:.0f}% of a clear sky\'s sunlight '
                 'gets through the clouds and the trees to the forest floor.')
        else:
            card(f'{sunny} of {n} days mostly sunny', f'On a typical day about {fl:.0f}% of a clear sky\'s sunlight gets through the clouds.')
    if 'gust' in R and R['gust'].notna().any():
        g = L[['gust_ms', 'wind_dir']].dropna() if 'wind_dir' in L else None
        frm = ''
        if g is not None and len(g):
            big = g[g['gust_ms'] >= g['gust_ms'].quantile(.75)]
            th = np.radians(big['wind_dir'])
            ang = (np.degrees(np.arctan2(np.sin(th).mean(), np.cos(th).mean())) + 360) % 360
            frm = f', most often from the {COMP[int(round(ang / 22.5)) % 16]}'
        wind = L['wind_ms'].median() if 'wind_ms' in L else np.nan
        card(f'Gusts usually top out near {_cv(R["gust"].median(), "speed", 0, "m/s")}',
             (f'That\'s a typical day\'s strongest gust. The trees shelter the station, so the steady wind is only about {_cv(wind, "speed", 1, "m/s")}' if forest() else
              f'That\'s a typical day\'s strongest gust. Out on the island the steady wind is usually about {_cv(wind, "speed", 1, "m/s")}')
             + (f'; the stronger gusts come mostly from the {frm[len(", most often from the "):]}.' if frm else '.'))
    pools = [(n, f'vp{n}_depth_m', f'vp{n}_temp_c') for n in (23, 24) if f'vp{n}_depth_m' in L and L[f'vp{n}_depth_m'].notna().sum() > 50]
    if pools:
        bits = []
        for n, dk, tk in pools:
            dd = L[dk].dropna()
            ch = dd.iloc[-1] - dd.iloc[0]
            bits.append(f'pool {n} is about {_cv(dd.iloc[-1], "len", 2, "m")} deep' + (f' and {"rising" if ch > 0 else "falling"}' if abs(ch) > 0.02 else ''))
        t = [L[tk].dropna().iloc[-1] for _, _, tk in pools if L[tk].notna().any()]
        card('The vernal pools', 'Lately ' + ' and '.join(bits) + '.' + (f' The water is {_cv(t[0], "temp", 0, "°C")}' + (f' and {_cv(t[1], "temp", 0, "°C")}.' if len(t) > 1 else '.') if t else ''))
    if 'rain' in R and R['rain'].notna().any():
        wet = R['rain'][R['rain'] >= 1]
        card(f'Rain on {len(wet)} of the last {int(R["rain"].notna().sum())} days',
             (f'A typical rainy day brings about {_cv(wet.median(), "rain", 1, "mm")}.' if len(wet) else 'No measurable rain lately.'))
    return ''.join(cards)


class Safe(str):
    """A line of card text that already holds markup (unit-switching numbers)."""
    def __html__(self):
        return str(self)


def forest_reasons(key, t, dfl, D):
    """What was going on during a record day, told from the station's own sensors plus the open-sky sunshine. Same rules as sonde/why.py."""
    import why as wy
    t = pd.Timestamp(t)
    day = t.normalize()
    W = dfl.loc[day:day + pd.Timedelta('23h59min')]
    P = dfl.loc[day - pd.Timedelta('1D'):day - pd.Timedelta('1s')]
    sun = sunshine(D)
    cc = lambda d: sun.get(d, np.nan)  # noqa: E731
    at = lambda c: dfl[c].asof(t) if c in dfl and dfl[c].notna().any() else np.nan  # noqa: E731
    fin = lambda x: x is not None and np.isfinite(x)  # noqa: E731
    hm = f'{t:%-I:%M %p}'
    bare = forest() and (t.month in (11, 12, 1, 2, 3, 4) or (t.month == 5 and t.day < 25))     # the light reaching the floor drops in late May as the leaves fill in
    near = dfl.loc[t - pd.Timedelta('1h'):t + pd.Timedelta('1h')]
    wd = np.nan
    if 'wind_dir' in near and near['wind_dir'].notna().any():
        th = np.radians(near['wind_dir'].dropna())
        wd = float((np.degrees(np.arctan2(np.sin(th).mean(), np.cos(th).mean())) + 360) % 360)
    out = []
    if key == 'air_temp_c_max':
        out.append(Safe(f'Peaked at {hm}.'))
        ws = near['wind_ms'].mean() if 'wind_ms' in near else np.nan
        x = dfl['air_temp_c'].dropna()
        longer = x.loc[t - pd.Timedelta('3h'):t + pd.Timedelta('3h')].median()
        pwm = wy._sources().get('pwm')
        air = float(pwm.loc[day, 'tmax']) if pwm is not None and day in pwm.index else np.nan
        if not forest() and fin(ws) and ws < 1.5 and fin(longer) and x.asof(t) - longer > 4:
            out.append(Safe(f'Almost no wind, and the reading jumped for well under an hour ({_cv(longer, "temp", 0, "°C")} was typical around it). In still air the sun heats the sensor’s cover, so this probably reads a little high'
                            + (f': Portland reached {_cv(air, "temp", 0, "°C")}.' if fin(air) else '.')))
        s = cc(day)
        if fin(s):
            out.append(Safe((f'Sunny: about {s:.0f}% of a clear day\'s sunlight ' + ('got through.' if self_sky() else 'reached Ram Island.')) if s >= 70 else f'Partly cloudy: {s:.0f}% of a clear day\'s sunlight.'))
        hot = D['tmax'].loc[:day].iloc[::-1]
        run = int((hot >= hot.iloc[0] - 5).cumprod().sum()) if len(hot) else 0
        if run >= 2:
            out.append(Safe(f'Day {run} of a hot spell: each of those days topped {_cv(hot.iloc[:run].min(), "temp", 0, "°C")}.'))
        if bare and t.month == 5:
            out.append(Safe('The leaves were still filling in, so more sun reached the forest floor than in midsummer.'))
        dp = at('dewpt_c')
        if fin(dp):
            out.append(Safe(f'Dew point {_cv(dp, "temp", 0, "°C")}: ' + ('muggy air, which also keeps nights warm.' if dp >= 18.3 else 'hot, but not very muggy.')))
    elif key == 'air_temp_c_min':
        sr = wy._sunrise(day)
        out.append(Safe(f'Bottomed out at {hm}' + (f', {"around" if abs(t - sr) <= pd.Timedelta("45min") else "before"} sunrise ({sr:%-I:%M %p}), after a long night of losing heat.' if pd.Timedelta('-45min') <= sr - t <= pd.Timedelta('2h') else '.')))
        ws = dfl.loc[t - pd.Timedelta('2h'):t, 'wind_ms'].mean() if 'wind_ms' in dfl else np.nan
        calm = fin(ws) and ws < 1.5
        if calm:
            out.append(Safe('Almost no wind, so the coldest air pooled on the forest floor.' if forest() else 'Almost no wind, so cold air could settle over the island.'))
        elif fin(ws) and fin(wd) and wy._offshore(wd):
            out.append(Safe(f'Wind from the {WORDS[int(round(wd / 22.5)) % 16]} at {_cv(ws, "speed", 0, "m/s")} was carrying very cold air out from the land.'))
        dp = at('dewpt_c')
        if calm and fin(dp) and dp < -5:
            out.append(Safe(f'The air was very dry (dew point {_cv(dp, "temp", 0, "°C")}). Dry, still air lets the ground lose heat to space quickly.'))
        oc = wy._ocean(day)
        if oc and oc[0] and not forest():
            out.append(Safe(f'The sea around the island was still {_cv((oc[0] - 32) / 1.8, "temp", 0, "°C")}, which usually keeps it milder than the mainland.'))
        n = wy.season_note('min', D.index)
        if n:
            out.append(Safe(n))
    elif key == 'rain_mm_sum':
        r = W['rain_mm'] if 'rain_mm' in W else pd.Series(dtype=float)
        wet = r[r > 0]
        if len(wet):
            hrs = (wet.index.max() - wet.index.min()).total_seconds() / 3600
            peak = r.resample('1h').sum().max()
            out.append(Safe(f'Rain from {wet.index.min():%-I %p} to {wet.index.max():%-I %p}, with {_cv(peak, "rain", 1, "mm")} in the heaviest hour.'))
            if peak >= .3 * r.sum():
                out.append(Safe(f'{peak / r.sum() * 100:.0f}% of it fell in that one hour: a downpour, not steady rain.'))
            elif hrs >= 10:
                out.append(Safe('It rained steadily for most of the day, the mark of a large storm system rather than a passing shower.'))
        pl = wy.pressure_line(wy._ce().get('pres'), day + pd.Timedelta('12h'))
        if pl:
            out.append(Safe(theme.unitize(pl.replace('at the buoy', 'at the Camp Ellis buoy'))))
        if 'soil_moist_15' in dfl:
            b4 = P['soil_moist_15'].dropna()
            af = W['soil_moist_15'].dropna()
            if len(b4) and len(af):
                out.append(Safe(f'The top {theme.uv(15, "depth", 0, 0, "6 in")} of soil went from {b4.iloc[-1]:.0f}% to {af.max():.0f}% water.'))
    elif key == 'gust_ms_max':
        out.append(Safe(f'Hit at {hm}' + (f', from the {WORDS[int(round(wd / 22.5)) % 16]}.' if fin(wd) else '.')))
        pl = wy.pressure_line(wy._ce().get('pres'), t)
        if pl:
            out.append(Safe(theme.unitize(pl.replace('at the buoy', 'at the Camp Ellis buoy'))))
        a = dfl['air_temp_c'] if 'air_temp_c' in dfl else None
        if a is not None:
            b, f = a.loc[t - pd.Timedelta('3h'):t].mean(), a.loc[t:t + pd.Timedelta('3h')].mean()
            if fin(b) and fin(f) and b - f >= 3:
                out.append(Safe(f'The air turned {_cv(b - f, "dtemp", 0, "°C")} colder over the next few hours, the sign of a cold front.'))
        if forest():
            ri = wy._sources().get('ram')
            g = ri['ram_wind_gust'].loc[t - pd.Timedelta('1h'):t + pd.Timedelta('1h')].max() if ri is not None and 'ram_wind_gust' in ri else np.nan
            if fin(g):
                out.append(Safe(f'Gusts on open Ram Island reached {_cv(g, "speed", 0, "m/s")} around the same time: the trees take most of the wind.'))
            if bare:
                out.append(Safe('The branches were bare, which lets more wind through the woods.'))
        else:
            ws = near['wind_ms'].mean() if 'wind_ms' in near else np.nan
            if fin(ws):
                out.append(Safe(f'The steady wind around then averaged {_cv(ws, "speed", 0, "m/s")}.'))
            if fin(wd) and 45 <= wd <= 150:
                out.append(Safe('That wind came in off the open ocean, with nothing to slow it down.'))
    return out[:4]


def soil_heat(df):
    """An average summer day at each soil depth: (plotly figure, stats html), or (None, '') without enough data.
    Rows are scaled to their own daily range so the warm-up shows as a band that tilts later with depth."""
    keys = sorted([k for k in df.columns if k.startswith('soil_t_')], key=lambda k: int(k.split('_')[-1]))
    if len(keys) < 3 or 'air_temp_c' not in df:
        return None, ''
    H = bc.naive(df[['air_temp_c'] + keys].resample('1h').mean()).asfreq('1h')
    S = H[H.index.month.isin([6, 7, 8])]
    if len(S):
        S = S[S.index.year == S.index.year.max()]
    if S['air_temp_c'].resample('1D').count().gt(20).sum() < 45:
        return None, ''
    an = S - S.rolling(24, center=True, min_periods=20).mean()
    cyc = an.groupby(an.index.hour).mean()
    dep = [int(k.split('_')[-1]) for k in keys]
    lags = [int(np.nanargmax([an['air_temp_c'].corr(an[k].shift(-L)) for L in range(49)])) for k in keys]
    amp = np.array([(cyc[k].max() - cyc[k].min()) / 2 for k in ['air_temp_c'] + keys])
    w, z = 2 * np.pi / 86400, np.array(dep) / 100
    d1 = -1 / np.polyfit(z, np.log(amp[1:]), 1)[0]          # damping depth from how fast the daily wave shrinks
    d2 = 1 / (np.polyfit(z, np.array(lags) * 3600, 1)[0] * w)  # … and from how late it arrives
    diff = (w * d1 ** 2 / 2 + w * d2 ** 2 / 2) / 2 * 1e6       # thermal diffusivity, mm²/s
    damp = (d1 + d2) / 2 * 100                                 # damping depth, cm
    rows = ['air_temp_c'] + keys
    zn = []
    for k in rows:
        v = np.array(list(cyc[k]) * 2)
        zn.append([round(float(x), 3) for x in (v - v.min()) / (v.max() - v.min()) * 2 - 1])
    raw = [[round(float(x), 4) for x in list(cyc[k]) * 2] for k in rows]
    a0 = int(np.argmax(cyc['air_temp_c'].values))
    yv = list(range(len(rows)))
    tick = ['air'] + [f'{{depth:{d}:0}}' for d in dep]
    note = [f'±{{dtemp:{amp[0]:.3f}:1}}'] + [f'±{{dtemp:{a:.4f}:{1 if a >= .5 else 2}}} · {l} h late' for a, l in zip(amp[1:], lags)]
    fig = dict(data=[
        dict(type='heatmap', x=list(range(48)), y=yv, z=zn, zmin=-1, zmax=1, zsmooth='best', showscale=False, customdata=raw, meta='dtempz',
             colorscale=[[0, '#163E70'], [.3, '#7DB7D2'], [.5, '#F6F5F0'], [.7, '#F7B05B'], [1, '#F26649']],
             hovertemplate='%{x}:00 → %{customdata:+.2f} DUNIT from the daily average<extra></extra>'),
        dict(type='scatter', mode='lines+markers', x=[a0] + [a0 + l for l in lags], y=yv, line=dict(color='#231F20', width=2),
             marker=dict(size=6, color='#231F20'), hoverinfo='skip', showlegend=False)],
        layout=dict(height=340, margin=dict(l=60, r=140, t=6, b=40), showlegend=False, hovermode='closest',
                    xaxis=dict(tickvals=[0, 6, 12, 18, 24, 30, 36, 42], ticktext=['midnight', '6 am', 'noon', '6 pm', 'midnight', '6 am', 'noon', '6 pm'], showgrid=False, range=[-.5, 47.5]),
                    yaxis=dict(tickvals=yv, ticktext=tick, autorange='reversed', showgrid=False),
                    annotations=[dict(x=1.01, xref='paper', y=i, yref='y', xanchor='left', showarrow=False, font=dict(size=11.5, color='#6B6A66'), text=t)
                                 for i, t in enumerate(note)]))
    stats = ('<div class="wxstats">'
             f'<div><b>{_cv(diff, "diff", 2, "mm²/s")}</b><span>soil thermal diffusivity</span></div>'
             f'<div><b>{_cv(damp, "depth", 0, "cm")}</b><span>damping depth: the daily swing shrinks to a third every this far down</span></div>'
             f'<div><b>{lags[-1]} hours</b><span>for the afternoon warm-up to reach {_cv(dep[-1], "depth", 0, "cm")}</span></div></div>')
    return fig, stats


def pools_fig(df):
    """The two vernal pools: daily water depth (lines) with daily rain (bars)."""
    L = bc.naive(df)
    ks = [(n, f'vp{n}_depth_m') for n in (23, 24) if f'vp{n}_depth_m' in L and L[f'vp{n}_depth_m'].notna().sum() > 288 * 5]
    if not ks:
        return None
    cols = {23: '#0097A0', 24: '#163E70'}
    D = L[[k for _, k in ks]].resample('1D').mean()
    x = [t.strftime('%Y-%m-%d') for t in D.index]
    tr = []
    if 'rain_mm' in L:
        r = L['rain_mm'].resample('1D').sum(min_count=1).reindex(D.index)
        tr.append(dict(type='bar', x=x, y=[None if v != v else round(float(v), 1) for v in r], name='rain', meta='rain', yaxis='y2',
                       marker=dict(color='rgba(143,207,224,.6)'), hovertemplate='%{y:.1f} RUNIT<extra>rain</extra>'))
    for n, k in ks:
        tr.append(dict(type='scatter', mode='lines', x=x, y=[None if v != v else round(float(v), 3) for v in D[k]], name=f'pool {n}', meta='len',
                       line=dict(color=cols[n], width=2.5), hovertemplate='%{y:.2f} LUNIT<extra>pool ' + str(n) + '</extra>'))
    return dict(data=tr, layout=dict(height=360, margin=dict(l=60, r=60, t=40, b=40), hovermode='x unified', xaxis=dict(type='date'),
                                     yaxis=dict(title='Water depth (LUNIT)', rangemode='tozero'),
                                     yaxis2=dict(title='Rain (RUNIT)', overlaying='y', side='right', showgrid=False, autorange='reversed'),
                                     legend=dict(orientation='h', y=1.12, x=0)))
