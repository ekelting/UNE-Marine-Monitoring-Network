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


def word(x):
    return 'calm' if x < 1.5 else 'lively' if x < 2.5 else 'rough' if x < 4 else 'stormy'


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
        hi = cy - np.clip(y['hi'].values, -clip, clip) / clip * RH * .9
        lo = cy - np.clip(y['lo'].values, -clip, clip) / clip * RH * .9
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
        good = D[D.n >= 72]
        calm_r = float(good['rumble'].quantile(.1)) if len(good) >= 7 else float(S['rumble'].min())
        calm_h = float(good['hum'].quantile(.1)) if len(good) >= 7 else float(S['hum'].min())
        D['rx'], D['hx'] = D['rumble'] / calm_r, D['hum'] / calm_h
        D.loc[D.n < 36, ['rx', 'hx']] = np.nan
        D['hours'] = D['n'] / 6
        D['quakes'] = F.groupby(F['t'].dt.normalize()).size().reindex(D.index).fillna(0) if len(F) else 0.0
        S['rx'], S['hx'] = S['rumble'] / calm_r, S['hum'] / calm_h
    # ---------- hero ----------
    last = S.index.max() if have else None
    now_local = pd.Timestamp.now(tz=TZ).tz_localize(None)
    stale = (not have) or (now_local - last) > pd.Timedelta('4h')
    tiles = ''
    if len(F):
        q = F.sort_values('t').iloc[-1]
        tiles += mp.tile('Last earthquake felt', f'M{q["mag"]:.1f}', f'{q["t"]:%b %-d} · {mp.uvs(q["dist_km"], "dist", 0, 0)} away · {html.escape(str(q["place"]))}')
        m0 = now_local.to_period('M')
        nm = int((F['t'].dt.to_period('M') == m0).sum())
        tiles += mp.tile(f'Earthquakes felt in {now_local:%B}', f'{nm}', 'big enough, or close enough, to show up on Ram Island')
    if have:
        r = S['rx'].iloc[-6:].mean()
        tiles += mp.tile('Surf rumble now', f'{r:.1f}× calm', f'{word(r)} · how hard breaking waves are shaking the island')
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
        r_now = S['rx'].iloc[-6:].mean()
        h_now = S['hx'].iloc[-6:].mean()
        ov1 = theme.panel('The last 24 hours', 'Each line is one hour, read left to right like a page. The lines get thicker when the ground shakes harder: '
                          'steady thickening is the surf, a sudden burst is an earthquake (boxed when one is on the USGS list).', drum(H, Q), wide=True)
        ov2 = theme.panel('What it is feeling now', '',
                          f'<p><b>Surf rumble: {r_now:.1f}× a calm day ({word(r_now)}).</b> Waves breaking on the island shake it at 1 to 10 times a second.</p>'
                          f'<p><b>Ocean hum: {h_now:.1f}× a quiet day.</b> A slow, deep shaking every 3 to 10 seconds from storm waves far out at sea, '
                          f'pressing on the sea floor. It often rises a day before big swell arrives.</p>')
        # recent
        t7 = S.index.max() - pd.Timedelta('7D')
        R = S.loc[t7:].resample('1h').mean()
        rc1 = theme.panel('The last 7 days', 'Hour by hour, compared with a calm day (1× is calm).',
                          mp.line_chart([('Surf rumble', NAVY, R['rx'], False), ('Ocean hum', PURPLE, R['hx'], False)], conv='', y0=0, label='Surf rumble and ocean hum, last 7 days', d=0), wide=True)
        bb = B['hs'].loc[t7:] if 'hs' in B else pd.Series(dtype=float)
        rc2 = theme.panel('Waves offshore', 'The Camp Ellis wave buoy over the same 7 days.',
                          mp.line_chart([('Wave height', YEL, bb, False)], 'len', 0, label='Wave height at the Camp Ellis buoy, last 7 days'), wide=True) if bb.notna().any() else ''
        f7 = F[F['t'] >= t7] if len(F) else F
        rc3 = theme.panel('Earthquakes this week', '' if len(f7) else 'None big enough, or close enough, to show up on Ram Island.',
                          qtable(f7) if len(f7) else '')
        # patterns
        pa = pattern_reach(Q)
        pb = pattern_two(D)
        pc = pattern_rose(S, B)
        # big events
        def top3(s, f):
            s = s.dropna()
            return [(f'{t:%b %-d, %Y}', f(v)) for t, v in s.nlargest(3).items()]
        groups = [('Hardest surf rumble', top3(D['rx'], lambda v: f'{v:.1f}× calm')), ('Loudest ocean hum', top3(D['hx'], lambda v: f'{v:.1f}× quiet'))]
        if len(F):
            fm = F.sort_values('mag', ascending=False).head(3)
            groups.append(('Biggest earthquake felt', [(f'{q["t"]:%b %-d, %Y} · {str(q["place"])[:40]}', f'M{q["mag"]:.1f}') for _, q in fm.iterrows()]))
            fc = F.sort_values('dist_km').head(3)
            groups.append(('Closest earthquake felt', [(f'{q["t"]:%b %-d, %Y} · M{q["mag"]:.1f}', mp.uvs(q['dist_km'], 'dist', 0, 0)) for _, q in fc.iterrows()]))
        backs = {}
        for label, col in (('Hardest surf rumble', 'rx'), ('Loudest ocean hum', 'hx')):
            s = D[col].dropna()
            if len(s):
                backs[label] = ('What was going on', why(s.idxmax(), B, Wx), 'From the Camp Ellis wave buoy and the Ram Island weather station.')
        be = theme.record_cards('Days that stood out', 'The most extreme day for each, with the next two underneath. Tap a card to see why.', groups, backs)
        be2 = theme.panel('Every earthquake it felt', f'{len(F)} earthquakes from the USGS list showed up on Ram Island since the record starts.', qtable(F.sort_values('t', ascending=False).head(40)), wide=True) if len(F) else ''
        # full record
        rmax = max(4.0, float(D['rx'].quantile(.98)) if D['rx'].notna().any() else 4)
        hmax = max(3.0, float(D['hx'].quantile(.98)) if D['hx'].notna().any() else 3)
        days = mp.day_by_day(D, [
            ('Surf rumble', 'How hard breaking waves shook the island each day, compared with a calm day.', 'rx', RUMBLE, 1, rmax,
             lambda d, v: f'{d}: {v:.1f}× calm', 'calm', f'{rmax:.0f}×+ stormy'),
            ('Ocean hum', 'The slow, deep hum from storms far out at sea each day, compared with a quiet day.', 'hx', HUM, 1, hmax,
             lambda d, v: f'{d}: {v:.1f}× quiet', 'quiet', f'{hmax:.0f}×+'),
            ('Earthquakes felt', 'How many earthquakes showed up on the seismometer each day.', 'quakes', QRAMP, 0, 2, lambda d, v: f'{d}: {v:.0f}', '0', '2+')], group='sdays')
        fx = lambda v: f'{v:.1f}×'
        meas = [dict(name='Surf rumble', rows=mp.month_rows(D['rx'], fx), ramp=RUMBLE, fmt=fx, note='Daily average, compared with a calm day.'),
                dict(name='Ocean hum', rows=mp.month_rows(D['hx'], fx), ramp=HUM, fmt=fx, note='Daily average, compared with a quiet day.'),
                dict(name='Earthquakes felt', rows=mp.month_rows(D['quakes'], lambda v: f'{v:.0f} earthquakes', total=True), total=True, note='Earthquakes from the USGS list that showed up on Ram Island.')]
        S[['rumble', 'hum']].round(4).to_csv(os.path.join(out_dir, 'data', 'shaking_10min.csv'), index_label='time_eastern')
        if len(Q):
            Q.drop(columns=['t', 'ta']).to_csv(os.path.join(out_dir, 'data', 'earthquakes_checked.csv'), index=False)
        dl = theme.dl_menu('<a href="data/shaking_10min.csv" download>Surf rumble and ocean hum, every 10 minutes (CSV) ↓</a>'
                           '<a href="data/earthquakes_checked.csv" download>Every earthquake checked (CSV) ↓</a>')
        fr = theme.panel('Day by day', '', days, wide=True) + theme.panel('Month by month', '', theme.month_picker('smo', meas), wide=True)
        tabs = [('overview', 'overview', f'<div class="panels">{ov1}{ov2}</div>'),
                ('recent', 'recent', f'<div class="panels">{rc1}{rc2}{rc3}</div>'),
                ('patterns', 'patterns', f'<div class="panels">{pa}{pb}{pc}</div>'),
                ('big-events', 'big events', f'<div class="panels">{be}{be2}</div>'),
                ('full-record', 'full record', f'<div class="panels">{fr}</div>')]
    first = f'{S.index.min():%b %-d, %Y}' if have else 'April 2025'
    data = mp.data_band(f'Ground motion on Ram Island since {first}', tabs, dl if have else '')
    how = ('<p><b>How fast the ground moves.</b> A seismometer measures how fast the ground moves, in micrometres per second (µm/s: a thousandth of a millimetre each second). '
           'Ours is a Raspberry Shake RS3D with three sensors (up and down, north and south, east and west), reading 100 times a second. This page uses the up-and-down sensor.</p>'
           '<p><b>A weight on a spring.</b> Each sensor (a geophone) is a small magnet hanging on a spring inside a coil of wire. When the ground moves, the coil moves but the magnet '
           'lags behind, which makes a tiny electric current.</p>'
           '<p><b>Why it matters.</b> The same instrument hears earthquakes thousands of miles away and the waves breaking on Ram Island, so it links what happens in the ocean and '
           'the ground to what we measure in Saco Bay.</p>'
           '<p><b>In the house.</b> It sits inside the house on the island, so it also feels footsteps and doors when people are there, and the house moving in strong wind. '
           'The 10-minute numbers use the middle of ten 1-minute values, so short bumps like these mostly drop out.</p>')
    gloss = ('<div class="gloss"><b>Ground velocity (µm/s)</b><div><p>How fast the ground moves, in micrometres per second: a thousandth of a millimetre each second.</p></div></div>'
             '<div class="gloss"><b>Surf rumble</b><div><p>How hard the ground shakes 1 to 10 times a second, mostly from waves breaking on the island. '
             'Shown compared with a calm day: 2× means twice as much shaking.</p></div></div>'
             '<div class="gloss"><b>Ocean hum</b><div><p>A slow shaking every 3 to 10 seconds, felt all over the world: storm waves far out at sea press on the sea floor. '
             'Scientists call it the microseism.</p></div></div>'
             '<div class="gloss"><b>Magnitude</b><div><p>How much energy an earthquake released. Each step up is about 32 times more energy: an M5 is 32 times an M4.</p></div></div>'
             '<div class="gloss"><b>Felt</b><div><p>An earthquake counts as felt when the shaking at the time its waves should arrive is at least 3 times the background '
             '(“clear” at 6 times). Far too small for a person to feel: these movements are thinner than a hair.</p></div></div>')
    dat = (f'<ul><li>A Raspberry Shake RS3D, station {cfg["network"]}.{cfg["station"]}, inside the house on Ram Island since April 24, 2025. The record is public on Raspberry Shake’s FDSN server; '
           'this page uses the up-and-down (vertical) sensor.</li>'
           '<li>Earthquakes: the USGS list (magnitude 5.5 and up anywhere, 4 and up within 3,000 km, 2 and up within 500 km).</li>'
           '<li>Every 10 minutes: the median of ten 1-minute shaking values, so one footstep or gust doesn’t count.</li>'
           f'<li>Funded by the {html.escape(cfg.get("funding", "University of New England"))}.</li></ul>' + theme.CREDITS)
    about = theme.about('seis', how, gloss, dat, title='About this seismometer', slug=SLUG)
    page = mp.page(SLUG, 'seis', 'Ram Island seismometer · Current Analysis: Saco Bay',
                   'Earthquakes and storm surf felt by the Raspberry Shake seismometer on Ram Island, Saco Bay.', hero, data, about)
    open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8').write(page)
    lt = dict(time=str(last) if have else None)
    if have:
        lt.update(rumble_x=round(float(S['rx'].iloc[-6:].mean()), 2), hum_x=round(float(S['hx'].iloc[-6:].mean()), 2))
    json.dump(lt, open(os.path.join(out_dir, 'data', 'latest.json'), 'w'))
    print(f'✅ Ram Island seismometer built — {len(S):,} ten-minute values, {len(F)} earthquakes felt')


