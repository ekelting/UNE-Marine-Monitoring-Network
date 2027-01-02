# illus.py: the chapter illustrations in a paper cut-out style: layered paper shapes with soft shadows,
# paper waves that slide at different speeds, and paper label tabs.
# exec()'d inside explained.py, so it can use R, a, h, mr, so, od, rise_pct, lag, EST_I, STORM_LEVELS.
import math, json

SH = 'filter="url(#sh)"'


def wv(y, amp, wl):
    """A repeating sine edge wider than the canvas (CSS slides it one wavelength for a seamless loop)."""
    k = math.ceil((320 + 2 * wl) / wl) + 1
    return f'M{-wl} {y}' + ''.join(f' q{wl/4:g} {-amp:g} {wl/2:g} 0 q{wl/4:g} {amp:g} {wl/2:g} 0' for _ in range(k))


def paperwave(y, amp, wl, fill, speed=6, depth=400, extra=''):
    """A sliding paper wave. Its shadow is a plain offset copy, not a blur filter, so the animation stays cheap to draw."""
    d = f'{wv(y, amp, wl)} V{y+depth} H{-wl} Z'
    sty = f'--wl:{wl}px;animation-duration:{speed}s'
    return (f'<g transform="translate(0 2.6)"><path class="swell" style="{sty}" d="{d}" fill="var(--pp-shadow)" opacity=".14"/></g>'
            f'<path class="swell" style="{sty}" d="{d}" fill="{fill}" {extra}/>')


def tab(x, y, w, text, anchor='middle', h=22, cls='il-l il-b', tid=''):
    """A paper label tab: a rounded card with a shadow and centered text."""
    x0 = x - w / 2 if anchor == 'middle' else x
    tx = x if anchor == 'middle' else x + 10
    idattr = f' id="{tid}"' if tid else ''
    return (f'<g {SH}><rect x="{x0:.1f}" y="{y - h/2:.1f}" width="{w}" height="{h}" rx="{h/2}" fill="var(--pp-pill)"/></g>'
            f'<text{idattr} x="{tx:.1f}" y="{y + 4:.1f}" text-anchor="{anchor}" class="{cls}" style="fill:var(--pp-pillink)">{text}</text>')


def cloud(x, y, s=1, delay=0):
    return (f'<g class="drift" style="animation-delay:-{delay}s" {SH}><path transform="translate({x} {y}) scale({s})" '
            f'd="M0 12 a10 10 0 0 1 18 -6 a12 12 0 0 1 22 2 a9 9 0 0 1 2 16 h-40 a7 7 0 0 1 -2 -12z" fill="var(--pp-cloud)"/></g>')


def arrow(x1, y1, x2, y2, w=7, head=16, hw=10):
    """A filled paper arrow (no stroke marker, so a shadow filter can't clip its head)."""
    L = math.hypot(x2 - x1, y2 - y1); ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
    p = f'M0 {-w/2} H{L-head} V{-hw} L{L} 0 L{L-head} {hw} V{w/2} H0 Z'
    return f'<g {SH}><path transform="translate({x1} {y1}) rotate({ang:.2f})" d="{p}" fill="var(--pp-accent)" stroke-linejoin="round"/></g>'


def clock(cx, cy, r, kind, dur=None, start=180, hid='', label=''):
    """A paper clock. kind: 'day' (24 h dial, noon at top), 'tide' (one tide per turn), 'hour' (12 h dial).
    With dur, CSS spins the hand once per dur seconds starting at angle start; with hid, script sets it."""
    n = 24 if kind == 'day' else 12
    ticks = ''.join(f'<line x1="{cx + (r-3)*math.sin(2*math.pi*i/n):.1f}" y1="{cy - (r-3)*math.cos(2*math.pi*i/n):.1f}" '
                    f'x2="{cx + (r-(6 if i % (n//4) == 0 else 4.5))*math.sin(2*math.pi*i/n):.1f}" y2="{cy - (r-(6 if i % (n//4) == 0 else 4.5))*math.cos(2*math.pi*i/n):.1f}" '
                    f'stroke="var(--pp-pillink)" stroke-width="{1.4 if i % (n//4) == 0 else .7}" stroke-linecap="round"/>' for i in range(n))
    deco = ''
    if kind == 'day':
        deco = (f'<circle cx="{cx}" cy="{cy - r*.48:.1f}" r="{r*.13:.1f}" fill="var(--pp-sun)"/>'
                f'<path d="M{cx - r*.1:.1f} {cy + r*.36:.1f} a{r*.14:.1f} {r*.14:.1f} 0 1 0 {r*.2:.1f} {r*.2:.1f} a{r*.1:.1f} {r*.1:.1f} 0 1 1 {-r*.2:.1f} {-r*.2:.1f}z" fill="var(--pp-ink2)"/>')
    elif kind == 'tide':
        hi = 2 * math.pi * (start/360 + rise_pct/100)          # where high water falls on the dial
        deco = (f'<text x="{cx}" y="{cy + r*.62:.1f}" text-anchor="middle" class="il-s" style="fill:var(--pp-pillink);font-size:{r*.32:.1f}px">low</text>'
                f'<circle cx="{cx + (r-6)*math.sin(hi):.1f}" cy="{cy - (r-6)*math.cos(hi):.1f}" r="{r*.13:.1f}" fill="var(--pp-w2)"/>'
                f'<text x="{cx + (r+4)*math.sin(hi):.1f}" y="{cy - (r+4)*math.cos(hi):.1f}" text-anchor="{'end' if math.sin(hi) < 0 else 'start'}" class="il-s il-b il-h">high</text>')
    if dur:
        hand_attr = f'class="hand" style="transform-origin:{cx}px {cy}px;--r0:{start}deg;animation-duration:{dur}s"'
    else:
        hand_attr = f'id="{hid}" style="transform-origin:{cx}px {cy}px"'
    lab = f'<text x="{cx}" y="{cy + r + 12}" text-anchor="middle" class="il-s il-b il-h">{label}</text>' if label else ''
    return (f'<g {SH}><circle cx="{cx}" cy="{cy}" r="{r}" fill="var(--pp-pill)"/></g>{ticks}{deco}'
            f'<g {hand_attr}><line x1="{cx}" y1="{cy}" x2="{cx}" y2="{cy - r*.72:.1f}" stroke="var(--pp-accent)" stroke-width="2.4" stroke-linecap="round"/></g>'
            f'<circle cx="{cx}" cy="{cy}" r="2.4" fill="var(--pp-pillink)"/>{lab}')


# ---------------------------------------------------------------- storybook pieces (cute, cut-paper, no outlines)
def sb_cloud(x, y, s=1, delay=0):
    d = 'M6 30 a6 6 0 0 1 -2 -11 a11 11 0 0 1 14 -9 a15 15 0 0 1 28 -2 a11 11 0 0 1 14 12 a6 6 0 0 1 2 10 Z'
    return f'<g class="drift" style="animation-delay:-{delay}s" {SH}><path transform="translate({x} {y}) scale({s*.62:.3f})" d="{d}" fill="var(--pp-cloud)"/></g>'


def sb_sun(r=11, rays=True):
    """A storybook sun centered on 0,0: rounded rays and a soft highlight."""
    ray = ''.join(f'<rect x="{-r*.16:.1f}" y="{-r*1.95:.1f}" width="{r*.32:.1f}" height="{r*.5:.1f}" rx="{r*.16:.1f}" transform="rotate({i*30})"/>' for i in range(12)) if rays else ''
    return (f'<g fill="var(--pp-sun)" opacity=".8">{ray}</g><circle r="{r}" fill="var(--pp-sun)"/>')


def sb_tufts(xs, base, h=16, seed=3):
    """Round bushy clumps of dune grass in three greens. base: a number or a function of x."""
    import random as _r
    rnd = _r.Random(seed); out = ''
    for cx in xs:
        b = base(cx) if callable(base) else base
        for i, col in enumerate(('var(--pp-g2)', 'var(--pp-g1)', 'var(--pp-g3)')):
            for k in range(5):
                a = (-60 + k * 30 + rnd.uniform(-8, 8)) * .45; hh = rnd.uniform(.7, 1.05) * h * (1 - i * .18)
                out += (f'<path d="M{cx-1.3:.1f} {b:.1f} Q{cx-2:.1f} {b-hh*.6:.1f} {cx:.1f} {b-hh:.1f} Q{cx+2:.1f} {b-hh*.6:.1f} {cx+1.3:.1f} {b:.1f}Z" '
                        f'fill="{col}" transform="rotate({a:.0f} {cx:.1f} {b:.1f})"/>')
    return f'<g {SH}>{out}</g>'


def sb_flowers(pts):
    cols = ('var(--pp-pink)', 'var(--pp-white)', 'var(--pp-sun)')
    return ''.join(f'<circle cx="{x}" cy="{y}" r="1.9" fill="{cols[i % 3]}"/>' for i, (x, y) in enumerate(pts))


def sb_buoy(x, y, s=1, body='var(--pp-buoy)', band='var(--pp-accent)'):
    """The storybook buoy: round and shiny with a band and a glowing light. x, y is the waterline center."""
    return (f'<g transform="translate({x} {y}) scale({s})"><g {SH}>'
            f'<path d="M-15 0 A15 15 0 0 1 15 0 Q0 3.5 -15 0Z" fill="{body}"/>'
            f'<path d="M-14.8 -3 Q0 0 14.8 -3 L14.2 -5.6 Q0 -2.6 -14.2 -5.6Z" fill="{band}"/>'
            f'<ellipse cx="-6" cy="-10" rx="3" ry="1.8" fill="#fff" opacity=".7" transform="rotate(-35 -6 -10)"/>'
            f'<rect x="-4" y="-16.5" width="8" height="2.6" rx="1.3" fill="var(--pp-ink2)"/><rect x="-.8" y="-24" width="1.6" height="8" rx=".8" fill="var(--pp-ink2)"/></g>'
            f'<circle class="blink" cy="-25" r="3.2" fill="var(--pp-sun)" opacity=".4"/><circle cy="-25" r="2.2" fill="var(--pp-sun)"/></g>')


def sb_gull_sit(x, y, s=1):
    """A little gull sitting, facing left."""
    return (f'<g transform="translate({x} {y}) scale({s})" {SH}>'
            f'<path d="M-9 0 Q-11 -9 -3 -10 Q6 -11 10 -4 L16 -6 L11 0Z" fill="var(--pp-white)"/>'
            f'<path d="M-2 -7 Q6 -9 12 -3 Q4 -2 -2 -4Z" fill="var(--pp-rock)"/>'
            f'<circle cx="-6" cy="-12" r="5" fill="var(--pp-white)"/><circle cx="-7.5" cy="-13" r=".9" fill="var(--pp-ink2)"/>'
            f'<path d="M-11 -12 L-15 -11 L-11 -10.4Z" fill="var(--pp-sun)"/>'
            f'<path d="M-3 0 v3 M2 0 v3" stroke="var(--pp-sun)" stroke-width="1.2" stroke-linecap="round"/></g>')


def sb_gull_fly(x, y, s=1):
    return (f'<path transform="translate({x} {y}) scale({s})" d="M-10 -2 Q-5 -7 0 0 Q5 -7 10 -2" stroke="var(--pp-ink2)" stroke-width="1.6" fill="none" stroke-linecap="round"/>')


def sb_gull_glide(y, dur=30, delay=0, s=1, x0=-30, x1=350, rise=10):
    """A gull gliding across the picture on a gentle curve, its wings flapping with eased timing."""
    w = lambda k: (f'<path d="M0 0 C{k*3} -3.5 {k*7} -4 {k*10} -1.5" stroke="var(--pp-ink2)" stroke-width="{1.6/s:.2f}" fill="none" stroke-linecap="round">'
                   f'<animate attributeName="d" dur="1.7s" repeatCount="indefinite" calcMode="spline" keyTimes="0;0.5;1" keySplines=".45 0 .55 1;.45 0 .55 1" '
                   f'values="M0 0 C{k*3} -3.5 {k*7} -4 {k*10} -1.5;M0 0 C{k*3} .6 {k*7} 1.6 {k*9.6} 3.2;M0 0 C{k*3} -3.5 {k*7} -4 {k*10} -1.5"/></path>')
    mid = (x0 + x1) / 2
    path = f'M{x0} {y} C{x0 + (x1 - x0) * .3:.0f} {y - rise} {mid:.0f} {y + rise} {mid + (x1 - x0) * .15:.0f} {y} S{x1 - (x1 - x0) * .1:.0f} {y - rise * .6:.0f} {x1} {y}'
    return (f'<g><g transform="scale({s})">{w(1)}{w(-1)}</g>'
            f'<animateMotion dur="{dur}s" begin="{-delay}s" repeatCount="indefinite" path="{path}"/></g>')


