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
import minipage  # noqa: E402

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
    js = open(os.path.join(HERE, 'page.js')).read().replace('%%DATA%%', json.dumps(clean({k: v for k, v in R.items() if k != '_thru'}), separators=(',', ':'), allow_nan=False))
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
THEMES = [('sea', 'Sea level and flooding', ['Sea level is rising', 'Flooding is becoming routine', 'How high can the water get?', 'Same storm, higher sea', 'Storm surge this year', 'Why does the sea rise when', 'Does the tide gate protect']),
          ('warm', 'A warming coast', ['Was the sea warmer than normal?', 'Was the air warmer than normal?', 'How long does summer take', 'Does the bay run low on oxygen?']),
          ('sand', 'Sand and waves', ['Camp Ellis through time', 'Littoral drift: which way', 'Littoral drift: when', 'When does the seabed move?', 'What comes first in a storm?', 'Do big waves cloud', 'Can the ground tell us', 'Will the new jetty spur']),
          ('river', 'Where the river meets the sea', ['The Saco River', 'Rain, river, and tide', 'Are the four water-quality buoys', 'A salinity model for Jordan Point',
                                                   'Bigger tides, bigger salinity swings', 'Estuary mixing calculator', 'Chlorophyll: how much algae', 'Does the Saco River reach', 'River flood at the buoys']),
          ('land', 'Weather, woods, and marsh', ['Days that matter', 'Does the radar agree with the weather station?'])]
INST = {'wave': ('Wave buoy', '#FFC425'), 'wq': ('Water-quality buoy', '#F26649'), 'wx': ('Weather station', '#0096D6'), 'marsh': ('Marsh or pond', '#2E9B80'),
        'radar': ('Wave radar', '#675894'), 'seis': ('Seismometer', '#163E70'), 'out': ('NOAA / USGS record', '#9AA5AA'), 'hist': ('Maps and surveys', '#C9A66B'), 'gauge': ('Jetty wave gauges', '#B8417A')}
INST = dict(sorted(INST.items(), key=lambda kv: kv[1][0].lower()))
SURE = {'solid': ('Solid', '#2E9B80'), 'growing': ('Growing', '#F79026'), 'early': ('Early', '#9AA5AA')}
SURE_WHY = {'solid': 'Decades of records', 'growing': 'A year or two of our own data so far', 'early': 'A few months of data so far'}


def slug(t):
    return 'a-' + _re.sub(r'[^a-z0-9]+', '-', t.lower().replace('’', '').replace("'", '')).strip('-')


