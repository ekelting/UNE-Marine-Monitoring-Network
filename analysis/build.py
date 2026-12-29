"""
build.py — builds the Analysis page (site/analysis/index.html) from the station pages already built in
site/ plus the outside records in analysis/ext/.    Usage:  python analysis/build.py --site site
"""
import argparse
import html
import json
import math
import os
import runpy
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'shared'))
import theme  # noqa: E402
import cards as CARDS  # noqa: E402
import compute  # noqa: E402

HOME = 'https://ekelting.github.io/UNE-Marine-Monitoring-Network/'


def clean(o):
    if isinstance(o, float):
        return None if not math.isfinite(o) else round(o, 6)
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if hasattr(o, 'item'):
        return clean(o.item())
    return o


def card_html(c, n):
    chips = ''.join(f'<span class="chip">{x}</span>' for x in c['c'])
    found = ('<div class="find"><b class="k">What we found</b><ul>' + ''.join(f'<li>{f}</li>' for f in c['found']) + '</ul></div>') if c['found'] else ''
    if c.get('odelist'):
        found += '<div class="find"><b class="k">Fitted numbers for a model</b><ul id="odelist"></ul></div>'
    read = f'<div class="read"><b class="k">👀 How to read the chart</b>{c["read"]}</div>' if c['read'] else ''
    vk, vl = c['v']
    txt = f'''<div class="txt"><div class="hd"><span class="num">{n}</span><div><h3>{c["t"]}</h3><div class="where">{c["w"]}</div></div></div>
  <div class="chips">{chips}</div><div class="plain"><b class="k">In plain words</b>{c["plain"]}</div>{read}{found}</div>'''
    sound = f'<details class="sound" style="grid-column:1/-1"><summary><span class="verdict {vk}">{vl}</span><span>Is this sound?</span></summary><div class="body">{c["math"]}</div></details>'
    viz = ''
    if c.get('timeline'):
        viz += '<ol class="timeline">' + ''.join(f'<li><span class="tl-when">{e["when"]}</span><span class="tl-what">{e["what"]}</span></li>' for e in c['timeline']) + '</ol>'
    if c.get('tiles'):
        viz += '<div class="tiles">' + ''.join(f'<div class="tile"><div class="l">{a}</div><div class="v">{b}</div><div class="s">{s}</div></div>' for a, b, s in c['tiles']) + '</div>'
    if c.get('tabs'):
        viz += ('<div class="tabs" role="group" aria-label="Measurement"><button type="button" data-v="sal_psu" aria-pressed="true">Salinity</button>'
                '<button type="button" data-v="temp_c" aria-pressed="false">Temperature</button><button type="button" data-v="do_mgl" aria-pressed="false">Oxygen</button></div>')
    for cid, cls in c['charts']:
        viz += f'<div id="{cid}" class="plot {cls}"></div>'
    if c.get('table'):
        viz += f'<div class="tblwrap"><table class="stats" id="{c["table"]}"></table></div>'
    if c.get('calc'):
        k = c['calc']
        viz += f'''<div class="calc" id="calc">
    <label for="c-w">Channel width (m) <span class="tag">guess</span></label><input id="c-w" type="number" value="150" step="10" min="1">
    <label for="c-h">Mean depth (m) <span class="tag">guess</span></label><input id="c-h" type="number" value="3" step="0.5" min="0.1">
    <label for="c-u">Peak tidal current (m/s) <span class="tag">guess</span></label><input id="c-u" type="number" value="0.5" step="0.05" min="0.01">
    <label for="c-q">River flow at the mouth (m³/s) <span class="tag m">USGS × 1.3</span></label><input id="c-q" type="number" value="{k["q"]:.1f}" step="1" min="0.1">
    <label for="c-s">Average salinity at Jordan Point (PSU) <span class="tag m">measured</span></label><input id="c-s" type="number" value="{k["s"]:.1f}" step="0.5">
    <label for="c-ds">Salinity swing per tide (PSU) <span class="tag m">measured</span></label><input id="c-ds" type="number" value="{k["ds"]:.1f}" step="0.5">
    <label for="c-so">Ocean salinity (PSU) <span class="tag m">Wood Island</span></label><input id="c-so" type="number" value="{k["so"]:.1f}" step="0.5">
  </div><div class="tblwrap"><table class="stats" id="calcout"></table></div>'''
    if c['cap']:
        viz += f'<p class="cap">{c["cap"]}</p>'
    if c.get('src'):
        viz += f'<p class="src">Data: {c["src"]}</p>'
    return f'<article class="opt" id="a{n}">{txt}<div class="viz">{viz}</div>{sound}</article>'


GLOSSARY = [('PSU', 'Practical salinity units: about grams of salt per kilogram of water. The ocean here is about 32; river water is 0.'),
            ('MLLW', 'Mean lower low water: the average lowest tide of each day. Water levels are measured up from it.'),
            ('Correlation (r)', 'How closely two things rise and fall together: 1 = in perfect step, 0 = unrelated, −1 = opposite.'),
            ('p-value', 'How surprising a difference would be if there were no real difference. Small (under 0.05) suggests a real difference, but only if the test\'s assumptions hold.'),
            ('Autocorrelation', 'When each reading is similar to the one before it. It makes data look like more evidence than they are.'),
            ('Return period', '"1-in-10-year" means a 10% chance in any given year, not once every 10 years like clockwork.'),
            ('Tidal constituent', 'One of the regular "beats" (M2 = main lunar, twice a day; K1 = daily) that add up to the tide.'),
            ('Littoral drift', 'Sand carried along the shore by waves that arrive at an angle.'),
            ('Shields number', 'The push of moving water on a sand grain compared with the grain\'s weight. Above a critical value, sand moves.'),
            ('Storm surge', 'Extra water height caused by wind and low pressure, on top of the predicted tide.'),
            ('Significant wave height', 'The average height of the biggest third of waves, close to what an observer would call "the wave height".'),
            ('Stratification', 'Layering: lighter (warmer or fresher) water floating on heavier water below.'),
            ('Chlorophyll', 'The green pigment in algae. More chlorophyll means more microscopic algae (phytoplankton) in the water.')]


