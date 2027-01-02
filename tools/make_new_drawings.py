"""Labelled drawings for the seismometer and the jetty wave gauges, in the same card style as web/img/instr-*.svg
(scene in a rounded frame, numbered callouts, a numbered list, and what it measures). Run once: python tools/make_new_drawings.py"""
import os
import random as _r2
from grass import green_cap, STYLES, scatter, yat

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'web', 'img')
F = 'font-family="Figtree,sans-serif"'


def _dk(h, f=.85):
    """The frame color: the card's background, a little darker (as on the other instrument cards)."""
    return '#' + ''.join(f'{round(int(h[i:i + 2], 16) * f):02X}' for i in (1, 3, 5))


def card(name, bg, acc, lab, scene, callouts, items, measures, sky=('#FBFBF9', '#F8F2E1')):
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 314" width="220" height="314" style="display:block" role="img" aria-label="Labelled drawing of the {name}">',
         f'<defs><clipPath id="c{name[:3]}"><rect width="200" height="170" rx="10"/></clipPath>'
         f'<linearGradient id="sk{name[:3]}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{sky[0]}"/><stop offset="1" stop-color="{sky[1]}"/></linearGradient>'
         f'<linearGradient id="wa{name[:3]}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#91D3E6"/><stop offset=".35" stop-color="#4DB8D6"/><stop offset="1" stop-color="#3F90A8"/></linearGradient></defs>',
         f'<rect width="220" height="314" fill="{bg}"/><g transform="translate(10 10)"><g clip-path="url(#c{name[:3]})">',
         f'<rect width="200" height="170" fill="url(#sk{name[:3]})"/>', scene.replace('WATER', f'url(#wa{name[:3]})')]
    for i, (x0, y0, x1, y1) in enumerate(callouts, 1):
        s.append(f'<path d="M{x0} {y0}L{x1} {y1}" stroke="#231F20" stroke-opacity=".6" stroke-width=".8"/><circle cx="{x0}" cy="{y0}" r="1.7" fill="#231F20"/>'
                 f'<circle cx="{x1}" cy="{y1}" r="8" fill="#FAF6EC" stroke="{acc}" stroke-width="2.4"/>'
                 f'<text x="{x1}" y="{y1 + 3.5}" text-anchor="middle" {F} font-size="9.5" font-weight="700" fill="#231F20">{i}</text>')
    s.append(f'</g><rect width="200" height="170" rx="10" fill="none" stroke="{_dk(bg)}"/></g>')
    for i, t in enumerate(items):
        y = 190 + i * 25
        s.append(f'<rect x="10" y="{y}" width="200" height="21" fill="#FAF6EC"/><circle cx="22" cy="{y + 10.5}" r="6.5" fill="#FAF6EC" stroke="{acc}" stroke-width="2"/>'
                 f'<text x="22" y="{y + 14}" text-anchor="middle" {F} font-size="8.5" font-weight="700" fill="#231F20">{i + 1}</text>'
                 f'<text x="35" y="{y + 14.5}" {F} font-size="11" font-weight="600" fill="#231F20">{t}</text>')
    s.append(f'<text x="12" y="277" {F} font-size="7.6" font-weight="700" letter-spacing="1.2" fill="{lab}">MEASURES</text>')
    for i, m in enumerate(measures):
        s.append(f'<text x="12" y="{291 + i * 12}" {F} font-size="8.8" fill="#231F20" fill-opacity=".85">{m}</text>')
    s.append('</svg>')
    return ''.join(s)


# seismometer: a Raspberry Shake RS3D on the floor inside the house on Ram Island (cut-away), cable to power and the internet
def _cub(p0, p1, p2, p3, n=200):
    return [tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d for a, b, c, d in zip(p0, p1, p2, p3)) for t in [i / n for i in range(n + 1)]]
_ISLE = _cub((8, 146), (14, 130), (24, 118), (40, 113)) + _cub((40, 113), (70, 109), (130, 109), (160, 113)) + _cub((160, 113), (176, 118), (186, 130), (192, 146))
def _rock_top(x):
    """The island's top edge at x (so grass grows right out of it)."""
    return min(_ISLE, key=lambda p: abs(p[0] - x))[1]
blades = []                     # grass tufts in the wave radar card's style: tapered filled blades in three greens
_rg = _r2.Random(5)
for x0, x1 in [(22, 54), (146, 178)]:
    for _ in range(30):
        x = _rg.uniform(x0, x1); y = _rock_top(x) + 1.6
        h = _rg.uniform(6, 14); lean = _rg.uniform(-4, 4); w = _rg.uniform(1.5, 2.4)
        col = _rg.choice(['#7CC66B', '#55A956', '#B6E08A', '#7CC66B'])
        blades.append(f'<path d="M{x - w / 2:.1f} {y:.1f} Q{x - w / 4 + lean * .4:.1f} {y - h * .6:.1f} {x + lean:.1f} {y - h:.1f} Q{x + w / 4 + lean * .4:.1f} {y - h * .6:.1f} {x + w / 2:.1f} {y:.1f}Z" fill="{col}"/>')