def why(day, B, Wx):
    out = []
    b = B.loc[day:day + pd.Timedelta('23h59min')] if len(B) else B
    if len(b) and 'hs' in b and b['hs'].notna().any():
        t = b['hs'].idxmax()
        dr = f' from the {mp.D16[mp.sector(b["dm"][t])]}' if 'dm' in b and np.isfinite(b['dm'][t]) else ''
        out.append(f'Waves at the Camp Ellis buoy reached {b["hs"].max() * 3.28084:.1f} ft{dr}.')
    w = Wx.loc[day:day + pd.Timedelta('23h59min')] if len(Wx) else Wx
    if len(w) and 'wind_ms' in w and w['wind_ms'].notna().any():
        g = f', with gusts to {w["gust_ms"].max() * 2.23694:.0f} mph' if 'gust_ms' in w and w['gust_ms'].notna().any() else ''
        out.append(f'Wind on Ram Island averaged {w["wind_ms"].mean() * 2.23694:.0f} mph{g}.')
    if not out:
        out.append('No wave or wind readings for that day.')
    return out


def qtable(F):
    rows = ''.join(f'<tr><td>{q["t"]:%b %-d, %Y, %-I:%M %p}</td><td><b>M{q["mag"]:.1f}</b></td><td>{html.escape(str(q["place"]))}</td>'
                   f'<td>{mp.uvs(q["dist_km"], "dist", 0, 0)}</td><td>{q["felt"]}</td></tr>' for _, q in F.iterrows())
    return f'<table class="stbl"><thead><tr><th>When</th><th>Size</th><th>Where</th><th>Distance</th><th>On Ram Island</th></tr></thead><tbody>{rows}</tbody></table>'


