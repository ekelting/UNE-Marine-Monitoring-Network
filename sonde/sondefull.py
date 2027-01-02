"""Sonde (BlueSonde water-quality buoy) pages: 'A typical day lately' and the day-by-day calendar,
in the same style as the weather, marsh, pond, and wave-buoy pages."""
import html

import numpy as np
import pandas as pd

import core as bc
import theme

TEMP_RAMP = ['#163E70', '#0096D6', '#7DB7D2', '#FCE6B6', '#F79026', '#F26649']
RAMPS = {'chl_ugl': ['#F2F7D6', '#C4D82E', '#2E9B80', '#1F6E5B'], 'trp_ppb': ['#F2DCEF', '#C77BBF', '#9E3D96'], 'turb_ntu': ['#E6F3F8', '#C9B37E', '#81720F']}
SAL_BANDS = [(0.5, '#F2F8F8', 'fresh'), (5, '#DDF0F1', 'barely salty'), (18, '#8ECFD2', 'brackish'), (30, '#0097A0', 'salty'), (99, '#00717A', 'seawater')]
DO_BANDS = [(2, '#C2410C', 'hypoxic (under 2 mg/L)'), (5, '#F26649', 'stressful (2–5)'), (6, '#F7B05B', 'fair (5–6)'), (8, '#A7CE3F', 'healthy (6–8)'), (99, '#3F7A1E', 'plenty (8+)')]
SUSTAINED = ('chl_ugl', 'turb_ntu')

CSS = """<style>
.wxq{font-size:13px;color:var(--ink2);margin:0 0 6px}
.wxkey{display:flex;gap:8px 18px;flex-wrap:wrap;justify-content:center;width:fit-content;max-width:100%;margin:10px auto 14px;padding:8px 16px;background:var(--paper,#F6F5F0);border:1px solid var(--line);border-radius:10px;font-size:12.5px;font-weight:600;color:var(--ink)}
.wxkey i{display:inline-block;width:11px;height:11px;border-radius:3px;vertical-align:-1px;margin-right:5px}.wxkey .gr{display:inline-block;width:150px;height:8px;border-radius:4px;align-self:center}
.wxcal{display:grid;grid-template-columns:44px repeat(31,minmax(0,1fr));gap:3px;align-items:center;margin-bottom:3px;font-size:13px}
.wxcal .m{font-weight:700}.wxcal .c{aspect-ratio:1;border-radius:3px}.wxcal .c.x{border:1px dashed var(--line)}
.wxdays{display:grid;grid-template-columns:44px repeat(31,minmax(0,1fr));gap:3px;font-size:10.5px;color:var(--ink2);margin-bottom:4px}.wxdays span{text-align:center}
@media (max-width:640px){.wxcal,.wxdays{grid-template-columns:32px repeat(31,minmax(0,1fr));gap:1.5px;font-size:11px}.wxdays span:not(:nth-child(5n+2)){visibility:hidden}}
</style>"""


def _t(c, d=1):
    return theme.uv(c, 'temp', d, d, f'{c:.{d}f} °C')


def _dt(c, d=1):
    return theme.uv(c, 'dtemp', d, d, f'{c * 1.8:.{d}f} &#176;F')


def _hour(h):
    return 'midnight' if h == 0 else 'noon' if h == 12 else f'{h % 12} {"AM" if h < 12 else "PM"}'


def _series(dfl, k):
    s = dfl[k].dropna()
    return s.rolling('75min', min_periods=2).median().dropna() if k in SUSTAINED else s


def daily_table(df):
    dfl = bc.naive(df).sort_index()
    D = pd.DataFrame(index=pd.DatetimeIndex([]))
    cols = {}
    for k in ('temp_c', 'sal_psu', 'do_mgl', 'chl_ugl', 'trp_ppb', 'turb_ntu'):
        if k in dfl and dfl[k].notna().any():
            s = _series(dfl, k).resample('1D')
            cols[k] = s.mean()
            cols[k + '_min'] = s.min()
            cols[k + '_max'] = s.max()
    if cols:
        D = pd.DataFrame(cols)
    return D.dropna(how='all')


