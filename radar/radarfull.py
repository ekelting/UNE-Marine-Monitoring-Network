"""Radar page, in the style of the other instrument pages: a typical day lately, big events with why,
and a day-by-day calendar for the full record."""
import html
import importlib.util
import os

import numpy as np
import pandas as pd

import theme

TZ = 'America/New_York'
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('sondewhy', os.path.join(HERE, '..', 'sonde', 'why.py'))
why = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(why)

ROUGH = ['#BFE0EC', '#0096D6', '#675894', '#F79026', '#F26649']
WHITE = ['#F0EEF6', '#A79FC9', '#675894']
BOATS = ['#E6F3F8', '#7DB7D2', '#163E70']
COMP = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']
WORDS = ['north', 'north-northeast', 'northeast', 'east-northeast', 'east', 'east-southeast', 'southeast', 'south-southeast',
         'south', 'south-southwest', 'southwest', 'west-southwest', 'west', 'west-northwest', 'northwest', 'north-northwest']

CSS = """<style>
.wxq{font-size:13px;color:var(--ink2);margin:0 0 6px}
.wxkey{display:flex;gap:8px 18px;flex-wrap:wrap;justify-content:center;width:fit-content;max-width:100%;margin:10px auto 14px;padding:8px 16px;background:var(--paper,#F6F5F0);border:1px solid var(--line);border-radius:10px;font-size:12.5px;font-weight:600;color:var(--ink)}
.wxkey .gr{display:inline-block;width:150px;height:8px;border-radius:4px;align-self:center}
.wxcal{display:grid;grid-template-columns:44px repeat(31,minmax(0,1fr));gap:3px;align-items:center;margin-bottom:3px;font-size:13px}
.wxcal .m{font-weight:700}.wxcal .c{aspect-ratio:1;border-radius:3px}.wxcal .c.x{border:1px dashed var(--line)}
.wxdays{display:grid;grid-template-columns:44px repeat(31,minmax(0,1fr));gap:3px;font-size:10.5px;color:var(--ink2);margin-bottom:4px}.wxdays span{text-align:center}
@media (max-width:640px){.wxcal,.wxdays{grid-template-columns:32px repeat(31,minmax(0,1fr));gap:1.5px;font-size:11px}.wxdays span:not(:nth-child(5n+2)){visibility:hidden}}
</style>"""


def _km2(m2, d=2):
    v = m2 / 1e6
    return theme.uv(v, 'area', d, d, f'{v:.{d}f} km²')


def _mph(ms, d=0):
    return theme.uv(ms, 'speed', d, d, f'{ms:.{d}f} m/s')


def _hour(h):
    return 'midnight' if h == 0 else 'noon' if h == 12 else f'{h % 12} {"AM" if h < 12 else "PM"}'


def prep(ok):
    """Good scans on local time, with rain/sea-clutter scans (over 30% of the circle 'active') left out."""
    L = ok.copy()
    if 'active_pct' in L:
        ap = L['active_pct'].astype(float)
        L = L[ap.notna() & (ap <= 30)]
    L.index = pd.DatetimeIndex(L['t']).tz_convert(TZ).tz_localize(None)
    return L[~L.index.duplicated(keep='first')].sort_index()


def daily(L):
    g = L.resample('1D')
    D = pd.DataFrame({'rough': g['sparkle_ring_pct'].mean(), 'white': g['whitewater_m2'].mean() if 'whitewater_m2' in L else np.nan,
                      'boats': g['n_tracks'].mean(), 'scans': g['sparkle_ring_pct'].count()})
    return D[D['scans'] >= 6]


