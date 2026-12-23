"""
envfull.py — the salt marsh and pond stations laid out like the weather stations (turn on with "env_full" in site.json):
  overview    : a typical day lately (the records stay in big events)
  full record : every day (a picker of questions) and month by month (one row per month)
  big events  : what was going on, told from the station's own sensors plus Ram Island and the Portland tide gauge
Numbers carry unit-switching spans (theme.uv), so they follow the page's imperial / metric switch.
"""
from __future__ import annotations

import html
import re

import numpy as np
import pandas as pd

import core as bc
import theme
import wxfull

SEQ = ['#E6F3F8', '#BFE0EC', '#7DB7D2', '#3FA9D8', '#0096D6', '#0B6AA8', '#163E70']
TEMP = ['#163E70', '#0096D6', '#7DB7D2', '#FCE6B6', '#F79026', '#F26649']
TEAL = ['#E0F2F3', '#7FCACE', '#0097A0', '#00666C']
GREEN = ['#F1F5D8', '#C4D82E', '#2E9B80', '#1E5F4F']
LAB = {'len': 'm', 'temp': '°C', 'dtemp': '°C', 'rain': 'mm', 'speed': 'm/s', 'pres': 'hPa'}


def tokens(s):
    """{conv:value:d(:du)} → a unit-switching span (values in metric); plain numbers otherwise."""
    def rep(m):
        c, v, d, du = m.group(1), float(m.group(2)), int(m.group(3)), m.group(4)
        du = int(du) if du else d
        if c not in LAB:
            return f'{v:.{d}f}'
        return theme.uv(v, c, d, du, f'{v:.{d}f} {LAB[c]}')
    return re.sub(r'\{(\w+):([-\d.]+):(\d):?(\d)?\}', rep, s)


# what each measurement is, for these pages: (name, conv for units, decimals metric, decimals US, colour ramp, plain unit)
VAR = {'water_level_m': ('Water level', 'len', 2, 1, SEQ[1:], ''), 'water_temp_c': ('Water temperature', 'temp', 1, 0, TEMP, ''),
       'air_temp_c': ('Air temperature', 'temp', 1, 0, TEMP, ''), 'do_mgl': ('Dissolved oxygen', None, 1, 1, GREEN, 'mg/L'),
       'sal_psu': ('Salinity', None, 1, 1, TEAL, 'PSU'), 'rain_mm': ('Rain', 'rain', 0, 2, SEQ[1:], '')}


def val(v, key, d=None, du=None):
    name, conv, dm, dus, _, unit = VAR[key]
    d = dm if d is None else d
    du = dus if du is None else du
    if conv:
        return f'{{{conv}:{v:.4f}:{d}:{du}}}'
    return f'{v:.{d}f} {unit}'


def daily_table(df):
    L = bc.naive(df)
    g = L.resample('1D')
    D = pd.DataFrame(index=g.size().index)
    for k in VAR:
        if k not in L or not L[k].notna().any():
            continue
        if k == 'rain_mm':
            D['rain_mm'] = g[k].sum(min_count=1)
        else:
            D[k], D[k + '_min'], D[k + '_max'] = g[k].mean(), g[k].min(), g[k].max()
    if 'water_level_m' in D:
        n = g['water_level_m'].count()
        D['tide_range'] = (D['water_level_m_max'] - D['water_level_m_min']).where(n >= 0.9 * n.max())   # full days only
    D.index = pd.to_datetime(D.index)
    return D.dropna(how='all')


def _grid(D, cell):
    months = sorted({p for p in D.index.to_period('M')})[::-1]
    head = '<div class="wxdays"><span></span>' + ''.join(f'<span>{i}</span>' for i in range(1, 32)) + '</div>'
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


