"""explained.py: builds "Once Upon a Tide", the Saco Bay storybook (site/saco-bay/index.html), the public-friendly
companion to Connecting the Data.

Run by build.py with the same analysis results R (already JSON-clean) and the shared chart code in page.js:
    runpy.run_path('explained.py', init_globals={'R': R, 'JS': page_js, 'PLOTLY': plotly_src, 'HERE': this_dir})['page']
A cover with a contents page, then nine chapters told as one story through the year, each an open-book spread:
the moving picture on the left page, the story on the right, and a "See the data" link to the full analysis.
The pictures are in explained_illus.py, the cover in story_cover.py, and the styles in explained.css and story.css.
"""
import json, math, os, sys
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
import theme  # noqa: E402
import story_cover  # noqa: E402

def L(m): return f'<span data-len="{m:.3f}"></span>'
def dT(c): return f'<span data-dtemp="{c:.2f}"></span>'
def T(c): return f'<span data-temp="{c:.2f}"></span>'

m, a, s, h, f, d, sh = R['msl'], R['amax'], R['sst'], R['head'], R['flow'], R['drift'], R['shields']
ch, mr, so, cu, od, an, sg, ai, st = R['chl'], R['marsh'], R['soil'], R['currents'], R['ode'], R['anova'], R['surge'], R['air'], R['strat']
W, J = ch['Wood Island'], ch['Jordan Point']

# ---------------------------------------------------------------- illustrations
STORM_LEVELS = [('Ordinary high tide', a['mhhw']), (f'This year\'s highest ({h["hw_t"].split(",")[0]})', h['hw']),
                ('1-in-10-year storm', a['rl']['10']), ('1-in-100-year storm', a['rl']['100']), (f'Record ({a["top"][0][0]})', a['top'][0][1])]
# Estuary scene: 48 real hours of salinity at Jordan Point drive where the ocean/river boundary sits. The storybook shows
# the clearest example of the tide pushing the sea in and out: the complete 48 h window in the recent record whose
# weakest single tide still swung the most, rather than simply the latest two days.
from datetime import datetime, timedelta
_rt, _rv = od['rawt'], od['raw']
def _win():
    best, bi = -1, None
    for i in range(len(_rv) - 49):
        w = _rv[i:i + 49]
        if any(x is None for x in w):
            continue
        ts = [datetime.fromisoformat(x) for x in _rt[i:i + 49]]
        if any((ts[k + 1] - ts[k]) != timedelta(hours=1) for k in range(48)):
            continue
        sc = min(max(w[j:j + 13]) - min(w[j:j + 13]) for j in range(0, 37, 6))
        if sc > best:
            best, bi = sc, i
    return bi if bi is not None else max(0, len(_rv) - 49)
EST_I = _win()
EST_LO, EST_HI = min(_rv[EST_I:EST_I + 49]), max(_rv[EST_I:EST_I + 49])
EST_START = datetime.fromisoformat(_rt[EST_I])


def _est_tide():
    """The predicted tide (NOAA, Camp Ellis) at each hour of the two animated days, in meters: what tells the story whether the tide is rising or falling."""
    import glob, os
    import pandas as pd
    fs = sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'buoys', 'jordan-point', 'data', 'tide', 'tide_*.csv')))
    if not fs:
        return []
    t = pd.concat([pd.read_csv(f) for f in fs])
    t['time_utc'] = pd.to_datetime(t['time_utc'], utc=True)
    t = t.drop_duplicates('time_utc').set_index('time_utc')['water_level_m'].sort_index().tz_convert('America/New_York').tz_localize(None)
    t = t[~t.index.duplicated()]          # the autumn clock change repeats an hour
    want = pd.DatetimeIndex(pd.to_datetime(_rt[EST_I:EST_I + 49]))
    u = t.index.union(want.unique())
    full = t.reindex(u).interpolate('time', limit_area='inside')
    full = full[~full.index.duplicated()].reindex(want)
    return [None if v != v else round(float(v), 3) for v in full]
EST_TIDE = _est_tide()
rise_pct = mr['rise'] / (mr['rise'] + mr['fall']) * 100

