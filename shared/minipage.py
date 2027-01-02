"""Shared pieces for the stand-alone instrument pages that have no older dashboard behind them (the Ram Island
seismometer and the Camp Ellis jetty wave gauges): the page shell, plus small inline-SVG charts in the site's style
(day-by-day calendar, month by month, line charts with unit-switching axis labels, a compass rose)."""
import html
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import theme  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'radar'))

CAL_CSS = """<style>
.wxq{margin:0 0 10px;font-size:14px;color:var(--ink2)}
.wxkey{display:flex;gap:10px;align-items:center;justify-content:center;width:fit-content;margin:0 auto 14px;padding:8px 16px;background:var(--paper,#F6F5F0);border:1px solid var(--line);border-radius:10px;font-size:12.5px;font-weight:600}
.wxkey .gr{display:inline-block;width:150px;height:8px;border-radius:4px}
.wxdays,.wxcal{display:grid;grid-template-columns:44px repeat(31,minmax(0,1fr));gap:3px;align-items:center}
.wxdays span{font-size:10.5px;color:var(--ink2);text-align:center}
.wxcal{margin-bottom:3px}.wxcal .m{font-size:13px;font-weight:700}
.wxcal .c{display:block;aspect-ratio:1;border-radius:4px;cursor:default}
.wxcal .c.x{background:transparent;border:1px dashed #D7DCDE}
@media (max-width:640px){.wxdays,.wxcal{grid-template-columns:30px repeat(31,minmax(0,1fr));gap:1.5px}.wxdays span{font-size:8px}.wxcal .m{font-size:11px}.wxcal .c{border-radius:2px}}
.chart-svg text{font-family:Figtree,system-ui,sans-serif}
.only-n{display:none!important}@media(max-width:640px){.only-w{display:none!important}.only-n{display:block!important}}
.stack{display:grid;gap:20px;align-content:start}
.qtbl .pl{display:inline-block}
@media(max-width:640px){svg.chart-svg[width]{overflow:visible}svg.chart-svg[width] text{font-size:24px}svg.chart-svg[width] polyline{stroke-width:4px}svg.chart-svg[width] text[transform]{display:none}}
.legend-row{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px;font-weight:600;margin:0 0 8px}
.legend-row i{display:inline-block;width:14px;height:4px;border-radius:2px;vertical-align:middle;margin-right:6px}
.stbl{width:100%;border-collapse:collapse;font-size:14px}
.stbl th{text-align:left;font-size:11.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--ink2);border-bottom:2px solid var(--line);padding:8px}
.stbl td{padding:9px 8px;border-bottom:1px solid var(--line)}
@media(max-width:640px){.qtbl thead{display:none}.qtbl,.qtbl tbody,.qtbl tr{display:block}.qtbl tr{padding:10px 2px;border-bottom:1px solid var(--line)}.qtbl td{display:flex;justify-content:space-between;gap:12px;padding:2px 0;border:0;text-align:right}.qtbl td::before{content:attr(data-l);color:var(--ink2);font-size:12.5px;text-align:left;flex:none}}
.rose-wrap{display:flex;gap:28px;align-items:center;flex-wrap:wrap}.rose-wrap svg{width:min(440px,100%)}.rose-side{flex:1;min-width:240px}
.rose-side p{margin:0 0 10px}
.tl{position:relative;height:30px;background:#EEF1EF;border-radius:6px;margin:6px 0 2px}
.tl i{position:absolute;top:0;bottom:0;border-radius:6px}
.tlrow{display:grid;grid-template-columns:110px minmax(0,1fr);gap:12px;align-items:center;font-size:13.5px;font-weight:700;margin-bottom:6px}
.tlax{display:grid;grid-template-columns:110px minmax(0,1fr);gap:12px;font-size:12px;color:var(--ink2)}
.tlax div{display:flex;justify-content:space-between}
</style>"""

TAB_JS = """
document.querySelectorAll('.tabset').forEach(function(t){
  var bs=t.querySelectorAll(':scope > .tabbar [role=tab]');
  function open(b, push){ bs.forEach(function(x){x.setAttribute('aria-selected', x===b)});
    t.querySelectorAll(':scope > .tabpanels > .tabpanel').forEach(function(p){p.classList.toggle('on', p.id===b.getAttribute('aria-controls'))});
    if(push){ try{ history.replaceState(null,'','#'+b.dataset.tab); }catch(e){} }
    setTimeout(function(){ window.dispatchEvent(new Event('resize')); }, 30); }
  bs.forEach(function(b){ b.addEventListener('click', function(){ open(b, true); }); });
  var h=(location.hash||'').slice(1); bs.forEach(function(b){ if(b.dataset.tab===h) open(b,false); });
});
"""