def every_day(D, kind):
    if not len(D):
        return ''
    get = lambda t, k: D.loc[t, k] if t in D.index and k in D and D.loc[t, k] == D.loc[t, k] else np.nan  # noqa: E731
    blocks = []

    def colour_block(title, note, key, col, ramp, word):
        if col not in D or not D[col].notna().any():
            return
        lo, hi = float(D[col].quantile(.01)), float(D[col].quantile(.99))

        def cell(t, d):
            v = get(t, col)
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            tt = html.escape(f'{d}: {word} {val(v, key)}')
            return f'<span class="c" style="background:{theme.ramp_at(ramp, (v - lo) / ((hi - lo) or 1))}" data-uvt="{tt}"></span>'
        k = (f'<span>{tokens(val(lo, key))}</span><span class="gr" style="background:linear-gradient(90deg,{",".join(ramp)})"></span>'
             f'<span>{tokens(val(hi, key))}</span>')
        blocks.append((title, note, k, _grid(D, cell)))
    if kind == 'marsh':
        colour_block('How high', "Each day's highest water on the marsh, relative to the sensor's reference level.", 'water_level_m', 'water_level_m_max', SEQ[1:], 'highest water')
        colour_block('Tide range', 'How far the water rose and fell that day.', 'water_level_m', 'tide_range', SEQ[1:], 'rose and fell')
        colour_block('Water temperature', 'Daily average. At low tide the marsh can drain, and the sensor then reads the air.', 'water_temp_c', 'water_temp_c', TEMP, 'average')
        colour_block('Air temperature', 'Daily average air temperature.', 'air_temp_c', 'air_temp_c', TEMP, 'average')
    else:
        colour_block('Oxygen', 'Daily average dissolved oxygen.', 'do_mgl', 'do_mgl', GREEN, 'average')
        colour_block('Salinity', 'Daily average saltiness of the pond water.', 'sal_psu', 'sal_psu', TEAL, 'average')
        colour_block('Water temperature', 'Daily average.', 'water_temp_c', 'water_temp_c', TEMP, 'average')
        colour_block('Water level', 'Daily average water level, relative to the sensor.', 'water_level_m', 'water_level_m', SEQ[1:], 'average')
        if 'rain_mm' in D and D['rain_mm'].notna().any():
            rmax = float(D['rain_mm'].max()) or 1

            def c_rain(t, d):
                v = get(t, 'rain_mm')
                if not np.isfinite(v):
                    return '<span class="c x"></span>'
                if v < 0.3:
                    return f'<span class="c" title="{d}: dry"><i style="display:block;border-radius:50%;width:3px;height:3px;background:#D6D4CC"></i></span>'
                s = max(18, np.sqrt(v / rmax) * 100)
                return (f'<span class="c" data-uvt="{html.escape(d + ": " + val(v, "rain_mm", 1, 2))}"><i style="display:block;border-radius:50%;'
                        f'width:{s:.0f}%;height:{s:.0f}%;background:#0096D6"></i></span>')
            blocks.append(('Rain', 'Daily rain; tiny grey dots are dry days.', '', _grid(D, c_rain)))
    if not blocks:
        return ''
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(n)}</button>' for i, (n, *_r) in enumerate(blocks))
    body = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}"><p class="wxq">{q}</p>' + (f'<div class="wxkey">{k}</div>' if k else '') + f'{g}</div>'
                   for i, (_, q, k, g) in enumerate(blocks))
    return wxfull.CSS + f'<div class="mpick" id="mp-days" style="margin-top:18px"><div class="mpills-b">{pills}</div>{body}</div>'


