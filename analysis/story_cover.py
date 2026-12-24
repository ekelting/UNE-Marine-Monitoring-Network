"""story_cover.py: the cut-paper cover picture for Once Upon a Tide (Saco Bay, Explained).

One SVG, 1600x600, drawn with flat paper layers and soft shadows. Only cheap things move: the waves slide
(their shadows are offset copies, not blur filters), the buoy bobs, the gulls glide, and the lighthouse beam pulses.
"""

import math, random

W, H = 1600, 600
HZ = 330  # horizon

def wave(y,amp,wl,phase=0,step=20,x0=-200,x1=W+400):
    pts=[f"M{x0},{H+10}",f"L{x0},{y:.1f}"]; x=x0
    while x<=x1:
        pts.append(f"L{x},{y+amp*math.sin((x/wl)*2*math.pi+phase):.1f}"); x+=step
    pts.append(f"L{x1},{H+10}Z"); return ''.join(pts)


def land(y,pts_):
    d=f"M0,{H}L0,{y}"
    for x,yy in pts_: d+=f"L{x},{yy}"
    return d+f"L{W},{H}Z"


DEFS = '<defs>\n<linearGradient id="cv-sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#bfe3ea"/><stop offset=".55" stop-color="#e3f3f1"/><stop offset="1" stop-color="#fbeed6"/></linearGradient>\n<radialGradient id="cv-glow" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#ffe7a8" stop-opacity=".9"/><stop offset="1" stop-color="#ffe7a8" stop-opacity="0"/></radialGradient>\n<linearGradient id="cv-beam" x1="1" x2="0"><stop offset="0" stop-color="#fff4c9" stop-opacity=".95"/><stop offset="1" stop-color="#fff4c9" stop-opacity="0"/></linearGradient>\n<linearGradient id="cv-tower" x1="0" x2="1"><stop offset="0" stop-color="#fffdf7"/><stop offset=".7" stop-color="#f3efe4"/><stop offset="1" stop-color="#ddd6c6"/></linearGradient>\n<filter id="cv-cut" x="-5%" y="-20%" width="110%" height="140%"><feDropShadow dx="0" dy="-3" stdDeviation="3.5" flood-color="#173a4c" flood-opacity=".22"/></filter>\n<filter id="cv-cut2" x="-10%" y="-20%" width="120%" height="150%"><feDropShadow dx="2" dy="3" stdDeviation="2.6" flood-color="#173a4c" flood-opacity=".25"/></filter>\n<pattern id="cv-paper" width="6" height="6" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".6" fill="#173a4c" opacity=".05"/></pattern>\n</defs>'

NAVY = '#173a4c'; RED = '#e46a5a'; WHITE = '#fffdf7'; SH = 'filter="url(#cv-cut2)"'