def questions(R):
    """Question cards, one small function each, so a card whose data is missing is left out and the rest still show.
    (theme, question, answer, number, one line, instruments, how sure, card title prefix or station URL, what it means for Saco Bay).
    Every answer is worked out from the data on each build: when the data change their mind, so does the card."""
    U = theme.uv
    Q = []

    def ft(v, d_=1):
        return U(v, 'len', 2 if d_ else 1, d_, f"{v * 3.28084:.{d_}f} ft")

    def dF(v, d_=1):
        return U(abs(v), 'dtemp', d_, d_, f"{abs(v) * 1.8:.{d_}f} °F")
    age = R['_age']                                     # days of record behind each of our own instruments
    sure = lambda *k: 'early' if min(age.get(x, 0) for x in k) < 300 else 'growing'  # noqa: E731
    warmer = lambda v: 'Yes.' if v > .25 else 'No, cooler.' if v < -.25 else 'About normal.'  # noqa: E731
    fresh = '' if R['_spring'] else ' It has not been through a spring, when melting snow fills the river.'

    def rising():
        m = R['msl']; x = m['slope30'] / m['slope']
        pace = 'twice as fast as' if 1.75 <= x <= 2.25 else f'{x:.1f} times as fast as' if x > 1.2 else 'at about' if x > .8 else 'slower than'
        return ('sea', 'Is the sea rising?', 'Yes.' if m['slope'] > m['ci'] else 'No clear change.', ft(m['rise']), f"higher at Portland than in {m['first']}. Over the last 30 years it has risen {pace} the long-term pace.", ['out'], 'solid', 'Sea level is rising',
                'Every high tide, storm, and flood in Saco Bay now starts from a higher sea. The low beaches and marshes, from Camp Ellis to Pine Point, feel it first.')

    def flooding():
        f = R['flood']
        return ('sea', 'Is flooding becoming routine?', 'Yes.' if f['last'] > 3 * f['first'] and f['last'] >= 4 else 'More often than before.' if f['last'] > 1.5 * f['first'] else 'No.', f"{f['last']:.0f} days a year", f"is how often Portland’s water reached 12 ft over the last ten years. That is where low wharves and streets start to flood. Before 1950 it averaged {f['first']:.1f}.", ['out'], 'solid', 'Flooding is becoming routine',
                'The same high tides push up the creeks behind the beaches: our gauges in the marshes at Biddeford Pool and Old Orchard Beach record every one of them.')

    def high():
        a = R['amax']
        return ('sea', 'How high can the water get?', 'About ' + ft(a['rl']['100']) + '.', 'Once in 100 years:', f"the level a 1-in-100-year storm tide would reach at Portland, measured up from the average low tide. The record so far is {ft(a['top'][0][1])}, in {a['top'][0][0]}.", ['out'], 'solid', 'How high can the water get?',
                'Waves ride on top of that water at the beach. The lowest places feel a storm tide first: Camp Ellis, the streets behind Old Orchard Beach, and the marsh roads.')

    def same():
        r, m = R['events']['records'], R['msl']; p = min(100, m['slope'] * (r['y2024'] - r['y1978']) / ((r['ft2024'] - r['ft1978']) * .3048) * 100)
        return ('sea', 'Same storm, higher sea: why did 2024 beat 1978?', 'Mostly the higher sea.' if p > 50 else 'Mostly the storm and tide.', f'{p:.0f}%', 'of the extra height of the January 2024 record came from the sea being higher than in 1978. The rest came from the storm and the tide.', ['out'], 'solid', 'Same storm, higher sea',
                'The next big nor’easter will start from a higher sea than the Blizzard of ’78 did, so a storm of the same size will push water further into Saco Bay’s marshes and streets.')

    def surge():
        s = R['surge']
        return ('sea', 'How big was the storm surge this past year?', 'Up to ' + ft(s['max']) + '.', s['tmax'] + ':', f"the biggest push of water above the usual tide. The year’s highest water, on {s['hw_t']}, came from a " + ('storm.' if s['hw_storm'] else 'king tide, not a storm.'), ['out', 'wave'], 'growing', 'Storm surge this year',
                'A surge only floods when it lands on a high tide; the same storm at low tide passes quietly.')

    def baro():
        b = R['baro']; v = (b['low'] - b['high']) * 100
        return ('sea', 'Why does the sea rise when the air pressure drops?', 'Less air is weighing it down.', U(v, 'depth', 0, 0, f"{v / 2.54:.0f} in"), 'is how much higher the water at Portland typically runs at our lowest air pressures than at our highest. Air has weight, so when a storm brings low pressure, the sea bulges up under it.', ['marsh', 'out'], sure('marsh'), 'Why does the sea rise when',
                'A deep storm lifts the whole bay before the wind pushes any water ashore. When that lands on a high tide, Camp Ellis and the marsh roads flood sooner.')

    def gate():
        g = R['gate']; b = g['big'] > .3
        return ('sea', 'Does the tide gate protect the marsh?', ('Yes, most on the biggest tides.' if g['big'] > 1.5 * g['ordinary'] else 'Yes.') if b else 'Only a little.', ft(g['big']), f"is how much the gate at Old Orchard Beach cut off the biggest tide so far, on {g['when']}. An ordinary high tide loses about {ft(g['ordinary'])}.", ['marsh'], sure('gate'), 'Does the tide gate protect the marsh?',
                'The gate takes the top off a storm tide before it reaches the streets along the marsh. It cannot hold back rain, which fills the marsh from the land side.')

    def sst():
        s = R['sst']
        return ('warm', 'Was the sea warmer than normal?', warmer(s['meanan']), dF(s['meanan']), f"{'above' if s['meanan'] >= 0 else 'below'} the 1991–2020 normal over the past year at NOAA’s buoy off Portland. {s['warm'][0][0]} was " + ('furthest above.' if s['warm'][0][1] > 0 else 'closest to normal.'), ['out', 'wave'], 'solid', 'Was the sea warmer than normal?',
                'Warmer water stresses lobsters, helps green crabs and other warm-water species, and feeds stronger storms. Our buoys track the same changes inside the bay.')

    def air():
        a = R['air']
        return ('warm', 'Was the air warmer than normal?', warmer(a['meanan']), dF(a['meanan']), f"{'above' if a['meanan'] >= 0 else 'below'} normal at Portland over the past year. {a['warm']} was furthest above, by {dF(a['warmv'])}. Ram Island tracks Portland closely.", ['wx', 'out'], sure('wx'), 'Was the air warmer than normal?',
                'A warm fall delays the first freeze in the marshes and woods and keeps the shallow water warm longer.')

    def lag():
        g = R['lag']; n = g['floor'] - g['sun']
        return ('warm', 'How long does summer take to reach the sea floor?', f"About {['one month', 'six weeks', 'two months', 'ten weeks', 'three months'][min(range(5), key=lambda i: abs((30, 42, 61, 71, 91)[i] - n))]}.", f'{n} days', 'after the sunlight peaks, the sea floor at Camp Ellis reaches the top of its year. The air gets there first, then shallow water and soil, then the bay’s surface.', ['wx', 'marsh', 'wave'], 'early' if min(r['days'] for r in g['rows']) < 300 else 'growing', 'How long does summer take',
                'The best swimming comes weeks after the longest day, and lobsters on the bottom feel their warmest water around the start of September.' if 225 < g['floor'] < 262 else 'The best swimming comes weeks after the longest day.')

    def oxygen():
        o = R['oxy']; n = o['days5']
        ans = 'Not in the past year.' if not n else ('Briefly' if n <= 14 else 'For weeks' if n <= 30 else 'For more than a month') + f", in {o['season']}."
        line = (f"with oxygen under 5 mg/L near the bottom at Camp Ellis in the past year, low enough to stress many fish. The lowest was {o['ce_min']:.0f}% of what the water can hold, on {o['ce_min_t']}."
                + (f" The Fathom buoy hit its own low, {o['fb_min']:.0f}%, {o['fb_gap']}." if o.get('fb_gap') else '')) if n else f"is the lowest the Camp Ellis mooring saw in the past year, on {o['ce_min_t']}. Many fish are stressed under 5 mg/L."
        return ('warm', 'Does the bay run low on oxygen?', ans, f'{n} day{"" if n == 1 else "s"}' if n else f"{o['ce_mgmin']:.1f} mg/L", line, ['wave', 'wq', 'marsh'][:2], sure('ce'), 'Does the bay run low on oxygen?',
                'Lobsters and bottom fish live where oxygen runs out first. Surface buoys alone would miss it.' if o['sonde_ok'] else 'Lobsters and bottom fish live where oxygen runs out first.')

    def which():
        d = R['drift']; n = d['net_dir'] == 'north'
        sp = d.get('spots'); sh = sorted(x['north'] if n else 100 - x['north'] for x in sp) if sp else [d['with_share']]
        num = f"{sh[0]:.0f} to {sh[-1]:.0f}% of the wave energy" if sh[-1] - sh[0] > 5 else f"{d['with_share']:.0f}% of the wave energy"
        return ('sand', 'Which way does the sand go along Camp Ellis beach?', d['net_dir'].capitalize() + '.', num, f"pushes sand {d['net_dir']} along the beach" + (f", depending on which of its {len(sp)} spots the buoy was in. " if sp and sh[-1] - sh[0] > 5 else '. ') + ('That matches the surveys, which show sand leaving Camp Ellis and building up Pine Point.' if n else 'Surveys over many decades show the opposite, so this record may not be typical.'), ['wave', 'hist'], sure('ce'), 'Littoral drift: which way',
                'Sand leaves Camp Ellis toward Ferry Beach, Old Orchard Beach, and Pine Point, and the jetty stops new river sand from replacing it. That is why Camp Ellis erodes while Pine Point grows.')

    def whensand():
        d = R['drift']; st = [x['storm'] for x in d.get('spots') or []] or [d['storm_share_k']]; lo, hi = min(st), max(st)
        return ('sand', 'When does the sand move along the beach?', 'Mostly in storms.' if lo > 50 else 'In storms and between them.', (f"{lo:.0f} to {hi:.0f}%" if hi - lo > 2 else f"{d['storm_share_k']:.0f}%"), f"of the sand moved during storms, which were only {d['storm_hours']:.0f}% of the hours. That holds wherever the buoy has sat, but the amounts do not, so read them as rough.", ['wave'], sure('ce'), 'Littoral drift: when',
                'A few storms a year do most of the work of reshaping Saco Bay’s beaches, so one bad season can undo years of quiet.')

    def jetty():
        return ('sand', 'Why is Camp Ellis eroding?', 'The jetty.', '1867', 'is when the Army Corps built the north jetty. It cut off the river sand that fed the beach, and the waves keep carrying sand north.', ['hist'], 'solid', 'Camp Ellis through time',
                'Camp Ellis has lost dozens of homes, while Pine Point, at the other end of the bay, has gained land. Construction of a 750-foot spur off the jetty, to break the waves that reach the beach, began in June 2026.')

    def spur():
        s = R['spur']; b, a = s['before'], s.get('after')
        if a:
            ch = (a['west'] - b['west']) / b['west'] * 100
            ans, num, line = ('Yes, so far.' if ch < -10 else 'Not that we can see.'), f'{abs(ch):.0f}% {"smaller" if ch < 0 else "bigger"}', f"waves on the beach side of the spur since it was built, compared with the same size waves offshore. Before, {b['west'] * 100:.0f}% of the offshore height got through; now it is {a['west'] * 100:.0f}%."
        else:
            ans, num, line = 'Too soon to say.', f"{b['west'] * 100:.0f}% of the offshore wave height", f"reached the beach side of the spur’s spot in {b['when']}, before construction, and {b['east'] * 100:.0f}% reached the ocean side. Once the spur is finished, new readings can be set against these."
        return ('sand', 'Will the new jetty spur calm the waves?', ans, num, line, ['gauge', 'wave'], 'early', 'Will the new jetty spur calm the waves?',
                'The spur is meant to break the waves that the jetty sends toward Camp Ellis. This is the “before” picture that will show whether it works.' if not a else 'If less wave energy reaches Camp Ellis, new sand placed on the beach should last longer.')

    def seabed():
        s = R['shields']['sea']; rest = [k for k in s if k != 'Summer']; top = max(s, key=s.get); others = [k for k in rest if k != top]
        quiet = min(s[k] for k in rest) > 2.5 * s['Summer']
        return ('sand', 'When does the seabed move?', 'Any season but summer.' if quiet else f'Mostly in {top.lower()}.' if s[top] > 1.5 * sorted(s.values())[-2] else 'All year.', f"{s[top]:.0f}% of {top.lower()} hours", 'had waves strong enough to stir fine sand on the seabed at the Camp Ellis buoy. ' + '; '.join(f'{k.lower() if i else k} had {s[k]:.0f}%' for i, k in enumerate([k for k in ('Winter', 'Spring', 'Summer', 'Fall') if k != top])) + '.', ['wave'], sure('ce'), 'When does the seabed move?',
                'Storm waves pull sand off the beach and out to bars; gentle summer waves bring some of it back. That is why beaches are usually widest at the end of summer.')

    def storm():
        s = R['storm']
        return ('sand', 'What comes first in a storm?', 'The wind.' if s['before'] > 65 else 'It varies.', f"About {s['lead']:.0f} hours", f"is how far ahead of the biggest waves the wind usually peaks. Then the waves take about {s['down']:.0f} hours to drop to half their height, {'longer than' if s['down'] > s['up'] * 1.1 else 'about as long as'} they took to build.", ['wx', 'wave', 'marsh'], sure('ce', 'wx'), 'What comes first in a storm?',
                'When the wind starts to ease, the biggest waves may still be on the way, and the surf at Camp Ellis stays dangerous long after.')

    def mud():
        m = R['mud']; g, o = m['s']['Goose Rocks Beach'], m['s']['Old Orchard Beach']; up = g[-1] > 3 * max(g[1], .1) and o[-1] > 3 * max(o[1], .1)
        return ('sand', 'Do big waves cloud the water?', 'On the open beaches, yes.' if up else 'Only a little.', f"{g[-1]:.0f} NTU", f"is the typical cloudiness at Goose Rocks Beach when waves pass {ft(1.524, 0)}, against {g[1]:.1f} when they are {ft(.305, 0)} to {ft(.61, 0)}. Jordan Point, sheltered up the river, hardly changes until the biggest storms.", ['wq', 'wave'], sure('wq'), 'Do big waves cloud',
                'Cloudy water blocks the light that eelgrass and seaweed need, and the same waves that cloud it are moving sand off the beach.')

    def twobuoys():
        p = R['pairs']; near = abs(p['storm'] - 1) < .15
        return ('sand', 'Are the two wave buoys alike?', ('Only in big storms.' if near else 'No.') if p['ratio'] > 1.15 else 'Yes.', f"{(p['ratio'] - 1) * 100:.0f}% bigger waves", f"at Biddeford Pool than at Camp Ellis in a typical hour, because Camp Ellis sits in the shelter of the bay. When waves at Camp Ellis pass {ft(1.5, 0)}, " + (f"the two are nearly even ({abs(p['storm'] - 1) * 100:.0f}% apart)." if near else f"Biddeford Pool still has {(p['storm'] - 1) * 100:.0f}% bigger ones."), ['wave'], sure('ce', 'bp'), '../biddeford-pool/#g-biddeford-pool-against-camp-ellis-hour-by-hour', '')

    def ground():
        s = R['seisw']; x = s['typ'][-1]['r'] / s['typ'][0]['r']
        return ('sand', 'Can the ground tell us how big the waves are?', 'Yes.' if s['rho'] > .85 else 'Roughly.' if s['rho'] > .5 else 'Not reliably.', f'About {x:.0f} times the shaking', f"on Ram Island when waves pass {ft(s['typ'][-1]['a'], 0)}, compared with waves under {ft(s['typ'][0]['b'], 0)}.", ['seis', 'wave'], sure('seis'), 'Can the ground tell us',
                'Wave buoys break free and come in for repairs. A seismometer stays dry in the house, so it could help fill in the storms a buoy misses.')

    def reach():
        b = {x['n']: x for x in R['reach']['buoys']}; wi, oo = b['Wood Island']['d'], b['Old Orchard Beach']['d']; fl = R['reach'].get('flood')
        return ('river', 'Does the Saco reach the beaches?', 'Some of them.' if wi < -1 and abs(oo) < 1 else 'Yes.' if wi < -1 and oo < -1 else 'It varies.', f"{abs(wi):.1f} PSU {'fresher' if wi < 0 else 'saltier'}", 'at Wood Island when the river runs high, compared with when it runs low. ' + ('Old Orchard Beach barely changes' if abs(oo) < 1 else f"Old Orchard Beach gets {abs(oo):.1f} PSU {'fresher' if oo < 0 else 'saltier'}") + (', except in a flood.' if fl and abs(oo) < 1 else '.'), ['wq', 'out'], sure('wq'), 'Does the Saco River reach',
                'River water carries nutrients, and after heavy rain it can carry pollution too. Knowing where it goes helps show which beaches and shellfish beds feel it first.')

    def pulse():
        p = R['pulse']; b = {k: v for k, v in p['b'].items() if v}; w, o = b['Wood Island'], b['Old Orchard Beach']; dw, do = w[0] - w[1], o[0] - o[1]
        return ('river', f"How did the {p['month']} flood spread through the bay?", 'Out past Wood Island.' if dw > 1.5 * do and dw > 4 else 'Across the whole bay.' if min(dw, do) > 4 else 'It mostly stayed near the river.', f'{dw:.0f} PSU fresher', f"is how far Wood Island dropped in the {p['name']} flood. Old Orchard Beach dropped {do:.0f}. The river peaked at about {p['peak'] / p['usual']:.0f} times its usual flow, on {p['peak_t']}.", ['wq', 'out'], 'early', 'River flood at the buoys',
                'After a flood, the water off Wood Island holds the most river, along with anything the river carried. That is where to look first for runoff near shellfish beds and beaches.')

    def flow():
        f = R['flow']; v, v0 = f['last7'], f['before']
        ans = 'High' if v > 150 else 'Low' if v < 65 else 'About normal'
        ans += ', after a dry stretch.' if v > 150 and v0 < 75 else ', after a wet stretch.' if v < 65 and v0 > 150 else '.'
        return ('river', 'Is the Saco running high or low?', ans, f'About {v / 100:.0f} times normal' if v > 250 else f'{v:.0f}% of normal', f'over the past week at the USGS gauge at Cornish. In the four months before this one, a typical day was {v0:.0f}% of normal.', ['out'], 'solid', 'The Saco River',
                'A low river means saltier water up the estuary and less sand and nutrients reaching the bay; a high river freshens Jordan Point and Wood Island within a day or two.')

    def rain():
        r = R['rain']
        return ('river', 'What moves the estuary: rain, river, or tide?', 'The river, day to day.' if r['r_river'] > 50 else 'No single thing.', f"{r['r_river']:.0f}% of the day-to-day ups and downs", f"in salinity at Jordan Point follow the river. Within a day the tide takes over, swinging it about {r['swing']:.0f} PSU. Rain works through the river, about {r['lag']} day{'' if r['lag'] == 1 else 's'} later.", ['wq', 'wx', 'out'], sure('wq'), 'Rain, river, and tide',
                'To know how fresh the estuary will be tomorrow, watch the river gauge, not the rain gauge.')

    def four():
        A = R['anova']; d = {k: sum(p[3] > 0 or p[4] < 0 for p in A[k]['pairs']) for k in ('sal_psu', 'temp_c', 'do_mgl')}; nm = {'sal_psu': 'salinity', 'temp_c': 'temperature', 'do_mgl': 'oxygen'}
        top = max(d, key=d.get); rest = [k for k in d if k != top]; jl = A['sal_psu']['lowest']; low = max(jl, key=jl.get)
        return ('river', 'Are the four water-quality buoys really different?', f'Yes, most of all in {nm[top]}.' if d[top] >= 3 else 'Only a little.', f'{d[top]} of 6 pairs', f"of buoys clearly differ in {nm[top]}. " + f'{low} was the freshest ' + ('every day. ' if jl[low] > 99.5 else f'on {jl[low]:.0f}% of days. ') + ' and '.join(f'{nm[k]} ({d[k]} of 6)' for k in rest).capitalize() + (' are more alike.' if all(d[k] < d[top] for k in rest) else ' differ too.'), ['wq'], sure('wq'), 'Are the four water-quality buoys',
                'One buoy cannot speak for the whole bay when it comes to salt: the river’s reach changes from beach to beach.')

    def predict():
        t = R['ode']['test']; x = t['rmse'] / t['last']
        return ('river', 'Can we predict salinity at Jordan Point?', 'Yes, so far.' if x < .5 else 'Partly.' if x < .9 else 'Not yet.', f"Within about {t['rmse']:.0f} PSU", 'for a month the model had never seen, using only the river gauge and the tide.' + fresh, ['wq', 'out'], sure('wq'), 'A salinity model for Jordan Point',
                'With a few more months, the river gauge and tide tables could give a salinity forecast for the estuary.' if sure('wq') == 'early' else 'The river gauge and tide tables could give a salinity forecast for the estuary.')

    def swings():
        o = R['ode']
        return ('river', 'Do bigger tides mean bigger salinity swings?', 'Yes, until the river runs high.' if o['r_sc'] > .5 else 'Not clearly.', f"{o['slope'] * .3048:.1f} PSU more swing", 'for each extra foot of tide at Jordan Point. When the river floods, it keeps the salt away and the swings shrink.', ['wq', 'out'], sure('wq'), 'Bigger tides, bigger salinity swings',
                'Around full and new moon, when tides are biggest, shellfish and plants in the estuary ride the biggest salt swings.')

    def mix():
        assert 'ode' in R
        return ('river', 'How well does the estuary mix?', 'Try it.', 'Calculator:', 'change the channel width, depth, and river flow to see how strongly the tide stirs river water into the sea.', ['wq', 'out'], 'early', 'Estuary mixing calculator',
                'How well the estuary mixes decides whether river water stays at the surface and spreads into the bay or blends in near the mouth.')

    def algae():
        j = R['chl']['Jordan Point']; x = j['up'] / max(1, j['nup'])
        return ('river', 'Where does the algae come from?', 'Mostly the ocean.' if x > .6 else 'Mostly the river.' if x < .4 else 'Both the ocean and the river.', f"{j['up']} of {j['nup']} nights", 'with a big salt swing at Jordan Point, algae rose as the water got saltier. ' + ('So most of it has come in with the tide, not down the river.' if x > .6 else 'On the other nights it rose as the water got fresher.'), ['wq'], sure('wq'), 'Chlorophyll: how much algae',
                'If algae arrive from the bay, a bloom offshore can reach up the river with the tide.')

    def woods():
        p = R['pairs']
        return ('land', 'Are the woods warmer than the island?', 'By day, yes.' if p['day'] > .5 else 'No.', 'Up to ' + dF(p['day'], 0) + ' warmer', f"in the woods on a typical summer afternoon, but {dF(p['night'], 0)} colder around sunrise. The sea keeps Ram Island steady.", ['wx'], sure('wx'), '../une-363-woods/#g-the-woods-against-the-island-hour-by-hour', '')

    def radar():
        r = R['radar']
        return ('land', 'Does the radar agree with the weather station?', 'Yes, above light winds.' if r['rs'] > .5 else 'Only partly.', 'The windier it gets,', 'the rougher the sea looks on radar. Below about ' + U(4.47, 'speed', 0, 0, '10 mph') + ' the sea barely shows up at all.', ['radar', 'wx'], sure('radar'), 'Does the radar agree with the weather station?',
                'Two very different instruments tell the same story, so each one helps check the other.')

    def marsh():
        m = R['coast_marsh']
        return ('land', 'Does the marsh follow the coast’s tide?', ('At high tide, yes.' if m['lo'] < .5 else 'Yes.') if m['hi'] > .6 else 'Only loosely.', 'When the coast’s high tide is higher,' if m['hi'] > .6 else 'High tides on the coast', ('the Biddeford Pool marsh rises higher too. ' if m['hi'] > .6 else 'and in the Biddeford Pool marsh often differ. ') + ('At low tide it keeps its own level, because the creek does not drain as far as the coast does.' if m['lo'] < .5 else 'Its low tides follow the coast as well.'), ['marsh', 'out'], sure('marsh'), '../biddeford-pool-marsh/#g-the-tide-in-the-marsh-and-on-the-coast', '')

    def year():
        assert 'head' in R
        return ('land', 'What did the past year look like?', 'In numbers.', 'Days that matter:', 'swim days, lobster-stress hours, flood-level days, growing degree-days, and the biggest waves.', ['wave', 'wx', 'out'], 'growing', 'Days that matter',
                'A quick way to compare one year with the next: the days that matter to swimmers, fishers, and gardeners.')
    for f in (rising, flooding, high, same, surge, baro, gate, sst, air, lag, oxygen, which, whensand, jetty, spur, seabed, storm, mud, twobuoys, ground, reach, pulse, flow, rain, four, predict, swings, mix, algae, woods, radar, marsh, year):
        try:
            Q.append(f())
        except Exception as e:  # noqa: BLE001
            print(f'::warning::question card "{f.__name__}" left out: {type(e).__name__}: {e}')
    return Q


