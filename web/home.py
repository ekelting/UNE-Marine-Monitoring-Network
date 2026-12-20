"""
home.py — builds the network home page (site/index.html) in the Coastal modern design.

The page is static HTML; every live number on it (the headline box, the trip-check pill, the
reading pill on each station photo) is filled in the visitor's browser from each station's
data/latest.json, so it is always current even between hourly builds.
Usage: python web/home.py --out site
"""
import argparse
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'shared'))
import theme  # noqa: E402

# the six places on the home page, with the reading chosen for each photo's pill
PLACES = [('camp-ellis', 'camp-ellis', 'hs_m', 'wave height', 'len', 'Spotter wave buoy about a mile off the beach'),
          ('wood-island', 'wood-island', 'water_temp_c', 'water', 'temp', 'Water quality at the mouth of Saco Bay'),
          ('jordan-point', 'jordan-point', 'sal_psu', 'salinity', 'psu', 'Water quality in the Saco River estuary'),
          ('ram-island', 'ram-island', 'wind_ms', 'wind', 'wind', 'Weather on the island, and the wave radar'),
          ('une-363-woods', 'une-363-woods', 'air_temp_c', 'air', 'temp', 'Weather and soil in the woods'),
          ('biddeford-pool', 'biddeford-pool-marsh', 'water_level_m', 'marsh level', 'len', 'Waves off the Pool, the marsh and Great Pond')]

INSTR = [('wave', 'Wave buoy'), ('wq', 'Water-quality buoy'), ('wx', 'Weather station'), ('marsh', 'Marsh &amp; pond station'), ('radar', 'Wave radar')]


def card(slug, src, key, lbl, kind, detail):
    b = next((x for x in theme.buoys() if x['slug'] == slug), {'slug': slug, 'name': slug})
    c = theme.station_card(b, './', detail)
    return re.sub(r'data-live="[^"]*" data-lbl="[^"]*"', f'data-live="{src}|{key}|{kind}|./" data-lbl="{lbl}"', c, count=1)


def hero_map():
    svg = open(os.path.join(HERE, 'img', 'hero-map.svg'), encoding='utf-8').read()
    svg = svg.replace(' xmlns="http://www.w3.org/2000/svg"', '', 1)
    svg = svg.replace('style="position:absolute;inset:0;width:100%;height:100%"', 'id="heromap" preserveAspectRatio="xMidYMid slice"', 1)
    svg = svg.replace('aria-label="Map of the Saco Bay coastline with each instrument marked and its latest reading"',
                      'aria-label="Map of the Saco Bay coastline with each instrument marked. Select one to open its page."')
    names = {b['name']: b['slug'] for b in theme.buoys()}
    names['Ram Island'] = 'ram-island'
    for name, slug in sorted(names.items(), key=lambda x: -len(x[0])):
        pat = re.compile(r'(<g><rect[^>]*/><text[^>]*>' + re.escape(html.escape(name)) + r'</text></g><g transform="translate\([^)]*\)">'
                         r'<circle[^>]*/><g transform="translate\(-12 -12\)">.*?</g></g>)', re.S)
        svg = pat.sub(lambda m: f'<a href="./{slug}/" class="mk">{m.group(1)}</a>', svg, count=1)
    return svg


