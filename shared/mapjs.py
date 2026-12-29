"""
mapjs.py — the "Where is the buoy?" map, shared by the wave-buoy and BlueSonde dashboards.
Leaflet map with drawn buoy icons (Spotter = yellow wave buoy, BlueSonde = orange water-quality buoy),
labels that stay readable on the street map, satellite view and the NOAA nautical chart.
Same file in every UNE buoy repo — edit it in one place and copy it to the others.
"""
import json
import os

HEAD = ('<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">'
        '<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>')

CSS = r"""
#map{height:100%;min-height:380px;background:var(--chip);z-index:0}
.buoy-ic{background:none;border:0}
.buoy-ic svg{display:block;filter:drop-shadow(0 1px 1.5px rgba(0,0,0,.45))}
.buoy-ic.me .ring{position:absolute;left:50%;top:62%;width:46px;height:46px;margin:-23px 0 0 -23px;border-radius:50%;
  border:2px solid #eb6834;animation:ping 2.4s ease-out infinite;pointer-events:none}
@keyframes bob{0%,100%{transform:translateY(0) rotate(-3deg)}50%{transform:translateY(-2px) rotate(3deg)}}
@keyframes ping{0%{transform:scale(.4);opacity:.9}100%{transform:scale(1.5);opacity:0}}
@media (prefers-reduced-motion:reduce){.buoy-ic.me svg,.buoy-ic.me .ring{animation:none}}
.leaflet-tooltip.blabel{background:rgba(255,255,255,.94);color:#16181a;border:1px solid rgba(0,0,0,.18);border-radius:7px;
  padding:1px 7px;font:600 12px/1.5 Figtree,system-ui,sans-serif;box-shadow:0 1px 3px rgba(0,0,0,.25)}
.leaflet-tooltip.blabel.me{background:#231F20;color:#fff;border-color:#231F20;font-size:13px}
.leaflet-tooltip.blabel:before{display:none}
.leaflet-popup-content{font:14px/1.45 Figtree,system-ui,sans-serif;margin:10px 14px}
.leaflet-popup-content b{font-size:15px}
.maplegend{display:flex;gap:14px;flex-wrap:wrap;align-items:center;font-size:13px;color:var(--ink2);padding:6px 12px 0}
.maplegend span{display:inline-flex;align-items:center;gap:5px}
"""