lag = so['peak']
exec(open(os.path.join(HERE, 'explained_illus.py')).read())
CSS = open(os.path.join(HERE, 'explained.css')).read()
EXTRA_JS = r'''
// ---------- one shared day clock for every scene with a sun (algae and soil): 10 s = 24 h, starting at midnight.
// Sun, sky, stars, the algae glow and sensor bar, and the soil thermometers are all computed from the same moment,
// so they cannot drift apart. Sun times are the averages for the sensor record (Sep 12 - Oct 13) at 43.46 N.
const DAY_MS=10000, SOLAR_NOON=12.54, HM=R.chl['Wood Island'].h_med, HMX=Math.max(...HM);
let dayT0=performance.now();
const daySvgs=[...document.querySelectorAll('svg.il')].filter(s=>s.querySelector('.jsun'));
const dayVisible=new Set(daySvgs);
const hex=c=>{ c=c.trim(); if(c.startsWith('#')){ const n=c.length===4? c.slice(1).split('').map(x=>x+x).join('') : c.slice(1); return [0,2,4].map(i=>parseInt(n.slice(i,i+2),16)); }
  const m=c.match(/[\d.]+/g); return m? m.slice(0,3).map(Number) : [0,0,0]; };
const mixc=(a,b,k)=>`rgb(${a.map((v,i)=>Math.round(v+(b[i]-v)*k)).join(',')})`;
function drawDay(sv, h){
  const cs=getComputedStyle(sv), day=hex(cs.getPropertyValue('--pp-sky')), night=hex(cs.getPropertyValue('--pp-night'));
  const ang=2*Math.PI*((h-SOLAR_NOON)/24+0.5), elev=-Math.cos(ang), k=Math.max(0,Math.min(1,(elev+0.1)/0.2));
  const sun=sv.querySelector('.jsun'), [cx,cy,rx,ry]=sun.dataset.orbit.split(' ').map(Number);
  sun.setAttribute('transform',`translate(${(cx-rx*Math.sin(ang)).toFixed(1)} ${(cy+ry*Math.cos(ang)).toFixed(1)})`);
  sv.querySelector('.jsky').setAttribute('fill',mixc(night,day,k));
  sv.querySelector('.jstars').setAttribute('opacity',(0.9*(1-k)).toFixed(2));
  const gl=sv.querySelector('.jglow');
  if(gl){ const i=Math.floor(h)%24, fr=h-Math.floor(h), v=HM[i]+(HM[(i+1)%24]-HM[i])*fr;
    gl.setAttribute('opacity',(0.3+0.7*v/HMX).toFixed(3)); sv.querySelector('.jmeter').style.transform=`scaleX(${(v/HMX).toFixed(3)})`; }
  sv.querySelectorAll('.jtherm').forEach(t=>{ const hw=+t.dataset.hw, pk=+t.dataset.pk; t.style.transform=`scaleX(${(0.5+hw*Math.cos(2*Math.PI*(h-pk)/24)).toFixed(3)})`; });
}
if(window.matchMedia('(prefers-reduced-motion: reduce)').matches){ daySvgs.forEach(s=>drawDay(s,13)); }
else { (function tick(now){ const h=((now-dayT0)/DAY_MS%1)*24; dayVisible.forEach(s=>drawDay(s,h)); requestAnimationFrame(tick); })(performance.now()); }

// ---------- pause drawings that are off screen (both CSS and SMIL, so scenes stay in step)
if('IntersectionObserver' in window){ const io=new IntersectionObserver(es=>es.forEach(e=>{ const sv=e.target;
    if(e.isIntersecting){ sv.classList.remove('paused'); sv.unpauseAnimations&&sv.unpauseAnimations(); if(daySvgs.includes(sv)) dayVisible.add(sv); } else { sv.classList.add('paused'); sv.pauseAnimations&&sv.pauseAnimations(); dayVisible.delete(sv); } }),{rootMargin:'120px'});
  document.querySelectorAll('svg.il').forEach(s=>io.observe(s)); }

// ---------- estuary: real hourly salinity at Jordan Point
const ETIDE=%%ETIDE%%;
// is the tide rising or falling at frame k? From the NOAA tide predictions, not the salinity (which wobbles)
function tideDir(k){ const n=ETIDE.length, c=ETIDE[k], a=k>0?ETIDE[k-1]:null, b=k<n-1?ETIDE[k+1]:null; if(c==null) return '';
  if (a==null||b==null) return ((b==null?c-a:b-c) > 0) ? 'in' : 'out';      // first and last hour: just which way it is going
  if (c>=a && c>=b) return 'high'; if (c<=a && c<=b) return 'low'; return b>a?'in':'out'; }
const EST_I=%%ESTI%%, ER=R.ode.raw.slice(EST_I,EST_I+49), ET=R.ode.rawt.slice(EST_I,EST_I+49), SO=R.ode.S_ocean;
let estTimer=null;
function estDraw(){ const k=+document.getElementById('estr').value, S=ER[k], fr=Math.max(0,Math.min(1,S/SO));
  const fx=Math.max(12,Math.min(306,106+(0.72-fr)*420));   // schematic: where the river/ocean boundary sits
  document.getElementById('es1').setAttribute('offset',Math.max(0,(fx-26)/320)); document.getElementById('es2').setAttribute('offset',Math.min(1,(fx+26)/320));
  document.getElementById('estfront').setAttribute('d',`M${fx} 30 L${fx} 192`);
  { const hh=new Date(ET[k]).getHours(); const hc=document.getElementById('estclock'); if(hc) hc.style.transform=`rotate(${(hh%12)*30}deg)`; }
  document.querySelectorAll('.estwaves').forEach(e=>e.setAttribute('transform',`translate(${fx.toFixed(1)} 0)`));
  const lo=Math.min(...ER), hi=Math.max(...ER), X=i=>8+i*(240/48), Y=v=>40-(v-lo)/(hi-lo||1)*30;
  document.getElementById('estline').setAttribute('d',ER.map((v,i)=>(i?'L':'M')+X(i).toFixed(1)+' '+Y(v).toFixed(1)).join(' '));
  const c=document.getElementById('estcur'); c.setAttribute('x1',X(k)); c.setAttribute('x2',X(k));
  const d=document.getElementById('estdot'); d.setAttribute('cx',X(k)); d.setAttribute('cy',Y(S));
  const when=new Date(ET[k]).toLocaleString([],{weekday:'short',month:'short',day:'numeric',hour:'numeric'}), tdir=tideDir(k), trend = tdir==='in'?'The tide is rising: sea water is moving up the river.':tdir==='out'?'The tide is falling: the water is draining back out to sea.':(tdir==='high'?'High tide.':tdir==='low'?'Low tide.':'');
  document.getElementById('estflow').dataset.dir = tdir==='in'||tdir==='out'? tdir : 'slack';
  document.getElementById('estread').innerHTML=`<b>${when}</b>: the water at the buoy is <b>${Math.round(fr*100)}% ocean</b>, ${Math.round((1-fr)*100)}% river (salinity ${S.toFixed(1)}). ${trend}`; }
document.getElementById('estr').addEventListener('input',()=>{ estStop(); estDraw(); });
function estStop(){ if(estTimer){ clearInterval(estTimer); estTimer=null; document.getElementById('estplay').textContent='▶'; document.getElementById('estplay').setAttribute('aria-label','Play the two days'); } }
document.getElementById('estplay').onclick=()=>{ if(estTimer){ estStop(); return; } const r=document.getElementById('estr'); if(+r.value>=48) r.value=0;
  document.getElementById('estplay').textContent='❚❚'; document.getElementById('estplay').setAttribute('aria-label','Pause');
  const reduce=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  estTimer=setInterval(()=>{ r.value=Math.min(48,+r.value+1); estDraw(); if(+r.value>=48) estStop(); }, reduce?900:450); };

// ---------- sea-level slider
const MSL=R.msl, base1912=MSL.inter+MSL.slope*1912;
function slDraw(){ const y=+document.getElementById('slr').value; const i=MSL.yr.indexOf(y); const trend=MSL.inter+MSL.slope*y;
  const v=(i>=0?MSL.v[i]:trend); const rise=v-base1912; const px=rise*600;   // 600 px per meter (exaggerated 6×, see note)
  const y0=222, ys=y0-px; document.getElementById('slsurf').setAttribute('transform',`translate(0 ${ys.toFixed(1)})`);
  const L1=document.getElementById('sl1912'); L1.setAttribute('y1',y0); L1.setAttribute('y2',y0); document.getElementById('sl1912t').setAttribute('y',y0-6);
  document.getElementById('slyear').textContent=y;
  const amt = unit==='us' ? (rise*39.37).toFixed(1)+' inches' : (rise*100).toFixed(0)+' cm';
  const EV={1912:'The Portland tide gauge starts recording.',1978:"The Blizzard of '78 sets a record: 14.17 ft.",2018:'Jan 4: a "bomb cyclone" floods the waterfront.',2022:'Dec 23: the third-highest water on record.',2024:'Jan 13: a new record, 14.57 ft.'};
  const evn = Object.keys(EV).map(Number).find(e=>Math.abs(e-y)<=1);
    document.getElementById('slread').innerHTML = i>=0 ? `In <b>${y}</b> the average sea level was <b>${rise>=0?'+':''}${amt}</b> compared with 1912.` : `No full year of data for ${y}.`;
  if(evn) document.getElementById('slread').innerHTML += `<br><b>${evn}:</b> ${EV[evn]}`;
  let g=''; for(let k=-4;k<=26;k++){ const step=unit==='us'? 0.0254 : 0.02, yy=y0-k*step*600; if(yy<8||yy>258) continue; const major=unit==='us'? k%4===0 : k%5===0;
    g+=`<line x1="172" x2="${major?196:k%2?181:186}" y1="${yy.toFixed(1)}" y2="${yy.toFixed(1)}" stroke="var(--il-ink)" stroke-width="${major?1.2:.7}"/>`+(major?`<text x="166" y="${(yy+3.5).toFixed(1)}" class="il-s il-h" text-anchor="end">${k>0?'+':''}${unit==='us'? k+' in' : k*2+' cm'}</text>`:''); }
  document.getElementById('ruler').innerHTML=g; }
document.getElementById('slr').addEventListener('input',slDraw);

// ---------- storm-tide stacker
const STORM=%%STORM%%; let stSel=STORM.length-1;
function stDraw(){ const lo=0.6, hi=6.1, yOf=v=>240-(v-lo)/(hi-lo)*220;
  document.getElementById('stbtns').innerHTML=STORM.map((s,i)=>`<button type="button" aria-pressed="${i===stSel}" data-i="${i}">${s[0]}</button>`).join('');
  document.querySelectorAll('#stbtns button').forEach(b=>b.onclick=()=>{ stSel=+b.dataset.i; stDraw(); });
  const v=STORM[stSel][1]; document.getElementById('stsurf').setAttribute('transform',`translate(0 ${yOf(v).toFixed(1)})`);
  const ys=STORM.map((s,i)=>({i,y:yOf(s[1])})).sort((p,q)=>p.y-q.y); for(let k=1;k<ys.length;k++) if(ys[k].y-ys[k-1].y<15) ys[k].y=ys[k-1].y+15;
  const ly={}; ys.forEach(o=>ly[o.i]=o.y);
  document.getElementById('stticks').innerHTML=STORM.map((s,i)=>{ const y=yOf(s[1]), on=i===stSel, t=ly[i]-3;
    return `<line x1="${on?0:160}" x2="320" y1="${y}" y2="${y}" stroke="${on?'var(--accent)':'var(--il-ink)'}" stroke-width="${on?1.6:.7}" stroke-dasharray="${on?'':'2 3'}" opacity="${on?1:.35}"/>`+
      `<text x="314" y="${t}" text-anchor="end" class="il-s il-h" style="font-weight:${on?700:500};font-size:${on?10:9}px;opacity:${on?1:.55}">${s[0]} · ${Lm(s[1]).toFixed(1)} ${Lu()}</text>`; }).join('');
  const above=v-STORM[0][1];
  document.getElementById('stread').innerHTML=`<b>${STORM[stSel][0]}:</b> ${(Lm(v)).toFixed(1)} ${Lu()} above the low-tide datum` + (stSel? `, or <b>${Lm(above).toFixed(1)} ${Lu()} above an ordinary high tide</b>.` : '.'); }

// ---------- layer cake
const months={}; R.strat.t.forEach((t,i)=>{ const k=t.slice(0,7); (months[k]=months[k]||[[],[],[]]); ['t1','t2','t3'].forEach((c,j)=>{ if(R.strat[c][i]!=null) months[k][j].push(R.strat[c][i]); }); });
const MK=Object.keys(months).filter(k=>months[k][0].length>10); let lySel=MK.findIndex(k=>k.endsWith('-07')); if(lySel<0) lySel=MK.length-1;
const tcol=c=>{ const x=Math.max(0,Math.min(1,(c-2)/18)); const a=[74,140,190], b=[236,128,84]; return `rgb(${a.map((v,i)=>Math.round(v+(b[i]-v)*x)).join(',')})`; };
function lyDraw(){ const pick=[MK.findIndex(k=>k.endsWith('-01')),MK.findIndex(k=>k.endsWith('-04')),MK.findIndex(k=>k.endsWith('-07')),MK.findIndex(k=>k.endsWith('-10'))].filter(i=>i>=0);
  document.getElementById('lybtns').innerHTML=pick.map(i=>`<button type="button" aria-pressed="${i===lySel}" data-i="${i}">${new Date(MK[i]+'-15').toLocaleDateString([],{month:'long'})}</button>`).join('');
  document.querySelectorAll('#lybtns button').forEach(b=>b.onclick=()=>{ lySel=+b.dataset.i; lyDraw(); });
  const m=months[MK[lySel]].map(a=>a.reduce((p,c)=>p+c,0)/a.length), nm=['Near the top','Middle depth','Near the bottom'];
  m.forEach((v,j)=>{ { const b=document.getElementById('lyb'+(j+1)); if(b) b.setAttribute('fill',tcol(v)); } document.getElementById('lyt'+(j+1)).textContent=nm[j]+': '+T(v).toFixed(1)+' '+Tu(); });
  const diff=m[0]-m[2]; document.getElementById('lyread').innerHTML = diff>1.5 ? `<b>Layered:</b> the top is ${dT(diff).toFixed(1)} ${Tu()} warmer than the bottom.` : `<b>Mixed:</b> top and bottom within ${dT(Math.abs(diff)).toFixed(1)} ${Tu()}.`; }

drawAll=function(){ try{ texts(); }catch(e){ console.warn(e); } try{ slDraw(); stDraw(); lyDraw(); estDraw(); }catch(e){ console.warn(e); } };
'''