def sb_tree(x, y, s=1):
    """A puffy, cloud-like tree: a cluster of round puffs on a short trunk."""
    return (f'<g transform="translate({x} {y}) scale({s})" {SH}><rect x="-1.5" y="-6" width="3" height="7" rx="1.5" fill="var(--pp-wood2)"/>'
            f'<g fill="var(--pp-g2)"><circle cx="-4.5" cy="-9.5" r="4.6"/><circle cx="4.5" cy="-9.5" r="4.6"/><circle cx="0" cy="-14" r="5.6"/><circle cx="0" cy="-8.5" r="4.8"/></g>'
            f'<circle cx="-2.4" cy="-15.4" r="2.2" fill="var(--pp-g1)"/><circle cx="-5.6" cy="-11" r="1.5" fill="var(--pp-g1)"/></g>')


def sb_light(x, y, s=1):
    """A tiny storybook Wood Island Light, drawn like the cover: a striped tower with a red gallery and cap, a glowing
    lantern, and a white cottage with a red roof and round window. Base center at x, y."""
    return (f'<g transform="translate({x} {y}) scale({s})" {SH}>'
            f'<rect x="-19" y="-11" width="15" height="11" rx="2.4" fill="var(--pp-white)"/>'
            f'<path d="M-21 -10 Q-21 -12 -19 -13.4 L-13 -18 Q-11.5 -19 -10 -18 L-4 -13.4 Q-2 -12 -2 -10Z" fill="var(--pp-red)"/>'
            f'<circle cx="-11.5" cy="-13" r="1.6" fill="var(--pp-sun)"/><rect x="-15" y="-7" width="3" height="3.4" rx="1" fill="var(--pp-sun)"/>'
            f'<path d="M-.5 0 L1.2 -24 L9.8 -24 L11.5 0Z" fill="var(--pp-white)"/>'
            f'<path d="M0 -6 L.35 -10.5 L10.65 -10.5 L11 -6Z M.8 -15 L1.05 -19 L9.95 -19 L10.2 -15Z" fill="var(--pp-red)"/>'
            f'<circle cx="5.5" cy="-12.6" r="1.1" fill="#3d7fa6"/>'
            f'<rect x="-1" y="-26.6" width="13" height="2.6" rx="1.3" fill="var(--pp-red)"/>'
            f'<rect x="1.4" y="-32.4" width="8.2" height="6" rx="1.6" fill="var(--pp-white)"/><rect x="2.6" y="-31.4" width="5.8" height="4" rx="1.2" fill="var(--pp-sun)"/>'
            f'<path d="M.6 -32 Q5.5 -38.6 10.4 -32Z" fill="var(--pp-red)"/><circle cx="5.5" cy="-37.6" r="1.2" fill="var(--pp-red)"/></g>')


def sb_ram_house(x, y, s=1):
    """The house on Ram Island (home of the seismometer), in cut paper."""
    return (f'<g transform="translate({x} {y}) scale({s})"><g {SH}><rect x="4" y="-27" width="5" height="12" rx="1" fill="#9aa4aa"/>'
            f'<path d="M-11 0 V-13 L0 -21 L11 -13 V0Z" fill="var(--pp-wood)"/><path d="M-13.5 -12 L0 -23 L13.5 -12 L11 -12 L0 -20 L-11 -12Z" fill="#2F6B4F"/></g>'
            f'<rect x="-7" y="-9" width="5" height="5" rx=".8" fill="var(--pp-foam)"/><rect x="2" y="-9" width="4.5" height="9" rx=".8" fill="var(--pp-wood2)"/></g>')


def sb_jetty(x0, x1, y, seed=5):
    """A granite-block jetty running out from the shore: two rows of flat, speckled paper blocks, lower toward its end."""
    import random as _r
    rng = _r.Random(seed); blocks = []; dots = []
    for row, (dy, h) in enumerate(((0, 7.5), (6.5, 7))):
        x = x0 - (4 if row else 0)
        while x < x1 - row * 6:
            w = rng.uniform(10, 14); drop = max(0, (x - (x1 - 24)) * .12)
            c = rng.choice(['#8f9aa0', '#9aa4aa', '#a5aeb3', '#87929a'])
            blocks.append(f'<rect x="{x:.1f}" y="{y + dy + drop:.1f}" width="{w - 1:.1f}" height="{h:.1f}" rx="2" fill="{c}"/>')
            for _ in range(3):
                dots.append(f'<circle cx="{x + rng.uniform(1.5, w - 2.5):.1f}" cy="{y + dy + drop + rng.uniform(1.5, h - 1.5):.1f}" r=".6" fill="#6b757b"/>')
            x += w
    return f'<g {SH}>{"".join(blocks)}</g><g opacity=".8">{"".join(dots)}</g>'


def sb_zoom(cx, cy, r, inner, cid, tx, ty):
    """A round zoom window onto something small, joined to where it really is by a dashed line."""
    import math as _m
    a = _m.atan2(ty - cy, tx - cx); ex, ey = cx + (r + 2.5) * _m.cos(a), cy + (r + 2.5) * _m.sin(a)
    return (f'<path d="M{ex:.1f} {ey:.1f} L{tx} {ty}" stroke="var(--pp-ink2)" stroke-width="1.1" stroke-dasharray="2.5 2.5" fill="none" opacity=".8"/>'
            f'<circle cx="{tx}" cy="{ty}" r="1.8" fill="var(--pp-ink2)"/>'
            f'<defs><clipPath id="{cid}"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath></defs>'
            f'<g {SH}><circle cx="{cx}" cy="{cy}" r="{r + 2.5}" fill="var(--pp-white)"/></g>'
            f'<g clip-path="url(#{cid})"><g transform="translate({cx} {cy})">{inner}</g></g>')


def sb_gauge(x, y, s=1):
    """A jetty wave gauge: a berry cylinder with black rounded ends, as on the gauge card."""
    return (f'<g transform="translate({x} {y}) scale({s})"><rect x="-6" y="-2.2" width="12" height="4.4" rx="2.2" fill="#1d2326"/>'
            f'<rect x="-4.4" y="-2.2" width="8.8" height="4.4" fill="#B8417A"/></g>')


ILL_DEFS = '''<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>
  <filter id="sh" x="-15%" y="-15%" width="130%" height="140%"><feDropShadow dx="0" dy="2.4" stdDeviation="2.1" style="flood-color:var(--pp-shadow);flood-opacity:var(--pp-shadowop)"/></filter>
  <filter id="sh2" x="-15%" y="-15%" width="130%" height="140%"><feDropShadow dx="0" dy="1.2" stdDeviation="1" style="flood-color:var(--pp-shadow);flood-opacity:var(--pp-shadowop)"/></filter>
  <marker id="m-acc" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 Z" fill="var(--pp-accent)"/></marker>
</defs></svg>'''

FRAME = 'class="svg il"'

# ------------------------------------------------------------------ 1. sea level: paper staff on a piling
SEA_SVG = f'''<div class="sl-wrap">
<svg viewBox="0 0 320 260" {FRAME} role="img" aria-label="A tide staff on a pier piling; the water climbs the staff as you drag the year slider. Height is exaggerated six times.">
  <rect width="320" height="260" fill="var(--pp-sky)"/>
  <g transform="translate(112 30)">{sb_sun(10)}</g>{sb_cloud(22, 24, 1.1)}{sb_cloud(240, 44, .8, 4)}{sb_gull_glide(68, 34, 6, .85)}{sb_gull_glide(56, 42, 22, .65)}
  <g {SH}><path d="M0 128 C40 104 90 108 130 122 C160 110 190 108 220 122 V260 H0Z" fill="var(--pp-g1)"/>
    <path d="M0 136 C50 120 110 126 170 136 V260 H0Z" fill="var(--pp-g2)"/></g>
  <g {SH}><rect x="198" y="-6" width="34" height="272" rx="8" fill="var(--pp-wood)"/><path d="M207 -6 V266 M222 -6 V266" stroke="var(--pp-wood2)" stroke-width="1.6" stroke-linecap="round" opacity=".45"/><rect x="172" y="6" width="24" height="260" rx="2" fill="var(--pp-card)"/></g>
  <g id="slsurf">
    <rect id="slwater" x="0" y="300" width="1" height="1" fill="none"/>
    {paperwave(0, 4, 40, 'var(--pp-w1)', 6, extra='opacity=".93"')}{paperwave(10, 4, 52, 'var(--pp-w2)', 8)}{paperwave(24, 3, 34, 'var(--pp-w3)', 5)}
  </g>
  <g id="ruler"></g>
  <line id="sl1912" x1="34" x2="140" y1="0" y2="0" stroke="var(--il-ink)" stroke-dasharray="5 4" stroke-width="1.2"/>
  <text id="sl1912t" x="36" y="0" class="il-l il-b il-h">1912 water level</text>
</svg>
<label class="slider"><span>Year: <b id="slyear">2025</b></span><input id="slr" type="range" min="1912" max="2025" step="1" value="2025" list="slpins"><datalist id="slpins"><option value="1912"></option><option value="1978"></option><option value="2018"></option><option value="2022"></option><option value="2024"></option></datalist></label>
<p class="sl-read" id="slread"></p></div>'''

# ------------------------------------------------------------------ 2. storm tide: Old Orchard Beach Pier
# Vertical scale: 0.6 to 6.1 m above MLLW over 220 px (same mapping as stDraw in gen.py). The pier deck height is approximate
# (about 18 ft above MLLW, roughly 12 to 15 ft above the sand); the sand line slopes from about 7 ft at the shore to 2 ft offshore.
def _yo(m): return 240 - (m - 0.6) / 5.5 * 220
_deck = _yo(18 * 0.3048)
def _sand(x): return _yo(7 * 0.3048) + (_yo(2 * 0.3048) - _yo(7 * 0.3048)) * x / 320
STORM_SVG = f'''<div class="st-wrap">
<svg viewBox="0 0 320 260" {FRAME} role="img" aria-label="The Old Orchard Beach Pier on its pilings over the beach. The water rises to the level you pick; even the record storm tide stays below the deck, though storm waves on top of it reach the pier.">
  <rect width="320" height="260" fill="var(--pp-sky)"/>
  {sb_gull_glide(22, 30, 4, .85)}{sb_gull_glide(58, 38, 19, .65)}{sb_gull_glide(36, 46, 33, .5)}
  <g {SH}>
    {''.join(f'<rect x="{x}" y="{_deck}" width="7" height="{_sand(x)-_deck+6:.1f}" rx="3.5" fill="var(--pp-wood2)"/>' for x in range(14, 320, 30))}
    <path d="{' '.join(f'M{x} {_deck+4} L{x+30} {_sand(x+30)-4:.1f} M{x+30} {_deck+4} L{x} {_sand(x)-4:.1f}' for x in range(17, 290, 60))}" stroke="var(--pp-wood2)" stroke-width="2" opacity=".7"/>
    <rect x="-4" y="{_deck-5}" width="330" height="10" rx="5" fill="var(--pp-wood)"/>
    {''.join(f'<rect x="{x-1.3}" y="{_deck-17}" width="2.6" height="12" rx="1.3" fill="var(--pp-white)"/><circle cx="{x}" cy="{_deck-17}" r="2.2" fill="var(--pp-white)"/>' for x in range(78, 320, 16))}
    <rect x="70" y="{_deck-14}" width="252" height="2.6" rx="1.3" fill="var(--pp-white)"/>
    <rect x="10" y="{_deck-21}" width="54" height="16" rx="4" fill="var(--pp-white)"/>
    <path d="M6 {_deck-19} L37 {_deck-33} L68 {_deck-19}Z" fill="var(--pp-red)" stroke="var(--pp-red)" stroke-width="4" stroke-linejoin="round"/>
    {''.join(f'<circle cx="{x}" cy="{_deck-12}" r="3.4" fill="var(--pp-sun)"/>' for x in (22, 37, 52))}
  </g>
  <g id="stsurf">
    <rect id="stwater" x="0" y="300" width="1" height="1" fill="none"/>
    {paperwave(0, 4, 40, 'var(--pp-w1)', 6, extra='opacity=".8"')}{paperwave(10, 4, 52, 'var(--pp-w2)', 8, extra='opacity=".75"')}{paperwave(24, 3, 34, 'var(--pp-w3)', 5, extra='opacity=".75"')}
  </g>
  <g {SH}><path d="M0 {_sand(0):.1f} L320 {_sand(320):.1f} V262 H0Z" fill="var(--pp-sand)"/></g>
  {sb_tufts([6, 20, 34], lambda x: _sand(x) + 4, 15, 5)}{sb_flowers([(14, _sand(14) + 6), (28, _sand(28) + 7)])}
  <g id="stticks"></g>
  {tab(8, 247, 262, 'Old Orchard Beach Pier (deck height approx.)', anchor='start', h=18, cls='il-s il-b')}
</svg>
<div class="st-btns" id="stbtns"></div><p class="sl-read" id="stread"></p></div>'''