def light(x=1260, v=2):
    if v==1:   # paper-cut: flat layers, no lines, soft shadows
        isl=(f'<path d="M{x-200} 354 C{x-150} 300 {x+60} 296 {x+130} 354Z" fill="#79b388"/>'
             f'<path d="M{x-150} 354 C{x-110} 322 {x+20} 318 {x+80} 354Z" fill="#9cc9a2"/>'
             f'<ellipse cx="{x+118}" cy="352" rx="20" ry="7" fill="#b7c3c8"/><ellipse cx="{x-196}" cy="353" rx="13" ry="5" fill="#b7c3c8"/>')
        house=(f'<rect x="{x-108}" y="300" width="72" height="44" rx="3" fill="#fffdf7"/>'
               f'<path d="M{x-118} 304 Q{x-72} 266 {x-26} 304 Q{x-72} 300 {x-118} 304Z" fill="#d9614a"/>'
               f'<path d="M{x-120} 305 L{x-72} 272 L{x-24} 305Z" fill="#d9614a"/>'
               f'<rect x="{x-56}" y="270" width="9" height="20" rx="2" fill="#c9b8a0"/><rect x="{x-58}" y="267" width="13" height="5" rx="2" fill="#a99782"/>'
               f'<rect x="{x-98}" y="312" width="13" height="13" rx="3" fill="#ffd97a"/><rect x="{x-75}" y="312" width="13" height="13" rx="3" fill="#ffd97a"/>'
               f'<path d="M{x-56} 344 v-18 a7 7 0 0 1 14 0 v18Z" fill="{NAVY}"/>'
               f'<rect x="{x-36}" y="318" width="24" height="26" fill="#f4efe3"/><path d="M{x-39} 320 L{x-24} 310 L{x-9} 320Z" fill="#d9614a"/>')
        tower=(f'<path d="M{x-14} 346 L{x-8} 232 Q{x+4} 226 {x+16} 232 L{x+22} 346Z" fill="#fffdf7"/>'
               f'<path d="M{x+6} 346 L{x+8} 230 Q{x+13} 230 {x+16} 232 L{x+22} 346Z" fill="#ece5d6"/>'
               f'<rect x="{x}" y="262" width="7" height="10" rx="3.5" fill="{NAVY}" opacity=".8"/><rect x="{x+1}" y="298" width="7" height="10" rx="3.5" fill="{NAVY}" opacity=".8"/>'
               f'<path d="M{x-1} 346 v-14 a5 5 0 0 1 10 0 v14Z" fill="{NAVY}"/>'
               f'<rect x="{x-15}" y="223" width="38" height="8" rx="4" fill="{NAVY}"/>'
               f'<rect x="{x-7}" y="203" width="22" height="21" rx="4" fill="{NAVY}"/><rect x="{x-3}" y="207" width="14" height="13" rx="3" fill="#ffd97a"/>'
               f'<path d="M{x-10} 205 Q{x+4} 182 {x+18} 205Z" fill="{NAVY}"/><circle cx="{x+4}" cy="184" r="3" fill="{NAVY}"/>')
        return f'<g {SH}>{isl}{house}{tower}</g>'
    if v==2:   # storybook: chubby tower, red cap, cottage with round window, flower boxes, picket fence
        isl=(f'<path d="M{x-210} 356 C{x-160} 290 {x+70} 288 {x+140} 356Z" fill="#6fae80"/>'
             f'<path d="M{x-160} 356 C{x-120} 316 {x+30} 312 {x+90} 356Z" fill="#94c79c"/>'
             + ''.join(f'<circle cx="{x+cx}" cy="{cy}" r="3" fill="{c}"/>' for cx,cy,c in ((-140,344,'#ffd97a'),(-128,350,'#f6a5a0'),(52,346,'#fff'),(64,350,'#ffd97a'),(-20,352,'#f6a5a0'))))
        fence=''.join(f'<path d="M{x-150+i*12} 352 v-12 l3 -4 l3 4 v12Z" fill="#fffdf7"/>' for i in range(5))+f'<rect x="{x-152}" y="343" width="62" height="3" rx="1.5" fill="#fffdf7"/>'
        house=(f'<rect x="{x-104}" y="298" width="78" height="48" rx="8" fill="#fffdf7"/>'
               f'<path d="M{x-114} 304 Q{x-114} 296 {x-104} 290 L{x-72} 266 Q{x-65} 261 {x-58} 266 L{x-26} 290 Q{x-16} 296 {x-16} 304Z" fill="#e46a5a"/>'
               f'<circle cx="{x-65}" cy="288" r="7" fill="#ffd97a"/><circle cx="{x-65}" cy="288" r="7" fill="none" stroke="#fffdf7" stroke-width="2.5"/>'
               f'<rect x="{x-46}" y="262" width="10" height="20" rx="3" fill="#e9c9a0"/>'
               f'<rect x="{x-96}" y="310" width="16" height="15" rx="5" fill="#ffd97a"/><rect x="{x-98}" y="325" width="20" height="5" rx="2.5" fill="#6fae80"/>'
               f'<circle cx="{x-93}" cy="324" r="2.2" fill="#f6a5a0"/><circle cx="{x-84}" cy="324" r="2.2" fill="#fff"/>'
               f'<path d="M{x-70} 346 v-20 a8 8 0 0 1 16 0 v20Z" fill="#3d7fa6"/><circle cx="{x-58}" cy="337" r="1.4" fill="#ffd97a"/>')
        tower=(f'<path d="M{x-18} 348 L{x-11} 236 Q{x+5} 228 {x+21} 236 L{x+28} 348Z" fill="#fffdf7"/>'
               f'<path d="M{x-17} 330 L{x-15.8} 312 L{x+25.8} 312 L{x+27} 330Z" fill="#e46a5a"/><path d="M{x-14.5} 290 L{x-13.4} 272 L{x+23.4} 272 L{x+24.5} 290Z" fill="#e46a5a"/>'
               f'<circle cx="{x+5}" cy="252" r="5" fill="#3d7fa6"/>'
               f'<rect x="{x-20}" y="226" width="50" height="10" rx="5" fill="#e46a5a"/>'
               f'<rect x="{x-9}" y="204" width="28" height="24" rx="6" fill="#fffdf7"/><rect x="{x-5}" y="208" width="20" height="16" rx="5" fill="#ffd97a"/>'
               f'<path d="M{x-14} 207 Q{x+5} 178 {x+24} 207Z" fill="#e46a5a"/><circle cx="{x+5}" cy="181" r="4" fill="#e46a5a"/>')
        return f'<g {SH}>{isl}{fence}{house}{tower}</g>'
    if v==3:   # simple: few shapes, soft colours, rounded
        isl=f'<path d="M{x-190} 354 Q{x-40} 290 {x+120} 354Z" fill="#8cc29a"/>'
        house=(f'<rect x="{x-96}" y="304" width="64" height="42" rx="6" fill="#fffdf7"/><path d="M{x-104} 308 L{x-64} 278 L{x-24} 308Z" fill="#e4836b" stroke="#e4836b" stroke-width="8" stroke-linejoin="round"/>'
               f'<rect x="{x-84}" y="316" width="14" height="14" rx="7" fill="#ffd97a"/><rect x="{x-58}" y="322" width="14" height="24" rx="7" fill="{NAVY}"/>')
        tower=(f'<path d="M{x-13} 348 L{x-8} 236 L{x+16} 236 L{x+21} 348Z" fill="#fffdf7" stroke="#fffdf7" stroke-width="6" stroke-linejoin="round"/>'
               f'<rect x="{x-12}" y="222" width="32" height="10" rx="5" fill="{NAVY}"/><rect x="{x-5}" y="204" width="18" height="20" rx="9" fill="#ffd97a"/>'
               f'<path d="M{x-8} 207 Q{x+4} 186 {x+16} 207Z" fill="{NAVY}"/>')
        return f'<g {SH}>{isl}{house}{tower}</g>'


