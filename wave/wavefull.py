"""
wavefull.py — the wave buoy's page laid out like the weather stations (turned on per buoy with "wave_full" in site.json):
  overview      : a typical day lately (the records stay in big events)
  below surface : current speed through the tide (Portland predictions), in place of daily averages
  full record   : every day (how big, swell or chop, water temperature, current) and month by month
Numbers are written in US units and passed through theme.unitize, so they follow the page's imperial / metric switch.
"""
from __future__ import annotations

import html
import os

import numpy as np
import pandas as pd

import buoy_core as bc
import theme

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FT = 3.28084
WORDS = ['north', 'north-northeast', 'northeast', 'east-northeast', 'east', 'east-southeast', 'southeast', 'south-southeast',
         'south', 'south-southwest', 'southwest', 'west-southwest', 'west', 'west-northwest', 'northwest', 'north-northwest']
SEQ = ['#E6F3F8', '#BFE0EC', '#7DB7D2', '#3FA9D8', '#0096D6', '#0B6AA8', '#163E70']
TEMP_RAMP = ['#163E70', '#0096D6', '#7DB7D2', '#FCE6B6', '#F79026', '#F26649']


def _f(c):
    return c * 9 / 5 + 32


def _sensor_col(SS, group, pick='shallow'):
    """Hourly series of a mooring sensor group (temperature: the warmest-in-summer one, i.e. the shallowest)."""
    if not SS or not SS.get('has'):
        return None
    ser = [s for s in SS['series'] if s['group'] == group]
    if not ser:
        return None
    H = SS['hourly']
    if group == 'temp' and len(ser) > 1:
        summ = {s['col']: H[s['col']][H.index.month.isin([6, 7, 8])].mean() for s in ser}
        col = max(summ, key=lambda c: summ[c] if summ[c] == summ[c] else -99)
    else:
        col = ser[0]['col']
    return H[col]


def daily_table(bd, SS):
    w = bc.naive(bd.waves)
    g = w.resample('1D')
    D = pd.DataFrame({'hs_max': g['hs'].max(), 'hs_mean': g['hs'].mean(), 'tp': g['tp'].mean(),
                      'energy': g['power_kw_m'].mean() * 24})                      # kWh per meter of wave front, per day
    D['dir'] = g.apply(lambda x: bc.circ_mean(x['dm'].values, x['hs'].values ** 2) if len(x) else np.nan)
    t = _sensor_col(SS, 'temp')
    if t is not None:
        tl = bc.naive(t)
        D = D.join(pd.DataFrame({'t': tl.resample('1D').mean(), 'tmin': tl.resample('1D').min(), 'tmax': tl.resample('1D').max()}), how='outer')
    c = _sensor_col(SS, 'cur_speed')
    if c is not None:
        cl = bc.naive(c) * 100
        D = D.join(pd.DataFrame({'cur': cl.resample('1D').mean(), 'curmax': cl.resample('1D').max()}), how='outer')
    hh = bc.naive(bd.waves)['hs'].resample('1h').mean()
    rough = (hh >= 1).astype(float).where(hh.notna()).resample('1D').sum(min_count=12)
    D = D.join(pd.DataFrame({'rough': rough}), how='outer')
    top, bot = _tops(SS)
    if top:
        Hs = bc.naive(SS['hourly'])
        Hs = Hs[Hs.index >= Hs.index.min() + pd.Timedelta('3D')]
        D = D.join(pd.DataFrame({'dT': (Hs[top] - Hs[bot]).resample('1D').mean()}), how='outer')
    dc = [x['col'] for x in SS['series'] if x['group'] == 'do_conc'] if SS and SS.get('has') else []
    if dc:
        o = bc.naive(SS['hourly'])[dc[0]]
        o = o[o.index >= o.index.min() + pd.Timedelta('3D')]
        D = D.join(pd.DataFrame({'domin': o.resample('1D').min(), 'do': o.resample('1D').mean()}), how='outer')
    D.index = pd.to_datetime(D.index)
    return D.dropna(how='all')


def _cell(t, d, inner, style='', tt=''):
    return f'<span class="c" style="{style}"' + (f' data-uvt="{html.escape(tt)}"' if tt else '') + f'>{inner}</span>'


CSS = """<style>
.wxsub{font-size:15px;font-weight:800;margin:22px 0 2px}.wxsub:first-child{margin-top:0}.wxq{font-size:13px;color:var(--ink2);margin:0 0 6px}
.wxkey{display:flex;gap:8px 18px;flex-wrap:wrap;justify-content:center;width:fit-content;max-width:100%;margin:10px auto 14px;padding:8px 16px;background:var(--paper,#F6F5F0);border:1px solid var(--line);border-radius:10px;font-size:12.5px;font-weight:600;color:var(--ink)}
.wxkey i{display:inline-block;width:11px;height:11px;border-radius:3px;vertical-align:-1px;margin-right:5px}.wxkey .gr{display:inline-block;width:150px;height:8px;border-radius:4px;align-self:center}
.wxkey .dt{display:inline-block;width:12px;height:12px;border-radius:50%;vertical-align:-1px;margin-right:5px;border:2px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.18)}
.mrow.mc .mt small{display:block;font-size:11.5px;font-weight:400;line-height:1.2;white-space:nowrap}
.wxm .mrow.mc{grid-template-columns:96px minmax(0,1fr) 118px}.wxm .mrow.mc .mtip{left:96px}
@media (max-width:640px){.wxm .mrow.mc{grid-template-columns:64px minmax(0,1fr) 72px;gap:8px}.wxm .mrow.mc .mm{font-size:12.5px}.wxm .mrow.mc .mtip{left:0}}
.wxcal{display:grid;grid-template-columns:44px repeat(31,minmax(0,1fr));gap:3px;align-items:center;margin-bottom:3px;font-size:13px}
.wxcal .m{font-weight:700}.wxcal .c{aspect-ratio:1;border-radius:3px;display:flex;align-items:center;justify-content:center}.wxcal .c.x{border:1px dashed var(--line)}
.wxcal .c svg{display:block}.wxdays{display:grid;grid-template-columns:44px repeat(31,minmax(0,1fr));gap:3px;font-size:10.5px;color:var(--ink2);margin-bottom:4px}.wxdays span{text-align:center}
@media (max-width:640px){.wxcal,.wxdays{grid-template-columns:32px repeat(31,minmax(0,1fr));gap:1.5px;font-size:11px}.wxdays span:not(:nth-child(5n+2)){visibility:hidden}}
.wxstats{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 10px}.wxstats>div{background:var(--paper,#F6F5F0);border-radius:12px;padding:10px 14px;min-width:170px;flex:1}
.wxstats b{display:block;font-size:24px;font-weight:800;line-height:1.15}.wxstats>div>span{font-size:12.5px;color:var(--ink2)}.wxstats b span{font-size:inherit;color:inherit}
</style>"""


