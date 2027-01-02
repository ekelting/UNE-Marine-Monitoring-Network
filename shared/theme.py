"""
theme.py — the "Coastal modern" look shared by every page of the site (Dec 2026 redesign).

One place for the palette, the Figtree font, the cream header with its dark rule, the footer,
the instrument ring icons, the tab bars and the "Nearby" cards. The station pages (wave, sonde,
station, radar builders) and the static pages (home, trip check) all use these pieces, so a
change here changes the whole site.
"""
import html
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------- palette ----------------
PAPER, INK, INK2, MUTED = '#F6F5F0', '#231F20', '#4E5E66', '#5B6B73'
BAND = "#0097A0"          # fallback data band (pages use their instrument color)
DEEP = "#00717A"          # deep UNE teal: "The stations" / "Nearby" bands
LIVE_TEAL = '#0097A0'     # "Saco Bay · Live"
ACC = {'wave': '#FFC425', 'wq': '#F26649', 'wx': '#0096D6', 'marsh': '#2E9B80', 'pond': '#2E9B80', 'radar': '#675894', 'seis': '#163E70', 'gauge': '#B8417A'}
LABEL = {'wave': '#A07612', 'wq': '#B04530', 'wx': '#00669A', 'marsh': '#1F6E5B', 'pond': '#1F6E5B', 'radar': '#4E4170', 'seis': '#163E70', 'gauge': '#8E2F5D'}
NAMES = {'wave': 'Wave buoy', 'wq': 'Water-quality buoy', 'wx': 'Weather station', 'marsh': 'Salt marsh station',
         'pond': 'Pond station', 'radar': 'Wave radar', 'seis': 'Seismometer', 'gauge': 'Wave gauges'}
GOOD, WARN, BAD = '#2E9B80', '#FFC425', '#F26649'
# bright chart blues (no teal), darkest first
BLUES = ['#163E70', '#0096D6', '#7DB7D2', '#B8DDF4']


import re as _re
_EMOJI = _re.compile('[\U0001F000-\U0001FAFF\u2600-\u26FF\u2700-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u2B50\u231A-\u23FF]+ ?')


def strip_emoji(t):
    """The redesign uses no emoji in page text; charts and data are untouched."""
    return _EMOJI.sub('', t)


def mix(a, b, t):
    """Blend color a toward b by t (0..1)."""
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#%02X%02X%02X' % tuple(round(x + (y - x) * t) for x, y in zip(pa, pb))


def tint(kind, t=.14):
    """Very light tint of an instrument color, for reading tiles."""
    return mix(PAPER, ACC.get(kind, ACC['wave']), t)


# ---------------- what is where ----------------
# Which instruments share a place (one photo, several ring icons) and which photo each page uses.
KIND_OF = {'camp-ellis': 'wave', 'biddeford-pool': 'wave', 'ram-island-radar': 'radar', 'wood-island': 'wq',
           'jordan-point': 'wq', 'old-orchard-beach': 'wq', 'goose-rocks-beach': 'wq', 'fathom-buoy': 'wq',
           'ram-island': 'wx', 'une-363-woods': 'wx', 'biddeford-pool-marsh': 'marsh', 'great-pond': 'pond', 'old-orchard-beach-marsh': 'marsh',
           'ram-island-seismometer': 'seis', 'camp-ellis-jetty-gauges': 'gauge'}
PHOTO = {'camp-ellis': 'camp-ellis', 'wood-island': 'wood-island', 'jordan-point': 'jordan-point',
         'ram-island': 'ram-island', 'ram-island-radar': 'ram-island', 'une-363-woods': 'une-363-woods',
         'biddeford-pool': 'biddeford-pool', 'biddeford-pool-marsh': 'biddeford-pool', 'great-pond': 'biddeford-pool',
         'fathom-buoy': 'fathom-buoy', 'old-orchard-beach': 'ferry-beach', 'goose-rocks-beach': 'goose-rocks-beach',
         'old-orchard-beach-marsh': 'old-orchard-beach-marsh'}
PHOTO_ALT = {'camp-ellis': 'Spotter wave buoy off Camp Ellis', 'wood-island': 'Wood Island lighthouse and boardwalk',
             'jordan-point': 'Jordan Point on the Saco River estuary', 'ram-island': 'Ram Island keeper’s house and boardwalk',
             'une-363-woods': 'Autumn canopy in the 363 Acre Woods', 'biddeford-pool': 'Aerial view of the Biddeford Pool salt marsh',
             'ferry-beach': 'Sunset over the waves at Ferry Beach, Old Orchard Beach', 'goose-rocks-beach': 'A wave breaking at Goose Rocks Beach under a gray sky',
             'fathom-buoy': 'The Fathom plankton buoy, with its solar panel, on the water off Camp Ellis',
             'old-orchard-beach-marsh': 'A water-level sensor’s radio on a post beside a marsh channel at Randall Avenue, Old Orchard Beach'}
# the reading shown as a pill on each station photo: (latest.json key, label, kind of number)
PILL = {'camp-ellis': ('hs_m', 'wave height', 'len'), 'biddeford-pool': ('hs_m', 'wave height', 'len'),
        'wood-island': ('water_temp_c', 'water', 'temp'), 'jordan-point': ('sal_psu', 'salinity', 'psu'),
        'old-orchard-beach': ('water_temp_c', 'water', 'temp'), 'goose-rocks-beach': ('water_temp_c', 'water', 'temp'),
        'fathom-buoy': ('water_temp_c', 'water', 'temp'), 'ram-island': ('wind_ms', 'wind', 'wind'),
        'une-363-woods': ('air_temp_c', 'air', 'temp'), 'biddeford-pool-marsh': ('water_level_m', 'marsh level', 'len'),
        'great-pond': ('do_mgl', 'oxygen', 'do'), 'ram-island-radar': ('n_tracks', 'boats seen', 'count'),
        'old-orchard-beach-marsh': ('wl1_m', 'water level at the tide gate', 'len')}


def buoys():
    try:
        return json.load(open(os.path.join(ROOT, 'buoys.json')))
    except Exception:
        return []


# ---------------- icons ----------------
def glyph(kind, ink=INK, acc=None):
    acc = acc or ACC.get(kind, ACC['wave'])
    if kind == 'seis':      # a seismogram
        return (f'<path d="M1.5 13 H5 L6.5 9 L8.5 18 L10.5 4 L12.6 20 L14.6 7 L16.3 15.5 L17.6 11 L19 13 H22.5" stroke="{acc}" stroke-width="2" '
                f'fill="none" stroke-linejoin="round" stroke-linecap="round"/>')
    if kind == 'gauge':     # a pressure gauge strapped to a block on the sea floor, waves above
        return (f'<path d="M2 6.5 q2.5 -2.2 5 0 t5 0 t5 0 t5 0" stroke="{acc}" stroke-width="1.8" fill="none" stroke-linecap="round"/>'
                f'<rect x="3" y="16" width="18" height="5.5" rx="1" fill="{ink}"/>'
                f'<rect x="5.6" y="11.6" width="12.8" height="4.4" rx="2.2" fill="{ink}"/><rect x="7.6" y="11.6" width="8.8" height="4.4" fill="{acc}"/>')   # black rounded ends, colored sleeve between
    if kind == 'wave':
        return (f'<path d="M3 12.5 L5 18 C6.6 20.2 9 21 12 21 C15 21 17.4 20.2 19 18 L21 12.5Z" fill="{acc}"/>'
                f'<path d="M3 12.5 L6.6 8.6 H17.4 L21 12.5Z" fill="{acc}"/>'
                f'<path d="M4.8 12 L7.2 9.4 H10 L9.3 12Z M10.3 12 L10.8 9.4 H13.2 L13.7 12Z M14.7 12 L14 9.4 H16.8 L19.2 12Z" fill="{ink}"/>'
                f'<path d="M9.8 8.6 C9.8 5.8 14.2 5.8 14.2 8.6Z" fill="#DCEBEC" stroke="{ink}" stroke-width=".7"/>')
    if kind == 'wq':
        return (f'<rect x="9.4" y="15.5" width="5.2" height="6" rx="1.2" fill="{ink}"/><ellipse cx="12" cy="13.6" rx="8.6" ry="4.6" fill="{acc}"/>'
                f'<path d="M5.2 11.8 C6.8 9 9.4 8.2 12 8.2 C14.6 8.2 17.2 9 18.8 11.8 C15 13 9 13 5.2 11.8Z" fill="{ink}"/>')
    if kind == 'wx':
        return (f'<path d="M12 4 V21 M12 17 L8 21.5 M12 17 L16 21.5 M5.5 5 H18.5" stroke="{ink}" stroke-width="1.5" stroke-linecap="round" fill="none"/>'
                f'<path d="M3 3.5 L6 4.6 V5.4 L3 6.5Z" fill="{ink}"/><circle cx="18.5" cy="3.4" r="1.6" fill="{acc}"/>'
                f'<circle cx="21" cy="3.4" r="1.1" fill="{acc}"/><circle cx="16" cy="3.4" r="1.1" fill="{acc}"/>'
                f'<path d="M13.6 8.8 H18.6 M13.6 10.4 H18.6 M13.6 12 H18.6" stroke="{acc}" stroke-width="1.2" stroke-linecap="round"/>'
                f'<rect x="13.4" y="13.6" width="4.4" height="3.6" rx=".6" fill="{acc}"/>')
    if kind in ('marsh', 'pond'):
        return (f'<rect x="9.6" y="4" width="2.6" height="17.5" rx=".6" fill="{ink}"/><path d="M2.6 5.6 L9.6 4 V8.6 L2.6 10.2Z" fill="{acc}"/>'
                f'<rect x="13" y="7" width="5" height="4.2" rx=".7" fill="{acc}"/><rect x="14.6" y="11.2" width="2.2" height="10.3" rx=".5" fill="{ink}"/>'
                f'<path d="M2 21 l1 -4 l1 4 M4.5 21 l.8 -3 l.8 3 M18.5 21 l1 -4 l1 4" stroke="{acc}" stroke-width="1" fill="none" stroke-linejoin="round"/>')
    # radar
    return (f'<rect x="1.5" y="3.6" width="21" height="3" rx="1.5" fill="{acc}"/><rect x="9.4" y="6.6" width="5.2" height="3.4" rx=".7" fill="{ink}"/>'
            f'<rect x="11.2" y="10" width="1.6" height="9" fill="{ink}"/><path d="M12 11 L6.5 19.5 M12 11 L17.5 19.5" stroke="{ink}" stroke-width=".7"/>'
            f'<path d="M3.5 21.5 C6 17.8 18 17.8 20.5 21.5Z" fill="{acc}" fill-opacity=".75"/>')


def ring(kind, size=40, title=None):
    t = f'<title>{html.escape(title)}</title>' if title else ''
    return (f'<svg class="ringic" width="{size}" height="{size}" viewBox="-22 -22 44 44" aria-hidden="{"false" if title else "true"}">{t}'
            f'<circle r="18" fill="#FFFFFF" stroke="{ACC.get(kind, ACC["wave"])}" stroke-width="4"/>'
            f'<g transform="translate(-12 -12)">{glyph(kind)}</g></svg>')


PLACE_LABELS = {'camp-ellis': [('wave', 'Wave buoy'), ('wq', 'Fathom buoy'), ('gauge', 'Jetty gauges')],
                'biddeford-pool': [('wave', 'Wave buoy'), ('marsh', 'Marsh + pond')],
                'ram-island': [('wx', 'Weather'), ('radar', 'Wave radar'), ('seis', 'Seismometer')],
                'old-orchard-beach': [('wq', 'Water-quality buoy'), ('marsh', 'Salt marsh')]}


def place_labels(slug):
    items = PLACE_LABELS.get(slug) or [(KIND_OF.get(slug, 'wave'), NAMES[KIND_OF.get(slug, 'wave')])]
    return '<span class="sep"> · </span>'.join(f'<span style="color:{LABEL[k]}">{n}</span>' for k, n in items)


TINT_STRENGTH = {}   # (tiles, data band) per instrument, e.g. {'wq': (.10, .24)} for lighter coral (tried, not kept). Default (.14, .32)


def kind_style(kind):
    """The instrument's own colors for tiles, labels and the active tab."""
    tt, bt = TINT_STRENGTH.get(kind, (.14, .32))
    return (f'--tint:{tint(kind, tt)};--lab:{LABEL.get(kind, LABEL["wave"])};--acc:{ACC.get(kind, ACC["wave"])};'
            f'--bandc:{tint(kind, bt)};--acc-ink:#FFFFFF;'
            f'--acc-bg:{LABEL["wave"] if kind == "wave" else ACC.get(kind, ACC["wave"])}')   # selected 'About' pill: white text; yellow is too light, so gold


def dl_menu(links_html, inner_id=''):
    """'Download data' as one button with a drop-down list."""
    i = f' id="{inner_id}"' if inner_id else ''
    return f'<details class="dlmenu"><summary>Download data</summary><div class="dlist"{i}>{links_html}</div></details>'


def type_labels(kinds):
    return '<span class="sep"> · </span>'.join(f'<span style="color:{LABEL[k]}">{NAMES[k]}</span>' for k in kinds)


# ---------------- page chrome ----------------
FONTS = ('<meta name="color-scheme" content="light only"><style>:root{color-scheme:light only}</style>'
         "<script>try{localStorage.removeItem('buoy-theme');}catch(e){};document.documentElement.dataset.theme='light';</script>"
         '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700;800&display=swap" rel="stylesheet">')
# logo: wave-on-axes mark. Header = line version T4 (teal outline, ink axes, teal wave); footer = T2 (deep teal tile, white axes, sea-teal wave).
def logo_mark(size=36, style='line', small=False):
    sw, ww = (8, 10) if small else (3.5, 5)
    ax = 'M22 74V22M22 74h52' if small else 'M20 76V20M20 76h58'
    wv = 'M26 54c7-18 14-18 21 0s14 18 21 0' if small else 'M22 54c7-16 14-16 21 0s14 16 21 0 9-11 12-8'
    if style == 'line':
        box, axc, wc = '<rect x="2" y="2" width="92" height="92" rx="21" fill="#FFFFFF" stroke="#0097A0" stroke-width="4"/>', '#231F20', '#0097A0'
    else:
        box, axc, wc = '<rect width="96" height="96" rx="22" fill="#00717A"/>', '#FFFFFF', '#8ECFD2'
    arrows = '' if small else f'<path d="M18 18l2-4 2 4M80 74l4 2-4 2" stroke="{axc}" stroke-width="2.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
    return (f'<svg class="lmark" width="{size}" height="{size}" viewBox="0 0 96 96" aria-hidden="true">{box}'
            f'<path d="{ax}" stroke="{axc}" stroke-width="{sw}" stroke-linecap="round" fill="none"/>{arrows}'
            f'<path d="{wv}" stroke="{wc}" stroke-width="{ww}" fill="none" stroke-linecap="round"/></svg>')