def sb_buoy(x=1010, y=380, v=2):
    if v==1:   # paper-cut
        b=(f'<ellipse cx="0" cy="2" rx="34" ry="6" fill="#2d7a9c" opacity=".55"/>'
           f'<path d="M-30 0 Q-30 -22 0 -24 Q30 -22 30 0 Q0 6 -30 0Z" fill="#ffc425"/>'
           f'<path d="M-30 0 Q-30 -22 0 -24 Q-14 -18 -16 0 Q-24 2 -30 0Z" fill="#ffd866"/>'
           f'<ellipse cx="0" cy="-20" rx="16" ry="4.5" fill="{NAVY}"/><rect x="-1.5" y="-38" width="3" height="18" rx="1.5" fill="{NAVY}"/><circle cx="0" cy="-39" r="3.4" fill="#e46a3f"/>')
    elif v==2: # storybook: round, glossy, with a band
        b=(f'<ellipse cx="0" cy="3" rx="36" ry="7" fill="#2d7a9c" opacity=".55"/>'
           f'<path d="M-30 0 A30 30 0 0 1 30 0 Q0 7 -30 0Z" fill="#ffc425"/>'
           f'<path d="M-29.5 -6 Q0 0 29.5 -6 L28.4 -11 Q0 -5 -28.4 -11Z" fill="#e46a3f"/>'
           f'<ellipse cx="-12" cy="-20" rx="6" ry="3.5" fill="#fff4c4" transform="rotate(-35 -12 -20)"/>'
           f'<rect x="-8" y="-33" width="16" height="5" rx="2.5" fill="{NAVY}"/><rect x="-1.6" y="-48" width="3.2" height="16" rx="1.6" fill="{NAVY}"/><circle cx="0" cy="-50" r="4.5" fill="#ffd97a"/>')
    else:      # simple
        b=(f'<ellipse cx="0" cy="2" rx="30" ry="5" fill="#2d7a9c" opacity=".5"/>'
           f'<path d="M-26 0 Q-26 -24 0 -24 Q26 -24 26 0Z" fill="#ffc425"/>'
           f'<rect x="-1.5" y="-38" width="3" height="16" rx="1.5" fill="#e46a3f"/><circle cx="0" cy="-39" r="3.5" fill="#e46a3f"/>')
    return f'<g transform="translate({x} {y})" {SH}>{b}</g>'