def month_by_month(D):
    months = sorted({p for p in D.index.to_period('M')})[::-1]
    lab = lambda p: p.strftime('%b %Y')  # noqa: E731
    out = wxfull.CSS
    for key in ('water_level_m', 'water_temp_c', 'air_temp_c', 'do_mgl', 'sal_psu'):
        if key not in D or not D[key].notna().any():
            continue
        name, conv, dm, dus, ramp, unit = VAR[key]
        rows_ = [(p, D.loc[D.index.to_period('M') == p]) for p in months]
        rows_ = [(p, g) for p, g in rows_ if g[key].notna().any()]
        lo, hi = float(min(g[key + '_min'].min() for _, g in rows_)), float(max(g[key + '_max'].max() for _, g in rows_))
        span = (hi - lo) or 1
        pos = lambda x: max(0.0, min(100.0, (x - lo) / span * 100))  # noqa: E731
        grad = f'linear-gradient(90deg,{",".join(ramp)})'
        r = ''
        for p, g in rows_:
            a, b = pos(g[key + '_min'].min()), max(pos(g[key + '_max'].max()), pos(g[key + '_min'].min()) + .8)
            av = g[key].mean()
            bar = (f'<i class="g" style="left:0;width:100%;background:{grad};clip-path:inset(0 {100 - b:.1f}% 0 {a:.1f}% round 3px)"></i>'
                   f'<b style="left:{pos(av):.1f}%;background:{theme.ramp_at(ramp, pos(av) / 100)}"></b>')
            tip = f'{int(g[key].notna().sum())} days · low {val(g[key + "_min"].min(), key)} · high {val(g[key + "_max"].max(), key)}'
            r += (f'<div class="mrow mc" tabindex="0"><span class="mm">{lab(p)}</span><span class="mbar mg">{bar}</span>'
                  f'<span class="mt"><b>{tokens(val(av, key))}</b><small>average</small></span><span class="mtip">{tokens(tip)}</span></div>')
        out += (f'<p class="wxsub">{name}</p><p class="wxq">Lowest to highest reading, with the monthly average.</p>'
                f'<div class="wxkey"><span>{tokens(val(lo, key))}</span><span class="gr" style="background:{grad}"></span><span>{tokens(val(hi, key))}</span>'
                f'<span><span class="dt" style="background:{theme.ramp_at(ramp, .6)}"></span>average</span></div>' + r)
    if 'tide_range' in D and D['tide_range'].notna().any() and 'do_mgl' not in D:
        rows_ = [(p, D['tide_range'][D.index.to_period('M') == p].dropna()) for p in months]
        rows_ = [(p, g) for p, g in rows_ if len(g)]
        lo, hi = float(min(g.min() for _, g in rows_)), float(max(g.max() for _, g in rows_))
        span = (hi - lo) or 1
        pos = lambda x: max(0.0, min(100.0, (x - lo) / span * 100))  # noqa: E731
        ramp = SEQ[1:]
        grad = f'linear-gradient(90deg,{",".join(ramp)})'
        r = ''
        for p, g in rows_:
            a_, b_ = pos(g.min()), max(pos(g.max()), pos(g.min()) + .8)
            av = g.mean()
            bar = (f'<i class="g" style="left:0;width:100%;background:{grad};clip-path:inset(0 {100 - b_:.1f}% 0 {a_:.1f}% round 3px)"></i>'
                   f'<b style="left:{pos(av):.1f}%;background:{theme.ramp_at(ramp, pos(av) / 100)}"></b>')
            tip = f'{len(g)} full days · smallest {val(g.min(), "water_level_m")} · biggest {val(g.max(), "water_level_m")}'
            r += (f'<div class="mrow mc" tabindex="0"><span class="mm">{lab(p)}</span><span class="mbar mg">{bar}</span>'
                  f'<span class="mt"><b>{tokens(val(av, "water_level_m"))}</b><small>average</small></span><span class="mtip">{tokens(tip)}</span></div>')
        out += ('<p class="wxsub">Tide range</p><p class="wxq">Smallest to biggest daily rise and fall of the tide, with the monthly average.</p>'
                f'<div class="wxkey"><span>{tokens(val(lo, "water_level_m"))}</span><span class="gr" style="background:{grad}"></span><span>{tokens(val(hi, "water_level_m"))}</span>'
                f'<span><span class="dt" style="background:{theme.ramp_at(ramp, .6)}"></span>average</span></div>' + r)
    if 'rain_mm' in D and D['rain_mm'].notna().any():
        tot = [(p, float(D['rain_mm'][D.index.to_period('M') == p].sum())) for p in months]
        rmax = max(v for _, v in tot) or 1
        grad = f'linear-gradient(90deg,{",".join(SEQ[1:])})'
        r = ''.join(f'<div class="mrow mc" tabindex="0"><span class="mm">{lab(p)}</span><span class="mbar mg"><i class="g" style="left:0;width:100%;background:{grad};'
                    f'clip-path:inset(0 {100 - max(v / rmax * 100, .8):.1f}% 0 0 round 4px)"></i></span><span class="mt"><b>{tokens(val(v, "rain_mm", 0, 2))}</b></span></div>'
                    for p, v in tot)
        out += ('<p class="wxsub">Rain</p><p class="wxq">Monthly total.</p>'
                f'<div class="wxkey"><span>0</span><span class="gr" style="background:{grad}"></span><span>{tokens(val(rmax, "rain_mm", 0, 2))}</span></div>' + r)
    return '<div class="wxm">' + theme.pillify('mm', out) + '</div>'