JS = r"""
const MAPDATA = %%MAPDATA%%;
const BUOY_SVG = {
  wave: s => `<svg width="${s}" height="${s*1.15}" viewBox="0 0 40 46" aria-hidden="true">
    <ellipse cx="20" cy="40" rx="17" ry="4.5" fill="#1c5cab" opacity=".28"/>
    <line x1="20" y1="13" x2="20" y2="2" stroke="#222" stroke-width="1.6"/><circle cx="20" cy="2.5" r="1.6" fill="#222"/>
    <path d="M4 25a16 16 0 0 0 32 0z" fill="#ffc915" stroke="#7a5d00" stroke-width="1.2"/>
    <path d="M4 25a16 13 0 0 1 32 0z" fill="#ffc915" stroke="#7a5d00" stroke-width="1.2"/>
    <path d="M8.5 21.5a12 9 0 0 1 23 0l-2 3h-19z" fill="#1f2a3a"/>
    <path d="M12 20.5h16M14 17.5h12" stroke="#5b8fd1" stroke-width=".9"/>
    <path d="M4 25h32" stroke="#7a5d00" stroke-width="1.2"/></svg>`,
  wq: s => `<svg width="${s}" height="${s*1.15}" viewBox="0 0 40 46" aria-hidden="true">
    <ellipse cx="20" cy="40" rx="15" ry="4" fill="#1c5cab" opacity=".28"/>
    <rect x="18.2" y="30" width="3.6" height="13" rx="1" fill="#8a96a3" stroke="#4d5966" stroke-width=".8"/>
    <line x1="27" y1="10" x2="27" y2="1.5" stroke="#222" stroke-width="1.5"/><circle cx="27" cy="2" r="1.5" fill="#222"/>
    <rect x="6" y="18" width="28" height="13" rx="6.5" fill="#ff7a1a" stroke="#9c3d00" stroke-width="1.2"/>
    <rect x="6" y="23.5" width="28" height="2.4" fill="#fff" opacity=".85"/>
    <path d="M10 18l3-7h14l3 7z" fill="#1f2a3a" stroke="#0c1118" stroke-width=".8"/>
    <path d="M14.5 14.5h11" stroke="#5b8fd1" stroke-width=".9"/></svg>`,
  wx: s => `<svg width="${s}" height="${s*1.15}" viewBox="0 0 40 46" aria-hidden="true">
    <ellipse cx="20" cy="43" rx="10" ry="2.5" fill="#000" opacity=".2"/>
    <path d="M20 12v31M20 43l-8 1M20 43l8 1" stroke="#4d5966" stroke-width="2" stroke-linecap="round"/>
    <path d="M10 8h20" stroke="#4d5966" stroke-width="1.6"/><circle cx="10" cy="8" r="3" fill="#2a78d6"/><circle cx="30" cy="8" r="3" fill="#2a78d6"/>
    <circle cx="20" cy="5" r="3" fill="#2a78d6"/><path d="M20 8v4" stroke="#4d5966" stroke-width="1.6"/>
    <rect x="22" y="20" width="12" height="8" rx="1.5" fill="#1f2a3a" stroke="#0c1118"/><path d="M24 24h8" stroke="#5b8fd1"/>
    <path d="M12 20h6v7h-6z" fill="#fff" stroke="#4d5966"/><path d="M12 22.3h6M12 24.6h6" stroke="#4d5966" stroke-width=".8"/></svg>`,
  env: s => `<svg width="${s}" height="${s*1.15}" viewBox="0 0 40 46" aria-hidden="true">
    <path d="M3 36c4-3 8-3 12 0s8 3 12 0 8-3 10 0v8H3z" fill="#2a78d6" opacity=".45"/>
    <path d="M6 33l2-9M11 33l-1-11M30 33l1-10M35 33l-2-8" stroke="#2e8b57" stroke-width="2" stroke-linecap="round"/>
    <path d="M20 8v36" stroke="#4d5966" stroke-width="2.4" stroke-linecap="round"/>
    <rect x="13" y="10" width="14" height="10" rx="2" fill="#1baf7a" stroke="#0b5e40" stroke-width="1.2"/>
    <path d="M16 15h8" stroke="#fff" stroke-width="1.3"/><path d="M20 4v4" stroke="#222" stroke-width="1.4"/><circle cx="20" cy="3.5" r="1.4" fill="#222"/></svg>`};
BUOY_SVG.radar = s => `<svg width="${s}" height="${s*1.15}" viewBox="0 0 40 46" aria-hidden="true">
    <ellipse cx="20" cy="43" rx="10" ry="2.5" fill="#000" opacity=".2"/><path d="M20 22v21M20 43l-7 1M20 43l7 1" stroke="#4d5966" stroke-width="2.2" stroke-linecap="round"/>
    <rect x="4" y="13" width="32" height="7" rx="3.5" fill="#c81944" stroke="#7a0e29" stroke-width="1.2"/><rect x="16" y="19" width="8" height="5" fill="#4d5966"/>
    <path d="M9 8a16 16 0 0 1 22 0M12.5 11a11 11 0 0 1 15 0" fill="none" stroke="#c81944" stroke-width="1.6" stroke-linecap="round" opacity=".8"/></svg>`;
const KIND_TXT = {radar:'Wave radar (SeaSignals X-band)', wave:'Wave buoy (Sofar Spotter)', wq:'Water-quality buoy (BlueSonde)', wx:'Weather station', env:'Marsh / pond station', seis:'Seismometer (Raspberry Shake)', gauge:'Wave gauges on the sea floor (spring 2026)'};
let LMAP=null, LBASE=null, LBASE_KEY='';
function buoyIcon(kind, me, off){
  const k = kind==='env' ? 'marsh' : (kind||'wq'); const [dx, dy] = off || [0, 0];
  if (me) return L.divIcon({className:'buoy-ic me', html:RINGS[k]||RINGS.wq, iconSize:[46,46], iconAnchor:[23-dx,23-dy], tooltipAnchor:[0,-24], popupAnchor:[0,-22]});
  return L.divIcon({className:'buoy-ic dot', html:`<span style="display:block;width:16px;height:16px;border-radius:50%;background:${DOTC[k]||DOTC.wq};border:2px solid #fff;box-shadow:0 1px 3px rgba(0,0,0,.35)"></span>`,
    iconSize:[16,16], iconAnchor:[8-dx,8-dy], tooltipAnchor:[8,0], popupAnchor:[0,-8]});
}
// a weather station that shares its spot with the wave radar (Ram Island) is drawn a little off to the side, so both show
function nudge(o, all, me){
  // instruments that share Ram Island with the wave radar sit a little off to either side of it, so all three show
  if (o.kind !== 'wx' && o.kind !== 'seis') return [0, 0];
  const near = all.some(p => p !== o && p.kind === 'radar' && Math.abs(p.lat - o.lat) < 0.002 && Math.abs(p.lon - o.lon) < 0.002);
  if (!near) return [0, 0];
  return o.kind === 'wx' ? (me ? [22, 13] : [11, 8]) : (me ? [-22, 13] : [-11, 8]);
}
function mapIsDark(){ return getComputedStyle(document.body).backgroundColor.match(/\d+/g).slice(0,3).reduce((a,c)=>a+ +c,0) < 300; }
function esc(t){ return String(t).replace(/[&<>"]/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
function declutter(){       // hide labels that would overlap a label already shown (this buoy's label wins)
  const tips = [...document.querySelectorAll('#map .leaflet-tooltip.blabel')];
  tips.sort((a,b)=> (b.classList.contains('me')?1:0) - (a.classList.contains('me')?1:0));
  const shown = [];
  for (const t of tips){ t.style.visibility='visible'; const r=t.getBoundingClientRect();
    const hit = shown.some(s=> r.left < s.right+2 && r.right > s.left-2 && r.top < s.bottom+1 && r.bottom > s.top-1);
    if (hit) t.style.visibility='hidden'; else shown.push(r); }
}
function renderMap(){
  const el = document.getElementById('map'); if (!el || typeof L === 'undefined') return;
  if (!LMAP){
    LMAP = L.map(el, {scrollWheelZoom:false, zoomControl:true, attributionControl:true}).setView([MAPDATA.center[0], MAPDATA.center[1]], MAPDATA.zoom);
    el.addEventListener('click', ()=>LMAP.scrollWheelZoom.enable(), {once:true});
    if (MAPDATA.track && MAPDATA.track.length > 1)
      L.polyline(MAPDATA.track, {color:'#163E70', weight:2.5, opacity:.85}).addTo(LMAP).bindTooltip('Last 7 days of drift around the anchor');
    if (MAPDATA.anchor)
      L.marker(MAPDATA.anchor, {icon:L.divIcon({className:'buoy-ic', html:'<div style="width:10px;height:10px;border-radius:50%;background:#231F20;border:2px solid #fff"></div>', iconSize:[16,16], iconAnchor:[8,8]})})
        .addTo(LMAP).bindTooltip('Mooring (anchor)');
    const ALL = (MAPDATA.others||[]).concat([MAPDATA.me]);
    for (const o of (MAPDATA.others||[])){
      L.marker([o.lat, o.lon], {icon:buoyIcon(o.kind, false, nudge(o, ALL, false)), title:o.label, opacity:o.offline?0.45:1}).addTo(LMAP)
        .bindTooltip(esc(o.label) + (o.offline ? ' · offline' : ''), {direction:'right', offset:[4,-12], className:'blabel'})
        .bindPopup(`<b>${esc(o.label)}</b>${o.offline?' <i>(offline)</i>':''}<br>${KIND_TXT[o.kind]||''}<br><a href="${esc(o.url)}">Open its dashboard →</a>`);
    }
    const me = MAPDATA.me, PC = MAPDATA.pieces||[];
    if (PC.length){   // a station spread over several spots: a numbered marker for each, with its photo
      const col = (DOTC[me.kind==='env'?'marsh':me.kind]||'#2E9B80');
      PC.forEach((p, i)=>{
        const n = (p.label.match(/^(\d+)\./)||[])[1] || (i+1), nm = p.label.replace(/^\d+\.\s*/, '');
        // two spots a few steps apart (the two sides of the tide gate) sit side by side so both numbers show
        const close = PC.slice(0, i).filter(q => LMAP.distance([q.lat, q.lon], [p.lat, p.lon]) < 40).length;
        L.marker([p.lat, p.lon], {zIndexOffset:1000+i, title:nm, icon:L.divIcon({className:'buoy-ic',
            html:`<div style="width:26px;height:26px;border-radius:50%;background:${col};color:#fff;border:2.5px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4);font:800 13px/21px Figtree,sans-serif;text-align:center">${n}</div>`,
            iconSize:[26,26], iconAnchor:[13 - 24*close, 13 + 6*close]})}).addTo(LMAP)
          .bindTooltip(esc(nm), {direction:'right', offset:[12,0], className:'blabel'})
          .bindPopup((p.photo?`<img src="${esc(p.photo)}" alt="" style="display:block;width:220px;height:165px;object-fit:cover;border-radius:8px;margin-bottom:6px">`:'') + `<b>${n}. ${esc(nm)}</b>`, {maxWidth:240});
      });
    } else {
      L.marker([me.lat, me.lon], {icon:buoyIcon(me.kind, true, nudge(me, ALL, true)), zIndexOffset:1000, title:me.label}).addTo(LMAP)
        .bindTooltip(esc(me.label) + ' · you are here', {direction:'top', className:'blabel me'})
        .bindPopup(`<b>${esc(me.label)}</b><br>${esc(me.sub||'')}`);
    }
    LMAP.on('zoomend moveend', declutter);
    LMAP._fit = ()=>{
      if (PC.length) LMAP.fitBounds(PC.map(p=>[p.lat, p.lon]), {padding:[50, 50], maxZoom:16});
      else if (MAPDATA.zoomIn) LMAP.setView([me.lat, me.lon], MAPDATA.zoomIn);
      else {
        const pts = [[me.lat, me.lon]].concat((MAPDATA.others||[]).map(o=>[o.lat, o.lon])).concat(MAPDATA.track||[]);
        if (pts.length > 1) LMAP.fitBounds(pts, {padding:[40, 60], maxZoom:15});
      }
    };
    LMAP._fit();
  }
  const key = mapMode + '|' + (mapMode==='chart' ? unitKey() : mapMode==='satellite' ? '' : (mapIsDark()?'dark':'light'));
  if (key !== LBASE_KEY){
    if (LBASE) LMAP.removeLayer(LBASE);
    LBASE = UNEBASE(mapMode, mapIsDark(), unitKey()==='metric');
    LBASE.addTo(LMAP); LBASE_KEY = key;
  }
  setTimeout(()=>{ LMAP.invalidateSize();
    // the map may have been drawn while hidden (zero size): fit it again the first time it has a real size
    if (!LMAP._fitted && el.clientWidth > 50 && el.clientHeight > 50){ LMAP._fit(); LMAP._fitted = true; }
    declutter(); }, 80);
}
"""