def page(R, plotly_src):
    cards = CARDS.build(R)
    body, secs, n = [], [], 0
    for gk, gname, gnote in CARDS.GROUPS:
        grp = [c for c in cards if c['g'] == gk]
        if not grp:
            continue
        body.append(f'<h2 class="group" id="g-{gk}">{gname}</h2>' + (f'<p class="lede">{gnote}</p>' if gnote else ''))
        rows = []
        for c in grp:
            n += 1
            body.append(card_html(c, n))
            vk, vl = c['v']
            emo = ''.join(x.split(' ', 1)[0] for x in c['c'])        # audience emojis, e.g. 🦞🐟
            rows.append(f'<li><span class="n">{n}</span><span><a href="#a{n}">{c["t"]}</a> <span class="aud" aria-label="for {html.escape(", ".join(x.split(" ", 1)[1] for x in c["c"]))}">{emo}</span></span><span class="verdict {vk}">{vl}</span></li>')
        secs.append(f'<div class="sec"><h3><a href="#g-{gk}">{gname}</a></h3><ol>{"".join(rows)}</ol></div>')
    css = open(os.path.join(HERE, 'style.css')).read()
    js = open(os.path.join(HERE, 'page.js')).read().replace('%%DATA%%', json.dumps(clean(R), separators=(',', ':'), allow_nan=False))
    skipped = R.get('_errors') or {}
    note = (f'<p class="src">Not shown this update (data unavailable): {html.escape(", ".join(skipped))}.</p>' if skipped else '')
    gloss = ''.join(f'<div><b>{a}</b>{b}</div>' for a, b in GLOSSARY)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Analyses · Current Analysis: Saco Bay</title>