def typical(df, D, kind, days=30):
    end = D.index.max()
    R = D[D.index > end - pd.Timedelta(days=days)]
    L = bc.naive(df)
    L = L[L.index > L.index.max() - pd.Timedelta(days=days)]
    cards = []

    def card(h, t):
        cards.append(f'<div class="card insight"><div class="i-emoji"></div><div><h4>{tokens(h)}</h4><p>{tokens(t)}</p></div></div>')
    if kind == 'marsh' and 'tide_range' in R and R['tide_range'].notna().any():
        card(f'The tide rose and fell about {val(R["tide_range"].median(), "water_level_m")} a day',
             f'From {val(R["water_level_m_min"].median(), "water_level_m")} to {val(R["water_level_m_max"].median(), "water_level_m")} on a typical day, '
             'relative to the sensor\'s reference level.')
    if kind == 'marsh' and 'water_temp_c' in R and 'air_temp_c' in R:
        card(f'Water about {val(R["water_temp_c"].mean(), "water_temp_c", 0, 0)}, air about {val(R["air_temp_c"].mean(), "air_temp_c", 0, 0)}',
             f'The water swung {val(R["water_temp_c_max"].mean() - R["water_temp_c_min"].mean(), "water_temp_c", 0, 0).replace("temp", "dtemp")} in a typical day, '
             f'the air {val(R["air_temp_c_max"].mean() - R["air_temp_c_min"].mean(), "air_temp_c", 0, 0).replace("temp", "dtemp")}.')
    if kind == 'pond':
        if 'do_mgl' in R and R['do_mgl'].notna().any():
            card(f'Oxygen about {R["do_mgl"].mean():.1f} mg/L', f'Between {R["do_mgl_min"].min():.1f} and {R["do_mgl_max"].max():.1f} mg/L over the month.')
        if 'sal_psu' in R and R['sal_psu'].notna().any():
            card(f'Salinity about {R["sal_psu"].mean():.1f} PSU', 'Brackish: about a third as salty as the ocean, which runs near 31 PSU here.')
        if 'water_temp_c' in R and R['water_temp_c'].notna().any():
            card(f'Water about {val(R["water_temp_c"].mean(), "water_temp_c", 0, 0)}',
                 f'From {val(R["water_temp_c_min"].min(), "water_temp_c", 0, 0)} to {val(R["water_temp_c_max"].max(), "water_temp_c", 0, 0)} over the month.')
        if 'rain_mm' in R and R['rain_mm'].notna().any():
            wet = R['rain_mm'][R['rain_mm'] >= 1]
            card(f'Rain on {len(wet)} of the last {int(R["rain_mm"].notna().sum())} days',
                 f'A typical rainy day brought about {val(wet.median(), "rain_mm", 0, 2)}.' if len(wet) else 'No measurable rain lately.')
    return ''.join(cards)