def uvs(v, conv, dm, du):
    """A unit-switching number for HTML (falls back to US units)."""
    if v is None or not np.isfinite(v):
        return '–'
    f = {'len': lambda x: x * 3.28084, 'speed': lambda x: x * 2.23694, 'dist': lambda x: x * 0.621371}[conv]
    unit = {'len': 'ft', 'speed': 'mph', 'dist': 'mi'}[conv]
    if conv == 'dist':     # km → mi (the page's unit switch knows lengths in meters, so distances use their own little span)
        return f'<span class="uvk" data-km="{v:.6g}">{f(v):,.0f} mi</span>'
    return theme.uv(v, conv, dm, du, f'{f(v):.{du}f} {unit}')


UNIT_KNOB_JS = """
(function(){ function set(m){ var si=document.getElementById('u-si'), us=document.getElementById('u-us'); if(!si||!us) return;
    si.setAttribute('aria-pressed', m); us.setAttribute('aria-pressed', !m);
    document.querySelectorAll('.segctl').forEach(function(g){ var on=g.querySelector('[aria-pressed=true]'), k=g.querySelector('.knob');
      if(on&&k){ k.style.left=on.offsetLeft+'px'; k.style.width=on.offsetWidth+'px'; } }); }
  var m=false; try{ m=localStorage.getItem('une-units')==='metric'; }catch(e){}
  set(m); addEventListener('load', function(){ set(m); });
  document.addEventListener('click', function(e){ var b=e.target.closest&&e.target.closest('#u-si,#u-us'); if(!b) return; m=(b.id==='u-si'); set(m); });
})();
"""


DIST_JS = """
(function(){ function paint(){ var m=false; try{ m=localStorage.getItem('une-units')==='metric'; }catch(e){}
  document.querySelectorAll('.uvk').forEach(function(el){ var k=+el.dataset.km; el.textContent = m ? Math.round(k).toLocaleString('en-US')+' km' : Math.round(k*0.621371).toLocaleString('en-US')+' mi'; }); }
  paint(); document.addEventListener('click',function(e){ if(e.target.closest&&e.target.closest('#u-si,#u-us')) setTimeout(paint,0); }); })();
"""


def tile(label, value_html, sub=''):
    return (f'<div class="tile"><div class="t-emoji"></div><div class="t-label">{label}</div>'
            f'<div class="t-value">{value_html}</div><div class="t-sub">{sub}</div></div>')


def page(slug, kind, title, desc, hero, data, about, base='../', extra_css='', extra_js='', mapdata=None, plotly_src=''):
    body = (theme.header(base) + f'<main id="main" style="{theme.kind_style(kind)}">' + hero + data + about
            + theme.nearby(slug, base) + '</main>' + theme.footer())
    import mapjs
    extra_css += mapjs.CSS if mapdata else ''
    extra_js += (SHARED_JS + (mapjs.JS.replace('%%MAPDATA%%', mapdata) + MAP_RUN_JS if mapdata else '') + (EVERY_JS if plotly_src else '')) if mapdata or plotly_src else ''
    return ('<!doctype html>\n<html lang="en" data-theme="light"><head>' + theme.head(title, desc) + (mapjs.HEAD if mapdata else '') + (f'<script src="{plotly_src}"></script>' if plotly_src else '')
            + '<style>' + theme.CSS + extra_css + '</style>' + CAL_CSS + '</head>\n<body>' + body
            + '<script>' + theme.JS + theme.UV_JS + TAB_JS + DIST_JS + UNIT_KNOB_JS + extra_js + '</script></body></html>')


def two_sizes(draw, label, wide=(960, 400), narrow=(440, 400)):
    """The same chart drawn twice, once wide and once in a phone's shape. draw(W, H) returns what goes inside the svg."""
    return ''.join(f'<svg class="chart-svg {c}" viewBox="0 0 {w} {h}" style="width:100%" role="img" aria-label="{html.escape(label)}">{draw(w, h)}</svg>' for c, (w, h) in (('only-w', wide), ('only-n', narrow)))


# ---------------- the standard overview and recent pieces, the same as on every other instrument page ----------------
def typical_panel(cards, lede='The last 30 days.', title='A typical day lately'):
    """cards: [(heading, sentence)] about an ordinary day; the extremes belong on the big events tab."""
    h = ''.join(f'<div class="card insight"><div class="i-emoji"></div><div><h4>{a}</h4><p>{b}</p></div></div>' for a, b in cards)
    return theme.panel(title, lede, theme.insight_list(h, 6))


def where_panel(noun, rows, measures):
    """'Where is the …?': the map, then position, instrument, how often it reports, and what it measures."""
    import mapjs
    kv = ''.join(f'<div class="kv"><span>{k}</span><b>{v}</b></div>' for k, v in rows) + theme.measure_pills(measures)
    return theme.panel(f'Where {noun}?', '', '<div class="maptools"><button class="seg" data-map="street" aria-pressed="true">Map</button>'
                       '<button class="seg" data-map="satellite" aria-pressed="false">Satellite</button><button class="seg" data-map="chart" aria-pressed="false">Nautical chart</button></div>'
                       f'<div id="map" style="height:380px;border-radius:12px;overflow:hidden"></div>{mapjs.LEGEND}<div style="margin-top:10px">{kv}</div>')