# the map backgrounds (ocean map that turns into a street map when zoomed in, satellite, NOAA chart) come from
# web/basemaps.js, shared with the main page and the trip check
import theme as _theme  # noqa: E402
_RINGS = {k: _theme.ring(k, 46) for k in ('wave', 'wq', 'wx', 'marsh', 'radar', 'seis', 'gauge')}
JS = ('const RINGS = ' + json.dumps(_RINGS) + ';\nconst DOTC = ' + json.dumps({k: _theme.ACC[k] for k in ('wave', 'wq', 'wx', 'marsh', 'radar', 'seis', 'gauge')}) + ';\n' + JS)
JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'web', 'basemaps.js'), encoding='utf-8').read() + JS


LEGEND = ('<div class="maplegend">'
          '<span><i style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#FFC425"></i>Wave buoy</span>'
          '<span><i style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#F26649"></i>Water-quality buoy</span>'
          '<span><i style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#0096D6"></i>Weather station</span>'
          '<span><i style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#2E9B80"></i>Marsh / pond station</span>'
          '<span><i style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#675894"></i>Wave radar</span>'
          '<span><i style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#163E70"></i>Seismometer</span>'
          '<span><i style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#B8417A"></i>Wave gauges (spring 2026)</span>'
          '<span>The ring is this station. Hover over a dot for its name; click to visit its page.</span></div>')