# ---------------------------------------------------------------- the story
def _times(r):
    return 'about twice as fast' if 1.75 <= r <= 2.25 else f'about {r:.1f} times as fast'
_rec_yr, _rec_m = a['top'][0][0], a['top'][0][1]
_vs78_in = (_rec_m - 14.17 * 0.3048) / 0.0254
_sea_share = R['msl']['slope'] * (2024.04 - 1978.10) / ((14.57 - 14.17) * 0.3048) * 100
topstorm = d['ranking'][0]
_lo_pct, _hi_pct = EST_LO / od['S_ocean'] * 100, min(100, EST_HI / od['S_ocean'] * 100)
_hi_words = 'nearly pure ocean' if _hi_pct >= 90 else f'about {_hi_pct:.0f}% ocean water'
_lo_words = 'about one-third ocean water' if 28 <= _lo_pct <= 38 else ('almost all river water' if _lo_pct < 8 else f'about {_lo_pct:.0f}% ocean water')
_wave_day = h['wave_t'].rsplit(',', 1)[0]; _surge_day = sg['tmax'].rsplit(',', 1)[0]
_same_day = _wave_day == _surge_day
_flood_first = 'less than one day a year' if R['flood']['first'] < 1 else f'about {R["flood"]["first"]:.0f} days a year'
_hw_sentence = (f'Not every high-water day comes with a storm. This year\u2019s highest water, on {h["hw_t"].rsplit(",", 1)[0]}, arrived on a calm day: a king tide, when the Moon and Sun pull together, plus a few inches extra.'
                if not h['hw_storm'] else f'This year\u2019s highest water came on {h["hw_t"].rsplit(",", 1)[0]}, pushed up by a storm.')
