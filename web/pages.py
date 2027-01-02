"""About, Teach with it, and Compare the stations pages."""
import html
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'shared'))
import theme  # noqa: E402

CSS = """
.pg{max-width:1100px;margin:0 auto;padding:44px clamp(16px,3vw,40px) 64px}
.pg .kick{font-weight:700;font-size:13px;letter-spacing:.18em;text-transform:uppercase;color:var(--deep)}
.pg h1{margin:8px 0 10px;font-weight:800;font-size:clamp(32px,3.4vw,48px);line-height:1.02;letter-spacing:-.02em}
.pg .lede{font-size:18px;line-height:1.5;max-width:760px;color:#3A3F42;margin:0 0 30px}
.pg h2{font-weight:800;font-size:24px;letter-spacing:-.01em;margin:38px 0 12px}
.pg p{max-width:760px}
.cards2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.cards3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
@media (max-width:860px){.cards2,.cards3{grid-template-columns:1fr}}
.box{background:#fff;border-radius:14px;padding:20px 22px;box-shadow:0 1px 0 #E3E2DC}
.box.person{position:relative;padding-right:96px}.pp{position:absolute;top:16px;right:16px;width:64px;height:64px;border-radius:50%;overflow:hidden;background:#DDF0F1;display:grid;place-items:center;box-shadow:0 0 0 3px #fff,0 0 0 4.5px #8ECFD2;text-decoration:none}
.pp img{width:100%;height:100%;object-fit:cover;grid-area:1/1;position:relative;z-index:1}.pp span{grid-area:1/1;font-weight:800;color:#00717A;font-size:20px}
.box h3{margin:0 0 6px;font-size:18px;font-weight:800}
.box .k{font-weight:700;font-size:11.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--deep);margin-bottom:6px}
.box p{margin:0 0 8px;font-size:15px;line-height:1.5}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}.tags span{background:#EEF4F4;border-radius:999px;padding:3px 10px;font-size:12.5px;font-weight:600}
.dl{display:flex;flex-wrap:wrap;gap:8px 16px;font-weight:700;font-size:14px;margin-top:8px}.dl a{color:var(--deep);text-decoration:none}
.list{columns:2;column-gap:32px;font-size:15px;line-height:1.6;padding-left:18px}@media (max-width:700px){.list{columns:1}}
.note{font-size:13.5px;color:#5B6B73}
/* compare */
.cmp .row{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}
.cmp .lab{font-weight:700;font-size:13px;letter-spacing:.1em;text-transform:uppercase;color:#525D63;width:96px}
.cmp button{font:600 14px Figtree,system-ui,sans-serif;border:1.5px solid #CFCCC4;background:#fff;color:var(--ink);border-radius:999px;padding:6px 14px;cursor:pointer}
.cmp button[aria-pressed=true]{background:var(--ink);border-color:var(--ink);color:#fff}
.cmp button.st[aria-pressed=true]{background:#fff;color:var(--ink);border-color:var(--c);box-shadow:inset 0 0 0 1.5px var(--c)}
.cmp button.st[aria-pressed=true]::before{content:'';display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--c);margin-right:7px}
.cmp button:disabled{opacity:.35;cursor:default}
#cmpchart{height:440px;margin-top:14px;background:#fff;border-radius:14px}
.sum{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:14px}@media (max-width:860px){.sum{grid-template-columns:repeat(2,minmax(0,1fr))}}
.sum div{background:#fff;border-radius:12px;padding:12px 14px}.sum small{display:block;font-size:12px;color:#5B6B73}.sum b{font-size:18px}
"""


def page(slug, title, desc, active, body, extra_head=''):
    return (f'<!doctype html>\n<html lang="en"><head>{theme.head(title + " · UNE Marine Monitoring Network", desc)}'
            f'<link rel="stylesheet" href="../theme.css"><style>{CSS}</style>{extra_head}</head><body>'
            f'<a class="skip" href="#main">Skip to content</a>{theme.header("../", active)}<main id="main">{body}</main>{theme.footer()}'
            f'<script src="../theme.js"></script></body></html>')