def wordmark(ink='#231F20', wave='#0097A0', sub='#00717A', cls=''):
    e = (f'<svg class="we" viewBox="0 0 62 54" aria-hidden="true"><path d="M7 30c8-22 16-22 24 0s16 22 24 0" stroke="{wave}" '
         f'stroke-width="11" fill="none" stroke-linecap="round"/></svg>')
    if cls == 'one':   # one line, for the header: "Curr∿nt Analysis · Saco Bay"
        i_dot = f'<span class="idot">ı<span style="background:{wave}"></span></span>'   # the i's dot is a teal data point
        return (f'<span class="wm one" aria-label="Current Analysis: Saco Bay"><span class="w1" style="color:{ink}">Curr{e}nt Analys{i_dot}s</span>'
                f'<span class="w3" style="color:{sub}">Saco Bay</span></span>')
    return (f'<span class="wm {cls}"><span class="w1" style="color:{ink}">Curr{e}nt</span>'
            f'<span class="w2" style="color:{sub}">ANALYSIS · SACO BAY</span></span>')


SITE_NAME = 'Current Analysis: Saco Bay'
FAVICON = ('<link rel="icon" href="data:image/svg+xml,' + logo_mark(64, 'line', small=True).replace('class="lmark" ', 'xmlns="http://www.w3.org/2000/svg" ')
           .replace(' aria-hidden="true"', '').replace('#', '%23').replace('"', "'") + '">')

NAV = [('stations', 'Stations', '#stations'), ('analyses', 'Analyses', 'analysis/'),
       ('teach', 'Teach with it', 'teach/'), ('about', 'About', 'about/')]
LIVE_URL = 'https://data.iceandclimate.org/'
STATIONS_MENU = [('363 Acre Woods', 'Weather station', 'une-363-woods', ['#0096D6']),
                 ('Biddeford Pool', 'Wave buoy, salt marsh, and Great Pond', 'biddeford-pool', ['#FFC425', '#2E9B80']),
                 ('Camp Ellis', 'Wave buoy, Fathom buoy, and jetty wave gauges', 'camp-ellis', ['#FFC425', '#F26649', '#B8417A']),
                 ('Goose Rocks Beach', 'Water quality', 'goose-rocks-beach', ['#F26649']),
                 ('Jordan Point', 'Water quality', 'jordan-point', ['#F26649']), ('Old Orchard Beach', 'Water-quality buoy and salt marsh', 'old-orchard-beach', ['#F26649', '#2E9B80']),
                 ('Ram Island', 'Weather station, wave radar, and seismometer', 'ram-island', ['#0096D6', '#675894', '#163E70']), ('Wood Island', 'Water quality', 'wood-island', ['#F26649'])]
ANALYSES_MENU = [('Connecting the Data', 'analysis/'), ('Compare the stations', 'compare/'), ('Once Upon a Tide', 'saco-bay/')]


def header(base='../', active=''):
    def href(k, h):
        if k == 'stations':
            return '#stations' if base == './' else base + '#stations'
        return base + h
    def item(k, t, h):
        a = f'<a href="{href(k, h)}"{" aria-current=page" if k == active else ""}>{t}</a>'
        if k == 'analyses':
            sub, cls = ''.join(f'<a href="{base}{u}">{n}</a>' for n, u in ANALYSES_MENU), 'ddm'
        elif k == 'stations':
            sub = (f'<a class="all" href="{href(k, h)}">All stations on the map</a>'
                   + ''.join(f'<a href="{base}{sl}/"><span class="sdots">{"".join(f"<i style=background:{c}></i>" for c in cs)}</span><span>{n}<small>{ins}</small></span></a>' for n, ins, sl, cs in STATIONS_MENU))
            cls = 'ddm st'
        else:
            return a
        return (f'<div class="navdd"><a href="{href(k, h)}" aria-haspopup="true"{" aria-current=page" if k == active else ""}>{t}<span class="dd" aria-hidden="true">▾</span></a>'
                f'<div class="{cls}" role="menu"><div class="ddb">{sub}</div></div></div>')
    links = ''.join(item(k, t, h) for k, t, h in NAV)
    links += f'<a class="live" href="{LIVE_URL}">Live readings on UNE Monitoring ↗</a>'
    return (f'<header class="site"><a class="brand" href="{base}" aria-label="{SITE_NAME}, home">{logo_mark(46)}{wordmark(cls='one')}</a>'
            f'<button class="navbtn" aria-expanded="false" aria-controls="mainnav" onclick="this.setAttribute(\'aria-expanded\',this.getAttribute(\'aria-expanded\')!==\'true\')">Menu</button>'
            f'<nav id="mainnav" aria-label="Main">{links}</nav></header>')


def footer(extra=''):
    return ('<footer class="site"><div class="fbrand">' + logo_mark(60, 'matte') + wordmark('#FFFFFF', '#8ECFD2', '#8ECFD2', 'st') + '</div>'
            '<div><b>Data</b><br>Monitoring network: <a href="mailto:wkochtitzky@une.edu">Dr. Will Kochtitzky</a>. '
            'Fathom buoy: <a href="mailto:pthibodeau1@une.edu">Dr. Tricia Thibodeau</a>. Both School of Marine and Environmental Programs, University of New England. Plus NOAA, USGS, and NWS.</div>'
            '<div><b>Analysis and website</b><br><a href="mailto:ekelting@une.edu">Dr. Emily Kelting</a>, School of Mathematics and Data Science, University of New England</div>'
            '<div><b>Using these data</b><br>Please credit the University of New England Marine and Environmental Monitoring program. '
            'To cite the full record, use its DOI on <a href="https://doi.org/10.5281/zenodo.25543061">Zenodo</a>.'
            f'{("<br>" + extra) if extra else ""}</div></footer>')


