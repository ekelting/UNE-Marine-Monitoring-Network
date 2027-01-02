"""Why did a record day happen? Plain-language context for the "big events" cards on the water-quality buoy pages.

For each record day it looks at what else was going on at the same time, using data the site already keeps:
  - the tide at the buoy at the moment of the record (high, low, or in between),
  - the Saco River's flow that day against its usual flow for the date (USGS, Cornish; 1991-2020 median),
  - rain in the three days up to it and the day's air temperature (UNE Ram Island station; NOAA Portland as a fallback),
  - the open-ocean water temperature at NOAA's Portland buoy (44007), and waves and air pressure at our Camp Ellis buoy.
Rules for every line (see "Why cards" in SITE_GUIDE.md):
  - say a cause only when the data at that moment backs it up (cold AND fresher water = river water; low oxygen AND far below what
    the water can hold = used up, not "warm water holds less"),
  - if the usual suspects were ordinary that day, say so instead of guessing,
  - say when the record is too short to hold a summer or a winter, and when a sensor is doubtful.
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
        u = base.groupby(base.index.dayofyear).median()
        w = pd.concat([u.iloc[-7:], u, u.iloc[:7]]).rolling(15, center=True).mean().iloc[7:-7]      # two-week average, so one odd date does not set what is usual
        _cache['river_usual'] = w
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
    try:
        ph = _read_csvs(os.path.join(ext, 'portland_hourly.csv'))
        if len(ph):
            ph['surge'] = ph['obs_m'] - ph['pred_m']
            _cache['pwm_tide'] = ph
    except Exception:
        pass
    ri = _read_csvs(os.path.join(ROOT, 'buoys', 'ram-island', 'data', 'obs', 'obs_*.csv'))
    if len(ri):
        _cache['ram'] = ri
    return _cache


def _ce():
    """Hourly waves and air pressure at the Camp Ellis buoy, from the site being built (build_all sets SITE_OUT)."""
    if 'ce' not in _cache:
        x = pd.DataFrame()
        p = os.path.join(os.environ.get('SITE_OUT', ''), 'camp-ellis', 'data', 'hourly.csv')
        if os.path.exists(p):
            x = pd.read_csv(p, parse_dates=['time_local']).set_index('time_local').sort_index()
            x = x[~x.index.duplicated()]
        _cache['ce'] = x
    return _cache['ce']


def _waves(day):
    """(highest significant wave height in feet, where from, wave period) at Camp Ellis that day, or None."""
    x = _ce()
    if not len(x) or 'hs' not in x:
        return None
    w = x.loc[day:day + pd.Timedelta('23h59min')]
    if w['hs'].notna().sum() < 12:
        return None
    k = w['hs'].idxmax()
    return float(w['hs'].max()) * 3.28084, (_dir(w['dm'][k]) if 'dm' in w and w['dm'][k] == w['dm'][k] else None), float(w['tp'][k])


def pressure_fall(pres, t):
    """(lowest pressure within half a day of t, how far it fell in the 24 hours before that), in hPa."""
    p = pres.dropna()
    p = p.loc[t - pd.Timedelta('36h'):t + pd.Timedelta('12h')]
    near = p.loc[t - pd.Timedelta('12h'):]
    if len(near) < 6 or len(p) < 20:
        return None
    k = near.idxmin()
    return float(near.min()), float(p.loc[k - pd.Timedelta('24h'):k].max() - near.min())


def pressure_line(pres, t):
    f = pressure_fall(pres, t) if pres is not None and len(pres) else None
    if not f or f[1] < 12:
        return None
    return (f'Air pressure at the buoy fell {f[1]:.0f} hPa in a day, to {f[0]:.0f} hPa: ' + ('a strong storm moving in fast.' if f[1] >= 24 else 'a storm passing through.'))


def _sun(day):
    """That day's sunshine at Ram Island as a share of the sunniest day within three weeks of it (None without a working sensor)."""
    ri = _sources().get('ram')
    if ri is None or 'ram_total_solar' not in ri:
        return None
    if 'sun' not in _cache:
        x = ri['ram_total_solar'].resample('1h').mean()
        d = x.resample('1D').sum().where(x.resample('1D').count() >= 22)
        _cache['sun'] = d.where(d > 50)
    d = _cache['sun']
    w = d.loc[day - pd.Timedelta('21D'):day + pd.Timedelta('21D')].dropna()
    if day not in w.index or len(w) < 10:
        return None
    return float(w[day] / w.max())