_radar = R['radar']; _boats = (_radar['weekend'] / _radar['weekday'] - 1) * 100
_temp_warm = f'{s["warm"][0][0]} and {s["warm"][1][0]}' if s['warm'][1][0] != s['warm'][0][0] else s['warm'][0][0]
HOME_DATA = '../analysis/'

_NUMW = ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen', 'Twenty']
_NPLACE = len(theme.STATIONS_MENU)
_BUOYS = os.path.join(HERE, '..', 'buoys')
_NINST = len([x for x in os.listdir(_BUOYS) if os.path.isdir(os.path.join(_BUOYS, x))]) if os.path.isdir(_BUOYS) else 13   # one folder per instrument
_NPLACE_W, _NINST_W = _NUMW[_NPLACE] if _NPLACE < len(_NUMW) else str(_NPLACE), _NUMW[_NINST] if _NINST < len(_NUMW) else str(_NINST)

# ---------------------------------------------------------------- storybook chapter icons (cut paper, 24 x 24)
def _ic(bg, inner):
    """A chapter icon on a square tile. CSS gives it its shape (story.css): a circle on the contents page and an arch
    beside the chapter title. Clipping with CSS, not an SVG clipPath, so it works on hidden pages and in every browser."""
    return (f'<svg class="ic" width="40" height="40" viewBox="0 0 24 24" aria-hidden="true" style="display:inline-block;vertical-align:-0.28em;flex:none;overflow:hidden">'
            f'<rect width="24" height="24" fill="{bg}"/>{inner}</svg>')
_W = 'M-2 {y} q2.25 -1.8 4.5 0 t4.5 0 t4.5 0 t4.5 0 t4.5 0 t4.5 0 V26 H-2Z'
def _wave(y, c): return f'<path d="{_W.format(y=y)}" fill="{c}"/>'
ICONS = {
 'listen': _ic('#DDEBF5', '<path d="M1 13 H6 L7.5 9 L9 17 L10.5 5 L12 20 L13.5 8 L15 15 L16.5 11 L18 13 H23" stroke="#163E70" stroke-width="1.6" fill="none" stroke-linejoin="round"/>'),
 'instruments': _ic('#DDF0F1', '<rect x="11.4" y="5.6" width="1.2" height="4.6" rx=".6" fill="#173a4c"/><circle cx="12" cy="5.4" r="1.3" fill="#F26649"/>'
                   '<circle cx="12" cy="14.2" r="4.6" fill="#FFC425"/><path d="M7.4 13.4 H16.6 V15 H7.4Z" fill="#F26649"/>' + _wave(16.4, '#7cc3d6')),
 'sea':   _ic('#DDF0F1', '<rect x="14.5" y="4" width="3.6" height="15" rx="1.6" fill="#c8946a"/>' + _wave(13.5, '#4a9dbd') + _wave(16.5, '#7cc3d6')
                   + '<path d="M8 11 V5.6 M5.8 7.6 L8 5.4 L10.2 7.6" stroke="#173a4c" stroke-width="1.4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'),
 'storm': _ic('#FDE3DC', '<rect x="3" y="8" width="18" height="2.2" rx="1.1" fill="#c8946a"/>' + ''.join(f'<rect x="{x}" y="10" width="1.8" height="12" rx=".9" fill="#a9774f"/>' for x in (5.5, 11.1, 16.7))
                   + '<path d="M-2 12.6 q2.25 -2.4 4.5 0 t4.5 0 t4.5 0 t4.5 0 t4.5 0 t4.5 0 V26 H-2Z" fill="#4a9dbd"/><path d="M-2 16 q2.25 -1.8 4.5 0 t4.5 0 t4.5 0 t4.5 0 t4.5 0 t4.5 0 V26 H-2Z" fill="#7cc3d6"/>'
                   + '<rect x="6" y="4" width="12" height="4" rx="1" fill="#fffdf7"/><path d="M5 4.6 L12 1.4 L19 4.6Z" fill="#e46a5a"/>'),
 'waves': _ic('#DCE5F0', _wave(12, '#2d7a9c') + _wave(15, '#4a9dbd') + _wave(18, '#9fd6d8')
                   + '<path d="M4 6.6 H11 q2.2 0 2.2 -1.8 q0 -1.6 -1.6 -1.6 q-1.3 0 -1.3 1.2 M6 9.4 H15.4 q2.2 0 2.2 1.6 q0 1.5 -1.5 1.5 q-1.2 0 -1.2 -1.1" stroke="#fff" stroke-width="1.3" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'),
 'sand':  _ic('#F6EAD3', '<path d="M-2 15 C4 10 11 10 15.5 13.4 C18 15 21 15.6 26 15.6 V26 H-2Z" fill="#e2c084"/>'
                   + ''.join(f'<circle cx="{x}" cy="{y}" r=".8" fill="#9A6B2E"/>' for x, y in ((7, 14), (10, 12.6), (13, 13.6), (9, 17), (14, 17.4), (17.5, 19.5), (5, 19)))
                   + '<path d="M8 7.6 H15 M13 5.8 L15 7.6 L13 9.4" stroke="#9A6B2E" stroke-width="1.4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'),
 'temp':  _ic('#DCEEF6', '<g fill="#ffd37a">' + ''.join(f'<rect x="-.6" y="-6.4" width="1.2" height="2" rx=".6" transform="translate(16.5 8) rotate({a})"/>' for a in range(0, 360, 45)) + '</g>'
                   '<circle cx="16.5" cy="8" r="3" fill="#ffd37a"/><rect x="7" y="5" width="4" height="11" rx="2" fill="#fffdf7"/><circle cx="9" cy="16.6" r="3" fill="#F26649"/><rect x="8.2" y="9.5" width="1.6" height="7" rx=".8" fill="#F26649"/>'),
 'river': _ic('#b9e0b4', '<path d="M2 -1 C4 4 6 7 8.4 10.6 C10 13 9.6 16 8 20 L18 20 C16.2 15.6 14.8 12.2 12.2 9.4 C9.8 6.6 8 3.4 6.6 -1Z" fill="#7cc3d6"/>'
                   + '<path d="M-2 26 V17 q2.25 -1.6 4.5 0 t4.5 0 t4.5 0 t4.5 0 t4.5 0 t4.5 0 V26Z" fill="#2d7a9c"/>'),
 'marsh': _ic('#F6EAD3', _wave(14, '#7cc3d6') + ''.join(f'<path d="M{x-.8} 15 Q{x-1.4} {15-h*.6:.1f} {x+l} {15-h} Q{x+1} {15-h*.5:.1f} {x+.8} 15Z" fill="{c}"/>' for x, h, l, c in
                   ((7, 8, -1.5, '#5f9c70'), (9, 10, .5, '#79b388'), (11, 7, 1.6, '#9ccb96'), (14, 9, -1, '#5f9c70'), (16, 7.5, 1.4, '#79b388'), (18, 6, .8, '#9ccb96')))),
 'algae': _ic('#FDE3DC', _wave(8.5, '#9fd6d8')
                   + '<path d="M9 23 C8.4 19 10.6 16 9.6 12.4" stroke="#2E9B80" stroke-width="1.3" fill="none" stroke-linecap="round"/>'
                   + '<path d="M9.4 17.6 C6.8 17.4 5.6 15.6 5.8 14 C7.8 14 9.2 15.6 9.4 17.6Z M10 14.6 C12.4 14.2 13.4 12.4 13 10.8 C11.2 11.2 10 12.8 10 14.6Z M9.2 20.6 C11.6 20.6 12.8 19 12.8 17.4 C10.8 17.6 9.4 19 9.2 20.6Z" fill="#5fb08f"/>'
                   + '<path d="M15.6 23 C15.2 20.4 16.6 18.4 16 16" stroke="#2E9B80" stroke-width="1.2" fill="none" stroke-linecap="round"/>'
                   + '<path d="M15.8 19.4 C17.8 19.2 18.8 17.8 18.6 16.4 C17 16.6 15.9 17.8 15.8 19.4Z" fill="#8fd0b4"/>'
                   + '<path d="M17 11 l.6 1.4 l1.4 .6 l-1.4 .6 l-.6 1.4 l-.6 -1.4 l-1.4 -.6 l1.4 -.6Z" fill="#fff" opacity=".9"/>'),
 'woods': _ic('#E3EEDB', '<rect x="11" y="13.5" width="2" height="5.5" rx="1" fill="#8a633f"/><g fill="#5B7F3A"><circle cx="9" cy="11" r="3.4"/><circle cx="15" cy="11" r="3.4"/><circle cx="12" cy="8" r="4.1"/><circle cx="12" cy="12" r="3.4"/></g>'
                   '<circle cx="10.4" cy="6.9" r="1.6" fill="#8DBB86"/><circle cx="8.1" cy="9.8" r="1.1" fill="#8DBB86"/>'),
}