def position(lat, lon):
    return f'{lat:.5f}° N, {abs(lon):.5f}° W'


def every_reading(rows, lede, title='Every reading'):
    """The stacked, zoomable record. rows: [(axis title, conv or '', unit text, [(name, color, Series)])]; lengths follow the units switch."""
    import json
    out = []
    for t, conv, unit, traces in rows:
        tr = []
        for name, col, x in traces:
            x = x.dropna()
            g = x.index.to_series().diff() > pd.Timedelta('3h')      # break the line at gaps, as on the other pages
            if g.any():
                x = pd.concat([x, pd.Series(np.nan, index=x.index[g.values] - pd.Timedelta(minutes=1))]).sort_index()
            tr.append(dict(n=name, c=col, x=[f'{i:%Y-%m-%d %H:%M}' for i in x.index], y=[None if not np.isfinite(v) else round(float(v), 3) for v in x]))
        out.append(dict(t=t, conv=conv, unit=unit, tr=tr))
    return theme.panel(title, lede, f'<div id="timeline" class="chart" style="width:100%"></div><script type="application/json" id="every-data">{json.dumps(out)}</script>', wide=True)


SHARED_JS = r"""
function unitKey(){ const b=document.getElementById('u-si'); return b&&b.getAttribute('aria-pressed')==='true'?'metric':'us'; }
function onUnits(f){ document.querySelectorAll('#u-si,#u-us').forEach(b=>b.addEventListener('click',()=>setTimeout(f,0))); }
"""
MAP_RUN_JS = r"""
let mapMode='street'; try{ mapMode=localStorage.getItem('buoy-map')||'street'; }catch(e){}
function mapDraw(){ document.querySelectorAll('[data-map]').forEach(b=>b.setAttribute('aria-pressed', b.dataset.map===mapMode)); renderMap(); }
document.querySelectorAll('[data-map]').forEach(b=>b.onclick=()=>{ mapMode=b.dataset.map; try{localStorage.setItem('buoy-map',mapMode)}catch(e){} mapDraw(); });
mapDraw(); onUnits(mapDraw); addEventListener('resize',()=>{ if(LMAP) renderMap(); });
"""
EVERY_JS = r"""
(function(){ const el=document.getElementById('timeline'), src=document.getElementById('every-data'); if(!el||!src||typeof Plotly==='undefined') return;
  const R=JSON.parse(src.textContent), css=v=>getComputedStyle(document.documentElement).getPropertyValue(v).trim(); let range=null;
  function draw(){ const us=unitKey()==='us', n=R.length, gap=.05, h=(1-gap*(n-1))/n, ink=css('--ink2')||'#4E5E66', grid='#E4E8E9', T=[];
    const btn=(c,l,s)=>({count:c,label:l,step:s,stepmode:'backward'}), phone=innerWidth<640;
    const L={height:190*n+(phone?190:150),margin:{l:phone?52:70,r:16,t:56,b:phone?120:80},hovermode:'x unified',paper_bgcolor:'rgba(0,0,0,0)',plot_bgcolor:'rgba(0,0,0,0)',font:{family:'system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif',color:ink,size:13},
      showlegend:true,legend:{orientation:'h',yref:'container',y:0,yanchor:'bottom',x:0},
      xaxis:{type:'date',gridcolor:grid,linecolor:grid,anchor:n>1?'y'+n:'y',range:range||undefined,rangeselector:{buttons:[btn(1,'1 day','day'),btn(3,'3 days','day'),btn(7,'1 wk','day'),btn(1,'1 mo','month')],x:0,y:1.01,yanchor:'bottom',bgcolor:css('--chip')||'#EEF1F3',activecolor:css('--chip2')||'#B8DDF4',font:{color:ink,size:11}}}};
    R.forEach((r,i)=>{ const ax=i?String(i+1):'', k=r.conv==='len'&&us?3.28084:1, u=r.conv==='len'?(us?'ft':'m'):r.unit, top=1-i*(h+gap);
      L['yaxis'+ax]={title:{text:r.t+' ('+u+')',font:{size:12,color:ink},standoff:10},domain:[Math.max(0,top-h),top],gridcolor:grid,zerolinecolor:grid,rangemode:'tozero',anchor:'x'};
      r.tr.forEach(t=>T.push({x:t.x,y:t.y.map(v=>v==null?null:v*k),name:t.n,yaxis:'y'+ax,type:'scatter',mode:'lines',line:{color:t.c,width:1.7},hovertemplate:'%{y:.2f} '+u+'<extra>'+t.n+'</extra>'})); });
    Plotly.react(el,T,L,{displaylogo:false,responsive:true,displayModeBar:!phone,modeBarButtonsToRemove:['lasso2d','select2d','autoScale2d','toggleSpikelines']}).then(()=>{ if(el._h) return; el._h=true;
      el.on('plotly_relayout',ev=>{ if(ev['xaxis.range']) range=ev['xaxis.range'].slice(); else if('xaxis.range[0]' in ev) range=[ev['xaxis.range[0]'],ev['xaxis.range[1]']]; else if(ev['xaxis.autorange']) range=null; else return; fit(); }); }); }
  function fit(){ const up={}; R.forEach((r,i)=>{ const key='yaxis'+(i?i+1:''); if(!range){ up[key+'.autorange']=true; return; } const a=String(range[0]).replace('T',' ').slice(0,16), b=String(range[1]).replace('T',' ').slice(0,16), k=r.conv==='len'&&unitKey()==='us'?3.28084:1; let m=0;
      r.tr.forEach(t=>t.x.forEach((x,j)=>{ if(x>=a&&x<=b&&t.y[j]!=null) m=Math.max(m,t.y[j]*k); })); if(m) up[key+'.range']=[0,m*1.08]; }); Plotly.relayout(el,up); }
  draw(); onUnits(draw); addEventListener('resize',()=>{ if(el.offsetParent) Plotly.Plots.resize(el); });
})();
"""