def card_v2(c, n, qt, ans, num, line, means, theme_name, sure_key='growing', chips='', thru=''):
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
        if cid == 'pdrose':
            viz += '<template id="map-pdrose">' + minipage.map_svg(json.load(open(os.path.join(HERE, '..', 'wave', 'maps', 'camp-ellis.json'))), dot='#A07612') + '</template>'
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
            ('How we worked it out', c['math'])]
    tabs = [(t, b) for t, b in tabs if b]
    pills = ''.join(f'<button type="button" data-p="{i}" class="{"on" if i == 0 else ""}">{t}</button>' for i, (t, _) in enumerate(tabs))
    panes = ''.join(f'<div class="tp{" on" if i == 0 else ""}" data-p="{i}">{b}</div>' for i, (_, b) in enumerate(tabs))
    sk = SURE.get(sure_key, SURE['growing'])
    src = c.get('src') or c['w']
    return (f'<article class="an2" id="{slug(c["t"])}" data-n="a{n}">'
            f'<div class="ans"><p><b class="anum">{num}</b> {line}</p></div>'
            f'<div class="lead">{c["plain"]}</div><div class="viz">{viz}</div>'
            f'<div class="tabsr" role="tablist">{pills}</div><div class="tps">{panes}</div>'
            f'<div class="meta2"><span><span class="ml">Data</span>{src}</span><span><span class="ml">Evidence</span><span class="sure" style="--c:{sk[1]}">{sk[0]}</span> {SURE_WHY.get(sure_key, '').lower()}</span>' + (f'<span><span class="ml">Updated</span>data through {thru}</span>' if thru else '') + f'<span class="chs">{chips}</span></div></article>')


