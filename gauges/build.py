"""Camp Ellis jetty wave gauges: a finished deployment (Mar 29 to May 7, 2026), so the page is built from the one data file
in buoys/camp-ellis-jetty-gauges/data, compared with the Camp Ellis wave buoy offshore and the wind on Ram Island.
Usage: python gauges/build.py --data buoys/camp-ellis-jetty-gauges/data --out site/camp-ellis-jetty-gauges"""
import argparse
import html
import json
import os
import shutil
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'shared'))
import mapjs  # noqa: E402
import theme  # noqa: E402
import minipage as mp  # noqa: E402

SLUG = 'camp-ellis-jetty-gauges'
JETTY_MAP = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'jetty_map.json')))   # real coast and jetties (OpenStreetMap), tools/make_jetty_map.py
SHORE_NORMAL = 78   # degrees: the beach from the Saco River north jetty to Ferry Beach faces 78° (Maine Geological Survey shoreline trend 168°/348°)
WEST, EAST, BUOY = '#B8417A', '#163E70', '#FFC425'
HS_RAMP = ['#F9E6EF', '#E7A3C3', '#B8417A', '#5E1D3D']
WAVE_RAMP = ['#FFF6E3', '#FFC425', '#F79026', '#F26649']
FT = 3.28084


def ft(m, d=1):
    return mp.uvs(m, 'len', d, d)


def load(data_dir, out_dir):
    cfg = json.load(open(os.path.join(data_dir, '..', 'site.json')))
    d = pd.read_csv(os.path.join(data_dir, cfg['data_file']))
    d['t'] = pd.to_datetime(d['time_eastern'])
    site = os.path.dirname(os.path.abspath(out_dir))
    def rd(slug, cols):
        p = os.path.join(site, slug, 'data', 'hourly.csv')
        try:
            x = pd.read_csv(p, parse_dates=['time_local']).set_index('time_local')
            return x[[c for c in cols if c in x]]
        except Exception as e:
            print(f'::warning::{slug} hourly data not found for the jetty gauge page ({e})')
            return pd.DataFrame(columns=cols)
    buoy = rd(cfg.get('compare_buoy', 'camp-ellis'), ['hs', 'tp', 'dm'])
    wind = rd('ram-island', ['wind_ms', 'gust_ms', 'wind_dir'])
    return cfg, d, buoy, wind