def moon(day):
    """('new' or 'full', whole days to the nearest one, 'after' or 'before' it)."""
    syn = 29.530588853
    age = ((pd.Timestamp(day) + pd.Timedelta('12h') - pd.Timestamp('2000-01-06 18:14')) / pd.Timedelta(days=1)) % syn
    n, k, w = min([('new', age, 'after'), ('new', syn - age, 'before'), ('full', abs(age - syn / 2), 'after' if age >= syn / 2 else 'before')], key=lambda c: c[1])
    return n, int(round(k)), w


def plotly_cdn():
    import plotly
    return f'https://cdn.jsdelivr.net/npm/plotly.js-dist-min@{plotly.offline.get_plotlyjs_version()}/plotly.min.js'


def write_tables(out_dir, stem, about, df, how=('mean', 'min', 'max')):
    """Hourly, daily, and monthly CSVs, the last 30 days, and the spreadsheet; returns the same download links every station page has."""
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    d = os.path.join(out_dir, 'data')
    os.makedirs(d, exist_ok=True)
    hourly = df.resample('1h').mean().dropna(how='all').round(4).rename_axis('time_local')

    def table(rule):
        t = df.resample(rule).agg(list(how))
        t.columns = ['_'.join(c) for c in t.columns]
        return t.dropna(how='all').round(4)
    daily, monthly = table('1D').rename_axis('date'), table('MS')
    daily.index = daily.index.strftime('%Y-%m-%d')
    monthly.index = monthly.index.strftime('%Y-%m')
    monthly = monthly.rename_axis('month')
    hourly.to_csv(os.path.join(d, 'hourly.csv')); daily.to_csv(os.path.join(d, 'daily.csv')); monthly.to_csv(os.path.join(d, 'monthly.csv'))
    df[df.index > df.index.max() - pd.Timedelta(days=30)].round(4).rename_axis('time_local').to_csv(os.path.join(d, 'readings_last30days.csv'))
    xlsx = f'{stem}_Summary.xlsx'
    with pd.ExcelWriter(os.path.join(out_dir, xlsx), engine='openpyxl') as xw:
        pd.DataFrame({'': about}).to_excel(xw, sheet_name='About', index=False, header=False)
        monthly.reset_index().to_excel(xw, sheet_name='Monthly', index=False)
        daily.reset_index().to_excel(xw, sheet_name='Daily', index=False)
        hourly.reset_index().to_excel(xw, sheet_name='Hourly', index=False)
        for ws in xw.book.worksheets:
            if ws.title == 'About':
                ws.column_dimensions['A'].width = 130
                ws['A1'].font = Font(bold=True, size=14)
                continue
            ws.freeze_panes = 'B2'
            for i, col in enumerate(ws.iter_cols(min_row=1, max_row=1), 1):
                col[0].font = Font(bold=True, color='FFFFFF')
                col[0].fill = PatternFill('solid', fgColor='24425E')
                ws.column_dimensions[get_column_letter(i)].width = 20
    return (f'<a href="{xlsx}" download>Spreadsheet (.xlsx) ↓</a><a href="data/hourly.csv" download>Hourly CSV ↓</a><a href="data/daily.csv" download>Daily CSV ↓</a>'
            '<a href="data/monthly.csv" download>Monthly CSV ↓</a>')


def data_band(sub, tabs, dl='', help_html=None):
    return (f'<section class="databand pad" id="data"><div class="inner"><div class="bandhead"><h2>The data</h2>'
            f'<span class="sub">{sub}</span>{f"<span class=r>{dl}</span>" if dl else ""}</div>'
            + (theme.TAB_HELP if help_html is None else help_html) + theme.tabs('data', tabs) + '</div></section>')


