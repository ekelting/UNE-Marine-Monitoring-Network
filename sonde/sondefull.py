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
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(n)}</button>' for i, (n, *_r) in enumerate(blocks))
    body = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}"><p class="wxq">{q}</p><div class="wxkey">{k}</div>{g}</div>'
                   for i, (_, q, k, g) in enumerate(blocks))
    return CSS + f'<div class="mpick" id="mp-days"><div class="mpills-b">{pills}</div>{body}</div>'