def reasons(key, t, dfl, D):
    """What was going on during a record day, from the station's own sensors, Ram Island sunshine, and the Portland tide gauge."""
    import why as wy   # sonde/why.py (Portland tide, rain at Ram Island)
    t = pd.Timestamp(t)
    day = t.normalize()
    W = dfl.loc[day:day + pd.Timedelta('23h59min')]
    at = lambda c: dfl[c].asof(t) if c in dfl and dfl[c].notna().any() else np.nan  # noqa: E731
    fin = lambda x: x is not None and x == x  # noqa: E731
    hm = f'{t:%-I:%M %p}'
    out = []
    pond = 'do_mgl' in dfl
    if key == 'water_level_m_max' and pond:
        out.append(wxfull.Safe(f'Highest at {hm}.'))
        rain = wy._rain3(day)
        if rain and rain[0] >= .1:
            out.append(wxfull.Safe(f'{rain[0]:.2f} in of rain in the 3 days before filled the pond.'))
        sg = wy._surge(day)
        if sg and sg[0] >= .8:
            out.append(wxfull.Safe(f'A storm pushed the sea {sg[0]:.1f} ft above the predicted tide that day, which can spill over into the pond.'))
    elif key == 'water_level_m_max':
        out.append(wxfull.Safe(f'At {hm}, at high tide.'))
        sg = wy._surge(day)
        if sg:
            out.append(wxfull.Safe(f'Portland predicted a {sg[1]:.1f} ft high tide' + (', one of the highest of the month' if sg[1] >= 11 else '')
                                   + (f', and wind and low pressure added {sg[0]:.1f} ft more.' if sg[0] >= .4 else '.')))
        rain = wy._rain3(day)
        if rain and rain[0] >= .25:
            out.append(wxfull.Safe(f'{rain[0]:.2f} in of rain in the 3 days before.'))
    elif key in ('air_temp_c_max', 'water_temp_c_max'):
        out.append(wxfull.Safe(f'Peaked at {hm}.'))
        if key == 'water_temp_c_max' and 'water_level_m' in dfl:
            lvl, lo = at('water_level_m'), W['water_level_m'].min()
            if fin(lvl) and fin(lo) and lvl <= lo + 0.25 * (W['water_level_m'].max() - lo):
                out.append(wxfull.Safe('Near low tide on a hot afternoon: the marsh had drained, so the shallow water left behind heated up fast.'))
        a = W['air_temp_c'].max() if 'air_temp_c' in W else np.nan
        if key == 'water_temp_c_max' and fin(a):
            out.append(wxfull.Safe(f'The air reached {a * 9 / 5 + 32:.0f} °F.'))
        elif key == 'water_temp_c_max':
            ar = wy._air(day, 'max')
            if ar:
                out.append(wxfull.Safe(f'The air reached {ar[0]:.0f} °F {ar[1]}.'))
            hot = D['water_temp_c_max'].loc[:day].iloc[::-1] if 'water_temp_c_max' in D else pd.Series(dtype=float)
            run = int((hot >= hot.iloc[0] - 1).cumprod().sum()) if len(hot) else 0
            if run >= 3:
                out.append(wxfull.Safe(f'Day {run} of a warm spell: the pond had been building heat for days.'))
        dp = at('dewpt_c')
        if key == 'air_temp_c_max' and fin(dp):
            out.append(wxfull.Safe(f'Dew point {dp * 9 / 5 + 32:.0f} °F: ' + ('muggy air.' if dp >= 18.3 else 'not muggy.' if dp >= 15.56 else 'dry air, which heats up quickly in the sun.')))
    elif key == 'air_temp_c_min':
        out.append(wxfull.Safe(f'Bottomed out at {hm}' + (', just before sunrise.' if 4 <= t.hour < 8 else '.')))
        dp = at('dewpt_c')
        if fin(dp) and dp < -5:
            out.append(wxfull.Safe(f'Dry air (dew point {dp * 9 / 5 + 32:.0f} °F) let the temperature drop further.'))
        p = at('pres_kpa')
        if fin(p) and p * 10 > 1025:
            out.append(wxfull.Safe(f'High pressure ({p * 10:.0f} hPa): clear, calm air that cools fast overnight.'))
    elif key == 'do_mgl_min':
        out.append(wxfull.Safe(f'Lowest at {hm}' + (': at night, plants and algae use oxygen instead of making it.' if t.hour < 8 or t.hour >= 21 else '.')))
        w = at('water_temp_c')
        if fin(w):
            out.append(wxfull.Safe(f'The water was {w * 9 / 5 + 32:.0f} °F; warm water holds less oxygen.'))
    elif key == 'rain_mm_sum':
        r = W['rain_mm'] if 'rain_mm' in W else pd.Series(dtype=float)
        wet = r[r > 0]
        if len(wet):
            out.append(wxfull.Safe(f'Rain from {wet.index.min():%-I %p} to {wet.index.max():%-I %p}.'))
            out.append(wxfull.Safe(f'Heaviest hour: {r.resample("1h").sum().max() / 25.4:.2f} in.'))
        if 'sal_psu' in dfl:
            b, a = dfl['sal_psu'].asof(day), dfl['sal_psu'].loc[day:day + pd.Timedelta('2D')].min()
            if fin(b) and fin(a) and b - a >= 0.3:
                out.append(wxfull.Safe(f'The pond freshened from {b:.1f} to {a:.1f} PSU over the next two days.'))
    elif key == 'sal_psu_min':
        out.append(wxfull.Safe(f'The freshest reading came at {hm}.'))
        rain = wy._rain3(day)
        if rain and rain[0] >= .1:
            out.append(wxfull.Safe(f'{rain[0]:.2f} in of rain in the 3 days before washed fresh water in.'))
        lv = at('water_level_m')
        if fin(lv) and 'water_level_m' in D and D['water_level_m'].notna().any():
            out.append(wxfull.Safe('The pond was ' + ('higher' if lv > D['water_level_m'].median() else 'lower') + ' than usual.'))
    elif key == 'sal_psu_max':
        out.append(wxfull.Safe(f'The saltiest reading came at {hm}.'))
        if 'rain_mm' in D and day - pd.Timedelta('14D') >= D.index.min():
            r14 = D['rain_mm'].loc[day - pd.Timedelta('14D'):day].sum()
            out.append(wxfull.Safe(f'Only {r14 / 25.4:.2f} in of rain in the two weeks before: little fresh water coming in.' if r14 < 25 else
                                   f'{r14 / 25.4:.2f} in of rain in the two weeks before.'))
    elif key == 'water_level_m_min':
        out.append(wxfull.Safe(f'Lowest at {hm}.'))
        if 'rain_mm' in D and day - pd.Timedelta('14D') >= D.index.min():
            r14 = D['rain_mm'].loc[day - pd.Timedelta('14D'):day].sum()
            out.append(wxfull.Safe(f'{r14 / 25.4:.2f} in of rain in the two weeks before.'))
    elif key == 'tide_range_max':
        sg = wy._surge(day)
        if sg:
            out.append(wxfull.Safe(f'Portland predicted a {sg[1]:.1f} ft high tide that day' + (', one of the highest of the month.' if sg[1] >= 11 else '.')))
        ph = moon_phase(day)
        if ph[1] <= 3:
            when = 'on the day of' if ph[1] == 0 else f'{ph[1]} day{"s" if ph[1] > 1 else ""} {ph[2]}'
            out.append(wxfull.Safe(f'A spring tide, {when} the {ph[0]} moon: the sun and moon pull together, so high tides run higher and low tides lower.'))
    return out[:4]