# ---------------- day by day (the square calendar, like every other instrument page) ----------------
def day_by_day(D, blocks, group='days', start=None):
    """D: daily DataFrame (DatetimeIndex). blocks: [(name, question, column, ramp, lo, hi, tip(date_text, v), key_lo, key_hi)].
    start: days before it (before the instrument's record begins) are left blank instead of drawn as missing."""
    if not len(D):
        return ''
    months = sorted({p for p in D.index.to_period('M')})[::-1]
    head = '<div class="wxdays"><span></span>' + ''.join(f'<span>{i}</span>' for i in range(1, 32)) + '</div>'
    out = []
    for name, q, col, ramp, lo, hi, tip, klo, khi in blocks:
        rows = ''
        for p in months:
            cells = ''
            for i in range(31):
                if i >= p.days_in_month:
                    cells += '<span></span>'
                    continue
                t = p.start_time.normalize() + pd.Timedelta(days=i)
                if start is not None and t < start:
                    cells += '<span></span>'
                    continue
                v = D[col].get(t, np.nan) if col in D else np.nan
                if v is None or not np.isfinite(v):
                    cells += '<span class="c x"></span>'
                else:
                    f = min(max((v - lo) / ((hi - lo) or 1), 0), 1)
                    cells += f'<span class="c" style="background:{theme.ramp_at(ramp, f)}" data-uvt="{html.escape(tip(f"{t:%b %-d}", v))}"></span>'
            rows += f'<div class="wxcal"><span class="m">{p.strftime("%b")}</span>{cells}</div>'
        key = f'<span>{klo}</span><span class="gr" style="background:linear-gradient(90deg,{",".join(ramp)})"></span><span>{khi}</span>'
        out.append((name, q, key, head + rows))
    out.sort(key=lambda b: b[0].lower())      # pills in alphabetical order
    pills = ''.join(f'<button type="button" data-m="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html.escape(n)}</button>' for i, (n, *_r) in enumerate(out))
    body = ''.join(f'<div class="mblock{" on" if i == 0 else ""}" data-m="{i}"><p class="wxq">{q}</p><div class="wxkey">{k}</div>{g}</div>'
                   for i, (_, q, k, g) in enumerate(out))
    return f'<div class="mpick" id="mp-{group}"><div class="mpills-b">{pills}</div>{body}</div>'


def month_rows(s, fm, total=False):
    """Rows for theme.month_picker from a daily (or finer) Series, newest first."""
    s = s.dropna()
    rows = []
    for per, g in s.groupby(s.index.to_period('M')):
        days = g.index.normalize().nunique()
        if total:
            rows.append(dict(month=per.strftime('%b %Y'), days=f'{days} of {per.days_in_month} days', lo=None, mean=None, hi=float(g.sum()),
                             text_html=f'<b>{fm(g.sum())}</b>'))
        else:
            rows.append(dict(month=per.strftime('%b %Y'), days=f'{days} of {per.days_in_month} days', lo=float(g.min()), mean=float(g.mean()),
                             hi=float(g.max()), text_html='', avg_html=fm(g.mean()), lo_html=fm(g.min()), hi_html=fm(g.max())))
    return rows[::-1]


# ---------------- charts ----------------
def nice_ticks(vmax_metric, conv):
    """Round tick values in US units (what most visitors see), returned in metric for placing."""
    k = {'len': 3.28084, 'speed': 2.23694}.get(conv, 1)
    top = vmax_metric * k
    for st in (0.5, 1, 2, 2.5, 5, 10, 20, 25, 50, 100):
        if top / st <= 6:
            break
    n = int(np.ceil(top / st))
    return [i * st / k for i in range(n + 1)], n * st / k


def _tspan(v, conv, d):
    f = {'len': (3.28084, 'ft'), 'speed': (2.23694, 'mph')}.get(conv)
    if not f:
        return f'{v:g}'
    return f'<tspan class="uv" data-v="{v:.4g}" data-c="{conv}" data-d="{d}" data-du="{d}">{v * f[0]:.{d}f} {f[1]}</tspan>'