def _solubility(temp_c, sal):
    """Most oxygen (mg/L) water can hold in contact with the air, at sea level (Garcia and Gordon 1992, Benson and Krause fit)."""
    ts = np.log((298.15 - temp_c) / (273.15 + temp_c))
    a = 2.00907 + 3.22014 * ts + 4.05010 * ts**2 + 4.94457 * ts**3 - 0.256847 * ts**4 + 3.88767 * ts**5
    b = -0.00624523 - 0.00737614 * ts - 0.0103410 * ts**2 - 0.00817083 * ts**3
    return float(np.exp(a + sal * b - 4.88682e-7 * sal**2)) * 1.42903


def oxygen_line(pct, temp_c=None, sal=None):
    """What a low oxygen reading means, from how full the water was."""
    cap = ''
    if temp_c is not None and sal is not None and temp_c == temp_c and sal == sal:
        cap = f'{_f(temp_c):.0f} °F water this salty can hold about {_solubility(temp_c, sal):.1f} mg/L. '
    if pct >= 90:
        return cap + f'It was {pct:.0f}% full, close to normal: the low number mostly means the water was warm and salty, not short of oxygen.'
    if pct >= 75:
        return cap + f'It was {pct:.0f}% full, so living things had used a little more oxygen than the water took in.'
    return cap + f'It was only {pct:.0f}% full: oxygen was being used up faster than waves and algae could put it back.'


def season_note(how, index):
    """Say so when a warmest or coldest day comes from a record that has not seen a whole summer or winter."""
    d = pd.DatetimeIndex(index).normalize().unique()
    if how == 'max' and int(d.month.isin([7, 8]).sum()) < 40:
        return f'The record starts {d.min():%b %-d, %Y}, so it has no full summer in it yet.'
    if how == 'min' and int(d.month.isin([1, 2]).sum()) < 40:
        return 'The record has no full winter in it yet, so colder days are likely to come.'
    return None


def _sunrise(day, lat=43.46, lon=-70.36):
    """Sunrise in local clock time, good to a few minutes."""
    n = day.dayofyear
    b = 2 * np.pi * (n - 81) / 364
    eot = 9.87 * np.sin(2 * b) - 7.53 * np.cos(b) - 1.5 * np.sin(b)
    dec = np.radians(23.45 * np.sin(2 * np.pi * (284 + n) / 365))
    ha = np.degrees(np.arccos((np.sin(np.radians(-0.83)) - np.sin(np.radians(lat)) * np.sin(dec)) / (np.cos(np.radians(lat)) * np.cos(dec))))
    utc = 12 - ha / 15 - lon / 15 - eot / 60
    off = pd.Timestamp(day).tz_localize(TZ).replace(hour=12).utcoffset().total_seconds() / 3600
    return pd.Timestamp(day).normalize() + pd.Timedelta(hours=float(utc + off))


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
    if q is None or usual is None:
        return None
    back = next((k for k in range(3) if day - pd.Timedelta(days=k) in q.index), None)      # the newest day's flow can lag a day or two
    if back is None:
        return None
    v, u = float(q.loc[day - pd.Timedelta(days=back)]), float(usual.get(day.dayofyear, np.nan))
    if not u or u != u:
        return None
    r = v / u
    word = ('about a third of' if r < .4 else 'about half' if r < .65 else 'below' if r < .85 else 'about' if r < 1.2 else
            'above' if r < 1.5 else 'about twice' if r < 2.3 else f'about {r:.1f} times' if r < 2.6 else f'about {r:.0f} times')
    return r, f'Saco River at {v:,.0f} cfs' + ('' if not back else ' the day before' if back == 1 else ' two days before') + f', {word} its usual flow'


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
    wv = r.get('wvht_max_m') if r.get('wvht_n', 0) >= 12 else np.nan      # some days hold a single wave reading: not a day's highest
    return (None if wt != wt else _f(float(wt))), (None if wv != wv else float(wv) * 3.28084)