# (id, color, icon, title, contents line, paragraphs, closing line, data link, link label, picture)
_DIR16 = ['north', 'north-northeast', 'northeast', 'east-northeast', 'east', 'east-southeast', 'southeast', 'south-southeast',
          'south', 'south-southwest', 'southwest', 'west-southwest', 'west', 'west-northwest', 'northwest', 'north-northwest']   # where the most wave energy comes from (analysis: littoral drift)
STORY = [
 ('c-instruments', '#00717A', ICONS['instruments'], 'Meet the Instruments', f'{_NINST_W} instruments, {_NPLACE_W} places', [
   f'Before the story begins, meet the storytellers. Around Saco Bay, UNE keeps {_NINST_W.lower()} instruments at {_NPLACE_W.lower()} places, on the water and on land, and every hour they send home what they have measured.',
   'Out on the water, wave buoys off Camp Ellis and Biddeford Pool ride the swells and measure every wave. Water-quality buoys at Wood Island, Jordan Point, Old Orchard Beach, Goose Rocks Beach, and off Camp Ellis sample the water itself: how salty, how warm, how much oxygen, and how green. In spring 2026, two wave gauges sat on the sea floor beside the Camp Ellis jetty.',
   'On Ram Island, a weather station feels the wind, a radar watches the whole bay, and a seismometer in the house feels the ground shake, from the surf on the rocks to earthquakes far away. In the salt marshes, sensors follow the water as it rises and falls, and in the 363 Acre Woods a weather station and buried thermometers follow the sun.',
   'For the long view, we borrow records from NOAA and the USGS, some reaching back more than a century.'],
   'Our story starts with the oldest of those records: a tide gauge in Portland.',
   '../#stations', 'on the station map', INSTR_SVG),
 ('c-sea', 'var(--sea)', ICONS['sea'], 'The Sea Creeps Up', f'Up {L(m["rise"])} since 1912', [
   f'On a pier in Portland, NOAA has measured the tide every month since 1912. Over those years the sea has crept up about {L(m["rise"])}, slowly enough that no one would notice from one summer to the next.',
   f'It is creeping faster now. Over the last 30 years it rose {_times(m["slope30"]/m["slope"])} as the century average. Every high tide and every storm starts from higher water than it used to, and that is a big reason beaches and dunes wear away.',
   f'At 12 ft, low wharves and side streets near Portland Pier begin to flood. Before 1950 that happened {_flood_first}. Over the last ten years it happened about {R["flood"]["last"]:.0f} days a year.'],
   'A higher sea sets the stage. On some days the water climbs higher still.',
   HOME_DATA + '#a-sea-level-is-rising', 'on Connecting the Data: Is the sea rising?', SEA_SVG),
 ('c-storm', 'var(--accent)', ICONS['storm'], 'The Highest Water', f'A record {L(_rec_m)} in {_rec_yr}', [
   f'In {_rec_yr} a storm drove the water at Portland to {L(_rec_m)}, the highest ever measured and {L(_rec_m - a["mhhw"])} above an ordinary high tide. It beat the Blizzard of \u201978 by about {_vs78_in:.0f} inches, and roughly {_sea_share:.0f}% of that difference was the higher sea from the last chapter.',
   f'{_hw_sentence} The biggest storm surge of the year added {L(sg["max"])} on {_surge_day}.',
   'Tap the buttons under the picture to see how high each one would reach on the Old Orchard Beach Pier.'],
   f'That {_surge_day.split()[0]} storm also sent the year\u2019s biggest waves rolling into the bay.' if _same_day else 'Storms also send big waves rolling into the bay.',
   HOME_DATA + '#a-how-high-can-the-water-get', 'on Connecting the Data: How high can the water get?', STORM_SVG),
 ('c-waves', '#163E70', ICONS['waves'], 'The Waves', 'Swell from far away, chop from nearby', [
   'Every wave that reaches Camp Ellis brings a little news from somewhere else. Long, slow swells, with crests nine seconds or more apart, were raised by storms far out over the Gulf of Maine and the Atlantic. Short, choppy waves are made by today\u2019s wind, close to home.',
   f'Our wave buoy off Camp Ellis rides every one of them. In a typical hour the waves were about {L(h["hs_med"])} high, and in about {h["swell_pct"]:.0f}% of hours the strongest waves were long swells. The biggest, {L(h["wave"])}, arrived on {_wave_day}' + (', the same day as the year\u2019s biggest storm surge.' if _same_day else '.'),
   f'From Ram Island, a radar keeps watch over the whole bay. Once the wind passes about 10 mph, the roughened water lights up on its screen, brighter as the waves build. It counts boats too: about {_boats:.0f}% more on weekends.',
   'In spring 2026, two gauges on the sea floor beside the Camp Ellis jetty met the same waves right at the rocks. By the time the waves got there, they were only about half to two-thirds as high as out at the buoy.' + ('' if R.get('seis') else ' On Ram Island, the seismometer feels big surf too, as a rumble in the ground.')],
   'Big waves do more than splash. On Ram Island, you can feel them in the ground.' if R.get('seis') else 'Waves do more than splash. Each one picks up a little sand and sets it down a little farther along.',
   '../camp-ellis/', 'on the Camp Ellis wave buoy page', WAVES_SVG),
 ('c-sand', '#9A6B2E', ICONS['sand'], 'The Wandering Sand', f'{d["net_dir"].capitalize()}, away from Camp Ellis' if d['net_dir'] == 'north' else f'Mostly {d["net_dir"]}', [
   f'Waves at Camp Ellis roll in mostly from the {_DIR16[d["top_dirs"][0]]} and {_DIR16[d["top_dirs"][1]]}, on average a little south of straight on. Each one nudges the sand a few inches north, and over a year the beach moves like a slow conveyor belt.'
   if d['net_dir'] == 'north' else f'Waves at Camp Ellis roll in mostly from the {_DIR16[d["top_dirs"][0]]} and {_DIR16[d["top_dirs"][1]]}.',
   'The jetty at the river mouth blocks new sand from the Saco River, so Camp Ellis loses sand while the beaches to the north gain it. The land keeps the same record: over decades, Pine Point has grown and Camp Ellis has worn away.',
   f'Storms do most of the carrying. They filled only {d["storm_hours"]:.0f}% of the hours but moved about {d["storm_share_k"]:.0f}% of the sand, and one storm, on {topstorm[0].rsplit(",", 1)[0]}, moved about {topstorm[1]/d["total"]*100:.0f}% of the whole year\u2019s sand by itself.',
   '<span class="tryit"><b>Try it yourself:</b> in the <a href="https://ekelting.github.io/shoreline-sandbox/">Shoreline Sandbox</a> you can build a jetty, send a nor\u2019easter, and watch the beach erode or grow.</span>'],
   'Out past the breakers, the water itself was changing with the seasons.',
   HOME_DATA + '#a-littoral-drift-which-way-does-the-sand-go-and-why', 'on Connecting the Data: Which way does the sand go?', SAND_SVG),
 ('c-temp', 'var(--accent)', ICONS['temp'], 'A Warm Year' if s['meanan'] >= 0.2 else ('A Cool Year' if s['meanan'] <= -0.2 else 'A Typical Year'),
   f'About {dT(abs(s["meanan"]))} {"above" if s["meanan"] >= 0 else "below"} normal', [
   f'All year, sensors on the Camp Ellis mooring took the sea\u2019s temperature near the surface, in the middle, and near the bottom. The sea ran about {dT(abs(s["meanan"]))} {"above" if s["meanan"] >= 0 else "below"} normal, and warmest for the time of year in {_temp_warm}.',
   f'The Gulf of Maine has been warming for decades, about {dT(s["slope"]*10)} every ten years since 1990. Summer at Camp Ellis brought {h["swim"]} swimming days with water at least {T(18.3)}, from {h["swim_first"]} to {h["swim_last"]}, and {h["lob"]} hours warm enough to stress lobsters, above {T(20)}.',
   'In summer the sea settles into layers, warm on top and cold below, like oil on vinegar. Pick a month under the picture to see them.'],
   'Not all of the bay\u2019s water comes from the sea. Some of it comes down the river.',
   HOME_DATA + '#a-was-the-sea-warmer-than-normal', 'on Connecting the Data: Was the sea warmer than normal?', LAYER_SVG),
 ('c-river', 'var(--sea)', ICONS['river'], 'Where the River Meets the Sea', 'The tide flows in twice a day', [
   'The tide rises and falls about every six hours. As it rises, salty ocean water flows up the mouth of the Saco River; as it falls, that water drains back out to sea and the fresh river water follows. So twice a day the place where salt water meets fresh slides up the river and back, right past our buoy at Jordan Point.',
   f'In {EST_START:%B}, the tides made the swing dramatic. With every tide, the water at the buoy went from {_lo_words} to {_hi_words} and back again, in about six hours each way.',
   f'Bigger tides carry salt water farther upstream. After heavy rain, the extra river water holds the salt water back toward the bay, even at high tide. Press play under the map to watch two of those {EST_START:%B} days.'],
   'The same tides fill the salt marshes behind the beaches.',
   HOME_DATA + '#a-rain-river-and-tide-what-moves-the-estuary', 'on Connecting the Data: What moves the estuary?', RIVER_SVG),
 ('c-marsh', 'var(--kelp)', ICONS['marsh'], 'The Marsh and the Tide', 'In fast, out slow', [
   f'Behind the beaches, Biddeford Pool Marsh fills and empties with every tide, like a long, slow breath. The water floods in over about {mr["rise"]:.0f} hours and drains out over about {mr["fall"]:.1f}.'.replace('.5.', '\u00bd.'),
   f'That slow draining matters. While the water lingers, the mud it carries settles out, and the marsh builds itself up a little at a time, which helps it keep pace with the rising sea. The tide explains {mr["r2"]*100:.0f}% of the marsh\u2019s water level; the rest is weather.'],
   'Out in the open water, the tides carry something else: life too small to see.',
   '../biddeford-pool-marsh/', 'on the Biddeford Pool Marsh page', MARSH_SVG),
 ('c-algae', 'var(--kelp)', ICONS['algae'], 'The Tiny Gardens', 'Low, healthy algae levels', [
   f'The bay is full of tiny gardens: microscopic algae, drifting in the water and feeding almost everything else. Our sensors find them by their green pigment, chlorophyll. This fall they stayed at low, healthy levels, \u201clow\u201d on NOAA\u2019s scale on {W["cls"][0]} of {W["nn"]} nights at Wood Island and {J["cls"][0]} of {J["nn"]} at Jordan Point.',
   f'In bright sun the algae protect themselves and glow less, so at midday the reading at Wood Island drops to about {W["ratio"]*100:.0f}% of its night-time value. Nothing has gone anywhere; by evening the glow returns.',
   'At Jordan Point the saltiest water carried the most algae, so the gardens have mostly drifted in from the bay rather than down the river.'],
   'The sun sets the rhythm on land, too, a little way inland in the woods.',
   HOME_DATA + '#a-chlorophyll-how-much-algae-and-where-does-it-come-from', 'on Connecting the Data: Where does the algae come from?', ALGAE_SVG),
 ('c-woods', '#5B7F3A', ICONS['woods'],
   'The Warm Woods', 'Warmth sinks slowly into the soil', [
   'In the woods at UNE, sensors buried at several depths take the soil\u2019s temperature all day long. Each afternoon the sun warms the forest floor, and the warmth begins a slow trip downward.',
   f'It travels about 10 cm every {so["lag10"]:.1f} hours, fading as it goes. Just under the leaves the soil swings about {dT(so["amp"][0])} each day; by 45 cm the swing is almost gone, and the deep soil hardly knows night from day.'],
   'The sea rises, the waves arrive, the sand wanders, and the river and the tide meet. Our instruments will keep watching, and the story will keep going.',
   '../une-363-woods/', 'on the 363 Acre Woods page', SOIL_SVG),
]
if R.get('seis'):
    _sz = R['seis']; _q = _sz.get('quake')
    _tenths = max(1, round(_sz['calm'] * 10))
    _calm_w = ('about a tenth' if _tenths == 1 else f'about {["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"][_tenths]} tenths') + ' of a micrometer' if _tenths < 10 else f'about {_sz["calm"]:.0f} micrometers'
    _ratio = _sz['ratio']; _ratio_w = f'{round(_ratio, -1):.0f}' if _ratio >= 30 else f'{_ratio:.0f}'
    _quake_p = ''
    if _q:
        _where = _q['place'].split(' of ')[-1]
        _quake_p = (f'The same box hears the whole planet. When a magnitude {_q["mag"]:.1f} earthquake struck near {_where}, on {_q["day"]}, about <span data-km="{_q["dist"]:.0f}"></span> away, its waves raced through the Earth and reached Ram Island about {_q["mins"]:.0f} minutes later'
                    + (', and the seismometer felt them.' if _q['felt'] in ('clear', 'faint') else ', too faint that day to pick out over the surf.') + ' ')
    STORY.insert([c[0] for c in STORY].index('c-sand'), ('c-listen', '#163E70', ICONS['listen'], 'The Island That Listens', 'The ground feels the surf', [
        'Inside the little house on Ram Island sits a seismometer, a box that feels the ground move. It is so sensitive it notices a door closing, footsteps on the floor, and every wave that breaks on the rocks outside.',
        f'When the waves are under <span data-len="0.6096"></span>, the island barely trembles: the ground moves {_calm_w} each second (a micrometer is a thousandth of a millimeter), far too little to feel. On {_sz["storm_day"]}, when a storm drove waves of up to <span data-len="{_sz["wave"]:.2f}"></span> into Saco Bay, the strongest shaking was about {_ratio_w} times harder than that' + (', and still too small for a person to feel.' if _sz["peak"] < 50 else '.'),
        _quake_p + 'Under it all runs a slow, steady hum: the ocean pressing on the sea floor as waves pass over one another, felt on every continent.',
        'Try it yourself: send an earthquake from nearby or from the other side of the world, on a calm day or a stormy one, and see whether Ram Island notices.'],
        'The waves that shake the island also move the sand.',
        '../ram-island-seismometer/', 'on the Ram Island seismometer page', LISTEN_SVG))