def line_chart(series, conv='len', y0=0, y1=None, h=240, w=1000, gap='3h', label='', marks=(), d=1, xlim=None):
    """series: [(name, color, pd.Series, dashed)] with DatetimeIndex; values in metric. Gaps longer than `gap` break the line."""
    xs = [s.dropna() for _, _, s, _ in series]
    xs = [x for x in xs if len(x)]
    if not xs:
        return ''
    t0 = min(x.index.min() for x in xs)
    t1 = max(x.index.max() for x in xs)
    if xlim:                # a fixed time axis, so charts stacked above each other line up
        t0, t1 = xlim
    span = (t1 - t0).total_seconds() or 1
    y1 = y1 if y1 is not None else max(float(x.max()) for x in xs) * 1.02
    ticks, y1 = nice_ticks(y1, conv)
    L, R, T, B = 64, 16, 14, 30
    X = lambda t: L + (t - t0).total_seconds() / span * (w - L - R)
    Y = lambda v: T + (1 - (v - y0) / ((y1 - y0) or 1)) * (h - T - B)
    out = []
    for v in ticks:
        out.append(f'<line x1="{L}" x2="{w - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#E4E8E9"/>'
                   f'<text x="{L - 8}" y="{Y(v) + 4:.1f}" font-size="11.5" text-anchor="end" fill="#5B6B73">{_tspan(v, conv, d)}</text>')
    days = (t1 - t0).days
    step = 1 if days <= 10 else 7 if days <= 70 else 14 if days <= 150 else 30
    t = t0.normalize() + pd.Timedelta(days=1)
    while t < t1:
        out.append(f'<text x="{X(t):.1f}" y="{h - 8}" font-size="11.5" text-anchor="middle" fill="#5B6B73">{t:%b %-d}</text>')
        t += pd.Timedelta(days=step)
    for (tm, txt) in marks:
        if t0 <= tm <= t1:
            out.append(f'<line x1="{X(tm):.1f}" x2="{X(tm):.1f}" y1="{T}" y2="{h - B}" stroke="#F26649" stroke-dasharray="3 4"/>'
                       f'<text x="{X(tm) + 5:.1f}" y="{T + 12}" font-size="12" font-weight="700" fill="#B04530">{html.escape(txt)}</text>')
    for name, col, s, dash in series:
        s = s.dropna()
        if not len(s):
            continue
        pts, segs, prev = [], [], None
        for tm, v in s.items():
            if prev is not None and (tm - prev) > pd.Timedelta(gap):
                segs.append(pts); pts = []
            pts.append(f'{X(tm):.1f},{Y(min(max(v, y0), y1)):.1f}')
            prev = tm
        segs.append(pts)
        for sg in segs:
            if len(sg) > 1:
                out.append(f'<polyline fill="none" stroke="{col}" stroke-width="{1.6 if dash else 2}" stroke-linejoin="round"'
                           f'{" stroke-dasharray=&quot;5 4&quot;" if dash else ""} points="{" ".join(sg)}"/>'.replace('&quot;', '"'))
    leg = ''.join(f'<span><i style="background:{c}"></i>{html.escape(n)}</span>' for n, c, s, _ in series if s.notna().any())
    return (f'<div class="legend-row">{leg}</div><svg class="chart-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{html.escape(label)}">'
            + ''.join(out) + '</svg>')


def scatter(points, conv_x='len', conv_y='len', x1=None, y1=None, h=300, w=1000, label='', one_to_one=False, dx=1, dy=1, xname='', yname=''):
    """points: [(x, y, color, title)] in metric."""
    if not points:
        return ''
    xt, x1 = nice_ticks(x1 or max(p[0] for p in points), conv_x)
    yt, y1 = nice_ticks(y1 or max(p[1] for p in points), conv_y)
    L, R, T, B = 64, 16, 14, 40
    X = lambda v: L + v / x1 * (w - L - R)
    Y = lambda v: T + (1 - v / y1) * (h - T - B)
    out = []
    for v in yt:
        out.append(f'<line x1="{L}" x2="{w - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#E4E8E9"/>'
                   f'<text x="{L - 8}" y="{Y(v) + 4:.1f}" font-size="11.5" text-anchor="end" fill="#5B6B73">{_tspan(v, conv_y, dy)}</text>')
    for v in xt:
        out.append(f'<text x="{X(v):.1f}" y="{h - 20}" font-size="11.5" text-anchor="middle" fill="#5B6B73">{_tspan(v, conv_x, dx)}</text>')
    if one_to_one:
        m = min(x1, y1)
        out.append(f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(m):.1f}" y2="{Y(m):.1f}" stroke="#231F20" stroke-dasharray="5 5" stroke-opacity=".5"/>'
                   f'<text x="{X(m) - 6:.1f}" y="{Y(m) + 14:.1f}" font-size="11.5" text-anchor="end" fill="#5B6B73">same height</text>')
    for x, y, c, t in points:
        out.append(f'<circle cx="{X(min(x, x1)):.1f}" cy="{Y(min(y, y1)):.1f}" r="3.6" fill="{c}" fill-opacity=".55"><title>{html.escape(t)}</title></circle>')
    out.append(f'<text x="{(L + w - R) / 2:.0f}" y="{h - 3}" font-size="12" font-weight="700" text-anchor="middle" fill="#5B6B73">{html.escape(xname)}</text>'
               f'<text x="14" y="{(T + h - B) / 2:.0f}" font-size="12" font-weight="700" text-anchor="middle" fill="#5B6B73" transform="rotate(-90 14 {(T + h - B) / 2:.0f})">{html.escape(yname)}</text>')
    return f'<svg class="chart-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{html.escape(label)}">' + ''.join(out) + '</svg>'


D16 = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']
D16W = ['north', 'north-northeast', 'northeast', 'east-northeast', 'east', 'east-southeast', 'southeast', 'south-southeast',
        'south', 'south-southwest', 'southwest', 'west-southwest', 'west', 'west-northwest', 'northwest', 'north-northwest']