SYN = 29.530588853
NEW0 = pd.Timestamp('2000-01-06 18:14')    # a known new moon (UTC)


def moon_phase(day):
    """('new' or 'full', days since it) for the nearer of the last new or full moon."""
    age = ((pd.Timestamp(day) + pd.Timedelta('12h') - NEW0) / pd.Timedelta(days=1)) % SYN
    cands = [('new', age, 'after'), ('new', SYN - age, 'before'), ('full', abs(age - SYN / 2), 'after' if age >= SYN / 2 else 'before')]
    n, d, w = min(cands, key=lambda c: c[1])
    return n, int(round(d)), w


def moons(start, end):
    out, k = [], int(((pd.Timestamp(start) - NEW0) / pd.Timedelta(days=1)) // SYN) - 1
    while True:
        for off, lab in ((0, 'new'), (SYN / 2, 'full')):
            t = NEW0 + pd.Timedelta(days=k * SYN + off)
            if pd.Timestamp(start) <= t <= pd.Timestamp(end):
                out.append((t, lab))
        if NEW0 + pd.Timedelta(days=k * SYN) > pd.Timestamp(end):
            return out
        k += 1


def spring_neap(df):
    """Each day's highest water on the marsh with new and full moons marked (plotly figure in metres; the page converts)."""
    if 'water_level_m' not in df:
        return None
    L = bc.naive(df['water_level_m']).dropna()
    hw = L.resample('1D').max()[L.resample('1D').count() >= 200]
    if len(hw) < 30:
        return None
    mm = moons(hw.index.min(), hw.index.max())
    return dict(data=[dict(type='scatter', mode='lines', x=[t.strftime('%Y-%m-%d') for t in hw.index], y=[round(float(v), 3) for v in hw], meta='len',
                           line=dict(color='#2E9B80', width=1.8), hovertemplate='%{x|%b %-d}: highest water %{y:.1f} LUNIT<extra></extra>')],
                layout=dict(height=340, margin=dict(l=60, r=20, t=30, b=40), showlegend=False, hovermode='closest',
                            xaxis=dict(type='date'), yaxis=dict(title='highest water that day (LUNIT)'),
                            shapes=[dict(type='line', x0=t.strftime('%Y-%m-%d %H:%M'), x1=t.strftime('%Y-%m-%d %H:%M'), y0=0, y1=1, yref='paper',
                                         line=dict(color='#E8A80C' if lab == 'full' else '#231F20', width=1, dash='dot')) for t, lab in mm],
                            annotations=[dict(x=1, y=1, xref='paper', yref='paper', xanchor='right', yanchor='bottom', showarrow=False,
                                              text='<span style="color:#231F20">┆</span> new moon   <span style="color:#E8A80C">┆</span> full moon')]))


SOURCES = 'What was going on, from this station\'s own sensors, UNE Ram Island weather, and the NOAA Portland tide gauge.'


SEASON = [('winter', (12, 1, 2), '#163E70'), ('spring', (3, 4, 5), '#6A9F2A'), ('summer', (6, 7, 8), '#F26649'), ('fall', (9, 10, 11), '#F7941D')]


def sal_level(df):
    """Pond: each day's salinity against its water level, coloured by season."""
    d = bc.naive(df)
    if 'sal_psu' not in d or 'water_level_m' not in d:
        return None
    D = d[['sal_psu', 'water_level_m']].resample('1D').mean().dropna()
    if len(D) < 60:
        return None
    tr = []
    for nm, ms, col in SEASON:
        s = D[D.index.month.isin(ms)]
        if len(s):
            tr.append(dict(type='scatter', mode='markers', name=nm, x=[round(float(v), 2) for v in s['sal_psu']], y=[round(float(v), 3) for v in s['water_level_m']],
                           text=[f'{t:%b %-d, %Y}' for t in s.index], meta='len', marker=dict(color=col, size=7, opacity=.75),
                           hovertemplate='%{text}: %{x:.1f} PSU, %{y:.2f} LUNIT<extra></extra>'))
    return dict(data=tr, layout=dict(height=360, margin=dict(l=60, r=20, t=40, b=45), hovermode='closest', legend=dict(orientation='h', y=1.12, x=0),
                                     xaxis=dict(title='Salinity (PSU)'), yaxis=dict(title='Water level that day (LUNIT)')))


def pond_air(df):
    """Pond: daily water temperature against Ram Island air temperature. Returns (fig, lag in days)."""
    import why as wy
    d = bc.naive(df)
    ri = wy._sources().get('ram')
    if 'water_temp_c' not in d or ri is None or 'ram_temperature' not in ri:
        return None, None
    w = d['water_temp_c'].resample('1D').mean()
    a = ri['ram_temperature'].resample('1D').mean()
    a.index = a.index.tz_localize(None) if a.index.tz is not None else a.index
    a = a.reindex(w.index)
    if a.notna().sum() < 60:
        return None, None
    lag = max(range(0, 15), key=lambda k: w.corr(a.shift(k)))
    x = [t.strftime('%Y-%m-%d') for t in w.index]
    cl = lambda s: [None if v != v else round(float(v), 2) for v in s]  # noqa: E731
    return dict(data=[dict(type='scatter', mode='lines', name='air (UNE Ram Island)', x=x, y=cl(a), meta='temp', line=dict(color='#BFC5CC', width=1.5),
                           hovertemplate='%{y:.1f} TUNIT<extra>air</extra>'),
                      dict(type='scatter', mode='lines', name='pond water', x=x, y=cl(w), meta='temp', line=dict(color='#0097A0', width=3),
                           hovertemplate='%{y:.1f} TUNIT<extra>pond</extra>')],
                layout=dict(height=340, margin=dict(l=60, r=20, t=40, b=40), hovermode='x unified', legend=dict(orientation='h', y=1.12, x=0),
                            xaxis=dict(type='date'), yaxis=dict(title='Daily average temperature (TUNIT)'))), lag


def pond_rain(df):
    """Pond: how much the water rose for each unit of rain, storm by storm, added up by season."""
    d = bc.naive(df)
    if 'rain_mm' not in d or 'water_level_m' not in d:
        return None, None
    lv = d['water_level_m'].resample('1h').mean()
    rd = d['rain_mm'].resample('1D').sum(min_count=1)
    ev, cur = [], []
    for t, w in (rd >= 1).items():   # a storm: wet days, ended by two dry days
        if w:
            cur.append(t)
        elif cur and (t - cur[-1]).days >= 2:
            ev.append(cur)
            cur = []
    if cur:
        ev.append(cur)
    rows = []
    for e in ev:
        a, b = e[0], e[-1] + pd.Timedelta('1D')
        tot = rd[e[0]:e[-1]].sum()
        if tot < 6:
            continue
        before, after = lv[a - pd.Timedelta('12h'):a].mean(), lv[a:b + pd.Timedelta('2D')].max()
        if before == before and after == after:
            rows.append((a, tot, (after - before) * 1000))
    if len(rows) < 8:
        return None, None
    R = pd.DataFrame(rows, columns=['t', 'rain', 'rise'])
    seas = {12: 0, 1: 0, 2: 0, 3: 1, 4: 1, 5: 1, 6: 2, 7: 2, 8: 2, 9: 3, 10: 3, 11: 3}
    R['s'] = R['t'].dt.month.map(seas)
    names = ['winter', 'spring', 'summer', 'fall']
    cols = ['#163E70', '#6A9F2A', '#F26649', '#F7941D']
    xs, ys, cs, tx = [], [], [], []
    for i in range(4):
        g = R[R['s'] == i]
        if len(g) and g['rain'].sum() > 0:
            r = float(g['rise'].sum() / g['rain'].sum())
            xs.append(f'{names[i]} ({len(g)} storm{"s" if len(g) != 1 else ""})')
            ys.append(round(r, 2))
            cs.append(cols[i])
            tx.append(f'{r:.1f}×')
    big = R.loc[R['rise'].idxmax()]
    fig = dict(data=[dict(type='bar', x=xs, y=ys, marker=dict(color=cs), text=tx, textposition='outside', cliponaxis=False,
                          hovertemplate='the pond rose %{y:.1f} times the rain<extra></extra>')],
               layout=dict(height=320, margin=dict(l=60, r=20, t=30, b=50), showlegend=False,
                           yaxis=dict(title='pond rise ÷ rain', range=[0, max(ys) * 1.2]),
                           shapes=[dict(type='line', xref='paper', x0=0, x1=1, y0=1, y1=1, line=dict(color='#999', dash='dash'))],
                           annotations=[dict(xref='paper', x=1, xanchor='right', y=1, yanchor='bottom', text='rain on the pond alone', showarrow=False, font=dict(color='#777', size=11))]))
    return fig, dict(big_day=big['t'], big_rise=float(big['rise']) / 1000, big_rain=float(big['rain']))
