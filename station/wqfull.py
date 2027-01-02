"""Water-quality station pages built by station/ (the Fathom buoy): 'A typical day lately' and the day-by-day calendar,
in the same style as the weather, marsh, pond, and wave-buoy pages."""
import html

import numpy as np
import pandas as pd

import core as bc
import theme

TEMP_RAMP = ['#163E70', '#0096D6', '#7DB7D2', '#FCE6B6', '#F79026', '#F26649']
RAMPS = {'cdom_ppb': ['#F5EEDC', '#C9A66B', '#7A5420'], 'chl_ugl': ['#F2F7D6', '#C4D82E', '#2E9B80', '#1F6E5B'], 'trp_ppb': ['#F2DCEF', '#C77BBF', '#9E3D96'], 'turb_ntu': ['#E6F3F8', '#C9B37E', '#81720F']}
SAL_BANDS = [(0.5, '#F2F8F8', 'fresh'), (5, '#DDF0F1', 'barely salty'), (18, '#8ECFD2', 'brackish'), (30, '#0097A0', 'salty'), (99, '#00717A', 'seawater')]
DOP_BANDS = [(60, '#F26649', 'low (under 60%)'), (80, '#F7B05B', 'fair (60–80%)'), (110, '#A7CE3F', 'healthy (80–110%)'), (999, '#2E9B80', 'extra from algae (110%+)')]
DO_BANDS = [(2, '#C2410C', 'hypoxic (under 2 mg/L)'), (5, '#F26649', 'stressful (2–5)'), (6, '#F7B05B', 'fair (5–6)'), (8, '#A7CE3F', 'healthy (6–8)'), (99, '#3F7A1E', 'plenty (8+)')]
SUSTAINED = ('cdom_ppb',)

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
    for k in ('water_temp_c', 'sal_psu', 'do_pct', 'cdom_ppb'):
        if k in dfl and dfl[k].notna().any():
            s = _series(dfl, k).resample('1D')
            cols[k] = s.mean()
            cols[k + '_min'] = s.min()
            cols[k + '_max'] = s.max()
    if cols:
        D = pd.DataFrame(cols)
    return D.dropna(how='all')


def typical(df, days=30):
    """'A typical day' cards from the last 30 days the buoy reported (the big events tab keeps the extremes)."""
    end = df.index.max()
    L = bc.naive(df[df.index > end - pd.Timedelta(days=days)]).sort_index()
    D = daily_table(df[df.index > end - pd.Timedelta(days=days)])
    cards = []

    def card(h, t):
        cards.append(f'<div class="card insight"><div class="i-emoji"></div><div><h4>{h}</h4><p>{t}</p></div></div>')
    if 'water_temp_c' in D and D['water_temp_c'].notna().sum() >= 3:
        hr = L['water_temp_c'].groupby(L.index.hour).mean()
        sw = (D['water_temp_c_max'] - D['water_temp_c_min']).mean()
        card(f'Usually about {_t(D["water_temp_c"].mean(), 0)}',
             f'On an ordinary day the water changed by about {_dt(sw)}, warmest around {_hour(int(hr.idxmax()))} and coolest around {_hour(int(hr.idxmin()))}.')
    if 'sal_psu' in D and D['sal_psu'].notna().sum() >= 3:
        m = float(D['sal_psu'].median())
        sw = float((D['sal_psu_max'] - D['sal_psu_min']).median())
        card(f'Salinity about {m:.1f} PSU', f'Close to full-strength seawater, moving by about {sw:.1f} PSU in a day as the tide and the Saco River mix.' if m >= 28 else
             f'Moving by about {sw:.1f} PSU in a day as the tide and the Saco River mix.')
    if 'do_pct' in D and D['do_pct'].notna().sum() >= 3:
        hr = L['do_pct'].groupby(L.index.hour).mean()
        lo, hi = D['do_pct_min'].median(), D['do_pct_max'].median()
        card(f'Oxygen usually {lo:.0f}% to {hi:.0f}% of saturation',
             f'Lowest around {_hour(int(hr.idxmin()))} and highest around {_hour(int(hr.idxmax()))}. Near 100% means the water holds as much oxygen as it can at that temperature.')
    if 'cdom_ppb' in D and D['cdom_ppb'].notna().sum() >= 3:
        m = float(D['cdom_ppb'].median())
        card(f'Dissolved organic matter about {m:.1f} ppb', 'Tea-colored material from marshes, forests, and rivers; it rises when river water reaches the buoy.')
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
    if 'water_temp_c' in D and D['water_temp_c'].notna().any():
        lo, hi = float(D['water_temp_c'].min()), float(D['water_temp_c'].max())

        def c_t(t, d):
            v = val(t, 'water_temp_c')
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
    if 'do_pct' in D and D['do_pct'].notna().any():
        def c_o(t, d):
            v = val(t, 'do_pct_min')
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            c = next(x for x in DOP_BANDS if v < x[0])
            return cell(f'background:{c[1]}', f'{d}: {c[2].split(" (")[0]}, lowest {v:.0f}% of saturation')
        key = ''.join(f'<span><i style="background:{c}"></i>{n}</span>' for _, c, n in DOP_BANDS)
        blocks.append(('Oxygen', "Each day's lowest oxygen, as a share of what the water can hold.", key, grid(c_o)))
    for k, name, unit, q in (('cdom_ppb', 'Organic matter', 'ppb', 'Daily average dissolved organic matter (CDOM), which rises when river water reaches the buoy.'),):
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