def typical(S, days=30):
    """'A typical day lately' cards (the big events tab keeps the extremes)."""
    df = S['df']
    end = df.index.max()
    L = bc.naive(df[df.index > end - pd.Timedelta(days=days)]).sort_index()
    D = daily_table(df[df.index > end - pd.Timedelta(days=days)])
    cards = []

    def card(h, t):
        cards.append(f'<div class="card insight"><div class="i-emoji"></div><div><h4>{h}</h4><p>{t}</p></div></div>')
    if 'temp_c' in D and D['temp_c'].notna().sum() >= 3:
        hr = L['temp_c'].groupby(L.index.hour).mean()
        sw = (D['temp_c_max'] - D['temp_c_min']).mean()
        card(f'Usually about {_t(D["temp_c"].mean(), 0)}',
             f'On an ordinary day lately the water changes by about {_dt(sw)}, warmest around {_hour(int(hr.idxmax()))} and coolest around {_hour(int(hr.idxmin()))}.')
    if 'sal_psu' in D and D['sal_psu'].notna().sum() >= 3:
        m = float(D['sal_psu'].median())
        e, n, _d = bc.sal_vibe(m)
        sw = float((D['sal_psu_max'] - D['sal_psu_min']).median())
        t = f'Salinity is usually about {m:.1f} PSU and moves by about {sw:.1f} PSU in a day.'
        tide = S.get('tide')
        if tide is not None and len(tide):
            tl = bc.naive(tide.to_frame('v'))['v'].sort_index()
            sal = L['sal_psu'].dropna()
            tv = tl.reindex(sal.index, method='nearest', tolerance=pd.Timedelta('40min'))
            ok = tv.notna()
            if ok.sum() > 200:
                hi, lo = sal[ok][tv[ok] >= tv[ok].quantile(.75)].median(), sal[ok][tv[ok] <= tv[ok].quantile(.25)].median()
                if abs(hi - lo) >= 0.3:
                    t += (f' The water is saltier near high tide ({hi:.1f}) than near low tide ({lo:.1f}), as seawater pushes in.' if hi > lo else
                          f' The water is fresher near high tide ({hi:.1f}) than near low tide ({lo:.1f}).')
        card(f'{n} water', t)
    if 'do_mgl' in D and D['do_mgl'].notna().sum() >= 3:
        hr = L['do_mgl'].groupby(L.index.hour).mean()
        lo, hi = D['do_mgl_min'].median(), D['do_mgl_max'].median()
        low_days = int((D['do_mgl_min'] < 5).sum())
        card(f'Oxygen usually {lo:.1f} to {hi:.1f} mg/L',
             f'Lowest around {_hour(int(hr.idxmin()))} and highest around {_hour(int(hr.idxmax()))}. '
             + (f'{low_days} of the last {int(D["do_mgl_min"].notna().sum())} days dipped below the 5 mg/L stress level.' if low_days else 'It stayed above the 5 mg/L stress level every day.'))
    if 'chl_ugl' in D and D['chl_ugl'].notna().sum() >= 3:
        m = float(D['chl_ugl'].median())
        lvl = 'low, clear water' if m < 2 else 'moderate' if m < 5 else 'elevated' if m < 10 else 'bloom level'
        card(f'Chlorophyll about {m:.1f} µg/L', f'A sign of how much algae is in the water: {lvl}.')
    if 'trp_ppb' in D and D['trp_ppb'].notna().sum() >= 3:
        m = float(D['trp_ppb'].median())
        card(f'Tryptophan about {m:.0f} ppb', 'This sensor\'s usual level lately. Rises well above it can point to sewage or runoff.')
    if 'turb_ntu' in D and D['turb_ntu'].notna().sum() >= 3:
        m = float(D['turb_ntu'].median())
        lvl = 'clear' if m < 5 else 'a little cloudy' if m < 20 else 'murky'
        card(f'Turbidity about {m:.1f} NTU', f'The water has been {lvl} on a typical day.')
    return ''.join(cards)