FUNDERS = ['University of New England (Office of Research and Innovation and the College of Arts and Sciences Dean’s Office)',
           'Maine Space Grant Consortium (NASA)', 'Maine EPSCoR and the National Science Foundation (Maine-SMART)',
           'NERACOOS (Northeastern Regional Association of Coastal Ocean Observing Systems)', 'Maine Outdoor Heritage Fund',
           'Maine Natural Resource Conservation Program', 'Maine Coastal and Marine Climate Fund (Broad Reach Foundation)',
           'Maine Lighthouse Trust (funded by Maine’s lighthouse license plate)', 'Donors']
PARTNERS = ['Biddeford Pool Conservation Trust', 'Student Drifters', 'SOS Saco Bay (Save Our Shores Saco Bay)', 'City of Biddeford',
            'City of Saco', 'Town of Old Orchard Beach', 'York County Emergency Management Agency']


def about():
    li = lambda xs: ''.join(f'<li>{html.escape(x)}</li>' for x in xs)
    body = f"""<div class="pg">
<div class="kick">About</div>
<h1>Current Analysis: Saco Bay</h1>
<p class="lede">What thirteen instruments around Saco Bay are telling us, written for students, scientists, and anyone curious about the coast. The data come from the University of New England's Marine and Environmental Monitoring program; the analyses and this site are by Dr. Emily Kelting.</p>
<div class="cards2">
<div class="box"><div class="k">This site</div><h3>Patterns, events, and analyses</h3><p>Each station page shows a typical day, the patterns through the seasons, the big events and why they happened, and the full record. The analyses put the stations together with more than a century of NOAA and USGS records.</p></div>
<div class="box"><div class="k">The network’s site</div><h3>Every live reading</h3><p>The UNE Marine and Environmental Monitoring site has the full live portal: every sensor, webcams, the close-up instrument map, and 3D models.</p><div class="dl"><a href="{theme.LIVE_URL}">data.iceandclimate.org ↗</a></div></div>
</div>
<h2>People</h2>
<div class="cards3">
<div class="box person"><a class="pp" href="https://www.une.edu/people/will-kochtitzky" title="Will Kochtitzky’s UNE profile"><img src="../img/people/kochtitzky.jpg" alt="Dr. Will Kochtitzky" loading="lazy" onerror="this.remove()"><span>WK</span></a><div class="k">Monitoring network</div><h3>Dr. Will Kochtitzky</h3><p>School of Marine and Environmental Programs, University of New England. The stations, sensors, and data archive.</p><div class="dl"><a href="mailto:wkochtitzky@une.edu">wkochtitzky@une.edu</a></div></div>
<div class="box person"><a class="pp" href="https://www.une.edu/people/patricia-thibodeau" title="Tricia Thibodeau’s UNE profile"><img src="../img/people/thibodeau.jpg" alt="Dr. Tricia Thibodeau" loading="lazy" onerror="this.remove()"><span>TT</span></a><div class="k">The Fathom buoy</div><h3>Dr. Tricia Thibodeau</h3><p>School of Marine and Environmental Programs, University of New England. The plankton and acoustic receiver buoy off Camp Ellis.</p><div class="dl"><a href="mailto:pthibodeau1@une.edu">pthibodeau1@une.edu</a></div></div>
<div class="box person"><a class="pp" href="https://www.une.edu/people/emily-kelting" title="Emily Kelting’s UNE profile"><img src="../img/people/kelting.jpg" alt="Dr. Emily Kelting" loading="lazy" onerror="this.remove()"><span>EK</span></a><div class="k">Analysis and website</div><h3>Dr. Emily Kelting</h3><p>School of Mathematics and Data Science, University of New England. The analyses, the station pages, and this website.</p><div class="dl"><a href="mailto:ekelting@une.edu">ekelting@une.edu</a></div></div>
</div>
<h2>Where the data come from</h2>
<p>UNE instruments report through Sofar (wave buoys), CUMULUS (water-quality buoys and the wave radar), and LI-COR Cloud (weather, marsh, and pond stations). Outside records come from NOAA (Portland tide gauge, buoy 44007, tide predictions), USGS (river flow and the Camp Ellis tide gauge), and the National Weather Service. Pages update every hour. The complete daily archive, with notes on every sensor, is in the network’s <a href="https://une.app.box.com/s/6gm2pq078kwrdsxzy94zenltzu4gppmy">Box folder</a>.</p>
<h2>Using these data</h2>
<p>Please credit the <b>University of New England Marine and Environmental Monitoring program</b>. Every station page has CSV downloads, and a Google Sheets formula to pull the daily file straight into a spreadsheet.</p>
<p>Times are Eastern (EST/EDT). The full record from every station is in <a href="https://une.box.com/s/6gm2pq078kwrdsxzy94zenltzu4gppmy">our Box folder</a>, and archived with a DOI on <a href="https://doi.org/10.5281/zenodo.25543061">Zenodo</a> for citing.</p>
<h2>Funders</h2><ul class="list">{li(FUNDERS)}</ul>
<h2>Partners</h2><ul class="list">{li(PARTNERS)}</ul>
</div>"""
    return page('about', 'About', 'About Current Analysis: Saco Bay: who runs it, where the data come from, and how to credit them.', 'about', body)