ROSE = ['#E3F0F5', '#7DC3E0', '#0096D6', '#675894', '#F26649']


def rose(vals, tips, center='', label='', vmax=None, shore=None, freq=None, geo=None):
    """16 wedges (N first, clockwise). vals: fraction-like numbers (None = no data); longer, warmer wedges = more."""
    cx, cy, R0, R1 = 250, 245, 34, 200
    good = [v for v in vals if v is not None and np.isfinite(v)]
    vmax = vmax or (max(good) if good else 1) or 1
    out = []
    def pt(bearing, r):
        a = math.radians(bearing - 90); return cx + r * math.cos(a), cy + r * math.sin(a)
    if geo:
        # a real little map underneath: land, rivers and jetties (geo: a json made by tools/make_jetty_map.py), north up, a little see-through
        rr = R1 + 6
        to = lambda ring: 'M' + ' L'.join(f'{cx + x * R1:.1f} {cy + y * R1:.1f}' for x, y in ring) + 'Z'
        out.append(f'<defs><clipPath id="rosemap"><circle cx="{cx}" cy="{cy}" r="{rr}"/></clipPath></defs><g clip-path="url(#rosemap)" opacity=".55">')
        out.append(f'<path d="{"".join(to(r) for r in geo["land"])}" fill="#EFE6D2" fill-rule="evenodd" stroke="#D2C4A3" stroke-width="1"/>')
        if geo.get('jetty'):
            out.append(f'<path d="{"".join(to(r) for r in geo["jetty"])}" fill="#8E918B" fill-rule="evenodd" stroke="#8E918B" stroke-width="3.2" stroke-linejoin="round"/>')
        out.append('</g>')
        for tx_, ty_, t_, st_ in geo.get('labels', []):
            style = 'font-size="9.5" font-style="italic" fill="#7D9AA8"' if st_ == 'water' else 'font-size="10.5" font-weight="700" fill="#9C8A66" fill-opacity=".85"'
            out.append(f'<text x="{cx + tx_ * R1:.0f}" y="{cy + ty_ * R1:.0f}" {style} text-anchor="middle">{html.escape(t_)}</text>')
    if shore is not None:
        (ax, ay), (bx, by) = pt(shore, R1 + 12), pt(shore, R1 + 24)
        out.append(f'<path d="M{ax:.1f} {ay:.1f} L{bx:.1f} {by:.1f}" stroke="#8C7B58" stroke-width="2.2" stroke-linecap="round"><title>The beach faces {shore}°</title></path>')
        tx, ty = pt(shore - 10, R1 + 46)
        out.append(f'<text x="{tx:.0f}" y="{ty - 2:.0f}" font-size="10.5" text-anchor="middle" fill="#8C7B58">beach</text><text x="{tx:.0f}" y="{ty + 10:.0f}" font-size="10.5" text-anchor="middle" fill="#8C7B58">faces {shore}°</text>')
    out += [f'<circle cx="{cx}" cy="{cy}" r="{R0 + f * (R1 - R0):.0f}" fill="none" stroke="#E1E6E8" stroke-dasharray="3 4"/>' for f in (.25, .5, .75, 1)]
    if freq is not None:
        # how often the waves came from each direction: a thin gray band just outside the chart, longer arc = more hours
        for k, f in enumerate(freq):
            if f < .01: continue
            half = 10.5 * min(1, f / max(freq)) ** .5
            (p0x, p0y), (p1x, p1y) = pt(k * 22.5 - half, R1 + 7), pt(k * 22.5 + half, R1 + 7)
            out.append(f'<path d="M{p0x:.1f} {p0y:.1f} A{R1 + 7} {R1 + 7} 0 0 1 {p1x:.1f} {p1y:.1f}" stroke="#5B6B73" stroke-width="5" fill="none" stroke-linecap="round"><title>Waves came from the {D16[k]} {f * 100:.0f}% of the time</title></path>')
    for k, (v, tip) in enumerate(zip(vals, tips)):
        if v is None or not np.isfinite(v):
            continue
        e = max(0.0, min(1.0, v / vmax))
        a0, a1 = math.radians(k * 22.5 - 10.5 - 90), math.radians(k * 22.5 + 10.5 - 90)
        r = R0 + max(e, .02) * (R1 - R0)
        p = (f'M{cx + R0 * math.cos(a0):.1f} {cy + R0 * math.sin(a0):.1f} L{cx + r * math.cos(a0):.1f} {cy + r * math.sin(a0):.1f} '
             f'A{r:.1f} {r:.1f} 0 0 1 {cx + r * math.cos(a1):.1f} {cy + r * math.sin(a1):.1f} L{cx + R0 * math.cos(a1):.1f} {cy + R0 * math.sin(a1):.1f} '
             f'A{R0} {R0} 0 0 0 {cx + R0 * math.cos(a0):.1f} {cy + R0 * math.sin(a0):.1f}Z')
        out.append(f'<path d="{p}" fill="{theme.ramp_at(ROSE, e)}" stroke="#fff" stroke-width="1.5"><title>{html.escape(tip)}</title></path>')
    for k, d in enumerate(['N', 'E', 'S', 'W']):
        a = math.radians(k * 90 - 90)
        out.append(f'<text x="{cx + (R1 + 20) * math.cos(a):.0f}" y="{cy + (R1 + 20) * math.sin(a) + 5:.0f}" font-size="15" font-weight="800" text-anchor="middle" fill="#231F20">{d}</text>')
    for k, d in enumerate(['NE', 'SE', 'SW', 'NW']):
        a = math.radians(45 + k * 90 - 90)
        out.append(f'<text x="{cx + (R1 + 16) * math.cos(a):.0f}" y="{cy + (R1 + 16) * math.sin(a) + 4:.0f}" font-size="12" text-anchor="middle" fill="#5B6B73">{d}</text>')
    if geo and geo.get('island_m'):
        # the island itself, true to its shape but enlarged to fill the middle of the chart, with the instrument on it
        xs, ys = [p[0] for p in geo['island_m']], [p[1] for p in geo['island_m']]
        k = R1 / geo['radius_m']                       # true to scale, like the map around it
        ox, oy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        ring = [(cx + (x - ox) * k, cy + (y - oy) * k) for x, y in geo['island_m']]
        mx, my = sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
        d = 'M' + ' L'.join(f'{x:.1f} {y:.1f}' for x, y in ring) + 'Z'
        d2 = 'M' + ' L'.join(f'{mx + (x - mx) * .72:.1f} {my + (y - my) * .72 - 1:.1f}' for x, y in ring) + 'Z'
        out.append(f'<path d="{d}" fill="#C9B49A" stroke="#A8927C" stroke-width=".5"/><path d="{d2}" fill="#86C46B"/>'
                   f'<circle cx="{cx - ox * k:.1f}" cy="{cy - oy * k:.1f}" r="1.6" fill="{geo.get("colors", ["#231F20"])[0]}" stroke="#fff" stroke-width=".5"/>'
                   f'<text x="{cx}" y="{cy + 16:.0f}" font-size="9" font-weight="700" text-anchor="middle" fill="#5B6B73">{html.escape(center)}</text>')
    elif geo:
        for (gx, gy), c in zip(geo['gauges'], geo.get('colors', ['#231F20'] * 2)):
            out.append(f'<circle cx="{cx + gx * R1:.1f}" cy="{cy + gy * R1:.1f}" r="5" fill="{c}" stroke="#fff" stroke-width="1.5"/>')
    else:
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{R0 - 4}" fill="#F6F5F0" stroke="#C9C7BF"/>'
                   f'<text x="{cx}" y="{cy + 4}" font-size="10" text-anchor="middle" fill="#5B6B73">{html.escape(center)}</text>')
    vb = '-30 -10 560 510' if shore is not None else '0 0 500 490'
    return f'<svg class="chart-svg" viewBox="{vb}" role="img" aria-label="{html.escape(label)}">' + ''.join(out) + '</svg>'