def pattern_reach(Q):
    q = Q[Q['felt'].isin(['clear', 'faint', 'not felt'])] if len(Q) else Q
    if len(q) < 5:
        return theme.panel('How far away can it hear an earthquake?', 'This chart fills in as earthquakes are checked.', '')
    W, Hh, L, B = 960, 260, 56, 40
    d0, d1 = 30, 20000
    X = lambda km: L + math.log10(max(km, d0) / d0) / math.log10(d1 / d0) * (W - L - 20)
    m0, m1 = 1.5, max(8, float(q['mag'].max()) + .3)
    Y = lambda m: 14 + (1 - (m - m0) / (m1 - m0)) * (Hh - 14 - B)
    out = []
    for m in range(2, int(m1) + 1):
        out.append(f'<line x1="{L}" x2="{W - 20}" y1="{Y(m):.0f}" y2="{Y(m):.0f}" stroke="#E4E8E9"/><text x="{L - 8}" y="{Y(m) + 4:.0f}" font-size="12" text-anchor="end" fill="#5B6B73">M{m}</text>')
    for km in (50, 100, 300, 1000, 3000, 10000):
        out.append(f'<text x="{X(km):.0f}" y="{Hh - 18}" font-size="12" text-anchor="middle" fill="#5B6B73">{mp.uvs(km, "dist", 0, 0).replace("<span", "<tspan").replace("</span>", "</tspan>")}</text>')
    for _, r in q.iterrows():
        tip = f'M{r["mag"]:.1f} · {r["place"]} · {r["dist_km"] * 0.621371:,.0f} mi · {r["felt"]}'
        if r['felt'] in ('clear', 'faint'):
            out.append(f'<circle cx="{X(r["dist_km"]):.0f}" cy="{Y(r["mag"]):.0f}" r="{6 if r["felt"] == "clear" else 5}" fill="{CORAL}" stroke="#fff"><title>{html.escape(tip)}</title></circle>')
        else:
            out.append(f'<circle cx="{X(r["dist_km"]):.0f}" cy="{Y(r["mag"]):.0f}" r="5" fill="none" stroke="#9FB3C8" stroke-width="1.6"><title>{html.escape(tip)}</title></circle>')
    out.append(f'<text x="{(L + W) / 2:.0f}" y="{Hh - 2}" font-size="12" font-weight="700" text-anchor="middle" fill="#5B6B73">Distance from Ram Island</text>')
    leg = (f'<div class="legend-row"><span><i style="background:{CORAL};height:10px;width:10px;border-radius:50%"></i>showed up on Ram Island</span>'
           f'<span><i style="background:none;border:1.6px solid #9FB3C8;height:10px;width:10px;border-radius:50%;box-sizing:border-box"></i>too small or too far</span></div>')
    return theme.panel('How far away can it hear an earthquake?', 'Every earthquake checked from the USGS list, by distance and size. The farther away, the bigger an earthquake has to be to show up.',
                       leg + f'<svg class="chart-svg" viewBox="0 0 {W} {Hh}" width="100%" role="img" aria-label="Earthquakes by distance and size, felt or not">{"".join(out)}</svg>', wide=True)