CSS = r"""
:root{--paper:#F6F5F0;--ink:#231F20;--ink2:#4E5E66;--muted:#5B6B73;--band:#0097A0;--deep:#00717A;
--bg:#F6F5F0;--card:#FFFFFF;--line:#E1E6E8;--grid:#E4E8E9;--accent:#163E70;--chip:#EEF1EF;--chip2:#B8DDF4;
--good:#2E9B80;--warnc:#F79026;--bad:#F26649;--warn:#FFF3D6;--warnline:#FFC425;--sel:#FFF6E3;--hero1:#163E70;--hero2:#0097A0;
--tint:#FDF2D4;--lab:#A07612;--acc:#FFC425}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.55 Figtree,system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}
a{color:inherit}
a:hover{opacity:.85}
h1,h2,h3,h4{font-family:Figtree,system-ui,sans-serif}
img{max-width:100%}
.skip{position:absolute;left:-999px}.skip:focus{left:12px;top:12px;background:#fff;padding:8px 12px;z-index:99}
/* header */
header.site{display:flex;align-items:center;gap:28px;padding:13px clamp(16px,3vw,40px);background:var(--paper);color:var(--ink);border-bottom:2px solid var(--ink);position:relative;z-index:20}
header.site a,footer.site a,.crumb a{color:inherit}
header.site .brand{font-size:clamp(16px,1.3vw,18px);text-decoration:none;font-weight:500}
header.site nav{margin-left:auto;display:flex;gap:clamp(14px,1.6vw,24px);font-weight:700;font-size:12.5px;letter-spacing:.08em;text-transform:uppercase}
header.site nav a{text-decoration:none;padding:4px 0;border-bottom:2px solid transparent}
header.site nav a[aria-current]{border-bottom-color:var(--ink)}
.navdd{position:relative;display:flex;align-items:center}.navdd .dd{font-size:10px;margin-left:5px;display:inline-block;transform:translateY(-1px)}
.navdd .ddm{display:none;position:absolute;top:100%;left:-14px;padding-top:10px;z-index:60}
.navdd .ddb{background:var(--paper);border:1.5px solid var(--ink);border-radius:12px;box-shadow:0 10px 26px rgba(0,0,0,.14);padding:6px;display:flex;flex-direction:column;gap:2px;min-width:230px}
.navdd .ddm a{display:flex;align-items:center;gap:10px;padding:9px 12px;border:0;border-radius:8px;text-transform:none;letter-spacing:0;font-size:15px;font-weight:700;white-space:nowrap;color:var(--ink)}
.navdd .ddm a:hover,.navdd .ddm a:focus-visible{background:#DDF0F1;color:#00626A;opacity:1;outline:0}
.navdd .ddm.st .ddb{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));min-width:0;width:min(800px,calc(100vw - 48px));padding:12px 14px;gap:4px 14px}.navdd .ddm.st{left:-150px}.navdd .ddm.st a{padding:10px 14px}
.navdd .ddm.st a.all{grid-column:1/-1;border-bottom:1px solid var(--line);border-radius:8px 8px 0 0;margin-bottom:2px}
.navdd .ddm.st a>span:last-child{flex:1;min-width:0;white-space:normal}.navdd .ddm.st a span.sdots{display:flex;flex-direction:row;align-items:center;gap:3px;width:40px;flex:none}.navdd .ddm.st a i{width:10px;height:10px;border-radius:50%;flex:none}
.navdd .ddm.st a span{display:flex;flex-direction:column;line-height:1.15}.navdd .ddm.st a small{font-weight:600;font-size:12px;color:#5B6B73}
.navdd .ddm.st a:hover small{color:#00626A}
.navdd:hover .ddm,.navdd:focus-within .ddm{display:block}
.navbtn{display:none;margin-left:auto;font:700 14px Figtree,sans-serif;letter-spacing:.08em;text-transform:uppercase;background:none;border:2px solid var(--ink);border-radius:999px;padding:6px 14px;color:var(--ink);cursor:pointer}
@media (max-width:900px){.navbtn{display:block}header.site nav{display:none;position:absolute;left:0;right:0;top:100%;flex-direction:column;gap:0;background:var(--paper);border-bottom:2px solid var(--ink);padding:6px 16px 12px}
 header.site nav a{padding:10px 0;border-bottom:1px solid var(--line)}.navbtn[aria-expanded="true"]+nav{display:flex}
 .navdd{display:block}.navdd .dd{display:none}.navdd .ddm{display:block;position:static;padding:0 0 0 16px}.navdd .ddm.st{display:none}.navdd .ddb{border:0;box-shadow:none;padding:0;background:none;min-width:0}.navdd .ddm a{font-size:15px;padding:9px 0;border-bottom:1px solid var(--line);border-radius:0}}
/* footer */
footer.site{display:grid;grid-template-columns:200px repeat(3,minmax(0,1fr));gap:20px 40px;align-items:start;padding:36px clamp(16px,3vw,40px);background:var(--ink);color:#C9C6BE;font-size:14px;line-height:1.5}
footer.site b{color:#FFFFFF}footer.site a{color:#C9C6BE}
footer.site .fbrand{display:flex;flex-direction:column;align-items:center;gap:10px}
@media (max-width:900px){footer.site{grid-template-columns:1fr}footer.site .fbrand{flex-direction:row;align-items:center;gap:14px}footer.site .fbrand .wm{align-items:flex-start;text-align:left}}
.wm{display:inline-flex;flex-direction:column;gap:3px;line-height:1}.wm .w1{font-weight:800;font-size:21px;letter-spacing:-.02em;white-space:nowrap}
.wm .we{display:inline-block;width:.6em;height:.52em;margin:0 1px;vertical-align:baseline}.wm .w2{font-weight:600;font-size:8.5px;letter-spacing:.18em;white-space:nowrap}
.idot{position:relative;display:inline-block}.idot span{position:absolute;left:50%;top:.06em;width:.21em;height:.21em;margin-left:-.105em;border-radius:50%}
.wm.one{flex-direction:row;align-items:baseline;gap:7px}.wm.one .w1{font-size:clamp(21px,1.9vw,27px)}.wm.one .w3{font-weight:600;font-size:clamp(16px,1.4vw,20px);white-space:nowrap}
@media (max-width:1100px){.wm.one .w3{display:none}}.wm.st{align-items:center}.wm.st .w1{font-size:26px}.wm.st .w2{font-size:10.5px}
header.site .brand{display:flex;align-items:center;gap:10px}header.site .lmark{flex:none}
header.site nav a.live{background:#0097A0;color:#fff;border-radius:999px;padding:7px 14px;border:0;letter-spacing:.03em}header.site nav{align-items:center}
@media (max-width:900px){header.site nav{align-items:stretch;text-align:left}header.site nav a.live{align-self:flex-start;margin-top:8px}.navdd>a{display:block}.navdd .ddm a{display:block;padding-left:0}}
@media (max-width:520px){header.site .wm{display:none}}
.gen{font-size:13px;color:var(--muted)}
/* layout */
.pad{padding-left:clamp(16px,3vw,40px);padding-right:clamp(16px,3vw,40px)}
.inner{max-width:1180px;margin:0 auto}
.dots{background-color:var(--paper);background-image:radial-gradient(rgba(35,31,32,.13) 1px,transparent 1.2px);background-size:9px 9px}
.bandhead{display:flex;align-items:baseline;flex-wrap:wrap;gap:8px 18px;border-bottom:3px solid currentColor;padding-bottom:10px;margin-bottom:18px}
.bandhead h2{margin:0;font-weight:800;font-size:clamp(24px,2.1vw,32px);line-height:1;letter-spacing:-.01em}
.bandhead .sub{font-size:15px}
.bandhead .r{margin-left:auto;font-weight:700;display:flex;gap:14px;flex-wrap:wrap}
.lab{font-weight:700;font-size:12px;letter-spacing:.12em;text-transform:uppercase}
.lab .sep{opacity:.5}
/* station hero */
.crumb{font-size:15px;color:var(--muted);margin-bottom:18px}.crumb a{text-decoration:none}
.shero{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr);gap:32px;align-items:start}
@media (max-width:900px){.shero{grid-template-columns:1fr;gap:24px}}
.photo{position:relative;border-radius:16px;overflow:hidden;aspect-ratio:4/3;background:var(--tint)}
.photo>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.photo .rings{position:absolute;top:12px;left:12px;display:flex;gap:7px}
.photo.drawing{display:flex;align-items:center;justify-content:center;padding:18px}
.photo.drawing>img{position:static;width:auto;height:100%;max-height:100%;object-fit:contain;border-radius:12px;box-shadow:0 6px 18px rgba(0,0,0,.12)}
.shero h1{margin:4px 0 8px;font-weight:800;font-size:clamp(30px,2.9vw,42px);line-height:1;letter-spacing:-.02em}
.intro{font-size:15.5px;color:var(--ink2);margin:0}
.pills{display:flex;gap:8px;margin:14px 0 14px;flex-wrap:wrap;align-items:center}
.pill{font-weight:700;font-size:13px;padding:4px 11px;border-radius:999px;text-decoration:none;color:var(--ink);background:var(--tint);display:inline-block}
.pills a.pill{background:var(--bandc,var(--tint))}
.pill.live{background:#A7CE3F}.pill.stale{background:var(--warnc)}.pill.off{background:#D9DEE0}
.pill.dl{background:transparent;border:2px solid currentColor;padding:4px 12px}
/* instruments at the same place */
.sibs{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:2px 0 12px}
.sibl{font-weight:700;font-size:11.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-right:4px}
.sib{display:inline-flex;align-items:center;gap:6px;font-weight:700;font-size:13.5px;padding:3px 12px 3px 3px;border-radius:999px;background:#fff;color:var(--ink);text-decoration:none;border:1.5px solid var(--line)}
.sib:hover{border-color:var(--ink);opacity:1}.sib.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.photo .rings a{display:block;border-radius:50%}
.iph{margin:0}.iph figcaption{font-size:13px;color:var(--muted);margin:8px 2px 0;line-height:1.4}
.iph .all{text-decoration:underline;cursor:pointer;color:var(--ink2)}
.pmos{display:grid;gap:6px;background:transparent}
.pmos.n2{grid-template-columns:2fr 1fr}.pmos.n3{grid-template-columns:2fr 1fr;grid-template-rows:1fr 1fr}
.pmos .pt{position:relative;padding:0;border:0;margin:0;overflow:hidden;cursor:zoom-in;background:var(--tint);min-height:0;border-radius:0}
.pmos .pt img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;transition:transform .35s}
.pmos .pt:hover img{transform:scale(1.03)}
.pmos.n3 .pt:first-child{grid-row:1/3}.pmos.n1 .pt{grid-column:1/-1}
.pmos .more{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;background:rgba(10,30,40,.5);color:#fff;font:800 clamp(15px,1.6vw,22px) Figtree,sans-serif}
.pview{position:fixed;inset:0;z-index:999;background:rgba(10,20,28,.92);display:flex;align-items:center;justify-content:center;gap:12px;padding:20px}
.pview[hidden]{display:none}
.pview figure{margin:0;max-width:min(1200px,86vw);display:flex;flex-direction:column;align-items:center}
.pview img{max-width:100%;max-height:82vh;border-radius:10px;box-shadow:0 10px 40px rgba(0,0,0,.5)}
.pview figcaption{color:#E8EEF0;font-size:14px;margin-top:10px;text-align:center}
.pview button{background:rgba(255,255,255,.12);color:#fff;border:0;border-radius:50%;width:46px;height:46px;font-size:28px;line-height:1;cursor:pointer;flex:none}
.pview button:hover{background:rgba(255,255,255,.25)}.pview .x{position:absolute;top:16px;right:16px}
@media (max-width:600px){.pview .pv{position:absolute;bottom:18px}.pview .p{left:30%}.pview .n{right:30%}}
/* reading tiles */
.grid{display:grid;gap:12px}
.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}
@media (min-width:1200px){.shero .tiles.n3,.shero .tiles.n5,.shero .tiles.n6{grid-template-columns:repeat(3,minmax(0,1fr))}}
.tile{background:var(--tint);border-radius:12px;padding:12px 14px;border:0;min-width:0}
.tile .t-emoji{display:none}
.tile .t-value{font-weight:800;font-size:clamp(19px,1.5vw,24px);line-height:1.05;letter-spacing:-.01em;order:-1}
.tile .t-label{font-weight:700;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--lab);margin-top:6px}
.tile .t-sub{font-size:12.5px;color:var(--muted);margin-top:3px}
.tile{display:flex;flex-direction:column}
.tile .arrow{display:inline-block;font-size:.8em}
.tile .info,.tile button.i,.tile .ti{display:none}
.tiles.season .tile{background:var(--tint)}
.latest{display:none}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.chip{background:var(--chip);border-radius:999px;padding:3px 10px;font-size:13px;color:var(--ink2)}
.banner{background:#FDE9D2;border-left:4px solid #F79026;border-radius:10px;padding:10px 14px;margin-top:16px;color:var(--ink)}
/* units control */
.seggrp{display:inline-flex;align-items:center;gap:8px}
.seglbl{font-size:12px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.segctl{position:relative;display:inline-flex;background:var(--chip);border-radius:999px;padding:3px}
.segctl button{position:relative;z-index:1;background:none;border:0;color:var(--ink);font:600 14px Figtree,sans-serif;padding:4px 14px;border-radius:999px;cursor:pointer;opacity:.75}
.segctl button[aria-pressed="true"]{opacity:1}
.segctl .knob{position:absolute;z-index:0;top:3px;bottom:3px;border-radius:999px;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.2);transition:left .25s,width .25s}
.themectl{display:none!important}
/* the data band */
.databand{background:var(--bandc,var(--band));color:var(--ink);padding-top:44px;padding-bottom:52px}
.databand .bandhead a{color:var(--ink)}
.databand .tabbar button{background:rgba(35,31,32,.09);color:var(--ink)}
.databand .tabbar button[aria-selected="true"]{background:var(--ink);color:#fff}
.databand .tabbar button:focus-visible{outline-color:var(--ink)}
.databand .panel{background:#FFFFFF}
.databand.dark{color:#fff}.databand.dark .bandhead a{color:#fff}.databand.dark .bandhead .sub{color:rgba(255,255,255,.85)}.databand.dark .tabbar button{background:rgba(255,255,255,.16);color:#fff}.databand.dark .tabbar button[aria-selected="true"]{background:#fff;color:var(--ink)}.databand.dark .tabbar button:focus-visible{outline-color:#fff}.databand.dark .tabhelp{opacity:.9!important}.databand.dark .panel{color:var(--ink)}.databand.dark .dlmenu .dlist a{color:var(--ink)}
.tabbar{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:18px}
.tabbar button{cursor:pointer;font:700 13.5px Figtree,sans-serif;padding:7px 14px;border-radius:999px;border:0;background:rgba(255,255,255,.18);color:#fff}
.tabbar button[aria-selected="true"]{background:var(--acc,#FFC425);color:var(--ink)}
.tabbar button:focus-visible{outline:3px solid #fff;outline-offset:2px}
.tabset{position:relative}
.tabpanel{display:block}
.tabpanel:not(.on){position:absolute;left:0;right:0;top:0;visibility:hidden;height:0;overflow:hidden;pointer-events:none}
.panels{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;align-items:start}
@media (max-width:900px){.panels{grid-template-columns:1fr}}
.panel{background:var(--paper);color:var(--ink);border-radius:14px;padding:16px 18px 14px;min-width:0}
.panel.wide{grid-column:1/-1}
.panel h3{margin:0;font-weight:800;font-size:17px;line-height:1.2}
.panel .lede{font-size:13.5px;color:var(--ink2);margin:4px 0 12px}
.panel .tile{background:var(--tint)}
.panel .tiles{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.panel .tile .t-value{font-size:21px}
.chart{width:100%;min-height:260px}
.card{background:transparent}
.says{font-size:15px;line-height:1.5;color:#33434B;background:var(--tint);border-radius:12px;padding:14px 16px}
.insights{display:grid;gap:10px;grid-template-columns:1fr}
.insight{display:block;background:var(--tint);border-radius:12px;padding:12px 16px;border:0}
.insight .i-emoji{display:none}
.insight h4{margin:0 0 2px;font-size:15px}.insight p{margin:0;font-size:14px;color:#33434B}
.empty{color:var(--muted);font-size:15px}
/* tables */
.tablewrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
th{color:var(--ink2);font-weight:700;font-size:13px}
tr.hidden{display:none}
.more-btn{margin-top:10px;background:var(--chip);color:var(--ink);border:0;border-radius:999px;padding:6px 14px;cursor:pointer;font:600 14px Figtree,sans-serif}
/* maps and their tools */
.maptools{display:flex;gap:6px;flex-wrap:wrap;padding:0 0 10px;align-items:center}
.maptools .sp{flex:1}
.seg{background:var(--chip);color:var(--ink);border:0;border-radius:999px;padding:5px 12px;cursor:pointer;font:600 13px Figtree,sans-serif}
.seg[aria-pressed="true"]{background:var(--ink);color:#fff}
.kv{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-bottom:1px solid var(--line);font-size:15px}
.kv:last-child{border-bottom:0}.kv span{color:var(--ink2)}.kv b{text-align:right}
.rcards{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}.rcard{background:var(--paper,#F6F5F0);border-radius:12px;padding:12px 14px}.rk{font-size:11.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--lab,#00669A)}.rv{font-size:26px;font-weight:800;margin:4px 0 0;line-height:1.15}.rd{font-size:13px;color:var(--ink2);margin-bottom:6px}.rr{display:flex;justify-content:space-between;gap:8px;font-size:13px;padding:5px 0;border-top:1px solid var(--line)}.rr span{color:var(--ink2)}.rcard.flip{background:none;padding:0;perspective:1100px;cursor:pointer;outline-offset:3px}.flip .rin{display:grid;height:100%;transition:transform .55s cubic-bezier(.3,.7,.3,1);transform-style:preserve-3d}.flip .rf,.flip .rb{grid-area:1/1;background:var(--paper,#F6F5F0);border-radius:12px;padding:12px 14px;-webkit-backface-visibility:hidden;backface-visibility:hidden;display:flex;flex-direction:column}.flip .rb{transform:rotateY(180deg)}.flip.on .rin{transform:rotateY(180deg)}.rwhy{margin-top:auto;padding-top:8px;align-self:flex-start;font-size:12.5px;font-weight:700;color:var(--lab,#00669A)}.rwl{margin:6px 0 0;padding-left:15px;font-size:12.5px;line-height:1.4}.rwl li{margin:0 0 4px}.rsrc{font-size:11px;color:var(--ink2);margin:4px 0 0;line-height:1.35}@media (prefers-reduced-motion:reduce){.flip .rin{transition:none}}.rmore{margin-top:12px}.rmore summary{cursor:pointer;display:inline-block;background:var(--tint,#EAE9E4);border-radius:999px;padding:6px 13px;font-weight:700;font-size:13px;margin-bottom:10px}.panel .mpick{margin-top:18px}.mpills-b{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}.mpills-b button{font:inherit;font-size:13px;font-weight:700;border:0;border-radius:999px;padding:6px 13px;background:#EAE9E4;color:var(--ink);cursor:pointer}.mpills-b button[aria-pressed="true"]{background:var(--ink);color:#fff}.mblock{display:none}.mblock.on{display:block}.mrow{display:grid;grid-template-columns:86px 104px minmax(0,1fr) minmax(170px,auto);gap:14px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line);font-size:14px}.mm{font-weight:700}.md{color:var(--ink2);font-size:13px;white-space:nowrap}.mt{text-align:right}.mt small{color:var(--ink2);font-size:12.5px}.mbar{position:relative;height:14px}.mbar i{position:absolute;top:4px;height:6px;border-radius:3px;background:var(--acc,#F26649);opacity:.35}.mbar i.tot{opacity:.8}.mbar b{position:absolute;top:0;width:14px;height:14px;margin-left:-7px;border-radius:50%;background:var(--acc,#F26649);box-shadow:0 0 0 2px #fff}.mnote{font-size:12.5px;color:var(--ink2);margin:8px 0 0}.mrow.mc{position:relative;grid-template-columns:96px minmax(0,1fr) 84px;cursor:default}.mrow.mc .mt{text-align:right}.mrow.mc .mt.mhi{text-align:left}.mrow.mc .mtip{display:none;position:absolute;left:96px;bottom:calc(100% - 4px);z-index:4;background:var(--ink);color:#fff;font-size:12.5px;font-weight:600;padding:5px 11px;border-radius:999px;white-space:nowrap;pointer-events:none}.mrow.mc .mtip *{color:#fff}.mrow.mc.open .mtip,.mrow.mc:focus-visible .mtip{display:block}@media (hover:hover){.mrow.mc:hover .mtip{display:block}.mrow.mc:hover{background:rgba(35,31,32,.03)}}@media (max-width:640px){.mrow.mc{grid-template-columns:68px minmax(0,1fr) 60px;gap:8px}.mrow.mc .mm,.mrow.mc .mt{white-space:nowrap}.mrow.mc .md{display:none}.mrow.mc .mt{grid-column:auto}.mrow.mc .mtip{left:0}.mrow.mc .mm{font-size:13px}}.mbar.mg{height:16px}.mbar i.g{top:5px;height:6px;opacity:1;border-radius:0}.mbar.mg b{top:0;width:16px;height:16px;margin-left:-8px;background:var(--ink);box-shadow:0 0 0 2.5px #fff,0 1px 3px rgba(35,31,32,.35)}.mkeyb{display:flex;gap:8px 18px;flex-wrap:wrap;align-items:center;justify-content:center;width:fit-content;max-width:100%;margin:4px auto 12px;padding:8px 16px;background:var(--paper,#F6F5F0);border:1px solid var(--line);border-radius:10px;font-size:12.5px;font-weight:600}.mkeyb .gr{display:inline-block;width:150px;height:8px;border-radius:4px}.mkeyb .dt{display:inline-block;width:12px;height:12px;border-radius:50%;vertical-align:-1px;margin-right:5px;border:2px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.18)}.mscale{border-bottom:0;padding-bottom:2px}.mscale .mm{font-weight:600;color:var(--ink2);font-size:13px}.mstrip{display:block}.mstrip>span{display:block;height:6px;border-radius:3px}.mscale .mlo{text-align:right;font-size:12.5px;font-weight:400;color:var(--ink2)}.mscale .mhi{text-align:left;font-size:12.5px;color:var(--ink2)}@media (max-width:640px){.mrow{grid-template-columns:70px minmax(0,1fr);gap:4px 10px}.md{display:none}.mt{grid-column:1/-1;text-align:left}}
.kv.kvm{flex-direction:column;gap:8px;align-items:stretch}.mpills{display:flex;flex-wrap:wrap;gap:6px}.kv span.mpill{background:#EAE9E4;color:var(--ink);font-weight:600;font-size:13px;line-height:1;padding:6px 11px;border-radius:999px;white-space:nowrap}
.mapcard{display:flex;flex-direction:column}
.t-sub{color:var(--muted);font-size:13px}
.tidebox{margin-top:14px;padding-top:12px;border-top:1px solid var(--line)}.tidebox h3{font-size:18px;margin:0 0 6px}
.tidechart{min-height:250px}.tide-next{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:14px;color:var(--ink2)}.tide-next b{color:var(--ink)}
/* about */
.about{padding-top:44px;padding-bottom:52px}
.aboutgrid{display:grid;grid-template-columns:340px minmax(0,1fr);gap:48px;align-items:center}
@media (max-width:900px){.aboutgrid{grid-template-columns:1fr}.aboutgrid .drawcard{max-width:360px}}
.drawcard{border-radius:12px;overflow:hidden;box-shadow:0 6px 18px rgba(0,0,0,.12);background:#fff}
.drawcard img,.drawcard svg{display:block;width:100%;height:auto}
.about h2{margin:0 0 12px;font-weight:800;font-size:clamp(24px,2.1vw,32px);line-height:1}
.about .tabbar button{background:rgba(35,31,32,.08);color:var(--ink)}
.about .tabbar button[aria-selected="true"]{background:var(--acc-bg,var(--acc,#FFC425));color:#fff}
.about .tabpanel{font-size:15px;line-height:1.6;color:#33434B;max-width:820px}
.about .tabpanel p{margin:0 0 12px}
.about ul{padding-left:20px;margin:0 0 12px}.about li{margin:6px 0}
.gloss{display:grid;grid-template-columns:220px minmax(0,1fr);gap:4px 16px;padding:12px 0;border-bottom:1px solid var(--line)}
.gloss b{color:var(--ink)}.gloss p{margin:0 0 4px;font-size:15.5px}
@media (max-width:640px){.gloss{grid-template-columns:1fr}}
.health{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-top:8px}
.hl{position:relative;background:var(--tint);border-radius:14px;padding:14px 16px;cursor:default}
.hl .v{font-weight:800;font-size:21px;color:var(--ink)}
.hl .st{font-weight:700;font-size:13px;background:#BFEBD6;color:var(--ink);padding:3px 10px;border-radius:999px;margin-left:10px;vertical-align:middle}
.hl .st.w{background:#FFE3A3}.hl .st.b{background:#FFC9C0}
.hl .what{font-size:14px;color:var(--ink2);margin-top:2px}
.hl .what u{text-decoration:underline dotted}
.hl .hist{display:none;position:absolute;left:0;right:0;top:calc(100% + 8px);z-index:5;background:var(--paper);border-radius:12px;padding:10px 12px;box-shadow:0 10px 26px rgba(0,0,0,.18)}
.hl.open .hist,.hl:focus-visible .hist{display:block}@media (hover:hover){.hl:hover .hist{display:block}}.hl .tap{display:none}@media (hover:none){.hl .tap{display:inline}.hl .hov{display:none}}
/* nearby / station cards */
.nearband{background:var(--deep);color:var(--paper);padding-top:44px;padding-bottom:52px}
.cards3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px;align-items:stretch}
@media (max-width:900px){.cards3{grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}}
@media (max-width:600px){.cards3{grid-template-columns:1fr}}
.scard{text-decoration:none;color:var(--ink);display:flex;flex-direction:column;gap:8px;background:var(--paper);padding:10px 10px 16px;border-radius:16px}
.scard .ph{position:relative;aspect-ratio:4/3;overflow:hidden;border-radius:10px;background:var(--tint)}
.scard .ph>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.scard .ph.drawing{display:flex;align-items:center;justify-content:center}
.scard .ph.drawing>img{position:static;height:92%;width:auto;border-radius:8px}
.scard .rings{position:absolute;top:8px;left:8px;display:flex;gap:5px}.scard .rings svg{width:34px;height:34px}
.scard .val{position:absolute;right:8px;bottom:8px;background:var(--paper);color:var(--ink);padding:4px 11px 5px;border-radius:999px;font-weight:800;font-size:17px;line-height:1}
.scard .val small{font-weight:600;font-size:12.5px;margin-left:6px;color:var(--ink2)}
.scard .val:empty{display:none}
.scard .val.old{background:rgba(246,245,240,.82)}
.scard .txt{padding:4px 6px 0;display:flex;flex-direction:column;gap:5px}
.scard .nm{font-weight:800;font-size:18px;letter-spacing:-.01em;line-height:1.15}
.scard .dt,.scard .lab,.scard .nm{white-space:nowrap;overflow:hidden}
.scard .dt{font-size:13.5px;color:var(--ink2)}
/* home: four across */
.cards4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:18px;align-items:stretch}
@media (max-width:1000px){.cards4{grid-template-columns:repeat(2,minmax(0,1fr))}}
/* download menu */
.dlmenu{position:relative;background:none!important;border:0!important;padding:0!important;margin:0!important}
.dlmenu summary{list-style:none;cursor:pointer;font-weight:700;font-size:14.5px;border:2px solid currentColor;border-radius:999px;padding:5px 14px}
.dlmenu summary::-webkit-details-marker{display:none}
.dlmenu summary::after{content:" ▾"}
.dlmenu[open] summary::after{content:" ▴"}
.dlmenu .dlist{position:absolute;right:0;top:calc(100% + 6px);z-index:30;background:var(--paper);color:var(--ink);border-radius:12px;box-shadow:0 10px 26px rgba(0,0,0,.2);padding:6px;min-width:240px;display:flex;flex-direction:column}
.dlmenu .dlist a,.dlmenu .dlist .chip{display:block;color:var(--ink)!important;background:none!important;border:0!important;text-decoration:none!important;font-weight:600;font-size:14.5px;padding:8px 12px!important;border-radius:8px;white-space:nowrap}
.dlmenu .dlist a:hover{background:var(--chip)!important;opacity:1}
/* full-window sections: each band is at least one window tall, so bands line up with the screen (no snapping) */
@media (min-width:761px) and (min-height:560px){
 .screen,.databand,.about,.nearband{display:flex;flex-direction:column;justify-content:center}
 .screen1{min-height:min(calc(100vh - var(--hh,58px)),860px);min-height:min(calc(100svh - var(--hh,58px)),860px);display:flex;flex-direction:column;justify-content:center}
 .screen>.inner,.screen1>.inner,.databand>.inner,.about>.inner,.nearband>.inner{width:100%}
 .databand{justify-content:flex-start}
}
/* big monitors: use more of the width instead of a narrow column in a sea of white */
@media (min-width:1600px){html .inner,html .wrap{max-width:1440px}html .pg{max-width:1320px}}
@media (min-width:2100px){html .inner,html .wrap{max-width:1720px}html .pg{max-width:1560px}}
/* carousels on phones */
.car{position:relative}
.carnav{display:none;align-items:center;justify-content:center;gap:16px;margin-top:14px}
.carnav button{width:44px;height:44px;border-radius:50%;border:0;background:var(--paper);color:var(--ink);font:800 22px Figtree,sans-serif;cursor:pointer}
.carnav button:disabled{opacity:.3;cursor:default}
.carnav .cd{display:flex;gap:7px}.carnav .cd i{width:8px;height:8px;border-radius:50%;background:currentColor;opacity:.35}.carnav .cd i.on{opacity:1}
@media (max-width:600px){.car .cards4,.car .cards3,.car .instr,.car .fgrid{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;gap:14px;scrollbar-width:none}
 .car .cards4::-webkit-scrollbar,.car .cards3::-webkit-scrollbar,.car .instr::-webkit-scrollbar,.car .fgrid::-webkit-scrollbar{display:none}
 .car .cards4>*,.car .cards3>*,.car .instr>*,.car .fgrid>*{flex:0 0 100%;scroll-snap-align:center}
 .car .carnav{display:flex}}
details{margin-top:10px}summary{cursor:pointer;font-weight:700}
code{background:var(--chip);padding:1px 5px;border-radius:5px;overflow-wrap:anywhere;word-break:break-word}
dl{display:grid;grid-template-columns:max-content 1fr;gap:6px 14px;font-size:15px}dt{font-weight:700}dd{margin:0;color:var(--ink2)}
@media (max-width:560px){dl{grid-template-columns:1fr}}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
"""