def every_day(D):
    """Month-by-day grid with a picker: how big, swell or chop, water temperature, current."""
    if not len(D):
        return ''
    months = sorted({p for p in D.index.to_period('M')})[::-1]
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

    val = lambda t, k: D.loc[t, k] if t in D.index and k in D and D.loc[t, k] == D.loc[t, k] else np.nan  # noqa: E731
    blocks = []
    # how big: the day's biggest significant wave height
    HB = [(0.5, SEQ[0], 'calm'), (1.0, SEQ[2], 'small'), (2.0, SEQ[4], 'rough'), (3.0, SEQ[5], 'big'), (99, SEQ[6], 'storm-size')]
    if D['hs_max'].notna().any():
        def c_big(t, d):
            v = val(t, 'hs_max')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            c = next(x for x in HB if v < x[0])
            return _cell(t, d, '', f'background:{c[1]}', f'{d}: waves up to {{len:{v:.3f}:2:1}}')
        key = ''.join(f'<span><i style="background:{c}"></i>{n}' + (f' (under {{len:{u}:1:1}})' if u < 99 else '') + '</span>' for u, c, n in HB)
        blocks.append(('How big', "Each day's biggest waves (significant height).", key, grid(c_big)))
    # swell or chop: arrowhead toward where the waves were heading, colored by the time between crests
    PB = [(6, '#BFE0EC', 'wind chop (under 6 s)', .6), (9, '#0096D6', 'mixed (6–9 s)', .75), (12, '#163E70', 'swell (9–12 s)', .9), (99, '#675894', 'long swell (12 s+)', 1)]
    if D['tp'].notna().any():
        head_svg = lambda col, sz, rot: (f'<svg viewBox="-10 -10 20 20" style="width:{sz}%;height:{sz}%;transform:rotate({rot}deg)">'  # noqa: E731
                                         f'<path d="M0 -8 L7 7 L0 3 L-7 7 Z" fill="{col}"/></svg>')

        def c_tp(t, d):
            v, dr = val(t, 'tp'), val(t, 'dir')
            if not np.isfinite(v):
                return '<span></span>'
            c = next(x for x in PB if v < x[0])
            frm = f' from the {WORDS[int(round(dr / 22.5)) % 16]}' if np.isfinite(dr) else ''
            return _cell(t, d, head_svg(c[1], round(c[3] * 90), round(((dr if np.isfinite(dr) else 0) + 180) % 360)), 'background:transparent',
                         f'{d}: a wave every {v:.0f} seconds{frm}')
        sw = lambda c: head_svg(c, 100, 0).replace('width:100%;height:100%', 'width:13px;height:13px;vertical-align:-2px;margin-right:4px;display:inline-block')  # noqa: E731
        key = ''.join(f'<span>{sw(c)}{n}</span>' for _, c, n, _z in PB)
        blocks.append(('Swell or chop', 'The time between wave crests: short for wind chop, long for swell from far away. Each arrow points where the waves were heading.', key, grid(c_tp)))
    # water temperature
    if 't' in D and D['t'].notna().any():
        lo, hi = float(D['t'].min()), float(D['t'].max())

        def c_t(t, d):
            v = val(t, 't')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            return _cell(t, d, '', f'background:{theme.ramp_at(TEMP_RAMP, (v - lo) / ((hi - lo) or 1))}', f'{d}: water {{temp:{v:.2f}:1}}')
        key = (f'<span>{{temp:{lo:.2f}:0}}</span><span class="gr" style="background:linear-gradient(90deg,{",".join(TEMP_RAMP)})"></span><span>{{temp:{hi:.2f}:0}}</span>')
        blocks.append(('Water temperature', 'Daily average from the shallowest sensor on the mooring.', key, grid(c_t)))
    # current
    if 'cur' in D and D['cur'].notna().any():
        cmax = float(D['cur'].quantile(.98))

        def c_cur(t, d):
            v = val(t, 'cur')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            return _cell(t, d, '', f'background:{theme.ramp_at(SEQ, min(v / cmax, 1))}', f'{d}: current averaged {{cur:{v:.2f}:1:2}}')
        key = f'<span>0</span><span class="gr" style="background:linear-gradient(90deg,{",".join(SEQ)})"></span><span>{{cur:{cmax:.2f}:0:2}}+</span>'
        blocks.append(('Current', 'Daily average speed of the water past the current meter.', key, grid(c_cur)))
    # rough water: hours each day with waves over 1 m (3.3 ft)
    if 'rough' in D and D['rough'].notna().any():
        RB = [(1, '#EAF5F9', 'calm all day'), (6, '#8FCFE0', 'a few rough hours (1–5)'), (18, '#0097A0', 'rough much of the day (6–17)'), (99, '#163E70', 'rough all day (18+)')]

        def c_rough(t, d):
            v = val(t, 'rough')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            c = next(x for x in RB if v < x[0])
            return _cell(t, d, '', f'background:{c[1]}', f'{d}: {int(v)} hours with waves over {{len:1:1:1}}')
        key = ''.join(f'<span><i style="background:{c}"></i>{n}</span>' for _, c, n in RB)
        blocks.append(('Rough water', 'How many hours each day the waves were over ' + tokens('{len:1:1:1}') + '.', key, grid(c_rough)))
    # layered or mixed: how much warmer the top of the water was than the bottom
    if 'dT' in D and D['dT'].notna().any():
        LB = [(0.56, '#BFE0EC', 'mixed'), (2, '#F9C98A', 'a little layered'), (3.9, '#F7941D', 'layered'), (99, '#C2410C', 'strongly layered')]

        def c_lay(t, d):
            v = val(t, 'dT')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            c = next(x for x in LB if v < x[0])
            return _cell(t, d, '', f'background:{c[1]}', f'{d}: {c[2]}, top {{dtemp:{max(v, 0):.2f}:1}} warmer than the bottom')
        key = (f'<span><i style="background:#BFE0EC"></i>mixed (within {{dtemp:0.56:0}})</span><span><i style="background:#F9C98A"></i>a little layered</span>'
               f'<span><i style="background:#F7941D"></i>layered (top {{dtemp:2:0}}+ warmer)</span><span><i style="background:#C2410C"></i>strongly layered ({{dtemp:3.9:0}}+)</span>')
        blocks.append(('Layered or mixed', 'How much warmer the top of the water was than the bottom. Layered water keeps the bottom cut off from the air.', key, grid(c_lay)))
    # oxygen: each day's lowest reading
    if 'domin' in D and D['domin'].notna().any():
        OB = [(5, '#F26649', 'stressful'), (6, '#F7B05B', 'fair'), (8, '#A7CE3F', 'healthy'), (99, '#3F7A1E', 'plenty')]

        def c_do(t, d):
            v = val(t, 'domin')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            c = next(x for x in OB if v < x[0])
            return _cell(t, d, '', f'background:{c[1]}', f'{d}: {c[2]}, lowest {v:.1f} mg/L')
        key = ('<span><i style="background:#F26649"></i>stressful (under 5 mg/L)</span><span><i style="background:#F7B05B"></i>fair (5–6)</span>'
               '<span><i style="background:#A7CE3F"></i>healthy (6–8)</span><span><i style="background:#3F7A1E"></i>plenty (8+)</span>')
        blocks.append(('Oxygen', "Each day's lowest oxygen at the oxygen sensor.", key, grid(c_do)))
    if not blocks:
        return ''
    blocks.sort(key=lambda b: b[0].lower())      # pills in alphabetical order
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(n)}</button>' for i, (n, *_r) in enumerate(blocks))
    body = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}"><p class="wxq">{q}</p><div class="wxkey">{tokens(k)}</div>{g}</div>'
                   for i, (_, q, k, g) in enumerate(blocks))
    return CSS + f'<div class="mpick" id="mp-days" style="margin-top:18px"><div class="mpills-b">{pills}</div>{body}</div>'