# ------------------------------------------------------------------ 3. sand: Saco Bay from Camp Ellis to Old Orchard Beach
# Real shoreline (OpenStreetMap coastline, jetties and pier; built by sandmap.py), north up, about 34 px per km.
# OSM closes the coastline across the river mouth, so the Saco River channel inside the jetties is hand-traced.
import sandmap as _sandmap  # noqa: E402
_SM = _sandmap.build()
_cx = {int(k): v for k, v in _SM['coast_x'].items()}
# Three swells, each a set of paper crest lines moving the way it really travels: from the east (heading west),
# east-southeast (heading west-northwest) and southeast (heading northwest). rotate(+a) turns the westward set clockwise.
def _swell(rot, op, dur, sw, mask):
    lines = ''.join(f'<path d="M{x} -160 q-3.5 10 0 20 ' + 't0 20 ' * 31 + f'" />' for x in range(40, 470, 30))
    return (f'<g mask="url(#{mask})"><g transform="rotate({rot} 230 140)"><g class="crests" style="animation-duration:{dur}s">'
            f'<g fill="none" stroke="var(--pp-foam)" stroke-width="{sw}" stroke-linecap="round" opacity="{op}">{lines}</g></g></g></g>')
def _lane(mid, y0, y1, y2, y3):   # a soft vertical band: 0 at y0, 1 from y1 to y2, 0 at y3
    return (f'<linearGradient id="{mid}g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="282">'
            f'<stop offset="{y0/282:.3f}" stop-color="#fff" stop-opacity="0"/><stop offset="{y1/282:.3f}" stop-color="#fff"/>'
            f'<stop offset="{y2/282:.3f}" stop-color="#fff"/><stop offset="{y3/282:.3f}" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<mask id="{mid}" maskUnits="userSpaceOnUse" x="0" y="0" width="320" height="282"><rect width="320" height="282" fill="url(#{mid}g)"/></mask>')
_LANES = _lane('swE', -1, 0, 96, 122) + _lane('swESE', 100, 124, 150, 176) + _lane('swSE', 154, 180, 282, 283)
_bands = _swell(0, .6, 9, 2.4, 'swE') + _swell(22.5, .6, 10, 2.4, 'swESE') + _swell(45, .6, 11, 2.4, 'swSE')
_pt = _SM['pts']
# stations on the sand map: small rings in each instrument's color, like the markers on the home map
_STN_COL = {'wave': '#FFC425', 'wq': '#F26649', 'wx': '#0096D6', 'marsh': '#2E9B80', 'radar': '#675894', 'gauge': '#B8417A'}
_STATIONS = [('camp-ellis', 'wave', -70.36053, 43.4727), ('biddeford-pool', 'wave', -70.3492272, 43.4376128),
             ('wood-island', 'wq', -70.317699, 43.455593), ('jordan-point', 'wq', -70.389691, 43.460893),
             ('old-orchard-beach', 'wq', -70.379113, 43.497213), ('fathom-buoy', 'wq', -70.3509, 43.4769),
             ('ram-island', 'wx', -70.356328, 43.467126), ('ram-island-radar', 'radar', -70.356464, 43.467048),
             ('une-363-woods', 'wx', -70.41054, 43.45727), ('biddeford-pool-marsh', 'marsh', -70.372845, 43.453479),
             ('great-pond', 'marsh', -70.348578, 43.44379),
             ('jetty-west', 'gauge', -70.3752, 43.4632), ('jetty-east', 'gauge', -70.3716, 43.4626)]
def _ring(x, y, col, r=3.6, sw=2.2):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#FFFFFF" stroke="{col}" stroke-width="{sw}"/>'
def _stn_rings():
    out = []
    for slug, kind, lon, lat in _STATIONS:
        x, y = _sandmap.P(lon, lat)
        if slug == 'ram-island-radar':
            x += 5.5                         # the radar shares Ram Island with the weather station: sit it alongside
        if 0 <= x <= 320 and 0 <= y <= 282:
            out.append(_ring(x, y, _STN_COL[kind], 1.7, 1.4) if kind == 'gauge' else _ring(x, y, _STN_COL[kind]))
    return '<g filter="url(#sh)">' + ''.join(out) + '</g>'
_STN_RINGS = _stn_rings()
SAND_SVG = f'''<svg viewBox="0 0 320 282" {FRAME} role="img" aria-label="Map of Saco Bay from Biddeford Pool and Camp Ellis north to Old Orchard Beach. Waves arrive from the east, east-southeast, and southeast and push sand north along the beach, away from the Camp Ellis jetties.">
  <rect width="320" height="282" fill="var(--pp-w3)"/>
  <defs>{_LANES}</defs>
  <rect width="320" height="282" fill="var(--pp-w2)" opacity=".35"/>
  {_bands}
  <path d="{_SM['beach']}" fill="none" stroke="var(--pp-w1)" stroke-width="16" stroke-linejoin="round" opacity=".9"/>
  <path d="{_SM['beach']}" fill="none" stroke="var(--pp-sand)" stroke-width="7" stroke-linejoin="round"/>
  <g {SH}><path d="{_SM['land']}" fill="var(--pp-g1)"/>{''.join(f'<path d="{p}" fill="var(--pp-g1)"/>' for p in _SM['islands'])}</g>
  <path d="{_SM['river']}" fill="var(--pp-river)"/>
  <g {SH}>{''.join(f'<path d="{p}" fill="var(--pp-rock)" stroke="var(--pp-rock)" stroke-width="3.2" stroke-linejoin="round"/>' for p in _SM['jetties'])}{''.join(f'<path d="{p}" fill="var(--pp-wood)" stroke="var(--pp-wood2)" stroke-width="1.6"/>' for p in _SM['pier'])}</g>
  <g>{''.join(f'<circle r="2.1" fill="var(--pp-grain)"><animateMotion dur="12s" begin="-{i*1:.2f}s" repeatCount="indefinite" path="{_SM['grains']}"/></circle>' for i in range(12))}</g>
  {sb_light(*_sandmap.P(-70.3292, 43.4566), .55)}
  {_STN_RINGS}
  {arrow(_cx[170] + 18, 170, _cx[120] + 16, 118, w=5, head=11, hw=7)}
  <g stroke="var(--sw-arrow)" stroke-width="1.3" stroke-linecap="round" fill="none">
    <path d="M306 84 L268 84 M273 80.5 L268 84 L273 87.5"/>
    <path d="M306 128 L270.9 113.5 M276.6 113.2 L270.9 113.5 L273.9 118.3"/>
    <path d="M306 176 L279.2 149.2 M284.5 150.8 L279.2 149.2 L280.8 154.5"/>
  </g>
  <g style="fill:var(--sw-arrow);font:700 8.5px var(--f-body)"><text x="270" y="79">E</text><text x="272" y="108">ESE</text><text x="284" y="146">SE</text></g>
  <text x="262" y="68" text-anchor="middle" style="fill:var(--sw-arrow);font:700 8.5px var(--f-body)">waves from</text>
  {tab(116, 100, 100, 'Sand drifts north', anchor='start', h=16, cls='il-s il-b il-xs')}
  {tab(172, 176, 126, 'Camp Ellis: loses sand', anchor='start', h=16, cls='il-s il-b il-xs')}<path d="M176 182 L{_pt['campellis'][0]+2:.1f} {_pt['campellis'][1]:.1f}" stroke="var(--pp-card)" stroke-width="1.2" stroke-dasharray="2 3"/>
  {tab(8, 96, 70, 'Ferry Beach', anchor='start', h=15, cls='il-s il-b il-xs')}
  {tab(8, 22, 104, 'Old Orchard Beach', anchor='start', h=15, cls='il-s il-b il-xs')}<path d="M112 22 L{_pt['oob'][0]:.1f} {_pt['oob'][1]+4:.1f}" stroke="var(--pp-card)" stroke-width="1.2" stroke-dasharray="2 3"/>
  {tab(8, 152, 66, 'Saco River', anchor='start', h=15, cls='il-s il-b il-xs')}
  <g transform="translate(298 20)" {SH}><circle r="11" fill="var(--pp-pill)"/><path d="M0 -10 L4 3 L0 1 L-4 3Z" fill="var(--pp-accent)"/><text y="11" text-anchor="middle" class="il-s" style="fill:var(--pp-pillink);font-size:8px">N</text></g>
  <g transform="translate(236 266)"><path d="M0 0 H{_SM['K']*0.0090:.1f}" stroke="var(--pp-card)" stroke-width="3" stroke-linecap="round"/><text x="{_SM['K']*0.0045:.1f}" y="-5" text-anchor="middle" class="il-s il-b il-h">1 km</text></g>
</svg>'''

# ------------------------------------------------------------------ 4. layers: the Camp Ellis mooring in paper bands
_ly = [(50, 112), (112, 168), (168, 226)]
LAYER_SVG = f'''<div class="ly-wrap"><svg viewBox="0 0 320 240" {FRAME} role="img" aria-label="The Camp Ellis mooring with three temperature sensors; each paper band is colored by that month's average temperature at its depth">
  <defs><linearGradient id="lyg"><stop id="lys1"/><stop id="lys2"/><stop id="lys3"/></linearGradient></defs>
  <rect width="320" height="240" fill="var(--pp-sky)"/>
  <g transform="translate(150 24)">{sb_sun(10)}</g>{sb_cloud(30, 10, .9)}
  {''.join(f'<g {SH}><path id="lyb{j+1}" class="lyb" d="{wv(y0, 3 if j == 0 else 2, 44 if j == 0 else 60)} V{y1+6} H-60 Z" style="--wl:{44 if j == 0 else 60}px"/></g>' for j, (y0, y1) in enumerate(_ly))}
  <g {SH}><path d="M0 226 C60 222 120 228 180 224 C240 220 290 226 320 224 V240 H0Z" fill="var(--pp-sand)"/></g>
  <path d="M246 56 V218" stroke="var(--pp-ink2)" stroke-width="1.4"/>
  <g class="bob">{sb_buoy(246, 52, 1.45)}</g>
  <g {SH}><rect x="237" y="216" width="18" height="10" rx="3" fill="var(--pp-rock)"/>{''.join(f'<rect x="240.5" y="{y-7}" width="11" height="14" rx="4" fill="var(--pp-card)"/>' for y in (82, 138, 194))}</g>
  {''.join(tab(22, y, 196, '', anchor='start', tid=f'lyt{j+1}') for j, y in enumerate((82, 138, 194)))}
</svg><div class="st-btns" id="lybtns"></div><p class="sl-read" id="lyread"></p></div>'''