# tab bars (data band and "About" both use this) and phone carousels
JS = r"""
// phones: a tapped chart's hover label stays up, so a tap outside the chart (or a scroll) closes it
(function(){ function close(except){ if(!window.Plotly||!Plotly.Fx) return; document.querySelectorAll('.js-plotly-plot').forEach(function(g){ if(g!==except){ try{ Plotly.Fx.unhover(g); }catch(e){} } }); }
  document.addEventListener('touchstart',function(e){ close(e.target.closest && e.target.closest('.js-plotly-plot')); },{passive:true});
  var st; window.addEventListener('scroll',function(){ clearTimeout(st); st=setTimeout(function(){ if(matchMedia('(hover: none)').matches) close(null); },120); },{passive:true}); })();
document.addEventListener('click',function(e){var b=e.target.closest('.mpills-b button');if(!b)return;var w=b.closest('.mpick');
  w.querySelectorAll(':scope > .mpills-b button').forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});
  w.querySelectorAll(':scope > .mblock').forEach(function(x){x.classList.toggle('on',x.dataset.m===b.dataset.m)});setTimeout(function(){window.dispatchEvent(new Event('resize'))},30);});
(function(){
  function show(set, btn){
    set.querySelectorAll(':scope > .tabbar button').forEach(b=>b.setAttribute('aria-selected', b===btn));
    set.querySelectorAll(':scope > .tabpanels > .tabpanel').forEach(p=>p.classList.toggle('on', p.id===btn.getAttribute('aria-controls')));
    try{ history.replaceState(null,'','#'+btn.dataset.tab); }catch(e){}
    setTimeout(()=>{ window.dispatchEvent(new Event('resize'));
      if (window.Plotly) document.querySelectorAll('#'+btn.getAttribute('aria-controls')+' .js-plotly-plot').forEach(el=>{ try{Plotly.Plots.resize(el);}catch(e){} }); }, 30);
  }
  document.querySelectorAll('.tabset').forEach(set=>{
    const btns=[...set.querySelectorAll(':scope > .tabbar button')];
    btns.forEach((b,i)=>{ b.onclick=()=>show(set,b);
      b.onkeydown=e=>{ const k=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0; if(k){ e.preventDefault(); const n=btns[(i+k+btns.length)%btns.length]; n.focus(); show(set,n);} }; });
    const want=location.hash.slice(1), hit=btns.find(b=>b.dataset.tab===want);
    if (hit) show(set,hit);
  });
  // #g-<title of a graphic> opens the tab that holds it and scrolls to it
  function toGraphic(){ const want=decodeURIComponent(location.hash.slice(1)); if(want.indexOf('g-')!==0) return;
    const sl=t=>'g-'+t.toLowerCase().replace(/[\u2019']/g,'').replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
    const h=[...document.querySelectorAll('h3')].find(x=>sl(x.textContent)===want); if(!h) return;
    for(let p=h.closest('.tabpanel');p;p=p.parentElement.closest('.tabpanel')){ const b=document.querySelector('[aria-controls="'+p.id+'"]'); if(b) show(b.closest('.tabset'),b); }
    try{ history.replaceState(null,'','#'+want); }catch(e){}
    const box=h.closest('.panel')||h; box.style.scrollMarginTop='84px';
    [80,500,1200].forEach(ms=>setTimeout(()=>{ const y=box.getBoundingClientRect().top; if(ms===80||Math.abs(y-84)>60) box.scrollIntoView({block:'start'}); },ms)); }
  toGraphic(); addEventListener('hashchange',toGraphic);
  document.querySelectorAll('.car').forEach(c=>{
    const track=c.querySelector('.cards4,.cards3,.instr,.fgrid'), prev=c.querySelector('.carnav .p'), next=c.querySelector('.carnav .n'), dots=c.querySelector('.carnav .cd');
    if(!track||!prev) return; const n=track.children.length; dots.innerHTML='<i></i>'.repeat(n);
    const idx=()=>Math.round(track.scrollLeft/Math.max(1,track.clientWidth));
    const sync=()=>{ const i=idx(); prev.disabled=i<=0; next.disabled=i>=n-1; [...dots.children].forEach((d,k)=>d.classList.toggle('on',k===i)); };
    prev.onclick=()=>track.scrollBy({left:-track.clientWidth,behavior:'smooth'}); next.onclick=()=>track.scrollBy({left:track.clientWidth,behavior:'smooth'});
    track.addEventListener('scroll',()=>requestAnimationFrame(sync)); sync();
  });
  document.querySelectorAll('.hl').forEach(h=>{ h.tabIndex=0;
    h.onclick=e=>{ e.stopPropagation(); const o=!h.classList.contains('open');
      document.querySelectorAll('.hl.open').forEach(x=>x.classList.remove('open')); h.classList.toggle('open',o); if(!o) h.blur(); }; });
  document.addEventListener('click',()=>document.querySelectorAll('.hl.open').forEach(x=>{ x.classList.remove('open'); x.blur(); }));
  document.querySelectorAll('.rcard.flip').forEach(c=>{ const f=()=>{ const on=c.classList.toggle('on'); c.setAttribute('aria-pressed',on);
      c.querySelector('.rb').setAttribute('aria-hidden',!on); c.querySelector('.rf').setAttribute('aria-hidden',on); };
    c.addEventListener('click',e=>{ if(e.target.closest('a')) return; f(); });
    c.addEventListener('keydown',e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); f(); } }); });
  document.addEventListener('click',e=>{ const r=e.target.closest('.mrow.mc:not(.mscale)');
    document.querySelectorAll('.mrow.mc.open').forEach(x=>{ if(x!==r) x.classList.remove('open'); }); if(r) r.classList.toggle('open'); });
  addEventListener('scroll',()=>document.querySelectorAll('.mrow.mc.open').forEach(x=>x.classList.remove('open')),{passive:true});
  addEventListener('scroll',()=>document.querySelectorAll('.hl.open').forEach(x=>x.classList.remove('open')),{passive:true});
  document.addEventListener('keydown',e=>{ if(e.key==='Escape') document.querySelectorAll('.hl.open').forEach(x=>{ x.classList.remove('open'); x.blur(); }); });
  // station cards: description, type label and name each stay on one line; the text shrinks (the same for every card in a row of cards)
  function fitCards(){
    document.querySelectorAll('.cards3,.cards4').forEach(grid=>{
      for(const sel of ['.dt','.lab','.nm']){
        const els=[...grid.querySelectorAll('.scard '+sel)]; if(!els.length) continue;
        els.forEach(e=>e.style.fontSize='');
        const base=parseFloat(getComputedStyle(els[0]).fontSize); let size=base;
        const over=()=>els.some(e=>e.scrollWidth>e.clientWidth+1);
        while(over() && size>9.5){ size-=.5; els.forEach(e=>e.style.fontSize=size+'px'); }
      }
    });
  }
  fitCards(); addEventListener('resize', fitCards); if(document.fonts) document.fonts.ready.then(fitCards);
  window.fitCards=fitCards;
  const hd=document.querySelector('header.site'), setH=()=>hd&&document.documentElement.style.setProperty('--hh', hd.offsetHeight+'px');
  setH(); addEventListener('resize', setH);
})();
// station photos: any tile opens a full-size viewer with every photo (arrows, swipe, Esc)
(function(){
  var box=document.querySelector('.pmos'); if(!box) return;
  var P=JSON.parse(box.dataset.photos), i=0, v=document.createElement('div');
  v.className='pview'; v.hidden=true; v.setAttribute('role','dialog'); v.setAttribute('aria-modal','true'); v.setAttribute('aria-label','Station photos');
  v.innerHTML='<button class="x" aria-label="Close">×</button><button class="pv p" aria-label="Previous photo">‹</button><figure><img alt=""><figcaption></figcaption></figure><button class="pv n" aria-label="Next photo">›</button>';
  document.body.appendChild(v);
  var img=v.querySelector('img'), cap=v.querySelector('figcaption');
  function show(k){ i=(k+P.length)%P.length; img.src=P[i][0]; img.alt=P[i][1]; cap.textContent=P[i][1]+'  ·  '+(i+1)+' of '+P.length; }
  function open(k){ show(k); v.hidden=false; document.body.style.overflow='hidden'; v.querySelector('.x').focus(); }
  function close(){ v.hidden=true; document.body.style.overflow=''; }
  box.querySelectorAll('.pt').forEach(function(b){ b.addEventListener('click',function(){ open(+b.dataset.i); }); });
  var all=document.querySelector('.iph .all'); if(all){ all.addEventListener('click',function(){ open(0); }); }
  v.querySelector('.x').onclick=close; v.querySelector('.p').onclick=function(){show(i-1)}; v.querySelector('.n').onclick=function(){show(i+1)};
  v.addEventListener('click',function(e){ if(e.target===v) close(); });
  document.addEventListener('keydown',function(e){ if(v.hidden) return; if(e.key==='Escape') close(); if(e.key==='ArrowLeft') show(i-1); if(e.key==='ArrowRight') show(i+1); });
  var x0=null; v.addEventListener('touchstart',function(e){x0=e.touches[0].clientX},{passive:true});
  v.addEventListener('touchend',function(e){ if(x0===null) return; var dx=e.changedTouches[0].clientX-x0; if(Math.abs(dx)>40) show(i+(dx<0?1:-1)); x0=null; });
  if(P.length<2) v.querySelectorAll('.pv').forEach(function(b){b.hidden=true});
})();
"""