def pattern_two(D):
    d = D.dropna(subset=['rx', 'hx'], how='all')
    if len(d) < 10:
        return ''
    d = D.loc[d.index.min():]
    n = len(d)
    W, L = 960, 74
    cw = (W - L - 10) / n
    rmax = max(4.0, float(d['rx'].quantile(.98)))
    hmax = max(3.0, float(d['hx'].quantile(.98)))
    out = []
    for k, (t, r) in enumerate(d.iterrows()):
        for y, v, ramp, lo, hi in ((24, r['hx'], HUM, 1, hmax), (96, r['rx'], RUMBLE, 1, rmax)):
            if np.isfinite(v):
                out.append(f'<rect x="{L + k * cw:.2f}" y="{y}" width="{cw + .3:.2f}" height="56" fill="{theme.ramp_at(ramp, (v - lo) / (hi - lo))}"><title>{t:%b %-d}: {v:.1f}×</title></rect>')
    out.append(f'<text x="{L - 8}" y="48" font-size="13" font-weight="700" text-anchor="end" fill="#4E4170">ocean</text><text x="{L - 8}" y="64" font-size="13" font-weight="700" text-anchor="end" fill="#4E4170">hum</text>'
               f'<text x="{L - 8}" y="120" font-size="13" font-weight="700" text-anchor="end" fill="{NAVY}">surf</text><text x="{L - 8}" y="136" font-size="13" font-weight="700" text-anchor="end" fill="{NAVY}">rumble</text>')
    for t in pd.date_range(d.index.min(), d.index.max(), freq='MS'):
        k = (t - d.index.min()).days
        out.append(f'<text x="{L + k * cw:.0f}" y="172" font-size="12" fill="#5B6B73">{t:%b %Y}</text>')
    c = d[['rx', 'hx']].dropna()
    lag = ''
    if len(c) > 30:
        cc = {k: c['rx'].corr(c['hx'].shift(k)) for k in (0, 1)}
        if cc[1] > cc[0]:
            lag = ' On this record the hum tends to rise a day before the surf.'
    return theme.panel('Two ways the ocean shakes the island', 'The seismometer hears two different ocean sounds: a deep, slow hum from storms far out at sea, felt through '
                       'the sea floor, and a faster rumble from waves breaking on the island itself. One stripe per day; darker means more.' + lag,
                       f'<svg class="chart-svg" viewBox="0 0 {W} 180" width="100%" role="img" aria-label="Daily ocean hum and surf rumble">{"".join(out)}</svg>', wide=True)