def basey(x):
    pts=[(1000,532),(1060,520),(1260,496),(1450,488),(1600,492)]
    for (x0,y0),(x1,y1) in zip(pts[:-1],pts[1:]):
        if x0<=x<=x1: return y0+(y1-y0)*(x-x0)/(x1-x0)+6
    return 532


def cloud(x,y,s=1):
    d='M6 30 a6 6 0 0 1 -2 -11 a11 11 0 0 1 14 -9 a15 15 0 0 1 28 -2 a11 11 0 0 1 14 12 a6 6 0 0 1 2 10 Z'
    return f'<path transform="translate({x} {y}) scale({s})" d="{d}" fill="#fff"/>'

def sun(x=1050,y=140):
    rays=''.join(f'<rect x="-6" y="-118" width="12" height="30" rx="6" fill="#ffd37a" transform="rotate({i*22.5})"/>' for i in range(16))
    return (f'<circle cx="{x}" cy="{y}" r="190" fill="url(#cv-glow)"/><g transform="translate({x} {y})" opacity=".85">{rays}</g>'
            f'<circle cx="{x}" cy="{y}" r="62" fill="#ffd37a"/>')

def movewave(y,amp,wl,fill,cls,op=1):
    d=wave(y,amp,wl,0)
    return (f'<g class="{cls}"><path d="{d}" fill="{NAVY}" opacity=".13" transform="translate(0 -4)"/><path d="{d}" fill="{fill}" opacity="{op}"/></g>')

def gull(scale=1):
    w=lambda s:(f'<path d="M0 0 C{s*6} -7 {s*14} -8 {s*22} -3" stroke="{NAVY}" stroke-width="{2.8/scale:.2f}" fill="none" stroke-linecap="round">'
                f'<animate attributeName="d" dur="1.8s" repeatCount="indefinite" calcMode="spline" keyTimes="0;0.5;1" keySplines=".45 0 .55 1;.45 0 .55 1" '
                f'values="M0 0 C{s*6} -7 {s*14} -8 {s*22} -3;M0 0 C{s*6} 1 {s*14} 3 {s*21} 6;M0 0 C{s*6} -7 {s*14} -8 {s*22} -3"/></path>')
    return f'<g transform="scale({scale})">{w(1)}{w(-1)}</g>'
def birds():
    out=''
    for y,dur,delay,sc in ((110,40,0,1),(160,48,-18,.75),(84,54,-31,.6)):
        path=f"M-120 {y} C 300 {y-40}, 600 {y+30}, 900 {y-10} S 1500 {y+20}, 1760 {y-15}"
        out+=f'<g>{gull(sc)}<animateMotion dur="{dur}s" begin="{delay}s" repeatCount="indefinite" path="{path}"/></g>'
    return out

def pier():
    """Old Orchard Beach Pier, side view, from the beach on the left out over the first waves."""
    top=456
    pil=''.join(f'<rect x="{18+i*36}" y="{top+8}" width="9" height="{34-i*.8:.0f}" rx="4.5" fill="#a9774f"/>' for i in range(16))
    brace=''.join(f'<path d="M{22+i*36} {top+14} L{58+i*36} {top+40}" stroke="#c8946a" stroke-width="3" stroke-linecap="round"/>' for i in range(15))
    deck=f'<rect x="-30" y="{top}" width="610" height="12" rx="6" fill="#c8946a"/>'
    posts=''.join(f'<rect x="{-12+i*26}" y="{top-14}" width="3.5" height="14" rx="1.7" fill="{WHITE}"/><circle cx="{-10.2+i*26}" cy="{top-15}" r="3" fill="{WHITE}"/>' for i in range(23))
    rail=f'<rect x="-30" y="{top-10}" width="610" height="3.5" rx="1.7" fill="{WHITE}"/>'
    # arcade at the beach end: white cottage with a red roof and round windows
    arc=(f'<rect x="10" y="{top-50}" width="140" height="50" rx="8" fill="{WHITE}"/>'
         f'<path d="M0 {top-44} Q0 {top-52} 10 {top-58} L68 {top-84} Q80 {top-90} 92 {top-84} L150 {top-58} Q160 {top-52} 160 {top-44}Z" fill="{RED}"/>'
         + ''.join(f'<circle cx="{34+k*30}" cy="{top-26}" r="8" fill="#ffd97a"/>' for k in range(4))
         + f'<circle cx="80" cy="{top-64}" r="7" fill="#ffd97a"/>')
    end=(f'<rect x="490" y="{top-36}" width="74" height="36" rx="7" fill="{RED}"/>'
         f'<path d="M482 {top-32} Q482 {top-38} 490 {top-42} L520 {top-58} Q527 {top-62} 534 {top-58} L564 {top-42} Q572 {top-38} 572 {top-32}Z" fill="{WHITE}"/>'
         f'<circle cx="510" cy="{top-18}" r="6" fill="#ffd97a"/><circle cx="544" cy="{top-18}" r="6" fill="#ffd97a"/>')
    return f'<g {SH}>{pil}{brace}{deck}{posts}{rail}{arc}{end}</g>'