# fills the reading pill on every station card from that station's latest.json
LIVE_JS = r"""
(function(){
  const fin=v=>v!==null&&v!==undefined&&isFinite(v);
  let si=false; try{ si=(localStorage.getItem('une-units')==='metric'); }catch(e){}
  const COMP=['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];
  const fmt={len:v=>si?v.toFixed(2)+' m':(v*3.28084).toFixed(1)+' ft', temp:v=>si?v.toFixed(1)+'°C':(v*9/5+32).toFixed(1)+'°F',
    psu:v=>v.toFixed(1)+' PSU', do:v=>v.toFixed(1)+' mg/L', count:v=>v.toFixed(0),
    wind:(v,n)=>(si?v.toFixed(1)+' m/s':(v*2.23694).toFixed(0)+' mph')+(fin(n.wind_dir)?' '+COMP[Math.round(((n.wind_dir%360)+360)%360/22.5)%16]:'')};
  document.querySelectorAll('[data-live]').forEach(async el=>{
    const [slug,key,kind,base]=el.dataset.live.split('|');
    try{ const r=await fetch(base+slug+'/data/latest.json?t='+Math.floor(Date.now()/300000),{cache:'no-store'}); if(!r.ok) return;
      const d=await r.json(), n=d.now||{}, v=n[key]; if(!fin(v)) return;
      const old = Date.now()-Date.parse(d.last_obs) > 6*36e5;         // older than 6 h: say when it was measured
      const when = old ? ' · '+new Date(d.last_obs).toLocaleDateString([], {month:'short', day:'numeric'}) : '';
      el.classList.toggle('old', old);
      el._paint=()=>{ el.innerHTML=fmt[kind](v,n)+'<small>'+el.dataset.lbl+when+'</small>'; }; el._paint(); }catch(e){}
  });
  // repaint when the visitor switches units on this page
  document.addEventListener('click',e=>{ if(!(e.target.closest&&e.target.closest('#u-si,#u-m,#u-us,#u-ft'))) return;
    setTimeout(()=>{ try{ si=(localStorage.getItem('une-units')==='metric'); }catch(_){}
      document.querySelectorAll('[data-live]').forEach(el=>el._paint&&el._paint()); },0); });
})();
"""


def photo_src(slug, base='../'):
    p = PHOTO.get(slug)
    return f'{base}img/{p}.jpg' if p else None


def drawing_src(kind, base='../'):
    k = 'marsh' if kind == 'pond' else kind
    return f'{base}img/instr-{k}.svg'


def kinds_at(slug):
    """Ring icons to show on a photo: every instrument at that place."""
    place = {'ram-island': ['wx', 'radar', 'seis'], 'ram-island-radar': ['wx', 'radar', 'seis'], 'ram-island-seismometer': ['wx', 'radar', 'seis'],
             'camp-ellis': ['wave', 'wq', 'gauge'], 'fathom-buoy': ['wave', 'wq', 'gauge'], 'camp-ellis-jetty-gauges': ['wave', 'wq', 'gauge'],
             'biddeford-pool': ['wave', 'marsh', 'pond'], 'biddeford-pool-marsh': ['wave', 'marsh', 'pond'], 'great-pond': ['wave', 'marsh', 'pond'],
             'old-orchard-beach': ['wq', 'marsh'], 'old-orchard-beach-marsh': ['wq', 'marsh']}
    return place.get(slug, [KIND_OF.get(slug, 'wave')])


def station_card(b, base='../', detail=''):
    """One 'Nearby' / 'The stations' card for a buoys.json entry, with a live reading pill."""
    slug, name = b['slug'], b['name']
    kind = KIND_OF.get(slug, 'wave')
    src = photo_src(slug, base)
    rings = ''.join(ring(k, 40, NAMES[k]) for k in kinds_at(slug))
    if src:
        ph = f'<div class="ph"><img src="{src}" alt="{html.escape(PHOTO_ALT.get(PHOTO[slug], name))}"><div class="rings">{rings}</div>'
    else:
        ph = (f'<div class="ph drawing" style="background:{tint(kind, .22)}"><img src="{drawing_src(kind, base)}" alt="Drawing of a {NAMES[kind].lower()}">'
              f'<div class="rings">{rings}</div>')
    key, lbl, kk = PILL.get(slug, ('water_temp_c', 'water', 'temp'))
    ph += f'<div class="val" data-live="{slug}|{key}|{kk}|{base}" data-lbl="{lbl}"></div></div>'
    nm = name.replace(' Radar', '') if slug == 'ram-island-radar' else name
    labs = place_labels(slug)
    return (f'<a class="scard" href="{base}{slug}/">{ph}<div class="txt"><div class="lab">{labs}</div>'
            f'<div class="nm">{html.escape(nm)}</div><div class="dt">{html.escape(detail or b.get("detail", "") or "Open the page →")}</div></div></a>')


DETAIL = {'camp-ellis': 'Spotter wave buoy · Saco Bay', 'biddeford-pool': 'Spotter wave buoy off the Pool',
          'ram-island-radar': 'X-band radar watching the sea surface', 'wood-island': 'BlueSonde · mouth of Saco Bay',
          'jordan-point': 'BlueSonde · Saco River estuary', 'old-orchard-beach': 'BlueSonde · northern Saco Bay',
          'goose-rocks-beach': 'BlueSonde · Goose Rocks Beach', 'fathom-buoy': 'Water sensors + fish-tag receiver',
          'ram-island': 'Wind, rain, and sunlight on the island', 'une-363-woods': 'Weather and soil in the woods',
          'biddeford-pool-marsh': 'Water level in the salt marsh', 'great-pond': 'Water level and oxygen in Great Pond',
          'old-orchard-beach-marsh': 'Water levels across the West Grand marsh', 'ram-island-seismometer': 'Earthquakes and storm surf',
          'camp-ellis-jetty-gauges': 'Waves at the jetty, spring 2026'}


def nearby(slug, base='../', n=3):
    bs = buoys()
    me = next((b for b in bs if b['slug'] == slug), None)
    if not me:
        return ''
    k = math.cos(math.radians(me['lat']))
    same = set(s for s in [slug] + ({'ram-island': ['ram-island-radar', 'ram-island-seismometer'], 'ram-island-radar': ['ram-island', 'ram-island-seismometer'],
                                      'ram-island-seismometer': ['ram-island', 'ram-island-radar'], 'camp-ellis-jetty-gauges': ['camp-ellis', 'fathom-buoy'],
                                      'biddeford-pool-marsh': ['great-pond'], 'great-pond': ['biddeford-pool-marsh'],
                                      'camp-ellis': ['fathom-buoy', 'camp-ellis-jetty-gauges'], 'fathom-buoy': ['camp-ellis', 'camp-ellis-jetty-gauges'],
                                      'old-orchard-beach': ['old-orchard-beach-marsh'], 'old-orchard-beach-marsh': ['old-orchard-beach']}.get(slug, [])))
    PLACE = {'ram-island-radar': 'ram-island', 'biddeford-pool-marsh': 'biddeford-pool', 'great-pond': 'biddeford-pool', 'fathom-buoy': 'camp-ellis',
             'ram-island-seismometer': 'ram-island', 'camp-ellis-jetty-gauges': 'camp-ellis',
             'old-orchard-beach-marsh': 'old-orchard-beach'}
    mine = PLACE.get(slug, slug)
    cand = sorted((b for b in bs if b['slug'] not in same and PLACE.get(b['slug'], b['slug']) != mine),
                  key=lambda b: (b['lat'] - me['lat']) ** 2 + ((b['lon'] - me['lon']) * k) ** 2)
    others, seen = [], set()
    for b in cand:
        pl = PLACE.get(b['slug'], b['slug'])
        if pl in seen:
            continue
        seen.add(pl)
        b = next((x for x in bs if x['slug'] == pl), b)      # show the place's main station
        others.append(b)
        if len(others) == n:
            break
    cards = ''.join(station_card(b, base, DETAIL.get(b['slug'], '')) for b in others)
    return (f'<section class="nearband pad"><div class="inner"><div class="bandhead"><h2>Nearby</h2><span class="sub" style="color:#B9C7CE">Other instruments close to this one</span>'
            f'<span class="r"><a href="{base}#stations">All stations →</a></span></div>'
            f'<div class="car"><div class="cards3">{cards}</div><div class="carnav"><button class="p" aria-label="Previous">‹</button><span class="cd"></span><button class="n" aria-label="Next">›</button></div></div></div></section>')


def tabs(group, items, cls=''):
    """items = [(slug, label, html)] → a tab bar plus panels; first is open. Tab slugs show in the address bar."""
    bar = ''.join(f'<button role="tab" id="t-{group}-{s}" data-tab="{s}" aria-controls="p-{group}-{s}" aria-selected="{"true" if i == 0 else "false"}">{lbl}</button>'
                  for i, (s, lbl, _) in enumerate(items))
    pan = ''.join(f'<div class="tabpanel{" on" if i == 0 else ""}" id="p-{group}-{s}" role="tabpanel" aria-labelledby="t-{group}-{s}">{h}</div>'
                  for i, (s, lbl, h) in enumerate(items))
    return f'<div class="tabset {cls}"><div class="tabbar" role="tablist">{bar}</div><div class="tabpanels">{pan}</div></div>'


def panel(title, lede, body, wide=False, extra_cls=''):
    l = f'<p class="lede">{lede}</p>' if lede else ''
    return f'<div class="panel{" wide" if wide else ""} {extra_cls}"><h3>{title}</h3>{l}{body}</div>'


def glossary(keys, here=None):
    """'What the numbers mean' as plain rows (term · what it is, why it matters, how to read it)."""
    import explain
    here = here or {}
    out, seen = [], set()
    for k in keys:
        if k not in explain.E or k in seen:
            continue
        seen.add(k)
        _, name, what, why, read = explain.E[k]
        h = f'<p><b>Here:</b> {here[k] if hasattr(here[k], "__html__") else html.escape(here[k])}</p>' if here.get(k) else ''
        out.append(f'<div class="gloss" id="ex-{k}"><b>{html.escape(name)}</b><div><p>{html.escape(what)}</p><p>{html.escape(why)}</p>'
                   f'<p><i>Reading it:</i> {html.escape(read)}</p>{h}</div></div>')
    return ''.join(out)


DRAWING_FOR = {'great-pond': 'pond', 'fathom-buoy': 'fathom', 'old-orchard-beach-marsh': 'oob', 'ram-island-seismometer': 'seis', 'camp-ellis-jetty-gauges': 'gauge'}   # stations whose card lists different measurements


def about(kind, how_html, gloss_html, data_html, title='About this buoy', slug=''):
    k = DRAWING_FOR.get(slug) or ('marsh' if kind == 'pond' else kind)
    return (f'<section class="about dots pad" id="about-this"><div class="inner aboutgrid">'
            f'<div class="drawcard"><img src="../img/instr-{k}.svg" alt="Labelled drawing of a {NAMES[kind].lower()}" width="320" height="457"></div>'
            f'<div><h2>{title}</h2>' + tabs('about', [('how-it-works', 'How it works', how_html),
                                                     ('glossary', 'What the numbers mean', gloss_html),
                                                     ('about-the-data', 'About the data', data_html)]) +
            '</div></div></section>')


CREDITS = ('<p><b>Questions:</b> Dr. Will Kochtitzky (monitoring network) · Dr. Emily Kelting (website + analysis).</p>')


# instruments that share a place: the page header lets visitors switch between them
SIBLINGS = {'biddeford-pool': [('biddeford-pool', 'wave', 'Wave buoy'), ('biddeford-pool-marsh', 'marsh', 'Salt marsh station'), ('great-pond', 'pond', 'Great Pond station')],
            'ram-island': [('ram-island', 'wx', 'Weather station'), ('ram-island-radar', 'radar', 'Wave radar'), ('ram-island-seismometer', 'seis', 'Seismometer')],
            'camp-ellis': [('camp-ellis', 'wave', 'Wave buoy'), ('fathom-buoy', 'wq', 'Fathom buoy'), ('camp-ellis-jetty-gauges', 'gauge', 'Jetty wave gauges')],
            'old-orchard-beach': [('old-orchard-beach', 'wq', 'Water-quality buoy'), ('old-orchard-beach-marsh', 'marsh', 'Salt marsh station')]}