# ------------------------------------------------------------------ 5. estuary: ocean paper waves slide up the river
# Shoreline traced from a map of the Saco River mouth (north up, about 1 px = 6 m): the river enters from the
# northwest, widens into the basin and leaves past the Camp Ellis jetty; the buoy sits in the cove west of Jordan Point.
_south = 'M0 86 L53 90 L64 102 L90 112 L99 133 L112 131 L121 116 L118 103 L123 100 L127 104 L126 115 L136 114 L160 125 L184 128 L200 126 L216 118 L240 117 L256 115 L288 112 L312 124 L320 127 V204 H0 Z'
_north = 'M50 -2 C66 10 80 22 100 34 C116 40 132 44 150 50 L158 52 L162 47 L167 52 L185 56 L190 52 L198 43 L206 42 L210 52 L214 64 L219 82 L223 84 L240 68 L272 67 L262 54 L232 22 L218 -2 Z'
_west = 'M0 -2 H10 L24 52 L0 62 Z'
_ow = ''.join(f'<path d="M{dx} -10 q-10 12 0 24 t0 24 t0 24 t0 24 t0 24 t0 24 t0 24 t0 24 t0 24 V240 H520 V-10Z" fill="var(--pp-{c})"/>' for dx, c in ((0, 'w1'), (18, 'w2'), (40, 'w3')))
RIVER_SVG = f'''<div class="sl-wrap"><svg viewBox="0 0 320 250" {FRAME} role="img" aria-label="Paper map of the Saco River mouth, north up: the river enters from the northwest, widens past Jordan Point and leaves past the Camp Ellis jetty. Ocean water slides upriver on the rising tide and back out on the falling tide; drag the time slider to play two real days at the UNE buoy in the cove west of Jordan Point.">
  <defs><linearGradient id="estg"><stop id="es1"/><stop id="es2"/></linearGradient></defs>
  <rect width="320" height="204" fill="var(--pp-river)"/>
  <g class="estwaves" {SH}>{_ow}</g>
  <g id="estflow" class="estflow" fill="none" stroke="var(--pp-foam)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" opacity=".8">{''.join(f'<path d="M{x} {y} l6 4.5 l-6 4.5"/>' for x, y in [(150,80),(176,82),(202,92),(232,88),(262,84),(292,86)])}</g>
  <path id="estfront" d="M0 0" stroke="none" fill="none"/>
  <g {SH}>
    <path d="{_south}" fill="var(--pp-g1)"/>
    <path d="M0 120 C40 118 70 130 92 140 L104 150 C150 146 200 140 250 136 C280 134 300 140 320 146 V204 H0Z" fill="var(--pp-g2)"/>
    <path d="{_north}" fill="var(--pp-g1)"/>
    <path d="M232 22 L262 54 L272 67 L264 68 L254 56 L226 24 L214 -2 H220Z" fill="var(--pp-sand)"/>
    <path d="M70 -2 C86 8 104 20 124 28 C150 36 180 34 206 30 L214 -2Z" fill="var(--pp-g2)"/>
    <path d="{_west}" fill="var(--pp-g1)"/>
  </g>
  <g {SH}><rect x="268" y="62" width="30" height="8" rx="4" transform="rotate(-14 268 66)" fill="var(--pp-rock)"/></g>
  {''.join(sb_tufts([x + 2], y + 1, 13, i) for i, (x, y) in enumerate([(84,20),(110,30),(140,38),(166,40),(126,34)]))}
  {sb_tree(16, 112, .8)}{sb_tree(306, 158, .8)}{sb_tree(212, 160, .7)}{sb_tree(236, 10, .7)}{sb_flowers([(140, 196), (154, 192), (290, 196), (30, 196)])}
  <g class="bob">{sb_buoy(106, 126, .5, body='#F26649', band='var(--pp-white)')}</g>
  {tab(50, 172, 80, 'UNE buoy', h=18, cls='il-s il-b')}<path d="M70 163 L102 127" stroke="var(--pp-card)" stroke-width="1.5" stroke-dasharray="2 3"/>
  {tab(160, 146, 74, 'Jordan Point', h=18, cls='il-s il-b')}<path d="M150 137 L126 108" stroke="var(--pp-card)" stroke-width="1.5" stroke-dasharray="2 3"/>
  {tab(46, 70, 66, 'Saco River', h=18, cls='il-s il-b')}
  {tab(232, 12, 64, 'Camp Ellis', h=18, cls='il-s il-b')}
  {tab(296, 36, 46, 'Saco Bay', h=18, cls='il-s il-b')}
  {tab(250, 176, 78, 'UNE campus', h=18, cls='il-s il-b')}
  <g transform="translate(300 186)" {SH}><circle r="11" fill="var(--pp-pill)"/><path d="M0 -8 L3.2 2.4 L0 .8 L-3.2 2.4Z" fill="var(--pp-accent)"/></g>
  <g transform="translate(0 204)"><rect width="320" height="46" fill="var(--pp-pill)"/>
    <text x="312" y="12" text-anchor="end" class="il-s" style="fill:var(--pp-pillink)">more ocean</text><text x="312" y="42" text-anchor="end" class="il-s" style="fill:var(--pp-pillink)">more river</text>
    <path id="estline" fill="none" stroke="var(--pp-w3)" stroke-width="1.8"/>
    <line id="estcur" y1="3" y2="43" stroke="var(--pp-accent)" stroke-width="1.6"/><circle id="estdot" r="4" fill="var(--pp-accent)"/></g>
</svg>
<div class="sl-row"><button type="button" class="playbtn" id="estplay" aria-label="Play the two days">▶</button><label class="slider"><span>Time</span><input id="estr" type="range" min="0" max="48" value="0" step="1"></label></div>
<p class="sl-read" id="estread"></p><p class="sl-note">Each step is one hour of real time. The tide takes about six hours to come in and six to go out, so the two days hold four high tides.</p></div>'''

# ------------------------------------------------------------------ 6. algae: paper plankton dim under the noon sun
def _halton(i, b):
    f, r = 1, 0
    while i > 0:
        f /= b; r += f * (i % b); i //= b
    return r
def _cell(i):
    r = _halton(i + 1, 5)
    x, y = 16 + 288 * _halton(i + 1, 2), 140 + 64 * _halton(i + 1, 3)
    if i % 3 == 0:
        return ''.join(f'<circle cx="{x + k*6.5:.1f}" cy="{y + k*1.5:.1f}" r="3"/>' for k in range(3))
    if i % 3 == 1:
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{3.2 + r*2:.1f}"/><circle cx="{x-1.2:.1f}" cy="{y-1.3:.1f}" r="1" fill="#fff" opacity=".7"/>'
    return f'<path d="M{x-6:.1f} {y:.1f} q6 -5 12 0 q-6 5 -12 0 z"/>'
# Algae timing. One loop = one day (10 s), starting at local midnight. Glow and the sensor bar follow the median
# chlorophyll for each hour at Wood Island; the sun follows the average sunrise (6:34), solar noon (12:32) and
# sunset (6:31 pm, EDT) for the sensor record, Sep 12 to Oct 13, at 43.46 N.
_hm = R['chl']['Wood Island']['h_med']; _mx = max(_hm)
_KF = ('@keyframes glowWI{' + ' '.join(f'{h/24*100:.2f}%{{opacity:{0.3+0.7*v/_mx:.3f}}}' for h, v in enumerate(_hm)) + f' 100%{{opacity:{0.3+0.7*_hm[0]/_mx:.3f}}}}}'
       '@keyframes meterWI{' + ' '.join(f'{h/24*100:.2f}%{{transform:scaleX({v/_mx:.3f})}}' for h, v in enumerate(_hm)) + f' 100%{{transform:scaleX({_hm[0]/_mx:.3f})}}}}'
       '.glow{animation-name:glowWI}.meter{animation-name:meterWI}')
_SUN_BEGIN = -(10 - 12.54 / 24 * 10 + 5)   # puts the top of the orbit (noon) at 12:32
ALGAE_SVG = f'''<svg viewBox="0 0 320 240" {FRAME} role="img" aria-label="As the sun crosses the sky, the algae's glow (what the sensor reads) dims at midday and recovers by evening">
  <rect width="320" height="122" class="jsky" fill="var(--pp-sky)"/>
  <g class="jstars" fill="#fff" opacity="0">{''.join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for x, y, r in [(30,14,1),(80,40,.8),(120,12,1.1),(176,30,.8),(210,8,1),(262,44,.9),(300,20,1),(150,58,.7),(60,70,.7),(240,74,.8)])}</g>
  {sb_cloud(40, 30, .8)}{sb_cloud(220, 18, .7, 5)}
  <g class="jsun" data-orbit="160 124 142 104" transform="translate(160 20)">{sb_sun(11)}</g>
  <g>{paperwave(118, 3, 40, 'var(--pp-w1)', 6)}{paperwave(126, 3, 52, 'var(--pp-w2)', 8)}{paperwave(140, 2, 34, 'var(--pp-w3)', 5)}</g>
  <g class="bob">{sb_buoy(276, 121, .62, body='#F26649', band='var(--pp-white)')}</g>
  <g class="jglow" fill="var(--pp-chl)" filter="url(#sh2)">{''.join(_cell(i) for i in range(22))}</g>
  <g {SH}><rect x="8" y="212" width="304" height="22" rx="11" fill="var(--pp-pill)"/></g>
  <text x="20" y="227" class="il-s il-b" style="fill:var(--pp-pillink)">Wood Island sensor</text>
  <rect x="136" y="220" width="164" height="6" rx="3" fill="var(--pp-track)"/><rect x="136" y="220" width="164" height="6" rx="3" fill="var(--pp-chl2)" class="jmeter"/>
</svg>'''

# ------------------------------------------------------------------ 7. marsh: floods in fast, drains slowly
_mud = 'M0 132 C40 130 80 134 108 138 C120 152 126 170 140 176 C152 180 168 180 180 176 C194 170 200 152 212 138 C240 134 280 130 320 132 L320 200 L0 200 Z'
MARSH_SVG = f'''<svg viewBox="0 0 320 200" {FRAME} role="img" aria-label="Paper cross-section of a marsh creek: the tide floods in over {mr['rise']:.1f} hours and drains out over {mr['fall']:.1f} hours">
  <rect width="320" height="200" fill="var(--pp-sky)"/>
  <g class="marshwater">{paperwave(120, 3, 40, 'var(--pp-w1)', 6, 90, 'opacity=".95"')}{paperwave(128, 3, 52, 'var(--pp-w2)', 8, 90)}</g>
  <g {SH}><path d="{_mud}" fill="var(--pp-s1)"/>
    <path d="M0 152 C60 150 100 156 116 162 C126 178 150 190 160 190 C176 190 196 178 206 162 C222 156 260 150 320 152 V200 H0Z" fill="var(--pp-s2)"/>
    <path d="M0 132 C40 130 80 134 108 138 L104 126 C80 120 40 121 0 123Z M212 138 C240 134 280 130 320 132 V123 C280 121 240 120 216 126Z" fill="var(--pp-g2)"/>
</g>
  {sb_tufts(list(range(8, 104, 15)) + list(range(222, 318, 15)), lambda x: 128 if x < 160 else 128, 15, 7)}
  {sb_flowers([(20, 131), (50, 133), (86, 130), (240, 131), (272, 133), (304, 130)])}
  {tab(14, 26, 176, f'Floods in {mr["rise"]:.1f} h · drains {mr["fall"]:.1f} h', anchor='start')}
  <rect x="22" y="44" width="160" height="7" rx="3.5" fill="var(--pp-track)"/><rect x="22" y="44" width="{160*rise_pct/100:.1f}" height="7" rx="3.5" fill="var(--pp-w2)"/>
  <text x="22" y="64" class="il-s il-h">one tide, {mr['rise'] + mr['fall']:.1f} h</text>
  <g transform="translate(222 26)">{sb_sun(7)}</g>
  {clock(282, 44, 24, 'tide', dur=12.5, start=180, label='tide clock')}
</svg>'''