def _mix(df, t):
    """(salinity at t, usual salinity that week)."""
    if 'sal_psu' not in df:
        return None
    x = df['sal_psu'].dropna()
    w = x.loc[t - pd.Timedelta('3D'):t + pd.Timedelta('3D')]
    if len(w) < 30:
        return None
    return float(x.asof(t)), float(w.median())


def reasons(key, t, value, df_local, tide_local, estuary=True, saco=True):
    """Bullet sentences (plain text) for a record of measurement `key` at local time t. saco=False where the Saco River is not the nearest source."""
    day = pd.Timestamp(t).normalize()
    out = []
    stage = _tide_stage(tide_local, t)
    when = _when(t)
    riv = _river(day) if saco else None
    rain = _rain3(day)
    ocean = _ocean(day)
    mix = _mix(df_local, t)
    fresher = bool(mix and mix[0] < mix[1] - max(2, .1 * mix[1]))
    at = lambda c: (df_local[c].asof(t) if c in df_local and len(df_local[c].dropna()) else None)
    first = df_local.index.min()
    opening = f'{when}' + (f', {stage}' if stage else '')
    LOCAL = 'The small Batson and Little rivers reach the sea beside this beach, and are the likely source.'

    if key == 'sal_max':
        out.append(opening + (': the tide had pushed sea water up the river.' if estuary else ', when the most ocean water is in.') if stage == 'near high tide' else opening + '.')
        if riv:
            r, txt = riv
            out.append(txt + (', so less fresh water held the sea back.' if r < .85 else '.' if r <= 1.2 else ', but little of that fresh water was reaching this spot.'))
        if rain and rain[0] < .25 and (not riv or riv[0] < 1.2):
            out.append(f'Dry spell: {rain[0]:.2f} in of rain in the 3 days before.')
        if day - first.normalize() <= pd.Timedelta('1D'):
            out.append('This was the start of the record, so saltier days may have come before it.')
    elif key == 'sal_min':
        why_ = False
        if riv and riv[0] > 1.2:
            out.append(riv[1] + (', pushing the salty water out to sea.' if estuary else ': river water spread along the coast.'))
            why_ = True
        if rain and rain[0] >= .25:
            out.append(f'{rain[0]:.2f} in of rain in the 3 days before.' + ('' if saco else ' ' + LOCAL))
            why_ = True
        elif not saco:
            out.append(LOCAL)
            why_ = True
        out.append(opening + (': even then the river kept it fresh.' if stage == 'near high tide' and riv and riv[0] > 1.2 else
                              ', when water draining off the land is least diluted by the sea.' if stage == 'near low tide' else '.'))
        if not why_ and riv and rain:
            out.append('Neither the river nor the rain was unusual that day, so the cause is not clear.')
    elif key == 'temp_max':
        out.append(opening + '.')
        a, sun = _air(day, 'max'), _sun(day)
        if a:
            out.append(('A sunny day, with air up to ' if sun is not None and sun >= .75 else 'Air up to ') + f'{a[0]:.0f} °F {a[1]}.')
        if ocean and ocean[0] and value is not None:
            d = _f(value) - ocean[0]
            if estuary and mix and mix[0] < 25 and d > 2:
                out.append(f'The water was part river ({mix[0]:.0f} PSU) and warmer than the sea offshore ({ocean[0]:.0f} °F): the extra warmth came down the estuary.')
            elif d > 2:
                out.append(f'The sea offshore was cooler ({ocean[0]:.0f} °F): water near shore is shallower, so the same sun warms it more.')
            else:
                out.append(f'The sea offshore was about the same ({ocean[0]:.0f} °F).')
        n = season_note('max', df_local['temp_c'].dropna().index)
        if n:
            out.append(n)
    elif key == 'temp_min':
        out.append(opening + '.')
        sea = f'The sea offshore was {ocean[0]:.0f} °F' if ocean and ocean[0] else None
        if estuary and mix and mix[0] < 10:
            out.append(f'This was river water ({mix[0]:.1f} PSU), which cools much faster than the ocean.' + (f' {sea}.' if sea else ''))
        elif fresher:
            out.append(f'Salinity was {mix[0]:.0f} PSU, against a usual {mix[1]:.0f} that week: cold river water had reached the buoy.' + (f' {sea}.' if sea else ''))
        elif sea:
            out.append(sea + (': water near shore is shallower, so it loses heat faster.' if value is not None and _f(value) < ocean[0] - 2 else ', about the same.'))
        a = _air(day, 'min')
        if a:
            out.append(f'Air down to {a[0]:.0f} °F {a[1]}.')
        if day - first.normalize() <= pd.Timedelta('1D'):
            out.append('This was the first day in the water, so colder days before it were not measured.')
        else:
            n = season_note('min', df_local['temp_c'].dropna().index)
            if n:
                out.append(n)
    elif key == 'do_min':
        out.append(opening + ('. Overnight, nothing makes oxygen and everything uses it.' if t.hour < 9 else '.'))
        s_, w, pc = at('sal_psu'), at('temp_c'), at('do_pct')
        if pc is not None and pc == pc:
            out.append(oxygen_line(float(pc), w if 'do_mgl' in df_local else None, s_ if 'do_mgl' in df_local else None))
        if 'do_mgl' in df_local and value is not None:
            out.append('Still healthy: many fish get stressed below 5 mg/L.' if value >= 5 else 'Below 5 mg/L, many fish get stressed.')
    elif key == 'chl_max':
        out.append(opening + ('. Before the sun is strong, algae glow more, so this sensor reads higher than at midday.' if t.hour < 9 else '.'))
        if riv and estuary:
            r, txt = riv
            if r < .85:
                out.append(txt + ': slow water gives algae more time to grow before it is flushed out.')
        w = at('temp_c')
        if w is not None and w == w:
            tp = df_local['temp_c'].dropna()
            out.append(f'The water was {_f(w):.0f} °F' + (', among the warmest of the record.' if w >= tp.quantile(.9) else '.'))
        pc = at('do_pct')
        if pc is not None and pc == pc and pc > 105:
            out.append(f'Oxygen was at {pc:.0f}% of what the water normally holds, a sign the algae were busy making it.')
    elif key == 'turb_max':
        out.append(opening + '.')
        wv, known = _waves(day), False
        if wv and wv[0] >= 4:
            out.append(f'Waves reached {wv[0]:.0f} ft at the Camp Ellis buoy, enough to stir up the bottom.')
            known = True
        if riv and riv[0] >= 1.5:
            out.append(riv[1] + ', and a high river carries mud.')
            known = True
        if rain and rain[0] >= .5:
            out.append(f'{rain[0]:.2f} in of rain in the 3 days before washed soil off the land.' if estuary else f'{rain[0]:.2f} in of rain in the 3 days before.')
            known = known or estuary
        if not known:
            bits = ([f'waves were low ({wv[0]:.0f} ft)'] if wv else []) + (['the river was not high'] if riv else []) + (['there was little rain'] if rain and rain[0] < .5 else [])
            say = ', '.join(bits[:-1]) + (', and ' if len(bits) > 2 else ' and ' if len(bits) == 2 else '') + bits[-1] if bits else ''
            out.append((say[:1].upper() + say[1:] + ', so the' if say else 'The') + ' cause is not clear: a tidal current, a boat, or weed on the sensor could each do it.')
    return out[:4]


