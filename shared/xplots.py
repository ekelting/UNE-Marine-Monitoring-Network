"""
xplots.py — charts that follow the imperial/metric switch on any page, whatever that page's own chart code looks like.

A chart is a plain Plotly figure written in metric, with two extras the page script understands:
  C('temp', [..])   an array (or one number) that is converted when the switch changes
  '{u:temp}'        the unit's name inside any text;  '{v:len:0.6096:1:0}'  one converted number with its unit (decimals: metric, US)
box(id, fig, height) gives the HTML; JS goes on the page once. Charts are drawn when their tab first opens.
"""
import html
import json
import math

NAVY, BLUE, SKY, CORAL, ORANGE, GREEN, LEAF, PURPLE, TEAL, GOLD = '#163E70', '#0096D6', '#7DB7D2', '#F26649', '#F79026', '#2E9B80', '#6A9F2A', '#675894', '#0097A0', '#E0A100'


def num(v, d=3):
    return None if v is None or not math.isfinite(float(v)) else round(float(v), d)


def C(kind, v, d=3):
    return {'$c': kind, 'v': [num(x, d) for x in v] if hasattr(v, '__len__') else num(v, d)}


def L(v, d=3):
    return [num(x, d) for x in v]


def band(x, lo, hi, color, kind=None, **kw):
    """The shaded middle half behind a line."""
    f = (lambda a: C(kind, a)) if kind else L
    base = dict(type='scatter', mode='lines', line=dict(width=0), hoverinfo='skip', showlegend=False, **kw)
    return [dict(base, x=x, y=f(hi)), dict(base, x=x, y=f(lo), fill='tonexty', fillcolor=color)]


def box(cid, fig, height=340, phone=None, label=''):
    """fig = dict(data, layout); phone = layout settings that replace the usual ones on narrow screens; fig['map']=True puts the coast under a compass chart."""
    j = json.dumps(dict(fig, phone=phone or {}), separators=(',', ':'), allow_nan=False).replace('<', '\\u003c')
    return (f'<div id="{cid}" class="chart xp" style="height:{height}px;min-height:{height}px" role="img" aria-label="{html.escape(label)}"></div>'
            f'<script type="application/json" data-xp="{cid}">{j}</script>')


JS = r"""<script>
(function(){
  const K={temp:[c=>c*9/5+32,'°F','°C'],dtemp:[c=>c*9/5,'°F','°C'],speed:[v=>v*2.23694,'mph','m/s'],rain:[v=>v/25.4,'in','mm'],len:[v=>v*3.28084,'ft','m'],lenin:[v=>v*39.3701,'in','cm',v=>v*100],
    flow:[v=>v/0.0283168,'cfs','m³/s'],pres:[v=>v*0.02953,'inHg','hPa']};
  const metric=()=>{ try{ return localStorage.getItem('une-units')==='metric'; }catch(e){ return false; } };
  const cv=(k,v,m)=> v==null||typeof v!=='number' ? v : m ? (K[k][3]?K[k][3](v):v) : K[k][0](v);
  function res(o,m){
    if(typeof o==='string') return o.replace(/\{u:(\w+)\}/g,(_,k)=>m?K[k][2]:K[k][1]).replace(/\{v:(\w+):([-\d.]+):(\d):(\d)\}/g,(_,k,v,d,du)=>cv(k,+v,m).toFixed(m?+d:+du)+' '+(m?K[k][2]:K[k][1]));
    if(Array.isArray(o)) return o.map(x=>res(x,m));
    if(o&&typeof o==='object'){ if('$c' in o) return Array.isArray(o.v)? o.v.map(x=>cv(o.$c,x,m)) : cv(o.$c,o.v,m); const r={}; for(const k in o) r[k]=res(o[k],m); return r; }
    return o; }
  const isO=x=>x&&typeof x==='object'&&!Array.isArray(x);
  const merge=(a,b)=>{ const r=Object.assign({},a); for(const k in b) r[k]= isO(b[k])&&isO(a[k]) ? merge(a[k],b[k]) : b[k]; return r; };
  const AX={gridcolor:'#E7E9E8',linecolor:'#E7E9E8',zeroline:false,automargin:true};
  const BASE={font:{family:'Figtree,system-ui,sans-serif',size:13,color:'#4E5E66'},paper_bgcolor:'rgba(0,0,0,0)',plot_bgcolor:'rgba(0,0,0,0)',margin:{l:58,r:14,t:12,b:44},
    legend:{orientation:'h',x:0,y:1.02,yanchor:'bottom'},hoverlabel:{bgcolor:'#fff',bordercolor:'#C9C7BF',font:{family:'Figtree,system-ui,sans-serif',color:'#231F20'}}};
  function coast(el){ let svg=''; try{ svg=ROSEMAPS.rose; }catch(e){} const sp=el._fullLayout&&el._fullLayout.polar&&el._fullLayout.polar._subplot; if(!svg||!sp||!sp.radius) return;
    let b=el.querySelector(':scope > .rosemap'); if(!b){ b=document.createElement('div'); b.className='rosemap'; b.innerHTML=svg.replaceAll('rmc',el.id+'-rmc'); b.style.cssText='position:absolute;pointer-events:none;z-index:0'; el.style.position='relative'; el.prepend(b); }
    const r=sp.radius; Object.assign(b.style,{left:(sp.cx-r)+'px',top:(sp.cy-r)+'px',width:2*r+'px',height:2*r+'px'}); }
  const SPEC={}; document.querySelectorAll('script[data-xp]').forEach(s=>{ SPEC[s.dataset.xp]=JSON.parse(s.textContent); });
  function draw(el){ const s=SPEC[el.id]; if(!s||!window.Plotly) return; const m=metric(), f=res(s,m); let lay=merge(BASE,f.layout||{}); if(innerWidth<620) lay=merge(lay,f.phone||{});
    for(const k in lay) if(/^[xy]axis\d*$/.test(k)) lay[k]=merge(AX,lay[k]);
    el._w=el.clientWidth; const p=Plotly.react(el,f.data,Object.assign({height:el.clientHeight},lay),{displayModeBar:false,responsive:true});
    if(s.map&&!el._map){ el._map=1; Promise.resolve(p).then(()=>{ coast(el); el.on('plotly_afterplot',()=>coast(el)); }); } }
  const els=[...document.querySelectorAll('.xp')], ro=new ResizeObserver(L=>L.forEach(e=>{ const el=e.target; if(el.clientWidth>40 && !el._w) draw(el); else if(el._w && el.clientWidth>40 && Math.abs(el.clientWidth-el._w)>2){ el._w=el.clientWidth; Plotly.Plots.resize(el); } }));
  els.forEach(el=>ro.observe(el));
  document.addEventListener('click',e=>{ const b=e.target.closest&&e.target.closest('#u-si,#u-m,#u-us,#u-ft,#ut'); if(b) setTimeout(()=>{ els.forEach(el=>{ if(el._w) draw(el); }); window.dispatchEvent(new Event('xp-units')); },30); });
  window.XP={res,cv,K,metric,merge,BASE,AX};
})();
</script>"""
