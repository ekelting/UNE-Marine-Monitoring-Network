"""One-off: give the hand-made instrument drawings the house grass style (a rounded turf band with a few small tufts),
and turn the wave radar's sandy island into a green-topped granite island like Ram Island.
Run once on the original drawings; it reads and writes web/img/instr-*.svg."""
import os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from grass import BLADE, rows, STYLES, cub, green_cap, scatter, yat
import math

IMG = os.path.join(os.path.dirname(__file__), '..', 'web', 'img')
ROCK, ROCK_SHADE = '#C9B49A', '#A8927C'

def ground(name):
    p = os.path.join(IMG, f'instr-{name}.svg'); s = open(p).read()
    bases = [(float(a), float(b)) for a, b in BLADE.findall(s)]
    if not bases: return
    first = BLADE.search(s).start(); s = BLADE.sub('', s)
    s = s[:first] + STYLES['M'](rows(bases)) + s[first:]
    if name == 'wx':      # dot a few tufts over the meadow, some in front of the station's legs
        k = s.index('stroke="#231F20" stroke-opacity=".6"'); k = s.rindex('<path', 0, k)
        s = s[:k] + scatter(lambda x: (136 - 4 * math.sin(x / 60), 147), 4, 196, 8, seed=31) + s[k:]
    open(p, 'w').write(s)

def _blob(cx, cy, rx, ry, rng):
    n = 10; pts = []
    for k in range(n):
        a = 2 * math.pi * k / n + rng.uniform(-.12, .12); f = rng.uniform(.93, 1.07)
        pts.append((cx + math.cos(a) * rx * f, cy + math.sin(a) * ry * f * (.8 if math.sin(a) > 0 else 1)))
    d = f'M{pts[0][0]:.1f} {pts[0][1]:.1f}'
    for k in range(n):
        p0, p1, p2, p3 = pts[k - 1], pts[k], pts[(k + 1) % n], pts[(k + 2) % n]
        d += f' C{p1[0] + (p2[0] - p0[0]) / 6:.1f} {p1[1] + (p2[1] - p0[1]) / 6:.1f} {p2[0] - (p3[0] - p1[0]) / 6:.1f} {p2[1] - (p3[1] - p1[1]) / 6:.1f} {p2[0]:.1f} {p2[1]:.1f}'
    return d + 'Z'

def radar_tower():
    """The wave radar as in the photos: a three-sided lattice mast (legs left, center and right, so two faces show),
    guy wires to its sides, the solar panel flat against its right side and the processor box against its left,
    a flat triangular top plate as wide as the mast, the white turning-gear housing, and the long white antenna."""
    import random
    rng = random.Random(4); o = []
    L, C, R, TOP, BASE = 83, 93, 103, 40, 127
    o.append(f'<path d="M54 129 L{L} 66 M134 127 L{R} 66" stroke="#84909B" stroke-width=".55" fill="none"/>')           # guy wires, to the mast's sides
    # lattice: horizontal rungs, and diagonal braces on each visible face
    rungs = ' '.join(f'M{L} {y} H{R}' for y in range(BASE - 6, TOP, -9))
    braces = ' '.join(f'M{L} {y} L{C} {y - 9} M{C} {y} L{R} {y - 9}' for y in range(BASE - 6, TOP + 9, -9))
    o.append(f'<path d="{rungs} {braces}" stroke="#B3BCC3" stroke-width=".6" fill="none"/>')
    o.append(f'<path d="M{L} {BASE} V{TOP} M{R} {BASE} V{TOP}" stroke="#A9B3BC" stroke-width="1.3" stroke-linecap="round"/>')
    o.append(f'<path d="M{C} {BASE} V{TOP}" stroke="#A9B3BC" stroke-width="1.3" stroke-linecap="round"/>')          # the center leg
    # the solar panel fixed flat across the right face (center leg to right leg), and the processor box across the left face,
    # each slanting with its face so they read as fixed at an angle round the three-sided mast
    def face(x0, x1, y0, h, dy):
        return f'M{x0} {y0} L{x1} {y0 + dy} L{x1} {y0 + dy + h} L{x0} {y0 + h}Z'
    o.append(f'<path d="{face(C + .6, R + .6, 76, 34, -3)}" fill="#1C2E4A"/>')
    grid = ' '.join(f'M{C + .6} {76 + k * 34 / 8:.1f} L{R + .6} {73 + k * 34 / 8:.1f}' for k in range(1, 8))
    grid += ' ' + ' '.join(f'M{C + .6 + (R - C) * t:.1f} {76 - 3 * t:.1f} V{110 - 3 * t:.1f}' for t in (1 / 3, 2 / 3))
    o.append(f'<path d="{grid}" stroke="#33496A" stroke-width=".5"/>')
    o.append(f'<path d="{face(L - .6, C - .6, 104, 9, 2)}" fill="#C9CED2" stroke="#9AA6AF" stroke-width=".5"/>')
    # granite boulders at its foot
    for cx, cy, rx, ry, col in [(82, 127.5, 7, 4.2, '#DAD6CC'), (103, 128, 8, 4.6, '#E3DFD6'), (93, 129.5, 6, 3.2, '#CFCAC0')]:
        o.append(f'<path d="{_blob(cx, cy, rx, ry, rng)}" fill="{col}"/>')
        for _ in range(5):
            a = rng.uniform(0, 6.28); f = rng.uniform(0, .7)
            o.append(f'<circle cx="{cx + math.cos(a) * rx * f:.1f}" cy="{cy + math.sin(a) * ry * f:.1f}" r=".45" fill="#8A877F" fill-opacity=".5"/>')
    # the flat triangular top plate, exactly as wide as the mast, then the turning gear housing and the antenna
    o.append(f'<path d="M{L - .7} {TOP - 3} H{R + .7} L{C} {TOP + 5}Z" fill="#6E767C"/><path d="M{L - .7} {TOP - 3} H{R + .7}" stroke="#9AA3A9" stroke-width="1"/>')
    # the turning gear: a short upright cylinder, drawn flat like the wave gauge, its top and bottom edges curving round
    cx0, cx1, ct, cb = C - 5.5, C + 5.5, TOP - 12.5, TOP - 3.5
    o.append(f'<path d="M{cx0} {ct} V{cb} A5.5 1.6 0 0 0 {cx1} {cb} V{ct} A5.5 1.6 0 0 0 {cx0} {ct}Z" fill="#E9ECEE"/>')
    o.append(f'<path d="M{cx0} {cb - 2.4} A5.5 1.6 0 0 0 {cx1} {cb - 2.4}" stroke="#C3CAD0" stroke-width="1" fill="none"/>')
    o.append('<rect x="60" y="23" width="66" height="6" rx="3" fill="#EEF1F3" stroke="#A7B0B6" stroke-width=".6"/>')
    o.append('<path d="M62 27.6 H124" stroke="#D2D8DC" stroke-width="1"/>')
    o.append('<ellipse cx="61.6" cy="26" rx="1.8" ry="3" fill="#7C858B"/><ellipse cx="124.4" cy="26" rx="1.8" ry="3" fill="#C9D0D5" stroke="#A7B0B6" stroke-width=".5"/>')
    return ''.join(o)