SIB_OF = {s: k for k, v in SIBLINGS.items() for s, _, _ in v}


def siblings(slug, base='../'):
    grp = SIBLINGS.get(SIB_OF.get(slug))
    if not grp:
        return ''
    out = ''.join((f'<span class="sib on" aria-current="page">{ring(k, 24)}{html.escape(n)}</span>' if s == slug else
                   f'<a class="sib" href="{base}{s}/">{ring(k, 24)}{html.escape(n)}</a>') for s, k, n in grp)
    return f'<nav class="sibs" aria-label="Instruments at this place"><span class="sibl">At this place</span>{out}</nav>'


PLACE_NAME = {'biddeford-pool': 'Biddeford Pool', 'ram-island': 'Ram Island', 'camp-ellis': 'Camp Ellis', 'old-orchard-beach': 'Old Orchard Beach'}
# each instrument's name as UNE's marine monitoring site lists it (data.iceandclimate.org/stations); pages use it, maps keep the short place name
OFFICIAL = {'camp-ellis': 'Camp Ellis wave buoy', 'biddeford-pool': 'Biddeford Pool wave buoy', 'ram-island': 'Ram Island weather station',
            'biddeford-pool-marsh': 'Biddeford Pool marsh tide gauge', 'great-pond': 'Great Pond water-quality station',
            'une-363-woods': 'UNE 363-acre forest station', 'jordan-point': 'Saco River water-quality buoy (Jordan Point)',
            'wood-island': 'Wood Island water-quality buoy', 'old-orchard-beach': 'Old Orchard Beach water-quality buoy',
            'goose-rocks-beach': 'Goose Rocks Beach water-quality buoy', 'old-orchard-beach-marsh': 'Old Orchard Beach Marsh',
            'ram-island-radar': 'Ram Island wave radar', 'fathom-buoy': 'Camp Ellis Fathom buoy',
            'ram-island-seismometer': 'Ram Island seismometer (Raspberry Shake)', 'camp-ellis-jetty-gauges': 'Jetty wave gauges'}
# the line above each page's heading: what the instrument is (the heading already names the place)
KICKER = {'fathom-buoy': 'Fathom buoy · Water sensors + fish-tag receiver', 'camp-ellis': 'Wave buoy', 'biddeford-pool': 'Wave buoy',
          'ram-island': 'Weather station', 'ram-island-radar': 'Wave radar', 'biddeford-pool-marsh': 'Marsh tide gauge',
          'great-pond': 'Great Pond water-quality station', 'une-363-woods': 'Forest station', 'jordan-point': 'Saco River water-quality buoy',
          'wood-island': 'Water-quality buoy', 'old-orchard-beach': 'Water-quality buoy', 'goose-rocks-beach': 'Water-quality buoy',
          'old-orchard-beach-marsh': 'Salt marsh station', 'ram-island-seismometer': 'Seismometer', 'camp-ellis-jetty-gauges': 'Jetty wave gauges · spring 2026'}


RING_NAME = {'great-pond': 'The Great Pond station', 'biddeford-pool-marsh': 'The salt marsh station', 'fathom-buoy': 'The Fathom buoy'}


def ring_name(name):
    """How the map caption names this instrument ('… is the ring')."""
    by_name = {'Great Pond': 'great-pond', 'Biddeford Pool Marsh': 'biddeford-pool-marsh', 'Fathom Buoy': 'fathom-buoy'}
    return RING_NAME.get(by_name.get(name, ''), name)


# photos of the instruments themselves, for their own pages (the home page keeps the landscape views above).
# (file in img/instr/, caption); the first is the main photo, any others show as thumbnails beneath it
INSTR_PHOTOS = {
    'camp-ellis': [('camp-ellis', 'The Spotter wave buoy and its white marker off Camp Ellis')],
    'biddeford-pool': [('biddeford-pool', 'The Spotter wave buoy and its white marker off Biddeford Pool')],
    'ram-island': [('ram-island-hd', 'The weather station on its tripod on Ram Island'), ('ram-island', 'The wind sensors and rain gauge on the mast'),
                   ('ram-island-drone', 'Ram Island from the air')],
    'ram-island-radar': [('ram-island-radar', 'The wave radar on its tower, with its solar panel'), ('ram-island-radar-1', 'Raising the radar tower'),
                         ('ram-island-radar-2', 'Bolting the tower in place'), ('ram-island-radar-3', 'Checking the finished radar'),
                         ('ram-island-drone', 'Ram Island from the air')],
    'wood-island': [('wood-island', 'The yellow marker buoy and the BlueSonde off Wood Island')],
    'jordan-point': [('jordan-point', 'The yellow marker buoy and the BlueSonde at Jordan Point')],
    'goose-rocks-beach': [('goose-rocks-beach', 'The yellow marker buoy and the BlueSonde off Goose Rocks Beach')],
    'old-orchard-beach': [('old-orchard-beach', 'The yellow UNE marker buoy, tethered by an orange line to the round BlueSonde')],
    'biddeford-pool-marsh': [('biddeford-pool-marsh', 'The marsh station’s logger and sensors on a dock post at Biddeford Pool')],
    'great-pond': [('great-pond', 'Great Pond, with the water sensor’s post at the right'),
                   ('great-pond-anemometer', 'The wind sensor by Great Pond'),
                   ('great-pond-rain-gauge', 'The rain gauge by Great Pond')],
    'une-363-woods': [('une-363-woods-closeup', 'The weather station’s wind, rain, and air sensors'),
                      ('une-363-woods', 'The weather station on its tripod in the 363 Acre Woods'),
                      ('une-363-woods-team', 'Dr. Will Kochtitzky and the students who installed the station'),
                      ('une-363-woods-pool-23', 'Vernal pool 23'),
                      ('une-363-woods-pool-24', 'Vernal pool 24'),
                      ('une-363-woods-tree', 'Air temperature and humidity sensors on a tree')],
    'ram-island-seismometer': [('ram-island-seismometer', 'The Raspberry Shake seismometer in the house on Ram Island'),
                               ('ram-island-drone', 'Ram Island from the air')],
    'camp-ellis-jetty-gauges': [('camp-ellis-jetty-gauges', 'A wave gauge strapped to its concrete block, ready to be lowered to the sea floor'),
                                ('camp-ellis-jetty-gauges-deploy', 'Lowering a gauge over the side to the sea floor beside the jetty, March 2026')],
    'old-orchard-beach-marsh': [('oob-marsh-gate', 'Sensors on the New Salt Road tide gate'),
                                ('oob-marsh-install', 'Installing the sensors at the tide gate'),
                                ('oob-marsh-randall', 'The water-level sensor at Randall Avenue'),
                                ('oob-marsh-ancona', 'The water-level sensor at Ancona Avenue'),
                                ('oob-marsh-casco', 'The water-level sensor at Casco Avenue'),
                                ('oob-marsh-tunis', 'The salinity sensor at Tunis Avenue')]}
# which photo goes with each numbered spot on a station's map (site.json "positions")
POSITION_PHOTOS = {'une-363-woods': ['une-363-woods-closeup', '', 'une-363-woods-pool-23', 'une-363-woods-pool-24'],
                   'old-orchard-beach-marsh': ['oob-marsh-install', 'oob-marsh-gate', 'oob-marsh-randall', 'oob-marsh-ancona', 'oob-marsh-casco', 'oob-marsh-tunis']}


def hero(slug, kind, name, sub_label, intro, pills, tiles_html, n_tiles, extra='', base='../'):
    # every instrument at a shared place carries the place's name; the kicker says which instrument it is
    name = PLACE_NAME.get(SIB_OF.get(slug), name)
    sub_label = KICKER.get(slug) or html.escape(OFFICIAL.get(slug, '')) or sub_label
    src = photo_src(slug, base)
    grp = SIBLINGS.get(SIB_OF.get(slug))
    if grp:     # the ring icons on the photo link to each instrument at this place
        rings = ''.join((ring(k, 44, n) if s == slug else f'<a href="{base}{s}/" title="{html.escape(n)}">{ring(k, 44, n)}</a>') for s, k, n in grp)
    else:
        rings = ''.join(ring(k, 40, NAMES[k]) for k in kinds_at(slug))
    ips = INSTR_PHOTOS.get(slug)
    if ips:     # one big photo, up to two beside it; the last tile shows how many more; any tile opens them all
        n = len(ips)
        def tile(k, f, c, pos='', more=0):
            m = f'<span class="more">+{more} photo{"s" if more > 1 else ""}</span>' if more else ''
            return (f'<button type="button" class="pt" data-i="{k}" aria-label="Open photo: {html.escape(c)}">'
                    f'<img src="{base}img/instr/{f}.jpg" alt="{html.escape(c)}"{"" if k == 0 else " loading=lazy"}{f' style="object-position:{pos}"' if pos else ''}>{m}</button>')
        tiles = tile(0, *ips[0]) + ''.join(tile(k, *ips[k], more=(n - 3 if k == 2 and n > 3 else 0)) for k in range(1, min(n, 3)))
        data = html.escape(json.dumps([[f'{base}img/instr/{x[0]}.jpg', x[1]] for x in ips]))
        cap = html.escape(ips[0][1]) + (f' · <span class="all">see all {n} photos</span>' if n > 3 else '')
        ph = (f'<figure class="iph"><div class="photo pmos n{min(n, 3)}" data-photos="{data}">{tiles}<div class="rings">{rings}</div></div>'
              f'<figcaption>{cap}</figcaption></figure>')
    elif src:
        ph = f'<div class="photo"><img src="{src}" alt="{html.escape(PHOTO_ALT.get(PHOTO[slug], name))}"><div class="rings">{rings}</div></div>'
    else:
        ph = (f'<div class="photo drawing" style="background:{tint(kind, .22)}"><img src="{drawing_src(kind, base)}" alt="Labelled drawing of a {NAMES[kind].lower()}">'
              f'</div>')
    return (f'<section class="pad screen1" style="padding-top:32px;padding-bottom:44px"><div class="inner">'
            f'<div class="shero">{ph}<div><div class="lab" style="color:{LABEL[kind]}">{sub_label}</div>'
            f'<h1>{html.escape(name)}</h1>{siblings(slug, base)}<p class="intro">{intro}</p><div class="pills">{pills}</div>'
            f'<div class="grid tiles n{n_tiles}">{tiles_html}</div>{extra}</div></div></div></section>')


def units_ctl(si_id, us_id, si_label='Metric', us_label='Imperial'):
    return (f'<div class="seggrp"><span class="seglbl">Units</span><div class="segctl" role="group" aria-label="Units"><span class="knob"></span>'
            f'<button id="{si_id}" aria-pressed="false">{si_label}</button><button id="{us_id}" aria-pressed="true">{us_label}</button></div></div>'
            '<span class="themectl" hidden><button id="th-light" aria-pressed="true"></button><button id="th-dark" aria-pressed="false"></button></span>')


def live_pill(last_time, stale, fmt='%b %d, %I:%M %p'):
    try:
        t = last_time.strftime(fmt).replace(' 0', ' ')
    except Exception:
        t = str(last_time)
    return (f'<span class="pill stale">Last reading {t}</span>' if stale else f'<span class="pill live">Live · updated {t}</span>')


def spark(values, labels=None, color='#163E70', unit='', w=300, h=90, lo=None, hi=None, note=''):
    """A small history chart (inline SVG) for the 'hover for history' health tiles. values: list of numbers/None."""
    vs = [v for v in values if v is not None and v == v]
    if len(vs) < 2:
        return '<div class="t-sub">No history yet.</div>'
    a = min(vs) if lo is None else lo
    b = max(vs) if hi is None else hi
    if b - a < 1e-9:
        b = a + 1
    pad = (b - a) * .12
    a, b = a - pad, b + pad
    n = len(values)
    pts, segs = [], []
    for i, v in enumerate(values):
        if v is None or v != v:
            if pts:
                segs.append(pts)
            pts = []
            continue
        pts.append(f'{i * (w - 8) / max(1, n - 1) + 4:.1f},{(h - 18) - (v - a) / (b - a) * (h - 26):.1f}')
    if pts:
        segs.append(pts)
    lines = ''.join(f'<polyline points="{" ".join(p)}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>' for p in segs)
    l0 = html.escape(labels[0]) if labels else ''
    l1 = html.escape(labels[-1]) if labels else ''
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="History">'
            f'<line x1="4" x2="{w - 4}" y1="{h - 18}" y2="{h - 18}" stroke="#E1E6E8"/>{lines}'
            f'<text x="4" y="{h - 4}" font-size="11" fill="#5B6B73" font-family="Figtree,sans-serif">{l0}</text>'
            f'<text x="{w - 4}" y="{h - 4}" font-size="11" fill="#5B6B73" text-anchor="end" font-family="Figtree,sans-serif">{l1}</text>'
            f'<text x="4" y="11" font-size="11" fill="#5B6B73" font-family="Figtree,sans-serif">{max(vs):.4g}{unit} max · {min(vs):.4g}{unit} min</text></svg>'
            + (f'<div class="t-sub">{note}</div>' if note else ''))


def health_tile(value_txt, status, status_cls, what, hist_svg):
    st = f'<span class="st {status_cls}">{html.escape(status)}</span>' if status else ''
    return (f'<div class="hl"><div><span class="v">{value_txt}</span>{st}</div>'
            f'<div class="what">{what} · <u><span class="hov">hover</span><span class="tap">tap</span> for history</u></div><div class="hist">{hist_svg}</div></div>')


TITLE_FIX = {'Ram Island Radar wave radar': 'Ram Island wave radar', 'Fathom Buoy': 'Camp Ellis Fathom buoy',
             'Great Pond': OFFICIAL['great-pond'], 'Biddeford Pool Marsh': OFFICIAL['biddeford-pool-marsh'],
             'Ram Island': OFFICIAL['ram-island'], '363 Acre Woods': OFFICIAL['une-363-woods'],
             'Jordan Point water-quality buoy': OFFICIAL['jordan-point'], 'Wood Island water-quality buoy': OFFICIAL['wood-island'],
             'Old Orchard Beach water-quality buoy': OFFICIAL['old-orchard-beach'], 'Goose Rocks Beach water-quality buoy': OFFICIAL['goose-rocks-beach'],
             'Old Orchard Beach Marsh': OFFICIAL['old-orchard-beach-marsh']}


def fix_title(page):
    """Apply TITLE_FIX to a finished page's <title> (for builders that fill the name in later)."""
    m = _re.search(r'<title>([^<]*)</title>', page)
    if not m:
        return page
    first, sep, rest = html.unescape(m.group(1)).partition(' · ')
    new = html.escape(TITLE_FIX.get(first, first) + sep + rest)
    return page[:m.start(1)] + new + page[m.end(1):]