def build(data_dir, out_dir):
    cfg, d, buoy, wind = load(data_dir, out_dir)
    W = d[d.gauge == 'West gauge'].set_index('t').sort_index()
    E = d[d.gauge == 'East gauge'].set_index('t').sort_index()
    t0, t1 = d['t'].min(), d['t'].max()
    B = buoy.loc[t0.floor('D'):t1.ceil('D')]
    Wd = wind.loc[t0.floor('D'):t1.ceil('D')]
    hs = 'significant_wave_height_m'
    # hourly join with the buoy
    H = pd.DataFrame({'west': W[hs].resample('1h').mean(), 'east': E[hs].resample('1h').mean()})
    H = H.join(B, how='left')
    rW, rE = (H['west'] / H['hs']).dropna(), (H['east'] / H['hs']).dropna()

    # ---------- hero ----------
    big = d.loc[d[hs].idxmax()]
    hmax = d.loc[d['max_wave_height_m'].idxmax()]
    tiles = (mp.tile('Biggest waves at the jetty', ft(big[hs]), f'{big.gauge.split()[0]} gauge, {big.t:%b %-d} (significant wave height)')
             + mp.tile('Highest single wave', ft(hmax['max_wave_height_m']), f'{hmax.gauge.split()[0]} gauge, {hmax.t:%b %-d}, {hmax.t:%-I:%M %p}')
             + mp.tile('Compared with offshore', f'{rW.median() * 100:.0f}% · {rE.median() * 100:.0f}%',
                       'typical wave height at the west · east gauge, as a share of the Camp Ellis buoy'))
    intro = ('Two pressure wave gauges on the sea floor at Camp Ellis, spring 2026, on either side of the spot where a new spur is being built off the north jetty, set out with the City of Saco. '
             'Every 30 minutes they recorded a 5-minute burst of the waves passing overhead and the water level.')
    pills = (f'<span class="pill stale">Finished · in the water {cfg.get("deployed", "")}</span>'
             f'<a class="pill" href="{html.escape(cfg["source_url"])}">On UNE Monitoring ↗</a>')
    hero = theme.hero(SLUG, 'gauge', 'Camp Ellis', 'Jetty wave gauges', intro, pills, tiles, 3,
                      extra=theme.units_ctl('u-si', 'u-us'))

    # ---------- overview ----------
    series = [('West gauge', WEST, W[hs], False), ('East gauge', EAST, E[hs], False), ('Camp Ellis wave buoy (offshore)', BUOY, B['hs'] if 'hs' in B else pd.Series(dtype=float), True)]
    top_days = []
    for t, v in d.groupby(d['t'].dt.normalize())[hs].max().sort_values(ascending=False).items():   # the biggest days, at least 4 days apart
        if all(abs((t - u).days) >= 4 for u in top_days):
            top_days.append(t)
        if len(top_days) == 3:
            break
    wl = d.set_index('t')['water_level_mllw_m'].sort_index()
    rc1 = mp.every_reading([('Wave height', 'len', '', [(n, c, x) for n, c, x, _ in series]), ('Water level', 'len', '', [('Water level above MLLW', '#163E70', wl)])],
                           f'The whole record, {t0:%B %-d} to {t1:%B %-d, %Y}, with wave height at the Camp Ellis buoy offshore.')
    md = lambda x: mp.uvs(float(x.median()), 'len', 1, 1)
    pk = d['peak_wave_period_s'].dropna()
    tr = wl.resample('1D').agg(lambda x: x.max() - x.min() if len(x) >= 40 else np.nan).dropna()
    cards = [(f'Waves about {md(W[hs])} at the west gauge', f'The east gauge typically saw {md(E[hs])}, over its shorter record from {E.index.min():%B %-d}.'),
             ('Smaller waves than offshore', f'The west gauge typically saw {rW.median() * 100:.0f}% of the wave height at the Camp Ellis buoy, and the east gauge {rE.median() * 100:.0f}%.'),
             (f'A wave every {pk.median():.0f} seconds', f'Half of the time the strongest waves arrived {pk.quantile(.25):.0f} to {pk.quantile(.75):.0f} seconds apart.')]
    if len(tr) >= 5:
        cards.append((f'Tides of about {md(tr)}', f'The difference between the lowest and highest water on a typical day.'))
    typ = mp.typical_panel(cards, f'{t0:%b %-d} – {t1:%b %-d, %Y}.', 'A typical day, spring 2026')
    gs = cfg['gauges']
    whr = mp.where_panel('were the gauges', [('West gauge', mp.position(gs[0]['lat'], gs[0]['lon'])), ('East gauge', mp.position(gs[1]['lat'], gs[1]['lon'])), ('Instrument', 'Pressure wave gauges'),
                                             ('Reported', 'a 5-minute burst every 30 minutes')], ['wave height', 'wave period', 'water level'])
    span = (t1 - t0).total_seconds()
    def bars(x, col):
        dt = x.index.to_series().diff() > pd.Timedelta('2h')
        grp = dt.cumsum()
        out = ''
        for _, g in x.groupby(grp.values):
            a = (g.index.min() - t0).total_seconds() / span * 100
            b = (g.index.max() - t0).total_seconds() / span * 100
            out += f'<i style="left:{a:.2f}%;width:{max(b - a, .4):.2f}%;background:{col}" title="{g.index.min():%b %-d} – {g.index.max():%b %-d}"></i>'
        return out
    mid = t0 + (t1 - t0) / 2
    rc2 = theme.panel('When the gauges were in the water', 'The west gauge came out twice to download its data. The east gauge’s first two deployments recorded nothing, so its record starts April 20.',
                      f'<div class="tlrow"><span>West gauge</span><div class="tl">{bars(W, WEST)}</div></div>'
                      f'<div class="tlrow"><span>East gauge</span><div class="tl">{bars(E, EAST)}</div></div>'
                      f'<div class="tlax"><span></span><div><span>{t0:%b %-d}</span><span>{mid:%b %-d}</span><span>{t1:%b %-d}</span></div></div>')
    # ---------- patterns ----------
    pts = []
    for col, c, nm in (('west', WEST, 'West'), ('east', EAST, 'East')):
        x = H[['hs', col]].dropna()
        pts += [(r.hs, r[col], c, f'{nm} gauge {t:%b %-d %-I %p}: {r[col] * FT:.1f} ft at the jetty, {r.hs * FT:.1f} ft offshore') for t, r in x.iterrows()]
    pa = theme.panel('How much smaller are the waves at the jetty?', f'Each dot is one hour: the wave buoy offshore against the gauge. Dots below the dashed line mean smaller waves at the jetty. '
                     f'Typically the west gauge saw {rW.median() * 100:.0f}% of the offshore height and the east gauge {rE.median() * 100:.0f}%.',
                     '<div class="legend-row"><span><i style="background:' + WEST + '"></i>West gauge</span><span><i style="background:' + EAST + '"></i>East gauge</span></div>'
                     + mp.scatter(pts, one_to_one=True, label='Wave height offshore against at the jetty', xname='Wave height offshore (Camp Ellis buoy)', yname='At the jetty'), wide=True)
    pb = ''
    if 'dm' in H and H['dm'].notna().any():
        x = H[['hs', 'dm']].join(pd.DataFrame({'r': pd.concat([rW, rE]).groupby(level=0).mean()}), how='inner').dropna()
        x = x[x.hs > .25]
        sec = x.dm.apply(mp.sector)
        med = x.groupby(sec).r.median()
        cnt = x.groupby(sec).r.size()
        vals = [float(med[k]) if cnt.get(k, 0) >= 20 else None for k in range(16)]   # at least 20 hours, so a stray reading doesn't make a wedge
        tips = [f'Waves from the {mp.D16[k]}: {med[k] * 100:.0f}% of the offshore height reach the jetty ({cnt[k]} hours)' if vals[k] is not None else '' for k in range(16)]
        share = (cnt / cnt.sum()).reindex(range(16)).fillna(0)
        top = sorted(range(16), key=lambda k: -share[k])[:2]
        # is it the direction, or that some directions bring longer waves? compare directions within the same wave period
        z = H[['hs', 'dm', 'tp', 'west']].dropna(); z = z[z.hs > .25]; z = z.assign(r=z.west / z.hs, s=z.dm.apply(mp.sector), p=pd.cut(z.tp, [0, 6, 9, 30], labels=['short', 'middle', 'long']))
        gg = z.groupby(['p', 's'], observed=True).r.agg(['median', 'size']); gg = gg[gg['size'] >= 20]['median']
        gap_dir = float(gg.groupby(level=0).agg(lambda v: v.max() - v.min()).max()) if len(gg) else np.nan; pm = z.groupby('p', observed=True).r.median()
        dirsay = ('<b>Direction matters less than it looks.</b> Some directions bring longer waves, and longer waves get through better. '
                  + (f'Among waves of about the same period, the share reaching the west gauge differs by only about {gap_dir * 100:.0f} points between directions.' if gap_dir == gap_dir else '')
                  if gap_dir == gap_dir and gap_dir < .5 * (pm.max() - pm.min()) else 'The share getting through changes with direction, even among waves of about the same period.')
        side = (f'<div class="rose-side"><p>Saco Bay opens to the east, so offshore waves came from the <b>{mp.D16[top[0]]}</b> {share[top[0]] * 100:.0f}% of the time '
                f'and the <b>{mp.D16[top[1]]}</b> {share[top[1]] * 100:.0f}%. The beach beside the jetty faces {SHORE_NORMAL}° (just north of east).</p>'
                f'<p>{dirsay}</p>'
                f'<div class="wxkey" style="margin:14px 0 0"><span>less reaches the jetty</span><span class="gr" style="background:linear-gradient(90deg,{",".join(mp.ROSE)})"></span><span>more</span></div>'
                f'<p class="t-sub" style="margin-top:8px">Wave direction (where the waves come from) at the Camp Ellis buoy, hours with waves over 0.25 m (10 in) offshore and at least 20 hours from a direction. '
                f'The gray band round the edge shows how often waves came from each direction. The map underneath shows the coast and jetties about 0.8 miles (1.3 km) around the gauges (dots: west and east gauge; OpenStreetMap). Beach angle from the Maine Geological Survey. The new jetty spur is not on the map yet, and the gauge spots are approximate (within about 100 m).</p>'
                f'<p class="t-sub" style="margin-top:6px">The direction is measured at the buoy, about 0.9 miles (1.5 km) offshore. On the way in, waves bend as the water gets shallower and around the end of the jetty, and the jetty blocks some of them, so the share reaching the gauges includes all of that.</p></div>')
        pb = theme.panel('Which waves reach the jetty?', 'How much of the offshore wave height arrives at the gauges, by the direction the waves come from.',
                         f'<div class="rose-wrap">{mp.rose(vals, tips, "jetty", "Share of offshore wave height reaching the jetty by direction", shore=SHORE_NORMAL, freq=list(share), geo=dict(JETTY_MAP, colors=[WEST, EAST]))}{side}</div>', wide=True)
    pp = ''
    if 'tp' in H and H['tp'].notna().any():
        rows, top = '', 0
        z = H[H.hs > .25]; cells = []
        for lab, lo, hi in (('under 6 s', 0, 6), ('6 to 9 s', 6, 9), ('over 9 s', 9, 99)):
            q = z[(z.tp >= lo) & (z.tp < hi)]; cells.append((lab, (q.west / q.hs).dropna(), (q.east / q.hs).dropna()))
        for lab, a_, b_ in cells:
            for nm, q, c in (('west', a_, WEST), ('east', b_, EAST)):
                if len(q) >= 20:
                    rows += (f'<div class="mrow mc"><span class="mm" style="white-space:nowrap">{lab if nm == "west" else ""}</span><span class="mbar"><i class="tot" style="left:0;width:{q.median() * 100:.1f}%;background:{c};opacity:.85"></i></span>'
                             f'<span class="mt"><b>{q.median() * 100:.0f}%</b></span></div>')
        up = cells[2][1].median() > cells[0][1].median() + .05
        pp = theme.panel('Long waves get through best' if up else 'Does the wave period matter?', 'How much of the offshore wave height arrives at each gauge, by the time between wave crests. '
                         + (f'The west gauge keeps {cells[0][1].median() * 100:.0f}% of short chop (under 6 seconds) and {cells[2][1].median() * 100:.0f}% of long swell (over 9 seconds). Swell grows taller again as it reaches shallow water, while short waves break or are blocked sooner. '
                            'Gauges on the sea floor also feel short waves less, so the chop may be a little underestimated.' if up else ''),
                         f'<div class="legend-row"><span><i style="background:{WEST}"></i>West gauge</span><span><i style="background:{EAST}"></i>East gauge</span></div>' + rows)
    # tide: higher water lets bigger waves in
    x = pd.concat([pd.DataFrame({'wl': g['water_level_mllw_m'].resample('1h').mean(), 'g': g[hs].resample('1h').mean()}) for g in (W, E)]).dropna()
    x = x.join(B['hs'] if 'hs' in B else pd.Series(dtype=float, name='hs'), how='inner').dropna()
    x = x[x.hs > .25]
    pc = ''
    if len(x) > 50:
        bins = [-1, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0]
        x['b'] = pd.cut(x.wl, bins)
        m = (x.g / x.hs).groupby(x.b, observed=True).median()
        n = x.groupby(x.b, observed=True).size()
        rows = ''
        mx = float(m.max()) or 1
        for iv, v in m.items():
            if n[iv] < 8:
                continue
            lab = f'{max(iv.left, 0) * FT:.0f}–{iv.right * FT:.0f} ft'
            rows += (f'<div class="mrow mc"><span class="mm">{lab}</span><span class="mbar"><i class="tot" style="left:0;width:{v / mx * 100:.1f}%;background:{WEST};opacity:.85"></i></span>'
                     f'<span class="mt"><b>{v * 100:.0f}%</b></span></div>')
        spread = (m[n >= 8].max() - m[n >= 8].min()) * 100
        if spread < 10:
            ttl, lede = 'Does the tide matter?', (f'Hardly. About the same share of the offshore waves reached the gauges at low tide and at high tide '
                                                 f'(within {spread:.0f} points), by the water level at the time in feet above mean lower low water.')
        else:
            hiw = m[n >= 8].idxmax()
            ttl, lede = 'Does the tide matter?', (f'Yes: the share of the offshore waves reaching the gauges changes by {spread:.0f} points with the tide, '
                                                 f'and is highest when the water is {max(hiw.left, 0) * FT:.0f}–{hiw.right * FT:.0f} ft above mean lower low water.')
        pc = theme.panel(ttl, lede, rows)
    # ---------- big events ----------
    sys.path.insert(0, os.path.join(HERE, '..', 'sonde'))
    import why as wy

    def back(day, kind='waves'):
        x = d[(d['t'] >= day) & (d['t'] < day + pd.Timedelta('1D'))]
        if kind == 'level':                                    # high water: the tide, the moon, and the storm surge, not the waves
            t = x.loc[x['water_level_mllw_m'].idxmax(), 't']
            lines = [f'Around {t:%-I:%M %p}, at high tide.'] + wy.high_water_lines(t)
            sys.path.insert(0, os.path.join(HERE, '..', 'station'))
            n_, k_, w_ = mp.moon(day)
            if k_ <= 3:
                lines.append(f'The moon was {n_}' + (' that day' if k_ == 0 else f' {k_} day{"s" if k_ > 1 else ""} {"earlier" if w_ == "after" else "later"}') + ': sun and moon pull together then, which makes the biggest tides.')
            return lines
        lines = []
        b = B.loc[day:day + pd.Timedelta('23h59min')] if len(B) else B
        if len(b) and b['hs'].notna().any():
            tb = b['hs'].idxmax()
            dr = f' from the {mp.D16W[mp.sector(b["dm"][tb])]}' if 'dm' in b and np.isfinite(b['dm'][tb]) else ''
            lines.append(f'Waves offshore at the Camp Ellis buoy reached {b["hs"].max() * FT:.1f} ft{dr}.')
        w = Wd.loc[day:day + pd.Timedelta('23h59min')] if len(Wd) else Wd
        if len(w) and w['wind_ms'].notna().any():
            gd = f' with gusts to {w["gust_ms"].max() * 2.23694:.0f} mph' if 'gust_ms' in w and w['gust_ms'].notna().any() else ''
            lines.append(f'Wind on Ram Island averaged {w["wind_ms"].mean() * 2.23694:.0f} mph{gd}.')
        if len(x):
            k = x['max_wave_height_m'].idxmax() if kind == 'single' else x[hs].idxmax()
            lvl, rng = x['water_level_mllw_m'][k], d['water_level_mllw_m']
            lines.append(f'The water at the jetty stood {lvl * FT:.1f} ft above mean lower low water at the time'
                         + (': deep water lets bigger waves reach the gauge before they break.' if lvl > rng.median() else '.'))
        return lines
    def top3(s, f):
        s = s.dropna()
        return [(f'{t:%b %-d, %Y}', f(v)) for t, v in s.nlargest(3).items()]
    dW, dE = W[hs].resample('1D').max(), E[hs].resample('1D').max()
    dH = d.groupby(d['t'].dt.normalize())['max_wave_height_m'].max()
    dL = d.groupby(d['t'].dt.normalize())['water_level_mllw_m'].max()
    groups = [('Biggest waves, west gauge', top3(dW, ft)), ('Biggest waves, east gauge', top3(dE, ft)),
              ('Highest single wave', top3(dH, ft)), ('Highest water at the jetty', top3(dL, ft))]
    backs = {}
    for (label, _), s in zip(groups, (dW, dE, dH, dL)):
        s = s.dropna()
        if len(s):
            backs[label] = ('What was going on', back(s.idxmax(), 'level' if 'water' in label else 'single' if 'single' in label else 'waves'), 'From the gauges, the Camp Ellis wave buoy, the Ram Island weather station, and the NOAA Portland tide gauge.')
    be = theme.record_cards('Days that stood out', 'The most extreme day for each, with the next two underneath. Tap a card to see why.', groups, backs)
    # ---------- full record ----------
    D = pd.DataFrame({'west': dW, 'east': dE, 'hmax': dH})
    D['share'] = pd.concat([rW, rE]).groupby(level=0).mean().resample('1D').median()
    D['n'] = d.groupby(d['t'].dt.normalize()).size()
    D.index = pd.DatetimeIndex(D.index).normalize()
    hi = float(np.nanmax([D.west.max(), D.east.max()]))
    tipft = lambda dt, v: f'{dt}: {{len:{v:.3f}:1}}'
    days = mp.day_by_day(D, [
        ('West gauge', 'Biggest significant wave height each day at the west gauge.', 'west', HS_RAMP, 0, hi, tipft, '0', f'{hi * FT:.1f} ft'),
        ('East gauge', 'Biggest significant wave height each day at the east gauge.', 'east', HS_RAMP, 0, hi, tipft, '0', f'{hi * FT:.1f} ft'),
        ('Highest single wave', 'The highest single wave each day, at either gauge.', 'hmax', WAVE_RAMP, 0, float(D.hmax.max()), tipft, '0', f'{D.hmax.max() * FT:.1f} ft'),
        ('Share of offshore', 'Typical wave height at the gauges as a share of the buoy offshore.', 'share', ['#F6F5F0', '#E7A3C3', '#8E2F5D'], 0, 1,
         lambda dt, v: f'{dt}: {v * 100:.0f}%', '0%', '100%')], group='gdays')
    fmt = lambda v: mp.uvs(float(v), 'len', 1, 1)
    meas = [dict(name='West gauge', rows=mp.month_rows(W[hs], fmt), ramp=HS_RAMP, fmt=fmt, note='Significant wave height, every 30 minutes.'),
            dict(name='East gauge', rows=mp.month_rows(E[hs], fmt), ramp=HS_RAMP, fmt=fmt, note='Significant wave height, every 30 minutes.'),
            dict(name='Water level', rows=mp.month_rows(d.set_index('t')['water_level_mllw_m'], fmt), ramp=['#E6F4F5', '#8ECFD2', '#163E70'], fmt=fmt,
                 note='Feet above mean lower low water (MLLW).')]
    fr = (theme.panel('Day by day', '', days, wide=True) + theme.panel('Month by month', '', theme.month_picker('gmo', meas), wide=True))
    tabs = [('overview', 'overview', f'<div class="panels"><div class="stack">{typ}{rc2}</div>{whr}</div>'),
            ('recent', 'recent', f'<div class="panels">{rc1}</div>'),
            ('patterns', 'patterns', f'<div class="panels">{pa}{pb}{pp}{pc}</div>'),
            ('big-events', 'big events', f'<div class="panels">{be}</div>'),
            ('full-record', 'full record', f'<div class="panels">{fr}</div>')]
    T = pd.DataFrame({'west_hs': W[hs].resample('30min').mean(), 'east_hs': E[hs].resample('30min').mean(), 'water_level_mllw_m': wl.resample('30min').mean()}).dropna(how='all')
    os.makedirs(os.path.join(out_dir, 'data'), exist_ok=True)
    links = mp.write_tables(out_dir, 'Camp_Ellis_Jetty_Gauges', ['Camp Ellis: jetty wave gauges, spring 2026', f'Data from {t0:%b %d, %Y} to {t1:%b %d, %Y} (US Eastern time)', 'Page: ' + cfg['site_url'], '',
                            'west_hs, east_hs: significant wave height at each gauge, meters', 'water_level_mllw_m: water level above mean lower low water, meters'], T)
    dl = theme.dl_menu(links + f'<a href="data/{cfg["data_file"]}" download>Every burst, both gauges CSV ↓</a>')
    data = mp.data_band(f'Every 5-minute burst, {cfg.get("deployed", "")}', tabs, dl,
                        help_html='<p class="t-sub tabhelp" style="color:inherit;opacity:.8;margin:-8px 0 16px"><b>recent</b>: the whole deployment, March to May 2026 · <b>patterns</b>: what usually happens · '
                                  '<b>big events</b>: the days that stood out · <b>full record</b>: every day and every month</p>')
    # ---------- about ----------
    how = ('<p><b>A pressure sensor on the sea floor.</b> Each gauge is a pressure sensor strapped to a concrete block on the sea floor, in about 7 feet (2 m) of water at the lowest tides. '
           'As each wave passes over it, the weight of water above the sensor rises and falls a little.</p>'
           '<p><b>Five minutes every half hour.</b> Every 30 minutes the gauge records the pressure 10 times a second for 5 minutes. From each of those 5-minute bursts we work out '
           'the wave height and period, and from the average pressure how deep the water was.</p>'
           '<p><b>Why it matters.</b> UNE and the City of Saco put the gauges on either side of the spot where a new spur is being built off the north jetty, to measure the waves there before '
           'construction began in June 2026. Our Camp Ellis wave buoy, off Ram Island about 0.9 miles (1.5 km) offshore, shows the waves coming into the bay at the same time.</p>')
    gloss = theme.glossary(['wave_height', 'wave_period', 'tide'])
    dat = ('<ul><li>Two pressure wave gauges, set out from March 29 to May 7, 2026 with the City of Saco. The 10-times-a-second pressure records are kept at UNE.</li>'
           '<li>Only bursts with the gauge in the water are included. Times are corrected for the gauges’ clocks.</li>'
           '<li>Offshore waves: the Camp Ellis wave buoy. Wind: the Ram Island weather station.</li>'
           '<li>Photo: getting a gauge ready to go over the side, March 2026.</li></ul>' + theme.CREDITS)
    about = theme.about('gauge', how, gloss, dat, title='About these gauges', slug=SLUG)
    page = mp.page(SLUG, 'gauge', 'Jetty wave gauges · Current Analysis: Saco Bay',
                   'Waves at the Camp Ellis jetty, spring 2026: two sea-floor wave gauges either side of the spot for the new spur, compared with the wave buoy offshore.',
                   hero, data, about, mapdata=mapjs.mapdata(dict(lat=cfg['mooring_lat'], lon=cfg['mooring_lon'], kind='gauge', label='Jetty wave gauges', sub=cfg['station_desc']), cfg['sister_sites'], zoom=11,
                                                                     pieces=[dict(label=f'{i + 1}. {g["name"]}', lat=g['lat'], lon=g['lon'], photo='') for i, g in enumerate(gs)]),
                   plotly_src=mp.plotly_cdn())
    os.makedirs(os.path.join(out_dir, 'data'), exist_ok=True)
    open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8').write(page)
    shutil.copy(os.path.join(data_dir, cfg['data_file']), os.path.join(out_dir, 'data', cfg['data_file']))
    json.dump(dict(finished=True, first=str(t0), last=str(t1), hs_max_m=float(d[hs].max())), open(os.path.join(out_dir, 'data', 'latest.json'), 'w'))
    print(f'✅ Jetty wave gauges built — {len(d):,} bursts, {t0:%b %d} → {t1:%b %d %Y}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=os.path.join(HERE, '..', 'buoys', SLUG, 'data'))
    ap.add_argument('--out', default=os.path.join(HERE, '..', 'site', SLUG))
    a = ap.parse_args()
    build(a.data, a.out)