# ------------------------------------------------------------------ 8. soil: paper strata with paper thermometers
_A0 = so['amp'][0]
_rows = list(zip([4, 10, 20, 45], [so['amp'][0], so['amp'][1], so['amp'][2], so['amp'][5]], [lag[0], lag[1], lag[2], lag[5]], [72, 106, 142, 196]))
def _therm(y, amp, pk):
    hw = 0.46 * amp / _A0
    delay = ((pk / 24 * 10 - 5) % 10) - 10
    ticks = ''.join(f'<line x1="{x}" y1="{y-5.5}" x2="{x}" y2="{y-3.5}" stroke="var(--pp-pillink)" stroke-width=".7" opacity=".6"/>' for x in range(206, 292, 10))
    return (f'<rect x="192" y="{y-5.5}" width="102" height="11" rx="5.5" fill="var(--pp-card)" stroke="var(--pp-pillink)" stroke-width=".9"/>'
            f'<rect class="jtherm" x="196" y="{y-2.5}" width="94" height="5" rx="2.5" fill="var(--pp-accent)" data-hw="{hw:.3f}" data-pk="{pk:.2f}"/>'
            f'<circle cx="190" cy="{y}" r="8" fill="var(--pp-card)" stroke="var(--pp-pillink)" stroke-width=".9"/><circle cx="190" cy="{y}" r="5.5" fill="var(--pp-accent)"/>'
            f'<rect x="188" y="{y-2.5}" width="10" height="5" fill="var(--pp-accent)"/>' + ticks)
SOIL_SVG = f'''<svg viewBox="0 0 320 230" {FRAME} role="img" aria-label="Paper soil layers: the day's warmth makes the shallow thermometer swing a lot, deeper ones less and later">
  <rect width="320" height="48" class="jsky" fill="var(--pp-sky)"/>
  <g class="jstars" fill="#fff" opacity="0">{''.join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for x, y, r in [(40,10,1),(96,22,.8),(170,8,1.1),(236,18,.8),(290,9,1),(130,30,.7),(270,34,.7)])}</g>
  <g class="jsun" data-orbit="160 56 142 46" transform="translate(160 12)">{sb_sun(10)}</g>
  {sb_cloud(150, 6, .7)}
  <g {SH}><rect y="46" width="320" height="184" fill="var(--pp-s1)"/>
    <path d="M0 90 C80 86 160 92 320 88 V230 H0Z" fill="var(--pp-s2)"/><path d="M0 124 C90 120 180 126 320 122 V230 H0Z" fill="var(--pp-s3)"/>
    <path d="M0 170 C80 166 200 172 320 168 V230 H0Z" fill="var(--pp-s4)"/>
    <path d="M0 46 C40 40 80 42 120 44 C180 40 260 42 320 44 V52 H0Z" fill="var(--pp-g2)"/></g>
  {''.join(sb_tree(x, 46, k) for x, k in ((22, .95), (74, 1.15), (138, .9), (196, 1.2), (258, 1.0), (304, .85)))}
  {sb_tufts(list(range(10, 320, 26)), 47, 12, 9)}{sb_flowers([(24, 49), (62, 50), (116, 49), (178, 50), (232, 49), (296, 50)])}
  {''.join(f'<g {SH}><rect x="14" y="{y-13}" width="292" height="26" rx="13" fill="var(--pp-pill)"/></g>'
           f'<text x="26" y="{y-1}" class="il-l il-b" style="fill:var(--pp-pillink)">{dep} cm</text>'
           f'<text x="26" y="{y+9}" class="il-s" style="fill:var(--pp-pillink);font-size:9px">±<tspan data-dtemp="{amp:.3f}"></tspan> · peaks ~{int(pk)%12 or 12} {"am" if int(pk)%24<12 else "pm"}</text>'
           + _therm(y, amp, pk)
           for dep, amp, pk, y in _rows)}
</svg>'''

# ------------------------------------------------------------------ 9. waves: swell from far away, chop from the local wind
def storm_cloud(x, y, s=1):
    d = 'M6 30 a6 6 0 0 1 -2 -11 a11 11 0 0 1 14 -9 a15 15 0 0 1 28 -2 a11 11 0 0 1 14 12 a6 6 0 0 1 2 10 Z'
    drop = 'M0 0 C1.4 2.4 3 4.2 3 6 A3 3 0 0 1 -3 6 C-3 4.2 -1.4 2.4 0 0Z'   # a teardrop: pointed top, round bottom
    rain = ''.join(f'<g transform="translate({x+10+i*9} {y+30*s+(i%2)*6})"><path class="raindrop" style="animation-delay:-{i*.37:.2f}s" d="{drop}" fill="var(--pp-w2)"/></g>' for i in range(5))
    return f'{rain}<g {SH}><path transform="translate({x} {y}) scale({s})" d="{d}" fill="#9fb0ba"/></g>'

def island_radar(x, y, hill=True):
    return ((f'<g {SH}><path d="M{x-44} {y} Q{x-6} {y-22} {x+40} {y}Z" fill="var(--pp-g2)"/><path d="M{x-30} {y} Q{x-4} {y-12} {x+24} {y}Z" fill="var(--pp-g1)"/>' if hill else f'<g {SH}>')
            + f'<rect x="{x-2}" y="{y-34}" width="4" height="22" rx="2" fill="var(--pp-white)"/><rect x="{x-6}" y="{y-14}" width="12" height="6" rx="2" fill="var(--pp-white)"/></g>'
            f'<g class="radarbar" style="transform-origin:{x}px {y-36}px"><rect x="{x-13}" y="{y-38}" width="26" height="4" rx="2" fill="var(--pp-accent)"/></g>'
            f'<circle cx="{x}" cy="{y-36}" r="2" fill="var(--pp-ink2)"/>'
            + ''.join(f'<path d="M{x+10+k*5} {y-46-k*3} a{8+k*5} {8+k*5} 0 0 1 {6+k*3} {8+k*5}" stroke="var(--pp-accent)" stroke-width="1.3" fill="none" opacity="{.7-k*.2:.1f}" class="radarping" style="animation-delay:{k*.4:.1f}s"/>' for k in range(3)))

def wind_lines():
    return ''.join(f'<path class="drift" style="animation-delay:-{i*2}s" d="M{x} {y} q10 -6 20 0 t20 0 q8 -4 6 -10" stroke="#fff" stroke-width="2" fill="none" stroke-linecap="round" opacity=".9"/>' for i, (x, y) in enumerate([(150, 52), (172, 66), (140, 78)]))

WAVES_SVG = f'''<svg viewBox="0 0 320 250" {FRAME} role="img" aria-label="Long, slow swells roll in from a storm far away on the left; short, choppy waves are whipped up by the local wind on the right. The Camp Ellis wave buoy rides them, and the Ram Island radar watches from its island.">
  <rect width="320" height="250" fill="var(--pp-sky)"/>
  {storm_cloud(14, 18, 1.05)}{sb_cloud(150, 18, .8, 3)}
  <g transform="translate(286 30)">{sb_sun(9)}</g>
  {wind_lines()}
  <g {SH}><path d="M188 128 C204 100 232 90 258 90 C286 90 306 102 322 118 V128Z" fill="var(--pp-g2)"/><path d="M206 110 C224 98 246 94 262 94 C284 94 300 100 314 110 C286 104 236 104 206 110Z" fill="var(--pp-g1)"/></g>
  {island_radar(240, 106, hill=False)}
  {sb_ram_house(276, 99, .75)}
  <g>{paperwave(120, 7, 150, 'var(--pp-w3)', 12)}</g>
  <g>{paperwave(146, 6, 120, 'var(--pp-w2)', 10)}</g>
  <g class="bob">{sb_buoy(132, 166, .9)}</g>
  <g>{paperwave(168, 2.6, 22, 'var(--pp-w1)', 3)}</g>
  <g>{paperwave(198, 2.2, 18, 'var(--pp-w1)', 2.6, 60, 'opacity=".75"')}</g>
  {tab(64, 86, 112, 'Swell: from far away', h=18, cls='il-s il-b')}
  {tab(250, 196, 128, 'Chop: from today’s wind', h=18, cls='il-s il-b')}
  {tab(132, 228, 106, 'Camp Ellis buoy', h=18, cls='il-s il-b')}
  {tab(262, 146, 70, 'Ram Island', h=16, cls='il-s il-b il-xs')}
</svg>'''



# ------------------------------------------------------------------ 0. meet the instruments: the bay from the woods to the open sea
def _wx_tower(x, y, s=1):
    """A little weather station: mast, spinning cups, and a wind vane."""
    return (f'<g transform="translate({x} {y}) scale({s})"><g {SH}><rect x="-1.4" y="-34" width="2.8" height="34" rx="1.4" fill="var(--pp-white)"/>'
            f'<rect x="-6" y="-14" width="12" height="8" rx="2" fill="var(--pp-white)"/><rect x="0" y="-27.7" width="11" height="1.4" rx=".7" fill="var(--pp-ink2)"/><path d="M10 -31 L15 -27 L10 -23Z" fill="var(--pp-accent)"/><rect x="-3" y="-28.6" width="3.4" height="3.2" rx="1" fill="var(--pp-ink2)"/></g>'
            f'<g transform="translate(0 -36)"><g class="radarbar" style="transform-origin:0px 0px;animation-duration:1.1s">'
            f'<rect x="-8" y="-.6" width="16" height="1.2" rx=".6" fill="var(--pp-ink2)"/><circle cx="-8" cy="0" r="2.2" fill="#0096D6"/><circle cx="8" cy="0" r="2.2" fill="#0096D6"/></g>'
            f'<circle cx="0" cy="0" r="1.6" fill="var(--pp-ink2)"/></g></g>')

def _marsh_post(x, y):
    return (f'<g {SH}><rect x="{x-1.6}" y="{y-24}" width="3.2" height="30" rx="1.6" fill="var(--pp-white)"/><rect x="{x-5}" y="{y-28}" width="10" height="6" rx="2" fill="#2E9B80"/></g>')