def build(out):
    stations = ''.join(card(*p) for p in PLACES)
    kinds_order = ['wave', 'radar', 'wq', 'wx', 'marsh', 'pond']
    every = ''.join(f'<a class="ichip" href="./{b["slug"]}/">{theme.ring(theme.KIND_OF[b["slug"]], 26)}<span>{html.escape(b["name"])}</span></a>'
                    for b in sorted(theme.buoys(), key=lambda b: kinds_order.index(theme.KIND_OF.get(b['slug'], 'wave'))))
    instr = ''
    for k, nm in INSTR:
        svg = open(os.path.join(HERE, 'img', f'instr-{k}.svg'), encoding='utf-8').read().replace(' xmlns="http://www.w3.org/2000/svg"', '', 1)
        svg = svg.replace('width="220" height="314"', 'width="100%"', 1)
        instr += f'<figure><div class="ic">{svg}</div></figure>'
    page = f"""<!doctype html>
<html lang="en"><head>{theme.head('UNE Marine Monitoring Network · Saco Bay, live',
                                   'Live waves, weather and water quality from University of New England instruments in Saco Bay and southern Maine.')}
<link rel="stylesheet" href="./theme.css">
<script src="./tripcheck.js"></script>
<style>
.hero{{position:relative;height:clamp(560px,50vw,720px);overflow:hidden;background:#E9F2F0}}
#heromap{{position:absolute;inset:0;width:100%;height:100%;display:block}}
#heromap a.mk{{cursor:pointer}}#heromap a.mk:hover circle,#heromap a.mk:focus circle{{stroke-width:6}}
.hbox{{position:absolute;left:clamp(16px,3.4vw,48px);top:48px;width:min(600px,calc(100% - 32px));background:rgba(247,247,242,.92);padding:24px 26px}}
.hbox .kick{{font-weight:700;font-size:15px;letter-spacing:.2em;color:var(--live,#1F7A8C);text-transform:uppercase}}
.hbox h1{{margin:10px 0 18px;font-weight:800;font-size:clamp(44px,5.1vw,74px);line-height:.98;letter-spacing:-.02em;color:var(--ink)}}
.hbox h1 span{{display:block;white-space:nowrap}}
.hcells{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}}
.hcell{{padding:14px 16px;border-top:3px solid #525D63;min-width:0}}
.hcell .v{{font-weight:800;font-size:clamp(30px,3vw,44px);line-height:1;color:var(--ink);white-space:nowrap}}
.hcell .l{{font-weight:700;font-size:13px;letter-spacing:.1em;color:#525D63;margin-top:6px;text-transform:uppercase}}
.hcell a{{text-decoration:none}}
.trip{{display:inline-block;font-weight:800;font-size:clamp(20px,2vw,28px);line-height:1;color:var(--ink);background:#D9DEE0;padding:7px 14px 9px;border-radius:999px;white-space:nowrap;margin-top:4px}}
.trip.l0{{background:#2FB67C}}.trip.l1{{background:#FFC145}}.trip.l2{{background:#FF6B57}}
.stband{{background:var(--deep);color:var(--paper);padding-top:64px;padding-bottom:64px}}
.everyrow{{margin-top:30px;display:flex;flex-wrap:wrap;gap:8px 10px;align-items:center}}
.everyrow .t{{font-weight:700;font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:#B9C7CE;margin-right:6px}}
.ichip{{display:inline-flex;align-items:center;gap:7px;background:rgba(247,247,242,.12);color:var(--paper);text-decoration:none;border-radius:999px;padding:4px 14px 4px 4px;font-weight:600;font-size:15px}}
.ichip:hover{{background:rgba(247,247,242,.22);opacity:1}}
.meet{{padding-top:64px;padding-bottom:72px}}
.meet h2{{margin:0;font-weight:800;font-size:clamp(36px,3.9vw,56px);letter-spacing:-.02em;line-height:1}}
.instr{{margin-top:32px;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:20px;align-items:start}}
.instr figure{{margin:0}}.instr .ic{{border-radius:12px;overflow:hidden;box-shadow:0 6px 18px rgba(11,60,79,.16)}}.instr svg{{display:block;height:auto}}
@media (max-width:1000px){{.instr{{grid-template-columns:repeat(3,minmax(0,1fr))}}}}
.duo{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}}
.duo a{{color:var(--ink);padding:52px clamp(16px,3.4vw,48px);text-decoration:none;min-height:250px;display:flex;flex-direction:column;justify-content:center;align-items:flex-start}}
.duo a:hover{{opacity:.92}}
.duo .k{{font-weight:700;letter-spacing:.14em;font-size:15px}}
.duo .h{{font-weight:800;font-size:clamp(30px,3.1vw,50px);white-space:nowrap;line-height:1.05;margin:16px 0 4px}}
.duo .s{{font-size:18px;margin-top:10px}}
@media (max-width:760px){{
 .hero{{height:auto;background:transparent}}
 #heromap{{position:relative;height:360px}}
 .hbox{{position:relative;left:auto;top:auto;width:auto;margin:0;padding:20px 16px;background:var(--paper)}}
 .duo{{grid-template-columns:1fr}}.duo a{{min-height:0;padding:40px 16px}}.duo .h{{white-space:normal}}
}}
</style></head>
<body>
<a class="skip" href="#main">Skip to the content</a>
{theme.header('./')}
<main id="main">
<section class="hero" aria-label="Saco Bay right now">
{hero_map()}
<div class="hbox">
 <div class="kick" id="kick">Saco Bay · Live</div>
 <h1 id="headline"><span>Saco Bay,</span><span>right now.</span></h1>
 <div class="hcells">
  <div class="hcell"><div class="v" id="h-water">—</div><div class="l">Water</div></div>
  <div class="hcell"><div class="v" id="h-waves">—</div><div class="l" id="h-waves-l">Waves</div></div>
  <div class="hcell"><div class="v" id="h-wind">—</div><div class="l" id="h-wind-l">Wind</div></div>
  <div class="hcell"><a href="./trip-check/"><span class="trip" id="h-trip">Checking…</span><div class="l">NOAA alerts · trip check →</div></a></div>
 </div>
</div>
</section>

<section class="stband pad" id="stations"><div class="inner">
 <div class="bandhead"><h2>The stations</h2><span class="sub" style="color:#B9C7CE">Six places around Saco Bay, twelve instruments</span></div>
 <div class="car"><div class="cards3">{stations}</div><div class="carnav"><button class="p" aria-label="Previous station">‹</button><span class="cd"></span><button class="n" aria-label="Next station">›</button></div></div>
 <div class="everyrow"><span class="t">Every instrument</span>{every}</div>
</div></section>

<section class="meet dots pad"><div class="inner">
 <div style="display:flex;align-items:baseline;gap:18px;flex-wrap:wrap"><h2>Meet the instruments</h2><span style="font-size:18px;opacity:.85">What each one is, and what it measures</span></div>
 <div class="car"><div class="instr">{instr}</div><div class="carnav"><button class="p" aria-label="Previous instrument">‹</button><span class="cd"></span><button class="n" aria-label="Next instrument">›</button></div></div>
</div></section>

<section class="duo">
 <a href="./saco-bay/" style="background:#98D6E7"><span class="k">SACO BAY, EXPLAINED</span><span class="h">How fast is the sea rising?</span><span class="s">Seven questions about our coast →</span></a>
 <a href="./analysis/" style="background:#FFC145"><span class="k">DATA ANALYSES</span><span class="h">Where's the sand going?</span><span class="s">Twenty-plus short analyses →</span></a>
</section>
</main>
{theme.footer('<span id="foot"></span>')}
<script src="./theme.js"></script>
<script>
{HOME_JS}
</script>
</body></html>
"""
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8') as fh:
        fh.write(page)


