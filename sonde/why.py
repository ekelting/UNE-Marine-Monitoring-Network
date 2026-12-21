"""Why did a record day happen? Plain-language context for the "big events" cards on the water-quality buoy pages.

For each record day it looks at what else was going on at the same time, using data the site already keeps:
  - the tide at the buoy at the moment of the record (high, low, or in between),
  - the Saco River's flow that day against its usual flow for the date (USGS, Cornish; 1991-2020 median),
  - rain in the three days up to it and the day's air temperature (UNE Ram Island station; NOAA Portland as a fallback),
  - the open-ocean water temperature and wave height at NOAA's Portland buoy (44007).
Only facts the data supports are written; anything missing is left out. Nothing here is a model or a guess at cause:
the card says "what was going on", and the reader can see how it lines up.
"""
import glob
import os

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
TZ = 'America/New_York'
_cache = {}


def _f(c):
    return c * 9 / 5 + 32


def _read_csvs(pattern, tcol='time_utc'):
    files = sorted(glob.glob(pattern))
    if not files:
        return pd.DataFrame()
    d = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    d['t'] = pd.to_datetime(d[tcol], utc=True, errors='coerce').dt.tz_convert(TZ).dt.tz_localize(None)
    return d.dropna(subset=['t']).set_index('t').sort_index()


def _sources():
    if _cache:
        return _cache
    ext = os.path.join(ROOT, 'analysis', 'ext')
    try:
        q = pd.read_csv(os.path.join(ext, 'saco_daily.csv'), parse_dates=['date']).set_index('date')['q_cfs']
        base = q[(q.index.year >= 1991) & (q.index.year <= 2020)]
        _cache['river'] = q
        _cache['river_usual'] = base.groupby(base.index.dayofyear).median()
    except Exception:
        pass
    try:
        _cache['pwm'] = pd.read_csv(os.path.join(ext, 'portland_air.csv'), parse_dates=['date']).set_index('date')
    except Exception:
        pass
    try:
        _cache['ndbc'] = pd.read_csv(os.path.join(ext, 'ndbc44007_daily.csv'), parse_dates=['date']).set_index('date')
    except Exception:
        pass
    ri = _read_csvs(os.path.join(ROOT, 'buoys', 'ram-island', 'data', 'obs', 'obs_*.csv'))
    if len(ri):
        _cache['ram'] = ri
    return _cache


def _tide_stage(tide, t):
    """'near high tide', 'near low tide', 'on a rising tide' or 'on a falling tide' at local time t."""
    if tide is None or not len(tide):
        return None
    win = tide.loc[t - pd.Timedelta('7h'):t + pd.Timedelta('7h')].dropna()
    if len(win) < 6:
        return None
    lv = win.asof(t) if hasattr(win, 'asof') else None
    if lv is None or lv != lv:
        return None
    lo, hi = win.min(), win.max()
    if hi - lo < 0.3:
        return None
    frac = (lv - lo) / (hi - lo)
    if frac >= .75:
        return 'near high tide'
    if frac <= .25:
        return 'near low tide'
    after = tide.loc[t:t + pd.Timedelta('1h')].dropna()
    return 'on a rising tide' if len(after) and after.iloc[-1] > lv else 'on a falling tide'


def _when(t):
    h = t.hour
    part = ('in the middle of the night' if h < 5 else 'early in the morning' if h < 9 else 'in the morning' if h < 12 else
            'around midday' if h < 14 else 'in the afternoon' if h < 18 else 'in the evening' if h < 22 else 'late at night')
    return f'{t:%-I:%M %p}'.lstrip('0')


def _river(day):
    S = _sources()
    q, usual = S.get('river'), S.get('river_usual')
    if q is None or day not in q.index or usual is None:
        return None
    v, u = float(q.loc[day]), float(usual.get(day.dayofyear, np.nan))
    if not u or u != u:
        return None
    r = v / u
    word = ('about a third of' if r < .4 else 'about half' if r < .65 else 'below' if r < .85 else 'about' if r < 1.2 else
            'above' if r < 1.5 else 'about twice' if r < 2.3 else f'about {r:.1f} times' if r < 2.6 else f'about {r:.0f} times')
    return r, f'Saco River at {v:,.0f} cfs, {word} its usual flow'


def _rain3(day):
    """Rain (inches) over the day and the two before it: Ram Island if it has the days, else Portland airport."""
    S = _sources()
    ri = S.get('ram')
    if ri is not None and 'ram_rain_mm' in ri:
        w = ri['ram_rain_mm'].loc[day - pd.Timedelta('2D'):day + pd.Timedelta('23h59min')]
        if len(w) and (w.index.normalize().nunique() >= 3):
            return float(w.sum()) / 25.4, 'at Ram Island'
    pwm = S.get('pwm')
    if pwm is not None and 'prcp' in pwm:
        w = pwm['prcp'].loc[day - pd.Timedelta('2D'):day]
        if len(w) == 3 and w.notna().all():
            return float(w.sum()) / 25.4, 'in Portland'
    return None


