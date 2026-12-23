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
    open(os.path.join(out, 'index.html'), 'w').write(theme.emoji_to_icons(page(R, src)))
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