import math as _m
import random as _r
def _blob(cx, cy, rx, ry, rng, wob=.07):
    """An organic, irregular rock outline: a smooth closed curve through gently jittered points."""
    n = 10; pts = []
    for k in range(n):
        a = 2 * _m.pi * k / n + rng.uniform(-.12, .12); f = rng.uniform(1 - wob, 1 + wob)
        pts.append((cx + _m.cos(a) * rx * f, cy + _m.sin(a) * ry * f * (0.82 if _m.sin(a) > 0 else 1)))
    d = f'M{pts[0][0]:.1f} {pts[0][1]:.1f}'
    for k in range(n):
        p0, p1, p2, p3 = pts[k - 1], pts[k], pts[(k + 1) % n], pts[(k + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f' C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}'
    return d + 'Z'


def _slab(cx, cy, rx, ry, rng):
    """A flat, roughly rectangular fieldstone: a rounded-corner box (superellipse) with slightly uneven sides."""
    n = 16; pts = []
    for k in range(n):
        a = 2 * _m.pi * k / n; c, s_ = _m.cos(a), _m.sin(a)
        f = rng.uniform(.95, 1.04)
        pts.append((cx + rx * f * (abs(c) ** .35) * (1 if c >= 0 else -1), cy + ry * f * (abs(s_) ** .35) * (1 if s_ >= 0 else -1)))
    d = f'M{pts[0][0]:.1f} {pts[0][1]:.1f}'
    for k in range(n):
        p0, p1, p2, p3 = pts[k - 1], pts[k], pts[(k + 1) % n], pts[(k + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f' C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}'
    return d + 'Z'


def _specks(cx, cy, rx, ry, rng, size=1.0):
    """Fine dark and light flecks inside a stone, like the speckled sand."""
    o = []
    for _ in range(int(rx * .7)):
        a = rng.uniform(0, 2 * _m.pi); f = rng.uniform(0, .72) ** .5 * .9
        col, op = ('#4E524D', .4) if rng.random() < .7 else ('#FFFFFF', .35)
        o.append(f'<circle cx="{cx + _m.cos(a) * rx * f:.1f}" cy="{cy + _m.sin(a) * ry * f * .85:.1f}" r="{rng.uniform(.35, .75) * size:.2f}" fill="{col}" fill-opacity="{op}"/>')
    return ''.join(o)

def _chimney(cx=114):
    """The fieldstone chimney on the gable end, right of center: a narrow stone shaft above a wide, bell-shaped base."""
    rng = _r2.Random(11)
    shades = ['#8A8C86', '#9C9E98', '#7F817B', '#A3A59F', '#8F9289']
    def half(y):                      # half-width at height y: 8 up the shaft, then a wide arch down to the ground
        return 8 if y < 84 else 8 + 16 * (1 - ((114 - y) / 30) ** 2) ** .5
    pts_l = [(cx - half(y), y) for y in [84 + k * 1.5 for k in range(21)]]
    pts_r = [(cx + half(y), y) for y in [114 - k * 1.5 for k in range(21)]]
    path = f'M{cx - 8} 24 L{cx - 8} 84 ' + ' '.join(f'L{x:.1f} {y}' for x, y in pts_l) + ' ' + ' '.join(f'L{x:.1f} {y}' for x, y in pts_r) + f' L{cx + 8} 24Z'
    out = [f'<clipPath id="chim"><path d="{path}"/></clipPath><path d="{path}" fill="#6E706B"/><g clip-path="url(#chim)">']
    greys = ['#7C7F79', '#868983', '#91938D', '#9B9E97', '#A6A8A1', '#B2B4AC']
    last = None; y = 26; row = 0
    while y < 116:
        h = rng.uniform(4.6, 6.2); hw = half(min(y + h / 2, 114))
        x = cx - hw - 2 + (row % 2) * 2.5
        while x < cx + hw + 2:
            w = rng.uniform(7.5, 11) if y < 84 else rng.uniform(9, 13.5)
            col = rng.choice([c for c in greys if c != last]); last = col
            sx, sy, rx, ry = x + w / 2, y + h / 2, w / 2 - .45, h / 2 - .45
            out.append(f'<path d="{_slab(sx, sy, rx, ry, rng)}" fill="{col}"/>' + _specks(sx, sy, rx * .9, ry * .8, rng, .55))
            x += w
        y += h; row += 1
    out.append(f'</g><path d="{path}" fill="none" stroke="#A9ABA4" stroke-width=".6" stroke-opacity=".9"/>')   # a light edge
    out.append(f'<rect x="{cx - 5}" y="17" width="10" height="7" rx="1" fill="#9A6A40"/>')
    return ''.join(out)


def _seis_region(x):
    t = (x - 16) / 168; top = min(_ISLE, key=lambda p: abs(p[0] - x))[1]
    return top + 5, top + 26 * max(0, 4 * t * (1 - t)) ** .6 - 3
_seis_front = scatter(_seis_region, 34, 164, 8, seed=35)   # a few tufts dotted over the island, some in front of the house


seis_scene = (
    '<path d="M0 144 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 V170 H0Z" fill="WATER"/><path d="M14 152 q3 -1.4 6 0" fill="none" stroke="#FFFFFF" stroke-width="0.8" stroke-linecap="round" opacity=".7"/><path d="M48 158 q3 -1.4 6 0" fill="none" stroke="#FFFFFF" stroke-width="0.8" stroke-linecap="round" opacity=".7"/><path d="M150 154 q3 -1.4 6 0" fill="none" stroke="#FFFFFF" stroke-width="0.8" stroke-linecap="round" opacity=".7"/><path d="M178 160 q3 -1.4 6 0" fill="none" stroke="#FFFFFF" stroke-width="0.8" stroke-linecap="round" opacity=".7"/>'
    '<path d="M8 146 C14 130 24 118 40 113 C70 109 130 109 160 113 C176 118 186 130 192 146 C160 153 40 153 8 146Z" fill="#C9B49A"/>'      # granite
    '<path d="M100 109.5 C130 109 160 113 160 113 C176 118 186 130 192 146 C182 149 164 150 146 150 C156 138 146 116 100 109.5Z" fill="#A8927C" opacity=".7"/>'
    '<g opacity=".45"><path d="M0 144 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 V170 H0Z" fill="WATER"/></g>'                 # the sea washing over the island's foot, as on the wave buoy cards
    + green_cap(_ISLE, 16, 184, 26) + STYLES['M']([[p for p in _ISLE if 20 <= p[0] <= 180][::3]], seed=6) +
    '<g transform="translate(100 116) scale(.84) translate(-100 -114)">'
    # the house (as on Ram Island): weathered cedar-shingle gable end, green roof edge over white trim, a fieldstone chimney up the middle,
    # one white-trimmed window, and a small lean-to entry with a white door on the left
    '<path d="M30 81 L52 76 V114 H30Z" fill="#BE9264"/>'                                           # the shed's wall, its top following the roof slope
    '<path d="M54 70 L23 77.5 L24 82.5 L30 81 L52 76 L54 76Z" fill="#3F7D5E"/>'
    '<path d="M30 81 L52 76" stroke="#24563F" stroke-width="2" stroke-linecap="round"/>'   # lean-to roof
    '<rect x="38" y="90" width="9" height="24" fill="#F4F4F0" stroke="#BDB7AA" stroke-width=".6"/>'
    '<path d="M52 66 L106 34 L160 66 V114 H52Z" fill="#D9B07E"/>'
    + ''.join(f'<path d="M52 {y} H160" stroke="#BF9466" stroke-width=".7"/>' for y in range(72, 114, 6))
    + ''.join(f'<path d="M{106 - (y - 34) * 54 / 32:.1f} {y} H{106 + (y - 34) * 54 / 32:.1f}" stroke="#BF9466" stroke-width=".7"/>' for y in range(42, 72, 6)) +
    '<path d="M40 72 L106 26 L172 72 L164 72.5 L106 32 L48 72.5Z" fill="#2F6B4F"/>'                 # green roof edge
    '<path d="M48 72.5 L106 32 L164 72.5 L160 72.5 L106 35 L52 72.5Z" fill="#FFFFFF" stroke="#A7ADA6" stroke-width=".6"/>'               # white trim, sitting on the walls
    '<rect x="62" y="80" width="11" height="12" fill="#DCE9EE" stroke="#FFFFFF" stroke-width="1.6"/>'
    + _chimney() +
    # cut-away room: floor and the Shake
    '<rect x="66" y="96" width="16" height="12" fill="none" stroke="#163E70" stroke-width="1.4" stroke-dasharray="2.5 2"/>'
    '</g>'
    + _seis_front +
    '<path d="M14 70 L71.4 100.9 M82 70 L84.9 100.9" stroke="#163E70" stroke-width=".8" stroke-opacity=".6"/>'
    '<rect x="14" y="19" width="68" height="51" rx="3" fill="#F6F1E6" stroke="#163E70" stroke-width="1.4" stroke-dasharray="3.5 2.5"/>'
    # the Raspberry Shake from above, as in the photo: wooden floor, a clear (faintly lavender) case with corner screws and mounting tabs,
    # the dark Shake board with its blue light, the Raspberry Pi's silver ports, two black cable plugs with brass nuts, and the white power cable
    '<clipPath id="shk"><rect x="15.5" y="20.5" width="65" height="48" rx="2"/></clipPath><g clip-path="url(#shk)">'
    '<rect x="14" y="19" width="68" height="51" fill="#C8996A"/>'
    '<path d="M14 31 H82 M14 44 H82 M14 57 H82" stroke="#B0845A" stroke-width=".8"/><path d="M40 19 V31 M66 31 V44 M28 44 V57 M58 57 V70" stroke="#B0845A" stroke-width=".6"/>'
    '<circle cx="73" cy="25" r="1.2" fill="#8E6440" opacity=".6"/>'
    '<rect x="30" y="59.5" width="6" height="5" rx="1.4" fill="#D9D2E0" stroke="#B3A9BF" stroke-width=".5"/><circle cx="33" cy="62.6" r=".9" fill="#8E8597"/>'
    '<rect x="52" y="59.5" width="6" height="5" rx="1.4" fill="#D9D2E0" stroke="#B3A9BF" stroke-width=".5"/><circle cx="55" cy="62.6" r=".9" fill="#8E8597"/>'
    '<path d="M64 56 C70 57 72 62 75 66 C77 69 79 71 82 72" stroke="#F4F4F0" stroke-width="2.2" fill="none" stroke-linecap="round"/>'
    '<path d="M64 56 C70 57 72 62 75 66 C77 69 79 71 82 72" stroke="#C9C9C2" stroke-width=".5" fill="none"/>'
    '<rect x="68.5" y="34.6" width="16" height="4.8" rx="2.4" fill="#1D1F21"/><rect x="64.6" y="34" width="4.2" height="6" rx=".8" fill="#C9A24A"/><path d="M66.7 34.4 V39.6" stroke="#9C7A2E" stroke-width=".5"/>'
    '<rect x="68.5" y="46.6" width="16" height="4.8" rx="2.4" fill="#1D1F21"/><rect x="64.6" y="46" width="4.2" height="6" rx=".8" fill="#C9A24A"/><path d="M66.7 46.4 V51.6" stroke="#9C7A2E" stroke-width=".5"/>'
    '<rect x="24" y="27" width="40" height="33" rx="3" fill="#F1E8F6" fill-opacity=".88" stroke="#C4B3D3" stroke-width="1"/>'
    '<circle cx="29.5" cy="40" r="4.2" fill="#2A2C2E"/><circle cx="29.5" cy="40" r="1.5" fill="#4A4D50"/>'
    '<rect x="31" y="30" width="24" height="21" rx="1" fill="#1E3150"/>'
    '<path d="M33 34 H52 M33 37.5 H47 M33 41 H52 M33 44.5 H45" stroke="#3E5F8C" stroke-width=".6"/>'
    '<rect x="41" y="38.5" width="5" height="5" fill="#0E1A2C"/><rect x="48" y="43" width="4" height="3" fill="#0E1A2C"/>'
    '<circle cx="51.5" cy="33" r="2.6" fill="#5AB4FF" opacity=".35"/><circle cx="51.5" cy="33" r="1.2" fill="#8FD0FF"/>'
    '<rect x="37" y="51.5" width="6" height="5.5" rx=".6" fill="#D8DCDF" stroke="#9AA1A6" stroke-width=".5"/>'
    '<rect x="45" y="51.5" width="6" height="5.5" rx=".6" fill="#D8DCDF" stroke="#9AA1A6" stroke-width=".5"/>'
    '<rect x="53" y="52" width="4" height="4.5" rx=".6" fill="#C8A84E"/>'
    '<rect x="64.6" y="34" width="4.2" height="6" rx=".8" fill="#C9A24A"/><rect x="64.6" y="46" width="4.2" height="6" rx=".8" fill="#C9A24A"/>'
    + ''.join(f'<circle cx="{x}" cy="{y}" r="1.2" fill="#B9AEC6" stroke="#9A8FA8" stroke-width=".4"/>' for x, y in ((26.6, 29.6), (61.4, 29.6), (26.6, 57.4), (61.4, 57.4))) +
    '</g>'
    '')
seis = card('Seismometer', '#D3DCE8', '#163E70', '#163E70', seis_scene,
            [(44, 27, 100, 16), (142.0, 107.6, 182, 64), (74, 64, 100, 44)],
            ['Raspberry Shake RS3D', 'The house on Ram Island', 'Cable to power + internet'],
            ['ground shaking (3 directions)', 'earthquakes · storm surf'])

# jetty wave gauge: underwater cross-section, gauge strapped to a concrete block, jetty rocks to one side, waves above
import math as _m
import random as _r


# the jetty, built like the grass: a solid rock bed in the jetty's shape, then boulders in three depths
# (a back row of smaller, lighter stones, a middle row, and bigger, darker stones in front), each its own shade,
# with a soft light edge on top and a shadow underneath. Stones sit inside the jetty's outline, so its edge is a
# row of rounded boulders and nothing hangs off. Under the surface the sea tints them, as on the island cards.
ROCKS = ['#7C7F79', '#868983', '#91938D', '#9B9E97', '#A6A8A1', '#B2B4AC']
_JET = _cub((110, 160), (128, 124), (146, 74), (168, 30))      # the jetty's seaward slope, rising to a crest above the water
def _jet_left(y):
    return 172 if y < 30 else min(_JET, key=lambda p: abs(p[1] - y))[0]
def _jetty():
    rng = _r.Random(12); o = [f'<path d="M120 172 L120 160 ' + ' '.join(f'L{x + 9:.1f} {y + 2:.1f}' for x, y in _JET[::8]) + ' L186 28 L212 26 V172Z" fill="#868983"/>']   # the bed, tucked inside the stones
    for name, rr, shades, step, ymin in [('back', (11, 14), ROCKS[3:], 1.4, 24), ('mid', (13, 17), ROCKS[1:5], 1.7, 34), ('front', (16, 21), ROCKS[:4], 2.1, 80)]:
        y = ymin; row = 0; last = None
        while y < 176:
            r0 = sum(rr) / 2; x = _jet_left(y) + r0 * .25 + (row % 2) * r0 * .7
            while x < 216:
                rx = rng.uniform(*rr); ry = rx * rng.uniform(.72, .9)
                cx = x + rng.uniform(-1.5, 1.5); cy = y + rng.uniform(-1.5, 1.5)
                if cx + rx * .1 >= _jet_left(cy) and (name != 'front' or rng.random() < .55):
                    col = rng.choice([c for c in shades if c != last]); last = col
                    o.append(f'<path d="{_blob(cx, cy, rx, ry, rng)}" fill="{col}"/>' + _specks(cx, cy, rx, ry, rng))
                x += rx * step
            y += sum(rr) / 2 * step * .8; row += 1
        if name == 'back':       # a row of boulders along the outline itself, so the jetty's edge is all rounded stone
            for k in range(14):
                cy = 30 + k * 10 + rng.uniform(-2, 2); rx = rng.uniform(10, 13); ry = rx * .8; cx = _jet_left(cy) + rx * .2
                col = rng.choice(ROCKS[2:]); o.append(f'<path d="{_blob(cx, cy, rx, ry, rng)}" fill="{col}"/>' + _specks(cx, cy, rx, ry, rng))
    return ''.join(o)
rocks = _jetty()


gauge_scene = (
    '<path d="M0 40 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 V170 H0Z" fill="WATER"/><path d="M16 50 q3 -1.4 6 0" fill="none" stroke="#FFFFFF" stroke-width="0.8" stroke-linecap="round" opacity=".7"/><path d="M118 47 q3 -1.4 6 0" fill="none" stroke="#FFFFFF" stroke-width="0.8" stroke-linecap="round" opacity=".7"/><path d="M60 58 q3 -1.4 6 0" fill="none" stroke="#FFFFFF" stroke-width="0.8" stroke-linecap="round" opacity=".7"/>'
    '<path d="M0 46 q8 -4 16 0 t16 0 t16 0 t16 0 t16 0 t16 0 t16 0 t16 0 t16 0 t16 0 t16 0 t16 0 t16 0" stroke="#FFFFFF" stroke-opacity=".5" fill="none"/>'
    + rocks +
    '<path d="M0 150 C40 146 90 148 150 152 L200 156 V170 H0Z" fill="#EBC686"/><circle cx="64.8" cy="158.4" r="0.47" fill="#9A6A40" fill-opacity="0.4"/><circle cx="30.2" cy="166.8" r="0.80" fill="#9A6A40" fill-opacity="0.4"/><circle cx="130.2" cy="160.7" r="0.60" fill="#9A6A40" fill-opacity="0.4"/><circle cx="14.5" cy="152.9" r="0.46" fill="#9A6A40" fill-opacity="0.4"/><circle cx="107.2" cy="158.4" r="0.52" fill="#9A6A40" fill-opacity="0.4"/><circle cx="73.1" cy="166.5" r="0.48" fill="#9A6A40" fill-opacity="0.4"/><circle cx="11.6" cy="151.8" r="0.78" fill="#9A6A40" fill-opacity="0.4"/><circle cx="101.5" cy="161.5" r="0.48" fill="#9A6A40" fill-opacity="0.4"/><circle cx="7.5" cy="161.2" r="0.43" fill="#9A6A40" fill-opacity="0.4"/><circle cx="86.7" cy="161.4" r="0.79" fill="#9A6A40" fill-opacity="0.4"/><circle cx="14.0" cy="167.0" r="0.68" fill="#9A6A40" fill-opacity="0.4"/><circle cx="18.1" cy="156.2" r="0.56" fill="#9A6A40" fill-opacity="0.4"/><circle cx="84.9" cy="155.2" r="0.71" fill="#9A6A40" fill-opacity="0.4"/><circle cx="165.4" cy="162.5" r="0.72" fill="#9A6A40" fill-opacity="0.4"/><circle cx="24.8" cy="157.5" r="0.50" fill="#9A6A40" fill-opacity="0.4"/><circle cx="44.6" cy="166.2" r="0.79" fill="#9A6A40" fill-opacity="0.4"/><circle cx="125.5" cy="167.0" r="0.73" fill="#9A6A40" fill-opacity="0.4"/><circle cx="189.5" cy="167.1" r="0.70" fill="#9A6A40" fill-opacity="0.4"/><circle cx="115.4" cy="156.5" r="0.62" fill="#9A6A40" fill-opacity="0.4"/><circle cx="79.3" cy="158.4" r="0.43" fill="#9A6A40" fill-opacity="0.4"/><circle cx="195.3" cy="157.2" r="0.53" fill="#9A6A40" fill-opacity="0.4"/><circle cx="9.3" cy="156.0" r="0.68" fill="#9A6A40" fill-opacity="0.4"/><circle cx="171.7" cy="168.9" r="0.59" fill="#9A6A40" fill-opacity="0.4"/><circle cx="57.9" cy="168.4" r="0.80" fill="#9A6A40" fill-opacity="0.4"/><circle cx="28.9" cy="168.7" r="0.56" fill="#9A6A40" fill-opacity="0.4"/><circle cx="23.6" cy="155.5" r="0.51" fill="#9A6A40" fill-opacity="0.4"/><circle cx="61.7" cy="155.5" r="0.50" fill="#9A6A40" fill-opacity="0.4"/><circle cx="163.2" cy="163.8" r="0.76" fill="#9A6A40" fill-opacity="0.4"/><circle cx="36.1" cy="166.7" r="0.60" fill="#9A6A40" fill-opacity="0.4"/><circle cx="116.3" cy="163.7" r="0.72" fill="#9A6A40" fill-opacity="0.4"/><circle cx="127.8" cy="154.3" r="0.67" fill="#9A6A40" fill-opacity="0.4"/><circle cx="74.5" cy="167.9" r="0.72" fill="#9A6A40" fill-opacity="0.4"/><circle cx="109.5" cy="165.3" r="0.60" fill="#9A6A40" fill-opacity="0.4"/><circle cx="12.6" cy="154.6" r="0.72" fill="#9A6A40" fill-opacity="0.4"/><circle cx="11.9" cy="157.4" r="0.72" fill="#9A6A40" fill-opacity="0.4"/><circle cx="41.2" cy="169.0" r="0.57" fill="#9A6A40" fill-opacity="0.4"/><circle cx="136.1" cy="159.6" r="0.78" fill="#9A6A40" fill-opacity="0.4"/><circle cx="85.5" cy="164.8" r="0.48" fill="#9A6A40" fill-opacity="0.4"/><circle cx="62.8" cy="154.3" r="0.48" fill="#9A6A40" fill-opacity="0.4"/><circle cx="117.1" cy="167.9" r="0.73" fill="#9A6A40" fill-opacity="0.4"/><circle cx="90.6" cy="154.9" r="0.73" fill="#9A6A40" fill-opacity="0.4"/><circle cx="60.0" cy="169.2" r="0.67" fill="#9A6A40" fill-opacity="0.4"/><circle cx="158.9" cy="159.4" r="0.63" fill="#9A6A40" fill-opacity="0.4"/><circle cx="139.8" cy="155.2" r="0.43" fill="#9A6A40" fill-opacity="0.4"/><circle cx="48.8" cy="169.0" r="0.67" fill="#9A6A40" fill-opacity="0.4"/><circle cx="114.9" cy="161.6" r="0.77" fill="#9A6A40" fill-opacity="0.4"/><circle cx="105.0" cy="159.9" r="0.75" fill="#9A6A40" fill-opacity="0.4"/><circle cx="175.0" cy="167.0" r="0.50" fill="#9A6A40" fill-opacity="0.4"/><circle cx="145.9" cy="157.3" r="0.53" fill="#9A6A40" fill-opacity="0.4"/><circle cx="57.6" cy="156.2" r="0.64" fill="#9A6A40" fill-opacity="0.4"/><circle cx="196.0" cy="160.2" r="0.58" fill="#9A6A40" fill-opacity="0.4"/><circle cx="23.6" cy="153.9" r="0.77" fill="#9A6A40" fill-opacity="0.4"/><circle cx="83.6" cy="158.4" r="0.59" fill="#9A6A40" fill-opacity="0.4"/><circle cx="151.4" cy="162.8" r="0.76" fill="#9A6A40" fill-opacity="0.4"/><circle cx="30.4" cy="159.1" r="0.77" fill="#9A6A40" fill-opacity="0.4"/><circle cx="97.8" cy="161.0" r="0.62" fill="#9A6A40" fill-opacity="0.4"/><circle cx="7.8" cy="160.8" r="0.43" fill="#9A6A40" fill-opacity="0.4"/><circle cx="133.6" cy="160.3" r="0.49" fill="#9A6A40" fill-opacity="0.4"/><circle cx="152.9" cy="153.5" r="0.72" fill="#9A6A40" fill-opacity="0.4"/><circle cx="114.6" cy="155.6" r="0.60" fill="#9A6A40" fill-opacity="0.4"/><circle cx="175.1" cy="165.6" r="0.63" fill="#9A6A40" fill-opacity="0.4"/><circle cx="62.7" cy="157.7" r="0.62" fill="#9A6A40" fill-opacity="0.4"/><circle cx="139.1" cy="162.2" r="0.72" fill="#9A6A40" fill-opacity="0.4"/><circle cx="118.9" cy="154.6" r="0.63" fill="#9A6A40" fill-opacity="0.4"/><circle cx="116.0" cy="156.9" r="0.53" fill="#9A6A40" fill-opacity="0.4"/><circle cx="91.2" cy="165.6" r="0.61" fill="#9A6A40" fill-opacity="0.4"/><circle cx="168.0" cy="163.0" r="0.71" fill="#9A6A40" fill-opacity="0.4"/><circle cx="188.9" cy="168.3" r="0.59" fill="#9A6A40" fill-opacity="0.4"/><circle cx="94.8" cy="162.9" r="0.61" fill="#9A6A40" fill-opacity="0.4"/><circle cx="132.8" cy="161.4" r="0.68" fill="#9A6A40" fill-opacity="0.4"/><circle cx="12.1" cy="159.6" r="0.62" fill="#9A6A40" fill-opacity="0.4"/><circle cx="140.3" cy="160.9" r="0.78" fill="#9A6A40" fill-opacity="0.4"/><circle cx="129.4" cy="164.5" r="0.75" fill="#9A6A40" fill-opacity="0.4"/><circle cx="198.6" cy="168.8" r="0.52" fill="#9A6A40" fill-opacity="0.4"/><circle cx="164.4" cy="162.8" r="0.78" fill="#9A6A40" fill-opacity="0.4"/><circle cx="56.9" cy="166.7" r="0.47" fill="#9A6A40" fill-opacity="0.4"/><circle cx="77.2" cy="154.3" r="0.59" fill="#9A6A40" fill-opacity="0.4"/><circle cx="133.7" cy="154.2" r="0.51" fill="#9A6A40" fill-opacity="0.4"/><circle cx="4.5" cy="152.6" r="0.67" fill="#9A6A40" fill-opacity="0.4"/><circle cx="92.3" cy="165.8" r="0.76" fill="#9A6A40" fill-opacity="0.4"/><circle cx="33.6" cy="154.4" r="0.69" fill="#9A6A40" fill-opacity="0.4"/><circle cx="23.4" cy="163.4" r="0.47" fill="#9A6A40" fill-opacity="0.4"/><circle cx="11.8" cy="167.4" r="0.79" fill="#9A6A40" fill-opacity="0.4"/><circle cx="153.6" cy="157.0" r="0.78" fill="#9A6A40" fill-opacity="0.4"/><circle cx="25.9" cy="158.7" r="0.61" fill="#9A6A40" fill-opacity="0.4"/><circle cx="49.5" cy="169.3" r="0.74" fill="#9A6A40" fill-opacity="0.4"/><circle cx="78.2" cy="155.0" r="0.58" fill="#9A6A40" fill-opacity="0.4"/><circle cx="174.3" cy="162.5" r="0.55" fill="#9A6A40" fill-opacity="0.4"/><circle cx="16.1" cy="155.0" r="0.54" fill="#9A6A40" fill-opacity="0.4"/><circle cx="89.8" cy="164.7" r="0.43" fill="#9A6A40" fill-opacity="0.4"/><circle cx="109.9" cy="162.0" r="0.59" fill="#9A6A40" fill-opacity="0.4"/><circle cx="176.7" cy="155.6" r="0.55" fill="#9A6A40" fill-opacity="0.4"/><circle cx="163.9" cy="163.8" r="0.61" fill="#9A6A40" fill-opacity="0.4"/><circle cx="172.8" cy="156.0" r="0.79" fill="#9A6A40" fill-opacity="0.4"/><circle cx="55.7" cy="165.8" r="0.79" fill="#9A6A40" fill-opacity="0.4"/><circle cx="83.1" cy="154.1" r="0.52" fill="#9A6A40" fill-opacity="0.4"/><circle cx="71.8" cy="152.8" r="0.72" fill="#9A6A40" fill-opacity="0.4"/><circle cx="176.8" cy="159.2" r="0.47" fill="#9A6A40" fill-opacity="0.4"/><circle cx="191.5" cy="162.0" r="0.77" fill="#9A6A40" fill-opacity="0.4"/><circle cx="30.2" cy="166.3" r="0.52" fill="#9A6A40" fill-opacity="0.4"/><circle cx="35.2" cy="154.3" r="0.77" fill="#9A6A40" fill-opacity="0.4"/><circle cx="46.4" cy="161.9" r="0.69" fill="#9A6A40" fill-opacity="0.4"/><circle cx="46.7" cy="153.4" r="0.44" fill="#9A6A40" fill-opacity="0.4"/><circle cx="97.0" cy="164.2" r="0.58" fill="#9A6A40" fill-opacity="0.4"/><circle cx="117.8" cy="154.0" r="0.78" fill="#9A6A40" fill-opacity="0.4"/><circle cx="52.5" cy="163.1" r="0.72" fill="#9A6A40" fill-opacity="0.4"/><circle cx="0.8" cy="152.7" r="0.75" fill="#9A6A40" fill-opacity="0.4"/><circle cx="83.8" cy="153.5" r="0.75" fill="#9A6A40" fill-opacity="0.4"/><circle cx="73.9" cy="160.0" r="0.55" fill="#9A6A40" fill-opacity="0.4"/><circle cx="113.3" cy="162.0" r="0.77" fill="#9A6A40" fill-opacity="0.4"/><circle cx="190.6" cy="159.9" r="0.47" fill="#9A6A40" fill-opacity="0.4"/><circle cx="138.1" cy="161.7" r="0.51" fill="#9A6A40" fill-opacity="0.4"/><circle cx="103.1" cy="154.4" r="0.48" fill="#9A6A40" fill-opacity="0.4"/><circle cx="123.5" cy="153.7" r="0.50" fill="#9A6A40" fill-opacity="0.4"/><circle cx="135.2" cy="158.2" r="0.54" fill="#9A6A40" fill-opacity="0.4"/><circle cx="10.8" cy="165.1" r="0.53" fill="#9A6A40" fill-opacity="0.4"/><circle cx="179.9" cy="162.5" r="0.49" fill="#9A6A40" fill-opacity="0.4"/><circle cx="156.0" cy="159.2" r="0.43" fill="#9A6A40" fill-opacity="0.4"/><circle cx="174.9" cy="158.8" r="0.43" fill="#9A6A40" fill-opacity="0.4"/><circle cx="159.6" cy="165.4" r="0.63" fill="#9A6A40" fill-opacity="0.4"/><circle cx="78.5" cy="155.5" r="0.60" fill="#9A6A40" fill-opacity="0.4"/><circle cx="79.8" cy="168.4" r="0.46" fill="#9A6A40" fill-opacity="0.4"/><circle cx="20.7" cy="166.2" r="0.58" fill="#9A6A40" fill-opacity="0.4"/><circle cx="126.9" cy="161.1" r="0.74" fill="#9A6A40" fill-opacity="0.4"/><circle cx="12.4" cy="158.5" r="0.61" fill="#9A6A40" fill-opacity="0.4"/><circle cx="13.5" cy="163.8" r="0.79" fill="#9A6A40" fill-opacity="0.4"/><circle cx="41.8" cy="157.8" r="0.74" fill="#9A6A40" fill-opacity="0.4"/><circle cx="32.5" cy="164.3" r="0.66" fill="#9A6A40" fill-opacity="0.4"/><circle cx="68.0" cy="159.1" r="0.55" fill="#9A6A40" fill-opacity="0.4"/><circle cx="10.5" cy="152.3" r="0.47" fill="#9A6A40" fill-opacity="0.4"/><circle cx="0.0" cy="152.5" r="0.70" fill="#9A6A40" fill-opacity="0.4"/><circle cx="30.3" cy="156.2" r="0.48" fill="#9A6A40" fill-opacity="0.4"/><circle cx="20.3" cy="153.0" r="0.74" fill="#9A6A40" fill-opacity="0.4"/><circle cx="72.7" cy="167.3" r="0.67" fill="#9A6A40" fill-opacity="0.4"/><circle cx="5.1" cy="156.4" r="0.51" fill="#9A6A40" fill-opacity="0.4"/><circle cx="174.9" cy="159.4" r="0.59" fill="#9A6A40" fill-opacity="0.4"/><circle cx="122.8" cy="155.5" r="0.59" fill="#9A6A40" fill-opacity="0.4"/><circle cx="29.7" cy="156.3" r="0.79" fill="#9A6A40" fill-opacity="0.4"/><circle cx="50.5" cy="169.0" r="0.63" fill="#9A6A40" fill-opacity="0.4"/><circle cx="69.5" cy="156.4" r="0.79" fill="#9A6A40" fill-opacity="0.4"/><ellipse cx="22" cy="162" rx="2.4" ry="1.4" fill="#BCAE99"/><ellipse cx="140" cy="164" rx="2.8" ry="1.7" fill="#BCAE99"/><ellipse cx="178" cy="166" rx="1.8" ry="1.1" fill="#BCAE99"/><ellipse cx="36" cy="166" rx="1.6" ry="1" fill="#BCAE99"/><g opacity=".42"><path d="M0 40 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 q5.5 1.3 11 0 q5.5 -1.3 11 0 V170 H0Z" fill="WATER"/></g>'
    '<rect x="52" y="132" width="76" height="20" rx="2" fill="#C9C5BE" stroke="#9A968F"/>'
    '<clipPath id="slvc"><path d="M68.5 119.6 H111 A2.6 6.4 0 0 1 111 132.4 H68.5 A2.6 6.4 0 0 1 68.5 119.6Z"/></clipPath>'
    '<rect x="62.5" y="120" width="55" height="12" rx="5" fill="#1F2326"/>'                                    # the black gauge housing
    '<path d="M68.5 119.6 H111 A2.6 6.4 0 0 1 111 132.4 H68.5 A2.6 6.4 0 0 1 68.5 119.6Z" fill="#F2F2EE"/>'          # white anti-slip rug underlay, wrapped round it
    '<g clip-path="url(#slvc)" fill="#2A2F33" fill-opacity=".28"><rect x="70.97" y="119.89" width=".6" height="0.24"/><rect x="72.43" y="119.89" width=".6" height="0.24"/><rect x="73.88" y="119.89" width=".6" height="0.24"/><rect x="75.33" y="119.89" width=".6" height="0.24"/><rect x="76.78" y="119.89" width=".6" height="0.24"/><rect x="78.24" y="119.89" width=".6" height="0.24"/><rect x="79.69" y="119.89" width=".6" height="0.24"/><rect x="81.14" y="119.89" width=".6" height="0.24"/><rect x="82.60" y="119.89" width=".6" height="0.24"/><rect x="84.05" y="119.89" width=".6" height="0.24"/><rect x="85.50" y="119.89" width=".6" height="0.24"/><rect x="86.95" y="119.89" width=".6" height="0.24"/><rect x="88.41" y="119.89" width=".6" height="0.24"/><rect x="89.86" y="119.89" width=".6" height="0.24"/><rect x="91.31" y="119.89" width=".6" height="0.24"/><rect x="92.76" y="119.89" width=".6" height="0.24"/><rect x="94.22" y="119.89" width=".6" height="0.24"/><rect x="95.67" y="119.89" width=".6" height="0.24"/><rect x="97.12" y="119.89" width=".6" height="0.24"/><rect x="98.57" y="119.89" width=".6" height="0.24"/><rect x="100.03" y="119.89" width=".6" height="0.24"/><rect x="101.48" y="119.89" width=".6" height="0.24"/><rect x="102.93" y="119.89" width=".6" height="0.24"/><rect x="104.38" y="119.89" width=".6" height="0.24"/><rect x="105.84" y="119.89" width=".6" height="0.24"/><rect x="107.29" y="119.89" width=".6" height="0.24"/><rect x="70.37" y="120.44" width=".6" height="0.38"/><rect x="71.87" y="120.44" width=".6" height="0.38"/><rect x="73.37" y="120.44" width=".6" height="0.38"/><rect x="74.87" y="120.44" width=".6" height="0.38"/><rect x="76.37" y="120.44" width=".6" height="0.38"/><rect x="77.87" y="120.44" width=".6" height="0.38"/><rect x="79.37" y="120.44" width=".6" height="0.38"/><rect x="80.87" y="120.44" width=".6" height="0.38"/><rect x="82.37" y="120.44" width=".6" height="0.38"/><rect x="83.87" y="120.44" width=".6" height="0.38"/><rect x="85.37" y="120.44" width=".6" height="0.38"/><rect x="86.87" y="120.44" width=".6" height="0.38"/><rect x="88.37" y="120.44" width=".6" height="0.38"/><rect x="89.87" y="120.44" width=".6" height="0.38"/><rect x="91.37" y="120.44" width=".6" height="0.38"/><rect x="92.87" y="120.44" width=".6" height="0.38"/><rect x="94.37" y="120.44" width=".6" height="0.38"/><rect x="95.87" y="120.44" width=".6" height="0.38"/><rect x="97.37" y="120.44" width=".6" height="0.38"/><rect x="98.87" y="120.44" width=".6" height="0.38"/><rect x="100.37" y="120.44" width=".6" height="0.38"/><rect x="101.87" y="120.44" width=".6" height="0.38"/><rect x="103.37" y="120.44" width=".6" height="0.38"/><rect x="104.87" y="120.44" width=".6" height="0.38"/><rect x="106.37" y="120.44" width=".6" height="0.38"/><rect x="107.87" y="120.44" width=".6" height="0.38"/><rect x="69.86" y="121.36" width=".6" height="0.50"/><rect x="71.40" y="121.36" width=".6" height="0.50"/><rect x="72.94" y="121.36" width=".6" height="0.50"/><rect x="74.48" y="121.36" width=".6" height="0.50"/><rect x="76.02" y="121.36" width=".6" height="0.50"/><rect x="77.56" y="121.36" width=".6" height="0.50"/><rect x="79.10" y="121.36" width=".6" height="0.50"/><rect x="80.64" y="121.36" width=".6" height="0.50"/><rect x="82.18" y="121.36" width=".6" height="0.50"/><rect x="83.72" y="121.36" width=".6" height="0.50"/><rect x="85.26" y="121.36" width=".6" height="0.50"/><rect x="86.80" y="121.36" width=".6" height="0.50"/><rect x="88.34" y="121.36" width=".6" height="0.50"/><rect x="89.88" y="121.36" width=".6" height="0.50"/><rect x="91.42" y="121.36" width=".6" height="0.50"/><rect x="92.96" y="121.36" width=".6" height="0.50"/><rect x="94.50" y="121.36" width=".6" height="0.50"/><rect x="96.04" y="121.36" width=".6" height="0.50"/><rect x="97.59" y="121.36" width=".6" height="0.50"/><rect x="99.13" y="121.36" width=".6" height="0.50"/><rect x="100.67" y="121.36" width=".6" height="0.50"/><rect x="102.21" y="121.36" width=".6" height="0.50"/><rect x="103.75" y="121.36" width=".6" height="0.50"/><rect x="105.29" y="121.36" width=".6" height="0.50"/><rect x="106.83" y="121.36" width=".6" height="0.50"/><rect x="108.37" y="121.36" width=".6" height="0.50"/><rect x="69.46" y="122.60" width=".6" height="0.60"/><rect x="71.03" y="122.60" width=".6" height="0.60"/><rect x="72.61" y="122.60" width=".6" height="0.60"/><rect x="74.18" y="122.60" width=".6" height="0.60"/><rect x="75.75" y="122.60" width=".6" height="0.60"/><rect x="77.32" y="122.60" width=".6" height="0.60"/><rect x="78.89" y="122.60" width=".6" height="0.60"/><rect x="80.46" y="122.60" width=".6" height="0.60"/><rect x="82.03" y="122.60" width=".6" height="0.60"/><rect x="83.61" y="122.60" width=".6" height="0.60"/><rect x="85.18" y="122.60" width=".6" height="0.60"/><rect x="86.75" y="122.60" width=".6" height="0.60"/><rect x="88.32" y="122.60" width=".6" height="0.60"/><rect x="89.89" y="122.60" width=".6" height="0.60"/><rect x="91.46" y="122.60" width=".6" height="0.60"/><rect x="93.04" y="122.60" width=".6" height="0.60"/><rect x="94.61" y="122.60" width=".6" height="0.60"/><rect x="96.18" y="122.60" width=".6" height="0.60"/><rect x="97.75" y="122.60" width=".6" height="0.60"/><rect x="99.32" y="122.60" width=".6" height="0.60"/><rect x="100.89" y="122.60" width=".6" height="0.60"/><rect x="102.46" y="122.60" width=".6" height="0.60"/><rect x="104.04" y="122.60" width=".6" height="0.60"/><rect x="105.61" y="122.60" width=".6" height="0.60"/><rect x="107.18" y="122.60" width=".6" height="0.60"/><rect x="108.75" y="122.60" width=".6" height="0.60"/><rect x="69.21" y="124.07" width=".6" height="0.66"/><rect x="70.80" y="124.07" width=".6" height="0.66"/><rect x="72.40" y="124.07" width=".6" height="0.66"/><rect x="73.99" y="124.07" width=".6" height="0.66"/><rect x="75.58" y="124.07" width=".6" height="0.66"/><rect x="77.17" y="124.07" width=".6" height="0.66"/><rect x="78.76" y="124.07" width=".6" height="0.66"/><rect x="80.35" y="124.07" width=".6" height="0.66"/><rect x="81.94" y="124.07" width=".6" height="0.66"/><rect x="83.53" y="124.07" width=".6" height="0.66"/><rect x="85.12" y="124.07" width=".6" height="0.66"/><rect x="86.72" y="124.07" width=".6" height="0.66"/><rect x="88.31" y="124.07" width=".6" height="0.66"/><rect x="89.90" y="124.07" width=".6" height="0.66"/><rect x="91.49" y="124.07" width=".6" height="0.66"/><rect x="93.08" y="124.07" width=".6" height="0.66"/><rect x="94.67" y="124.07" width=".6" height="0.66"/><rect x="96.26" y="124.07" width=".6" height="0.66"/><rect x="97.85" y="124.07" width=".6" height="0.66"/><rect x="99.44" y="124.07" width=".6" height="0.66"/><rect x="101.03" y="124.07" width=".6" height="0.66"/><rect x="102.63" y="124.07" width=".6" height="0.66"/><rect x="104.22" y="124.07" width=".6" height="0.66"/><rect x="105.81" y="124.07" width=".6" height="0.66"/><rect x="107.40" y="124.07" width=".6" height="0.66"/><rect x="108.99" y="124.07" width=".6" height="0.66"/><rect x="69.13" y="125.66" width=".6" height="0.68"/><rect x="70.73" y="125.66" width=".6" height="0.68"/><rect x="72.32" y="125.66" width=".6" height="0.68"/><rect x="73.92" y="125.66" width=".6" height="0.68"/><rect x="75.52" y="125.66" width=".6" height="0.68"/><rect x="77.12" y="125.66" width=".6" height="0.68"/><rect x="78.72" y="125.66" width=".6" height="0.68"/><rect x="80.31" y="125.66" width=".6" height="0.68"/><rect x="81.91" y="125.66" width=".6" height="0.68"/><rect x="83.51" y="125.66" width=".6" height="0.68"/><rect x="85.11" y="125.66" width=".6" height="0.68"/><rect x="86.70" y="125.66" width=".6" height="0.68"/><rect x="88.30" y="125.66" width=".6" height="0.68"/><rect x="89.90" y="125.66" width=".6" height="0.68"/><rect x="91.50" y="125.66" width=".6" height="0.68"/><rect x="93.09" y="125.66" width=".6" height="0.68"/><rect x="94.69" y="125.66" width=".6" height="0.68"/><rect x="96.29" y="125.66" width=".6" height="0.68"/><rect x="97.89" y="125.66" width=".6" height="0.68"/><rect x="99.49" y="125.66" width=".6" height="0.68"/><rect x="101.08" y="125.66" width=".6" height="0.68"/><rect x="102.68" y="125.66" width=".6" height="0.68"/><rect x="104.28" y="125.66" width=".6" height="0.68"/><rect x="105.88" y="125.66" width=".6" height="0.68"/><rect x="107.47" y="125.66" width=".6" height="0.68"/><rect x="109.07" y="125.66" width=".6" height="0.68"/><rect x="69.21" y="127.27" width=".6" height="0.66"/><rect x="70.80" y="127.27" width=".6" height="0.66"/><rect x="72.40" y="127.27" width=".6" height="0.66"/><rect x="73.99" y="127.27" width=".6" height="0.66"/><rect x="75.58" y="127.27" width=".6" height="0.66"/><rect x="77.17" y="127.27" width=".6" height="0.66"/><rect x="78.76" y="127.27" width=".6" height="0.66"/><rect x="80.35" y="127.27" width=".6" height="0.66"/><rect x="81.94" y="127.27" width=".6" height="0.66"/><rect x="83.53" y="127.27" width=".6" height="0.66"/><rect x="85.12" y="127.27" width=".6" height="0.66"/><rect x="86.72" y="127.27" width=".6" height="0.66"/><rect x="88.31" y="127.27" width=".6" height="0.66"/><rect x="89.90" y="127.27" width=".6" height="0.66"/><rect x="91.49" y="127.27" width=".6" height="0.66"/><rect x="93.08" y="127.27" width=".6" height="0.66"/><rect x="94.67" y="127.27" width=".6" height="0.66"/><rect x="96.26" y="127.27" width=".6" height="0.66"/><rect x="97.85" y="127.27" width=".6" height="0.66"/><rect x="99.44" y="127.27" width=".6" height="0.66"/><rect x="101.03" y="127.27" width=".6" height="0.66"/><rect x="102.63" y="127.27" width=".6" height="0.66"/><rect x="104.22" y="127.27" width=".6" height="0.66"/><rect x="105.81" y="127.27" width=".6" height="0.66"/><rect x="107.40" y="127.27" width=".6" height="0.66"/><rect x="108.99" y="127.27" width=".6" height="0.66"/><rect x="69.46" y="128.80" width=".6" height="0.60"/><rect x="71.03" y="128.80" width=".6" height="0.60"/><rect x="72.61" y="128.80" width=".6" height="0.60"/><rect x="74.18" y="128.80" width=".6" height="0.60"/><rect x="75.75" y="128.80" width=".6" height="0.60"/><rect x="77.32" y="128.80" width=".6" height="0.60"/><rect x="78.89" y="128.80" width=".6" height="0.60"/><rect x="80.46" y="128.80" width=".6" height="0.60"/><rect x="82.03" y="128.80" width=".6" height="0.60"/><rect x="83.61" y="128.80" width=".6" height="0.60"/><rect x="85.18" y="128.80" width=".6" height="0.60"/><rect x="86.75" y="128.80" width=".6" height="0.60"/><rect x="88.32" y="128.80" width=".6" height="0.60"/><rect x="89.89" y="128.80" width=".6" height="0.60"/><rect x="91.46" y="128.80" width=".6" height="0.60"/><rect x="93.04" y="128.80" width=".6" height="0.60"/><rect x="94.61" y="128.80" width=".6" height="0.60"/><rect x="96.18" y="128.80" width=".6" height="0.60"/><rect x="97.75" y="128.80" width=".6" height="0.60"/><rect x="99.32" y="128.80" width=".6" height="0.60"/><rect x="100.89" y="128.80" width=".6" height="0.60"/><rect x="102.46" y="128.80" width=".6" height="0.60"/><rect x="104.04" y="128.80" width=".6" height="0.60"/><rect x="105.61" y="128.80" width=".6" height="0.60"/><rect x="107.18" y="128.80" width=".6" height="0.60"/><rect x="108.75" y="128.80" width=".6" height="0.60"/><rect x="69.86" y="130.13" width=".6" height="0.50"/><rect x="71.40" y="130.13" width=".6" height="0.50"/><rect x="72.94" y="130.13" width=".6" height="0.50"/><rect x="74.48" y="130.13" width=".6" height="0.50"/><rect x="76.02" y="130.13" width=".6" height="0.50"/><rect x="77.56" y="130.13" width=".6" height="0.50"/><rect x="79.10" y="130.13" width=".6" height="0.50"/><rect x="80.64" y="130.13" width=".6" height="0.50"/><rect x="82.18" y="130.13" width=".6" height="0.50"/><rect x="83.72" y="130.13" width=".6" height="0.50"/><rect x="85.26" y="130.13" width=".6" height="0.50"/><rect x="86.80" y="130.13" width=".6" height="0.50"/><rect x="88.34" y="130.13" width=".6" height="0.50"/><rect x="89.88" y="130.13" width=".6" height="0.50"/><rect x="91.42" y="130.13" width=".6" height="0.50"/><rect x="92.96" y="130.13" width=".6" height="0.50"/><rect x="94.50" y="130.13" width=".6" height="0.50"/><rect x="96.04" y="130.13" width=".6" height="0.50"/><rect x="97.59" y="130.13" width=".6" height="0.50"/><rect x="99.13" y="130.13" width=".6" height="0.50"/><rect x="100.67" y="130.13" width=".6" height="0.50"/><rect x="102.21" y="130.13" width=".6" height="0.50"/><rect x="103.75" y="130.13" width=".6" height="0.50"/><rect x="105.29" y="130.13" width=".6" height="0.50"/><rect x="106.83" y="130.13" width=".6" height="0.50"/><rect x="108.37" y="130.13" width=".6" height="0.50"/><rect x="70.37" y="131.18" width=".6" height="0.38"/><rect x="71.87" y="131.18" width=".6" height="0.38"/><rect x="73.37" y="131.18" width=".6" height="0.38"/><rect x="74.87" y="131.18" width=".6" height="0.38"/><rect x="76.37" y="131.18" width=".6" height="0.38"/><rect x="77.87" y="131.18" width=".6" height="0.38"/><rect x="79.37" y="131.18" width=".6" height="0.38"/><rect x="80.87" y="131.18" width=".6" height="0.38"/><rect x="82.37" y="131.18" width=".6" height="0.38"/><rect x="83.87" y="131.18" width=".6" height="0.38"/><rect x="85.37" y="131.18" width=".6" height="0.38"/><rect x="86.87" y="131.18" width=".6" height="0.38"/><rect x="88.37" y="131.18" width=".6" height="0.38"/><rect x="89.87" y="131.18" width=".6" height="0.38"/><rect x="91.37" y="131.18" width=".6" height="0.38"/><rect x="92.87" y="131.18" width=".6" height="0.38"/><rect x="94.37" y="131.18" width=".6" height="0.38"/><rect x="95.87" y="131.18" width=".6" height="0.38"/><rect x="97.37" y="131.18" width=".6" height="0.38"/><rect x="98.87" y="131.18" width=".6" height="0.38"/><rect x="100.37" y="131.18" width=".6" height="0.38"/><rect x="101.87" y="131.18" width=".6" height="0.38"/><rect x="103.37" y="131.18" width=".6" height="0.38"/><rect x="104.87" y="131.18" width=".6" height="0.38"/><rect x="106.37" y="131.18" width=".6" height="0.38"/><rect x="107.87" y="131.18" width=".6" height="0.38"/><rect x="70.97" y="131.87" width=".6" height="0.24"/><rect x="72.43" y="131.87" width=".6" height="0.24"/><rect x="73.88" y="131.87" width=".6" height="0.24"/><rect x="75.33" y="131.87" width=".6" height="0.24"/><rect x="76.78" y="131.87" width=".6" height="0.24"/><rect x="78.24" y="131.87" width=".6" height="0.24"/><rect x="79.69" y="131.87" width=".6" height="0.24"/><rect x="81.14" y="131.87" width=".6" height="0.24"/><rect x="82.60" y="131.87" width=".6" height="0.24"/><rect x="84.05" y="131.87" width=".6" height="0.24"/><rect x="85.50" y="131.87" width=".6" height="0.24"/><rect x="86.95" y="131.87" width=".6" height="0.24"/><rect x="88.41" y="131.87" width=".6" height="0.24"/><rect x="89.86" y="131.87" width=".6" height="0.24"/><rect x="91.31" y="131.87" width=".6" height="0.24"/><rect x="92.76" y="131.87" width=".6" height="0.24"/><rect x="94.22" y="131.87" width=".6" height="0.24"/><rect x="95.67" y="131.87" width=".6" height="0.24"/><rect x="97.12" y="131.87" width=".6" height="0.24"/><rect x="98.57" y="131.87" width=".6" height="0.24"/><rect x="100.03" y="131.87" width=".6" height="0.24"/><rect x="101.48" y="131.87" width=".6" height="0.24"/><rect x="102.93" y="131.87" width=".6" height="0.24"/><rect x="104.38" y="131.87" width=".6" height="0.24"/><rect x="105.84" y="131.87" width=".6" height="0.24"/><rect x="107.29" y="131.87" width=".6" height="0.24"/></g>'   # anti-slip rug underlay: tiny square holes; the columns bow out at both ends like a barrel, following the sleeve's curved ends
    '<path d="M111 119.6 A2.6 6.4 0 0 1 111 132.4" stroke="#C9CCC6" stroke-width=".6" fill="none"/>'
    '<path d="M78 119.2 A1.3 6.8 0 0 1 78 132.8 M102 119.2 A1.3 6.8 0 0 1 102 132.8" stroke="#7F8B94" stroke-width="1.6" stroke-linecap="round" fill="none"/>'   # straps, curving round the cylinder
    '<path d="M58 132 V130.6" stroke="#7F8B94" stroke-width="1"/><circle cx="58" cy="129.2" r="1.5" fill="none" stroke="#7F8B94" stroke-width="1"/><path d="M122 132 V130.6" stroke="#7F8B94" stroke-width="1"/><circle cx="122" cy="129.2" r="1.5" fill="none" stroke="#7F8B94" stroke-width="1"/>'                                                     # screw eyes in the top of the concrete block
    '<path d="M58 128.4 L90 76 L122 128.4" stroke="#EDE3D6" stroke-width="1.6" fill="none"/>'                  # the lifting rope, tied off to them
    '<circle cx="58" cy="128.6" r="1.2" fill="#D8CCBB"/><circle cx="122" cy="128.6" r="1.2" fill="#D8CCBB"/>'
    '<path d="M90 76 V48" stroke="#EDE3D6" stroke-width="1.4" stroke-dasharray="3 3"/>')
gauge = card('Wave gauge', '#F5D3E2', '#B8417A', '#8E2F5D', gauge_scene,
             [(86, 126, 60, 98), (90, 146, 40, 158), (172, 112, 140, 70)],
             ['Pressure wave gauge', 'Concrete block on the sea floor', 'The jetty spur'],
             ['wave height · period', 'water level · water depth'])

for k, svg in (('seis', seis), ('gauge', gauge)):
    open(os.path.join(OUT, f'instr-{k}.svg'), 'w', encoding='utf-8').write(svg)
print('ok')