WORDS = ['One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve']
ORN = '<svg class="ornament" viewBox="0 0 90 14" aria-hidden="true"><path d="M2 7 q9 -8 18 0 t18 0 t18 0 t18 0 t14 0" fill="none" stroke="#173a4c" stroke-width="2" stroke-linecap="round"/></svg>'

def spread(i, row):
    cid, col, icon, title, _, paras, nxt, href, lab, svg = row
    story = ''.join(f'<p>{x}</p>' for x in paras) + f'<p class="next">{nxt}</p>'
    return (f'<div class="bookpage chapterpg" data-id="{cid}" data-t="{title}"><section class="chap" id="{cid}" style="--c:{col}"><div class="book">'
            f'<div class="pgL"><figure class="illus">{svg}</figure><span class="folio">{i*2+1}</span></div>'
            f'<div class="pgR"><div class="chno">{icon}Chapter {WORDS[i]}</div><h2>{title}</h2><div class="story">{story}</div>'
            f'<div class="seedata"><a href="{href}">See the data <small>{lab}</small> →</a></div>{ORN}<span class="folio">{i*2+2}</span></div>'
            f'</div></section></div>')

TOC = ''.join(f'<li><a href="#{r[0]}"><span class="no">{i+1}</span><span class="ic">{r[2]}</span><span class="tt">{r[3]}</span><span class="lead"></span><span class="teaser">{r[4]}</span></a></li>' for i, r in enumerate(STORY))
COVER = (f'<div class="bookpage cover" data-t="Contents"><div class="coverban">{story_cover.svg()}<div class="covtxt"><div class="kick2">A Saco Bay storybook</div>'
         f'<h1>Once Upon a Tide</h1><p>{WORDS[len(STORY)-1]} short chapters about our coast, told with moving pictures, our own instruments, and more than a century of records.</p>'
         f'<button class="cover-go" type="button">Start reading →</button></div></div>'
         f'<nav class="toc" aria-label="Contents"><h2>Contents</h2><ol>{TOC}</ol><div class="units">{theme.units_ctl("u-si", "u-us")}</div></nav></div>')
