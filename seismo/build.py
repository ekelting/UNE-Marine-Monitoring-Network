"""Ram Island seismometer page, from the numbers seismo/fetch.py saves (data/shake, data/heli, data/quakes.csv),
compared with the Camp Ellis wave buoy and the Ram Island weather station.
Usage: python seismo/build.py --data buoys/ram-island-seismometer/data --out site/ram-island-seismometer"""
import argparse
import glob
import html
import json
import math
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'shared'))
import theme  # noqa: E402
import minipage as mp  # noqa: E402

SLUG = 'ram-island-seismometer'
TZ = 'America/New_York'
NAVY, TEAL, PURPLE, CORAL, YEL = '#163E70', '#0096D6', '#675894', '#F26649', '#FFC425'
RUMBLE = ['#E3F0F5', '#7DC3E0', '#0096D6', '#675894', '#F26649']
HUM = ['#F0EEF6', '#A79FC9', '#4E4170']
QRAMP = ['#F6F5F0', '#F9A08A', '#B04530']


WAVE_BINS = [(0, .6096), (.6096, 1.2192), (1.2192, 2.4384), (2.4384, 99)]      # under 2 ft, 2-4 ft, 4-8 ft, over 8 ft


def um(v):
    """A shaking speed with its unit, rounded to what is worth reading."""
    return f'{v:.0f} µm/s' if v >= 10 else f'{v:.1f} µm/s'


def bin_name(k):
    lo, hi = WAVE_BINS[k]
    n = lambda v: mp.uvs(v, 'len', 1, 0)
    return f'under {n(hi)}' if k == 0 else f'over {n(lo)}' if k == len(WAVE_BINS) - 1 else f'{n(lo)} to {n(hi)}'


def wave_scale(S, B):
    """What a rumble reading means: the typical (median) reading in hours with small, medium and big waves at the Camp Ellis buoy.
    Returns [(bin number, typical rumble, typical hum, hours)], or [] until the record covers every size well enough."""
    if 'hs' not in B or not len(S):
        return []
    h = S[['rumble', 'hum']].resample('1h').mean().join(B[['hs']], how='inner').dropna()
    out = []
    for k, (lo, hi) in enumerate(WAVE_BINS):
        g = h[(h.hs >= lo) & (h.hs < hi)]
        if len(g) >= 6:
            out.append((k, float(g.rumble.median()), float(g.hum.median()), len(g)))
    r = [x[1] for x in out]
    return out if len(out) >= 3 and r == sorted(r) else []


def like(v, WS):
    """The wave size whose typical rumble is nearest to this reading (nearest by ratio, since rumble grows so fast with wave height)."""
    if not WS or not v > 0:
        return ''
    k = min(WS, key=lambda x: abs(np.log(x[1] / v)))[0]
    return f'typical for waves {bin_name(k)}'


def site_map(cfg):
    import mapjs
    return mapjs.mapdata(dict(lat=cfg['mooring_lat'], lon=cfg['mooring_lon'], kind='seis', label='Ram Island Seismometer', sub=cfg['station_desc']), cfg['sister_sites'], zoom=11)


def load(data_dir, out_dir):
    cfg = json.load(open(os.path.join(data_dir, '..', 'site.json')))
    fs = sorted(glob.glob(os.path.join(data_dir, 'shake', 'shake_*.csv')))
    S = pd.concat([pd.read_csv(f) for f in fs]) if fs else pd.DataFrame(columns=['time_utc', 'rumble', 'hum'])
    S.index = pd.DatetimeIndex(pd.to_datetime(S.pop('time_utc'), utc=True)).tz_convert(TZ).tz_localize(None) if len(S) else pd.DatetimeIndex([])
    S = S[~S.index.duplicated(keep='last')].sort_index().astype(float)
    qp = os.path.join(data_dir, 'quakes.csv')
    Q = pd.read_csv(qp) if os.path.exists(qp) else pd.DataFrame(columns=['id', 'time_utc', 'mag', 'place', 'dist_km', 'snr', 'felt', 'arrival_utc'])
    if len(Q):
        Q['t'] = pd.to_datetime(Q['time_utc'], utc=True).dt.tz_convert(TZ).dt.tz_localize(None)
        Q['ta'] = pd.to_datetime(Q['arrival_utc'], utc=True).dt.tz_convert(TZ).dt.tz_localize(None)
    heli = {}
    for f in sorted(glob.glob(os.path.join(data_dir, 'heli', 'heli_*.json'))):
        day = os.path.basename(f)[5:15]
        for k, v in json.load(open(f)).items():
            heli[pd.Timestamp(f'{day}T{k}', tz='UTC')] = v
    H = pd.DataFrame(heli, index=['lo', 'hi']).T.sort_index() if heli else pd.DataFrame(columns=['lo', 'hi'])
    if len(H):
        H.index = pd.DatetimeIndex(H.index).tz_convert(TZ).tz_localize(None)
    site = os.path.dirname(os.path.abspath(out_dir))
    def rd(slug, cols):
        try:
            x = pd.read_csv(os.path.join(site, slug, 'data', 'hourly.csv'), parse_dates=['time_local']).set_index('time_local')
            return x[[c for c in cols if c in x]]
        except Exception:
            return pd.DataFrame(columns=cols)
    return cfg, S, Q, H, rd('camp-ellis', ['hs', 'dm']), rd('ram-island', ['wind_ms', 'gust_ms'])