def tokens(s):
    """{conv:value:d(:du)} → a unit-switching span (values in metric)."""
    import re

    def rep(m):
        c, v, d, du = m.group(1), float(m.group(2)), int(m.group(3)), m.group(4)
        du = int(du) if du else d
        lab = {'len': 'm', 'temp': '°C', 'cur': 'cm/s', 'wenergy': 'kWh/m', 'pres': 'hPa', 'speed': 'm/s', 'dtemp': '°C'}.get(c, '')
        return theme.uv(v, c, d, du, f'{v:.{d}f} {lab}')
    return re.sub(r'\{(\w+):([-\d.]+):(\d):?(\d)?\}', rep, s)


def month_by_month(D, hourly):
    if not len(D):
        return ''
    out = CSS
    months = sorted({p for p in D.index.to_period('M')})[::-1]
    lab = lambda p: p.strftime('%b %Y')  # noqa: E731
    H = bc.naive(hourly)

    def rows_range(name, note, series_by_month, conv, ramp, d, du):
        vals = [x for _, s in series_by_month for x in (s.min(), s.max())]
        lo, hi = min(vals), max(vals)
        span = (hi - lo) or 1
        pos = lambda x: max(0.0, min(100.0, (x - lo) / span * 100))  # noqa: E731
        grad = f'linear-gradient(90deg,{",".join(ramp)})'
        r = ''
        for p, s in series_by_month:
            a, b = pos(s.min()), max(pos(s.max()), pos(s.min()) + .8)
            av = s.mean()
            bar = (f'<i class="g" style="left:0;width:100%;background:{grad};clip-path:inset(0 {100 - b:.1f}% 0 {a:.1f}% round 3px)"></i>'
                   f'<b style="left:{pos(av):.1f}%;background:{theme.ramp_at(ramp, pos(av) / 100)}"></b>')
            fm = (lambda x: tokens(f'{{{conv}:{x:.3f}:{d}:{du}}}')) if conv else (lambda x: f'{x:.{d}f} {du}')  # noqa: E731
            r += (f'<div class="mrow mc" tabindex="0"><span class="mm">{lab(p)}</span><span class="mbar mg">{bar}</span>'
                  f'<span class="mt"><b>{fm(av)}</b><small>average</small></span><span class="mtip">low {fm(s.min())} · high {fm(s.max())}</span></div>')
        fm = (lambda x: tokens(f'{{{conv}:{x:.3f}:{d}:{du}}}')) if conv else (lambda x: f'{x:.{d}f} {du}')  # noqa: E731
        return (f'<p class="wxsub">{name}</p><p class="wxq">{note}</p>'
                f'<div class="wxkey"><span>{fm(lo)}</span><span class="gr" style="background:{grad}"></span>'
                f'<span>{fm(hi)}</span><span><span class="dt" style="background:{theme.ramp_at(ramp, .6)}"></span>average</span></div>' + r)
    hs = [(p, H['hs'][H.index.to_period('M') == p].dropna()) for p in months]
    hs = [(p, s) for p, s in hs if len(s)]
    if hs:
        out += rows_range('Wave height', 'Smallest to biggest hourly wave height, with the monthly average.', hs, 'len', SEQ[1:], 2, 1)
    if 't' in D:
        tt = [(p, D['t'][D.index.to_period('M') == p].dropna()) for p in months]
        tt = [(p, s) for p, s in tt if len(s)]
        if tt:
            out += rows_range('Water temperature', 'Coldest to warmest day at the shallowest sensor, with the monthly average.', tt, 'temp', TEMP_RAMP, 1, 0)
    en = [(p, float(D['energy'][D.index.to_period('M') == p].sum())) for p in months if D['energy'][D.index.to_period('M') == p].notna().any()]
    if en:
        emax = max(v for _, v in en) or 1
        grad = f'linear-gradient(90deg,{",".join(SEQ[1:])})'
        r = ''
        for p, v in en:
            w = max(v / emax * 100, .8)
            r += (f'<div class="mrow mc" tabindex="0"><span class="mm">{lab(p)}</span><span class="mbar mg"><i class="g" style="left:0;width:100%;background:{grad};'
                  f'clip-path:inset(0 {100 - w:.1f}% 0 0 round 4px)"></i></span><span class="mt"><b>{tokens(f"{{wenergy:{v:.1f}:0:0}}")}</b></span>'
                  f'<span class="mtip">{tokens(f"about {{wenergy:{v / p.days_in_month:.1f}:0:0}} a day")}</span></div>')
        out += ('<p class="wxsub">Wave energy</p><p class="wxq">Energy carried toward the shore by the waves each month, per length of wave front.</p>'
                f'<div class="wxkey"><span>0</span><span class="gr" style="background:{grad}"></span>{tokens(f"<span>{{wenergy:{emax:.1f}:0:0}}</span>")}</div>' + r)
    if 'do' in D and D['do'].notna().any():
        oo = [(p, D['do'][D.index.to_period('M') == p].dropna()) for p in months]
        oo = [(p, s) for p, s in oo if len(s)]
        if oo:
            out += rows_range('Oxygen', 'Lowest to highest daily average oxygen, with the monthly average.', oo, None, ['#F26649', '#F7B05B', '#A7CE3F', '#3F7A1E'], 1, 'mg/L')
    if 'cur' in D and D['cur'].notna().any():
        cc = [(p, D['cur'][D.index.to_period('M') == p].dropna()) for p in months]
        cc = [(p, s) for p, s in cc if len(s)]
        if cc:
            out += rows_range('Current', 'Slowest to fastest daily average current, with the monthly average.', cc, 'cur', SEQ[1:], 1, 2)
    return '<div class="wxm">' + theme.pillify('mm', out) + '</div>'