END = ('<div class="bookpage endpage" data-t="The end"><div class="endk">The end, for now</div><h2>Only tide will tell.</h2><p>Will the sea keep creeping up? Where will next winter\u2019s storms carry the sand? The instruments keep measuring every hour, so the story keeps going. Every chart, number, and method behind these chapters is on Connecting the Data.</p>'
       f'<div class="btns"><a href="{HOME_DATA}">See all the data →</a><button type="button" id="again">Back to the start</button></div></div>')

BOOK_JS = r"""
(function(){
  const WORDS=%%WORDS%%;
  const wrap=document.querySelector('.bookwrap'), pages=[...wrap.querySelectorAll(':scope > .bookpage')]; let cur=0;
  const bar=document.createElement('nav'); bar.className='pager'; bar.setAttribute('aria-label','Pages');
  bar.innerHTML='<button class="arr" id="pv" aria-label="Previous page">← <span>Previous</span></button><div class="mid"><div class="dots">'+pages.map(p=>'<button aria-label="'+p.dataset.t+'"></button>').join('')+'</div><div class="lbl" id="plbl"></div></div><button class="arr" id="nx" aria-label="Next page"><span>Next</span> →</button>';
  document.querySelector('main.wrap').after(bar);
  function show(i,dir){ i=Math.max(0,Math.min(pages.length-1,i)); pages.forEach((p,k)=>{ p.classList.toggle('on',k===i); p.classList.toggle('back',dir<0); });
    cur=i; bar.querySelectorAll('.dots button').forEach((d,k)=>d.classList.toggle('on',k===i));
    document.getElementById('plbl').textContent = i===0?'Contents':(i===pages.length-1?'The end':'Chapter '+WORDS[i-1]+' · '+pages[i].dataset.t);
    document.getElementById('pv').disabled=i===0; document.getElementById('nx').disabled=i===pages.length-1;
    const id=pages[i].dataset.id; history.replaceState(null,'',id?'#'+id:location.pathname+location.search); window.scrollTo({top:0}); setTimeout(()=>window.dispatchEvent(new Event('resize')),60); }
  document.getElementById('pv').onclick=()=>show(cur-1,-1); document.getElementById('nx').onclick=()=>show(cur+1,1);
  wrap.querySelector('.cover-go').onclick=()=>show(1,1); document.getElementById('again').onclick=()=>show(0,-1);
  bar.querySelectorAll('.dots button').forEach((d,k)=>d.onclick=()=>show(k,k<cur?-1:1));
  wrap.querySelectorAll('.toc a').forEach(a=>a.addEventListener('click',e=>{ e.preventDefault(); const k=pages.findIndex(p=>'#'+p.dataset.id===a.getAttribute('href')); if(k>0) show(k,1); }));
  addEventListener('keydown',e=>{ if(e.target.matches('input,textarea,select')) return; if(e.key==='ArrowRight') show(cur+1,1); if(e.key==='ArrowLeft') show(cur-1,-1); });
  let x0=null; wrap.addEventListener('touchstart',e=>{ if(e.target.closest('input')) return; x0=e.touches[0].clientX; },{passive:true});
  wrap.addEventListener('touchend',e=>{ if(x0===null) return; const dx=e.changedTouches[0].clientX-x0; if(Math.abs(dx)>60) show(cur+(dx<0?1:-1),dx<0?1:-1); x0=null; });
  const hsh=location.hash.slice(1); const k=pages.findIndex(p=>p.dataset.id===hsh); show(k>0?k:0,1);
})();
""".replace('%%WORDS%%', json.dumps(WORDS))