def kind_of(site):
    return site.get('kind') or ('wave' if 'SPOT' in site.get('url', '') else 'wq')


KIND_EMOJI = {'wave': '🌊', 'radar': '📡', 'wq': '💧', 'wx': '🌦️', 'env': '🌿', 'seis': '〰️', 'gauge': '📏'}


def nav_buttons(sisters, extra=''):
    """Top navigation in two rows: the two big story pages, then home + every other station grouped by kind.
    Also makes the units and theme switches below a little smaller (same on every station page)."""
    import html
    order = {'wave': 0, 'radar': 1, 'wq': 2, 'wx': 3, 'env': 4, 'seis': 5, 'gauge': 6}
    row = 'display:flex;flex-wrap:wrap;gap:8px;flex-basis:100%;align-items:center'
    top = ('<a class="btn" style="font-size:15px;font-weight:700;padding:8px 18px;border-width:1.5px" href="https://ekelting.github.io/UNE-Marine-Monitoring-Network/saco-bay/">🌊 Once Upon a Tide</a>'
           '<a class="btn" style="font-size:15px;font-weight:700;padding:8px 18px;border-width:1.5px" href="https://ekelting.github.io/UNE-Marine-Monitoring-Network/analysis/">📊 Connecting the Data</a>')
    st = '<a class="btn" href="https://ekelting.github.io/UNE-Marine-Monitoring-Network/">🗺️ All UNE stations</a>'
    for x in sorted(sisters, key=lambda x: order.get(kind_of(x), 9)):
        off = ' <span style="opacity:.8">(offline)</span>' if x.get('offline') else ''
        st += f'<a class="btn" href="{html.escape(x["url"])}">{KIND_EMOJI.get(kind_of(x), "📍")} {html.escape(x["label"])}{off}</a>'
    small = ('<style>.segctl{padding:2px}.segctl button{font-size:12px;padding:3px 11px}.segctl .knob{top:2px;bottom:2px}'
             '.seglbl{font-size:10.5px}.seggrp{gap:6px}</style>')
    return f'{small}<div style="{row}">{top}</div><div style="{row};margin-top:4px">{st}{extra}</div>'


def mapdata(me, others, center=None, zoom=12, track=None, anchor=None, pieces=None, zoom_in=None):
    """pieces: the separate sensors of one station [{label, lat, lon, photo}], drawn as numbered markers; the map then zooms to them."""
    return json.dumps(dict(me=me, others=[dict(o, kind=kind_of(o)) for o in others if o.get('lat') and o.get('lon')],
                           center=center or [me['lat'], me['lon']], zoom=zoom, track=track or [], anchor=anchor, pieces=pieces or [], zoomIn=zoom_in),
                      ensure_ascii=False)