def map_svg(geo, dot='#231F20'):
    """A real little map (a json from tools/make_jetty_map.py) as its own see-through SVG, to sit under a Plotly rose:
    the circle of radius 1 matches the rose's outer ring. North up."""
    to = lambda ring: 'M' + ' L'.join(f'{x * 100:.1f} {y * 100:.1f}' for x, y in ring) + 'Z'
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-100 -100 200 200" width="100%" height="100%" aria-hidden="true">'
         '<defs><clipPath id="rmc"><circle r="100"/></clipPath></defs><g clip-path="url(#rmc)" opacity=".55">'
         f'<path d="{"".join(to(r) for r in geo["land"])}" fill="#EFE6D2" fill-rule="evenodd" stroke="#D2C4A3" stroke-width=".5"/>']
    if geo.get('jetty'):
        o.append(f'<path d="{"".join(to(r) for r in geo["jetty"])}" fill="#8E918B" stroke="#8E918B" stroke-width="1.2" stroke-linejoin="round"/>')
    o.append('</g>')
    for x, y, t, k in geo.get('labels', []):
        st = 'font-size="5.2" font-style="italic" fill="#7D9AA8"' if k == 'water' else 'font-size="5.6" font-weight="700" fill="#9C8A66" fill-opacity=".85"'
        o.append(f'<text x="{x * 100:.1f}" y="{y * 100:.1f}" {st} text-anchor="middle" font-family="Figtree,sans-serif">{html.escape(t)}</text>')
    for gx, gy in geo.get('gauges', []):
        o.append(f'<circle cx="{gx * 100:.1f}" cy="{gy * 100:.1f}" r="1.8" fill="{dot}" stroke="#fff" stroke-width=".6"/>')
    return ''.join(o) + '</svg>'


def sector(deg):
    return int(((deg % 360) + 11.25) // 22.5) % 16