def every_day(df):
    """Month-by-day calendar with a picker, one button per measurement."""
    D = daily_table(df)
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

    def val(t, k):
        return D.loc[t, k] if t in D.index and k in D else np.nan

    def cell(style, tt):
        return f'<span class="c" style="{style}" data-uvt="{html.escape(tt)}"></span>'
    blocks = []
    if 'temp_c' in D and D['temp_c'].notna().any():
        lo, hi = float(D['temp_c'].min()), float(D['temp_c'].max())

        def c_t(t, d):
            v = val(t, 'temp_c')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            return cell(f'background:{theme.ramp_at(TEMP_RAMP, (v - lo) / ((hi - lo) or 1))}', f'{d}: average {{temp:{v:.2f}:1}}')
        key = f'<span>{_t(lo, 0)}</span><span class="gr" style="background:linear-gradient(90deg,{",".join(TEMP_RAMP)})"></span><span>{_t(hi, 0)}</span>'
        blocks.append(('How warm', 'Daily average water temperature.', key, grid(c_t)))
    if 'sal_psu' in D and D['sal_psu'].notna().any():
        def c_s(t, d):
            v = val(t, 'sal_psu')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            c = next(x for x in SAL_BANDS if v < x[0])
            return cell(f'background:{c[1]}', f'{d}: {c[2]}, average {v:.1f} PSU (range {val(t, "sal_psu_min"):.1f}–{val(t, "sal_psu_max"):.1f})')
        used = [b for b in SAL_BANDS if ((D['sal_psu'] < b[0]) & (D['sal_psu'] >= ([0] + [x[0] for x in SAL_BANDS])[SAL_BANDS.index(b)])).any()]
        lims = ['under 0.5', '0.5–5', '5–18', '18–30', '30+']
        key = ''.join(f'<span><i style="background:{c}"></i>{n} ({lims[SAL_BANDS.index((a, c, n))]} PSU)</span>' for a, c, n in used)
        blocks.append(('How salty', 'Daily average salinity.', key, grid(c_s)))
    if 'do_mgl' in D and D['do_mgl'].notna().any():
        def c_o(t, d):
            v = val(t, 'do_mgl_min')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            c = next(x for x in DO_BANDS if v < x[0])
            return cell(f'background:{c[1]}', f'{d}: {c[2].split(" (")[0]}, lowest {v:.1f} mg/L')
        used = [b for b in DO_BANDS if b[0] > float(D['do_mgl_min'].min())]
        key = ''.join(f'<span><i style="background:{c}"></i>{n}</span>' for _, c, n in used)
        blocks.append(('Oxygen', "Each day's lowest oxygen.", key, grid(c_o)))
    for k, name, unit, q in (('chl_ugl', 'Chlorophyll', 'µg/L', 'Daily average chlorophyll, a sign of how much algae is in the water.'),
                             ('trp_ppb', 'Tryptophan', 'ppb', 'Daily average tryptophan; rises can point to sewage or runoff.'),
                             ('turb_ntu', 'Turbidity', 'NTU', 'Daily average turbidity: how cloudy the water is.')):
        if k not in D or not D[k].notna().any():
            continue
        lo, hi = float(D[k].quantile(.02)), float(D[k].quantile(.98))
        ramp = RAMPS[k]
        dd = 1 if hi < 20 else 0

        def c_g(t, d, k=k, lo=lo, hi=hi, ramp=ramp, unit=unit, dd=dd):
            v = val(t, k)
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            return cell(f'background:{theme.ramp_at(ramp, min(max((v - lo) / ((hi - lo) or 1), 0), 1))}', f'{d}: average {v:.{dd}f} {unit}')
        key = f'<span>{lo:.{dd}f} {unit}</span><span class="gr" style="background:linear-gradient(90deg,{",".join(ramp)})"></span><span>{hi:.{dd}f}+ {unit}</span>'
        blocks.append((name, q, key, grid(c_g)))
    if not blocks:
        return ''
    blocks.sort(key=lambda b: b[0].lower())      # pills in alphabetical order
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(n)}</button>' for i, (n, *_r) in enumerate(blocks))
    body = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}"><p class="wxq">{q}</p><div class="wxkey">{k}</div>{g}</div>'
                   for i, (_, q, k, g) in enumerate(blocks))
    return CSS + f'<div class="mpick" id="mp-days"><div class="mpills-b">{pills}</div>{body}</div>'


def _daily_local(df, col):
    s = pd.to_numeric(df[col], errors='coerce') if col in df else pd.Series(dtype=float)
    s = bc.naive(s.to_frame('v'))['v'] if len(s) else s
    return s.resample('1D').mean()