def typical(bd, SS, D, days=30):
    """'A typical day lately', from the last 30 days the buoy reported."""
    w = bc.naive(bd.waves)
    end = w.index.max()
    W = w[w.index > end - pd.Timedelta(days=days)]
    R = D[(D.index > end - pd.Timedelta(days=days)) & (D.index <= end)]
    cards = []

    def card(h, t):
        cards.append(f'<div class="card insight"><div class="i-emoji"></div><div><h4>{tokens(h)}</h4><p>{tokens(t)}</p></div></div>')
    if len(W):
        hs, tp = W['hs'].median(), W['tp'].median()
        card(f'Waves usually about {{len:{hs:.3f}:1:1}}, a wave every {tp:.0f} seconds',
             f'Half the time they were between {{len:{W["hs"].quantile(.25):.3f}:1:1}} and {{len:{W["hs"].quantile(.75):.3f}:1:1}}.')
        e = W['hs'] ** 2
        sec = ((W['dm'] % 360 + 11.25) // 22.5 % 16).astype('Int64')
        share = e.groupby(sec).sum() / e.sum() * 100
        if len(share):
            top = int(share.idxmax())
            card(f'Mostly from the {WORDS[top]}', f'{share.max():.0f}% of the wave energy came from that direction.')
        rough = int((R['hs_max'] >= 1).sum())
        card(f'{rough} of {len(R)} days had waves over {{len:1:0:0}}', 'The rest were calm to moderate.')
    if 't' in R and R['t'].notna().any():
        card(f'Water around {{temp:{R["t"].mean():.2f}:0:0}}',
             f'Ranging from {{temp:{R["tmin"].min():.2f}:0:0}} to {{temp:{R["tmax"].max():.2f}:0:0}} at the shallowest sensor.')
    if 'cur' in R and R['cur'].notna().any():
        card(f'Current usually {{cur:{R["cur"].median():.2f}:0:2}}', f'Peaking near {{cur:{R["curmax"].median():.2f}:0:2}} on a typical day as the tide runs in and out.')
    return ''.join(cards)


def tide_current(SS):
    """Current speed by hours from high tide at Portland: (figure, html) or (None, '')."""
    c = _sensor_col(SS, 'cur_speed')
    p = os.path.join(ROOT, 'analysis', 'ext', 'portland_hourly.csv')
    if c is None or not os.path.exists(p):
        return None, ''
    tp = pd.read_csv(p)
    tp.index = pd.to_datetime(tp['time_utc'], utc=True)
    pr = tp['pred_m'].astype(float)
    mean = pr.rolling(25, center=True, min_periods=5).mean()
    hi = pr[(pr > pr.shift(1)) & (pr >= pr.shift(-1)) & (pr > mean)]
    cs = (c * 100).dropna()
    cs = cs[(cs.index >= hi.index.min()) & (cs.index <= hi.index.max())]
    if len(cs) < 200:
        return None, ''
    hidx = hi.index
    pos = hidx.searchsorted(cs.index)
    prev = hidx[np.clip(pos - 1, 0, len(hidx) - 1)]
    nxt = hidx[np.clip(pos, 0, len(hidx) - 1)]
    dp = (cs.index - prev).total_seconds() / 3600
    dn = (cs.index - nxt).total_seconds() / 3600
    ph = np.where(np.abs(dp) <= np.abs(dn), dp, dn)
    df = pd.DataFrame({'ph': np.round(ph).astype(int), 'v': cs.values})
    df = df[df['ph'].between(-6, 6)]
    g = df.groupby('ph')['v']
    x = list(range(-6, 7))
    q25, q50, q75 = [g.quantile(q).reindex(x).round(2).tolist() for q in (.25, .5, .75)]
    lab = ['6 h before', '', '4 h', '', '2 h', '', 'high tide', '', '2 h', '', '4 h', '', '6 h after']
    fig = dict(data=[
        dict(type='scatter', mode='lines', x=x, y=q75, line=dict(width=0), hoverinfo='skip', showlegend=False, meta='cur'),
        dict(type='scatter', mode='lines', x=x, y=q25, line=dict(width=0), fill='tonexty', fillcolor='rgba(0,150,214,.18)', name='middle half of readings', meta='cur',
             hoverinfo='skip'),
        dict(type='scatter', mode='lines+markers', x=x, y=q50, line=dict(color='#163E70', width=3, shape='spline'), marker=dict(size=6), name='typical', meta='cur',
             hovertemplate='%{y:.1f} CURU<extra>typical</extra>')],
        layout=dict(height=320, margin=dict(l=60, r=20, t=30, b=50), hovermode='x unified', legend=dict(orientation='h', y=1.12, x=0),
                    xaxis=dict(tickvals=x, ticktext=lab, showgrid=False),
                    yaxis=dict(title='current speed (CURU)', rangemode='tozero'),
                    shapes=[dict(type='line', x0=0, x1=0, y0=0, y1=1, yref='paper', line=dict(color='#9FA1A4', dash='dot'))]))
    peak = int(x[int(np.nanargmax(q50))])
    note = (f"Fastest about {abs(peak)} hour{'' if abs(peak) == 1 else 's'} {'before' if peak < 0 else 'after'} high tide" if peak else "Fastest around high tide")
    return fig, note


def _ram():
    import why as wy
    return wy._sources().get('ram')


def _dt(c):
    """A temperature difference (°C) that follows the units switch."""
    return theme.uv(c, 'dtemp', 1, 1, f'{c * 1.8:.1f} &#176;F')


def _tops(SS):
    ser = [x for x in SS['series'] if x['group'] == 'temp'] if SS and SS.get('has') else []
    if len(ser) < 2:
        return None, None
    H = bc.naive(SS['hourly'])
    summ = {x['col']: H[x['col']][H.index.month.isin([6, 7, 8])].mean() for x in ser}
    return max(summ, key=summ.get), min(summ, key=summ.get)


def records(bd, SS, D):
    """More days that stood out: (groups, backs) for theme.record_cards."""
    groups, backs = [], {}
    W = bc.naive(bd.waves)
    H = W['hs'].resample('1h').mean()
    R = _ram()
    S = bc.naive(SS['hourly']) if SS and SS.get('has') else None
    top, bot = _tops(SS)
    win = lambda df, a, b: df.loc[a:b] if df is not None else None  # noqa: E731
    src = 'What was going on, from the buoy itself, its mooring sensors, and UNE Ram Island weather.'

    def wind_lines(a, b):
        out = []
        w = win(R, a, b)
        if w is not None and len(w) > 10 and 'ram_wind_speed' in w:
            out.append(f"Wind at Ram Island averaged {w['ram_wind_speed'].mean() * 2.237:.0f} mph, with gusts up to {w['ram_wind_gust'].max() * 2.237:.0f} mph.")
        return out

    def layer_line(a, b, warm=True):
        if S is None or top is None:
            return []
        w = S.loc[a:b]
        if not len(w):
            return []
        d = (w[top] - w[bot]).mean()
        if d >= 1:
            return [theme.H(f'The top of the water was {_dt(d)} warmer than the bottom: warm water was sitting on top and not mixing down.')]
        if abs(d) < 0.3:
            return ['The water was the same temperature from top to bottom, so it was well mixed.']
        return []

    # calm stretches
    calm = H < 0.3
    runs = (calm != calm.shift()).cumsum()
    g = H[calm].groupby(runs[calm]).size().sort_values(ascending=False)
    rows, first = [], None
    for k in g.index[:3]:
        seg = H[calm][runs[calm] == k]
        first = first or (seg.index[0], seg.index[-1])
        rows.append((f'{seg.index[0]:%b %-d} – {seg.index[-1]:%b %-d, %Y}', f'{len(seg)} hours'))
    if rows:
        groups.append(('Longest calm stretch', rows))
        a, b = first
        w = W.loc[a:b]
        L = [f"Waves averaged {w['hs'].mean() * 3.28084:.1f} ft and never passed {H.loc[a:b].max() * 3.28084:.1f} ft."]
        L += wind_lines(a, b)
        if 'pres' in w and w['pres'].notna().sum() > 10:
            pm = w['pres'].mean()
            if pm >= 1015:
                L.append(f'High pressure sat over the coast (about {pm:.0f} hPa; 1013 is normal), which keeps storms away.')
        if w['tp'].mean() >= 8:
            L.append('The small waves that were left were long, low swell from far away, not waves made by wind here.')
        backs['Longest calm stretch'] = ('Why so calm', L, src)

    # warmest / coldest water
    if 't' in D and D['t'].notna().any():
        for lab, ser, warm in (('Warmest water', D['t'].nlargest(3), True), ('Coldest water', D['t'].nsmallest(3), False)):
            groups.append((lab, [(f'{t:%b %-d, %Y}', tokens(f'{{temp:{v:.3f}:1:1}}')) for t, v in ser.items()]))
            day = ser.index[0]
            a, b = day, day + pd.Timedelta('23h59min')
            L = []
            if S is not None and top is not None:
                x = S[top].loc[a:b]
                if x.notna().any():
                    tt = x.idxmax() if warm else x.idxmin()
                    L.append(f'{"Warmest" if warm else "Coldest"} at {tt:%-I %p} near the surface.')
            r = win(R, day - pd.Timedelta('6D'), b)
            if r is not None and len(r) > 100 and 'ram_temperature' in r:
                rd = r.loc[a:b, 'ram_temperature']
                wk = r['ram_temperature'].mean() * 9 / 5 + 32
                if warm and rd.notna().any():
                    L.append(f'The air at Ram Island reached {rd.max() * 9 / 5 + 32:.0f} °F, after a week averaging {wk:.0f} °F.')
                elif rd.notna().any():
                    L.append(f'The air at Ram Island fell to {rd.min() * 9 / 5 + 32:.0f} °F, after a week averaging {wk:.0f} °F.')
            ww = win(R, a, b)
            if warm and ww is not None and len(ww) > 10 and 'ram_wind_speed' in ww and ww['ram_wind_speed'].mean() * 2.237 < 8:
                L.append(f"Light wind (about {ww['ram_wind_speed'].mean() * 2.237:.0f} mph) did little to mix cooler water up from below.")
            elif not warm:
                L += wind_lines(a, b)
            L += layer_line(a, b, warm)
            if not warm:
                L = L[:1] + [x for x in L[1:] if 'averaged' not in x or 'week' in x]      # the wind that day did not cool the sea; a cold week did
                import why as wy
                if b < pd.Timestamp(year=b.year, month=3, day=20):
                    L.append('The sea is usually coldest in February or early March, weeks after the coldest air, because water loses heat slowly.')
            backs[lab] = ('What was going on', L, src)

    # lowest oxygen
    if S is not None:
        dc = [x['col'] for x in SS['series'] if x['group'] == 'do_conc']
        if dc:
            o = S[dc[0]]
            o = o[o.index >= o.index.min() + pd.Timedelta('3D')]
            od = o.resample('1D').min().dropna()
            if len(od):
                groups.append(('Lowest oxygen', [(f'{t:%b %-d, %Y}', f'{v:.1f} mg/L') for t, v in od.nsmallest(3).items()]))
                day = od.idxmin()
                a, b = day, day + pd.Timedelta('23h59min')
                L = [f'Lowest at {o.loc[a:b].idxmin():%-I %p}.']
                import why as wy
                sc = [x['col'] for x in SS['series'] if x['group'] == 'do_sat']
                tc = [x['col'] for x in SS['series'] if x['group'] == 'temp' and '#3' in x['col']] or ([bot] if bot else [])
                k = o.loc[a:b].idxmin()
                pc = S[sc[0]].get(k, np.nan) if sc else np.nan
                if pc == pc:
                    L.append(wy.oxygen_line(float(pc), float(S[tc[0]].get(k, np.nan)) if tc else None, 31.0))
                L += layer_line(day - pd.Timedelta('3D'), b)
                ww = win(R, day - pd.Timedelta('3D'), b)
                if ww is not None and len(ww) > 10 and 'ram_wind_speed' in ww and ww['ram_wind_speed'].mean() * 2.237 < 8:
                    L.append(f"Light wind in the days before (about {ww['ram_wind_speed'].mean() * 2.237:.0f} mph) did little to stir oxygen down from the surface.")
                L = L[:4]
                backs['Lowest oxygen'] = ('What was going on', L, src)

    # fastest current
    if 'curmax' in D and D['curmax'].notna().any():
        cm = D['curmax'].loc[D.index >= D.index.min() + pd.Timedelta('3D')]   # skip the first days on the mooring (deployment noise)
        groups.append(('Fastest current', [(f'{t:%b %-d, %Y}', tokens(f'{{cur:{v:.2f}:0:2}}')) for t, v in cm.nlargest(3).items()]))
        day = cm.idxmax()
        a, b = day, day + pd.Timedelta('23h59min')
        L = []
        w = H.loc[a:b]
        cc = [x['col'] for x in SS['series'] if x['group'] == 'cur_speed']
        if cc and S[cc[0]].notna().any():
            usual, k = S[cc[0]].median(), S[cc[0]].loc[a:b].idxmax()
            L.append(theme.H(f"Fastest at {k:%-I %p}. The usual speed here is about {tokens(f'{{cur:{usual * 100:.2f}:0:2}}')}, so this was a storm current, not the everyday tide."))
        if w.notna().any():
            L.append(f"Waves reached {w.max() * 3.28084:.1f} ft that day.")
        L += wind_lines(a, b)
        import why as wy
        pl = wy.pressure_line(bc.naive(bd.met[['pres']])['pres'].resample('1h').mean(), day + pd.Timedelta('12h'))
        if pl:
            L.append(pl)
        backs['Fastest current'] = ('What was going on', L, src)
    return groups, backs


def layering(SS):
    """Daily temperature at the shallowest and deepest mooring sensors (°C; the page converts)."""
    if not SS or not SS.get('has'):
        return None
    ser = [s for s in SS['series'] if s['group'] == 'temp']
    if len(ser) < 2:
        return None
    H = bc.naive(SS['hourly'])
    H = H[H.index >= H.index.min() + pd.Timedelta('3D')]
    summ = {s['col']: H[s['col']][H.index.month.isin([6, 7, 8])].mean() for s in ser}
    top, bot = max(summ, key=summ.get), min(summ, key=summ.get)
    a, b = H[top].resample('1D').mean(), H[bot].resample('1D').mean()
    ok = a.notna() & b.notna()
    seg = (ok != ok.shift()).cumsum()[ok]
    cl = lambda s: [round(float(v), 2) for v in s]  # noqa: E731
    data = []
    for i, k in enumerate(seg.unique()):          # one pair of lines per unbroken stretch, so the shading never bridges a gap
        idx = seg.index[seg == k]
        x = [t.strftime('%Y-%m-%d') for t in idx]
        data += [dict(type='scatter', mode='lines', x=x, y=cl(b[idx]), name='deep sensor', legendgroup='d', showlegend=i == 0, meta='temp',
                      line=dict(color='#163E70', width=2), hovertemplate='%{y:.1f} DEGU<extra>deep</extra>'),
                 dict(type='scatter', mode='lines', x=x, y=cl(a[idx]), name='shallow sensor', legendgroup='s', showlegend=i == 0, meta='temp',
                      line=dict(color='#F26649', width=2), fill='tonexty', fillcolor='rgba(242,102,73,.12)', hovertemplate='%{y:.1f} DEGU<extra>shallow</extra>')]
    return dict(data=data,
                layout=dict(height=340, margin=dict(l=60, r=20, t=40, b=40), hovermode='x unified', xaxis=dict(type='date'),
                            yaxis=dict(title='Water temperature (DEGU)'), legend=dict(orientation='h', y=1.12, x=0)))


def swell_weekly(bd):
    """Wave energy each week (kWh per meter of wave front; the page converts), split into swell and wind chop."""
    w = bc.naive(bd.waves)
    H = w[['hs_swell', 'hs_sea', 'power_kw_m']].resample('1h').mean()
    if H['hs_swell'].notna().sum() < 200:
        return None
    sw = (H['hs_swell'] ** 2 / (H['hs_swell'] ** 2 + H['hs_sea'] ** 2)).fillna(0.5)
    E = H['power_kw_m'].fillna(0)
    a, b = (E * sw).resample('W-MON').sum(), (E * (1 - sw)).resample('W-MON').sum()
    x = [t.strftime('%Y-%m-%d') for t in a.index]
    hov = '%{y:.0f} WENU<extra>%s</extra>'
    return dict(data=[dict(type='bar', x=x, y=[round(float(v), 1) for v in a], name='swell', meta='wen', marker=dict(color='#163E70'), hovertemplate=hov.replace('%s', 'swell')),
                      dict(type='bar', x=x, y=[round(float(v), 1) for v in b], name='wind chop', meta='wen', marker=dict(color='#8FCFE0'), hovertemplate=hov.replace('%s', 'wind chop'))],
                layout=dict(height=340, margin=dict(l=60, r=20, t=40, b=40), barmode='stack', bargap=0.15, hovermode='x unified', xaxis=dict(type='date'),
                            yaxis=dict(title='Wave energy per week (WENU)'), legend=dict(orientation='h', y=1.12, x=0, traceorder='normal')))


def height_period(bd):
    """Share of the time at each wave height and period."""
    w = bc.naive(bd.waves)[['hs', 'tp']].resample('1h').mean().dropna()
    if len(w) < 200:
        return None
    hb = [0, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 5]
    tb = [2, 4, 6, 8, 10, 12, 14, 16, 22]
    t = pd.crosstab(pd.cut(w['hs'], hb), pd.cut(w['tp'], tb), normalize=True).reindex(index=pd.cut(w['hs'], hb).cat.categories,
                                                                                   columns=pd.cut(w['tp'], tb).cat.categories, fill_value=0) * 100
    ym = [f'{a:g}–{b:g} m' for a, b in zip(hb[:-1], hb[1:])]
    yf = [f'{a * 3.28084:.1f}–{b * 3.28084:.1f} ft' for a, b in zip(hb[:-1], hb[1:])]
    xs = [f'{a}–{b} s' for a, b in zip(tb[:-1], tb[1:])]
    z = [[round(float(v), 2) if v > 0 else None for v in row] for row in t.values]
    return dict(data=[dict(type='heatmap', x=xs, y=ym, yft=yf, z=z, xgap=2, ygap=2, hoverongaps=False,
                           colorscale=[[0, '#F2F8FA'], [.3, '#8FCFE0'], [.7, '#0097A0'], [1, '#163E70']],
                           hovertemplate='%{y}, %{x}: %{z:.1f}% of the time<extra></extra>', colorbar=dict(title=dict(text='% of time'), thickness=12))],
                layout=dict(height=360, margin=dict(l=90, r=20, t=30, b=50), xaxis=dict(title='Wave period (seconds between crests)', fixedrange=True),
                            yaxis=dict(fixedrange=True),
                            shapes=[dict(type='line', x0=2.5, x1=2.5, y0=-0.5, y1=7.5, line=dict(color='#F26649', width=2, dash='dot'))],
                            annotations=[dict(x=2.5, xref='x', xanchor='right', xshift=-6, y=1.08, yref='paper', text='← wind chop', showarrow=False, font=dict(color='#F26649')),
                                         dict(x=2.5, xref='x', xanchor='left', xshift=6, y=1.08, yref='paper', text='swell →', showarrow=False, font=dict(color='#F26649'))]))



SONDES = [('jordan-point', 'Jordan Point', '#163E70'), ('wood-island', 'Wood Island', '#0097A0'), ('old-orchard-beach', 'Old Orchard Beach', '#F7941D'), ('goose-rocks-beach', 'Goose Rocks', '#6A9F2A')]


def _river():
    import os
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'analysis', 'ext', 'saco_daily.csv')
    if not os.path.exists(f):
        return None
    return pd.read_csv(f, parse_dates=['date']).set_index('date')['q_cfs']