def typical(L, days=30):
    R = L[L.index > L.index.max() - pd.Timedelta(days=days)]
    D = daily(R)
    cards = []

    def card(h, t):
        cards.append(f'<div class="card insight"><div class="i-emoji"></div><div><h4>{h}</h4><p>{t}</p></div></div>')
    if len(D) >= 5:
        m = float(R['sparkle_ring_pct'].median())
        rough = int((D['rough'] >= 10).sum())
        card(f'Sea roughness usually about {m:.1f}%', f'The share of open water that bounces the radar back. {rough} of the last {len(D)} days averaged over 10%, which means a choppy, windy sea.')
        if 'whitewater_m2' in R and R['whitewater_m2'].notna().any():
            card(f'Whitewater usually about {_km2(R["whitewater_m2"].median())}', 'Breaking water along the shore, above what the radar sees on a calm day.')
        hr = R['n_tracks'].groupby(R.index.hour).mean()
        card(f'About {R["n_tracks"].mean():.1f} boats per scan', f'Busiest around {_hour(int(hr.idxmax()))} and quietest around {_hour(int(hr.idxmin()))}.')
        card(f'{int(D["scans"].sum()):,} scans in the last 30 days', f'About {D["scans"].mean():.0f} a day; scans cluttered by rain are left out.')
    return ''.join(cards)


def every_day(L):
    D = daily(L)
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
        return D.loc[t, k] if t in D.index else np.nan

    def ramp_block(k, ramp, lo, hi, tip, keylo, keyhi):
        def c(t, d):
            v = val(t, k)
            if not np.isfinite(v):
                return '<span class="c x"></span>'
            return f'<span class="c" style="background:{theme.ramp_at(ramp, min(max((v - lo) / ((hi - lo) or 1), 0), 1))}" data-uvt="{html.escape(tip(d, v))}"></span>'
        key = f'<span>{keylo}</span><span class="gr" style="background:linear-gradient(90deg,{",".join(ramp)})"></span><span>{keyhi}</span>'
        return key, grid(c)
    blocks = []
    hi = float(D['rough'].quantile(.98))
    blocks.append(('Sea roughness', 'Daily average share of the open water that bounced the radar back.', *ramp_block('rough', ROUGH, 0, hi, lambda d, v: f'{d}: {v:.1f}%', '0% glassy', f'{hi:.0f}%+ rough')))
    if D['white'].notna().any():
        hw = float(D['white'].quantile(.98))
        blocks.append(('Whitewater', 'Daily average breaking water along the shore, above a calm day.',
                       *ramp_block('white', WHITE, 0, hw, lambda d, v: f'{d}: {{area:{v / 1e6:.3f}:2}}', theme.uv(0, 'area', 0, 0, '0 km²'), _km2(hw) + '+')))
    hb = float(D['boats'].quantile(.98)) or 1
    blocks.append(('Boats', 'Daily average number of moving targets per scan.', *ramp_block('boats', BOATS, 0, hb, lambda d, v: f'{d}: {v:.1f} per scan', '0', f'{hb:.0f}+ per scan')))
    blocks.append(('Scans received', 'How many hourly scans arrived each day (24 is a full day).', *ramp_block('scans', ['#F6F5F0', '#A79FC9', '#4E4170'], 0, 24, lambda d, v: f'{d}: {v:.0f} scans', '0', '24')))
    blocks.sort(key=lambda b: b[0].lower())      # pills in alphabetical order
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(n)}</button>' for i, (n, *_r) in enumerate(blocks))
    body = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}"><p class="wxq">{q}</p><div class="wxkey">{k}</div>{g}</div>'
                   for i, (_, q, k, g) in enumerate(blocks))
    return CSS + f'<div class="mpick" id="mp-days"><div class="mpills-b">{pills}</div>{body}</div>'


def _wind(a, b):
    ri = why._sources().get('ram')
    if ri is None or 'ram_wind_speed' not in ri:
        return []
    w = ri.loc[a:b]
    if len(w) < 10:
        return []
    th = np.radians(w['ram_wind_direction'].dropna())
    ang = (np.degrees(np.arctan2(np.sin(th).mean(), np.cos(th).mean())) + 360) % 360 if len(th) else np.nan
    frm = f', mostly from the {WORDS[int(round(ang / 22.5)) % 16]}' if np.isfinite(ang) else ''
    return [theme.H(f'Wind at Ram Island averaged {_mph(w["ram_wind_speed"].mean())}{frm}, with gusts up to {_mph(w["ram_wind_gust"].max())}.')]