def river_rain(df):
    """Daily salinity here, with Saco River flow and rain at Ram Island underneath, on one shared time axis."""
    import why
    sal = _daily_local(df, 'sal_psu').dropna()
    if len(sal) < 14:
        return None, {}
    src = why._sources()
    q = src.get('river')
    ram = src.get('ram')
    t0, t1 = sal.index.min(), sal.index.max()
    days = pd.date_range(t0, t1, freq='1D')
    x = [d.strftime('%Y-%m-%d') for d in days]
    sal = sal.reindex(days)
    data = [dict(type='scatter', mode='lines', x=x, y=[None if v != v else round(float(v), 2) for v in sal], line=dict(color='#0097A0', width=2.4),
                 name='Salinity', yaxis='y', hovertemplate='%{x|%b %-d}: %{y:.1f} PSU<extra>salinity</extra>')]
    lay = dict(height=520, margin=dict(l=70, r=20, t=10, b=40), showlegend=False, hovermode='x unified', xaxis=dict(type='date', anchor='y3'),
               yaxis=dict(title='Salinity (PSU)', domain=[0.56, 1]))
    info = {}
    if q is not None:
        qq = q.reindex(days)
        data.append(dict(type='bar', x=x, y=[None if v != v else int(v) for v in qq], meta='flow', marker=dict(color='#0096D6'), yaxis='y2',
                         name='Saco River flow', hovertemplate='%{y:,.0f} FLOWU<extra>river</extra>'))
        lay['yaxis2'] = dict(title='River (FLOWU)', domain=[0.29, 0.51], rangemode='tozero')
        j = pd.concat([sal.rename('s'), np.log(qq).rename('q')], axis=1).dropna()
        if len(j) > 20:
            r = [j.s.corr(j.q.shift(L)) for L in range(0, 8)]
            info['lag'] = int(np.nanargmin(r))
            info['r'] = float(np.nanmin(r))
    if ram is not None and 'ram_rain_mm' in ram:
        rr = pd.to_numeric(ram['ram_rain_mm'], errors='coerce').resample('1D').sum(min_count=200).reindex(days)
        data.append(dict(type='bar', x=x, y=[None if v != v else round(float(v), 1) for v in rr], meta='rain', marker=dict(color='#163E70'), yaxis='y3',
                         name='Rain at Ram Island', hovertemplate='%{y:.2f} RUNIT<extra>rain</extra>'))
        lay['yaxis3'] = dict(title='Rain (RUNIT)', domain=[0, 0.24], rangemode='tozero')
    else:
        lay['xaxis']['anchor'] = 'y2'
    return dict(data=data, layout=lay), info


def vs_offshore(df):
    """Daily water temperature here against NOAA buoy 44007, 12 miles offshore, and the difference."""
    import why
    nd = why._sources().get('ndbc')
    me = _daily_local(df, 'temp_c').dropna()
    if nd is None or len(me) < 14:
        return None, {}
    off = pd.to_numeric(nd['wtmp_c'], errors='coerce')
    j = pd.concat([me.rename('me'), off.rename('off')], axis=1).dropna()
    if len(j) < 14:
        return None, {}
    x = [d.strftime('%Y-%m-%d') for d in j.index]
    diff = j.me - j.off
    data = [dict(type='scatter', mode='lines', x=x, y=[round(float(v), 2) for v in j.off], meta='temp', line=dict(color='#163E70', width=2.2), name='NOAA buoy 44007, offshore',
                 hovertemplate='%{y:.1f} TUNIT<extra>offshore</extra>'),
            dict(type='scatter', mode='lines', x=x, y=[round(float(v), 2) for v in j.me], meta='temp', line=dict(color='#F79026', width=2.4), name=bc.SITE_SHORT,
                 hovertemplate='%{y:.1f} TUNIT<extra>' + html.escape(bc.SITE_SHORT) + '</extra>'),
            dict(type='bar', x=x, y=[round(float(v), 2) for v in diff], meta='dtemp', yaxis='y2', showlegend=False, name='Difference',
                 marker=dict(color=['#F26649' if v > 0 else '#0096D6' for v in diff]), hovertemplate='%{y:+.1f} TUNIT<extra>here minus offshore</extra>')]
    lay = dict(height=460, margin=dict(l=70, r=20, t=40, b=40), hovermode='x unified', legend=dict(orientation='h', y=1.1, x=0),
               xaxis=dict(type='date', anchor='y2'), yaxis=dict(title='Water temp (TUNIT)', domain=[0.38, 1]),
               yaxis2=dict(title='Here minus offshore', domain=[0, 0.3], zeroline=True, zerolinecolor='#9AA5AA'))
    first, last = diff[:30], diff[-30:]
    return dict(data=data, layout=lay), dict(n=len(j), a=float(first.mean()), a_when=f'{first.index[0]:%B}', b=float(last.mean()), b_when='the last 30 days')