ACTS = [
    ('Intro statistics', 'Is the island milder than the woods?',
     'Ram Island sits in the bay; the 363 Acre Woods station is three miles inland. Compare a year of daily low temperatures at the two, day by day.',
     ['paired differences', 'confidence intervals', 'seasons'], [('Ram Island daily', '../ram-island/data/daily.csv'), ('363 Acre Woods daily', '../une-363-woods/data/daily.csv')]),
    ('Trigonometry and calculus', 'How fast does the tide fill the marsh?',
     'Fit a sine curve to a week of the Biddeford Pool marsh water level, find the tide’s period, and use the derivative to find when the water rises fastest.',
     ['periodic functions', 'curve fitting', 'rates of change'], [('Biddeford Pool marsh hourly', '../biddeford-pool-marsh/data/hourly.csv')]),
    ('Marine science', 'Does the Saco River reach the beaches?',
     'Compare salinity at Jordan Point, Wood Island, and Old Orchard Beach. Which buoys freshen after heavy rain, and how many days later?',
     ['correlation', 'lag', 'estuaries'], [('Jordan Point daily', '../jordan-point/data/daily.csv'), ('Wood Island daily', '../wood-island/data/daily.csv'), ('Old Orchard Beach daily', '../old-orchard-beach/data/daily.csv')]),
    ('Probability', 'How big is a big storm?',
     'Use the Camp Ellis wave buoy’s storms to describe how often waves reach 5, 8, or 10 ft, and what a “once a year” storm looks like.',
     ['distributions', 'exceedance', 'extremes'], [('Camp Ellis daily', '../camp-ellis/data/daily.csv'), ('Camp Ellis storms', '../camp-ellis/data/storms.csv')]),
    ('Ecology', 'When do the vernal pools dry out?',
     'Follow the depth and temperature of vernal pools 23 and 24 in the 363 Acre Woods through the seasons, alongside rain at the same station.',
     ['water budgets', 'amphibian habitat', 'time series'], [('363 Acre Woods daily', '../une-363-woods/data/daily.csv')]),
    ('Data science', 'Clean a real sensor record',
     'Find the gaps, spikes, and drifting sensors in a month of raw water-quality readings, and decide what to keep.',
     ['quality control', 'outliers', 'reproducibility'], [('Wood Island readings', '../wood-island/data/readings.csv')]),
]