INSTR_SVG = f'''<svg viewBox="0 0 320 272" {FRAME} role="img" aria-label="Saco Bay in cut paper, from the land on the left to the open sea on the right: a weather station on a wooded hill, sensors in the salt marsh below it, a beach, water-quality buoys in the bay, a wave buoy on the sea, wave gauges on the sea floor beside the Camp Ellis jetty, and the weather station, radar, and the house with the seismometer on Ram Island.">
  <defs><clipPath id="instr-sea"><path d="M116 112 C150 128 150 158 160 176 C170 194 170 214 192 234 C202 244 210 252 218 262 C226 272 234 280 242 290 H330 V112Z"/></clipPath><clipPath id="instr-land"><path d="M-10 -10 H118 V112 C150 128 150 158 160 176 C170 194 170 214 192 234 C202 244 210 252 220 262 C228 272 236 280 244 290 H-10Z"/></clipPath><clipPath id="instr-wet"><rect x="0" y="142" width="330" height="150"/></clipPath></defs>
  <rect width="320" height="272" fill="var(--pp-sky)"/>
  <g transform="translate(300 28)">{sb_sun(9)}</g>{sb_cloud(140, 14, .8)}{sb_cloud(118, 60, .55, 4)}
  <g {SH}><path d="M194 140 Q238 112 290 140Z" fill="var(--pp-g2)"/></g>
  {_wx_tower(218, 134, .7)}
  {sb_ram_house(270, 134, .62)}
  <g transform="translate(246 132)"><g {SH}><rect x="-1.5" y="-20" width="3" height="20" rx="1.5" fill="var(--pp-white)"/></g>
    <g class="radarbar" style="transform-origin:0px -22px"><rect x="-10" y="-24" width="20" height="3.4" rx="1.7" fill="var(--pp-accent)"/></g></g>
  <g>{paperwave(138, 3, 60, 'var(--pp-w3)', 9)}</g>
  <g clip-path="url(#instr-sea)"><g>{paperwave(164, 4, 80, 'var(--pp-w2)', 11)}</g>
    <g class="bob">{sb_buoy(206, 172, .55, body='#F26649', band='var(--pp-white)')}</g>
    <g class="bob" style="animation-delay:-1s">{sb_buoy(292, 176, .55, body='#F26649', band='var(--pp-white)')}</g>
    <g>{paperwave(192, 4, 64, 'var(--pp-w1)', 8)}</g>
    {sb_jetty(150, 220, 199)}
    <g class="bob" style="animation-delay:-2s">{sb_buoy(250, 206, .8)}</g></g>
  <g clip-path="url(#instr-land)"><g {SH}><path d="M-4 160 L-4 108 C26 92 74 92 112 110 C132 119 150 128 210 138 V160Z" fill="var(--pp-g2)"/></g>
  {sb_tree(14, 106, .9)}{sb_tree(32, 100, 1.05)}{sb_tree(92, 102, .85)}{sb_tree(108, 110, .7)}
  {_wx_tower(62, 98, .9)}
  <g {SH}><path d="M-4 146 C40 143 96 145 128 149 C152 152 180 155 210 157 V194 H-4Z" fill="var(--pp-g1)"/></g>
  <path d="M-4 168 C22 163 44 171 70 166 C94 161 114 169 140 164" fill="none" stroke="var(--pp-w1)" stroke-width="4" stroke-linecap="round" opacity=".9"/>
  {sb_tufts([10, 26, 44, 60, 80, 98, 116, 134], 150, 12, 4)}
  {sb_tufts([92, 112, 132], 186, 9, 6)}
  {_marsh_post(84, 172)}
  {sb_flowers([(20, 153), (54, 155), (104, 154), (126, 156)])}
  <g {SH}><path d="M-4 186 C40 182 96 184 130 188 C152 191 180 193 210 195 L250 290 H-4Z" fill="var(--pp-sand)"/></g></g><path d="M18 214 q6 -4 12 0 M60 228 q5 -3 10 0 M104 206 q6 -4 12 0" stroke="#d9bf86" stroke-width="2" fill="none" stroke-linecap="round"/>
  <circle cx="112" cy="230" r="1.3" fill="#f4b49a"/><circle cx="140" cy="220" r="1.3" fill="#fffdf7"/><circle cx="128" cy="242" r="1.3" fill="#ef9a94"/><circle cx="36" cy="236" r="1.3" fill="#fffdf7"/><circle cx="60" cy="258" r="1.3" fill="#ef9a94"/><circle cx="170" cy="262" r="1.3" fill="#fffdf7"/><circle cx="24" cy="262" r="1.3" fill="#f4b49a"/><circle cx="150" cy="238" r="1.3" fill="#f4b49a"/><circle cx="98" cy="246" r="1.3" fill="#fffdf7"/><circle cx="20" cy="222" r="1.3" fill="#ef9a94"/><circle cx="160" cy="230" r="1.3" fill="#fffdf7"/>
  <path clip-path="url(#instr-wet)" d="M116 112 C150 128 150 158 160 176 C170 194 170 214 192 234 C202 244 210 252 218 262 C226 272 234 280 242 290" fill="none" stroke="var(--pp-foam)" stroke-width="2.6" stroke-linecap="round" opacity=".8"/>
  {sb_zoom(250, 52, 19, '<rect x="-22" y="-22" width="44" height="44" fill="#f3e3c6"/><rect x="-22" y="7" width="44" height="16" fill="var(--pp-wood)"/><path d="M-22 13 H22" stroke="var(--pp-wood2)" stroke-width=".8"/><g transform="translate(0 8.5) scale(0.5)"><path d="M-27 -7 C-36 -7 -36 1 -44 1" stroke="#F4F4F0" stroke-width="2.6" fill="none" stroke-linecap="round"/><rect x="26" y="-17" width="4" height="6" rx="1" fill="#C9A24A"/><rect x="29.5" y="-16.2" width="8" height="4.4" rx="2" fill="#1D1F21"/><rect x="26" y="-9" width="4" height="6" rx="1" fill="#C9A24A"/><rect x="29.5" y="-8.2" width="8" height="4.4" rx="2" fill="#1D1F21"/><rect x="-22" y="-2" width="7" height="3.4" rx="1" fill="#B9AEC6"/><rect x="15" y="-2" width="7" height="3.4" rx="1" fill="#B9AEC6"/><rect x="-27" y="-24" width="54" height="23" rx="3.5" fill="#F1E8F6" stroke="#B9A6CB" stroke-width="1.3"/><rect x="-20" y="-19.5" width="32" height="12" rx="1.2" fill="#1E3150"/><path d="M-17 -16 H0 M-17 -12.5 H-5" stroke="#5B7FB0" stroke-width="1"/><rect x="2" y="-13.5" width="5" height="4" fill="#0E1A2C"/><rect x="-18" y="-7" width="8" height="5" rx=".8" fill="#C9CED2" stroke="#8E969B" stroke-width=".6"/><rect x="-8" y="-7" width="8" height="5" rx=".8" fill="#C9CED2" stroke="#8E969B" stroke-width=".6"/><rect x="2" y="-6.5" width="5" height="4" rx=".6" fill="#C8A84E"/><circle cx="19.5" cy="-13" r="4" fill="#2A2C2E"/><circle cx="19.5" cy="-13" r="1.4" fill="#5A5D60"/><circle cx="-24" cy="-21" r="1.2" fill="#9A8FA8"/><circle cx="24" cy="-21" r="1.2" fill="#9A8FA8"/><circle cx="-24" cy="-4" r="1.2" fill="#9A8FA8"/><circle cx="24" cy="-4" r="1.2" fill="#9A8FA8"/><circle cx="8.5" cy="-17" r="1.9" fill="#7fd3ff"/></g><rect x="-17" y="-17" width="9" height="8" rx="1" fill="var(--pp-sky)" stroke="var(--pp-white)" stroke-width="1.4"/>', 'instr-zs', 268, 126)}
  {sb_zoom(104, 214, 24, '<rect x="-26" y="-26" width="52" height="52" fill="var(--pp-w2)"/><rect x="-26" y="-26" width="52" height="14" fill="var(--pp-w1)" opacity=".55"/><path d="M-26 12 C-10 9 8 11 26 9 V26 H-26Z" fill="var(--pp-sand)"/><g fill="#9ea9af"><rect x="-27" y="-6" width="12" height="9" rx="2.5"/><rect x="-27" y="4" width="14" height="9" rx="2.5" fill="#b6bfc4"/><rect x="-25" y="-15" width="10" height="9" rx="2.5" fill="#a9b4ba"/></g><rect x="-6" y="3" width="22" height="9" rx="1.5" fill="#b9b3a7"/><rect x="-4" y="-2.6" width="18" height="5.6" rx="2.8" fill="#1d2326"/><rect x="-1.6" y="-2.6" width="13.2" height="5.6" fill="#B8417A"/><path d="M1 -2.6 V3 M9 -2.6 V3" stroke="#fffdf7" stroke-width=".8" opacity=".8"/><circle cx="14" cy="-12" r="1.2" fill="#fff" opacity=".7"/><circle cx="17" cy="-17" r=".9" fill="#fff" opacity=".6"/>', 'instr-zg', 194, 212)}
  {tab(62, 46, 84, 'weather station', h=15, cls='il-s il-b il-xs')}
  {tab(44, 176, 74, 'marsh sensors', h=15, cls='il-s il-b il-xs')}
  {tab(192, 52, 66, 'seismometer', h=15, cls='il-s il-b il-xs')}
  {tab(196, 92, 118, 'weather station + radar', h=15, cls='il-s il-b il-xs')}
  {tab(104, 243, 70, 'jetty gauges', h=15, cls='il-s il-b il-xs')}
  {tab(250, 150, 106, 'water-quality buoys', h=15, cls='il-s il-b il-xs')}
  {tab(276, 236, 64, 'wave buoy', h=15, cls='il-s il-b il-xs')}
</svg>'''