def salt_tide(S, days=4, history=60):
    """Salinity drawn over the tide at the Saco River entrance (NOAA predictions). Opens on the last few days;
    drag the chart or the strip underneath to go back through the last two months."""
    df = bc.naive(S['df']).sort_index()
    if 'sal_psu' not in df or not len(S.get('tide', [])):
        return None, {}
    sal = pd.to_numeric(df['sal_psu'], errors='coerce').dropna()
    if len(sal) < 50:
        return None, {}
    end = sal.index.max()
    sal = sal[sal.index > end - pd.Timedelta(days=history)]
    recent = sal[sal.index > end - pd.Timedelta(days=days)]
    t = bc.naive(S['tide'].to_frame('v'))['v'].sort_index()
    t = t[~t.index.duplicated()]
    t = t[(t.index >= sal.index.min() - pd.Timedelta(hours=1)) & (t.index <= end + pd.Timedelta(hours=1))]
    if len(t) < 12:
        return None, {}
    fine = pd.date_range(t.index.min(), t.index.max(), freq='15min')
    tt = t.reindex(t.index.union(fine)).interpolate('pchip', limit_area='inside').reindex(fine)
    fx = lambda ix: [x.strftime('%Y-%m-%d %H:%M') for x in ix]
    # break the salinity line where readings are missing for more than an hour, instead of drawing a straight line across the gap
    gap = sal.index.to_series().diff() > pd.Timedelta(hours=1)
    xs, ys = [], []
    for ts, v, g in zip(sal.index, sal.values, gap.values):
        if g:
            xs.append(ts - pd.Timedelta(minutes=1)); ys.append(None)
        xs.append(ts); ys.append(round(float(v), 2))
    data = [dict(type='scatter', mode='lines', x=fx(tt.index), y=[None if v != v else round(float(v), 3) for v in tt], meta='len', yaxis='y2', fill='tozeroy',
                 fillcolor='rgba(143,207,224,.3)', line=dict(color='rgba(22,62,112,.35)', width=1), name='Tide at the Saco River entrance',
                 hovertemplate='tide %{y:.1f} LUNIT<extra></extra>'),
            dict(type='scatter', mode='lines', x=fx(pd.DatetimeIndex(xs)), y=ys, connectgaps=False, line=dict(color='#F26649', width=2.4), name='Salinity here',
                 hovertemplate='%{y:.1f} PSU<extra>salinity</extra>')]
    x0 = (end - pd.Timedelta(days=days)).strftime('%Y-%m-%d %H:%M')
    x1 = (end + pd.Timedelta(hours=2)).strftime('%Y-%m-%d %H:%M')
    lay = dict(height=430, margin=dict(l=60, r=60, t=40, b=30), hovermode='x unified', legend=dict(orientation='h', y=1.14, x=0), dragmode='pan',
               xaxis=dict(type='date', range=[x0, x1], rangeslider=dict(visible=True, thickness=.12, bgcolor='#F6F5F0')),
               yaxis=dict(title='Salinity (PSU)', range=[0, max(1.0, float(sal.quantile(.995)) * 1.08)], fixedrange=True),
               yaxis2=dict(title='Tide (LUNIT)', overlaying='y', side='right', showgrid=False, tickmode='auto', nticks=6, tickformat='.0f', fixedrange=True))
    return dict(data=data, layout=lay), dict(mx=float(recent.max()), mn=float(recent.min()))