def teach():
    cards = ''
    for lvl, q, d, tags, files in ACTS:
        cards += (f'<div class="box"><div class="k">{lvl}</div><h3>{q}</h3><p>{d}</p>'
                  f'<div class="tags">{"".join(f"<span>{t}</span>" for t in tags)}</div>'
                  f'<div class="dl">{"".join(f"<a href={chr(34)}{h}{chr(34)} download>{n} ↓</a>" for n, h in files)}</div>'
                  f'<p class="note" style="margin-top:10px">Worked answer and a class handout coming soon.</p></div>')
    body = f"""<div class="pg">
<div class="kick">Teach with it</div>
<h1>Class activities with real Saco Bay data</h1>
<p class="lede">Each activity is a question, a data file that updates every hour, and the skills it practises: from intro statistics to marine science labs. Units in the files are metric; every file has a date column and works in Excel, Google Sheets, R, or Python.</p>
<div class="cards2">{cards}</div>
<h2>Using a file in Google Sheets</h2>
<p>Paste this into a cell to pull a station’s daily file straight in, and it refreshes on its own: <code>=IMPORTDATA("https://ekelting.github.io/UNE-Marine-Monitoring-Network/ram-island/data/daily.csv")</code></p>
</div>"""
    return page('teach', 'Teach with it', 'Class activities that use live UNE monitoring data from Saco Bay, Maine.', 'teach', body)


# measure → (label, unit kind, [(slug, name, column)])
MEASURES = {
    'wt': ('Water temperature', 'temp', [('wood-island', 'Wood Island', 'temp_c_mean'), ('old-orchard-beach', 'Old Orchard Beach', 'temp_c_mean'),
                                       ('jordan-point', 'Jordan Point', 'temp_c_mean'), ('goose-rocks-beach', 'Goose Rocks Beach', 'temp_c_mean'),
                                       ('biddeford-pool-marsh', 'Biddeford Pool marsh', 'water_temp_c_mean'), ('old-orchard-beach-marsh', 'Old Orchard Beach marsh (tide gate)', 'wt1_c_mean'),
                                       ('great-pond', 'Great Pond', 'water_temp_c_mean')]),
    'sal': ('Salinity', 'psu', [('wood-island', 'Wood Island', 'sal_psu_mean'), ('old-orchard-beach', 'Old Orchard Beach', 'sal_psu_mean'),
                               ('jordan-point', 'Jordan Point', 'sal_psu_mean'), ('goose-rocks-beach', 'Goose Rocks Beach', 'sal_psu_mean'),
                               ('old-orchard-beach-marsh', 'Old Orchard Beach marsh (tide gate)', 'sala_psu_mean'),
                               ('old-orchard-beach-marsh#b', 'Old Orchard Beach marsh (Tunis Ave)', 'salb_psu_mean'), ('great-pond', 'Great Pond', 'sal_psu_mean')]),
    'air': ('Air temperature', 'temp', [('ram-island', 'Ram Island', 'air_temp_c_mean'), ('une-363-woods', '363 Acre Woods', 'air_temp_c_mean'),
                                       ('biddeford-pool-marsh', 'Biddeford Pool marsh', 'air_temp_c_mean')]),
    'do': ('Oxygen', 'mgl', [('wood-island', 'Wood Island', 'do_mgl_mean'), ('old-orchard-beach', 'Old Orchard Beach', 'do_mgl_mean'),
                            ('jordan-point', 'Jordan Point', 'do_mgl_mean'), ('goose-rocks-beach', 'Goose Rocks Beach', 'do_mgl_mean'),
                            ('great-pond', 'Great Pond', 'do_mgl_mean')]),
    'rain': ('Rain', 'rain', [('ram-island', 'Ram Island', 'rain_mm_total'), ('une-363-woods', '363 Acre Woods', 'rain_mm_total'),
                             ('great-pond', 'Great Pond', 'rain_mm_total'), ('old-orchard-beach-marsh', 'Old Orchard Beach marsh', 'rain_mm_total')]),
    'wave': ('Wave height', 'len', [('camp-ellis', 'Camp Ellis', 'hs_mean'), ('biddeford-pool', 'Biddeford Pool', 'hs_mean'),
                                    ('camp-ellis-jetty-gauges', 'Jetty, west gauge (spring 2026)', 'west_hs_mean'),
                                    ('camp-ellis-jetty-gauges#e', 'Jetty, east gauge (spring 2026)', 'east_hs_mean')]),
}
COLORS = {'wood-island': '#F26649', 'old-orchard-beach': '#0096D6', 'jordan-point': '#163E70', 'goose-rocks-beach': '#F79026',
          'biddeford-pool-marsh': '#2E9B80', 'great-pond': '#675894', 'ram-island': '#0097A0', 'une-363-woods': '#6A9F2A',
          'camp-ellis': '#FFC425', 'biddeford-pool': '#B04530', 'old-orchard-beach-marsh': '#1F6E5B', 'old-orchard-beach-marsh#b': '#8CC9B6',
          'camp-ellis-jetty-gauges': '#B8417A', 'camp-ellis-jetty-gauges#e': '#8E2F5D'}