def radar():
    p = os.path.join(IMG, 'instr-radar.svg'); s = open(p).read()
    top = cub((14, 146), (28, 132), (58, 124), (100, 124)) + cub((100, 124), (142, 124), (172, 132), (188, 146))
    s = s.replace('fill="#E8CB9C"/>', f'fill="{ROCK}"/>').replace('fill="#CFA97A" opacity=".7"/>', f'fill="{ROCK_SHADE}" opacity=".7"/>')
    s = s.replace('<ellipse cx="60" cy="129" rx="5" ry="3.0" fill="#F4E3C2"/>', '')
    # sea level a little lower, then the sea washing over the foot of the island, as on the wave buoy cards
    s = s.replace('<path d="M0 141 ', '<path d="M0 145 ')
    s = re.sub(r'<path d="M(\d+) (1[45]\d) q3 -1.4 6 0"', lambda m: f'<path d="M{m.group(1)} {int(m.group(2)) + 4} q3 -1.4 6 0"', s)
    water = re.search(r'<path d="M0 145 [^"]*" fill="url\(#wav24\)"/>', s).group(0)
    k = s.index(f'fill="{ROCK_SHADE}" opacity=".7"/>') + len(f'fill="{ROCK_SHADE}" opacity=".7"/>')
    s = s[:k] + f'<g opacity=".45">{water}</g>' + s[k:]
    # swap the old tower for one drawn from the photos, and move the labels onto it
    a = s.index('<rect x="99" y="98"'); b = s.index('<path d="M132 30L162 54"')
    s = s[:a] + radar_tower() + s[b:]
    for old, new in [('M132 30L162 54', 'M110 26L150 44'), ('cx="132" cy="30" r="1.7"', 'cx="110" cy="26" r="1.7"'), ('cx="162" cy="54" r="8"', 'cx="150" cy="44" r="8"'), ('x="162" y="57.5"', 'x="150" y="47.5"'),
                     ('M95 41L68 58', 'M91 32L60 48'), ('cx="95" cy="41" r="1.7"', 'cx="91" cy="32" r="1.7"'), ('cx="68" cy="58" r="8"', 'cx="60" cy="48" r="8"'), ('x="68" y="61.5"', 'x="60" y="51.5"'),
                     ('M116 104L156 108', 'M98 92L150 94'), ('cx="116" cy="104" r="1.7"', 'cx="98" cy="92" r="1.7"'), ('cx="156" cy="108" r="8"', 'cx="150" cy="94" r="8"'), ('x="156" y="111.5"', 'x="150" y="97.5"')]:
        assert old in s, old; s = s.replace(old, new)
    first = BLADE.search(s).start(); s = BLADE.sub('', s)
    run = [[(x, y) for x, y in top if 26 <= x <= 176][::3]]
    s = s[:first] + green_cap(top, 22, 180, 17) + STYLES['M'](run, seed=5) + s[first:]
    T = run[0]
    def region(x):
        t = (x - 22) / 158; return yat(T, x) + 4, yat(T, x) + 17 * max(0, 4 * t * (1 - t)) ** .6 - 2
    k = s.index('stroke="#231F20" stroke-opacity=".6"'); k = s.rindex('<path', 0, k)
    s = s[:k] + scatter(region, 40, 158, 7, seed=33) + s[k:]
    open(p, 'w').write(s)

if __name__ == '__main__':
    for n in ['wx', 'marsh', 'oob', 'pond']: ground(n)
    radar(); print('ok')