def plume():
    """Saco River flow (bars) with daily salinity at the network's sondes (lines), on one plot."""
    import glob
    import os
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'buoys')
    sal = {}
    for slug, name, col in SONDES:
        fs = sorted(glob.glob(os.path.join(root, slug, 'data', 'sonde', '*.csv')))
        if not fs:
            continue
        d = pd.concat([pd.read_csv(f, usecols=lambda c: c in ('time_utc', 'sal_psu')) for f in fs])
        d.index = pd.to_datetime(d.pop('time_utc'), utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
        v = pd.to_numeric(d['sal_psu'], errors='coerce').where(lambda x: (x > 0) & (x < 42))
        sal[name] = (v.resample('1D').mean(), col)
    q = _river()
    if not sal or q is None:
        return None
    start = min(s.dropna().index.min() for s, _ in sal.values())
    q = q[q.index >= start]
    x = [t.strftime('%Y-%m-%d') for t in q.index]
    data = [dict(type='bar', x=x, y=[None if v != v else int(v) for v in q], name='Saco River flow', meta='flow', yaxis='y2',
                 marker=dict(color='rgba(143,207,224,.45)'), hovertemplate='%{y:,.0f} FLOWU<extra>river</extra>')]
    for name, (s, col) in sal.items():
        s = s.reindex(q.index)
        data.append(dict(type='scatter', mode='lines', x=x, y=[None if v != v else round(float(v), 2) for v in s], name=name,
                         line=dict(color=col, width=2.2), hovertemplate='%{y:.1f} PSU<extra>' + name + '</extra>'))
    return dict(data=data, layout=dict(height=400, margin=dict(l=60, r=70, t=40, b=40), hovermode='x unified', xaxis=dict(type='date'),
                                       yaxis=dict(title='Salinity (PSU)'), yaxis2=dict(title='River flow (FLOWU)', overlaying='y', side='right', showgrid=False, rangemode='tozero', tickmode='auto', nticks=6),
                                       legend=dict(orientation='h', y=1.14, x=0)))


DRIFT = {}      # a one-line summary of the drifter chart, for its caption


def drifter(SS):
    """Progressive vector diagram: where a drifter released at the buoy would go, colored by river flow (km; the page converts)."""
    if not SS or not SS.get('has'):
        return None
    sp = [x['col'] for x in SS['series'] if x['group'] == 'cur_speed']
    dr = [x['col'] for x in SS['series'] if x['group'] == 'cur_dir']
    if not sp or not dr:
        return None
    H = bc.naive(SS['hourly'])[[sp[0], dr[0]]].dropna()
    H = H[H.index >= H.index.min() + pd.Timedelta('3D')]
    if len(H) < 500:
        return None
    az = H[dr[0]] - 14.4                                    # the current meter reads from magnetic north: turn to true north, as on the current compass
    ue = H[sp[0]] * np.sin(np.radians(az)) * 3.6   # m/s over an hour → km
    vn = H[sp[0]] * np.cos(np.radians(az)) * 3.6
    xe, yn = ue.cumsum(), vn.cumsum()
    def head(u, v):
        return WORDS[int(((np.degrees(np.arctan2(u, v)) % 360) + 11.25) // 22.5) % 16]
    days = max((H.index[-1] - H.index[0]).days, 1); g = pd.DataFrame({'u': ue, 'v': vn}).groupby(H.index.to_period('M')).agg(['sum', 'size']); g = g[g[('u', 'size')] > 400]
    DRIFT.clear(); DRIFT.update(way=head(xe.iloc[-1], yn.iloc[-1]), perday=float(np.hypot(xe.iloc[-1], yn.iloc[-1]) / days), months=sorted({head(a_, b_) for a_, b_ in zip(g[('u', 'sum')], g[('v', 'sum')])}, key=WORDS.index))
    q = _river()
    qq = q.reindex(H.index.normalize()).values if q is not None else [None] * len(H)
    st = 6
    idx = list(range(0, len(H), st))
    return dict(data=[dict(type='scatter', mode='markers', x=[round(float(xe.iloc[i]), 2) for i in idx], y=[round(float(yn.iloc[i]), 2) for i in idx], meta='km',
                           text=[f'{H.index[i]:%b %-d, %Y}' for i in idx],
                           marker=dict(size=4, color=[None if qq[i] != qq[i] else float(qq[i]) for i in idx], cmin=300, cmax=4000,
                                       colorscale=[[0, '#BFE0EC'], [.3, '#0097A0'], [1, '#163E70']], colorbar=dict(title=dict(text='river (FLOWU)'), thickness=12)),
                           hovertemplate='%{text}<extra></extra>'),
                      dict(type='scatter', mode='markers+text', x=[0], y=[0], meta='km', text=[f'start ({H.index[0]:%b %Y})'], textposition='middle right',
                           marker=dict(size=10, color='#FFC425', line=dict(color='#231F20', width=1.5)), hoverinfo='skip')],
                layout=dict(height=480, margin=dict(l=60, r=20, t=20, b=50), showlegend=False,
                            xaxis=dict(title='DISTU east (+) or west (−)', scaleanchor='y', zeroline=False), yaxis=dict(title='DISTU north (+) or south (−)', zeroline=False)))


def water_column(bd, SS, anomaly=False):
    """The mooring's three temperature sensors as a column through the year, with wave height on top and storms
    (waves over 5 ft) picked out in orange with a dotted line down through the column."""
    if not SS or not SS.get('has'):
        return None
    ser = [x['col'] for x in SS['series'] if x['group'] == 'temp']
    top, bot = _tops(SS)
    if len(ser) < 3 or not top:
        return None
    mid = [c for c in ser if c not in (top, bot)][0]
    H = bc.naive(SS['hourly'])
    D = H[[bot, mid, top]].resample('1D').mean()
    D = D[D.index >= D.index.min() + pd.Timedelta('3D')].dropna(how='all')
    if len(D) < 60:
        return None
    hs = bc.naive(bd.waves)['hs'].resample('1h').mean().resample('1D').max().reindex(D.index)
    storms = []
    for t, v in hs[hs >= 1.52].items():
        if storms and (t - storms[-1][1]).days <= 1:
            storms[-1] = (storms[-1][0], t, max(storms[-1][2], v))
        else:
            storms.append((t, t, v))
    x = [t.strftime('%Y-%m-%d') for t in D.index]
    Z = D.sub(D.mean(axis=1), axis=0) if anomaly else D
    z = [[None if v != v else round(float(v), 2) for v in Z[c]] for c in (bot, mid, top)]
    st = {t.strftime('%Y-%m-%d') for a, b, _ in storms for t in pd.date_range(a, b)}
    hm = (dict(type='heatmap', x=x, y=['bottom', 'middle', 'top'], z=z, meta='dtemp', zmid=0, zmin=-2.8, zmax=2.8, ygap=3,
               colorscale=[[0, '#163E70'], [.35, '#7DB7D2'], [.5, '#FFFFFF'], [.65, '#F9B58B'], [1, '#C2410C']],
               colorbar=dict(title=dict(text='DEGU vs avg'), thickness=12, len=.7, y=.36), hovertemplate='%{x|%b %-d}, %{y}: %{z:+.1f} DEGU vs the column<extra></extra>')
          if anomaly else
          dict(type='heatmap', x=x, y=['bottom', 'middle', 'top'], z=z, meta='temp', ygap=3,
               colorscale=[[0, '#163E70'], [.25, '#0096D6'], [.5, '#7DB7D2'], [.65, '#FCE6B6'], [.85, '#F79026'], [1, '#F26649']],
               colorbar=dict(title=dict(text='DEGU'), thickness=12, len=.7, y=.36), hovertemplate='%{x|%b %-d}, %{y}: %{z:.1f} DEGU<extra></extra>'))
    wv = dict(type='bar', x=x, y=[None if v != v else round(float(v), 2) for v in hs], yaxis='y2', meta='len', showlegend=False,
              marker=dict(color=['#F26649' if d in st else '#CFE6EE' for d in x]), hovertemplate='%{x|%b %-d}: waves up to %{y:.1f} UNIT<extra></extra>')
    lines = [dict(type='line', xref='x', yref='paper', x0=a.strftime('%Y-%m-%d'), x1=a.strftime('%Y-%m-%d'), y0=0, y1=.74, line=dict(color='#231F20', width=1.5, dash='dot'))
             for a, _b, _v in storms]
    labs, last = [], None
    for a, _b, v in sorted(storms, key=lambda r: -r[2]):          # biggest storms get their label first; skip ones that would overlap
        if any(abs((a - o).days) < 18 for o in (last or [])):
            continue
        last = (last or []) + [a]
        labs.append(dict(x=a.strftime('%Y-%m-%d'), xref='x', y=1.0, yref='paper', yanchor='bottom', text=f'<b>{a:%b %-d}</b>', showarrow=False,
                         font=dict(size=11, color='#C2410C')))
    return dict(data=[wv, hm], layout=dict(height=440, margin=dict(l=70, r=20, t=34, b=40), showlegend=False, bargap=0, xaxis=dict(type='date'),
                                          yaxis=dict(domain=[0, .72], fixedrange=True), yaxis2=dict(domain=[.8, 1], title='waves (UNIT)', rangemode='tozero'),
                                          shapes=lines, annotations=labs))


MAINE_HOME_KW = 0.75   # average Maine household use, about 550 kWh a month (EIA)


def wave_power(bd):
    """Average wave power each month, in 100-W bulbs per meter of beach (the page converts to per foot)."""
    pw = bd.waves['power_kw_m'].dropna()
    if len(pw) < 24 * 20:
        return None
    pw.index = pd.DatetimeIndex(pw.index).tz_convert('America/New_York').tz_localize(None)
    g = pw.resample('MS')
    m = g.mean()[g.count() >= 24 * 10 * 2]          # at least ~10 days of half-hourly readings
    if len(m) < 3:
        return None
    m = m[-13:]
    b = m * 10                                      # 100-W bulbs per meter
    top, low = b.idxmax(), b.idxmin()
    cols = ['#163E70' if t == top else '#0096D6' for t in m.index]
    fig = dict(data=[dict(type='bar', x=[t.strftime('%b %Y') for t in m.index], y=[round(float(v), 1) for v in b], meta='wen', marker=dict(color=cols),
                          hovertemplate='%{x}: %{y:.0f} bulbs per BULBU of beach<extra></extra>')],
               layout=dict(height=340, margin=dict(l=60, r=10, t=10, b=40), xaxis=dict(type='category'), showlegend=False,
                           yaxis=dict(title='100-watt bulbs per BULBU of beach', rangemode='tozero')))
    fig['_s'] = dict(top=f'{top:%B}', low=f'{low:%B}', top_b=float(b[top]), low_b=float(b[low]), home_m=MAINE_HOME_KW / float(m[top]))
    return fig


def vs_camp_ellis(bd):
    """Same-hour wave height at this buoy against the Camp Ellis wave buoy."""
    import os
    import buoy_core as bcore
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'buoys', 'camp-ellis', 'data')
    import json
    keep = bcore.SPOTTER_ID, bcore.CFG
    try:
        with open(os.path.join(root, '..', 'site.json')) as fh:
            bcore.CFG = json.load(fh)
        bcore.SPOTTER_ID = bcore.CFG.get('spotter_id', bcore.SPOTTER_ID)
        ce = bcore.hourly(bcore.load(root, verbose=False))['hs']
    except (Exception, SystemExit):
        return None, {}
    finally:
        bcore.SPOTTER_ID, bcore.CFG = keep
    me = bcore.hourly(bd)['hs']
    j = pd.concat([me.rename('me'), ce.rename('ce')], axis=1).dropna()
    j = j[(j.me > 0) & (j.ce > 0)]
    if len(j) < 48:
        return None, {}
    k = float((j.me * j.ce).sum() / (j.ce ** 2).sum())   # slope through the origin
    mx = float(j.ce.max()) * 1.02
    fig = dict(data=[dict(type='scattergl', mode='markers', x=[round(float(v), 3) for v in j.ce], y=[round(float(v), 3) for v in j.me], meta='len2',
                          marker=dict(size=4, color='rgba(22,62,112,.28)'), hovertemplate='Camp Ellis %{x:.1f} UNIT · here %{y:.1f} UNIT<extra></extra>', showlegend=False),
                     dict(type='scatter', mode='lines', x=[0, mx], y=[0, mx], meta='len2', line=dict(color='#F79026', dash='dash', width=1.5), name='Same height at both', hoverinfo='skip'),
                     dict(type='scatter', mode='lines', x=[0, mx], y=[0, mx * k], meta='len2', line=dict(color='#0097A0', width=2.5), name='Typical here', hoverinfo='skip')],
               layout=dict(height=400, margin=dict(l=60, r=10, t=30, b=50), legend=dict(orientation='h', y=1.1, x=0),
                           xaxis=dict(title='Camp Ellis wave height (UNIT)', rangemode='tozero'), yaxis=dict(title='Biddeford Pool wave height (UNIT)', rangemode='tozero')))
    return fig, dict(pct=k * 100, n=len(j))


TRUCK_M3 = 10.0    # one dump-truck load, about 13 cubic yards


def sand_drift(bd, normal):
    """Sand the waves can carry along the beach (littoral drift), month by month and as a running total, in dump-truck loads.
    Waves are refracted and shoaled from the buoy to breaking, then the Kamphuis (1991) formula, as on the Analysis page."""
    import os
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'analysis'))
    import compute
    h = bc.hourly(bd)[['hs', 'tp', 'dm']].dropna()
    h = h[h.tp > 2]
    h = h[h.index > h.index.max() - pd.Timedelta(days=365)]
    if len(h) < 24 * 30:
        return None, None, {}
    for a_, b_ in (bd.qc.get('moved') or []):                         # dragged up to a mile away, in different water
        h = h[(h.index < a_) | (h.index > b_)]
    # the buoy has sat in a few spots, and the same swell reads a different direction from each: the total as read from each one
    spots = bc.CFG.get('wave_positions') or []; rng = None
    if len(spots) > 1 and all('turn' in p for p in spots):
        loc = h.index.tz_convert('America/New_York').tz_localize(None) if h.index.tz is not None else h.index
        k = np.clip(np.searchsorted(pd.DatetimeIndex([p['from'] for p in spots]), loc, side='right') - 1, 0, None); turn = np.array([p['turn'] for p in spots], float)
        tot = [float(-np.asarray(compute.drift(h.assign(dm=(h.dm.values - turn[k] + t) % 360), normal)[1]).sum() / TRUCK_M3) for t in turn]
        rng = (min(tot), max(tot))
    _, qk = compute.drift(h, normal)
    q = pd.Series(-np.asarray(qk), index=h.index) / TRUCK_M3          # truckloads per hour, + = north
    q.index = pd.DatetimeIndex(q.index).tz_convert('America/New_York').tz_localize(None) if q.index.tz is not None else q.index
    mo = pd.DataFrame({'n': q.clip(lower=0).resample('MS').sum(), 's': -q.clip(upper=0).resample('MS').sum()})
    mo['net'] = mo.n - mo.s
    x = [t.strftime('%b %Y') for t in mo.index]
    f1 = dict(data=[dict(type='bar', x=x, y=[round(float(v)) for v in mo.n], name='Carried north, toward Old Orchard Beach', marker=dict(color='#C9A66B'),
                         hovertemplate='%{x}: %{y:,.0f} truckloads north<extra></extra>'),
                    dict(type='bar', x=x, y=[-round(float(v)) for v in mo.s], name='Carried south, toward the jetty', marker=dict(color='#6E5226'),
                         customdata=[round(float(v)) for v in mo.s], hovertemplate='%{x}: %{customdata:,.0f} truckloads south<extra></extra>'),
                    dict(type='scatter', mode='lines+markers', x=x, y=[round(float(v)) for v in mo.net], name='Net', line=dict(color='#163E70', width=2.5),
                         hovertemplate='%{x}: net %{y:,.0f} truckloads<extra></extra>')],
              layout=dict(height=360, barmode='relative', margin=dict(l=70, r=10, t=40, b=40), legend=dict(orientation='h', y=1.14, x=0),
                          xaxis=dict(type='category'), yaxis=dict(title='Dump-truck loads of sand', zeroline=True, zerolinecolor='#525D63')))
    cum = q.cumsum()
    day = q.resample('D').sum()
    top = day.abs().nlargest(3)
    ann = []
    for t in top.index:
        v = cum[:t + pd.Timedelta(hours=23)].iloc[-1]
        ann.append(dict(x=f'{t:%Y-%m-%d} 23:00', y=round(float(v)), text=f'{t:%b %-d}', showarrow=True, arrowhead=0, ax=-30, ay=-25, font=dict(size=11)))
    c2 = cum.resample('6h').last().dropna()
    mv = [pd.Timestamp(p['from']) for p in spots[1:] if pd.Timestamp(p['from']) > c2.index.min()]
    for t in mv:
        ann.append(dict(x=f'{t:%Y-%m-%d %H:%M}', yref='paper', y=.98, text='buoy moved', showarrow=False, xanchor='right', xshift=-4, font=dict(size=11, color='#525D63')))
    f2 = dict(data=[dict(type='scatter', mode='lines', x=[t.strftime('%Y-%m-%d %H:%M') for t in c2.index], y=[round(float(v)) for v in c2], fill='tozeroy',
                         fillcolor='rgba(201,166,107,.45)', line=dict(color='#231F20', width=1.6), name='Running total', showlegend=False,
                         hovertemplate='%{x|%b %-d}: %{y:,.0f} truckloads net north<extra></extra>')],
              layout=dict(height=320, margin=dict(l=70, r=10, t=20, b=40), xaxis=dict(type='date'),
                          yaxis=dict(title='Net truckloads (+ north)', zeroline=True, zerolinecolor='#525D63'), annotations=ann,
                          shapes=[dict(type='line', x0=f'{t:%Y-%m-%d %H:%M}', x1=f'{t:%Y-%m-%d %H:%M}', yref='paper', y0=0, y1=1, line=dict(color='#9AA5AA', width=1.4, dash='dot')) for t in mv]))
    share = float(day.abs().nlargest(10).sum() / day.abs().sum() * 100)
    return f1, f2, dict(rng=rng, nspots=len(spots), n=float(mo.n.sum()), s=float(mo.s.sum()), share=share, start=f'{q.index.min():%B %Y}')