_DIRS = ['north', 'north-northeast', 'northeast', 'east-northeast', 'east', 'east-southeast', 'southeast', 'south-southeast',
         'south', 'south-southwest', 'southwest', 'west-southwest', 'west', 'west-northwest', 'northwest', 'north-northwest']


def _dir(deg):
    return _DIRS[int(((deg % 360) + 11.25) // 22.5) % 16]


def _offshore(deg):
    """Wind blowing from the land (roughly west) rather than off the sea, on this south-east-facing coast."""
    return 200 <= deg % 360 <= 340 or deg % 360 < 10


def _extra():
    """How far the sea at Portland stood above the predicted tide, in feet, beyond what is usual. The sea runs a few inches above NOAA's
    tables on an ordinary day (they are based on 1983-2001 sea level), so that usual offset is taken out first."""
    ph = _sources().get('pwm_tide')
    if ph is None:
        return None
    if 'extra' not in _cache:
        _cache['extra'] = (ph['surge'] - ph['surge'].median()) * 3.28084
    return _cache['extra']


def _surge(day):
    """(the day's highest storm surge in feet, the day's highest predicted tide in feet)."""
    ph = _sources().get('pwm_tide')
    if ph is None:
        return None
    w = _extra().loc[day:day + pd.Timedelta('23h59min')]
    if w.notna().sum() < 6:
        return None
    return float(w.max()), float(ph['pred_m'].loc[day:day + pd.Timedelta('23h59min')].max()) * 3.28084


def _surge_at(t):
    """Storm surge (feet) at Portland within an hour of t."""
    x = _extra()
    if x is None:
        return None
    w = x.loc[t - pd.Timedelta('1h'):t + pd.Timedelta('1h')].dropna()
    return float(w.mean()) if len(w) else None


def high_water_lines(t):
    """Why the water was high at time t: the predicted tide, the moon, and the storm surge at that moment (not some other hour that day)."""
    ph = _sources().get('pwm_tide')
    day = pd.Timestamp(t).normalize()
    out = []
    if ph is not None:
        hi = (ph['pred_m'] * 3.28084).groupby(ph.index.normalize()).max()
        if day in hi.index:
            m = hi[(hi.index.year == day.year) & (hi.index.month == day.month)]
            rank = int((m > hi[day] + .05).sum()) + 1
            out.append(f'{"An" if int(hi[day]) in (8, 11) else "A"} {hi[day]:.1f} ft high tide was predicted at Portland' + (', the highest of the month.' if rank == 1 else ', one of the month’s highest.' if rank <= 5 else ', an ordinary one.'))
    sg = _surge_at(t)
    if sg is not None:
        out.append(f'Wind and low pressure had raised the sea another {sg:.1f} ft just then.' if sg >= .5 else 'There was almost no storm surge at that moment: this was mostly the tide itself.')
    return out


def storm_reasons(t_peak, period=None, pres=None):
    """What drove a wave-buoy storm: the wind over the 12 hours before the waves peaked, the pressure, swell from far off, and storm surge.
    (Rain is left out: it comes with storms but does not make waves.)"""
    t = pd.Timestamp(t_peak)
    out, blow = [], None
    ri = _sources().get('ram')
    if ri is not None and 'ram_wind_speed' in ri:
        w = ri.loc[t - pd.Timedelta('12h'):t]
        if w['ram_wind_speed'].notna().sum() > 30:
            th = np.radians(w['ram_wind_direction'])
            deg = (np.degrees(np.arctan2((w['ram_wind_speed'] * np.sin(th)).mean(), (w['ram_wind_speed'] * np.cos(th)).mean())) + 360) % 360
            blow, g = w['ram_wind_speed'].mean() * 2.237, w['ram_wind_gust'].max() * 2.237
            sea = 35 <= deg <= 200
            if blow >= 12:
                out.append(f'Wind at Ram Island averaged {blow:.0f} mph from the {_dir(deg)} for the 12 hours before the peak, with gusts to {g:.0f} mph'
                           + (': blowing in off the sea, it kept building the waves.' if sea else '. There is little open water in that direction, so these waves were built farther out to sea.'))
            else:
                out.append(f'The wind here was light (about {blow:.0f} mph), so these waves were built somewhere else.')
    if period is not None and period == period and period >= 9 and (blow is None or blow < 12):
        out.append(f'A wave every {period:.0f} seconds is long swell, the kind that travels in from a storm far out at sea.')
    p = pressure_line(pres, t)
    if p:
        out.append(p)
    x = _extra()
    if x is not None:
        w = x.loc[t - pd.Timedelta('12h'):t + pd.Timedelta('12h')].dropna()
        if len(w) >= 12 and w.max() >= .8:
            out.append(f'The same storm raised the sea at Portland {w.max():.1f} ft above the tide (storm surge).')
    return out[:4]


SOURCES = ('What was going on, from the sensors on this page, the tide, USGS Saco River flow at Cornish (usual = 1991–2020 median for the time of year), '
           'UNE Ram Island or NOAA Portland weather, the Camp Ellis wave buoy, and NOAA buoy 44007 offshore.')