def buoy():
    return f'<g class="cv-bob">{sb_buoy(1010, 384)}</g>'

def grass():
    random.seed(11)
    out=''
    for c in range(15):
        cx=1075+c*36+random.uniform(-6,6); base=basey(cx)
        cl=''
        for i,col in enumerate(('#5f9c70','#79b388','#9ccb96')):
            for k in range(5):
                a=-60+k*30+random.uniform(-8,8); h=random.uniform(44,70)*(1-i*0.18)
                cl+=f'<path d="M{cx-4:.1f},{base:.1f} Q{cx-6:.1f},{base-h*0.6:.1f} {cx:.1f},{base-h:.1f} Q{cx+6:.1f},{base-h*0.6:.1f} {cx+4:.1f},{base:.1f}Z" fill="{col}" transform="rotate({a*0.45:.0f} {cx:.1f} {base:.1f})"/>'
        out+=cl
    flowers=''.join(f'<circle cx="{x}" cy="{basey(x)+8:.0f}" r="3.2" fill="{c}"/>' for x,c in ((1110,'#f6a5a0'),(1190,'#fff'),(1262,'#ffd97a'),(1350,'#f6a5a0'),(1440,'#fff'),(1530,'#ffd97a')))
    sand=f'<path d="{land(560,[(200,548),(480,556),(800,546),(1060,520),(1260,496),(1450,488),(1600,492)])}" fill="#ecd6a4" {SH}/>'
    front=f'<path d="{land(588,[(300,582),(700,588),(1000,578),(1400,570),(1600,574)])}" fill="#d9bf86" {SH}/>'
    shells=''.join(f'<path d="M{x} {y} a5 5 0 0 1 10 0z" fill="{c}"/>' for x,y,c in ((240,575,'#f6c3a8'),(620,580,'#fff'),(880,574,'#f6a5a0')))
    return sand+f'<g {SH}>{out}</g>'+flowers+front+shells

CSS='''<style>
.cv-a{animation:cv-sw 10s ease-in-out infinite alternate}.cv-b{animation:cv-sw 8s ease-in-out infinite alternate-reverse}.cv-c{animation:cv-sw 12s ease-in-out infinite alternate}.cv-d{animation:cv-sw 7s ease-in-out infinite alternate-reverse}
@keyframes cv-sw{from{transform:translateX(-50px)}to{transform:translateX(50px)}}
.cv-bob{animation:cv-bob 3.6s ease-in-out infinite}@keyframes cv-bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
.cv-beamp{animation:cv-beam 5s ease-in-out infinite}@keyframes cv-beam{0%,100%{opacity:.15}50%{opacity:.8}}
.cv-a,.cv-b,.cv-c,.cv-d,.cv-bob{will-change:transform}
@media (prefers-reduced-motion:reduce){svg *{animation:none!important}}
</style>'''