def records(L):
    """(groups, backs) for theme.record_cards."""
    D = daily(L)
    groups, backs = [], {}
    if not len(D):
        return groups, backs
    src = 'What was going on, from UNE Ram Island weather, the Camp Ellis wave buoy, and the tide at Portland.'
    ph = why._sources().get('pwm_tide')
    tide = ph['pred_m'] if ph is not None else None

    def peak(day, col):
        x = L.loc[day:day + pd.Timedelta('23h59min'), col].dropna()
        return x.idxmax() if len(x) else None
    # roughest sea
    top = D['rough'].nlargest(3)
    groups.append(('Roughest sea', [(f'{t:%b %-d, %Y}', f'{v:.0f}% of the water') for t, v in top.items()]))
    day = top.index[0]
    t = peak(day, 'sparkle_ring_pct')
    out = [f'Roughest at {t:%-I %p}.'] if t is not None else []
    out += _wind(day, day + pd.Timedelta('23h59min'))
    wv = why._waves(day)
    if wv:
        out.append(f'Waves at the Camp Ellis buoy reached {wv[0]:.1f} ft' + (f' from the {wv[1]}.' if wv[1] else '.'))
    out.append('Radar bounces off small, steep waves, so a windy day looks rough even before the big waves arrive.')
    backs['Roughest sea'] = (f'Why {day:%b %-d}?', [theme.unitize(x) if not hasattr(x, '__html__') else x for x in out], src)
    # most whitewater
    if D['white'].notna().any():
        top = D['white'].nlargest(3)
        groups.append(('Most whitewater', [(f'{t:%b %-d, %Y}', _km2(v)) for t, v in top.items()]))
        day = top.index[0]
        t = peak(day, 'whitewater_m2')
        out = [f'Most at {t:%-I %p}' + (f', {why._tide_stage(tide, t)}.' if t is not None and tide is not None and why._tide_stage(tide, t) else '.')] if t is not None else []
        out += _wind(day, day + pd.Timedelta('23h59min'))
        wv = why._waves(day)
        if wv:
            out.append(f'Waves at the Camp Ellis buoy reached {wv[0]:.1f} ft' + (': big enough to break all along the shore.' if wv[0] >= 4 else '.'))
        if t is not None and tide is not None and why._tide_stage(tide, t) == 'near low tide':
            out.append('At low tide the water over the bars and ledges is shallow, so more waves break.')
        backs['Most whitewater'] = (f'Why {day:%b %-d}?', [theme.unitize(x) if not hasattr(x, '__html__') else x for x in out], src)
    # busiest day for boats
    top = D['boats'].nlargest(3)
    groups.append(('Busiest day for boats', [(f'{t:%b %-d, %Y}', f'{v:.1f} per scan') for t, v in top.items()]))
    day = top.index[0]
    x = L.loc[day:day + pd.Timedelta('23h59min'), 'n_tracks']
    out = [f'A {day:%A}' + (', on the weekend.' if day.dayofweek >= 5 else '.')]
    if len(x):
        out.append(f'Busiest around {_hour(int(x.idxmax().hour))}, with {int(x.max())} moving targets in one scan.')
    out += _wind(day, day + pd.Timedelta('23h59min'))
    wv = why._waves(day)
    if wv and wv[0] < 2.5:
        out.append(f'Calm water: waves stayed under {np.ceil(wv[0] * 2) / 2:.1f} ft at the Camp Ellis buoy.')
    out.append('The radar counts anything that moves steadily across the water, so a few of these may not be boats.')
    backs['Busiest day for boats'] = (f'Why {day:%b %-d}?', [theme.unitize(x) if not hasattr(x, '__html__') else x for x in out], src)
    # calmest day
    top = D['rough'].nsmallest(3)
    groups.append(('Calmest sea', [(f'{t:%b %-d, %Y}', f'{v:.1f}% of the water') for t, v in top.items()]))
    day = top.index[0]
    out = _wind(day, day + pd.Timedelta('23h59min'))
    wv = why._waves(day)
    if wv:
        out.append(f'Waves at the Camp Ellis buoy only reached {wv[0]:.1f} ft.')
    out.append('With little wind there are few ripples for the radar to bounce off, so the sea looks dark.')
    if out:
        backs['Calmest sea'] = (f'Why {day:%b %-d}?', [theme.unitize(x) if not hasattr(x, '__html__') else x for x in out], src)
    return groups, backs