# ------------------------------------------------------------------ the island that listens: send an earthquake from near or far, calm day or stormy,
# and watch its waves cross the Earth to the house on Ram Island, where the seismometer feeds a paper recorder on the desk.
# Travel times are real first-wave (P) times; the 'can the seismometer pick it out' cut-offs are estimates for a small
# seismometer on a surf-battered island, matched to the real Dec 27, 2026 magnitude 5.8 Papua New Guinea quake it did not pick out.
LISTEN_SVG = '<div class="sl-wrap ls">' + '<svg class="svg il ls-pic" viewBox="0 0 760 400" role="img" aria-label="Left: a slice through the Earth with Ram Island at the top; an earthquake sends waves through the planet to the island. Right: inside the house on Ram Island, a seismometer on the floor, a paper recorder on the desk, a mug, a bookshelf, and a window onto the sea.">\n<defs>\n <filter id="ls-sh" x="-15%" y="-15%" width="130%" height="140%"><feDropShadow dx="0" dy="2.4" stdDeviation="2.1" flood-color="#173a4c" flood-opacity=".28"/></filter>\n <clipPath id="ls-earth"><circle cx="185" cy="226" r="158"/></clipPath>\n <clipPath id="ls-room"><rect x="380" y="26" width="362" height="358" rx="16"/></clipPath>\n <clipPath id="ls-win"><rect x="592" y="60" width="118" height="140" rx="6"/></clipPath>\n <clipPath id="ls-paper"><rect x="456" y="182" width="136" height="32"/></clipPath>\n</defs>\n<rect width="760" height="400" fill="var(--ls-sky)" id="ls-sky"/>\n\n<!-- ===== the Earth, in paper layers ===== -->\n<g filter="url(#ls-sh)"><circle cx="185" cy="226" r="162" fill="var(--ls-w2)"/></g>\n<circle cx="185" cy="226" r="158" fill="var(--ls-s1)"/>\n<circle cx="185" cy="226" r="150" fill="#e7a36a"/>\n<g filter="url(#ls-sh)"><circle cx="185" cy="226" r="86" fill="#f0c15f"/></g>\n<g filter="url(#ls-sh)"><circle cx="185" cy="226" r="38" fill="#ffe08a"/></g>\n<text class="ls-lbls" x="185" y="230" text-anchor="middle" fill="#8a6a2a">inner core</text>\n<text class="ls-lbls" x="185" y="286" text-anchor="middle" fill="#8a6a2a">liquid outer core</text>\n<text class="ls-lbls" x="185" y="352" text-anchor="middle" fill="#7a5230">mantle</text>\n<g clip-path="url(#ls-earth)" id="ls-rings"></g>\n<path id="ls-ray" d="" stroke="var(--ls-acc)" stroke-width="2" stroke-dasharray="4 4" fill="none" opacity="0"/>\n<g id="ls-dot"></g>\n<!-- Ram Island on top -->\n<g id="ls-pin" filter="url(#ls-sh)"><path d="M167 70 Q185 56 203 70Z" fill="var(--ls-g2)"/><path d="M178 66 V58 L185 53 L192 58 V66Z" fill="var(--ls-wood)"/><path d="M176 59 L185 51 L194 59" stroke="#2F6B4F" stroke-width="2.6" fill="none" stroke-linecap="round"/></g>\n<g filter="url(#ls-sh)"><rect x="135" y="23" width="100" height="25" rx="12.5" fill="var(--ls-card)"/></g><text class="ls-lbl" x="185" y="41" text-anchor="middle">Ram Island</text>\n<path d="M206 58 C260 30 330 30 372 50" stroke="var(--ls-ink2)" stroke-width="1.6" stroke-dasharray="4 4" fill="none" opacity=".7"/><path d="M366 43 L375 51 L363 55Z" fill="var(--ls-ink2)" opacity=".7"/>\n<g id="ls-quake" opacity=".4"><path d="M0 -12 L3.2 -3.4 L12 -3.4 L5 2 L7.6 11 L0 5.6 L-7.6 11 L-5 2 L-12 -3.4 L-3.2 -3.4Z" fill="var(--ls-acc)" stroke="#fff" stroke-width="1.2"/></g>\n\n<!-- ===== inside the house ===== -->\n<g filter="url(#ls-sh)"><rect x="380" y="26" width="362" height="358" rx="16" fill="#f3e3c6"/></g>\n<g clip-path="url(#ls-room)"><g id="ls-roomShake">\n <rect x="380" y="26" width="362" height="300" fill="#f3e3c6"/>\n <path d="M380 44 H742" stroke="#e8d3ae" stroke-width="3"/>\n <!-- window -->\n <g clip-path="url(#ls-win)"><rect id="ls-winsky" x="592" y="60" width="118" height="140" fill="var(--ls-sky)"/>\n  <g id="ls-sun" transform="translate(688 80)"><g fill="var(--ls-sun)" opacity=".8" id="ls-rays"></g><circle r="9" fill="var(--ls-sun)"/></g>\n  <g id="ls-cloud" class="ls-drift"></g>\n  <g id="ls-sea"></g>\n </g>\n <rect x="588" y="56" width="126" height="148" rx="9" fill="none" stroke="#fffdf7" stroke-width="8" filter="url(#ls-sh)"/>\n <path d="M651 60 V200 M592 128 H710" stroke="#fffdf7" stroke-width="5"/>\n <!-- picture -->\n <g id="ls-pic" style="transform-origin:485px 48px"><path d="M485 48 L463 60 M485 48 L507 60" stroke="var(--ls-ink2)" stroke-width="1.2"/><circle cx="485" cy="48" r="2.2" fill="var(--ls-ink2)"/>\n  <g filter="url(#ls-sh)"><rect x="453" y="60" width="64" height="50" rx="3" fill="var(--ls-wood2)"/></g>\n  <svg x="457" y="64" width="56" height="42" viewBox="180 111 504 378" preserveAspectRatio="xMidYMid slice"><image href="../img/ram-island.jpg" width="720" height="540"/></svg></g>\n <!-- bookshelf -->\n <g id="ls-books">\n  <g filter="url(#ls-sh)"><rect x="404" y="120" width="26" height="40" rx="3" fill="var(--ls-acc)"/><rect x="432" y="128" width="20" height="32" rx="3" fill="var(--ls-teal)"/>\n   <rect x="454" y="116" width="24" height="44" rx="3" fill="var(--ls-navy)"/><rect x="480" y="126" width="18" height="34" rx="3" fill="var(--ls-buoy)"/></g>\n  <path d="M404 128 H430 M404 152 H430 M454 124 H478 M454 152 H478" stroke="#fffdf7" stroke-width="2" opacity=".55"/>\n  <g id="ls-tip" style="transform-origin:528px 160px"><g filter="url(#ls-sh)"><rect x="510" y="122" width="18" height="38" rx="3" fill="var(--ls-red)"/></g><path d="M510 130 H528" stroke="#fffdf7" stroke-width="2" opacity=".55"/></g>\n  <g filter="url(#ls-sh)"><path d="M540 160 L544 142 H560 L564 160Z" fill="var(--ls-s2)"/><path d="M552 142 C544 130 540 126 542 118 C550 122 552 130 552 142 C552 128 558 120 566 118 C566 128 560 136 552 142Z" fill="var(--ls-g2)"/></g>\n  <g filter="url(#ls-sh)"><rect x="398" y="160" width="174" height="8" rx="3" fill="var(--ls-wood2)"/></g>\n </g>\n <g transform="translate(0 24)"><!-- desk, recorder, mug -->\n <g filter="url(#ls-sh)"><rect x="392" y="226" width="250" height="10" rx="3" fill="var(--ls-wood2)"/><rect x="402" y="236" width="10" height="66" fill="var(--ls-wood2)"/><rect x="622" y="236" width="10" height="66" fill="var(--ls-wood2)"/></g>\n <!-- strip-chart recorder on the desk: paper runs from the right roll to the left roll under a pen on a swinging arm -->\n <g filter="url(#ls-sh)"><rect x="438" y="216" width="196" height="10" rx="3" fill="#8f9aa0"/></g>\n <g filter="url(#ls-sh)"><rect x="456" y="182" width="136" height="32" fill="var(--ls-card)"/></g>\n <path d="M456 190 H592 M456 198 H592 M456 206 H592" stroke="#e1eae5" stroke-width="1"/>\n <g clip-path="url(#ls-paper)"><path id="ls-trace" d="" stroke="var(--ls-navy)" stroke-width="1.4" fill="none" stroke-linejoin="round"/></g>\n <g filter="url(#ls-sh)"><rect x="446" y="178" width="12" height="40" rx="6" fill="#d9d4c7"/><rect x="590" y="178" width="12" height="40" rx="6" fill="#d9d4c7"/></g>\n <path d="M447 180 H457 M447 216 H457 M591 180 H601 M591 216 H601" stroke="#b9b2a2" stroke-width="2" stroke-linecap="round"/>\n <g filter="url(#ls-sh)"><rect x="612" y="200" width="6" height="18" fill="#8f9aa0"/><rect x="606" y="186" width="22" height="22" rx="5" fill="var(--ls-navy)"/></g>\n <circle cx="621" cy="192" r="2.4" fill="#7fd3ff" id="ls-led2"/>\n <path id="ls-pen" d="M609 198 L566 198" stroke="var(--ls-ink2)" stroke-width="2.2" stroke-linecap="round"/>\n <circle cx="609" cy="198" r="2.6" fill="var(--ls-ink2)"/>\n <text class="ls-clock" id="ls-clock" x="470" y="254"></text>\n <g id="ls-mug" transform="translate(-14 0)">\n  <g class="ls-steam"><path d="M424 190 q-4 -6 0 -12 q4 -6 0 -12" stroke="#fff" stroke-width="2.6" fill="none" stroke-linecap="round" opacity=".85"/></g>\n  <g class="ls-steam" style="animation-delay:-1.4s"><path d="M433 192 q-4 -6 0 -12 q4 -6 0 -12" stroke="#fff" stroke-width="2.6" fill="none" stroke-linecap="round" opacity=".85"/></g>\n  <g filter="url(#ls-sh)"><path d="M440 205 h3 a7 7 0 0 1 0 14 h-3" stroke="var(--ls-red)" stroke-width="4.5" fill="none" stroke-linecap="round"/>\n   <path d="M416 198 H442 V220 a6 6 0 0 1 -6 6 H422 a6 6 0 0 1 -6 -6Z" fill="var(--ls-red)"/></g>\n  <path id="ls-coffee" d="M418 200.5 H440" stroke="#7a4a2a" stroke-width="3.2" stroke-linecap="round"/>\n  <path d="M416 210 H442" stroke="#fffdf7" stroke-width="2.4" opacity=".55"/>\n </g>\n </g>\n <!-- floor and the seismometer -->\n <rect x="380" y="326" width="362" height="60" fill="var(--ls-wood)"/><path d="M380 346 H742 M380 366 H742" stroke="var(--ls-wood2)" stroke-width="1.4"/>\n <g id="ls-seis" filter="url(#ls-sh)"><g transform="translate(686 329) scale(1)"><path d="M-27 -7 C-36 -7 -36 1 -44 1" stroke="#F4F4F0" stroke-width="2.6" fill="none" stroke-linecap="round"/><rect x="26" y="-17" width="4" height="6" rx="1" fill="#C9A24A"/><rect x="29.5" y="-16.2" width="8" height="4.4" rx="2" fill="#1D1F21"/><rect x="26" y="-9" width="4" height="6" rx="1" fill="#C9A24A"/><rect x="29.5" y="-8.2" width="8" height="4.4" rx="2" fill="#1D1F21"/><rect x="-22" y="-2" width="7" height="3.4" rx="1" fill="#B9AEC6"/><rect x="15" y="-2" width="7" height="3.4" rx="1" fill="#B9AEC6"/><rect x="-27" y="-24" width="54" height="23" rx="3.5" fill="#F1E8F6" stroke="#B9A6CB" stroke-width="1.3"/><rect x="-20" y="-19.5" width="32" height="12" rx="1.2" fill="#1E3150"/><path d="M-17 -16 H0 M-17 -12.5 H-5" stroke="#5B7FB0" stroke-width="1"/><rect x="2" y="-13.5" width="5" height="4" fill="#0E1A2C"/><rect x="-18" y="-7" width="8" height="5" rx=".8" fill="#C9CED2" stroke="#8E969B" stroke-width=".6"/><rect x="-8" y="-7" width="8" height="5" rx=".8" fill="#C9CED2" stroke="#8E969B" stroke-width=".6"/><rect x="2" y="-6.5" width="5" height="4" rx=".6" fill="#C8A84E"/><circle cx="19.5" cy="-13" r="4" fill="#2A2C2E"/><circle cx="19.5" cy="-13" r="1.4" fill="#5A5D60"/><circle cx="-24" cy="-21" r="1.2" fill="#9A8FA8"/><circle cx="24" cy="-21" r="1.2" fill="#9A8FA8"/><circle cx="-24" cy="-4" r="1.2" fill="#9A8FA8"/><circle cx="24" cy="-4" r="1.2" fill="#9A8FA8"/><circle cx="8.5" cy="-17" r="1.9" fill="#7fd3ff" id="ls-led"/></g></g>\n <path d="M642 329 C630 326 632 268 624 232" stroke="var(--ls-ink2)" stroke-width="1.6" fill="none" opacity=".55"/>\n</g></g>\n<g filter="url(#ls-sh)"><rect x="632" y="273" width="108" height="25" rx="12.5" fill="var(--ls-card)"/></g><text class="ls-lbl" x="686" y="291" text-anchor="middle">seismometer</text>\n<g filter="url(#ls-sh)"><rect x="388" y="354" width="222" height="25" rx="12.5" fill="var(--ls-card)"/></g><text class="ls-lbl" x="499" y="372" text-anchor="middle">inside the house on Ram Island</text>\n</svg>' + '<div class="ls-ctl">\n <div class="ls-box"><label for="ls-rs">How strong?</label><output class="ls-pick" id="ls-vs"></output><input type="range" id="ls-rs" min="0" max="4" value="2"><div class="ls-dots"><b></b><b></b><b></b><b></b><b></b></div><div class="ls-ticks"><i>tiny</i><i>huge</i></div></div>\n <div class="ls-box"><label for="ls-rd">How far away?</label><output class="ls-pick" id="ls-vd"></output><input type="range" id="ls-rd" min="0" max="4" value="3"><div class="ls-dots"><b></b><b></b><b></b><b></b><b></b></div><div class="ls-ticks"><i>nearby</i><i>far side of Earth</i></div></div>\n <div class="ls-box"><label>What kind of day?</label><div class="ls-day"><button class="ls-on" data-s="0">Calm</button><button data-s="1">Stormy</button></div>\n  <button class="ls-go" id="ls-go">Send an earthquake</button></div>\n <div class="ls-res" id="ls-res">Pick a strength and a distance, then send one in.</div>\n</div>\n' + '<p class="sl-note">Nearby quakes are drawn a little farther from the island than they really are, so you can see them.</p>' + '<script>(function(){' + 'const S=[{n:\'Tiny\',M:2},{n:\'Small\',M:3.5},{n:\'Medium\',M:5},{n:\'Strong\',M:6.5},{n:\'Huge\',M:8}];\nconst D=[{n:\'Gulf of Maine\',w:\'in the Gulf of Maine\',t:13,thr:1.5,pf:3,wh:5,deg:.7,path:\'through the rock under the Gulf of Maine\'},\n {n:\'New England or Canada\',w:\'in New England or Canada\',t:65,thr:2.8,pf:5,wh:8,deg:4.5,path:\'through the rock under New England\'},\n {n:\'Across North America\',w:\'across North America\',t:420,thr:4.5,pf:99,wh:99,deg:36,path:\'down through the Earth and back up\'},\n {n:\'Near Japan\',w:\'across the Pacific, near Japan\',t:790,thr:5.3,pf:99,wh:99,deg:95,path:\'deep through the Earth\\u2019s mantle, skimming past the core,\'},\n {n:\'Far side of the planet\',w:\'on the far side of the planet\',t:1170,thr:5.6,pf:99,wh:99,deg:140,path:\'straight through the Earth\\u2019s core\'}];\nconst STORM=.8, reduce=matchMedia(\'(prefers-reduced-motion: reduce)\').matches, NS=\'http://www.w3.org/2000/svg\';\nconst $=id=>document.getElementById(\'ls-\'+id);\nconst st={si:2,di:3,storm:false};\nconst fmt=t=>t<60?`${t} seconds`:t<90?\'about a minute\':`about ${Math.round(t/60)} minutes`;\nconst clockTxt=s=>s<60?`${s} s`:`${Math.floor(s/60)} min`;\n\n// storybook sun rays\n$(\'rays\').innerHTML=[...Array(12)].map((_,i)=>`<rect x="-1.4" y="-17.5" width="2.9" height="4.5" rx="1.4" transform="rotate(${i*30})"/>`).join(\'\');\n\n// window sea: paper waves whose height, speed and color follow the weather\nfunction wavePath(y,amp,wl){let d=`M${582-wl} ${y}`;for(let x=582-wl;x<740+wl;x+=wl)d+=` q${wl/4} ${-amp} ${wl/2} 0 q${wl/4} ${amp} ${wl/2} 0`;return d+` V215 H${582-wl}Z`;}\nfunction crestPath(y,amp,wl){let d=\'\';for(let x=582-wl;x<740+wl;x+=wl)d+=`M${x+wl*.12} ${y-amp*.55} q${wl*.13} ${-amp*.5} ${wl*.26} 0 `;return d;}\nfunction sea(storm){\n  // farther water (higher in the window) is darker; each nearer layer is lighter and drawn on top\n  const L=storm?[[150,9,46,\'#1c5a75\',1.5,3],[166,10,38,\'#2d7a9c\',1.15,3.5],[182,9,32,\'#4a97b6\',.9,4]]:[[158,1.6,70,\'var(--ls-w3)\',9,0],[170,1.4,56,\'var(--ls-w2)\',7,0],[182,1.2,46,\'var(--ls-w1)\',6,0]];\n  $(\'sea\').innerHTML=L.map(([y,a,wl,c,sp,bob],i)=>`<g class="ls-wave" data-wl="${wl}" data-sp="${sp}" data-bob="${bob}" data-ph="${i*1.7}"><path d="${wavePath(y,a,wl)}" fill="${c}"/>${storm?`<path d="${crestPath(y,a,wl)}" stroke="#fff" stroke-width="3.2" fill="none" stroke-linecap="round"/>`:\'\'}</g>`).join(\'\')\n   +(storm?\'<g class="ls-wave" data-wl="46" data-sp="1.5" data-bob="5" data-ph="0"><circle cx="606" cy="136" r="2" fill="#fff"/><circle cx="614" cy="130" r="1.4" fill="#fff"/><circle cx="646" cy="134" r="1.8" fill="#fff"/><circle cx="672" cy="128" r="1.5" fill="#fff"/><circle cx="700" cy="134" r="2" fill="#fff"/></g>\':\'\');\n  const drop=\'M0 0 C1.4 2.4 3 4.2 3 6 A3 3 0 0 1 -3 6 C-3 4.2 -1.4 2.4 0 0Z\';\n  $(\'cloud\').innerHTML=storm?[0,1,2,3,4,5].map(i=>`<g transform="translate(${600+i*9} ${92+(i%2)*6})"><path class="ls-raindrop" style="animation-delay:-${(i*.37).toFixed(2)}s" d="${drop}" fill="var(--ls-w2)"/></g>`).join(\'\')\n     +`<path filter="url(#ls-sh)" transform="translate(594 62) scale(.95)" d="M6 30 a6 6 0 0 1 -2 -11 a11 11 0 0 1 14 -9 a15 15 0 0 1 28 -2 a11 11 0 0 1 14 12 a6 6 0 0 1 2 10 Z" fill="#9fb0ba"/>`\n     :`<path filter="url(#ls-sh)" transform="translate(596 70) scale(.6)" d="M6 30 a6 6 0 0 1 -2 -11 a11 11 0 0 1 14 -9 a15 15 0 0 1 28 -2 a11 11 0 0 1 14 12 a6 6 0 0 1 2 10 Z" fill="#fff"/>`;\n  $(\'sun\').setAttribute(\'opacity\',storm?0:1);\n  $(\'winsky\').setAttribute(\'fill\',storm?\'#b9c9d0\':\'var(--ls-sky)\');\n}\nsea(false);\n// slide the waves from script (Safari doesn\'t reliably animate CSS variables inside keyframes)\n(function waves(ts){ if(!reduce){ const t=ts/1000; document.querySelectorAll(\'#ls-sea .ls-wave\').forEach(g=>{const wl=+g.dataset.wl,sp=+g.dataset.sp,bob=+g.dataset.bob||0,ph=+g.dataset.ph||0;g.setAttribute(\'transform\',`translate(${((t/sp)%1*wl).toFixed(2)} ${(bob*Math.sin(t*2.4+ph)).toFixed(2)})`);}); requestAnimationFrame(waves);} })(0);\n\n// the Earth: where the quake sits, and the path its first waves take (bending down and back up; through the core from the far side)\nconst CX=185,CY=226,R=158;\nconst SHOW=[9,19,36,95,140];\nconst pos=di=>{const a=SHOW[di]*Math.PI/180;return [CX+R*Math.sin(a),CY-R*Math.cos(a)];};\nfunction place(){const [x,y]=pos(st.di);$(\'quake\').setAttribute(\'transform\',`translate(${x.toFixed(1)} ${y.toFixed(1)})`);}\nfunction rayFor(di){const [x,y]=pos(di),deg=SHOW[di],dip=Math.min(.95,deg/180*1.15);const mx=(x+CX)/2,my=(y+CY-R)/2;\n  return `M${x.toFixed(1)} ${y.toFixed(1)} Q${(mx+(CX-mx)*dip*1.2).toFixed(1)} ${(my+(CY-my)*dip*1.2).toFixed(1)} ${CX} ${CY-R}`;}\nplace();\n\nfunction outcome(){const s=S[st.si],d=D[st.di],thr=d.thr+(st.storm?STORM:0);\n  const level=s.M<thr?\'miss\':s.M>=d.wh?\'whoa\':s.M>=d.pf?\'felt\':\'heard\';\n  const A=Math.min(40,1.1*Math.pow(10,(s.M-d.thr)*.5)), a=`a ${s.n.toLowerCase()} earthquake ${d.w}`;\n  let big,txt;\n  if(level===\'miss\'){big=\'Ram Island didn\\u2019t notice.\';txt=st.storm?`The storm surf was shaking the island harder than ${a}, so the seismometer couldn\\u2019t pick it out.`:`By the time the waves from ${a} reached Saco Bay, they were smaller than the island\\u2019s everyday hum.`}\n  else if(level===\'heard\'){big=\'The seismometer heard it!\';txt=`The waves took ${fmt(d.t)} to travel ${d.path} to Ram Island. Nobody in the house would have felt a thing.`}\n  else if(level===\'felt\'){big=\'Ram Island felt it!\';txt=`The waves arrived in ${fmt(d.t)}. Anyone in the house would feel a quick jolt, like a heavy truck rumbling past.`}\n  else{big=\'Whoa!\';txt=`The whole house shook! The waves got here in just ${fmt(d.t)}. The coffee sloshes, the picture swings, a book topples over, and the seismometer\\u2019s line jumps right off the paper.`}\n  const whatif=(st.di===0&&s.M>=6.5)||(st.di===1&&s.M>=8);\n  return {level,A,big,txt,t:d.t,note:whatif?\'Just a what-if: no earthquake this strong has ever been recorded this close to Saco Bay.\':\'\'};\n}\n\n// the recorder: paper scrolls left under a fixed pen, so the newest wiggle is always at the pen\nlet pts=[],idle=null;\nconst PEN=566,PW=136,YC=198;\nfunction drawTrace(now,span){$(\'trace\').setAttribute(\'d\',pts.length?\'M\'+pts.map(([t,y])=>`${(PEN-(now-t)/span*PW).toFixed(1)} ${(YC+Math.max(-14,Math.min(14,y))).toFixed(1)}`).join(\' L\'):\'\');\n  const last=pts.length?pts[pts.length-1][1]:0;$(\'pen\').setAttribute(\'d\',`M609 198 L${PEN} ${(YC+Math.max(-14,Math.min(14,last))).toFixed(1)}`);}\nfunction idleLoop(ts){const t=ts/1000,n=st.storm?3.2:.7;pts.push([t,(Math.random()*2-1)*n]);pts=pts.filter(p=>t-p[0]<6);drawTrace(t,6);idle=requestAnimationFrame(idleLoop);}\nif(!reduce) idle=requestAnimationFrame(idleLoop);\n\nfunction jitter(el,s,k=1){el.setAttribute(\'transform\',s?`translate(${((Math.random()*2-1)*s*k).toFixed(2)} ${((Math.random()*2-1)*s*k*.4).toFixed(2)})`:\'\');}\nfunction send(){\n  const o=outcome(),go=$(\'go\'),res=$(\'res\');go.disabled=true;res.className=\'ls-res\';res.innerHTML=\'<i>On its way\\u2026</i>\';\n  cancelAnimationFrame(idle);place();$(\'quake\').setAttribute(\'opacity\',1);$(\'tip\').style.transform=\'\';\n  const ray=$(\'ray\');ray.setAttribute(\'d\',rayFor(st.di));ray.setAttribute(\'opacity\',.9);const L=ray.getTotalLength();\n  const [qx,qy]=pos(st.di),far=Math.hypot(qx-CX,qy-(CY-R))+24;\n  const T1=reduce?.01:1.2+st.di*.6,T2=reduce?.01:2.8,noise=st.storm?3.2:.7;let t0=null;\n  function fr(ts){if(t0===null)t0=ts;const t=(ts-t0)/1000,now=ts/1000,trav=Math.min(1,t/T1),after=Math.max(0,t-T1);\n    $(\'rings\').innerHTML=[0,.2,.4].map(d=>{const p=trav-d;if(p<=0||p>=1.05||after>.5)return \'\';return `<circle cx="${qx}" cy="${qy}" r="${(p*far).toFixed(1)}" fill="none" stroke="#fffdf7" stroke-width="2.2" opacity="${(1-p*.7).toFixed(2)}"/>`}).join(\'\');\n    const p=ray.getPointAtLength(L*trav);$(\'dot\').innerHTML=after>0?\'\':`<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="5" fill="var(--ls-acc)" stroke="#fff" stroke-width="1.2"/>`;\n    let env=0;if(after>0){const a=after/T2;env=o.A*(a<.12?.35:1)*Math.exp(-a*3.2);}\n    pts.push([now,(Math.random()*2-1)*noise+(Math.random()*2-1)*env]);pts=pts.filter(q=>now-q[0]<6);drawTrace(now,6);\n    $(\'clock\').textContent=clockTxt(Math.round(o.t*trav));\n    const s=(o.level===\'felt\'?1.3:o.level===\'whoa\'?4.2:0)*(after>0?env/o.A:0);\n    jitter($(\'roomShake\'),s,.7);jitter($(\'pin\'),s,.5);\n    $(\'pic\').style.transform=`rotate(${(s*3.2*Math.sin(after*9)).toFixed(2)}deg)`;\n    $(\'coffee\').setAttribute(\'d\',s?`M418 ${200.5+s*.6*Math.sin(after*11)} Q429 ${200.5-s*1.2*Math.sin(after*11)} 440 ${200.5-s*.6*Math.sin(after*11)}`:\'M418 200.5 H440\');\n    const heard=after>0&&o.level!==\'miss\'&&env>noise*.6;$(\'led\').setAttribute(\'fill\',heard?\'#ff8a5c\':\'#7fd3ff\');$(\'led2\').setAttribute(\'fill\',heard?\'#ff8a5c\':\'#7fd3ff\');\n    if(o.level===\'whoa\'&&after>.5)$(\'tip\').style.transform=`rotate(${Math.min(32,(after-.5)*45).toFixed(1)}deg)`;\n    if(t<T1+T2)requestAnimationFrame(fr);else{\n      $(\'rings\').innerHTML=\'\';$(\'dot\').innerHTML=\'\';ray.setAttribute(\'opacity\',.35);jitter($(\'roomShake\'),0);jitter($(\'pin\'),0);$(\'pic\').style.transform=\'\';\n      go.disabled=false;res.className=\'ls-res \'+o.level;res.innerHTML=`<b class="ls-big">${o.big}</b>${o.txt}${o.note?`<span class="ls-note">${o.note}</span>`:\'\'}`;\n      if(!reduce) idle=requestAnimationFrame(idleLoop);}\n  }\n  requestAnimationFrame(fr);\n}\nconst upd=()=>{$(\'vs\').textContent=S[st.si].n;$(\'vd\').textContent=D[st.di].n;};\n$(\'rs\').oninput=e=>{st.si=+e.target.value;upd();};\n$(\'rd\').oninput=e=>{st.di=+e.target.value;upd();place();$(\'ray\').setAttribute(\'opacity\',0);};\ndocument.querySelectorAll(\'.ls .ls-day button\').forEach(b=>b.onclick=()=>{st.storm=b.dataset.s===\'1\';document.querySelectorAll(\'.ls .ls-day button\').forEach(x=>x.classList.toggle(\'ls-on\',x===b));sea(st.storm);});\n$(\'go\').onclick=send;upd();\n' + '})();</script></div>'