def page_connect(R, plotly_src, site):
    cards = [c for c in CARDS.build(R) if not any(c['t'].startswith(mv[0]) for mv in MOVED)]
    by = {}
    for c in cards:
        for tk, _, pre in THEMES:
            if any(c['t'].startswith(p) for p in pre):
                by.setdefault(tk, []).append((next(i for i, p in enumerate(pre) if c['t'].startswith(p)), c))
    chips = lambda ks: ''.join(f'<span class="ic2"><i style="background:{INST[k][1]}"></i>{INST[k][0]}</span>' for k in ks)  # noqa: E731
    sure = lambda k: f'<span class="sure" style="--c:{SURE[k][1]}" title="Evidence: {SURE_WHY[k].lower()}">{SURE[k][0]}</span>'  # noqa: E731
    T = R.get('_thru') or {}
    def thru(ks):
        ds = [T['gauge']] if 'gauge' in ks and 'gauge' in T else [T[k] for k in ks if k in T]
        return f'{max(ds):%b} {max(ds).day}, {max(ds).year}' if ds else ''
    Q = questions(R)
    body, n = [], 0
    for tk, tn, _ in THEMES:
        qc = ''
        for t, qq, ans, num, line, ks, sk, ref, means in Q:
            if t != tk:
                continue
            head = f'<button type="button" class="qh" aria-expanded="false"><span class="qq">{qq}</span><span class="qn">{ans}</span><span class="chev" aria-hidden="true"></span></button>'
            if ref.startswith('../'):
                qc += (f'<div class="qc ex" data-a="{slug(qq)}">{head}<div class="more"><article class="an2"><div class="ans"><p><b class="anum">{num}</b> {line}</p></div>'
                       f'<p class="stn"><a href="{ref}">See the chart on the station page →</a></p><div class="meta2"><span><span class="ml">Evidence</span>{sure(sk)} {SURE_WHY[sk].lower()}</span><span class="chs">{chips(ks)}</span></div></article></div></div>')
                continue
            c = next((c for _, c in by.get(tk, []) if c['t'].startswith(ref)), None) or next((c for c in cards if c['t'].startswith(ref)), None)
            if not c:
                continue
            n += 1
            qc += f'<div class="qc ex" data-a="{slug(c["t"])}">{head}<div class="more">{card_v2(c, n, qq, ans, num, line, means, tn, sk, chips(ks), thru(ks))}</div></div>'
        body.append(f'<section class="th" id="t-{tk}"><h2>{tn}</h2><div class="qg">{qc}</div></section>')
    # featured: the four home-page findings
    try:
        sys.path.insert(0, os.path.join(HERE, '..', 'web'))
        import home
        band = home.finds_band(site).replace('./analysis/#', '#')
        band = _re.sub(r'<div class="flinks">.*?</div>', '', band, flags=_re.S)
        band = _re.sub(r'<div class="carnav">.*?</div>', '', band, flags=_re.S)      # the home page's phone arrows; this page lays the cards out in a grid
        band = band.replace('What the data show', 'Featured on the home page').replace('Questions about our coast answered with UNE instruments', 'The four findings from the front page, each linked to its analysis')
        fcss = '\n'.join(l for l in open(os.path.join(HERE, '..', 'web', 'home.py')).read().splitlines()
                         if l.startswith(('.finds', '.fgrid', '.fcard', '.flinks', '@media (max-width:1000px){{.fgrid', '@media (max-width:560px){{.fgrid', '@media (max-width:760px){{.finds'))).replace('{{', '{').replace('}}', '}')
    except Exception:  # noqa: BLE001
        traceback.print_exc(); band, fcss = '', ''
    legend = ''.join(f'<span class="ic2"><i style="background:{c}"></i>{nm}</span>' for nm, c in INST.values())
    tabs = ''.join(f'<a href="#t-{k}">{nm}</a>' for k, nm, _ in THEMES)
    css = open(os.path.join(HERE, 'style.css')).read()
    js = open(os.path.join(HERE, 'page.js')).read().replace('%%DATA%%', json.dumps(clean({k: v for k, v in R.items() if k != '_thru'}), separators=(',', ':'), allow_nan=False)) + '\n' + theme.UV_JS      # so the home page cards copied here follow the units switch too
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
:root{{--warn:#8A4B00;--warnbg:#FDE9D2;--pick:#DCEFE7;--pickb:#1F6E5B}}
.qg{{background:#fff;border-radius:16px;overflow:hidden;color:var(--ink)}}
.qc{{border-top:1px solid var(--line);scroll-margin-top:84px}}.qc:first-child{{border-top:0}}
.qh{{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(0,1fr) 16px;gap:4px 24px;align-items:center;width:100%;border:0;background:none;color:inherit;font:inherit;text-align:left;padding:15px 24px;min-height:58px;cursor:pointer}}
.qh:hover{{background:#F3F9F9}}.qh:focus-visible{{outline:3px solid #4FB3BA;outline-offset:-3px}}.qc.big>.qh{{background:#EEF7F7}}
.qq,.qn{{font-size:20px;line-height:1.25;letter-spacing:-.01em}}.qq{{font-weight:800}}.qn{{font-weight:700;color:#00717A}}
.chev{{width:11px;height:11px;border-right:2.5px solid #7A898F;border-bottom:2.5px solid #7A898F;transform:translateY(-3px) rotate(45deg);transition:transform .15s}}.qc.big .chev{{transform:translateY(2px) rotate(-135deg)}}
.stn{{margin:14px 0 0;font-size:16px;font-weight:700}}.stn a{{color:#00717A}}.chs{{display:inline-flex;flex-wrap:wrap;gap:4px 14px}}
.sure{{font-size:11.5px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--c);border:1.5px solid var(--c);border-radius:999px;padding:2px 9px}}
.an2,.an2 .viz{{min-width:0;max-width:100%}}.an2 .plot{{max-width:100%;overflow:hidden}}.an2 .tblwrap,.an2 .tp{{overflow-x:auto}}.an2 .tabsr{{max-width:100%}}
.qc .more{{display:none}}.qc.big .more{{display:block;padding:18px 24px 26px}}
.an2 .ans p{{margin:0;font-size:18px;line-height:1.55;max-width:900px}}.an2 .ans .anum{{color:#163E70}}
.an2 .lead{{font-size:16.5px;line-height:1.65;color:#3D4549;margin:16px 0 6px;max-width:900px}}
.an2 .viz{{margin:10px 0 4px}}.an2 .plot{{min-height:320px}}#pdrose{{height:560px}}@media(max-width:620px){{#pdrose{{height:520px}}}}
.tabsr{{display:flex;flex-wrap:wrap;gap:4px;background:#EEEDE8;border-radius:999px;padding:4px;margin:16px 0 12px;width:fit-content;max-width:100%}}
.tabsr button{{border:0;background:none;font:inherit;font-weight:700;font-size:13.5px;padding:7px 14px;border-radius:999px;cursor:pointer;color:#4E5E66}}.tabsr button.on{{background:#fff;color:var(--ink);box-shadow:0 1px 3px rgba(0,0,0,.12)}}
@media (max-width:620px){{.tabsr{{background:none;padding:0;gap:6px;border-radius:0;width:auto}}.tabsr button{{background:#EEEDE8;padding:8px 13px;font-size:13px}}.tabsr button.on{{background:#00717A;color:#fff;box-shadow:none}}}}
.tp{{display:none;font-size:15px;line-height:1.6;max-width:900px}}.tp.on{{display:block}}.tp ul{{padding-left:18px;margin:0}}.tp li{{margin-bottom:6px}}

.an2 .plot.auto{{height:auto;min-height:0;overflow:visible}}.an2 .plot.tall{{height:520px}}
.lagm{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:22px 30px}}.lagm h4{{margin:0 0 8px;font-size:18px}}.lagd{{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px;text-align:center;font-size:14px;color:#4E5E66}}
.lagd small{{font-size:11.5px;font-weight:700;color:#7A898F}}.lagd span{{aspect-ratio:1;display:grid;place-items:center;border-radius:8px;background:#F3F4F1}}.lagd span.on{{font-weight:800;font-size:16px;box-shadow:0 0 0 2px #fff,0 0 0 4px currentColor}}
.lagl{{list-style:none;margin:12px 0 0;padding:0;font-size:15px;line-height:1.5}}.lagl li{{display:flex;gap:8px;align-items:baseline}}.lagl i{{width:11px;height:11px;border-radius:3px;flex:none}}.lagl b{{white-space:nowrap}}
.whyb{{display:block;width:100%;max-width:820px;height:auto}}.mudm{{display:grid;grid-template-columns:minmax(0,300px) minmax(0,1fr);gap:8px 28px;align-items:center;max-width:860px}}.mudm svg{{width:100%;height:auto;border-radius:12px;display:block}}
.mudm ul{{list-style:none;margin:0;padding:0;display:grid;gap:12px;font-size:15.5px;line-height:1.45}}.mudm li{{display:grid;grid-template-columns:14px 1fr;gap:10px}}.mudm i{{width:14px;height:14px;border-radius:50%;margin-top:4px}}
@media(max-width:620px){{.mudm{{grid-template-columns:1fr}}.mudm svg{{max-width:260px}}}}
.means{{border-left:4px solid #0097A0;background:#EEF7F7;border-radius:0 12px 12px 0;padding:14px 18px;margin-top:16px;font-size:16px;line-height:1.55}}.means b{{color:#00717A}}
.meta2{{display:flex;flex-wrap:wrap;gap:10px 28px;align-items:center;border-top:1px solid var(--line);margin-top:16px;padding-top:12px;font-size:13.5px;color:#4E5E66}}.ml{{font-weight:800;font-size:11.5px;letter-spacing:.1em;text-transform:uppercase;color:#525D63;margin-right:6px}}

.navy .opt{{background:#fff;color:var(--ink);scroll-margin-top:80px}}.navy .opt a{{color:var(--ink)}}
.mv{{margin-top:46px;background:rgba(255,255,255,.07);border-radius:14px;padding:18px 22px}}.mv h3{{margin:0 0 4px;font-size:18px}}.mv p{{color:#B8C9DA;margin:0;font-size:14px}}
.mv ul{{margin:8px 0 0;padding-left:18px;columns:2;font-size:14.5px;line-height:1.8}}.mv a{{color:#fff;text-decoration:none}}.mv a:hover b{{text-decoration:underline}}.mv b{{color:#8FD3F5}}
.navy h2.group{{color:#fff}}.navy .gloss{{background:#fff;color:var(--ink);border-radius:14px;padding:14px 18px}}.navy footer.note{{color:#B8C9DA;font-size:13px;margin-top:18px}}
@media (min-width:1600px){{html .ctop,html .navy .wrap,html .finds .inner{{max-width:1440px!important}}}}
@media (min-width:2100px){{html .ctop,html .navy .wrap,html .finds .inner{{max-width:1720px!important}}}}
@media (max-width:700px){{.qh{{grid-template-columns:minmax(0,1fr) 16px;padding:14px 16px}}.qn{{grid-column:1}}.chev{{grid-column:2;grid-row:1/3}}.qq,.qn{{font-size:18px}}.qc.big .more{{padding:14px 16px 22px}}}}
@media (max-width:620px){{.mv ul{{columns:1}}.cleg .units{{margin-left:0}}}}
</style></head><body>
{theme.header('../', 'analyses')}
<main>
<div class="ctop"><div class="kick">Analyses</div><h1>Connecting the Data</h1>
<p class="lede">Questions that take more than one instrument to answer: our stations side by side, and alongside more than a century of NOAA and USGS records. Each question opens the full analysis.</p>
<nav class="ctabs" aria-label="Themes">{tabs}</nav>
<div class="cleg"><span class="units">{theme.units_ctl("u-si", "u-us")}</span></div></div>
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
  function close(c){{ c.classList.remove('big'); c.querySelector('.qh').setAttribute('aria-expanded','false'); }}
  function open(c,keep){{ const h=c.querySelector('.qh'), y=h.getBoundingClientRect().top; document.querySelectorAll('.qc.big').forEach(x=>{{ if(x!==c) close(x); }});
    c.classList.add('big'); h.setAttribute('aria-expanded','true'); if(keep) window.scrollBy(0,h.getBoundingClientRect().top-y); rs(); history.replaceState(null,'','#'+c.dataset.a); }}
  document.addEventListener('click',e=>{{
    const tb=e.target.closest('.tabsr button'); if(tb){{ const a=tb.closest('.an2'); a.querySelectorAll('.tabsr button').forEach(b=>b.classList.toggle('on',b===tb));
      a.querySelectorAll('.tp').forEach(p=>p.classList.toggle('on',p.dataset.p===tb.dataset.p)); return; }}
    const h=e.target.closest('.qh'); if(!h) return; const c=h.parentElement;
    if(c.classList.contains('big')){{ close(c); history.replaceState(null,'',location.pathname); }} else open(c,true);
  }});
  function fromHash(){{ const id=location.hash.slice(1); if(!id) return; const c=document.querySelector('.qc.ex[data-a="'+id+'"]')||document.querySelector('.qc.ex[data-a^="'+id+'"]'); if(c){{ open(c); c.style.scrollMarginTop='84px'; [500,1100,2000].forEach(ms=>setTimeout(()=>{{ if(c.classList.contains('big')&&!moved&&Math.abs(c.getBoundingClientRect().top-84)>40) c.scrollIntoView({{block:'start'}}); }},ms)); }} }}
  let moved=false; ['wheel','touchmove','keydown'].forEach(e=>addEventListener(e,()=>moved=true,{{passive:true}}));
  addEventListener('hashchange',()=>{{ moved=false; fromHash(); }}); fromHash();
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
        Rj = json.loads(json.dumps(clean({k: v for k, v in R.items() if k != '_thru'}), allow_nan=False))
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