HOME_JS = r"""
(function(){
  const fin=v=>v!==null&&v!==undefined&&isFinite(v);
  let si=false; try{ si=(localStorage.getItem('une-units')==='metric'); }catch(e){}
  const COMP=['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];
  const compass=d=>fin(d)?COMP[Math.round(((d%360)+360)%360/22.5)%16]:'';
  const D={}, slugs=['camp-ellis','biddeford-pool','wood-island','jordan-point','ferry-beach','goose-rocks-beach','ram-island','une-363-woods'];
  const fresh=(d,h)=>d&&Date.now()-Date.parse(d.last_obs)<h*36e5;
  const get=s=>fetch('./'+s+'/data/latest.json?t='+Math.floor(Date.now()/300000),{cache:'no-store'}).then(r=>r.ok?r.json():null).then(j=>{D[s]=j;}).catch(()=>{});
  // the narrow-screen crop of the map keeps the instruments in view
  const map=document.getElementById('heromap');
  const fit=()=>{ if(!map) return; map.setAttribute('viewBox', innerWidth<=760 ? '610 50 700 590' : '0 0 1440 720'); };
  fit(); addEventListener('resize',fit);
  Promise.all(slugs.map(get)).then(()=>{
    let newest=0;
    const pick=(list,key,h=6)=>{ for(const s of list){ const d=D[s]; if(fresh(d,h)&&d.now&&fin(d.now[key])){ newest=Math.max(newest,Date.parse(d.last_obs)); return [d.now,s]; } } return [null,null]; };
    const [w]=pick(['wood-island','jordan-point','ferry-beach','goose-rocks-beach','camp-ellis'],'water_temp_c');
    const [v]=pick(['camp-ellis','biddeford-pool'],'hs_m');
    let [wd,ws]=pick(['ram-island','une-363-woods'],'wind_ms'); let est=false;
    if(!wd){ [wd,ws]=pick(['camp-ellis','biddeford-pool'],'wind_ms'); est=!!wd; }
    const $=id=>document.getElementById(id);
    let seas='', water='';
    if(w){ const f=w.water_temp_c*9/5+32; $('h-water').textContent= si? w.water_temp_c.toFixed(1)+'°C' : f.toFixed(0)+'°F';
      water = f<45?'Cold water.':f<55?'Chilly water.':f<65?'Cool water.':f<72?'Mild water.':'Warm water.'; }
    if(v){ const ft=v.hs_m*3.28084; $('h-waves').textContent= si? v.hs_m.toFixed(1)+' m' : ft.toFixed(1)+' ft';
      $('h-waves-l').textContent='Waves'+(fin(v.tp_s)?' · '+v.tp_s.toFixed(0)+' s':'')+(v.wave_dir?' · from '+v.wave_dir:'');
      seas = ft<1.5?'Calm seas.':ft<3?'Gentle seas.':ft<5?'Choppy seas.':'Rough seas.'; }
    if(wd){ $('h-wind').textContent= si? wd.wind_ms.toFixed(1)+' m/s' : (wd.wind_ms*2.23694).toFixed(0)+' mph';
      $('h-wind-l').textContent='Wind'+(fin(wd.wind_dir)?' · '+compass(wd.wind_dir):'')+(est?' · estimated':''); }
    if(seas||water){ $('headline').innerHTML=(seas?'<span>'+seas+'</span>':'')+(water?'<span>'+water+'</span>':''); }
    if(newest) $('kick').textContent='Saco Bay · Live · '+new Date(newest).toLocaleTimeString([], {hour:'numeric', minute:'2-digit'});
    trip();
  });
  async function trip(){
    const el=document.getElementById('h-trip'); if(!window.TC){ el.textContent='Trip check'; return; }
    let alerts=[], alertErr=false, ndbc=null, tides=null;
    await Promise.all([TC.fetchAlerts().then(a=>alerts=a).catch(()=>alertErr=true),
      TC.fetchTides().then(t=>tides=t).catch(()=>{}),
      fetch('./ndbc-44007.json?t='+Math.floor(Date.now()/600000)).then(r=>r.ok?r.json():null).then(j=>ndbc=j).catch(()=>{})]);
    const {inp}=TC.liveInputs({local:D['camp-ellis'], wind:D['ram-island'], ndbc, alerts, tides});
    const res=TC.rate(inp); let lvl=Math.max(res.bands[0].lvl, res.bands[1].lvl);
    if(alertErr && lvl<1) lvl=1;
    el.className='trip l'+lvl; el.textContent=['All clear',"Captain's call",'Stay ashore'][lvl];
    el.title = alertErr ? 'NOAA alerts could not be checked' : res.bands[0].why.join('; ');
  }
})();
"""


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, '..', 'site'))
    build(ap.parse_args().out)