def svg(animated=True):
    """The cover SVG. animated=False gives a still version (no gulls, no CSS motion)."""
    x=1260
    beam=f'<path class="cv-beamp" d="M{x+5} 216 L{x-250} 190 L{x-250} 244 Z" fill="url(#cv-beam)"/>'
    body=(f'<rect width="{W}" height="{H}" fill="url(#cv-sky)"/>'+sun()
          +f'<g {SH}>{cloud(560,70,1.3)}{cloud(1380,196,1)}{cloud(240,150,.8)}</g>'
          +(birds() if animated else '')
          +f'<path d="{land(HZ,[(120,318),(260,326),(420,312),(600,322),(760,316),(900,330),(1600,334)])}" fill="#c6d8d9" {SH}/>'
          +light(x)+beam
          +movewave(372,7,240,'#2d7a9c','cv-a')
          +movewave(410,9,300,'#4a9dbd','cv-b')+buoy()
          +movewave(455,10,360,'#7cc3d6','cv-c')+pier()+movewave(505,8,280,'#e9f7fa','cv-d',.92)
          +grass()+f'<rect width="{W}" height="{H}" fill="url(#cv-paper)"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid slice" role="img" '
            f'aria-label="Cut-paper picture of Saco Bay: the sun over the sea, Wood Island Light and its cottage, the Old Orchard Beach Pier, a wave buoy bobbing, gulls, and dune grass.">{DEFS}{CSS if animated else ""}{body}</svg>')


def band_svg(sky=None, waves=None, sun="#ffd37a"):
    """A slim, simplified scene for the home-page band: sky, a cloud or two, a small sun, gliding gulls,
    a little buoy, and waves along the bottom. 1600 x 300, cropped to fit (xMidYMid slice)."""
    Wb, Hb = 1600, 300
    waves = waves or ('#2d7a9c', '#4a9dbd', '#7cc3d6')
    def bwave(y, amp, wl, fill, cls, op=1):
        d = f'M-200,{Hb+10}L-200,{y}' + ''.join(f'L{x},{y+amp*math.sin(x/wl*2*math.pi):.1f}' for x in range(-200, Wb+401, 20)) + f'L{Wb+400},{Hb+10}Z'
        return f'<g class="{cls}"><path d="{d}" fill="{NAVY}" opacity=".13" transform="translate(0 -4)"/><path d="{d}" fill="{fill}" opacity="{op}"/></g>'
    rays = ''.join(f'<rect x="-3.5" y="-62" width="7" height="16" rx="3.5" fill="#ffd37a" transform="rotate({i*22.5})"/>' for i in range(16))
    gulls = ''
    for y, dur, delay, sc in ((70, 46, 0, 1), (104, 54, -20, .75), (56, 60, -36, .6)):
        path = f"M-120 {y} C 300 {y-30}, 600 {y+24}, 900 {y-8} S 1500 {y+16}, 1760 {y-12}"
        gulls += f'<g>{gull(sc)}<animateMotion dur="{dur}s" begin="{delay}s" repeatCount="indefinite" path="{path}"/></g>'
    css = ('<style>.bb-a{animation:bb-sw 10s ease-in-out infinite alternate}.bb-b{animation:bb-sw 8s ease-in-out infinite alternate-reverse}'
           '.bb-c{animation:bb-sw 12s ease-in-out infinite alternate}@keyframes bb-sw{from{transform:translateX(-50px)}to{transform:translateX(50px)}}'
           '.bb-bob{animation:bb-bob 3.6s ease-in-out infinite}@keyframes bb-bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}'
           '.bb-a,.bb-b,.bb-c,.bb-bob{will-change:transform}@media (prefers-reduced-motion:reduce){svg *{animation:none!important}}</style>')
    skyfill = 'url(#cv-sky)'
    skydef = ''
    if sky:
        skydef = ('<defs><linearGradient id="bb-sky" x1="0" y1="0" x2="0" y2="1">' + ''.join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in sky) + '</linearGradient></defs>')
        skyfill = 'url(#bb-sky)'
    body = (skydef + f'<rect width="{Wb}" height="{Hb}" fill="{skyfill}"/>'
            f'<circle cx="1000" cy="80" r="110" fill="url(#cv-glow)"/><g transform="translate(1000 80)" opacity=".85">{rays}</g><circle cx="1000" cy="80" r="34" fill="#ffd37a"/>'
            f'<g {SH}>{cloud(1120, 36, .8)}{cloud(1440, 110, .7)}{cloud(640, 22, .55)}</g>'
            + gulls
            + bwave(214, 6, 260, waves[0], 'bb-a')
            + f'<g class="bb-bob">{sb_buoy(868, 238)}</g>'
            + bwave(240, 7, 320, waves[1], 'bb-b')
            + bwave(268, 6, 240, waves[2], 'bb-c')
            + f'<rect width="{Wb}" height="{Hb}" fill="url(#cv-paper)"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {Wb} {Hb}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">'
            f'{DEFS}{css}{body}</svg>')