RAM_MAP = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ram_map.json')))   # real coast round Ram Island (OpenStreetMap), tools/make_jetty_map.py


def pattern_rose(S, B):
    if 'hs' not in B or 'dm' not in B or not len(S):
        return ''
    h = S[['rx']].resample('1h').mean().join(B[['hs', 'dm']], how='inner').dropna()
    h = h[(h.hs > .5) & (h.hs < 1.5)]          # compare waves of about the same size (1.6 to 5 ft)
    if len(h) < 50:
        return ''
    sec = h.dm.apply(mp.sector)
    med, cnt = h.groupby(sec).rx.median(), h.groupby(sec).rx.size()
    vals = [float(med[k]) if cnt.get(k, 0) >= 8 else None for k in range(16)]
    if sum(v is not None for v in vals) < 3:
        return ''
    tips = [f'Waves from the {mp.D16[k]}: {vals[k]:.1f}× calm on average ({cnt[k]} hours)' if vals[k] is not None else '' for k in range(16)]
    share = (cnt / cnt.sum()).reindex(range(16)).fillna(0)
    ok = [k for k in range(16) if vals[k] is not None]
    best, worst = max(ok, key=lambda k: vals[k]), min(ok, key=lambda k: vals[k])
    side = (f'<div class="rose-side"><p><b>Waves from the {mp.D16[best]}</b> shake the island hardest: {vals[best]:.1f}× a calm day for waves 1.6 to 5 ft high.</p>'
            f'<p><b>Waves from the {mp.D16[worst]}</b> shake it least: {vals[worst]:.1f}×.</p>'
            f'<div class="wxkey" style="margin:14px 0 0"><span>gentle</span><span class="gr" style="background:linear-gradient(90deg,{",".join(mp.ROSE)})"></span><span>shakes it most</span></div>'
            '<p class="t-sub" style="margin-top:8px">Wave height and direction (where the waves come from) from the Camp Ellis buoy. The grey band round the edge shows how often waves came from each direction. '
            'The map underneath shows the coast, islands and jetties about 3 km (2 mi) around Ram Island (OpenStreetMap). Ram Island is in the middle, to scale, with a dot for the seismometer. Hover a wedge for its numbers.</p></div>')
    return theme.panel('Which waves shake the island most?', 'How hard the island shakes for waves of about the same size, by the direction the waves come from.',
                       f'<div class="rose-wrap">{mp.rose(vals, tips, "Ram Island", "Surf rumble by wave direction", freq=list(share), geo=dict(RAM_MAP, colors=["#163E70"]))}{side}</div>', wide=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=os.path.join(HERE, '..', 'buoys', SLUG, 'data'))
    ap.add_argument('--out', default=os.path.join(HERE, '..', 'site', SLUG))
    a = ap.parse_args()
    build(a.data, a.out)