STORM_JS = json.dumps([[n, v] for n, v in STORM_LEVELS])
js = JS.replace('%%DATA%%', json.dumps(R, separators=(',', ':')))
js = js.replace("if (window.Plotly) drawAll(); else window.addEventListener('load',()=>window.Plotly&&drawAll());", EXTRA_JS.replace('%%STORM%%', STORM_JS).replace('%%ESTI%%', str(EST_I)).replace('%%ETIDE%%', json.dumps(EST_TIDE)) + "\ndrawAll();")
STORY_CSS = open(os.path.join(HERE, 'story.css')).read()

page = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Once Upon a Tide · Saco Bay, Explained · Current Analysis: Saco Bay</title>
<meta name="description" content="Once Upon a Tide: a storybook about Saco Bay, Maine, told with moving pictures, UNE's buoys, radar, and weather stations, and more than a century of NOAA and USGS records.">
{theme.FONTS}<link href="https://fonts.googleapis.com/css2?family=Fraunces:wght@600;700;800&display=swap" rel="stylesheet">{theme.FAVICON}{theme.FORCE_LIGHT}
<script>document.documentElement.classList.add('js')</script>
<style>{CSS}
{theme.CHROME_CSS}
:root,:root[data-theme]{{--f-display:Figtree,system-ui,sans-serif;--f-body:Figtree,system-ui,sans-serif;--bg:#F6F5F0;--ink:#231F20;--ink2:#4E5E66;--muted:#5B6B73;
 --accent:#F26649;--sea:#0097A0;--deep:#163E70;--kelp:#2E9B80;--sand:#E7D3A8;color-scheme:light}}
.wrap{{max-width:1240px;padding-inline:clamp(16px,3vw,40px)}}
@media (min-width:1600px){{html .wrap{{max-width:1440px}}}}
body{{font:15px/1.55 Figtree,system-ui,sans-serif}}
html:not(.js) .bookpage{{display:block}}
.datanote{{font-size:12.5px;color:var(--ink2);margin:8px 0 20px}}
{STORY_CSS}
</style></head><body>
{theme.header('../', 'explained')}
<main class="wrap">
  {ILL_DEFS}
  <div class="bookwrap">{COVER}{''.join(spread(i, r) for i, r in enumerate(STORY))}{END}</div>
  <p class="datanote">Data: UNE stations (updated hourly); NOAA tide gauge 8418150 (Portland, since 1912); NOAA buoy 44007; NOAA Portland Jetport weather; USGS Saco River at Cornish (since 1916); map © OpenStreetMap contributors. Recent NOAA/USGS values are provisional. Not for navigation. Updated {R["_built"]}.</p>
</main>
{theme.footer()}
<script>{js}</script>
<script>{BOOK_JS}</script>
</body></html>'''


# Safari doesn't reliably animate CSS variables inside @keyframes, so give every sliding paper wave its own keyframes
# (one per wavelength) instead of the shared translateX(var(--wl)).
def _own_keyframes(html):
    import re as _re
    found = set()
    def rep(m):
        cls, rest, wl = m.group(1), m.group(2), m.group(3)
        k = f'{cls}-{wl.replace(".", "_")}'; found.add((k, wl))
        return f'class="{cls} {k}{rest}" style="--wl:{wl}px;'
    html = _re.sub(r'class="(swell|heat)([^"]*)" style="--wl:([\d.]+)px;', rep, html)
    css = ''.join(f'@keyframes {k}{{to{{transform:translateX({w}px)}}}}.{k}{{animation-name:{k}}}' for k, w in sorted(found))
    if found:
        css += '@media (prefers-reduced-motion:reduce){' + ','.join(f'.{k}' for k, _ in sorted(found)) + '{animation:none}}'
    return html.replace('</head>', f'<style>{css}</style></head>', 1)
page = _own_keyframes(page)