def oxygen_temp(df):
    """Daily oxygen against daily water temperature, with the most oxygen seawater can hold at each temperature (100% saturation)."""
    d = bc.naive(df)
    if not {'do_mgl', 'temp_c'} <= set(d.columns):
        return None, {}
    x = d[['do_mgl', 'temp_c']].apply(pd.to_numeric, errors='coerce').resample('1D').mean().dropna()
    if len(x) < 20:
        return None, {}
    sal = float(pd.to_numeric(d.get('sal_psu', pd.Series([30.0])), errors='coerce').median() or 30)
    tc = np.linspace(x.temp_c.min() - .5, x.temp_c.max() + .5, 40)
    Tk = tc + 273.15     # Benson & Krause (APHA) oxygen solubility
    lnC = (-139.34411 + 1.575701e5 / Tk - 6.642308e7 / Tk ** 2 + 1.2438e10 / Tk ** 3 - 8.621949e11 / Tk ** 4
           - sal * (0.017674 - 10.754 / Tk + 2140.7 / Tk ** 2))
    months = x.index.strftime('%b %-d, %Y')
    data = [dict(type='scatter', mode='lines', x=[round(float(v), 2) for v in tc], y=[round(float(v), 2) for v in np.exp(lnC)], xmeta='temp',
                 line=dict(color='#163E70', width=2.5), name='The most the water can hold (100%)', hoverinfo='skip'),
            dict(type='scatter', mode='markers', x=[round(float(v), 2) for v in x.temp_c], y=[round(float(v), 2) for v in x.do_mgl], xmeta='temp',
                 marker=dict(size=9, color='#2E9B80', opacity=.75, line=dict(color='#fff', width=1)), name='One day', text=list(months),
                 hovertemplate='%{text}<br>%{x:.1f} TUNIT · %{y:.1f} mg/L<extra></extra>')]
    lay = dict(height=360, margin=dict(l=60, r=20, t=40, b=50), legend=dict(orientation='h', y=1.14, x=0),
               xaxis=dict(title='Daily average water temperature (TUNIT)'), yaxis=dict(title='Oxygen (mg/L)'))
    return dict(data=data, layout=lay), {}


def tide_clock(df, days=31):
    """For each measure, every hour of the last month (one row per day): the tide arrives about 50 minutes later each day, so its marks slide across the hours."""
    d = bc.naive(df)
    out = []
    for col, name, unit, meta, scale in (('sal_psu', 'Salinity', 'PSU', None, [[0, '#E6F3F8'], [.5, '#0096D6'], [1, '#163E70']]),
                                          ('temp_c', 'Water temperature', 'TUNIT', 'temp', [[0, '#FFF3E0'], [.5, '#F79026'], [1, '#B04530']]),
                                          ('do_pct', 'Oxygen saturation', '%', None, [[0, '#E8F6F3'], [.5, '#2E9B80'], [1, '#1F4E43']]),
                                          ('turb_ntu', 'Turbidity', 'NTU', None, [[0, '#F7F3DF'], [.5, '#B8A23C'], [1, '#5C4F12']])):
        if col not in d:
            continue
        s = pd.to_numeric(d[col], errors='coerce').dropna()
        s = s[s.index > s.index.max() - pd.Timedelta(days=days)]
        if len(s) < 24 * 10:
            continue
        hm = s.groupby([s.index.date, s.index.hour]).mean().unstack().reindex(columns=range(24))
        lbl = [f'{(h % 12) or 12} {"am" if h < 12 else "pm"}' for h in range(24)]
        z = [[None if v != v else round(float(v), 2) for v in row] for row in hm.values]
        out.append((col, name, dict(data=[dict(type='heatmap', z=z, x=lbl, y=[pd.Timestamp(x).strftime('%b %-d') for x in hm.index], xgap=1, ygap=1, meta=meta,
                                               colorscale=scale, colorbar=dict(title=dict(text=unit), thickness=10),
                                               zmin=float(s.quantile(.02)), zmax=float(s.quantile(.98)), hovertemplate='%{y}, %{x}: %{z:.1f} ' + unit + '<extra></extra>')],
                                    layout=dict(height=540, margin=dict(l=70, r=10, t=10, b=80), xaxis=dict(type='category', tickangle=-45, title=dict(text='Hour of the day', standoff=14)),
                                                yaxis=dict(type='category', autorange='reversed', nticks=12)))))
    return out