def drum(H, Q, hours=24):
    """The 'helicorder': one line per hour for the last 24 hours, read left to right like a page."""
    if not len(H):
        return '<p>The trace appears after the next hourly update.</p>'
    end = H.index.max().ceil('h')
    start = end - pd.Timedelta(hours=hours)
    x = H.loc[start:end]
    amp = np.nanmedian(np.abs(x[['lo', 'hi']].values)) or 1
    clip = 7 * amp
    W, RH, L = 1000, 26, 56
    out = []
    for i in range(hours):
        h0 = start + pd.Timedelta(hours=i)
        y = x.loc[h0:h0 + pd.Timedelta('59min59s')]
        col = NAVY if i % 2 == 0 else TEAL
        cy = i * RH + RH / 2
        lab = f'{h0:%-I %p}'.lower().replace(' ', '\u202f')
        out.append(f'<text x="{L - 8}" y="{cy + 4}" font-size="11" text-anchor="end" fill="#5B6B73">{lab}</text>')
        if not len(y):
            out.append(f'<line x1="{L}" x2="{L + W}" y1="{cy}" y2="{cy}" stroke="#E1E6E8" stroke-dasharray="3 4"/>')
            continue
        xs = ((y.index - h0).total_seconds() / 3600 * W + L).values
        hi = cy - np.clip(y['hi'].values, -clip, clip) / clip * RH * .5     # at most half a row each way, so hours don't run into each other
        lo = cy - np.clip(y['lo'].values, -clip, clip) / clip * RH * .5
        pts = ' '.join(f'{a:.1f},{b:.1f}' for a, b in zip(xs, hi)) + ' ' + ' '.join(f'{a:.1f},{b:.1f}' for a, b in zip(xs[::-1], lo[::-1]))
        out.append(f'<polygon points="{pts}" fill="{col}" stroke="{col}" stroke-width=".4"/>')
    if len(Q):
        for _, q in Q[(Q['ta'] >= start) & (Q['ta'] <= end) & Q['felt'].isin(['clear', 'faint'])].iterrows():
            i = int((q['ta'] - start).total_seconds() // 3600)
            xq = L + ((q['ta'] - start).total_seconds() % 3600) / 3600 * W
            out.append(f'<rect x="{xq - 4:.0f}" y="{i * RH + 1}" width="{min(160, L + W - xq + 4):.0f}" height="{RH - 2}" rx="4" fill="none" stroke="{CORAL}" stroke-width="1.5"/>'
                       f'<text x="{L + W + 8}" y="{i * RH + RH / 2 + 4}" font-size="12" font-weight="700" fill="#B04530">M{q["mag"]:.1f} earthquake</text>')
    return (f'<svg class="chart-svg" viewBox="0 0 {L + W + 130} {hours * RH + 6}" width="100%" role="img" '
            f'aria-label="Ground shaking on Ram Island over the last 24 hours, one line per hour">{"".join(out)}</svg>')


def build(data_dir, out_dir):
    cfg, S, Q, H, B, Wx = load(data_dir, out_dir)
    have = len(S) > 0
    os.makedirs(os.path.join(out_dir, 'data'), exist_ok=True)
    F = Q[Q['felt'].isin(['clear', 'faint'])].copy() if len(Q) else Q
    # ---------- daily numbers ----------
    D = pd.DataFrame()
    if have:
        D = S.resample('1D').agg(['mean', 'count'])
        D.columns = ['_'.join(c) for c in D.columns]
        D = pd.DataFrame({'rumble': D['rumble_mean'], 'hum': D['hum_mean'], 'n': D['rumble_count']})
        D.loc[D.n < 36, ['rumble', 'hum']] = np.nan
        D['hours'] = D['n'] / 6
        D['quakes'] = F.groupby(F['t'].dt.normalize()).size().reindex(D.index).fillna(0) if len(F) else 0.0
    WS = wave_scale(S, B) if have else []
    # ---------- hero ----------
    last = S.index.max() if have else None
    now_local = pd.Timestamp.now(tz=TZ).tz_localize(None)
    stale = (not have) or (now_local - last) > pd.Timedelta('4h')
    tiles = ''
    if len(F):
        q = F.sort_values('t').iloc[-1]
        tiles += mp.tile('Last earthquake felt', f'M{q["mag"]:.1f}', f'{q["t"]:%b %-d} · {mp.uvs(q["dist_km"], "dist", 0, 0)} away · {place(q["place"])}')
        nm = int((F['t'] >= now_local - pd.Timedelta('30D')).sum())
        tiles += mp.tile('Earthquakes felt, last 30 days', f'{nm}', 'big enough, or close enough, to show up on Ram Island')
    if have:
        r = S['rumble'].iloc[-6:].mean()
        tiles += mp.tile('Surf rumble now', um(r), like(r, WS) or 'how fast breaking waves are shaking the ground')
        tiles += mp.tile('Ocean hum now', um(S['hum'].iloc[-6:].mean()), 'slow shaking from storms far out at sea')
    n_t = max(1, tiles.count('class="tile"'))
    intro = ('A Raspberry Shake seismometer in the house on Ram Island feels the ground move, from earthquakes thousands of miles away '
             'to storm waves pounding the island, and reports 100 times a second.')
    pills = (theme.live_pill(last, stale) if have else '<span class="pill stale">Waiting for the first readings</span>') + \
        f'<a class="pill" href="{html.escape(cfg["live_url"])}">Live source: Raspberry Shake {cfg["network"]}.{cfg["station"]} ↗</a>'
    hero = theme.hero(SLUG, 'seis', 'Ram Island', 'Seismometer', intro, pills, tiles or mp.tile('Readings', '–', 'the first readings arrive with the next hourly update'),
                      n_t, extra=theme.units_ctl('u-si', 'u-us'))
    # ---------- tabs ----------
    if not have:
        wait = theme.panel('The first readings are on their way', 'This page fills in as the hourly update downloads the seismometer’s record from Raspberry Shake, '
                           'newest first and then back to April 2025.', '', wide=True)
        tabs = [(k, k.replace('-', ' '), f'<div class="panels">{wait}</div>') for k in ('overview', 'recent', 'patterns', 'big-events', 'full-record')]
    else:
        # overview
        r_now = S['rumble'].iloc[-6:].mean()
        ov1 = theme.panel('The last 24 hours', 'Each line is one hour, read left to right like a page. The lines get thicker when the ground shakes harder: '
                          'steady thickening is the surf, a sudden burst is an earthquake (boxed when one is on the USGS list).', drum(H, Q), wide=True)
        L30 = S[S.index > S.index.max() - pd.Timedelta('30D')]
        d30 = D.loc[L30.index.min().normalize():, 'rumble'].dropna()
        f30 = F[F['t'] >= L30.index.min()] if len(F) else F
        q = lambda c: L30[c].quantile([.25, .5, .75])
        rq, hq = q('rumble'), q('hum')
        cards = [(f'Surf rumble about {um(rq[.5])}', f'Half of the readings fall between {rq[.25]:.1f} and {rq[.75]:.1f} µm/s. This is fast shaking, 1 to 10 times a second, from waves breaking on the island.'),
                 (f'Ocean hum about {um(hq[.5])}', f'Half of the readings fall between {hq[.25]:.1f} and {hq[.75]:.1f} µm/s. This is slow shaking, one swing every 3 to 10 seconds, from storm waves far out at sea pressing on the sea floor.')]
        b30 = B['hs'].loc[L30.index.min():].dropna() if 'hs' in B else pd.Series(dtype=float)
        if len(b30) > 100:
            wq = b30.quantile([.25, .5, .75])
            cards.append((f'Waves about {mp.uvs(wq[.5], "len", 1, 1)} offshore', f'Half of the time, waves at the Camp Ellis buoy were {mp.uvs(wq[.25], "len", 1, 1)} to {mp.uvs(wq[.75], "len", 1, 1)} high.'))
        big = next((w for w in WS if w[0] == 2), None)
        if big and len(d30):
            n = int((d30 >= big[1]).sum())
            cards.append((f'Strong surf on {n} of {len(d30)} days', f'Days when the surf rumble averaged {um(big[1])} or more, the typical level when waves are {bin_name(2)} high.'))
        if len(f30):
            cards.append((f'{len(f30)} earthquake{"" if len(f30) == 1 else "s"} in {len(d30)} days', f'The closest was {mp.uvs(f30["dist_km"].min(), "dist", 0, 0)} away. Most are too far or too small to show up over the surf.'))
        short = (L30.index.max() - S.index.min()).days < 29                # say so while the record is still shorter than 30 days
        span_txt = f'{S.index.min():%B %-d}, when it started, to today' if short else 'The last 30 days'
        typ = mp.typical_panel(cards, span_txt + '.')
        whr = mp.where_panel('is the seismometer', [('Position', mp.position(cfg['mooring_lat'], cfg['mooring_lon'])), ('Instrument', 'Raspberry Shake RS3D'),
                                                    ('Reports', '100 times a second, updated every hour')], ['surf rumble', 'ocean hum', 'earthquakes'])
        # recent
        t30 = L30.index.min()
        bb = B['hs'].loc[t30:] if 'hs' in B else pd.Series(dtype=float)
        rc1 = mp.every_reading([('Ground speed', '', 'µm/s', [('Surf rumble', NAVY, L30['rumble']), ('Ocean hum', PURPLE, L30['hum'])])]
                               + ([('Wave height', 'len', '', [('Wave height, Camp Ellis buoy', YEL, bb)])] if bb.notna().any() else []),
                               span_txt + ', with wave height at the Camp Ellis buoy underneath.')
        rc3 = theme.panel('Earthquakes, last 30 days', '' if len(f30) else 'None big enough, or close enough, to show up on Ram Island.',
                          qtable(f30.sort_values('t', ascending=False)) if len(f30) else '', wide=True)
        # patterns
        pa = pattern_reach(Q)
        pw = pattern_dots(S, B, WS)
        pb = pattern_storms(S, B)
        pc = pattern_rose(S, B)
        # big events
        def top3(s, f):
            s = s.dropna()
            return [(f'{t:%b %-d, %Y}', f(v)) for t, v in s.nlargest(3).items()]
        groups = [('Strongest surf rumble', top3(D['rumble'], um)), ('Strongest ocean hum', top3(D['hum'], um))]
        if len(F):
            C = F[F['felt'] == 'clear'] if (F['felt'] == 'clear').any() else F      # a faint one can be a chance burst of surf: not for a record
            fm = C.sort_values('mag', ascending=False).head(3)
            groups.append(('Biggest earthquake felt', [(theme.H(f'{q["t"]:%b %-d, %Y} · {place(q["place"])}'), f'M{q["mag"]:.1f}') for _, q in fm.iterrows()]))
            fc = C.sort_values('dist_km').head(3)
            if fc.iloc[0]['id'] != fm.iloc[0]['id']:      # the same earthquake twice says nothing new
              groups.append(('Closest earthquake felt', [(f'{q["t"]:%b %-d, %Y} · M{q["mag"]:.1f}', mp.uvs(q['dist_km'], 'dist', 0, 0)) for _, q in fc.iterrows()]))
        backs = {}
        for label, col in (('Strongest surf rumble', 'rumble'), ('Strongest ocean hum', 'hum')):
            s = D[col].dropna()
            if len(s):
                backs[label] = ('What was going on', why(s.idxmax(), B, Wx, col), 'From the Camp Ellis wave buoy and the Ram Island weather station.')
        if len(F):
            for label, q in (('Biggest earthquake felt', fm.iloc[0]), ('Closest earthquake felt', fc.iloc[0])):
                backs[label] = ('Why it showed up', quake_why(q, S), 'From the seismometer, the Camp Ellis wave buoy, the Ram Island weather station, and the USGS earthquake list.')
        be = theme.record_cards('Days that stood out', 'The most extreme day for each, with the next two underneath. Shaking is the average ground speed over the whole day. Only earthquakes that stood out clearly count here. Tap a card to see why.', groups, backs)
        be2 = theme.panel('Every earthquake it felt', f'{len(F)} earthquakes from the USGS list showed up on Ram Island since the record starts.', qtable(F.sort_values('t', ascending=False).head(40)), wide=True) if len(F) else ''
        # full record
        rmax, hmax = scale_top(D['rumble'], 2), scale_top(D['hum'], 2)
        days = mp.day_by_day(D, [
            ('Surf rumble', 'Average ground speed each day as waves broke on the island.', 'rumble', RUMBLE, 0, rmax,
             lambda d, v: f'{d}: {um(v)}', '0', f'{rmax:.0f} µm/s'),
            ('Ocean hum', 'Average ground speed each day from the slow hum of storms far out at sea.', 'hum', HUM, 0, hmax,
             lambda d, v: f'{d}: {um(v)}', '0', f'{hmax:.0f} µm/s')], group='sdays', start=S.index.min().normalize())
        meas = [dict(name='Surf rumble', rows=mp.month_rows(D['rumble'], um), ramp=RUMBLE, fmt=um, note='The bar runs from the month’s lowest day to its highest day, and the dot is the average day.'),
                dict(name='Ocean hum', rows=mp.month_rows(D['hum'], um), ramp=HUM, fmt=um, note='The bar runs from the month’s lowest day to its highest day, and the dot is the average day.'),
                dict(name='Earthquakes', rows=[1], html=quake_bars(Q))]
        T = S[['rumble', 'hum']].rename(columns={'rumble': 'surf_rumble_ums', 'hum': 'ocean_hum_ums'})
        links = mp.write_tables(out_dir, 'Ram_Island_Seismometer', ['Ram Island: Raspberry Shake RS3D seismometer', f'Data from {S.index.min():%b %d, %Y} to {S.index.max():%b %d, %Y %H:%M} (US Eastern time)',
                                'Live page: ' + cfg['site_url'], '', 'surf_rumble_ums: up-and-down ground speed at 1 to 10 shakes a second, micrometers per second',
                                'ocean_hum_ums: up-and-down ground speed at 0.1 to 0.4 shakes a second, micrometers per second'], T)
        links += '<a href="data/readings_last30days.csv" download>Last 30 days, every reading ↓</a>'
        if len(Q):
            Q.drop(columns=['t', 'ta']).to_csv(os.path.join(out_dir, 'data', 'earthquakes_checked.csv'), index=False)
            links += '<a href="data/earthquakes_checked.csv" download>Every earthquake checked CSV ↓</a>'
        dl = theme.dl_menu(links)
        fr = theme.panel('Day by day', '', days, wide=True) + theme.panel('Month by month', '', theme.month_picker('smo', meas), wide=True)
        tabs = [('overview', 'overview', f'<div class="panels">{typ}{whr}{over_numbers(WS, r_now)}{over_two(S, B)}</div>'),
                ('recent', 'recent', f'<div class="panels">{ov1}{rc1}{rc3}</div>'),
                ('patterns', 'patterns', f'<div class="panels">{pw}{pattern_both(S, B)}{pb}{pa}{pc}</div>'),
                ('big-events', 'big events', f'<div class="panels">{be}{be2}</div>'),
                ('full-record', 'full record', f'<div class="panels">{fr}</div>')]
    first = f'{S.index.min():%b %-d, %Y}' if have else 'April 2025'
    data = mp.data_band(f'Ground motion on Ram Island since {first}', tabs, dl if have else '')
    how = ('<p><b>How fast the ground moves.</b> A seismometer measures how fast the ground moves, in micrometers per second (µm/s: a thousandth of a millimeter each second). '
           'Ours is a Raspberry Shake RS3D with three sensors (up and down, north and south, east and west), reading 100 times a second. This page uses the up-and-down sensor.</p>'
           '<p><b>A weight on a spring.</b> Each sensor (a geophone) is a small magnet hanging on a spring inside a coil of wire. When the ground moves, the coil moves but the magnet '
           'lags behind, which makes a tiny electric current.</p>'
           '<p><b>Why it matters.</b> The same instrument hears earthquakes thousands of miles away and the waves breaking on Ram Island, so it links what happens in the ocean and '
           'the ground to what we measure in Saco Bay.</p>'
           '<p><b>In the house.</b> It sits inside the house on the island, so it also feels footsteps and doors when people are there, and the house moving in strong wind. '
           'The 10-minute numbers use the middle of ten 1-minute values, so short bumps like these mostly drop out.</p>')
    gloss = ('<div class="gloss"><b>Ground velocity (µm/s)</b><div><p>How fast the ground moves, in micrometers per second. A micrometer is a thousandth of a millimeter. People start to notice shaking at a peak of about 215 µm/s (USGS ShakeMap scale), so almost everything on this page is far too small to feel.</p></div></div>'
             '<div class="gloss"><b>Surf rumble</b><div><p>How hard the ground shakes 1 to 10 times a second, mostly from waves breaking on the island. '
             'The overview tab shows the typical reading for small, medium, and big waves.</p></div></div>'
             '<div class="gloss"><b>Ocean hum</b><div><p>A slow shaking every 3 to 10 seconds, felt all over the world: storm waves far out at sea press on the sea floor. '
             'Scientists call it the microseism.</p></div></div>'
             '<div class="gloss"><b>Magnitude</b><div><p>How much energy an earthquake released. Each step up is about 32 times more energy: an M5 is 32 times an M4.</p></div></div>'
             '<div class="gloss"><b>Felt</b><div><p>An earthquake counts as felt when the shaking at the time its waves should arrive is at least 3 times the background '
             '(“clear” at 6 times). Far too small for a person to feel: these movements are thinner than a hair.</p></div></div>')
    dat = (f'<ul><li>A Raspberry Shake RS3D, station {cfg["network"]}.{cfg["station"]}, inside the house on Ram Island since April 24, 2025. The record is public on Raspberry Shake’s FDSN server; '
           'this page uses the up-and-down (vertical) sensor.</li>'
           '<li>Earthquakes: the USGS list (magnitude 5.5 and up anywhere, 4 and up within about 1,900 miles (3,000 km), and 2 and up within about 300 miles (500 km)).</li>'
           '<li>Every 10 minutes: the median of ten 1-minute shaking values, so one footstep or gust doesn’t count.</li>'
           f'<li>Funded by the {html.escape(cfg.get("funding", "University of New England"))}.</li></ul>' + theme.CREDITS)
    about = theme.about('seis', how, gloss, dat, title='About this seismometer', slug=SLUG)
    page = mp.page(SLUG, 'seis', 'Ram Island seismometer · Current Analysis: Saco Bay',
                   'Earthquakes and storm surf felt by the Raspberry Shake seismometer on Ram Island, Saco Bay.', hero, data, about,
                   mapdata=site_map(cfg) if have else None, plotly_src=mp.plotly_cdn() if have else '')
    open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8').write(page)
    lt = dict(time=str(last) if have else None)
    if have:
        lt.update(rumble_ums=round(float(S['rumble'].iloc[-6:].mean()), 2), hum_ums=round(float(S['hum'].iloc[-6:].mean()), 2))
    json.dump(lt, open(os.path.join(out_dir, 'data', 'latest.json'), 'w'))
    print(f'✅ Ram Island seismometer built — {len(S):,} ten-minute values, {len(F)} earthquakes felt')


def why(day, B, Wx, kind='rumble'):
    out = []
    b = B.loc[day:day + pd.Timedelta('23h59min')] if len(B) else B
    w = Wx.loc[day:day + pd.Timedelta('23h59min')] if len(Wx) else Wx
    hs = b['hs'].max() * 3.28084 if len(b) and 'hs' in b and b['hs'].notna().any() else np.nan
    if np.isfinite(hs):
        t = b['hs'].idxmax()
        dr = f' from the {mp.D16W[mp.sector(b["dm"][t])]}' if 'dm' in b and np.isfinite(b['dm'][t]) else ''
        tp = b['tp'].median() if 'tp' in b else np.nan
        if kind == 'hum' and hs < 4:
            out.append(f'Waves at the Camp Ellis buoy only reached {hs:.1f} ft, so this hum did not come from surf here. Storm waves far out at sea most likely made it.')
            if np.isfinite(tp) and tp >= 9:
                out.append(f'The small waves arriving were long swell, a wave every {tp:.0f} seconds, which fits a storm far away.')
        else:
            out.append(f'Waves at the Camp Ellis buoy reached {hs:.1f} ft{dr}' + (': surf breaking on the island shakes it directly.' if kind == 'rumble' else ', and waves that size press on the sea floor for miles around.'))
    if len(w) and 'wind_ms' in w and w['wind_ms'].notna().any():
        g = f', with gusts to {w["gust_ms"].max() * 2.23694:.0f} mph' if 'gust_ms' in w and w['gust_ms'].notna().any() else ''
        mph = w['wind_ms'].mean() * 2.23694
        out.append(f'Wind on Ram Island averaged {mph:.0f} mph{g}' + ('. Strong wind shakes the house too, so part of the rumble is the wind.' if kind == 'rumble' and mph >= 15 else '.'))
    if not out:
        out.append('No wave or wind readings for that day.')
    return out


def quake_why(q, S):
    """Why an earthquake showed up on Ram Island: its size and distance, how long its waves took, and how quiet the island was."""
    out = []
    mins = (q['ta'] - q['t']).total_seconds() / 60 if 'ta' in q and pd.notna(q['ta']) else np.nan
    if np.isfinite(mins) and mins > 0:
        out.append(theme.H(f'Its first waves came {mp.uvs(q["dist_km"], "dist", 0, 0)} through the Earth in about {mins:.0f} minute{"" if round(mins) == 1 else "s"}.'))
    out.append(f'A magnitude {q["mag"]:.1f} earthquake ' + ('is strong enough to be recorded all over the world.' if q['mag'] >= 6 else 'is usually too weak to notice from this far away, so it only shows up when the island is quiet.' if q['dist_km'] > 1500 else 'this close is easy for a seismometer to hear.'))
    if 'ta' in q and pd.notna(q['ta']) and len(S):
        r, m = S['rumble'].asof(q['ta']), S['rumble'].median()
        if np.isfinite(r):
            out.append(f'The surf rumble was {um(r)} at the time, ' + (f'quieter than the usual {um(m)}, so it stood out.' if r <= m else f'louder than the usual {um(m)}, but the earthquake still came through.'))
    return out


def place(p):
    """'144 km S of Boyolangu, Indonesia' with the distance in the reader's units."""
    import re
    m = re.match(r'(\d+) km (.*)$', str(p))
    return f'<span class="pl">{mp.uvs(float(m[1]), "dist", 0, 0)} {html.escape(m[2])}</span>' if m else html.escape(str(p))


def place_mi(p):
    import re
    m = re.match(r'(\d+) km (.*)$', str(p))
    return f'{float(m[1]) * .621371:,.0f} mi {m[2]}' if m else str(p)


def qtable(F):
    rows = ''.join(f'<tr><td data-l="When">{q["t"]:%b %-d, %Y, %-I:%M %p}</td><td data-l="Size"><b>M{q["mag"]:.1f}</b></td><td data-l="Where">{place(q["place"])}</td>'
                   f'<td data-l="Distance">{mp.uvs(q["dist_km"], "dist", 0, 0)}</td><td data-l="On Ram Island">{q["felt"]}</td></tr>' for _, q in F.iterrows())
    return f'<table class="stbl qtbl"><thead><tr><th>When</th><th>Size</th><th>Where</th><th>Distance</th><th>On Ram Island</th></tr></thead><tbody>{rows}</tbody></table>'


def quake_bars(Q):
    """Month by month: earthquakes checked from the USGS list beside the ones that showed up on Ram Island."""
    q = Q[Q['felt'].isin(['clear', 'faint', 'not felt'])] if len(Q) else Q
    if not len(q):
        return '<p class="mnote">No earthquakes checked yet.</p>'
    per = q['t'].dt.to_period('M')
    g = pd.DataFrame(dict(all=per.value_counts(), felt=per[q['felt'] != 'not felt'].value_counts())).fillna(0).astype(int)
    g = g.reindex(pd.period_range(g.index.min(), g.index.max(), freq='M'), fill_value=0).iloc[-12:]
    top = max(1, int(g['all'].max()))
    rows = ''
    for m, r in g[::-1].iterrows():
        n, f = int(r['all']), int(r['felt'])
        seg = f'<span style="width:{f / n * 100 if n else 0:.1f}%;background:{CORAL}"></span><span style="width:{(n - f) / n * 100 if n else 0:.1f}%;background:#C3D0DC"></span>'
        rows += (f'<div class="mrow mc" tabindex="0"><span class="mm">{m.strftime("%b %Y")}</span><span class="mbar"><span class="stk" style="width:{n / top * 100:.1f}%">{seg}</span></span>'
                 f'<span class="mt"><b>{f} of {n}</b><small>showed up</small></span><span class="mtip">{f} showed up on Ram Island · {n - f} did not stand out</span></div>')
    return ('<style>.mbar .stk{display:flex;height:100%;border-radius:4px;overflow:hidden}.mt small{display:block;font-size:11.5px;color:var(--ink2);font-weight:500}</style>'
            f'<div class="wxkey"><span><i style="background:{CORAL};display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px"></i>showed up on Ram Island</span><span><i style="background:#C3D0DC;display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px"></i>on the USGS list, did not stand out</span></div>{rows}'
            f'<p class="mnote">The USGS list here is every earthquake of magnitude 5.5 or more anywhere, 4 or more within {mp.uvs(3000, "dist", 0, 0)}, and 2 or more within {mp.uvs(500, "dist", 0, 0)}. Smaller or farther ones are usually too weak to pick out on Ram Island.</p>')


def pattern_reach(Q):
    q = Q[Q['felt'].isin(['clear', 'faint', 'not felt'])] if len(Q) else Q
    if len(q) < 5:
        return theme.panel('How far away can it hear an earthquake?', 'This chart fills in as earthquakes are checked.', '')
    def draw(W, H):
        Hh, L, B, fs, step = H - 16, 56 if W > 600 else 40, 40, 12 if W > 600 else 15, 1 if W > 600 else 2
        d1 = 20100                              # about 12,500 miles: halfway around the world, as far as an earthquake can be
        X = lambda km: L + km / d1 * (W - L - 40)
        m0, m1 = 1.5, max(8, float(q['mag'].max()) + .3)
        Y = lambda m: 14 + (1 - (m - m0) / (m1 - m0)) * (Hh - 14 - B)
        out = []
        for m in range(2, int(m1) + 1):
            out.append(f'<line x1="{L}" x2="{W - 20}" y1="{Y(m):.0f}" y2="{Y(m):.0f}" stroke="#E4E8E9"/><text x="{L - 8}" y="{Y(m) + 4:.0f}" font-size="{fs}" text-anchor="end" fill="#5B6B73">M{m}</text>')
        for km in (0, 4023.4, 8046.7, 12070.1, 16093.4, 20116.8)[::step]:      # every 2,500 miles
            out.append(f'<text x="{X(km):.0f}" y="{Hh - 18}" font-size="{fs}" text-anchor="middle" fill="#5B6B73">{mp.uvs(km, "dist", 0, 0).replace("<span", "<tspan").replace("</span>", "</tspan>")}</text>')
        for _, r in q.iterrows():
            tip = f'M{r["mag"]:.1f} · {place_mi(r["place"])} · {r["dist_km"] * 0.621371:,.0f} mi · {r["felt"]}'
            if r['felt'] in ('clear', 'faint'):
                out.append(f'<circle cx="{X(r["dist_km"]):.0f}" cy="{Y(r["mag"]):.0f}" r="{6 if r["felt"] == "clear" else 5}" fill="{CORAL}" stroke="#fff"><title>{html.escape(tip)}</title></circle>')
            else:
                out.append(f'<circle cx="{X(r["dist_km"]):.0f}" cy="{Y(r["mag"]):.0f}" r="5" fill="none" stroke="#9FB3C8" stroke-width="1.6"><title>{html.escape(tip)}</title></circle>')
        out.append(f'<text x="{(L + W) / 2:.0f}" y="{Hh + 10}" font-size="{fs}" font-weight="700" text-anchor="middle" fill="#5B6B73">Distance from Ram Island</text>')
        return ''.join(out)
    leg = (f'<div class="legend-row"><span><i style="background:{CORAL};height:10px;width:10px;border-radius:50%"></i>showed up on Ram Island</span>'
           f'<span><i style="background:none;border:1.6px solid #9FB3C8;height:10px;width:10px;border-radius:50%;box-sizing:border-box"></i>did not stand out</span></div>')
    return theme.panel('How far away can it hear an earthquake?', 'Every earthquake checked from the USGS list, by distance and size. Far-off earthquakes have to be big to show up, and rough surf can hide even a big one.',
                       leg + mp.two_sizes(draw, 'Earthquakes by distance and size, felt or not', (960, 276), (440, 340)), wide=True)


def scale_top(s, least):
    """Top of a color scale: a whole number at or above the highest day."""
    s = s.dropna()
    return max(float(least), float(np.ceil(s.max()))) if len(s) else float(least)


def bin_tspan(k):
    return bin_name(k).replace('<span', '<tspan').replace('</span>', '</tspan>')


def squiggle(x0, x1, y, amp, seed, step=1.5):
    import random
    rng = random.Random(seed)
    return ' '.join(f'{x0 + i * step:.1f},{y + rng.uniform(-1, 1) * amp:.1f}' for i in range(int((x1 - x0) / step) + 1))


PX = 9.0        # picture scale: pixels per foot of wave height


def wave_picture(ft):
    """A wave drawn to scale beside a person, in the storybook's cut paper: ripples for the smallest, breakers for the rest."""
    h, base, W, H = ft * PX, 138, 240, 172
    sea = lambda y, wl, a, pw=1.0, ph=0.0: 'M-10 190 ' + ' '.join(f'L{x} {y - a * ((1 + math.cos(2 * math.pi * (x - ph) / wl)) / 2) ** pw:.1f}' for x in range(-10, W + 12, 3)) + f' L{W + 10} 190Z'
    o = f'<rect width="{W}" height="{H}" fill="#DFF1F4"/>'
    o += f'<path d="{sea(base - 6, 70, 3)}" fill="#2D7A9C"/>'                        # the far water, darker
    if ft < 2:
        o += f'<path d="{sea(base, 52, h, 1.6, 96)}" fill="#4A9DBD"/>'
    else:
        X, Y = (lambda u: 156 + u * h), (lambda v: base - v * h)
        pt = lambda *q: ' '.join(f'{X(q[i]):.1f} {Y(q[i + 1]):.1f}' for i in range(0, len(q), 2))
        body = (f'M-10 {base} L{min(-10.0, X(-2.9)):.1f} {base} L{X(-2.9):.1f} {base} C{pt(-1.9, .02, -1.25, .3, -.85, .68)} C{pt(-.6, .92, -.3, 1.02, 0, 1)} C{pt(.36, .97, .6, .78, .66, .47)} '
                f'C{pt(.52, .63, .36, .68, .2, .64)} C{pt(-.1, .55, -.2, .3, -.06, .12)} C{pt(.04, .0, .3, -.02, .75, 0)} L{max(W + 10.0, X(.75)):.1f} {base} V190 H-10Z')
        o += f'<path d="{body}" fill="#4A9DBD"/>'
        # lighter water drawn up the face, following the curl
        for k, (dx, op) in enumerate(((.13, .75), (.3, .5), (.5, .32))):
            o += f'<path d="M{pt(-.06 - dx * 1.5, .0)} C{pt(-.3 - dx, .3, -.2 - dx, .62, .02 - dx * .8, .8 + dx * .1)}" stroke="#A9DBE6" stroke-width="{max(1.6, h * .035):.1f}" stroke-linecap="round" fill="none" opacity="{op}"/>'
        o += (f'<path d="M{pt(-.72, .8)} C{pt(-.5, 1.0, -.25, 1.09, .03, 1.06)} C{pt(.44, 1.02, .7, .8, .7, .4)} C{pt(.63, .5, .6, .53, .55, .5)} C{pt(.54, .6, .46, .64, .4, .61)} '
              f'C{pt(.38, .74, .25, .8, .16, .77)} C{pt(.08, .89, -.1, .92, -.18, .87)} C{pt(-.34, .95, -.56, .9, -.72, .8)}Z" fill="#fff"/>')
        for u, v, r in ((.84, .62, .035), (.93, .44, .026), (.78, .84, .028), (.6, 1.06, .024), (.98, .66, .02)):
            o += f'<circle cx="{X(u):.1f}" cy="{Y(v):.1f}" r="{max(1.2, r * h):.1f}" fill="#fff"/>'
        for u, r in ((.5, .1), (.66, .13), (.82, .1), (.95, .07)):                    # foam where the lip lands
            o += f'<circle cx="{X(u):.1f}" cy="{Y(.01):.1f}" r="{r * h:.1f}" fill="#fff"/>'
    o += f'<path d="{sea(base + 12, 64, 3, 1, 30)}" fill="#7CC3D6"/>'
    o += '<path d="M-10 190 V146 C14 142 40 143 60 152 C76 160 88 168 96 190Z" fill="#F1DDB0"/>'
    o += ('<g fill="#163E70"><circle cx="26" cy="97" r="5.2"/><path d="M20 104 q6 -3 12 0 l2.6 17 h-3.4 l-1 -9 v34 h-3.6 l-.6 -19 l-.6 19 h-3.6 v-34 l-1 9 h-3.4z"/></g>')
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="A wave about {ft} feet high, drawn to scale beside a person">{o}</svg>'


def over_numbers(WS, r_now):
    """Overview: waves drawn to scale, each with the squiggle it makes on the seismometer."""
    if not WS:
        return ''
    rep = {0: 1, 1: 3, 2: 6, 3: 10}
    top = max(w[1] for w in WS)
    now = min(WS, key=lambda x: abs(np.log(x[1] / r_now)))[0] if r_now > 0 else None
    cols = ''
    for k, r, _h, n in WS:
        cols += (f'<div class="wcol"><div class="wh">Waves {bin_name(k)}{"<em>now</em>" if k == now else ""}</div><div class="wp">{wave_picture(rep[k])}</div>'
                 f'<div class="wq"><svg viewBox="0 0 240 84" role="img" aria-label="Seismometer squiggle, {um(r)}"><polyline points="{squiggle(10, 230, 42, 36 * r / top, 4 + k)}" fill="none" stroke="{NAVY}" stroke-width="1.4"/></svg></div><b>{um(r)}</b></div>')
    lo, hi = WS[0], WS[-1]
    return theme.panel('Wave size and surf rumble', f'Top: waves at the Camp Ellis buoy, drawn to scale beside a person. Bottom: the squiggle each one makes on the seismometer. Bigger waves, bigger squiggles. '
                       f'Waves {bin_name(hi[0])} shake the island about {hi[1] / lo[1]:.0f} times as hard as waves {bin_name(lo[0])}.',
                       '<style>.wgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.wcol{text-align:center}.wcol svg{display:block;width:100%;height:auto}.wp{border-radius:12px;overflow:hidden}.wq{background:#FFFDF7;border:1px solid #E6E1D5;border-radius:12px;margin:8px 0 6px}'
                       '.wh{font-weight:700;font-size:15px;margin-bottom:6px;white-space:nowrap}.wh em,.cmb em{font-style:normal;font-size:11.5px;font-weight:800;background:#F26649;color:#fff;border-radius:999px;padding:2px 8px;margin-left:7px;vertical-align:1px}.wcol>b{font-size:18px;color:#163E70}'
                       '@media(max-width:820px){.wgrid{grid-template-columns:1fr 1fr;gap:18px 12px}.wh{font-size:13.5px}.wh em{margin-left:4px;padding:1px 6px;font-size:10.5px}}</style>'
                       f'<div class="wgrid">{cols}</div><p class="t-sub" style="margin-top:10px">Ground speed in micrometers per second (µm/s), the middle reading for hours with waves that size. People start to notice shaking at a peak of about 215 µm/s, so nobody on the island would feel any of these.</p>', wide=True)


def hours_joined(S, B):
    if 'hs' not in B or not len(S):
        return pd.DataFrame(columns=['rumble', 'hum', 'hs'])
    return S[['rumble', 'hum']].resample('1h').mean().join(B[['hs']], how='inner').dropna()


def over_two(S, B):
    """Overview: what the hum and the rumble say together, with the typical waves for each of the four combinations."""
    h = hours_joined(S, B)
    if len(h) < 150:
        return ''
    hm, rm = h.hum.median(), h.rumble.median()
    last = S.iloc[-6:].mean()
    cur = (last.hum > hm, last.rumble > rm)
    T = {(True, False): ('Probably a storm far away', 'The deep hum is up, but the surf here is gentle.'), (True, True): ('Rough seas here', 'Both are up at once.'),
         (False, False): ('Quiet sea', 'Both are low.'), (False, True): ('Surf, but no storm', 'Waves are breaking here, but the deep hum is low.')}
    med = {k: h.hs[((h.hum > hm) == k[0]) & ((h.rumble > rm) == k[1])] for k in T}
    cells = ''
    for k, (t, d) in T.items():
        v = med[k]
        if len(v) < 6:
            return ''
        m = float(v.median())
        cells += (f'<div class="cmb{" big" if k == cur else ""}"><small>hum {"high" if k[0] else "low"} · rumble {"high" if k[1] else "low"}</small><h4>{t}{"<em>now</em>" if k == cur else ""}</h4><p>{d}</p>'
                  f'<b>{mp.uvs(m, "len", 1, 1)}</b><span>typical waves · {len(v) / len(h) * 100:.0f}% of hours</span></div>')
    return theme.panel('Two ways the ocean shakes the island', 'The <b>ocean hum</b> is slow, deep shaking from storms far out at sea. The <b>surf rumble</b> is fast shaking from waves breaking on the island. Together they tell you what the sea is doing.',
                       '<style>.cgrid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.cmb{background:#E3EEF5;border-radius:14px;padding:16px 18px;color:#173A4C}.cmb.big{background:#163E70;color:#fff}.cmb small{font-weight:700;font-size:12.5px;opacity:.8}.cmb h4{margin:3px 0 2px;font-size:18px}'
                       '.cmb p{margin:0 0 8px;font-size:14px}.cmb b{display:block;font-size:30px;line-height:1.1}.cmb>span{font-size:13px;font-weight:600}@media(max-width:640px){.cgrid{grid-template-columns:1fr;gap:10px}}</style>'
                       f'<div class="cgrid">{cells}</div><p class="t-sub" style="margin-top:10px">High and low mean above or below the middle reading so far ({um(hm)} for the hum, {um(rm)} for the rumble).</p>', wide=True)


def _axes(W, H, L, T, BT, xmax, ymax, xt, yt, xlab, ylab):
    fs = 13 if W > 600 else 15
    L = L if W > 600 else 42
    xt = xt if W > 600 or len(xt) < 7 else xt[::2]
    X = lambda v: L + v / xmax * (W - L - 24)
    Y = lambda v: T + (1 - v / ymax) * (H - T - BT)
    o = ''
    for v, lab in yt:
        o += f'<path d="M{L} {Y(v):.1f}H{W - 24}" stroke="#E4E8E9"/><text x="{L - 10}" y="{Y(v) + 4:.1f}" font-size="{fs}" text-anchor="end" fill="#5B6B73">{lab}</text>'
    for v, lab in xt:
        o += f'<path d="M{X(v):.1f} {Y(0):.1f}v5" stroke="#9AA9B0"/><text x="{X(v):.1f}" y="{Y(0) + 20:.1f}" font-size="{fs}" text-anchor="middle" fill="#5B6B73">{lab}</text>'
    o += f'<text x="{(L + W) / 2:.0f}" y="{H - 6}" font-size="{fs}" font-weight="700" text-anchor="middle" fill="#5B6B73">{xlab}</text><text x="{L - 40 if W > 600 else 2}" y="14" font-size="{fs}" font-weight="700" fill="#5B6B73">{ylab}</text>'
    return X, Y, o


def _len_t(v, d=0):
    return mp.uvs(v, 'len', 1, d).replace('<span', '<tspan').replace('</span>', '</tspan>')


def pattern_dots(S, B, WS):
    '''Surf rumble against wave height: every hour, the median, and the middle half of hours.'''
    from scipy import stats
    h = hours_joined(S, B)
    if len(h) < 150:
        return ''
    FT = .3048
    ymax, nft = float(np.ceil(h.rumble.max() / 5) * 5), int(np.ceil(h.hs.max() / FT / 2) * 2)
    st = 5 if ymax <= 30 else 10
    g = []                                                         # waves of similar height together; the few biggest are joined until there are 20 hours
    k0 = 0
    for k in range(nft):
        x = h[(h.hs >= k0 * FT) & (h.hs < (k + 1) * FT)]
        rest = h[h.hs >= (k + 1) * FT]
        if len(x) >= 20 and (len(rest) >= 20 or not len(rest)):
            g.append(x)
            k0 = k + 1
    if len(h[h.hs >= k0 * FT]):
        g.append(h[h.hs >= k0 * FT])
    g = [(float(x.hs.median()), *x.rumble.quantile([.25, .5, .75])) for x in g]

    def draw(W, H):
        X, Y, o = _axes(W, H, 62, 28, 56, nft * FT, ymax, [(f * FT, _len_t(f * FT)) for f in range(0, nft + 1, 2)], [(v, v) for v in range(0, int(ymax) + 1, st)],
                        'Wave height at the Camp Ellis buoy', 'Surf rumble (µm/s)')
        band = ' '.join(f'{X(a):.1f},{Y(u):.1f}' for a, l, m, u in g) + ' ' + ' '.join(f'{X(a):.1f},{Y(l):.1f}' for a, l, m, u in g[::-1])
        o += f'<polygon points="{band}" fill="{CORAL}" opacity=".2"/>'
        for t, r in h.iterrows():
            o += f'<circle cx="{X(r.hs):.1f}" cy="{Y(r.rumble):.1f}" r="3.6" fill="{NAVY}" opacity=".32"><title>{t:%b %-d, %-I %p}: waves {r.hs / FT:.1f} ft ({r.hs:.1f} m), surf rumble {um(r.rumble)}</title></circle>'
        o += '<polyline points="' + ' '.join(f'{X(a):.1f},{Y(m):.1f}' for a, l, m, u in g) + f'" fill="none" stroke="{CORAL}" stroke-width="3.2" stroke-linejoin="round"/>'
        return o
    rho = float(h.corr(method='spearman').loc['rumble', 'hs'])
    x = h if len(h) <= 1500 else h.sample(1500, random_state=1)
    times = 2 ** float(stats.theilslopes(np.log(x.rumble), np.log(x.hs))[0])
    top = h.index[h.hs >= 6 * FT].sort_values().to_series()
    storms = int((top.diff() > pd.Timedelta('24h')).sum()) + 1 if len(top) else 0
    few = f' All the hours with waves over {mp.uvs(6 * FT, "len", 1, 0)} so far come from {"one storm" if storms == 1 else f"{storms} storms"}, so that end will firm up with time.' if 0 < storms < 6 else ''
    leg = (f'<div class="legend-row"><span><i style="background:{NAVY};opacity:.5;height:9px;width:9px;border-radius:50%"></i>one hour</span><span><i style="background:{CORAL}"></i>median</span>'
           f'<span><i style="background:{CORAL};opacity:.25;height:11px;width:20px"></i>middle half of hours</span></div>')
    return theme.panel('Surf rumble and wave height', f'Bigger waves shake the island harder (Spearman rank correlation ρ = {rho:.2f}, {len(h):,} hours). When wave height doubles, the surf rumble goes up about {times:.0f} times. '
                       'Hours with the same wave height can differ a lot, so wave height is not the whole story.' + few,
                       leg + mp.two_sizes(draw, 'Hourly surf rumble against significant wave height, with the median and the middle half of hours'), wide=True)


def pattern_both(S, B):
    '''Surf rumble against ocean hum: every hour, colored by wave height, with the two medians.'''
    h = hours_joined(S, B)
    if len(h) < 150:
        return ''
    ymax, xmax = float(np.ceil(h.rumble.max() / 5) * 5), float(np.ceil(h.hum.max() * 2 + .3) / 2)
    st = 5 if ymax <= 30 else 10
    cols = ['#BFE0EC', '#5FB3CE', '#0079B0', '#F26649']
    col = lambda v: next(c for (a, b), c in zip(WAVE_BINS, cols) if a <= v < b)

    def draw(W, H):
        X, Y, o = _axes(W, H, 62, 28, 56, xmax, ymax, [(v, v) for v in range(0, int(xmax) + 1)], [(v, v) for v in range(0, int(ymax) + 1, st)], 'Ocean hum (µm/s)', 'Surf rumble (µm/s)')
        for t, r in h.sort_values('hs').iterrows():
            o += f'<circle cx="{X(r.hum):.1f}" cy="{Y(r.rumble):.1f}" r="5" fill="{col(r.hs)}" stroke="#fff" stroke-width=".7" opacity=".9"><title>{t:%b %-d, %-I %p}: ocean hum {um(r.hum)}, surf rumble {um(r.rumble)}, waves {r.hs / .3048:.1f} ft ({r.hs:.1f} m)</title></circle>'
        return o
    hm, rm = h.hum.median(), h.rumble.median()
    rho = float(h.corr(method='spearman').loc['rumble', 'hum'])
    big = h[h.hs >= WAVE_BINS[3][0]]
    far = h[(h.hum > hm) & (h.rumble <= rm)]
    say = f' Waves {bin_name(3)} came with a hum above {big.hum.min():.1f} µm/s every time.' if len(big) >= 10 else ''
    leg = '<div class="legend-row">' + ''.join(f'<span><i style="background:{c};height:11px;width:11px;border-radius:50%"></i>waves {bin_name(i)}</span>' for i, c in enumerate(cols)) + '</div>'
    return theme.panel('Surf rumble and ocean hum', f'Each dot is one hour, colored by wave height. The hum and the rumble often rise together, but not always (Spearman rank correlation ρ = {rho:.2f}). '
                       f'The hum comes mostly from storm waves far out at sea, and the rumble from waves breaking on the island. In {len(far) / len(h) * 100:.0f}% of hours the hum was above its median while the rumble was below its own, which can mean a storm too far away to bring big waves here.{say}',
                       leg + mp.two_sizes(draw, 'Hourly surf rumble against ocean hum, colored by wave height'), wide=True)


def pattern_storms(S, B):
    """Patterns: the two latest big-wave storms, each line as a share of its own peak, to show which comes first."""
    if 'hs' not in B or not len(S):
        return ''
    g = S[['rumble', 'hum']].resample('1h').mean().join(B[['hs']])
    w = g.hs.rolling(3, center=True, min_periods=1).mean()
    pk, x, H1 = [], w.copy(), pd.Timedelta('1h')
    while x.notna().any() and x.max() >= 2.4384:                       # storms: waves of 8 ft or more
        t = x.idxmax()
        x[(x.index > t - 36 * H1) & (x.index < t + 36 * H1)] = np.nan
        seg = g.loc[t - 30 * H1:t + 24 * H1]
        if len(seg) >= 50 and seg.notna().mean().min() > .8:
            pk.append(t)
    pk = sorted(pk)[-2:]
    if not pk:
        return ''
    cols, leads = '', []
    for t in pk:
        seg = g.loc[t - 30 * H1:t + 24 * H1].rolling(3, center=True, min_periods=1).mean()
        XX, YY = (lambda a: 14 + (a + 30) / 54 * 412), (lambda v: 196 - v * 166)
        o = '<path d="M14 196H426" stroke="#C9D0D3"/>' + f'<path d="M{XX(0):.0f} 22V196" stroke="{CORAL}" stroke-dasharray="4 4"/>'
        for c, col in (('hs', YEL), ('hum', PURPLE), ('rumble', NAVY)):
            o += f'<polyline fill="none" stroke-width="3.2" stroke-linejoin="round" stroke="{col}" points="' + ' '.join(f'{XX((a - t) / H1):.1f},{YY(v / seg[c].max()):.1f}' for a, v in seg[c].dropna().items()) + '"/>'
        for a, l in ((-24, '1 day before'), (0, 'biggest waves'), (24, '1 day after')):
            o += f'<text x="{min(XX(a), 388):.0f}" y="216" font-size="13" font-weight="600" text-anchor="middle" fill="#5B6B73">{l}</text>'
        leads += [round((t - seg[c].idxmax()) / H1) for c in ('hum', 'rumble')]
        cols += f'<div><h4>{t:%b %-d} storm: waves up to {mp.uvs(float(g.hs[t]), "len", 1, 1)}</h4><svg viewBox="0 0 440 224" role="img" aria-label="Hum, rumble, and wave height through the {t:%b %-d} storm">{o}</svg></div>'
    lo, hi = min(leads), max(leads)
    say = (f' {"In both storms" if len(pk) == 2 else "In this storm"}, the shaking peaked {f"{lo} to {hi}" if lo != hi else lo} hours before the biggest waves.' if lo > 0 else '')
    leg = '<div class="legend-row" style="justify-content:center">' + ''.join(f'<span><i style="background:{c}"></i>{n}</span>' for n, c in (('Ocean hum', PURPLE), ('Surf rumble', NAVY), ('Wave height', YEL))) + '</div>'
    return theme.panel('Follow a storm: what peaks first?', f'The {"two latest storms" if len(pk) == 2 else "latest storm"} with waves over {mp.uvs(2.4384, "len", 1, 0)} at the Camp Ellis buoy. Each line is shown as a share of its own highest point, so you can compare the timing.{say}',
                       '<style>.sgrid{display:grid;grid-template-columns:1fr 1fr;gap:22px}.sgrid svg{display:block;width:100%;height:auto}.sgrid h4{margin:6px 0 2px;font-size:15px}@media(max-width:720px){.sgrid{grid-template-columns:1fr}}</style>' + leg + f'<div class="sgrid">{cols}</div>', wide=True)


RAM_MAP = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ram_map.json')))   # real coast round Ram Island (OpenStreetMap), tools/make_jetty_map.py


def pattern_rose(S, B):
    if 'hs' not in B or 'dm' not in B or not len(S):
        return ''
    h = S[['rumble']].resample('1h').mean().join(B[['hs', 'dm']], how='inner').dropna()
    h = h[(h.hs > .5) & (h.hs < 1.5)]          # compare waves of about the same size (1.6 to 5 ft)
    if len(h) < 50:
        return ''
    sec = h.dm.apply(mp.sector)
    med, cnt = h.groupby(sec).rumble.median(), h.groupby(sec).rumble.size()
    vals = [float(med[k]) if cnt.get(k, 0) >= 8 else None for k in range(16)]
    if sum(v is not None for v in vals) < 3:
        return ''
    tips = [f'Waves from the {mp.D16[k]}: typically {um(vals[k])} ({cnt[k]} hours)' if vals[k] is not None else '' for k in range(16)]
    share = (cnt / cnt.sum()).reindex(range(16)).fillna(0)
    ok = [k for k in range(16) if vals[k] is not None]
    best, worst = max(ok, key=lambda k: vals[k]), min(ok, key=lambda k: vals[k])
    side = (f'<div class="rose-side"><p><b>Waves from the {mp.D16[best]}</b> shake the island hardest: typically {um(vals[best])} for waves 1.6 to 5 ft high.</p>'
            f'<p><b>Waves from the {mp.D16[worst]}</b> shake it least: typically {um(vals[worst])}.</p>'
            f'<div class="wxkey" style="margin:14px 0 0"><span>gentle</span><span class="gr" style="background:linear-gradient(90deg,{",".join(mp.ROSE)})"></span><span>shakes it most</span></div>'
            '<p class="t-sub" style="margin-top:8px">Wave height and direction (where the waves come from) from the Camp Ellis buoy. The gray band round the edge shows how often waves came from each direction. '
            'The map underneath shows the coast, islands and jetties about 3 km (2 mi) around Ram Island (OpenStreetMap). Ram Island is in the middle, to scale, with a dot for the seismometer.</p></div>')
    return theme.panel('Which waves shake the island most?', 'How hard the island shakes for waves of about the same size, by the direction the waves come from.',
                       f'<div class="rose-wrap">{mp.rose(vals, tips, "Ram Island", "Surf rumble by wave direction", freq=list(share), geo=dict(RAM_MAP, colors=["#163E70"]))}{side}</div>', wide=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=os.path.join(HERE, '..', 'buoys', SLUG, 'data'))
    ap.add_argument('--out', default=os.path.join(HERE, '..', 'site', SLUG))
    a = ap.parse_args()
    build(a.data, a.out)