def head(title, desc=''):
    title = title.replace('UNE Marine Monitoring Network', SITE_NAME)
    first, sep, rest = title.partition(' · ')
    title = TITLE_FIX.get(first, first) + sep + rest
    d = f'<meta name="description" content="{html.escape(desc)}">' if desc else ''
    return (f'<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>{d}'
            f'{FONTS}{FAVICON}<meta name="theme-color" content="#F6F5F0">')


# Plotly: Figtree everywhere, light grid
PLOTLY_FONT = 'Figtree,system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif'
FORCE_LIGHT = "<script>try{localStorage.removeItem('buoy-theme');}catch(e){};document.documentElement.dataset.theme='light';</script>"


PIN_HEIGHT_JS = ("(function(){if(!window.Plotly)return;['newPlot','react'].forEach(function(k){var f=Plotly[k];"
    "Plotly[k]=function(gd){var r=f.apply(this,arguments),el=typeof gd==='string'?document.getElementById(gd):gd;"
    "Promise.resolve(r).then(function(){if(el&&el.layout&&el.layout.height)el.style.height=el.layout.height+'px'});return r}})})();\n")


def restyle_script(js):
    """Small tweaks to a page's existing chart script: the Figtree font."""
    js = strip_emoji(js)        # no emoji in chart labels, map pop-ups or messages either
    # charts keep their height when the window resizes while their tab is hidden
    pin = '<script>' + PIN_HEIGHT_JS + '</script>'
    if '%%PLOTLY_TAG%%' in js:
        js = js.replace('%%PLOTLY_TAG%%', '%%PLOTLY_TAG%%' + pin, 1)
    else:
        import re as _r
        m = _r.search(r'<script[^>]+plotly[^>]*>\s*</script>', js)
        if m: js = js[:m.end()] + pin + js[m.end():]
    return (js.replace("family:'system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif'", f"family:'{PLOTLY_FONT}'")
              .replace('family:"system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif"', f"family:'{PLOTLY_FONT}'"))


def write_static(out_dir):
    """theme.css + theme.js for the static pages (home, trip check)."""
    open(os.path.join(out_dir, 'theme.css'), 'w').write(CSS)
    open(os.path.join(out_dir, 'theme.js'), 'w').write(JS + LIVE_JS)


def insight_list(cards_html, show=3):
    """'What the data says': the first few findings, the rest behind a 'more' toggle."""
    import re as r
    items = r.findall(r'<div class="card insight">.*?</div></div>', cards_html, flags=r.S)
    if len(items) <= show:
        return f'<div class="insights">{cards_html}</div>'
    return (f'<div class="insights">{"".join(items[:show])}</div>'
            f'<details><summary>{len(items) - show} more findings</summary><div class="insights" style="margin-top:10px">{"".join(items[show:])}</div></details>')


# just the shared chrome (palette, font, header, footer, units switch) for pages that keep their own layout
CHROME_CSS = CSS[:CSS.index('/* station hero */')] + CSS[CSS.index('/* units control */'):CSS.index('/* the data band */')]


def title_block(kicker, title, lede, crumb, units=True, kicker_color=LABEL['wave'], base='../'):
    """Cream title section used by the trip check, Saco Bay explained and Data analyses pages."""
    u = f'<div style="margin-top:16px">{units_ctl("u-si", "u-us")}</div>' if units else ''
    return (f'<section class="pad" style="padding-top:32px;padding-bottom:24px;background:var(--paper)"><div class="inner">'
            f'<div class="lab" style="color:{kicker_color}">{kicker}</div>'
            f'<h1 style="margin:6px 0 10px;font-weight:800;font-size:clamp(30px,2.9vw,42px);line-height:1;letter-spacing:-.02em;color:var(--ink)">{title}</h1>'
            f'<p style="font-size:17px;color:var(--ink2);max-width:780px;margin:0">{lede}</p>{u}</div></section>')


def measure_pills(names):
    """'Measures' row on the overview: one gray pill per measurement, like the map labels."""
    names = [n for n in names if n]
    if not names:
        return ''
    return ('<div class="kv kvm"><span>Measures</span><div class="mpills">'
            + ''.join(f'<span class="mpill">{unitize(str(n))}</span>' for n in names) + '</div></div>')


def recent_range(fig, days=30, axes=('xaxis',)):
    """Open a time chart on the last few weeks (the rest stays one drag or double-click away)."""
    import pandas as pd
    try:
        xs = [x for t in fig['data'] for x in (t.get('x') or []) if x]
        last = pd.Timestamp(max(xs))
        first = max(last - pd.Timedelta(days=days), pd.Timestamp(min(xs)))
        for ax in axes:
            fig['layout'].setdefault(ax, {})
            fig['layout'][ax]['range'] = [first.strftime('%Y-%m-%d %H:%M'), last.strftime('%Y-%m-%d %H:%M')]
            fig['layout'][ax].setdefault('type', 'date')
    except Exception:
        pass


def dl_panel(downloads, note=''):
    """'The full record' tab: every download, in words."""
    if not downloads:
        return ''
    items = ''.join(f'<li><a href="{html.escape(h)}" download>{html.escape(strip_emoji(l))}</a></li>' for l, h in downloads)
    return panel('Download the data', 'Every reading, ready for a spreadsheet.', f'<ul style="margin:0;padding-left:20px;line-height:1.9">{items}</ul>{note}{ARCHIVE_NOTE}')


ARCHIVE_NOTE = ('<p class="t-sub" style="margin-top:12px">Times are Eastern (EST/EDT). The full record from this and every other station is in '
                '<a href="https://une.box.com/s/6gm2pq078kwrdsxzy94zenltzu4gppmy">our Box folder</a>, and archived with a DOI on '
                '<a href="https://doi.org/10.5281/zenodo.25543061">Zenodo</a> for citing.</p>')


def events_table(title, lede, headers, rows):
    if not rows:
        return ''
    th = ''.join(f'<th>{html.escape(h)}</th>' for h in headers)
    tr = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)
    return panel(title, lede, f'<div class="tablewrap"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>', wide=True)


def record_cards(title, lede, groups, backs=None):
    """Big events: one card per measurement; the record day big, the next two underneath.
    groups = [(label, [(date_text, value_html), ...]), ...]
    backs (optional) = {label: (heading, [sentence, ...], sources)}: the card flips over to show what was going on that day."""
    if not groups:
        return ''
    backs = backs or {}
    cards, note = '', ''
    for label, items in groups:
        if not items:
            continue
        (d0, v0), rest = items[0], items[1:]
        front = (f'<div class="rk">{html.escape(label)}</div><div class="rv">{v0}</div><div class="rd">{d0 if isinstance(d0, H) else html.escape(d0)}</div>'
                 + ''.join(f'<div class="rr"><span>{d if isinstance(d, H) else html.escape(d)}</span><b>{v}</b></div>' for d, v in rest))
        bk = backs.get(label)
        if bk and bk[1]:
            head, lines, src = bk
            back = (f'<div class="rk">{html.escape(head)}</div><ul class="rwl">' + ''.join(f'<li>{unitize(x)}</li>' for x in lines) + '</ul>'
                    + '<span class="rwhy">↺ Back</span>')
            note = src
            cards += (f'<div class="rcard flip" tabindex="0" role="button" aria-pressed="false" aria-label="{html.escape(label)}: show why">'
                      f'<div class="rin"><div class="rf">{front}<span class="rwhy">Why? ↻</span></div><div class="rb" aria-hidden="true">{back}</div></div></div>')
        else:
            cards += f'<div class="rcard">{front}</div>'
    return panel(title, lede, f'<div class="rcards">{cards}</div>' + (f'<p class="rsrc" style="margin-top:10px">{html.escape(note)}</p>' if note else ''), wide=True)


def storm_cards(title, lede, storms, show=5, storm_note=""):
    """Wave-buoy storm leaderboard as record cards. storms = [dict(date, peak_html, sub, lines=[(k, v)])], biggest first."""
    if not storms:
        return panel(title, lede, '<p>No storm events yet.</p>', wide=True)
    def card(i, s):
        front = (f'<div class="rk">#{i + 1} · {html.escape(s["date"])}</div><div class="rv">{s["peak_html"]}</div>'
                 f'<div class="rd">{html.escape(s["sub"])}</div>'
                 + ''.join(f'<div class="rr"><span>{html.escape(k)}</span><b>{v}</b></div>' for k, v in s['lines']))
        if s.get('why'):   # flips over to show what the weather and the sea level were doing
            back = (f'<div class="rk">What drove it</div><ul class="rwl">' + ''.join(f'<li>{unitize(x)}</li>' for x in s['why']) + '</ul>'
                    + '<span class="rwhy">↺ Back</span>')
            return (f'<div class="rcard flip" tabindex="0" role="button" aria-pressed="false" aria-label="Storm {i + 1}: show what drove it">'
                    f'<div class="rin"><div class="rf">{front}<span class="rwhy">Why? ↻</span></div><div class="rb" aria-hidden="true">{back}</div></div></div>')
        return f'<div class="rcard">{front}</div>'
    top = ''.join(card(i, s) for i, s in enumerate(storms[:show]))
    more = ''
    if len(storms) > show:
        more = (f'<details class="rmore"><summary>Show all {len(storms)} storms</summary><div class="rcards">'
                + ''.join(card(i + show, s) for i, s in enumerate(storms[show:])) + '</div></details>')
    note = (f'<p class="rsrc" style="margin-top:10px">{html.escape(storm_note)}</p>' if storm_note and any(x.get('why') for x in storms) else '')
    return panel(title, lede + (' Tap a card to see why.' if note else ''), f'<div class="rcards">{top}</div>{more}{note}', wide=True)


def ramp_at(ramp, f):
    """The color at fraction f (0-1) along a list of hex colors."""
    f = max(0.0, min(1.0, f)) * (len(ramp) - 1)
    i = min(int(f), len(ramp) - 2)
    return mix(ramp[i], ramp[i + 1], f - i)


def month_picker(group, measures):
    """Month by month: pick a measurement, then one row per month with a low-to-high bar (dot = average).
    measures = [dict(name, note, rows=[dict(month, days, lo, mean, hi, text_html)], total=bool,
                     ramp=[colors] (optional), lo_txt/hi_txt=fmt function (optional))] ; rows newest first.
    With a ramp, each bar shows its slice of one color scale shared by every month (and a scale strip sits on top)."""
    measures = sorted((m for m in measures if m['rows']), key=lambda m: m['name'].lower())      # pills in alphabetical order, here and in every day-by-day calendar
    if not measures:
        return ''
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(m["name"])}</button>'
                    for i, m in enumerate(measures))
    blocks = ''
    for i, m in enumerate(measures):
        if m.get('html'):       # a measurement that brings its own chart
            blocks += f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}">{m["html"]}</div>'
            continue
        vals = [x for r in m['rows'] for x in ((0, r['hi']) if m.get('total') else (r['lo'], r['hi'], r['mean'])) if x is not None and x == x]
        lo, hi = (min(vals), max(vals)) if vals else (0, 1)
        span = (hi - lo) or 1
        pos = lambda x: max(0.0, min(100.0, (x - lo) / span * 100))
        ramp = m.get('ramp')
        grad = f'linear-gradient(90deg,{",".join(ramp)})' if ramp else ''
        rows = ''
        for r in m['rows']:
            bar = ''
            if m.get('total'):
                if r['hi'] is not None and r['hi'] == r['hi']:
                    bar = (f'<i class="g" style="left:0;width:100%;background:{grad};clip-path:inset(0 {100 - max(pos(r["hi"]), .8):.1f}% 0 0 round 4px)"></i>'
                           if ramp else f'<i class="tot" style="left:0;width:{pos(r["hi"]):.1f}%"></i>')
            else:
                if r['lo'] is not None and r['lo'] == r['lo'] and r['hi'] == r['hi']:
                    a, b = pos(r['lo']), max(pos(r['hi']), pos(r['lo']) + 0.8)
                    if ramp:   # the whole scale is painted across the track; the bar shows only its own slice of it
                        bar = f'<i class="g" style="left:0;width:100%;background:{grad};clip-path:inset(0 {100 - b:.1f}% 0 {a:.1f}% round 3px)"></i>'
                    else:
                        bar = f'<i style="left:{a:.1f}%;width:{b - a:.1f}%"></i>'
                if r['mean'] is not None and r['mean'] == r['mean']:   # the dot takes the scale's color at the average
                    dc = f';background:{ramp_at(ramp, pos(r["mean"]) / 100)}' if ramp else ''
                    bar += f'<b style="left:{pos(r["mean"]):.1f}%{dc}"></b>'
            if ramp and 'avg_html' in r:   # compact row: month | bar | average; days, low, and high on hover or tap
                tip = html.escape(r['days']) + (f' · low {r["lo_html"]} · high {r["hi_html"]}' if r.get('lo_html') else '')
                rows += (f'<div class="mrow mc" tabindex="0"><span class="mm">{html.escape(r["month"])}</span>'
                         f'<span class="mbar mg">{bar}</span><span class="mt"><b>{r["avg_html"]}</b></span><span class="mtip">{tip}</span></div>')
            else:
                rows += (f'<div class="mrow"><span class="mm">{html.escape(r["month"])}</span><span class="md">{html.escape(r["days"])}</span>'
                         f'<span class="mbar{" mg" if ramp else ""}">{bar}</span><span class="mt">{r["text_html"]}</span></div>')
        scale = ''
        if ramp and m.get('fmt'):
            scale = (f'<div class="mkeyb"><span>{m["fmt"](lo)}</span><span class="gr" style="background:{grad}"></span><span>{m["fmt"](hi)}</span>'
                     f'<span><span class="dt" style="background:{ramp_at(m["ramp"], .6)}"></span>average</span></div>')
        note = html.escape(m.get('note', ''))
        blocks += f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}">{scale}{rows}<p class="mnote">{note}</p></div>'
    return f'<div class="mpick" id="mp-{group}"><div class="mpills-b">{pills}</div>{blocks}</div>'


def pillify(group, body):
    """Turn a stack of month-by-month sections (each opening with <p class="wxsub">Name</p>) into one panel with a pill per
    measurement, like the day-by-day calendar. Anything before the first section (styles) is kept as is."""
    import re as _re
    parts = _re.split(r'(<p class="wxsub">.*?</p>)', body)
    head, secs = parts[0], [(parts[i], parts[i + 1]) for i in range(1, len(parts) - 1, 2)]
    if len(secs) < 2:
        return body
    secs.sort(key=lambda s: _re.sub(r'<[^>]+>', '', s[0]).lower())
    names = [_re.sub(r'<[^>]+>', '', s) for s, _ in secs]
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(n)}</button>' for i, n in enumerate(names))
    blocks = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}">{b}</div>' for i, (_, b) in enumerate(secs))
    return f'{head}<div class="mpick" id="mp-{group}"><div class="mpills-b">{pills}</div>{blocks}</div>'