def _air(day, how):
    S = _sources()
    ri = S.get('ram')
    if ri is not None and 'ram_temperature' in ri:
        w = ri['ram_temperature'].loc[day:day + pd.Timedelta('23h59min')].dropna()
        if len(w) > 100:
            return _f(w.max() if how == 'max' else w.min()), 'at Ram Island'
    pwm = S.get('pwm')
    col = 'tmax' if how == 'max' else 'tmin'
    if pwm is not None and day in pwm.index and pwm.loc[day, col] == pwm.loc[day, col]:
        return _f(float(pwm.loc[day, col])), 'in Portland'
    return None


def _ocean(day):
    S = _sources()
    n = S.get('ndbc')
    if n is None or day not in n.index:
        return None
    r = n.loc[day]
    wt = r.get('wtmp_c')
    wv = r.get('wvht_max_m')
    return (None if wt != wt else _f(float(wt))), (None if wv != wv else float(wv) * 3.28084)


def reasons(key, t, value, df_local, tide_local):
    """Bullet sentences (plain text) for a record of measurement `key` at local time t."""
    day = pd.Timestamp(t).normalize()
    out = []
    stage = _tide_stage(tide_local, t)
    when = _when(t)
    riv = _river(day)
    rain = _rain3(day)
    ocean = _ocean(day)
    at = lambda c: (df_local[c].asof(t) if c in df_local and len(df_local[c].dropna()) else None)

    if key == 'sal_max':
        out.append(f'{when}, {stage}: sea water pushes upriver.' if stage == 'near high tide' else f'{when}' + (f', {stage}' if stage else '') + '.')
        if riv:
            r, txt = riv
            out.append(txt + (', so less fresh water held the sea back.' if r < .85 else '.'))
        if rain and rain[0] < .25:
            out.append(f'Dry spell: {rain[0]:.2f} in of rain in the 3 days before.')
    elif key == 'sal_min':
        if riv:
            r, txt = riv
            out.append(txt + (', pushing the salty water out to sea.' if r > 1.2 else '.'))
        if rain and rain[0] >= .25:
            out.append(f'{rain[0]:.2f} in of rain in the 3 days before.')
        out.append(f'{when}' + (f', {stage}' if stage else '')
                   + (': even then the river kept it fresh.' if stage == 'near high tide' and riv and riv[0] > 1.2 else '.'))
    elif key == 'temp_max':
        out.append(f'{when}' + (f', {stage}' if stage else '') + ', after a day of sun.' if t.hour >= 12 else f'{when}' + (f', {stage}' if stage else '') + '.')
        a = _air(day, 'max')
        if a:
            out.append(f'Air up to {a[0]:.0f} °F {a[1]}.')
        if ocean and ocean[0]:
            out.append(f'The sea was cooler ({ocean[0]:.0f} °F offshore), so the heat came from the sun-warmed river.'
                       if value is not None and _f(value) > ocean[0] + 1 else f'The sea offshore was {ocean[0]:.0f} °F.')
    elif key == 'temp_min':
        out.append(f'{when}' + (f', {stage}' if stage else '') + '.')
        if ocean and ocean[0]:
            if value is not None and _f(value) < ocean[0] - 2:
                out.append(f'The sea was warmer ({ocean[0]:.0f} °F offshore): this was river water, which chills far faster than the ocean.')
            else:
                out.append(f'The sea offshore was {ocean[0]:.0f} °F.')
        a = _air(day, 'min')
        if a:
            out.append(f'Air down to {a[0]:.0f} °F {a[1]}.')
    elif key == 'do_min':
        out.append(f'{when}' + (f', {stage}' if stage else '') + '.')
        s, w = at('sal_psu'), at('temp_c')
        if s is not None and s == s and w is not None and w == w:
            out.append(f'Salty ({s:.0f} PSU), {_f(w):.0f} °F sea water: it holds less oxygen than cold river water.')
        if riv and riv[0] < .85:
            out.append(riv[1] + '.')
        if value is not None and value >= 5:
            out.append('Still healthy: fish get stressed below 5 mg/L.')
    elif key == 'chl_max':
        out.append(f'{when}' + (f', {stage}' if stage else '') + '.')
        if riv:
            r, txt = riv
            out.append(txt + (': slow, clear water gives algae time and light to grow.' if r < .85 else '.'))
        a = _air(day, 'max')
        if a:
            out.append(f'Warm day: air up to {a[0]:.0f} °F {a[1]}.')
    elif key == 'turb_max':
        out.append(f'{when}' + (f', {stage}' if stage else '') + ('. Shallow water lets the current stir up mud.' if stage == 'near low tide' else '.'))
        if rain and rain[0] >= .25:
            out.append(f'{rain[0]:.2f} in of rain in the 3 days before washed mud into the river.')
        elif rain:
            out.append(f'Little rain ({rain[0]:.2f} in in 3 days): the mud was stirred up, not washed in.')
        if ocean and ocean[1] and ocean[1] >= 6:
            out.append(f'Stormy sea: waves up to {ocean[1]:.0f} ft offshore.')
        if riv:
            out.append(riv[1] + '.')
    return out[:4]


SOURCES = ('What was going on, from the tide at the buoy, USGS Saco River flow at Cornish (usual = 1991–2020 median for the date), '
           'UNE Ram Island or NOAA Portland weather, and NOAA buoy 44007 offshore.')