<meta name="description" content="Plain-language analyses of UNE's ocean, estuary, weather and soil stations in Saco Bay, compared with long NOAA and USGS records.">
{theme.FONTS}{theme.FAVICON}{theme.FORCE_LIGHT}
<script src="{plotly_src}"></script>
<style>{css}
.overview{{display:grid;grid-template-columns:1fr;gap:14px}}
.ov-top{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px 28px}}
.overview .keylist{{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:max-content minmax(0,1fr);gap:6px 10px;align-items:baseline}}
.keylist li{{display:contents}}
.keylist li .verdict{{justify-self:end}}
.overview .audkey{{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px 14px}}
.audkey li{{margin:0;white-space:nowrap}}
.audkey .aud{{display:inline-block;width:1.6em}}
.overview .caveat{{background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:10px 14px;font-size:14px;color:var(--ink2);margin:0;max-width:none}}
.secs{{columns:2;column-gap:14px}}
.sec{{break-inside:avoid;border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin:0 0 12px;display:block}}
.sec h3{{margin:0 0 6px;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--ink2)}}
.sec h3 a{{color:inherit;text-decoration:none}}
.sec ol{{list-style:none;margin:0;padding:0;display:grid;gap:5px}}
.sec li{{display:grid;grid-template-columns:1.8em minmax(0,1fr) auto;gap:6px;align-items:baseline;font-size:13.5px;line-height:1.35;margin:0}}
.sec li .n{{font-family:var(--mono);color:var(--muted);font-size:12px}}
.sec li a{{color:var(--ink);text-decoration:none}}
.sec li a:hover{{text-decoration:underline}}
.sec .aud{{font-size:12px;letter-spacing:1px;white-space:nowrap;display:inline}}
@media (max-width:760px){{.ov-top{{grid-template-columns:1fr}}.secs{{columns:1}}.overview .audkey{{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 12px}}.audkey li{{white-space:normal;display:flex;gap:4px;align-items:baseline}}.audkey .aud{{flex:none}}}}
.hdr-nav{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}}
.hdr-nav a{{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.35);color:#fff;border-radius:999px;padding:5px 13px;font-size:14px;text-decoration:none}}
{theme.CHROME_CSS}
/* Coastal modern overrides */
:root,:root[data-theme]{{--bg:#F6F5F0;--card:#FFFFFF;--ink:#231F20;--ink2:#4E5E66;--muted:#5B6B73;--line:#E1E6E8;--accent:#163E70;--chip:#EEF1EF;--chip2:#B8DDF4;--grid:#E4E8E9;
 --ce:#163E70;--bp:#675894;--wi:#2E9B80;--seq0:#E3F1FB;--seq1:#0096D6;--seq2:#163E70;color-scheme:light}}
body{{font-family:Figtree,system-ui,sans-serif;font-size:16px}}
.wrap{{max-width:1180px;padding-inline:clamp(16px,3vw,40px)}}
@media (min-width:1600px){{html .wrap{{max-width:1440px}}}}
@media (min-width:2100px){{html .wrap{{max-width:1720px}}}}
.opt{{border:0;border-radius:16px}}.opt h3{{font-size:21px;font-weight:800}}
h2.group{{font-size:14px;letter-spacing:.12em;color:#A07612;font-weight:700}}
.overview h2{{font-weight:800}}
:root,:root[data-theme]{{--ce:#163E70;--bp:#675894;--wi:#0097A0;--jp:#F26649;--fb:#9E3D96;--grb:#F79026;--ri:#5B6B73;--seq0:#E6F3F8;--seq1:#0096D6;--seq2:#163E70}}
footer.site{{margin-top:30px}}
/* Coastal modern: flat white panels, calmer type, palette graphics */
body{{font-size:15px}}
:root,:root[data-theme]{{--chip:#F6F5F0;--line:#E3E2DC;--pick:#DCEFE7;--pickb:#2E9B80;--warn:#A0560A;--warnbg:#FDE9D2}}
.overview{{background:#fff;border-radius:16px;padding:18px 20px}}
.opt{{padding:18px 20px 16px;margin-bottom:12px}}.opt h3{{font-size:19px}}
.find{{background:#F6F5F0}}
.verdict.ok{{background:#DCEFE7;color:#1F6E5B}}.verdict.care{{background:#FDE9D2;color:#A0560A}}
.aud .ic,.sec .aud .ic{{width:18px;height:18px}}.chip .ic{{width:16px;height:16px}}
.sec{{background:#fff;border:0}}
</style></head><body>
{theme.header('../', 'analyses')}
{theme.title_block('Data analyses', 'What the data say', 'Analyses of the network\'s stations, side by side with long public records from NOAA and USGS. Every card starts in plain words, with a tip on how to read the chart; the math and its assumptions are under "Is this sound?". Updated daily.', 'Data analyses')}
<main class="wrap">
<section class="overview">
 <div class="ov-top">
  <div><h2>How sure are we?</h2>
   <ul class="keylist"><li><span class="verdict ok">✓ Solid</span><span>the method fits the data and the result holds up.</span></li>
    <li><span class="verdict care">⚠ Use with care</span><span>fine to look at, but it rests on an assumption or a short record. The card says which.</span></li></ul></div>
  <div><h2>Who each analysis is for</h2>
   <ul class="audkey">{"".join(f'<li><span class="aud">{x.split(" ", 1)[0]}</span>{x.split(" ", 1)[1][0].upper() + x.split(" ", 1)[1][1:]}</li>' for x in (CARDS.ME, CARDS.MS, CARDS.OC, CARDS.GE, CARDS.MA))}<li><span class="aud">📊</span>All {n} analyses</li></ul></div>
 </div>
 <p class="caveat">Our own stations started between late 2025 and 2026, so most of their results cover months, not years. They will firm up as records grow.</p>
 {note}
 <div class="secs">{"".join(secs)}</div>
</section>
{"".join(body)}
<h2 class="group">Words used on this page</h2><div class="gloss">{gloss}</div>
<footer>Updated {R.get("_built", "")} (US Eastern). Sources: UNE stations (this website); NOAA CO-OPS tide gauge 8418150 (Portland); NOAA NDBC buoy 44007; NOAA GHCN-Daily, Portland Jetport; USGS 01066000 (Saco River at Cornish). Recent NOAA and USGS values are provisional. Not for navigation.</footer>
</main>
{theme.footer()}
<script>{js}</script>
</body></html>'''


# ============================================================== Connecting the Data (Dec 23 layout)
import re as _re
MOVED = [('The marsh', 'The marsh’s tidal fingerprint', 'Biddeford Pool salt marsh', 'biddeford-pool-marsh'),
         ('Tide clock', 'Tide clock', 'Jordan Point', 'jordan-point'),
         ('Layers in the sea', 'Layers in the sea', 'Camp Ellis wave buoy', 'camp-ellis'),
         ('How fast heat sinks into the forest soil', 'How fast heat sinks into the forest soil', '363 Acre Woods', 'une-363-woods'),
         ('Where does the wind come from?', 'Where does the wind come from?', 'Ram Island weather station', 'ram-island'),
         ('Chlorophyll: why it', 'Chlorophyll: why it dips at noon', 'Wood Island and Jordan Point', 'wood-island'),
         ('Where does the bottom water go?', 'Where does the bottom water go?', 'Camp Ellis wave buoy', 'camp-ellis')]
THEMES = [('sea', 'Sea level and flooding', ['Sea level is rising', 'Flooding is becoming routine', 'How high can the water get?', 'Same storm, higher sea', 'Storm surge this year']),
          ('warm', 'A warming coast', ['Was the sea warmer than normal?', 'Was the air warmer than normal?']),
          ('sand', 'Sand and waves', ['Camp Ellis through time', 'Littoral drift: which way', 'Littoral drift: when', 'When does the seabed move?']),
          ('river', 'Where the river meets the sea', ['The Saco River', 'Rain, river, and tide', 'Are the four water-quality buoys', 'A salinity model for Jordan Point',
                                                   'Bigger tides, bigger salinity swings', 'Estuary mixing calculator', 'Chlorophyll: how much algae']),
          ('land', 'Weather, woods, and marsh', ['Days that matter', 'Does the radar agree with the weather station?'])]
INST = {'wave': ('Wave buoy', '#FFC425'), 'wq': ('Water-quality buoy', '#F26649'), 'wx': ('Weather station', '#0096D6'), 'marsh': ('Marsh or pond', '#2E9B80'),
        'radar': ('Wave radar', '#675894'), 'out': ('NOAA / USGS record', '#9AA5AA'), 'hist': ('Maps and surveys', '#C9A66B')}
SURE = {'solid': ('Solid', '#2E9B80'), 'growing': ('Growing', '#F79026'), 'early': ('Early', '#9AA5AA')}
SURE_WHY = {'solid': 'Decades of records', 'growing': 'A year or two of our own data so far', 'early': 'A few months of data so far'}


def slug(t):
    return 'a-' + _re.sub(r'[^a-z0-9]+', '-', t.lower().replace('’', '').replace("'", '')).strip('-')


def questions(R):
    """Question cards: (theme, question, answer, number, one line, instruments, how sure, card title prefix or station URL, what it means for Saco Bay)."""
    U = theme.uv
    f, m, s, d, fl, rn, rd, a, su, am, sh = (R.get(k) or {} for k in ('flood', 'msl', 'sst', 'drift', 'flow', 'rain', 'radar', 'air', 'surge', 'amax', 'shields'))
    r = (R.get('events') or {}).get('records') or {}
    Q = []

    def q(*x):
        Q.append(x)

    def ft(v, d_=1):
        return U(v, 'len', d_, 2, f"{v * 3.28084:.{d_}f} ft")
    try:
        q('sea', 'Is the sea rising?', 'Yes.', ft(m['rise']), f"higher at Portland than in {m.get('first', 1912)}, and over the last 30 years it has risen about twice as fast as the long-term pace.", ['out'], 'solid', 'Sea level is rising',
          'Every high tide, storm, and flood in Saco Bay now starts from a higher sea. The low beaches and marshes, from Camp Ellis to Pine Point, feel it first.')
    except Exception: pass
    try:
        q('sea', 'Is flooding becoming routine?', 'Yes.', f"{f['last']:.0f} days a year", 'is how often Portland’s water now reaches 12 ft, where low wharves and streets start to flood. Before 1950 it was under once a year.', ['out'], 'solid', 'Flooding is becoming routine',
          'The same high tides push up the creeks behind the beaches: our marsh sensors at Biddeford Pool and Old Orchard Beach flood on those days, and so do the low roads beside them.')
    except Exception: pass
    try:
        q('sea', 'How high can the water get?', 'About ' + ft(am['rl']['100']) + '.', 'Once in 100 years:', f"the level a 1-in-100-year storm tide would reach at Portland, measured up from the average low tide. The record so far is {ft(am['top'][0][1])}, in {am['top'][0][0]}.", ['out'], 'solid', 'How high can the water get?',
          'Waves ride on top of that water at the beach. A storm tide this high would flood Camp Ellis, the low streets behind Old Orchard Beach, and the marsh roads.')
    except Exception: pass
    try:
        gap = (r['ft2024'] - r['ft1978']) * 0.3048; slr = m['slope'] * (r['y2024'] - r['y1978'])
        q('sea', 'Same storm, higher sea: why did 2024 beat 1978?', 'Mostly the higher sea.', f"{min(100, slr / gap * 100):.0f}%", 'of the extra height of the January 2024 record came from the sea being higher than in 1978, not from a bigger storm.', ['out'], 'solid', 'Same storm, higher sea',
          'The next big nor’easter will start from a higher sea than the Blizzard of ’78 did, so a storm of the same size will push water further into Saco Bay’s marshes and streets.')
    except Exception: pass
    try:
        q('sea', 'How big was the storm surge this year?', 'Up to ' + ft(su['max']) + '.', su['tmax'] + ':', 'the biggest push of water above the predicted tide. The year’s highest water came from a king tide, not a storm.', ['out', 'marsh'], 'growing', 'Storm surge this year',
          'A surge only floods when it lands on a high tide; the same storm at low tide passes quietly. Our marsh gauges show both.')
    except Exception: pass
    try:
        q('warm', 'Was the sea warmer than normal?', 'Yes.', U(s['meanan'], 'dtemp', 1, 1, f"{s['meanan'] * 1.8:.1f} °F"), 'above the 1991–2020 normal over the past year at NOAA’s buoy off Portland, and warmest of all this fall.', ['out', 'wave'], 'solid', 'Was the sea warmer than normal?',
          'Warmer water stresses lobsters, helps green crabs and other warm-water species, and feeds stronger storms. Our buoys track the same warmth inside the bay.')
    except Exception: pass
    try:
        q('warm', 'Was the air warmer than normal?', 'Yes.', U(a['warmv'], 'dtemp', 1, 1, f"{a['warmv'] * 1.8:.1f} °F"), f"above normal in {a['warm']}, the warmest month against normal. Ram Island’s readings track Portland’s closely.", ['wx', 'out'], 'growing', 'Was the air warmer than normal?',
          'A warm fall delays the first freeze in the marshes and woods and keeps the shallow water warm longer.')
    except Exception: pass
    try:
        q('sand', 'Which way does the sand go along Camp Ellis beach?', 'North.', f"About {d['k_here'] / 1000:.0f} thousand m³ a year", 'is how much sand the waves could carry north along the beach. The beach faces 78° (Maine Geological Survey), and most waves arrive from just south of straight on.', ['wave', 'hist'], 'growing', 'Littoral drift: which way',
          'Sand leaves Camp Ellis toward Ferry Beach, Old Orchard Beach, and Pine Point, and the jetty stops new river sand from replacing it. That is why Camp Ellis erodes while Pine Point grows.')
    except Exception: pass
    q('sand', 'When does the sand move along the beach?', 'In storms.', 'About half', 'of the year’s sand moved on stormy days, though storms were only about 7% of the hours. One September storm alone moved about a fifth.', ['wave'], 'growing', 'Littoral drift: when',
      'A few storms a year do most of the work of reshaping Saco Bay’s beaches, so one bad season can undo years of quiet.')
    q('sand', 'Why is Camp Ellis eroding?', 'The jetty.', '1867', 'is when the first Saco River jetty was built. It cut off the river sand that fed the beach, while the waves keep carrying sand north.', ['hist'], 'solid', 'Camp Ellis through time',
      'Camp Ellis has lost homes and roads to the sea since the jetty was built, while Pine Point, at the other end of the bay, has gained land.')
    q('sand', 'When does the seabed move?', 'Mostly in winter.', f"{sh.get('winter', 0):.0f}% of winter hours", f"the waves were strong enough to stir fine sand on the seabed at the Camp Ellis buoy, against {sh.get('summer', 0):.0f}% in summer.", ['wave'], 'solid', 'When does the seabed move?',
      'Winter storms move sand offshore into bars; calmer summer waves bring some back. That is why the beaches look lower and steeper in March than in August.')
    q('sand', 'Are the two wave buoys alike?', 'No.', 'Bigger waves', 'at Biddeford Pool, out past the point, than at Camp Ellis, which sits in the shelter of the bay.', ['wave'], 'growing', '../biddeford-pool/#p-data-patterns', '')
    try:
        v = fl['last60']
        ans = 'Yes.' if v < 80 else ('No, it’s high.' if v > 120 else 'About normal.')
        q('river', 'Is the Saco running low?', ans, f"{v:.0f}% of normal", 'flow over the last 60 days at the USGS gauge at Cornish, compared with every year since 1916.', ['out'], 'solid', 'The Saco River',
          'A low river means saltier water up the estuary and less sand and nutrients reaching the bay; a high river freshens Jordan Point and Wood Island within a day or two.')
    except Exception: pass
    try:
        q('river', 'What moves the estuary: rain, river, or tide?', 'The river, then the tide.', f"r = {rn['r_q']:.2f}", 'between river flow and salinity at Jordan Point: when the river is high, the water is fresh. The tide sets the swing within each day, and rain matters through the river a day or two later.', ['wq', 'wx', 'out'], 'growing', 'Rain, river, and tide',
          'To know how fresh the estuary will be tomorrow, watch the river gauge, not the rain gauge.')
    except Exception: pass
    q('river', 'Are the four water-quality buoys really different?', 'Yes, in salinity and temperature.', 'Not in oxygen.', 'Even after allowing for readings being linked from one day to the next, the buoys differ in salinity and temperature.', ['wq'], 'growing', 'Are the four water-quality buoys',
      'Jordan Point, Wood Island, Old Orchard Beach, and Goose Rocks really are different waters: the river’s reach varies across the bay.')
    q('river', 'Can we predict salinity at Jordan Point?', 'Partly.', 'About 80%', 'of the ups and downs come from river flow and tide range. The error bars are still wide; a spring freshet will sharpen them.', ['wq', 'out'], 'early', 'A salinity model for Jordan Point',
      'With a few more months, the river gauge and tide tables could give a salinity forecast for the estuary.')
    q('river', 'Do bigger tides mean bigger salinity swings?', 'Yes.', 'About 5 PSU', 'more swing in salinity for each extra metre of tide range at Jordan Point.', ['wq', 'out'], 'solid', 'Bigger tides, bigger salinity swings',
      'Around full and new moon, when tides are biggest, shellfish and plants in the estuary ride the biggest salt swings.')
    q('river', 'How well does the estuary mix?', 'Try it.', 'Calculator:', 'change the channel width, depth, and river flow to see how strongly the tide stirs river water into the sea.', ['wq', 'out'], 'early', 'Estuary mixing calculator',
      'How well the estuary mixes decides whether river water stays at the surface and spreads into the bay or blends in near the mouth.')
    q('river', 'Where does the algae come from?', 'The ocean.', 'The saltiest water', 'at Jordan Point carries the most chlorophyll, so this fall the algae came in with the tide rather than down the river.', ['wq'], 'early', 'Chlorophyll: how much algae',
      'Algae levels were low all fall at both buoys, a healthy sign for the estuary.')
    q('land', 'Are the woods warmer than the island?', 'By day, yes.', 'About 4 °F warmer', 'in the woods on summer afternoons, but colder before dawn: the sea keeps Ram Island steady.', ['wx'], 'growing', '../une-363-woods/#p-data-patterns', '')
    try:
        q('land', 'Does the radar agree with the weather station?', 'Yes, above light winds.', f"r = {rd['r']:.2f}", 'between radar sea roughness and Ram Island wind; below about 10 mph the sea barely shows on radar.', ['radar', 'wx'], 'growing', 'Does the radar agree with the weather station?',
          'Two very different instruments tell the same story, so each one helps check the other.')
    except Exception: pass
    q('land', 'Does the marsh follow the coast’s tide?', 'Yes.', 'At high tide', 'the Biddeford Pool marsh rises with the coast; at low tide it never drains fully.', ['marsh', 'out'], 'growing', '../biddeford-pool-marsh/#p-data-patterns', '')
    q('land', 'What did the past year look like?', 'In numbers.', 'Days that matter:', 'swim days, lobster-stress hours, growing degree-days, and more, from several stations.', ['wave', 'wq', 'wx', 'marsh'], 'growing', 'Days that matter',
      'A quick way to compare one year with the next: the days that matter to swimmers, fishers, and gardeners.')
    return Q


def card_v2(c, n, qt, ans, num, line, means, theme_name, sure_key='growing'):
    """One analysis: answer first, the story, the chart, tabs for found / how to read / method, and what it means for Saco Bay."""
    vk, vl = c['v']
    viz = ''
    if c.get('timeline'):
        viz += '<ol class="timeline">' + ''.join(f'<li><span class="tl-when">{e["when"]}</span><span class="tl-what">{e["what"]}</span></li>' for e in c['timeline']) + '</ol>'
    if c.get('tiles'):
        viz += '<div class="tiles">' + ''.join(f'<div class="tile"><div class="l">{a_}</div><div class="v">{b_}</div><div class="s">{s_}</div></div>' for a_, b_, s_ in c['tiles']) + '</div>'
    if c.get('tabs'):
        viz += ('<div class="tabs" role="group" aria-label="Measurement"><button type="button" data-v="sal_psu" aria-pressed="true">Salinity</button>'
                '<button type="button" data-v="temp_c" aria-pressed="false">Temperature</button><button type="button" data-v="do_mgl" aria-pressed="false">Oxygen</button></div>')
    for cid, cls in c['charts']:
        viz += f'<div id="{cid}" class="plot {cls}"></div>'
    if c.get('table'):
        viz += f'<div class="tblwrap"><table class="stats" id="{c["table"]}"></table></div>'
    if c.get('calc'):
        viz += _re.search(r'<div class="calc" id="calc">.*?</table></div>', card_html(c, n), _re.S).group(0)
    if c['cap']:
        viz += f'<p class="cap">{c["cap"]}</p>'
    found = ''.join(f'<li>{x}</li>' for x in c['found'])
    if c.get('odelist'):
        found += '</ul><b class="k">Fitted numbers for a model</b><ul id="odelist">'
    mean_html = f'<div class="means"><b>What it means for Saco Bay:</b> {means}</div>' if means else ''
    tabs = [('What we found', (f'<ul>{found}</ul>' if found else '') + mean_html), ('How to read it', c['read']),
            ('How we worked it out', f'<div class="verdict {vk}" style="margin-bottom:8px;display:inline-block">{vl}</div>{c["math"]}')]
    tabs = [(t, b) for t, b in tabs if b]
    pills = ''.join(f'<button type="button" data-p="{i}" class="{"on" if i == 0 else ""}">{t}</button>' for i, (t, _) in enumerate(tabs))
    panes = ''.join(f'<div class="tp{" on" if i == 0 else ""}" data-p="{i}">{b}</div>' for i, (_, b) in enumerate(tabs))
    sk = SURE.get(sure_key, SURE['growing'])
    src = c.get('src') or c['w']
    return (f'<article class="an2" id="{slug(c["t"])}" data-n="a{n}"><div class="eyebrow">{theme_name}</div><h3>{qt}</h3>'
            f'<div class="ans"><div class="aw">{ans}</div><p><b class="anum">{num}</b> {line}</p></div>'
            f'<div class="lead">{c["plain"]}</div><div class="viz">{viz}</div>'
            f'<div class="tabsr" role="tablist">{pills}</div><div class="tps">{panes}</div>'
            f'<div class="meta2"><span><span class="ml">Data</span>{src}</span><span><span class="ml">Evidence</span><span class="sure" style="--c:{sk[1]}" title="{SURE_WHY.get(sure_key, '')}">{sk[0]}</span></span></div></article>')


def page_connect(R, plotly_src, site):
    cards = [c for c in CARDS.build(R) if not any(c['t'].startswith(mv[0]) for mv in MOVED)]
    by = {}
    for c in cards:
        for tk, _, pre in THEMES:
            if any(c['t'].startswith(p) for p in pre):
                by.setdefault(tk, []).append((next(i for i, p in enumerate(pre) if c['t'].startswith(p)), c))
    chips = lambda ks: ''.join(f'<span class="ic2"><i style="background:{INST[k][1]}"></i>{INST[k][0]}</span>' for k in ks)  # noqa: E731
    sure = lambda k: f'<span class="sure" style="--c:{SURE[k][1]}" title="Evidence: {SURE_WHY[k].lower()}">{SURE[k][0]}</span>'  # noqa: E731
    Q = questions(R)
    body, n = [], 0
    for tk, tn, _ in THEMES:
        qc = ''
        for t, qq, ans, num, line, ks, sk, ref, means in Q:
            if t != tk:
                continue
            head = (f'<span class="qq">{qq}</span><span class="qn">{ans}</span><span class="qa"><b>{num}</b> {line}</span>'
                    f'<span class="qf">{chips(ks)}{sure(sk)}</span>')
            if ref.startswith('../'):
                qc += f'<a class="qc" href="{ref}">{head}<span class="qgo">On the station page →</span></a>'
                continue
            c = next((c for _, c in by.get(tk, []) if c['t'].startswith(ref)), None) or next((c for c in cards if c['t'].startswith(ref)), None)
            if not c:
                continue
            n += 1
            qc += (f'<div class="qc ex" tabindex="0" role="button" aria-expanded="false" data-a="{slug(c["t"])}">{head}<span class="qgo">Open the analysis ↓</span>'
                   f'<button type="button" class="qx" aria-label="Close">× Close</button><div class="more">{card_v2(c, n, qq, ans, num, line, means, tn, sk)}</div></div>')
        body.append(f'<section class="th" id="t-{tk}"><h2>{tn}</h2><div class="qg">{qc}</div></section>')
    # featured: the four home-page findings
    try:
        sys.path.insert(0, os.path.join(HERE, '..', 'web'))
        import home
        band = home.finds_band(site).replace('./analysis/#', '#')
        band = _re.sub(r'<div class="flinks">.*?</div>', '', band, flags=_re.S)
        band = band.replace('What the data show', 'Featured on the home page').replace('Questions about our coast answered with UNE instruments', 'The four findings from the front page, each linked to its analysis')
        fcss = '\n'.join(l for l in open(os.path.join(HERE, '..', 'web', 'home.py')).read().splitlines()
                         if l.startswith(('.finds', '.fgrid', '.fcard', '.flinks', '@media (max-width:1000px){{.fgrid', '@media (max-width:560px){{.fgrid', '@media (max-width:760px){{.finds'))).replace('{{', '{').replace('}}', '}')
    except Exception:  # noqa: BLE001
        traceback.print_exc(); band, fcss = '', ''
    legend = ''.join(f'<span class="ic2"><i style="background:{c}"></i>{nm}</span>' for nm, c in INST.values())
    tabs = ''.join(f'<a href="#t-{k}">{nm}</a>' for k, nm, _ in THEMES)
    moved = ''.join(f'<li><a href="../{sl}/#p-data-patterns">{a} → <b>{b}</b></a></li>' for _, a, b, sl in MOVED)
    css = open(os.path.join(HERE, 'style.css')).read()
    js = open(os.path.join(HERE, 'page.js')).read().replace('%%DATA%%', json.dumps(clean(R), separators=(',', ':'), allow_nan=False))
    gloss = ''.join(f'<div><b>{x}</b>{y}</div>' for x, y in GLOSSARY)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Connecting the Data · Current Analysis: Saco Bay</title>
<meta name="description" content="Questions about Saco Bay that take more than one instrument to answer: UNE's stations side by side, and alongside NOAA and USGS records.">
{theme.FONTS}{theme.FAVICON}{theme.FORCE_LIGHT}
<script src="{plotly_src}"></script>
<style>{css}
{theme.CHROME_CSS}
:root,:root[data-theme]{{--bg:#F6F5F0;--card:#FFFFFF;--ink:#231F20;--ink2:#4E5E66;--muted:#5B6B73;--line:#E3E2DC;--accent:#163E70;--chip:#F6F5F0;--chip2:#B8DDF4;--grid:#E4E8E9;
 --ce:#163E70;--bp:#675894;--wi:#0097A0;--jp:#F26649;--fb:#9E3D96;--grb:#F79026;--ri:#5B6B73;--seq0:#E6F3F8;--seq1:#0096D6;--seq2:#163E70;color-scheme:light}}
body{{font-family:Figtree,system-ui,sans-serif;font-size:15px;background:var(--bg)}}
{fcss}
.ctop{{max-width:1240px;margin:0 auto;padding:40px clamp(16px,3vw,40px) 0}}
.ctop .kick{{font-weight:700;font-size:12.5px;letter-spacing:.2em;color:#00717A;text-transform:uppercase}}
.ctop h1{{margin:6px 0 10px;font-weight:800;font-size:clamp(32px,3.2vw,48px);line-height:1;letter-spacing:-.02em}}
.ctop .lede{{font-size:17.5px;line-height:1.5;color:var(--ink2);max-width:760px;margin:0}}
.ctabs{{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0 8px}}.ctabs a{{border:1.5px solid var(--line);border-radius:999px;padding:7px 14px;font-weight:700;font-size:14px;color:var(--ink);text-decoration:none;background:#fff}}
.ctabs a:hover{{border-color:#00717A;color:#00717A}}
.cleg{{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center;font-size:13px;color:#525D63}}.cleg .units{{margin-left:auto}}
.ic2{{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;color:#525D63;white-space:nowrap}}.ic2 i{{width:10px;height:10px;border-radius:50%;display:inline-block}}
.finds{{margin-top:6px!important;padding-top:178px!important;padding-bottom:24px!important}}
html .finds .inner{{max-width:1240px!important;padding-inline:clamp(16px,3vw,40px);box-sizing:border-box}}
.finds .fcard .n{{font-size:clamp(40px,3.3vw,54px)!important}}.finds .fcard .n small{{white-space:nowrap;font-size:16px!important}}
.navy{{background:#0B2A4A;color:#fff;padding:10px 0 72px}}.navy .wrap{{max-width:1240px;margin:0 auto;padding-inline:clamp(16px,3vw,40px)}}
.th{{padding-top:40px}}.th h2{{font-size:24px;font-weight:800;letter-spacing:-.01em;margin:0 0 14px;padding-bottom:8px;border-bottom:2px solid rgba(255,255,255,.35);color:#fff}}
.qg{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}}
.qc{{display:flex;flex-direction:column;gap:6px;background:#fff;border-radius:14px;padding:16px 18px;text-decoration:none;color:var(--ink);transition:box-shadow .15s,transform .15s}}
.qc:hover{{box-shadow:0 8px 26px rgba(0,0,0,.35);transform:translateY(-1px);opacity:1}}.qq{{font-weight:800;font-size:16.5px;line-height:1.25}}
.qn{{font-weight:800;font-size:32px;line-height:1.05;color:#00717A;letter-spacing:-.02em}}.qa{{font-size:14px;line-height:1.45;color:#3D4549}}
.qf{{margin-top:auto;padding-top:8px;display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center}}.qgo{{font-size:12.5px;font-weight:700;color:#00717A}}
.sure{{margin-left:auto;font-size:11.5px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--c);border:1.5px solid var(--c);border-radius:999px;padding:2px 9px}}
.qg{{grid-auto-flow:dense}}.qc{{min-width:0}}.an2,.an2 .viz{{min-width:0;max-width:100%}}.an2 .plot{{max-width:100%;overflow:hidden}}.an2 .tblwrap,.an2 .tp{{overflow-x:auto}}.an2 .tabsr{{max-width:100%}}.qc{{position:relative}}.qc.ex{{cursor:pointer;outline-offset:3px}}.qc .more,.qc .qx{{display:none}}.qc .qa b{{color:var(--ink)}}
.qc.big{{grid-column:1/-1;cursor:default;padding:24px clamp(18px,3vw,34px)}}.qc.big:hover{{transform:none}}.qc.big>.qq,.qc.big>.qn,.qc.big>.qa,.qc.big>.qf,.qc.big>.qgo{{display:none}}
.qc.big .more{{display:block}}.qc.big .qx{{display:block;position:absolute;top:14px;right:16px;border:0;background:#EAE9E4;border-radius:999px;padding:7px 13px;font:inherit;font-weight:700;font-size:13px;cursor:pointer;z-index:2}}
.an2 .eyebrow{{font-weight:700;font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:#00717A}}.an2 h3{{font-size:clamp(24px,2.4vw,30px);margin:6px 90px 14px 0;letter-spacing:-.015em;line-height:1.15}}
.an2 .ans{{display:grid;grid-template-columns:auto 1fr;gap:20px;align-items:center;background:#EEF7F7;border-radius:12px;padding:16px 20px}}
.an2 .aw{{font-weight:800;font-size:clamp(28px,2.8vw,42px);line-height:1.05;color:#00717A;max-width:340px}}.an2 .ans p{{margin:0;font-size:16.5px;line-height:1.55}}.an2 .ans .anum{{color:#163E70}}
.an2 .lead{{font-size:16.5px;line-height:1.65;color:#3D4549;margin:16px 0 6px;max-width:900px}}
.an2 .viz{{margin:10px 0 4px}}.an2 .plot{{min-height:320px}}
.tabsr{{display:flex;flex-wrap:wrap;gap:4px;background:#EEEDE8;border-radius:999px;padding:4px;margin:16px 0 12px;width:fit-content;max-width:100%}}
.tabsr button{{border:0;background:none;font:inherit;font-weight:700;font-size:13.5px;padding:7px 14px;border-radius:999px;cursor:pointer;color:#4E5E66}}.tabsr button.on{{background:#fff;color:var(--ink);box-shadow:0 1px 3px rgba(0,0,0,.12)}}
@media (max-width:620px){{.tabsr{{background:none;padding:0;gap:6px;border-radius:0;width:auto}}.tabsr button{{background:#EEEDE8;padding:8px 13px;font-size:13px}}.tabsr button.on{{background:#00717A;color:#fff;box-shadow:none}}}}
.tp{{display:none;font-size:15px;line-height:1.6;max-width:900px}}.tp.on{{display:block}}.tp ul{{padding-left:18px;margin:0}}.tp li{{margin-bottom:6px}}
.means{{border-left:4px solid #0097A0;background:#EEF7F7;border-radius:0 12px 12px 0;padding:14px 18px;margin-top:16px;font-size:16px;line-height:1.55}}.means b{{color:#00717A}}
.meta2{{display:flex;flex-wrap:wrap;gap:10px 28px;align-items:center;border-top:1px solid var(--line);margin-top:16px;padding-top:12px;font-size:13.5px;color:#4E5E66}}.ml{{font-weight:800;font-size:11.5px;letter-spacing:.1em;text-transform:uppercase;color:#525D63;margin-right:6px}}
.meta2 .sure{{margin-left:0}}.qc.big .an2>.eyebrow,.qc.big .an2>h3,.qc.big .meta2{{cursor:pointer}}
@media (max-width:620px){{.an2 .ans{{grid-template-columns:1fr}}.an2 h3{{margin-right:0;margin-top:30px}}}}

.navy .opt{{background:#fff;color:var(--ink);scroll-margin-top:80px}}.navy .opt a{{color:var(--ink)}}
.mv{{margin-top:46px;background:rgba(255,255,255,.07);border-radius:14px;padding:18px 22px}}.mv h3{{margin:0 0 4px;font-size:18px}}.mv p{{color:#B8C9DA;margin:0;font-size:14px}}
.mv ul{{margin:8px 0 0;padding-left:18px;columns:2;font-size:14.5px;line-height:1.8}}.mv a{{color:#fff;text-decoration:none}}.mv a:hover b{{text-decoration:underline}}.mv b{{color:#8FD3F5}}
.navy h2.group{{color:#fff}}.navy .gloss{{background:#fff;color:var(--ink);border-radius:14px;padding:14px 18px}}.navy footer.note{{color:#B8C9DA;font-size:13px;margin-top:18px}}
@media (min-width:1600px){{html .ctop,html .navy .wrap,html .finds .inner{{max-width:1440px!important}}}}
@media (min-width:2100px){{html .ctop,html .navy .wrap,html .finds .inner{{max-width:1720px!important}}}}
@media (max-width:980px){{.qg{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
@media (max-width:620px){{.qg{{grid-template-columns:minmax(0,1fr)}}.mv ul{{columns:1}}.cleg .units{{margin-left:0}}}}
</style></head><body>
{theme.header('../', 'analyses')}
<main>
<div class="ctop"><div class="kick">Analyses</div><h1>Connecting the Data</h1>
<p class="lede">Questions that take more than one instrument to answer: our stations side by side, and alongside more than a century of NOAA and USGS records. Each card opens the full analysis.</p>
<nav class="ctabs" aria-label="Themes">{tabs}</nav>
<div class="cleg"><b style="color:var(--ink)">Instruments:</b>{legend}</div>
<div class="cleg" style="margin-top:6px"><b style="color:var(--ink)">Evidence:</b>{"".join(f'<span class="ic2"><span class="sure" style="--c:{c};margin:0">{t}</span>{SURE_WHY[k].lower()}</span>' for k, (t, c) in SURE.items())}<span class="units">{theme.units_ctl("u-si", "u-us")}</span></div></div>
{band}
<div class="navy"><div class="wrap">
{"".join(body)}
<h2 class="group" style="margin-top:40px">Words used on this page</h2><div class="gloss">{gloss}</div>
<footer class="note">Updated {R.get("_built", "")} (US Eastern). Sources: UNE stations (this website); NOAA CO-OPS tide gauge 8418150 (Portland); NOAA NDBC buoy 44007; NOAA GHCN-Daily, Portland Jetport; USGS 01066000 (Saco River at Cornish); Maine Geological Survey. Recent NOAA and USGS values are provisional. Not for navigation.</footer>
</div></div>
</main>
{theme.footer()}
<script>{js}</script>
<script>
(function(){{
  const rs=()=>setTimeout(()=>{{ window.dispatchEvent(new Event('resize')); if(window.Plotly) document.querySelectorAll('.qc.big .js-plotly-plot').forEach(g=>{{ try{{ Plotly.Plots.resize(g); }}catch(e){{}} }}); }},40);
  function close(c){{ c.classList.remove('big'); c.setAttribute('aria-expanded','false'); }}
  function open(c){{ document.querySelectorAll('.qc.big').forEach(x=>{{ if(x!==c) close(x); }});
    c.classList.add('big'); c.setAttribute('aria-expanded','true'); rs(); setTimeout(()=>c.scrollIntoView({{block:'start',behavior:'smooth'}}),60);
    if(c.dataset.a) history.replaceState(null,'','#'+c.dataset.a); }}
  document.addEventListener('click',e=>{{
    const hf=e.target.closest('.qc.big .an2>.eyebrow,.qc.big .an2>h3,.qc.big .meta2'); if(hf && !e.target.closest('a')){{ const c=hf.closest('.qc'); close(c); history.replaceState(null,'',location.pathname); c.scrollIntoView({{block:'nearest'}}); return; }}
    const x=e.target.closest('.qx'); if(x){{ const c=x.closest('.qc'); close(c); history.replaceState(null,'',location.pathname); c.scrollIntoView({{block:'nearest'}}); return; }}
    const tb=e.target.closest('.tabsr button'); if(tb){{ const a=tb.closest('.an2'); a.querySelectorAll('.tabsr button').forEach(b=>b.classList.toggle('on',b===tb));
      a.querySelectorAll('.tp').forEach(p=>p.classList.toggle('on',p.dataset.p===tb.dataset.p)); return; }}
    const c=e.target.closest('.qc.ex'); if(c && !c.classList.contains('big')) open(c);
  }});
  document.addEventListener('keydown',e=>{{ const c=e.target.closest&&e.target.closest('.qc.ex'); if(c && e.target===c && !c.classList.contains('big') && (e.key==='Enter'||e.key===' ')){{ e.preventDefault(); open(c); }} }});
  function fromHash(){{ const id=location.hash.slice(1); if(!id) return; const c=document.querySelector('.qc.ex[data-a="'+id+'"]')||document.querySelector('.qc.ex[data-a^="'+id+'"]'); if(c) open(c); }}
  addEventListener('hashchange',fromHash); fromHash();
}})();
</script>
</body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default=os.path.join(compute.ROOT, 'site'))
    a = ap.parse_args()
    print('📊 Building the Analysis page')
    R = compute.run(a.site)
    try:
        import plotly
        src = f'https://cdn.jsdelivr.net/npm/plotly.js-dist-min@{plotly.__version__ and __import__("plotly.offline").offline.get_plotlyjs_version()}/plotly.min.js'
    except Exception:  # noqa: BLE001
        src = 'https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.2/plotly.min.js'
    out = os.path.join(a.site, 'analysis')
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'index.html'), 'w').write(theme.emoji_to_icons(page_connect(R, src, a.site)))
    print(f'✅ Analysis page built ({len(R) - 3} analyses, {len(R.get("_errors") or {})} skipped)')
    # Saco Bay, explained: the public-friendly companion, built from the same results
    try:
        Rj = json.loads(json.dumps(clean(R), allow_nan=False))
        js = open(os.path.join(HERE, 'page.js')).read()
        html_out = runpy.run_path(os.path.join(HERE, 'explained.py'), init_globals={'R': Rj, 'JS': js, 'PLOTLY': src, 'HERE': HERE})['page']
        out2 = os.path.join(a.site, 'saco-bay')
        os.makedirs(out2, exist_ok=True)
        open(os.path.join(out2, 'index.html'), 'w').write(theme.emoji_to_icons(html_out))
        print('✅ Saco Bay, explained built')
    except Exception:  # noqa: BLE001  (never let it take down the Analysis page)
        traceback.print_exc()
        print('::warning::Saco Bay, explained failed to build; its previous version is not updated this hour')


if __name__ == '__main__':
    main()