TAB_HELP = ('<p class="t-sub tabhelp" style="color:inherit;opacity:.8;margin:-8px 0 16px">'
            '<b>recent</b>: the last few weeks · <b>patterns</b>: what usually happens · <b>big events</b>: the days that stood out · '
            '<b>full record</b>: everything since day one</p>')


# ---------------- small palette graphics (in place of emoji) ----------------
_IC = {
    'sea':   ('#DDF0F1', '<path d="M3 13c2-2 4-2 6 0s4 2 6 0 4-2 6 0M3 17.5c2-2 4-2 6 0s4 2 6 0 4-2 6 0" stroke="#0097A0" stroke-width="2" fill="none" stroke-linecap="round"/><path d="M12 4v6M9.5 6.5 12 4l2.5 2.5" stroke="#163E70" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'),
    'storm': ('#E3EEF6', '<path d="M7 13.5h9.5a3.5 3.5 0 0 0 0-7 5 5 0 0 0-9.6 1.4A2.8 2.8 0 0 0 7 13.5z" fill="#7DB7D2"/><path d="M12.5 12.5 10 17h3l-2 4.5" stroke="#F79026" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'),
    'temp':  ('#FDE3DD', '<rect x="10" y="3.5" width="4" height="11" rx="2" fill="none" stroke="#F26649" stroke-width="1.8"/><circle cx="12" cy="17.5" r="3.2" fill="#F26649"/><path d="M12 9v8" stroke="#F26649" stroke-width="2"/>'),
    'beach': ('#FDF0CF', '<circle cx="15.5" cy="8.5" r="3.2" fill="#FFC425"/><path d="M3 18c4-3 14-3 18 0v2.5H3z" fill="#E7C98C"/><path d="M3 15.5c2-1.4 4-1.4 6 0" stroke="#0097A0" stroke-width="1.6" fill="none" stroke-linecap="round"/>'),
    'river': ('#DDF0F1', '<path d="M5 3c4 4-3 7 1 11s9 2 9 7" stroke="#0096D6" stroke-width="3" fill="none" stroke-linecap="round"/><path d="M14 4l2 2M17.5 9l1.5 1.5" stroke="#2E9B80" stroke-width="1.8" stroke-linecap="round"/>'),
    'algae': ('#EEF5CF', '<path d="M12 20c0-6 0-9 5-13-1 6-2 9-5 13z" fill="#C4D82E"/><path d="M12 20c0-5-1-8-6-10 1 5 2 8 6 10z" fill="#2E9B80"/>'),
    'marsh': ('#DCEFE7', '<path d="M6 20c0-5 1-9 3-12M10 20c0-6 0-10 2-14M14 20c0-5 1-8 4-11M18 20c0-3 0-5 1.5-7" stroke="#2E9B80" stroke-width="1.8" fill="none" stroke-linecap="round"/><path d="M3 20h18" stroke="#81720F" stroke-width="1.6" stroke-linecap="round"/>'),
    'home':  ('#E3EAF3', '<path d="M10 20V9l2-4 2 4v11z" fill="#163E70"/><path d="M10 12h4M10 15.5h4" stroke="#F26649" stroke-width="1.6"/><path d="M7 20h10" stroke="#163E70" stroke-width="1.6" stroke-linecap="round"/><path d="M15.5 6.5 19 5M15.5 8.5 19 10" stroke="#FFC425" stroke-width="1.4" stroke-linecap="round"/>'),
    'fish':  ('#DDF0F1', '<path d="M4 12c3-4 9-5 13 0-4 5-10 4-13 0z" fill="#0097A0"/><path d="M17 12l3.5-3v6z" fill="#0097A0"/><circle cx="8" cy="11.2" r="1" fill="#fff"/>'),
    'map':   ('#E8E4F1', '<path d="M4 6.5 9 5l6 2 5-1.5v12L15 19l-6-2-5 1.5z" fill="none" stroke="#675894" stroke-width="1.6" stroke-linejoin="round"/><path d="M9 5v12M15 7v12" stroke="#675894" stroke-width="1.2"/>'),
    'ruler': ('#FDE9D2', '<path d="M5 19V6l13 13z" fill="none" stroke="#F79026" stroke-width="1.8" stroke-linejoin="round"/><path d="M5 10h2M5 13h3M5 16h2" stroke="#F79026" stroke-width="1.4"/>'),
    'chart': ('#E3EAF3', '<path d="M5 19V12M10 19V7M15 19v-9M20 19V5" stroke="#163E70" stroke-width="2.6" stroke-linecap="round"/>'),
    'eye':   ('#E3EAF3', '<path d="M3 12c4-6 14-6 18 0-4 6-14 6-18 0z" fill="none" stroke="#163E70" stroke-width="1.7"/><circle cx="12" cy="12" r="2.6" fill="#0096D6"/>'),
    'flask': ('#DCEFE7', '<path d="M9.5 4h5M10.5 4v5L6 18a1.5 1.5 0 0 0 1.3 2.2h9.4A1.5 1.5 0 0 0 18 18l-4.5-9V4" fill="none" stroke="#2E9B80" stroke-width="1.7" stroke-linejoin="round"/><path d="M8 15h8l1.4 3H6.6z" fill="#2E9B80"/>'),
    'look':  ('#E3EAF3', '<circle cx="10.5" cy="10.5" r="5" fill="none" stroke="#163E70" stroke-width="2"/><path d="M14.5 14.5 19 19" stroke="#163E70" stroke-width="2.4" stroke-linecap="round"/>'),
    'swim':  ('#DDF0F1', '<circle cx="15" cy="7" r="2" fill="#F79026"/><path d="M6 12.5l4-2 3 2.5" stroke="#163E70" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/><path d="M3 16.5c2-1.6 4-1.6 6 0s4 1.6 6 0 4-1.6 6 0" stroke="#0097A0" stroke-width="1.8" fill="none" stroke-linecap="round"/>'),
    'wind':  ('#E3EEF6', '<path d="M3 9h11a2.5 2.5 0 1 0-2.5-2.5M3 13h15a2.5 2.5 0 1 1-2.5 2.5M3 17h8" stroke="#0096D6" stroke-width="1.8" fill="none" stroke-linecap="round"/>'),
    'warn':  (None, '<path d="M12 3.5 21 19H3z" fill="#F79026"/><path d="M12 9v5" stroke="#fff" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="16.6" r="1.1" fill="#fff"/>'),
}
_EMOJI_ICON = {'🌊': 'sea', '⛈': 'storm', '🌡': 'temp', '🏖': 'beach', '🏞': 'river', '🦠': 'algae', '🌱': 'algae', '🌾': 'marsh',
               '🦞': 'home', '🐟': 'fish', '🗺': 'map', '📐': 'ruler', '📊': 'chart', '👀': 'eye', '🧪': 'flask', '🔍': 'look', '🔎': 'look',
               '🏊': 'swim', '🌪': 'wind', '🌬': 'wind', '⚠': 'warn'}


def icon(key, size=22, title=None):
    bg, g = _IC.get(key, _IC['chart'])
    t = f'<title>{html.escape(title)}</title>' if title else ''
    circ = f'<circle cx="12" cy="12" r="12" fill="{bg}"/>' if bg else ''
    inner = f'<g transform="translate(2.4 2.4) scale(.8)">{g}</g>' if bg else g
    return (f'<svg class="ic" width="{size}" height="{size}" viewBox="0 0 24 24" aria-hidden="{"false" if title else "true"}" '
            f'style="display:inline-block;vertical-align:-0.28em;flex:none">{t}{circ}{inner}</svg>')


def emoji_to_icons(page, size=22):
    """Swap the emoji in a page's text (not its scripts) for the small palette graphics above; drop any others."""
    import re as r
    em = r.compile('([\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF])\uFE0F?')
    def sub(m):
        k = _EMOJI_ICON.get(m.group(1))
        return icon(k, size) if k else ''
    parts = r.split(r'(<script.*?</script>|<style.*?</style>|<title>.*?</title>|<svg.*?</svg>)', page, flags=r.S)
    return ''.join(p if (p.startswith('<script') or p.startswith('<style') or p.startswith('<title') or p.startswith('<svg')) else
                   r.sub(r'(<[^>]*>)|' + em.pattern, lambda m: m.group(1) if m.group(1) else sub(type('M', (), {'group': lambda self, i: m.group(2)})()), p)
                   for p in parts)

# ---------------- one unit switch for every number written into text ----------------
class H(str):
    """Text that already holds markup."""
    def __html__(self):
        return str(self)


# conv: (to metric from the US number, US label, metric label, US decimals, metric decimals)
_UNIT_RX = [
    (r'(-?\d[\d,]*(?:\.\d+)?) ?°F', 'temp', lambda x: (x - 32) * 5 / 9, 0),
    (r'(-?\d[\d,]*(?:\.\d+)?) mph', 'speed', lambda x: x / 2.23694, 1),
    (r'(-?\d[\d,]*(?:\.\d+)?) ft\b', 'len', lambda x: x / 3.28084, 2),
    (r'(-?\d[\d,]*(?:\.\d+)?) in\b(?= of| in |\)|\.|,| total| since|$)', 'rain', lambda x: x * 25.4, 1),
    (r'(-?\d[\d,]*(?:\.\d+)?) cfs\b', 'flow', lambda x: x * 0.0283168, 1),
]


def uv(metric_value, conv, d_metric, d_us, fallback):
    return (f'<span class="uv" data-v="{metric_value:.5g}" data-c="{conv}" data-d="{d_metric}" data-du="{d_us}">{fallback}</span>')


def unitize(text):
    """Escape plain text, then turn every US-unit number in it (°F, mph, ft, in of rain, cfs) into a span that follows
    the page's imperial / metric switch. A metric value already given in brackets right after it is dropped."""
    import re as _re
    t = html.escape(str(text)) if not hasattr(text, '__html__') else str(text)
    t = _re.sub(r'(\d(?:[^()<]{0,12}?)(?:°F|mph|ft|in)) \((-?\d[\d.,]*) ?(?:°C|m/s|m|mm)\)', r'\1', t)
    for rx, conv, f, dm in _UNIT_RX:
        def rep(m, conv=conv, f=f, dm=dm):
            raw = m.group(1).replace(',', '')
            du = len(raw.split('.')[1]) if '.' in raw else 0
            return uv(f(float(raw)), conv, dm if conv != 'rain' else (0 if du >= 2 else 1), du, m.group(0))
        t = _re.sub(rx, rep, t)
    # metric-first units written into text
    t = _re.sub(r'(?<![\w.])(\d[\d,]*(?:\.\d+)?) hPa\b', lambda m: uv(float(m.group(1).replace(',', '')), 'pres', 0, 2, m.group(0)), t)
    t = _re.sub(r'(?<![\w.])(\d[\d,]*(?:\.\d+)?) cm/s\b', lambda m: uv(float(m.group(1).replace(',', '')), 'cur', 0, 2, m.group(0)), t)
    t = _re.sub(r'(?<![\w.])(\d[\d,]*(?:\.\d+)?) kWh/m\b(?!²)', lambda m: uv(float(m.group(1).replace(',', '')), 'wenergy', 0, 0, m.group(0)), t)
    # soil depths are written in centimeters: "15 cm", "0–15 cm"
    t = _re.sub(r'(?<![\w.])(\d+)–(\d+) cm\b(?!/)', lambda m: f'<span class="uvr" data-a="{m.group(1)}" data-b="{m.group(2)}">{m.group(0)}</span>', t)
    t = _re.sub(r'(?<![\w.–])(\d+) cm\b(?!/)', lambda m: uv(float(m.group(1)), 'depth', 0, 0, m.group(0)), t)
    return H(t)


UV_JS = r"""
(function(){
  const C={temp:[c=>c*9/5+32,'°F','°C'],dtemp:[c=>c*9/5,'°F','°C'],speed:[v=>v*2.23694,'mph','m/s'],rain:[v=>v/25.4,'in','mm'],len:[v=>v*3.28084,'ft','m'],
    depth:[v=>v/2.54,'in','cm'],solar:[v=>v*.317,'BTU/ft²/h','W/m²'],energy:[v=>v*317.1,'BTU/ft²','kWh/m²'],diff:[v=>v*5.58,'in²/h','mm²/s'],flow:[v=>v/0.0283168,'cfs','m³/s'],
    pres:[v=>v*0.02953,'inHg','hPa'],cur:[v=>v*0.0194384,'kn','cm/s'],wenergy:[v=>v*0.3048,'kWh/ft','kWh/m'],area:[v=>v*0.386102,'mi²','km²'],bulb:[v=>v*0.3048,'bulbs per foot','bulbs per meter']};
  const fmt=(x,d)=>{ const s=x.toFixed(d).replace(/^-(0\.?0*)$/,'$1'); return Math.abs(x)>=1000? Number(s).toLocaleString('en-US',{maximumFractionDigits:d}) : s; };
  function paint(m){ document.querySelectorAll('.uv').forEach(el=>{ const c=C[el.dataset.c]; if(!c) return; const v=+el.dataset.v;
    el.textContent = m ? fmt(v,+el.dataset.d)+' '+c[2] : fmt(c[0](v),+el.dataset.du)+' '+c[1]; });
    document.querySelectorAll('[data-uvt]').forEach(el=>{ el.title=el.dataset.uvt.replace(/\{(\w+):([-\d.]+):(\d):?(\d)?\}/g,(_,c,v,d,du)=>{ const k=C[c]; if(!k) return v; v=+v;
      return m ? fmt(v,+d)+' '+k[2] : fmt(k[0](v),du===undefined?+d:+du)+' '+k[1]; }); });
    document.querySelectorAll('.uvr').forEach(el=>{ const a=+el.dataset.a, b=+el.dataset.b;
      el.textContent = m ? a+'–'+b+' cm' : Math.round(a/2.54)+'–'+Math.round(b/2.54)+' in'; }); }
  const cur=()=>{ try{ return localStorage.getItem('une-units')==='metric'; }catch(e){ return false; } };
  window.uvPaint=()=>paint(cur());
  if (document.readyState==='loading') document.addEventListener('DOMContentLoaded',()=>paint(cur())); else paint(cur());
  document.addEventListener('click',e=>{ const b=e.target.closest&&e.target.closest('#u-si,#u-m,#u-us,#u-ft'); if(!b) return;
    const m=(b.id==='u-si'||b.id==='u-m'); try{ localStorage.setItem('une-units', m?'metric':'imperial'); }catch(_){}
    setTimeout(()=>paint(m),0); });
})();
"""


JS = JS + UV_JS