def compare():
    import json
    meas = ''.join(f'<button data-m="{k}" aria-pressed="{str(k == "wt").lower()}">{v[0]}</button>' for k, v in MEASURES.items())
    body = """<div class="pg cmp">
<div class="kick">Analyses</div>
<h1>Compare the stations</h1>
<p class="lede">Pick a measurement and the stations to put side by side. Each line is the daily average.</p>
<div class="row"><span class="lab">Measure</span>""" + meas + """</div>
<div class="row"><span class="lab">Stations</span><span id="sts" style="display:contents"></span></div>
<div class="row"><span class="lab">Period</span><button data-p="90" aria-pressed="true">Last 90 days</button><button data-p="365" aria-pressed="false">Last year</button><button data-p="0" aria-pressed="false">Everything</button>
<span style="margin-left:auto" class="note">Units: <button id="ut" style="padding:4px 10px">°F · ft</button></span></div>
<div id="cmpchart"></div>
<div class="sum" id="sum"></div>
<p class="note" style="margin-top:14px">Daily averages from each station’s own data file. Days with no readings are gaps.</p>
<!--xp:compare-->
</div>"""
    js = """<script src="https://cdn.jsdelivr.net/npm/plotly.js-dist-min@4.1.1/plotly.min.js"></script><script>
(function(){
const M=%s, C=%s;
let m='wt', period=90, on={}, cache={};
const metric=()=>{try{return localStorage.getItem('une-units')==='metric'}catch(e){return false}};
const conv={temp:[v=>v*9/5+32,'°F','°C'],len:[v=>v*3.28084,'ft','m'],rain:[v=>v/25.4,'in','mm'],psu:[v=>v,'PSU','PSU'],mgl:[v=>v,'mg/L','mg/L']};
const U=k=>{const c=conv[k];return metric()?[v=>v,c[2]]:[c[0],c[1]]};
function setUT(){document.getElementById('ut').textContent=metric()?'°C · m':'°F · ft'}
async function load(slug){ if(cache[slug]) return cache[slug];
  const t=await fetch('../'+slug+'/data/daily.csv').then(r=>r.ok?r.text():'').catch(()=>''); const L=t.trim().split('\\n'); const h=(L.shift()||'').split(',');
  cache[slug]={h, rows:L.map(l=>l.split(','))}; return cache[slug]; }
function pills(){ const box=document.getElementById('sts'); box.innerHTML='';
  M[m][2].slice().sort((a,b)=>a[1].localeCompare(b[1])).forEach(([s,n])=>{ if(!(s in on)) on[s]=true; const b=document.createElement('button'); b.className='st'; b.style.setProperty('--c',C[s]);
    b.textContent=n; b.setAttribute('aria-pressed',on[s]); b.onclick=()=>{on[s]=!on[s]; b.setAttribute('aria-pressed',on[s]); draw()}; box.appendChild(b) }) }
async function draw(){ const [f,unit]=U(M[m][1]); const traces=[], stats=[]; const cut=period?new Date(Date.now()-period*864e5):null;
  for(const [s,n,col] of M[m][2]){ if(!on[s]) continue; const d=await load(s.split('#')[0]); const i=d.h.indexOf(col); if(i<0) continue;
    const x=[],y=[]; d.rows.forEach(r=>{const v=parseFloat(r[i]); const dt=new Date(r[0]+'T12:00'); if(cut&&dt<cut) return; x.push(r[0]); y.push(isFinite(v)?f(v):null)});
    traces.push({x,y,name:n,mode:'lines',line:{color:C[s],width:2},connectgaps:false,hovertemplate:'%%{y:.1f} '+unit+'<extra>'+n+'</extra>'});
    const ok=y.filter(v=>v!=null); if(ok.length){const mean=ok.reduce((a,b)=>a+b,0)/ok.length; const sd=Math.sqrt(ok.reduce((a,b)=>a+(b-mean)**2,0)/ok.length);
      stats.push({n,mean,sd,max:Math.max(...ok),min:Math.min(...ok)})} }
  Plotly.react('cmpchart',traces,{margin:{l:56,r:16,t:16,b:40},font:{family:'Figtree,system-ui,sans-serif',size:13},paper_bgcolor:'#fff',plot_bgcolor:'#fff',
    yaxis:{title:{text:M[m][0]+' ('+unit+')'},gridcolor:'#E4E8E9',zeroline:false},xaxis:{gridcolor:'#F0F0EC'},legend:{orientation:'h',y:-0.15},hovermode:'x unified'},{displayModeBar:false,responsive:true});
  const by=(k,dir)=>stats.slice().sort((a,b)=>dir*(b[k]-a[k]))[0];
  const card=(t,s,v)=>s?`<div><small>${t}</small><b>${s.n}</b><small>${v}</small></div>`:'';
  document.getElementById('sum').innerHTML=stats.length?card('Highest average',by('mean',1),by('mean',1).mean.toFixed(1)+' '+unit)+card('Lowest average',by('mean',-1),by('mean',-1).mean.toFixed(1)+' '+unit)
    +card('Biggest swings',by('sd',1),'± '+by('sd',1).sd.toFixed(1)+' '+unit)+card('Steadiest',by('sd',-1),'± '+by('sd',-1).sd.toFixed(1)+' '+unit):''; }
document.querySelectorAll('[data-m]').forEach(b=>b.onclick=()=>{m=b.dataset.m; document.querySelectorAll('[data-m]').forEach(x=>x.setAttribute('aria-pressed',x===b)); pills(); draw()});
document.querySelectorAll('[data-p]').forEach(b=>b.onclick=()=>{period=+b.dataset.p; document.querySelectorAll('[data-p]').forEach(x=>x.setAttribute('aria-pressed',x===b)); draw()});
document.getElementById('ut').onclick=()=>{try{localStorage.setItem('une-units',metric()?'imperial':'metric')}catch(e){} setUT(); draw()};
setUT(); pills(); draw();
})();
</script>""" % (json.dumps(MEASURES), json.dumps(COLORS))
    return page('compare', 'Compare the stations', 'Compare temperature, salinity, oxygen, rain, and waves across UNE stations around Saco Bay.', 'analyses', body + js)


def build(out):
    for slug, fn in (('about', about), ('teach', teach), ('compare', compare)):
        os.makedirs(os.path.join(out, slug), exist_ok=True)
        open(os.path.join(out, slug, 'index.html'), 'w', encoding='utf-8').write(fn())


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'site'))
