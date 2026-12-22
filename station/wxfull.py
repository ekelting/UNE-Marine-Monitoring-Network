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

WORDS = ['north', 'north-northeast', 'northeast', 'east-northeast', 'east', 'east-southeast', 'southeast', 'south-southeast',
         'south', 'south-southwest', 'southwest', 'west-southwest', 'west', 'west-northwest', 'northwest', 'north-northwest']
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


def open_sky_hourly():
    """Hourly sunlight at the open-sky station named in site.json, or None."""
    o = bc.CFG.get('open_sky')
    if not o:
        return None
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
    s = s.where((s >= 0) & (s < 1500))
    day = s.index.tz_convert(bc.LOCAL_TZ).normalize()
    s = s.where((s.groupby(day).transform('max') > 1).values)     # a sensor reading zero all day has stopped: missing, not dark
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
.wxkey{display:flex;gap:14px;flex-wrap:wrap;font-size:12.5px;color:var(--ink2);margin:4px 0 6px}#mp-days .wxkey,.wxm .wxkey{justify-content:center;width:fit-content;max-width:100%;margin:10px auto 14px;padding:8px 16px;background:var(--paper,#F6F5F0);border:1px solid var(--line);border-radius:10px;color:var(--ink);font-weight:600;gap:8px 18px}.wxkey .gr{display:inline-block;width:150px;height:8px;border-radius:4px;align-self:center}.wxkey .dt{display:inline-block;width:12px;height:12px;border-radius:50%;vertical-align:-1px;margin-right:5px;border:2px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.18)}.wxkey i{display:inline-block;width:11px;height:11px;border-radius:3px;vertical-align:-1px;margin-right:5px}
.mbar.mg b.dw{width:11px;height:11px;margin-left:-5.5px;top:2.5px;background:#0097A0;box-shadow:0 0 0 2px #fff}
.mbar .stk{position:absolute;top:4px;left:0;height:8px;display:flex;border-radius:4px;overflow:hidden}.mbar .stk span{display:block;height:100%}
.mrow.mc .mt small{display:block;font-size:11.5px;font-weight:400;line-height:1.2;white-space:nowrap}.wxm .mrow.mc{grid-template-columns:96px minmax(0,1fr) 118px}.wxm .mrow.mc .mtip{left:96px}@media (max-width:640px){.wxm .mrow.mc{grid-template-columns:64px minmax(0,1fr) 72px;gap:8px}.wxm .mrow.mc .mm{font-size:12.5px}.wxm .mrow.mc .mtip{left:0}}
.wxcal{display:grid;grid-template-columns:44px repeat(31,minmax(0,1fr));gap:3px;align-items:center;margin-bottom:3px;font-size:13px}
.wxcal .m{font-weight:700}.wxcal .c{aspect-ratio:1;border-radius:3px;display:flex;align-items:center;justify-content:center}.wxcal .c.x{border:1px dashed var(--line)}
.wxcal .c svg{display:block}.wxcal .c i{display:block;border-radius:50%;background:#0096D6}
.wxdays{display:grid;grid-template-columns:44px repeat(31,minmax(0,1fr));gap:3px;font-size:10.5px;color:var(--ink2);margin-bottom:4px}.wxdays span{text-align:center}
@media (max-width:640px){.wxcal,.wxdays{grid-template-columns:32px repeat(31,minmax(0,1fr));gap:1.5px;font-size:11px}.wxdays span:not(:nth-child(5n+2)){visibility:hidden}}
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
    out += ('<p class="wxsub">Air temperature and dew point</p><p class="wxq">The bar runs from the coldest reading to the warmest; the big dot is the average air temperature '
            'and the small teal dot the average dew point. Close together, the air was damp; far apart, it was dry.</p>'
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
            tip = f'{q["n"]} full days · clear sky {q["clear"]:.1f} kWh/m² a day · trees {q["trees"]}% · clouds {q["clouds"]}%'
            rows += (f'<div class="mrow mc" tabindex="0"><span class="mm">{lab(p)}</span><span class="mbar"><span class="stk" style="width:{w:.1f}%">{seg}</span></span>'
                     f'<span class="mt"><b>{q["floor"]}%</b><small>reached the floor</small></span><span class="mtip">{tip}</span></div>')
        if rows:
            nm = html.escape(bc.CFG.get('open_sky', {}).get('name', 'a nearby station'))
            out += ('<p class="wxsub">Where the sunlight went</p><p class="wxq">Each bar is the sunlight a clear sky would deliver on an average day that month, '
                    f'split into what the clouds blocked, what the trees blocked, and what reached the sensor on the forest floor. {nm}\'s station, in the open, '
                    'shows the clouds; the woods compared with it show the trees.</p>'
                    '<div class="wxkey"><span><i style="background:#FFC425"></i>reached the forest floor</span><span><i style="background:#5E8C31"></i>blocked by trees</span>'
                    '<span><i style="background:#C9C7BF"></i>blocked by clouds</span>'
                    f'<span style="color:var(--ink2);font-weight:400">longest bar = {cmax:.1f} kWh/m² a day</span></div>'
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
        out += ('<p class="wxsub">Rain</p><p class="wxq">Each month\'s total. Hover or tap a month for its rainy days and wettest day.</p>'
                f'<div class="wxkey"><span>0</span><span class="gr" style="background:{grad}"></span><span>{_cv(rmax, "rain", 1, "mm")}</span></div>'
                + rows)
    return '<div class="wxm">' + out + '</div>'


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
    # warm: each day's average air temperature, on the same colour scale as the month-by-month bars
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
        blocks.append(('How warm', 'Each square is a day, coloured by its average air temperature on the same scale as the month-by-month bars.', key, grid(c_warm)))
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
        blocks.append(('How sticky', 'Each square is a day, coloured by its average dew point: the best single measure of how muggy the air feels.', key, grid(c_dew)))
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
        blocks.append(('How cloudy', f'Estimated from how much of a clear sky\'s sunlight reached {nm}, in the open, each day. Dashed squares had no full day of readings.', key, grid(c_cloud)))
    # gusts: arrowhead pointing the way the day's strongest gust blew
    GC = [(1.79, '#C9C7BF', 'calm', .55), (3.13, '#7DB7D2', 'light', .7), (4.47, '#0096D6', 'breezy', .85), (99, '#163E70', 'windy', 1)]   # 4 / 7 / 10 mph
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
        key = (f'<span>{head_svg("#C9C7BF", 100, 0).replace("width:100%;height:100%", "width:13px;height:13px;vertical-align:-2px;margin-right:4px;display:inline-block")}calm (under {_cv(1.79, "speed", 9, "m/s")})</span>'
               f'<span>{head_svg("#7DB7D2", 100, 0).replace("width:100%;height:100%", "width:13px;height:13px;vertical-align:-2px;margin-right:4px;display:inline-block")}light</span>'
               f'<span>{head_svg("#0096D6", 100, 0).replace("width:100%;height:100%", "width:13px;height:13px;vertical-align:-2px;margin-right:4px;display:inline-block")}breezy (over {_cv(3.13, "speed", 9, "m/s")})</span>'
               f'<span>{head_svg("#163E70", 100, 0).replace("width:100%;height:100%", "width:13px;height:13px;vertical-align:-2px;margin-right:4px;display:inline-block")}windy (over {_cv(4.47, "speed", 9, "m/s")})</span>')
        blocks.append(('How gusty', 'One arrowhead per day, pointing the way that day\'s strongest gust blew; the darker and bigger, the stronger the gust.', key, grid(c_gust)))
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
        blocks.append(('How wet', 'Each dot is a day\'s rain, sized by how much fell; tiny grey dots are dry days.', '', grid(c_rain)))
    if not blocks:
        return ''
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(n)}</button>' for i, (n, *_r) in enumerate(blocks))
    body = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}"><p class="wxq">{q}</p>' + (f'<div class="wxkey">{k}</div>' if k else '') + f'{g}</div>'
                   for i, (_, q, k, g) in enumerate(blocks))
    return CSS + f'<div class="mpick" id="mp-days"><div class="mpills-b">{pills}</div>{body}</div>'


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
             f'On an ordinary day lately the woods are coldest around {_hour(int(hr.idxmin()))} and warmest around {_hour(int(hr.idxmax()))}, '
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
        card(f'{sunny} of {n} days mostly sunny',
             f'Cloud cover estimated from {html.escape(bc.CFG["open_sky"].get("name", "a nearby station"))}. On a typical day about {fl:.0f}% of a clear sky\'s sunlight '
             'gets through the clouds and the trees to the forest floor.')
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
             f'That\'s a typical day\'s strongest gust. The trees shelter the station, so the steady wind is only about {_cv(wind, "speed", 1, "m/s")}'
             + (f'; the stronger gusts come mostly from the {frm[len(", most often from the "):]}.' if frm else '.'))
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
    """What was going on during a record day, told from the woods' own sensors plus the open-sky sunshine."""
    t = pd.Timestamp(t)
    day = t.normalize()
    W = dfl.loc[day:day + pd.Timedelta('23h59min')]
    P = dfl.loc[day - pd.Timedelta('1D'):day - pd.Timedelta('1s')]
    sun = sunshine(D)
    cc = lambda d: sun.get(d, np.nan)  # noqa: E731
    at = lambda c: dfl[c].asof(t) if c in dfl and dfl[c].notna().any() else np.nan  # noqa: E731
    fin = lambda x: x is not None and np.isfinite(x)  # noqa: E731
    hm = f'{t:%-I:%M %p}'
    bare = t.month in (11, 12, 1, 2, 3, 4) or (t.month == 5 and t.day < 20)     # before the leaves are fully out
    out = [Safe({'air_temp_c_max': f'Peaked at {hm}.', 'air_temp_c_min': f'Bottomed out at {hm}' + (', just before sunrise.' if 4 <= t.hour < 8 else '.'),
                 'gust_ms_max': f'Hit at {hm}.'}.get(key, f'{hm}.'))]
    if key == 'air_temp_c_max':
        s = cc(day)
        if fin(s):
            out.append(Safe(f'Sunny: about {s:.0f}% of a clear day\'s sunlight reached Ram Island.' if s >= 70 else
                            f'Hazy or partly cloudy ({s:.0f}% of a clear day\'s sunlight), yet it still got this hot.'))
        hot = D['tmax'].loc[:day].iloc[::-1]
        run = int((hot >= hot.iloc[0] - 5).cumprod().sum()) if len(hot) else 0
        if run >= 2:
            out.append(Safe(f'Day {run} of a hot spell: each day since topped {_cv(hot.iloc[:run].min(), "temp", 0, "°C")}.'))
        dp = at('dewpt_c')
        if fin(dp):
            out.append(Safe(f'Dew point {_cv(dp, "temp", 0, "°C")}: ' + ('muggy air.' if dp >= 18.3 else 'not muggy.' if dp >= 15.56 else 'dry air, which heats up quickly in the sun.')))
        if bare:
            out.append(Safe('The leaves weren\'t fully out yet, so more sunshine reached the forest floor.'))
        if 'soil_t_4' in W and W['soil_t_4'].notna().any():
            out.append(Safe(f'The soil 4 cm down warmed to {_cv(W["soil_t_4"].max(), "temp", 0, "°C")} under the trees.'))
    elif key == 'air_temp_c_min':
        ws = W.loc[t - pd.Timedelta('2h'):t, 'wind_ms'].mean() if 'wind_ms' in W else np.nan
        if fin(ws):
            out.append(Safe('Almost no wind, so the coldest air pooled on the forest floor.' if ws < 0.5 else f'A breeze of about {_cv(ws, "speed", 0, "m/s")} kept stirring the air.'))
        s = cc(day - pd.Timedelta('1D'))
        if fin(s) and s >= 70:
            out.append(Safe('Clear skies the day before: with no clouds overhead, warmth escaped fast overnight.'))
        dp = at('dewpt_c')
        if fin(dp):
            out.append(Safe(f'Dry air (dew point {_cv(dp, "temp", 0, "°C")}) let the temperature drop further.' if dp < -5 else f'Dew point {_cv(dp, "temp", 0, "°C")}.'))
        if 'soil_t_4' in W and W['soil_t_4'].notna().any():
            out.append(Safe(f'The soil 4 cm down stayed at {_cv(W["soil_t_4"].asof(t) if t in W.index or True else np.nan, "temp", 0, "°C")}, much warmer than the air.'))
    elif key == 'rain_mm_sum':
        r = W['rain_mm'] if 'rain_mm' in W else pd.Series(dtype=float)
        wet = r[r > 0]
        if len(wet):
            hrs = (wet.index.max() - wet.index.min()).total_seconds() / 3600
            peak = r.resample('1h').sum().max()
            out[0] = Safe(f'Rain from {wet.index.min():%-I %p} to {wet.index.max():%-I %p} (about {max(hrs, 1):.0f} hours).')
            out.append(Safe(f'Heaviest hour: {_cv(peak, "rain", 1, "mm")}.'))
        if 'soil_moist_15' in dfl:
            b4 = P['soil_moist_15'].dropna()
            af = W['soil_moist_15'].dropna()
            if len(b4) and len(af):
                out.append(Safe(f'The top 15 cm of soil went from {b4.iloc[-1]:.0f}% to {af.max():.0f}% water.'))
        prev = D['rain'].loc[:day - pd.Timedelta('1D')]
        wetdays = prev[prev >= 1]
        if len(wetdays):
            gap = (day - wetdays.index[-1]).days - 1
            if gap >= 4:
                out.append(Safe(f'It came after {gap} days without real rain, onto dry ground.'))
        g = W['gust_ms'].max() if 'gust_ms' in W else np.nan
        if fin(g) and g >= 4.47:
            out.append(Safe(f'Gusts up to {_cv(g, "speed", 0, "m/s")}: a storm, not just a shower.'))
        s = cc(day)
        if fin(s) and s < 30:
            out.append(Safe('Overcast all day.'))
    elif key == 'gust_ms_max':
        wd = at('wind_dir')
        if fin(wd):
            out[0] = Safe(out[0][:-1] + f', from the {WORDS[int(round(wd / 22.5)) % 16]}.')
        a = dfl['air_temp_c'] if 'air_temp_c' in dfl else None
        if a is not None:
            b, f = a.loc[t - pd.Timedelta('3h'):t].mean(), a.loc[t:t + pd.Timedelta('3h')].mean()
            if fin(b) and fin(f) and b - f >= 2:
                out.append(Safe(f'The air cooled {_cv(b - f, "dtemp", 0, "°C")} in the hours around it: a cold front passing through.'))
        if bare:
            out.append(Safe('The branches were bare, letting more wind through the woods.'))
        r = W['rain_mm'].sum() if 'rain_mm' in W else np.nan
        if fin(r) and r >= 2.5:
            out.append(Safe(f'{_cv(r, "rain", 1, "mm")} of rain fell that day.'))
        out.append(Safe('Gusts this strong are rare here: the trees block most of the wind.'))
    return out[:4]
