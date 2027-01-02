const R = %%DATA%%;
let unit='us';
try{ const u=localStorage.getItem('une-units'); if(u) unit = u==='metric' ? 'si' : 'us'; }catch(e){}
const css=v=>getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const T=c=>c==null?null:(unit==='us'? c*9/5+32 : c), Tu=()=>unit==='us'?'°F':'°C';
const dT=c=>unit==='us'? c*9/5 : c;
const Lm=m=>m==null?null:(unit==='us'? m*3.28084 : m), Lu=()=>unit==='us'?'ft':'m';
const Rm=mm=>mm==null?null:(unit==='us'? mm/25.4 : mm), Ru=()=>unit==='us'?'in':'mm';
const Wm=v=>v==null?null:(unit==='us'? v*2.23694 : v), Wu=()=>unit==='us'?'mph':'m/s';
const Qc=v=>v==null?null:(unit==='us'? v*35.3147 : v), Qu=()=>unit==='us'?'cfs':'m³/s';
const SITE={'Wood Island':'--wi','Jordan Point':'--jp','Old Orchard Beach':'--fb','Goose Rocks Beach':'--grb'};
const CFG={displaylogo:false,responsive:true,modeBarButtonsToRemove:['lasso2d','select2d','autoScale2d','toggleSpikelines']};
if (window.innerWidth < 600) CFG.displayModeBar=false;   // phones: the floating toolbar sits on top of legends and titles
function base(extra){ const ink=css('--ink2'), grid=css('--grid');
  const L={paper_bgcolor:'rgba(0,0,0,0)',plot_bgcolor:'rgba(0,0,0,0)',font:{family:'system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif',color:ink,size:12},
    margin:{l:56,r:12,t:10,b:40},hoverlabel:{font:{family:'system-ui'}},legend:{orientation:'h',y:1.02,yanchor:'bottom',x:0},
    xaxis:{gridcolor:grid,linecolor:grid,zerolinecolor:grid},yaxis:{gridcolor:grid,linecolor:grid,zerolinecolor:grid}};
  for(const k in extra){ L[k] = (typeof extra[k]==='object' && !Array.isArray(extra[k]) && L[k]) ? Object.assign({},L[k],extra[k]) : extra[k]; } return L; }
const roll=(a,n)=>a.map((_,i)=>{ const s=a.slice(Math.max(0,i-n+1),i+1).filter(v=>v!=null); return s.length? s.reduce((x,y)=>x+y,0)/s.length:null; });
const doyOf=t=>{ const d=new Date(t+'T12:00'); return Math.floor((d-new Date(d.getFullYear(),0,0))/864e5); };
const bands=(storms)=>(storms||[]).map(s=>({type:'rect',xref:'x',yref:'paper',x0:s[0],x1:s[1],y0:0,y1:1,fillcolor:css('--grb'),opacity:.32,line:{width:0},layer:'below'}));
const P=(id,tr,lay)=>{ if(document.getElementById(id)) Plotly.react(id,tr,lay,CFG); };
const hline=(y,color,dash,label)=>({shape:{type:'line',xref:'paper',x0:0,x1:1,y0:y,y1:y,line:{color,width:1.5,dash:dash||'dash'}},ann:label?{xref:'paper',x:.01,y,yshift:9,xanchor:'left',text:label,showarrow:false,font:{size:11,color:css('--ink2')},bgcolor:css('--card')}:null});

function texts(){
  document.querySelectorAll('[data-temp]').forEach(e=>e.textContent=T(+e.dataset.temp).toFixed(1)+' '+Tu());
  document.querySelectorAll('[data-dtemp]').forEach(e=>e.textContent=dT(+e.dataset.dtemp).toFixed(Math.abs(+e.dataset.dtemp)<0.1?2:1)+' '+Tu());
  document.querySelectorAll('[data-len]').forEach(e=>e.textContent=Lm(+e.dataset.len).toFixed(unit==='us'?1:2)+' '+Lu());
  document.querySelectorAll('[data-km]').forEach(e=>{const v=unit==='us'? +e.dataset.km/1.609344 : +e.dataset.km; e.textContent=(Math.round(v/1000)*1000).toLocaleString()+(unit==='us'?' miles':' km');});
  document.querySelectorAll('[data-rain]').forEach(e=>e.textContent=Rm(+e.dataset.rain).toFixed(unit==='us'?1:0)+' '+Ru());
  document.querySelectorAll('[data-flow]').forEach(e=>e.textContent=Math.round(Qc(+e.dataset.flow)).toLocaleString()+' '+Qu());
  document.querySelectorAll('[data-gdd]').forEach(e=>e.textContent=Math.round(unit==='us'? +e.dataset.gdd*9/5 : +e.dataset.gdd).toLocaleString()+' '+(unit==='us'?'°F·days':'°C·days'));
  document.querySelectorAll('[data-mm]').forEach(e=>e.textContent=unit==='us'? (+e.dataset.mm/25.4*12).toFixed(1)+' inches per century' : (+e.dataset.mm).toFixed(1)+' mm per year');
  document.getElementById('u-us').setAttribute('aria-pressed',unit==='us'); document.getElementById('u-si').setAttribute('aria-pressed',unit==='si');
}

// the real coast under a compass chart, lined up with its outer ring (the same map as on the wave buoy pages)
function roseMap(id){ const el=document.getElementById(id), src=document.getElementById('map-'+id), sp=el&&el._fullLayout&&el._fullLayout.polar&&el._fullLayout.polar._subplot;
  if(!src||!sp||!sp.radius) return; let m=el.querySelector(':scope > .rosemap');
  if(!m){ m=document.createElement('div'); m.className='rosemap'; m.innerHTML=src.innerHTML; m.style.cssText='position:absolute;pointer-events:none;z-index:0'; el.style.position='relative'; el.prepend(m); el.on('plotly_afterplot',()=>roseMap(id)); }
  const r=sp.radius; Object.assign(m.style,{left:(sp.cx-r)+'px',top:(sp.cy-r)+'px',width:2*r+'px',height:2*r+'px'}); }

const CH = {};
CH.gate=()=>{ const g=R.gate; if(!g) return; const x=g.x.map(Lm), y=g.y.map(Lm), hi=Math.max(...x)*1.04, lo=Math.min(...y)*.92, b=g.x.indexOf(Math.max(...g.x));
  P('pgate',[{x:[lo,hi],y:[lo,hi],type:'scatter',mode:'lines',name:'same height on both sides',line:{color:css('--grb'),width:2,dash:'dash'},hoverinfo:'skip'},
    {x,y,text:g.t,type:'scatter',mode:'markers',name:'one high tide',marker:{size:10,color:css('--ce'),opacity:.8},hovertemplate:'%{text}<br>ocean side %{x:.1f} '+Lu()+', marsh side %{y:.1f} '+Lu()+'<extra></extra>'},
    {x:[x[b]],y:[y[b]],type:'scatter',mode:'markers',name:'biggest so far ('+g.when+')',marker:{size:14,color:css('--jp'),line:{color:'#fff',width:2}},hoverinfo:'skip'}],
    base({xaxis:{title:{text:'high tide, ocean side ('+Lu()+')'}},yaxis:{title:{text:'marsh side ('+Lu()+')'}}})); };
CH.oxy=()=>{ const o=R.oxy; if(!o) return; const ln=(y,n,c,w,x={})=>Object.assign({x:o.t,y,name:n,type:'scatter',mode:'lines',line:{color:c,width:w},hovertemplate:'%{x|%b %d}: %{y:.0f}%<extra>'+n+'</extra>'},x), rng=[o.t[0],o.t[o.t.length-1]];
  const sn=Object.keys(o.sondes);
  P('poxy',[...sn.map((n,i)=>ln(o.sondes[n],n,'#A9B4B8',1.4,{legendgroup:'s',name:i?n:'four buoys near the surface',showlegend:i===0,hovertemplate:'%{x|%b %d}: %{y:.0f}%<extra>'+n+'</extra>'})),
    ln(o.fb,'Fathom buoy',css('--jp'),2),ln(o.ce,'Camp Ellis, near the bottom',css('--ce'),3)],
    base({xaxis:{type:'date',range:rng},yaxis:{title:{text:innerWidth<620?'lowest oxygen (% full)':'lowest oxygen that day (% full)'},rangemode:'tozero'}}));
  P('poxyl',[{x:o.t,y:o.layer.map(v=>v==null?null:dT(v)),type:'scatter',mode:'lines',fill:'tozeroy',line:{color:css('--wi'),width:1.6},fillcolor:'rgba(0,151,160,.18)',hovertemplate:'%{x|%b %d}: top %{y:.1f} '+Tu()+' warmer<extra></extra>'}],
    base({showlegend:false,margin:{l:56,r:12,t:6,b:36},xaxis:{type:'date',range:rng},yaxis:{title:{text:'top − bottom ('+Tu()+')'}}})); };
CH.spur=()=>{ const s=R.spur; if(!s) return; const p=s.pts, mx=Math.max(...p.off)*1.05, tr=[{x:[0,Lm(mx)],y:[0,Lm(mx)],type:'scatter',mode:'lines',name:'as big as offshore',line:{color:css('--muted'),width:1.6,dash:'dash'},hoverinfo:'skip'}];
  [['before','circle'],['during','circle-open'],['after','diamond']].forEach(([ph,sy])=>{ const k=p.ph.map((v,i)=>i).filter(i=>p.ph[i]===ph); if(k.length<48) return;
    [['east','ocean side',css('--ce')],['west','beach side','#D9578F']].forEach(([c,n,col])=>tr.push({x:k.map(i=>Lm(p.off[i])),y:k.map(i=>Lm(p[c][i])),text:k.map(i=>p.t[i]),type:'scatter',mode:'markers',name:n+', '+ph+(ph==='during'?' building':' the spur'),
      marker:{size:7,color:col,opacity:.55,symbol:sy},hovertemplate:'%{text}<br>offshore %{x:.1f} '+Lu()+', at the jetty %{y:.1f} '+Lu()+'<extra>'+n+'</extra>'})); });
  P('pspur',tr,base({xaxis:{title:{text:'waves offshore ('+Lu()+')'},rangemode:'tozero'},yaxis:{title:{text:'waves at the jetty ('+Lu()+')'},rangemode:'tozero'}})); };
CH.msl=()=>{ const m=R.msl; if(!m) return; const b=m.inter+m.slope*1912, cv=x=>unit==='us'? x*39.37 : x*100, u=unit==='us'?'inches':'cm';
  P('pmsl',[{x:m.yr,y:m.v.map(v=>cv(v-b)),type:'scatter',mode:'markers',marker:{size:6,color:css('--ce'),opacity:.8},hovertemplate:'%{x}: %{y:+.1f} '+u+' vs 1912<extra>yearly average</extra>'},
    {x:m.yr,y:m.yr.map(y=>cv(m.slope*(y-1912))),type:'scatter',mode:'lines',line:{color:css('--grb'),width:2.4},hoverinfo:'skip'}],
    base({showlegend:false,xaxis:{title:{text:'year'}},yaxis:{title:{text:u+' higher than in 1912'},zeroline:true,zerolinecolor:css('--muted')},
      shapes:[1978,2024].map(y=>({type:'line',x0:y,x1:y,yref:'paper',y0:0,y1:1,line:{color:css('--muted'),width:1,dash:'dot'}})),
      annotations:[[1978,"Blizzard of '78"],[2024,'2024 record']].map(([y,t])=>({x:y,yref:'paper',y:.99,yanchor:'top',xanchor:y>2000?'right':'left',xshift:y>2000?-3:3,text:t,showarrow:false,font:{size:11,color:css('--ink2')}}))})); };
CH.amax=()=>{ const a=R.amax; if(!a) return; const rl=a.rl, H=[hline(Lm(rl['10']),css('--ink2'),'dash','1-in-10-year'),hline(Lm(rl['100']),css('--ink2'),'dash','1-in-100-year'),hline(Lm(a.mhhw),css('--muted'),'dot','ordinary high tide')];
  const ev=((R.events||{}).storms||[]).map(e=>{ const i=a.yr.indexOf(e.year); return i<0?null:{x:e.year,y:Lm(a.v[i]),text:e.label,showarrow:true,arrowhead:0,ax:e.year<2000?-30:(e.year===2018?-60:(e.year===2022?-40:-20)),ay:e.year===2024?-22:(e.year===2018?28:-26),font:{size:10.5,color:css('--ink')},bgcolor:css('--card'),arrowcolor:css('--muted')}; }).filter(Boolean);
    P('pamax',[{x:a.yr,y:a.v.map(Lm),type:'scatter',mode:'markers',marker:{size:a.v.map(v=>v>=rl['10']?11:7),color:a.v.map(v=>v>=rl['10']?css('--grb'):css('--ce')),line:{color:css('--card'),width:1}},hovertemplate:'%{x}: %{y:.2f} '+Lu()+'<extra>highest water</extra>'}],
    base({showlegend:false,xaxis:{title:{text:'year'}},yaxis:{title:{text:'highest water ('+Lu()+' above MLLW)'}},shapes:H.map(h=>h.shape),annotations:H.filter(h=>h.ann).map(h=>h.ann).concat(ev)})); };
CH.surge=()=>{ const s=R.surge; if(!s) return;
  P('psurge',[{x:s.t,y:s.v.map(Lm),type:'scatter',mode:'lines',line:{color:css('--ce'),width:1.6},hovertemplate:'%{x|%b %d}: %{y:+.2f} '+Lu()+'<extra>surge (daily average)</extra>'}],
    base({showlegend:false,xaxis:{type:'date'},yaxis:{title:{text:'storm surge, daily average ('+Lu()+')'},zeroline:true,zerolinecolor:css('--muted')},shapes:bands(s.storms)})); };
CH.sst=()=>{ const s=R.sst; if(!s) return; const di=s.t.map(doyOf);
  const c10=di.map(d=>T(s.p10[d-1])), c90=di.map(d=>T(s.p90[d-1])), c50=di.map(d=>T(s.clim[d-1]));
  P('psst',[{x:s.t,y:c90,type:'scatter',mode:'lines',line:{width:0},hoverinfo:'skip',showlegend:false},
    {x:s.t,y:c10,type:'scatter',mode:'lines',line:{width:0},fill:'tonexty',fillcolor:'rgba(140,140,140,.22)',name:'Normal range',hoverinfo:'skip'},
    {x:s.t,y:c50,type:'scatter',mode:'lines',line:{color:css('--muted'),width:1.4},name:'Normal',hovertemplate:'%{x|%b %d} normal: %{y:.1f} '+Tu()+'<extra></extra>'},
    {x:s.t,y:roll(s.v,3).map(T),type:'scatter',mode:'lines',line:{color:css('--ce'),width:2.4},name:'NOAA buoy 44007',hovertemplate:'%{x|%b %d}: %{y:.1f} '+Tu()+'<extra>44007</extra>'},
    {x:s.ce_t,y:roll(s.ce,3).map(T),type:'scatter',mode:'lines',line:{color:css('--jp'),width:1.6,dash:'dot'},name:'Camp Ellis (near shore)',hovertemplate:'%{x|%b %d}: %{y:.1f} '+Tu()+'<extra>Camp Ellis</extra>'}],
    base({xaxis:{type:'date'},yaxis:{title:{text:'sea temperature ('+Tu()+')'}}}));
  // warming stripes: one band per year, colored by difference from the 1991-2020 average
  const base9120=s.yr.map((y,i)=>[y,s.yv[i]]).filter(p=>p[0]>=1991&&p[0]<=2020).map(p=>p[1]), ref=base9120.reduce((a,b)=>a+b,0)/base9120.length;
  const yrs=[]; for(let y=s.yr[0]; y<=s.yr[s.yr.length-1]; y++) yrs.push(y);
  const an=yrs.map(y=>{ const i=s.yr.indexOf(y); return i<0?null:s.yv[i]-ref; }), mx=Math.max(...an.filter(v=>v!=null).map(Math.abs));
  P('psstyr',[{z:[an.map(v=>v==null?null:dT(v))],x:yrs,y:['sea'],type:'heatmap',zmin:-dT(mx),zmax:dT(mx),colorscale:[[0,'#163E70'],[.5,'#F6F5F0'],[1,'#860038']],showscale:false,xgap:1,
      hovertemplate:'%{x}: %{z:+.2f} '+Tu()+' vs 1991–2020<extra></extra>'}],
    base({showlegend:false,margin:{l:12,r:12,t:6,b:30},yaxis:{visible:false},xaxis:{dtick:5}})); };
CH.flow=()=>{ const f=R.flow; if(!f) return;
  P('pflow',[{x:f.t,y:f.pct,type:'scatter',mode:'lines',line:{color:css('--jp'),width:2},fill:'tozeroy',fillcolor:'rgba(235,104,52,.12)',customdata:f.rank,
      hovertemplate:'%{x|%b %d}: %{y:.0f}% of normal (%{customdata:.0f}th percentile)<extra></extra>'}],
    base({showlegend:false,xaxis:{type:'date'},yaxis:{title:{text:'% of normal flow for the date'},rangemode:'tozero'},
      shapes:[{type:'line',xref:'paper',x0:0,x1:1,y0:100,y1:100,line:{color:css('--ink2'),width:1.5,dash:'dash'}},{type:'rect',xref:'paper',x0:0,x1:1,y0:0,y1:50,fillcolor:css('--grb'),opacity:.13,line:{width:0},layer:'below'}],
      annotations:[{xref:'paper',x:.01,y:100,yshift:9,xanchor:'left',text:'normal (median since '+f.start+')',showarrow:false,font:{size:11,color:css('--ink2')},bgcolor:css('--card')},
                   {xref:'paper',x:.01,y:25,xanchor:'left',text:'less than half of normal',showarrow:false,font:{size:11,color:css('--ink2')}}]})); };
CH.air=()=>{ const a=R.air; if(!a) return; const wk={}, wr={};
  a.t.forEach((t,i)=>{ if(a.v[i]==null) return; const d=new Date(t+'T12:00'); const k=new Date(d-((d.getDay()+6)%7)*864e5).toISOString().slice(0,10); (wk[k]=wk[k]||[]).push(a.v[i]-a.norm[doyOf(t)-1]); });
  const ks=Object.keys(wk).sort(), av=ks.map(k=>dT(wk[k].reduce((p,c)=>p+c,0)/wk[k].length));
  P('pair',[{x:ks,y:av,type:'bar',marker:{color:av.map(v=>v>=0?'#F26649':'#0096D6')},hovertemplate:'week of %{x|%b %d}: %{y:+.1f} '+Tu()+' vs normal<extra></extra>'}],
    base({showlegend:false,bargap:.1,xaxis:{type:'date'},yaxis:{title:{text:'warmer (+) or colder (−) than normal ('+Tu()+')'},zeroline:true,zerolinecolor:css('--ink2')}})); };
CH.marsh=()=>{ const m=R.marsh; if(!m) return;
  P('p1',[{x:m.t,y:m.obs.map(Lm),name:'Measured',type:'scatter',mode:'lines',line:{color:css('--ce'),width:2},hovertemplate:'%{y:.2f} '+Lu()+'<extra>measured</extra>'},
    {x:m.t,y:m.fit.map(Lm),name:'Tide-only prediction',type:'scatter',mode:'lines',line:{color:css('--jp'),width:2,dash:'dot'},hovertemplate:'%{y:.2f} '+Lu()+'<extra>tide only</extra>'}],
    base({xaxis:{type:'date'},yaxis:{title:{text:'water level ('+Lu()+')'}}}));
  const names={M2:'M2 main lunar',S2:'S2 main solar',N2:'N2 lunar distance',K1:'K1 daily',O1:'O1 daily lunar',M4:'M4 shallow-water',M6:'M6 shallow-water'}, ks=Object.keys(m.amp);
  P('p1b',[{y:ks.map(k=>names[k]),x:ks.map(k=>Lm(m.amp[k])),type:'bar',orientation:'h',marker:{color:css('--ce')},hovertemplate:'%{x:.2f} '+Lu()+'<extra></extra>'}],
    base({margin:{l:140,r:12,t:6,b:36},showlegend:false,yaxis:{autorange:'reversed'},xaxis:{title:{text:'strength of each beat ('+Lu()+')'}}})); };
CH.tideclock=()=>{ const h=R.tideclock; if(!h) return;
  P('p3',[{z:h.z,x:[...Array(24).keys()].map(i=>new Date(2000,0,1,i).toLocaleTimeString([],{hour:'numeric'})),y:h.dates,type:'heatmap',
    colorscale:[[0,css('--seq0')],[.5,css('--seq1')],[1,css('--seq2')]],colorbar:{title:{text:'PSU',side:'right'},thickness:10,len:.9},hovertemplate:'%{y}, %{x}: %{z:.1f} PSU<extra></extra>',xgap:1,ygap:1}],
    base({margin:{l:84,r:12,t:6,b:44},yaxis:{autorange:'reversed',type:'category',nticks:10},xaxis:{type:'category',tickangle:-45,nticks:12}})); };
CH.strat=()=>{ const s=R.strat; if(!s) return; const dd=s.t1.map((v,i)=>v==null||s.t3[i]==null?null:dT(v-s.t3[i]));
  P('pstrat',[{x:s.t,y:dd,type:'scatter',mode:'lines',line:{color:css('--jp'),width:1.8},fill:'tozeroy',fillcolor:'rgba(235,104,52,.22)',hovertemplate:'%{x|%b %d}: top is %{y:.1f} '+Tu()+' warmer than bottom<extra></extra>'}],
    base({showlegend:false,xaxis:{type:'date'},yaxis:{title:{text:'top minus bottom ('+Tu()+')'},rangemode:'tozero'},
      annotations:[{xref:'paper',yref:'paper',x:.02,y:.95,xanchor:'left',text:'big gap = layered · near zero = mixed',showarrow:false,font:{size:11,color:css('--ink2')}}]})); };
CH.soil=()=>{ const s=R.soil; if(!s||!s.dev) return; const z=s.dev.z.map(r=>r.map(v=>v==null?null:dT(v))), mx=dT(Math.max(...s.dev.z[0].filter(v=>v!=null).map(Math.abs)));
  P('p5',[{z,x:s.wk.t,y:s.dev.depths.map(d=>d+' cm'),type:'heatmap',zmin:-mx,zmax:mx,colorscale:[[0,'#163E70'],[.5,'#F6F5F0'],[1,'#860038']],colorbar:{title:{text:Tu(),side:'right'},thickness:10},
      hovertemplate:'%{y}, %{x|%a %I %p}: %{z:+.2f} '+Tu()+' vs that day\'s average<extra></extra>'}],
    base({margin:{l:56,r:12,t:6,b:40},xaxis:{type:'date'},yaxis:{autorange:'reversed',type:'category',title:{text:'depth'}}})); };
CH.wrose=()=>{ const w=R.wrose; if(!w) return; const dirs=['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'], cols=['#BFE0EC','#7DB7D2','#0096D6','#163E70'];
  const nm={'0–3':'0–7','3–6':'7–13','6–9':'13–20','9+':'20+'};
  P('pwrose',Object.keys(w.rose).map((k,i)=>({type:'barpolar',r:w.rose[k],theta:dirs,name:unit==='us'?nm[k]+' mph':k+' m/s',marker:{color:cols[i],line:{color:css('--card'),width:1}},hovertemplate:'from %{theta}: %{r:.1f}% of hours<extra>%{fullData.name}</extra>'})),
    base({margin:{l:30,r:30,t:30,b:20},legend:{orientation:'h',y:-0.08},polar:{bgcolor:'rgba(0,0,0,0)',angularaxis:{direction:'clockwise',rotation:90,gridcolor:css('--grid'),color:css('--ink2')},radialaxis:{ticksuffix:'%',gridcolor:css('--grid'),color:css('--muted'),angle:90}}})); };
CH.chl=()=>{ const C=R.chl; if(!C) return; const hl=[...Array(24).keys()].map(h=>new Date(2000,0,1,h).toLocaleTimeString([],{hour:'numeric'}));
  const prof=(n,c,fc)=>[{x:hl,y:C[n].h_q3,type:'scatter',mode:'lines',line:{width:0},hoverinfo:'skip',showlegend:false},{x:hl,y:C[n].h_q1,type:'scatter',mode:'lines',line:{width:0},fill:'tonexty',fillcolor:fc,hoverinfo:'skip',showlegend:false},
    {x:hl,y:C[n].h_med,type:'scatter',mode:'lines+markers',name:n,line:{color:css(c),width:2.4},marker:{size:5},hovertemplate:'%{x}: %{y:.1f} µg/L (typical)<extra>'+n+'</extra>'}];
  P('pchlday',[...prof('Wood Island','--wi','rgba(27,175,122,.15)'),...prof('Jordan Point','--jp','rgba(235,104,52,.15)')],
    base({xaxis:{type:'category',nticks:12},yaxis:{title:{text:'chlorophyll (µg/L)'},rangemode:'tozero'},shapes:[{type:'rect',x0:'10 AM',x1:'2 PM',xref:'x',yref:'paper',y0:0,y1:1,fillcolor:css('--grb'),opacity:.15,line:{width:0},layer:'below'}],
      annotations:[{x:'12 PM',yref:'paper',y:.98,text:'midday sun',showarrow:false,font:{size:11,color:css('--ink2')}}]}));
  const nb=(n,c)=>({x:C[n].night.t,y:C[n].night.v,name:n,type:'scatter',mode:'lines+markers',line:{color:css(c),width:2},marker:{size:6},hovertemplate:'%{x|%b %d}: %{y:.1f} µg/L<extra>'+n+' (night)</extra>'});
  const top=Math.max(22,...C['Jordan Point'].night.v.filter(v=>v!=null),...C['Wood Island'].night.v.filter(v=>v!=null));
  P('pchlnight',[nb('Wood Island','--wi'),nb('Jordan Point','--jp')],
    base({xaxis:{type:'date'},yaxis:{title:{text:'night-time chlorophyll (µg/L)'},range:[0,top*1.05]},
      shapes:[[0,5],[5,20],[20,60]].map(([a,b],i)=>({type:'rect',xref:'paper',x0:0,x1:1,y0:a,y1:b,fillcolor:[css('--wi'),css('--grb'),css('--jp')][i],opacity:.08,line:{width:0},layer:'below'})),
      annotations:[[2.5,'low (under 5)'],[12.5,'medium (5–20)']].map(([y,t])=>({xref:'paper',x:.99,xanchor:'right',y,text:t,showarrow:false,font:{size:11,color:css('--ink2')}}))}));
  const sc=C['Jordan Point'].sc, edges=[[0,15,'under 15'],[15,20,'15–20'],[20,25,'20–25'],[25,30,'25–30'],[30,40,'over 30']];
  P('pchlsal',edges.map(([lo,hi,l])=>({y:sc.c.filter((c,i)=>sc.s[i]!=null&&sc.s[i]>=lo&&sc.s[i]<hi),name:l,type:'box',boxpoints:false,marker:{color:css('--jp')},line:{color:css('--jp'),width:1.6},fillcolor:'rgba(235,104,52,.18)',
      hovertemplate:'%{y:.1f} µg/L<extra>salinity '+l+'</extra>'})),
    base({showlegend:false,xaxis:{title:{text:'salinity (PSU) → saltier, more ocean water'},type:'category'},yaxis:{title:{text:'night-time chlorophyll (µg/L)'},rangemode:'tozero'}})); };
let v8='sal_psu';
CH.anova=()=>{ const A=R.anova&&R.anova[v8]; if(!A) return; const u=v8==='temp_c'?Tu():v8==='sal_psu'?'PSU':'mg/L', cv=v8==='temp_c'?dT:(x=>x);
  const pr=A.pairs.slice().sort((a,b)=>Math.abs(b[2])-Math.abs(a[2])), lab=pr.map(p=>p[0]+(innerWidth<620?' −<br>':' − ')+p[1]), sig=pr.map(p=>p[3]>0||p[4]<0);
  P('p8',[{x:pr.map(p=>cv(p[2])),y:lab,type:'scatter',mode:'markers',marker:{size:12,color:sig.map(s=>s?css('--jp'):css('--muted'))},
      error_x:{type:'data',symmetric:false,array:pr.map(p=>cv(p[4]-p[2])),arrayminus:pr.map(p=>cv(p[2]-p[3])),color:css('--ink2'),thickness:1.6,width:6},
      customdata:pr.map(p=>p[5]),hovertemplate:'%{y}: %{x:+.2f} '+u+' (same direction on %{customdata:.0f}% of days)<extra></extra>'}],
    base({showlegend:false,margin:{l:innerWidth<620?150:260,r:16,t:10,b:40},yaxis:{autorange:'reversed',type:'category'},xaxis:{title:{text:'average difference ('+u+')'},zeroline:true,zerolinecolor:css('--ink'),zerolinewidth:2}}));
  const t8=document.getElementById('t8'); if(t8) t8.innerHTML='';
  document.querySelectorAll('.tabs button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.v===v8)); };
CH.rain=()=>{ const r=R.rain; if(!r) return; const rng=[r.t[0],r.t[r.t.length-1]];
  P('p10a',[{x:r.t,y:r.rain.map(Rm),type:'bar',marker:{color:css('--ce')},hovertemplate:'%{x|%b %d}: %{y:.2f} '+Ru()+'<extra>rain</extra>'}],base({showlegend:false,margin:{l:56,r:12,t:6,b:36},xaxis:{type:'date',range:rng},yaxis:{title:{text:'rain ('+Ru()+')'}}}));
  P('p10q',[{x:r.qt,y:r.q.map(Qc),type:'scatter',mode:'lines+markers',line:{color:css('--wi'),width:2},marker:{size:5},hovertemplate:'%{x|%b %d}: %{y:,.0f} '+Qu()+'<extra>Saco River</extra>'}],base({showlegend:false,margin:{l:56,r:12,t:6,b:36},xaxis:{type:'date',range:rng},yaxis:{title:{text:'river ('+Qu()+')'}}}));
  P('p10b',[{x:r.st,y:r.s,type:'scatter',mode:'lines+markers',line:{color:css('--jp'),width:2},marker:{size:6},hovertemplate:'%{x|%b %d}: %{y:.1f} PSU<extra>Jordan Point</extra>'}],base({showlegend:false,margin:{l:56,r:12,t:6,b:38},xaxis:{type:'date',range:rng},yaxis:{title:{text:'salinity (PSU)'}}})); };
CH.reach=()=>{ const r=R.reach; if(!r) return; const names=r.buoys.map(b=>b.n), rng=[r.t[0],r.t[r.t.length-1]];
  P('preachq',[{x:r.t,y:r.q.map(Qc),type:'scatter',mode:'lines',fill:'tozeroy',line:{color:css('--ri'),width:1.6},hovertemplate:'%{x|%b %d}: %{y:,.0f} '+Qu()+'<extra>Saco River</extra>'}],
    base({showlegend:false,margin:{l:60,r:12,t:6,b:36},xaxis:{type:'date',range:rng},yaxis:{title:{text:'river ('+Qu()+')'},rangemode:'tozero'}}));
  P('preachs',names.map(n=>({x:r.t,y:r.s[n],name:n,type:'scatter',mode:'lines',line:{color:css(SITE[n]),width:2.2},hovertemplate:'%{x|%b %d}: %{y:.1f} PSU<extra>'+n+'</extra>'})),
    base({margin:{l:60,r:12,t:10,b:30},xaxis:{type:'date',range:rng},yaxis:{title:{text:'salinity (PSU)'}}}));
  const B=r.buoys; P('preachd',[].concat(B.map(b=>({x:[b.low,b.high],y:[b.n,b.n],type:'scatter',mode:'lines',line:{color:'#C9D0D3',width:5},hoverinfo:'skip',showlegend:false})),
    [{x:B.map(b=>b.low),y:names,name:'river low',type:'scatter',mode:'markers',marker:{size:15,color:'#163E70'},hovertemplate:'%{y}, river low: %{x:.1f} PSU<extra></extra>'},
     {x:B.map(b=>b.high),y:names,name:'river high',type:'scatter',mode:'markers',marker:{size:15,color:'#F26649'},hovertemplate:'%{y}, river high: %{x:.1f} PSU<extra></extra>'}]),
    base({margin:{l:130,r:16,t:10,b:44},yaxis:{type:'category',autorange:'reversed'},xaxis:{title:{text:'typical salinity (PSU), fresher to the left'}}})); };
CH.seisw=()=>{ const r=R.seisw; if(!r) return;
  P('pseisw',[{x:r.x.map(Lm),y:r.y,customdata:r.t,type:'scattergl',mode:'markers',name:'one hour',marker:{size:7,color:'#163E70',opacity:.35},hovertemplate:'%{customdata|%b %d, %-I %p}: waves %{x:.1f} '+Lu()+', %{y:.1f} µm/s<extra></extra>'}]
    .concat(r.typ.map((b,i)=>({x:[Lm(b.a),Lm(b.b)],y:[b.r,b.r],type:'scatter',mode:'lines',name:'typical for that size of wave',showlegend:i===0,line:{color:'#F26649',width:5},hovertemplate:'typical: '+b.r.toFixed(1)+' µm/s<extra></extra>'}))),
    base({xaxis:{title:{text:'wave height at the Camp Ellis buoy ('+Lu()+')'},rangemode:'tozero'},yaxis:{title:{text:'surf rumble on Ram Island (µm/s)'},rangemode:'tozero'}}));
  P('pseist',[{x:r.t,y:r.y,name:'surf rumble (µm/s, left)',type:'scatter',mode:'lines',line:{color:'#163E70',width:2},hovertemplate:'%{x|%b %d, %-I %p}: %{y:.1f} µm/s<extra>surf rumble</extra>'},
    {x:r.t,y:r.x.map(Lm),yaxis:'y2',name:'wave height ('+Lu()+', right)',type:'scatter',mode:'lines',line:{color:'#E0A80F',width:2},hovertemplate:'%{x|%b %d, %-I %p}: %{y:.1f} '+Lu()+'<extra>waves</extra>'}],
    base({margin:{l:56,r:48,t:10,b:36},xaxis:{type:'date'},yaxis:{title:{text:'µm/s'},rangemode:'tozero'},yaxis2:{overlaying:'y',side:'right',rangemode:'tozero',showgrid:false,tickmode:'linear',tick0:0,dtick:unit==='us'?4:1,title:{text:Lu()}}})); };
CH.radar=()=>{ const r=R.radar; if(!r) return; const bins={}; r.x.forEach((x,i)=>{ if(x==null||r.y[i]==null) return; const k=Math.floor(x); (bins[k]=bins[k]||[]).push(r.y[i]); });
  const ks=Object.keys(bins).map(Number).filter(k=>bins[k].length>=8).sort((a,b)=>a-b), med=ks.map(k=>{ const a=bins[k].slice().sort((p,q)=>p-q); return a[Math.floor(a.length/2)]; });
  P('p11',[{x:r.x.map(Wm),y:r.y,type:'scattergl',mode:'markers',marker:{size:5,color:css('--ri'),opacity:.35},hovertemplate:'wind %{x:.1f} '+Wu()+', roughness %{y:.1f}%<extra></extra>',name:'one radar scan'},
    {x:ks.map(k=>Wm(k+.5)),y:med,type:'scatter',mode:'lines+markers',line:{color:css('--grb'),width:3},marker:{size:6},name:'typical (median)',hovertemplate:'wind ≈ %{x:.0f} '+Wu()+': typical roughness %{y:.1f}%<extra></extra>'}],
    base({xaxis:{title:{text:'wind at Ram Island ('+Wu()+')'}},yaxis:{title:{text:'surface roughness (% echoing)'}}})); };
CH.drift=()=>{ const d=R.drift; if(!d) return; const ND=d.net_dir, OD=d.other_dir;
  const dirs=['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'], ang=dirs.map((_,i)=>i*22.5), N=R.cfg.normal;
  const rel=a=>((a-N+540)%360)-180, rmax=Math.max(...d.fine.r)*1.12;   // rel>0: south of straight-on -> pushes north
  P('pdrose',[{type:'barpolar',r:ang.map(a=>rel(a)>0&&rel(a)<90?rmax:0),theta:ang,width:22.5,marker:{color:'rgba(42,120,214,.12)'},hoverinfo:'skip',showlegend:false},
    {type:'barpolar',r:ang.map(a=>rel(a)<0&&rel(a)>-90?rmax:0),theta:ang,width:22.5,marker:{color:'rgba(235,104,52,.12)'},hoverinfo:'skip',showlegend:false},
    ...[[false,'pushes sand south','#D9572F'],[true,'pushes sand north','#1F6FB2']].map(([n,nm,c])=>{ const k=d.fine.th.map((_,i)=>i).filter(i=>d.fine.north[i]===n);
      return {type:'barpolar',r:k.map(i=>d.fine.r[i]),theta:k.map(i=>d.fine.th[i]),width:9.4,name:'wave energy that '+nm,opacity:.88,marker:{color:c,line:{color:'#fff',width:1}},hovertemplate:'from %{theta:.0f}°: %{r:.1f}% of wave energy<extra></extra>'}; }),
    {type:'scatterpolar',r:R.cfg.beach.m.map(m=>m/4000*rmax),theta:R.cfg.beach.th,mode:'lines',line:{color:css('--grb'),width:6},name:'the beach',hoverinfo:'skip'},
    {type:'scatterpolar',r:[0,rmax],theta:[N,N],mode:'lines',line:{color:css('--ink2'),width:2,dash:'dot'},name:'straight onto the beach',hoverinfo:'skip'}],
    base({height:innerWidth<620?520:560,margin:{l:44,r:44,t:innerWidth<620?56:36,b:innerWidth<620?56:36},legend:{orientation:'h',y:innerWidth<620?-.24:-.08,yanchor:'top',x:.5,xanchor:'center'},polar:{barmode:'overlay',bgcolor:'rgba(0,0,0,0)',angularaxis:{direction:'clockwise',rotation:90,tickvals:ang,ticktext:dirs,gridcolor:css('--grid'),color:css('--ink2')},radialaxis:{range:[0,rmax],gridcolor:css('--grid'),showticklabels:false}},
      annotations:[{x:1,xanchor:'right',y:innerWidth<620?-.13:.02,yanchor:innerWidth<620?'top':'bottom',xref:'paper',yref:'paper',text:'waves from the blue side<br>push sand <b>north</b>',showarrow:false,font:{size:11,color:css('--ink2')}},{x:0,xanchor:'left',y:innerWidth<620?1.04:.98,yanchor:innerWidth<620?'bottom':'top',xref:'paper',yref:'paper',text:'waves from the orange side<br>push sand <b>south</b>',showarrow:false,font:{size:11,color:css('--ink2')}}]}));
  roseMap('pdrose');
  P('p13',[{x:d.cum.t,y:d.cum.k,name:'Kamphuis',type:'scatter',mode:'lines',line:{color:css('--ce'),width:2.4},hovertemplate:'%{x|%b %d}: %{y:,.0f} thousand m³<extra>Kamphuis</extra>'},
    {x:d.cum.t,y:d.cum.c,name:'CERC',type:'scatter',mode:'lines',line:{color:css('--jp'),width:2,dash:'dot'},hovertemplate:'%{x|%b %d}: %{y:,.0f} thousand m³<extra>CERC</extra>'}],
    base({xaxis:{type:'date'},yaxis:{title:{text:'thousand m³ moved '+ND}},shapes:bands(d.storms)}));
  const ml=d.month.m.map(m=>new Date(m+'-15').toLocaleDateString([],{month:'short'})+' ’'+m.slice(2,4)), cw=ND==='north'?css('--ce'):css('--jp'), ca=ND==='north'?css('--jp'):css('--ce');
  P('pdmonth',[{x:ml,y:d.month.w,name:'pushed '+ND,type:'bar',marker:{color:cw},hovertemplate:'%{x}: %{y:.1f} thousand m³ '+ND+'<extra></extra>'},{x:ml,y:d.month.a,name:'pushed '+OD,type:'bar',marker:{color:ca},hovertemplate:'%{x}: %{y:.2f} thousand m³ '+OD+'<extra></extra>'}],
    base({barmode:'relative',bargap:.25,xaxis:{type:'category'},yaxis:{title:{text:'thousand m³ (+ '+ND+', − '+OD+')'},zeroline:true,zerolinecolor:css('--ink2')}}));
  const top=d.ranking.slice(0,8), rest=d.ranking.slice(8).reduce((a,r)=>a+r[1],0), labs=[...top.map(r=>r[0]),(d.ranking.length-top.length)+' smaller storms','All other days'], vals=[...top.map(r=>r[1]),rest,d.nonstorm];
  P('pdstorm',[{y:labs,x:vals,type:'bar',orientation:'h',marker:{color:labs.map((l,i)=>i>=top.length?css('--muted'):cw)},text:vals.map(v=>(v/d.total*100).toFixed(0)+'%'),textposition:'outside',cliponaxis:false,textfont:{color:css('--ink'),size:12},hovertemplate:'%{y}: %{x:.1f} thousand m³<extra></extra>'}],
    base({showlegend:false,margin:{l:120,r:40,t:6,b:40},yaxis:{autorange:'reversed',type:'category'},xaxis:{title:{text:'sand pushed '+ND+' (thousand m³)'},rangemode:'tozero'}}));
  P('p13b',[{x:d.sens.map(r=>r[0]),y:d.sens.map(r=>r[2]/1000),name:'Kamphuis',type:'scatter',mode:'lines+markers',line:{color:css('--ce'),width:2},marker:{size:7},hovertemplate:'%{x}°: %{y:+,.0f} thousand m³/yr<extra>Kamphuis (+ north)</extra>'},
    {x:d.sens.map(r=>r[0]),y:d.sens.map(r=>r[1]/1000),name:'CERC',type:'scatter',mode:'lines+markers',line:{color:css('--jp'),width:2,dash:'dot'},marker:{size:7},hovertemplate:'%{x}°: %{y:+,.0f} thousand m³/yr<extra>CERC (+ north)</extra>'}],
    base({margin:{l:56,r:12,t:24,b:40},xaxis:{title:{text:'direction the beach faces (°)'}},yaxis:{title:{text:'thousand m³/yr (+ north, − south)'},zeroline:true,zerolinecolor:css('--ink2')},
      shapes:[{type:'line',x0:N,x1:N,yref:'paper',y0:0,y1:1,line:{color:css('--grb'),width:2,dash:'dot'}}],annotations:[{x:N,yref:'paper',y:.04,xanchor:'left',xshift:4,text:'Camp Ellis beach (MGS survey)',showarrow:false,font:{size:11,color:css('--ink2')},bgcolor:css('--card')}]})); };
CH.shields=()=>{ const s=R.shields; if(!s) return; const m=s.month||{m:[],pct:[]}, ml=m.m.map(x=>new Date(x+'-15').toLocaleDateString([],{month:'short'})+' ’'+x.slice(2,4));
  P('p14',[{x:ml,y:m.pct,type:'bar',marker:{color:css('--ce')},text:m.pct.map(v=>v==null?'':v.toFixed(0)+'%'),textposition:'outside',cliponaxis:false,textfont:{color:css('--ink'),size:11},hovertemplate:'%{x}: sand moving %{y:.0f}% of hours<extra></extra>'}],
    base({showlegend:false,margin:{l:56,r:12,t:18,b:40},xaxis:{type:'category'},yaxis:{title:{text:'% of hours sand moves'},rangemode:'tozero'}})); };
CH.currents=()=>{ const c=R.currents; if(!c) return; const dirs=['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'], tot=c.rose.reduce((a,b)=>a+b,0);
  P('p15',[{x:c.x,y:c.y,text:c.t,type:'scatter',mode:'lines',line:{color:css('--ce'),width:2.2},hovertemplate:'%{text}: %{x:.0f} km E, %{y:.0f} km N<extra></extra>'},
    {x:[0],y:[0],type:'scatter',mode:'markers+text',text:['start'],textposition:'middle right',marker:{size:9,color:css('--ink2')},textfont:{color:css('--ink2')},hoverinfo:'skip'}],
    base({showlegend:false,xaxis:{title:{text:'km east'},scaleanchor:'y',scaleratio:1},yaxis:{title:{text:'km north'}}}));
  P('p15b',[{type:'barpolar',r:c.rose.map(v=>v/tot*100),theta:dirs,marker:{color:css('--ce'),line:{color:css('--card'),width:2}},hovertemplate:'toward %{theta}: %{r:.1f}% of hours<extra></extra>'}],
    base({showlegend:false,margin:{l:30,r:30,t:20,b:20},polar:{bgcolor:'rgba(0,0,0,0)',angularaxis:{direction:'clockwise',rotation:90,gridcolor:css('--grid'),color:css('--ink2')},radialaxis:{ticksuffix:'%',gridcolor:css('--grid'),color:css('--muted'),angle:90}}}));
  P('p15c',[{x:c.cw.w.map(Wm),y:c.cw.c,text:c.cw.t,type:'scatter',mode:'markers',marker:{size:7,color:css('--ce'),opacity:.6},hovertemplate:'%{text}: wind %{x:.1f} '+Wu()+', current %{y:.1f} cm/s<extra></extra>'}],
    base({showlegend:false,margin:{l:56,r:12,t:6,b:40},xaxis:{title:{text:'along-shore wind toward NNE ('+Wu()+')'},zeroline:true,zerolinecolor:css('--muted')},yaxis:{title:{text:'bottom current (cm/s)'},zeroline:true,zerolinecolor:css('--muted')}})); };
CH.ode=()=>{ const o=R.ode; if(!o) return; const rng=[o.t[0],o.t[o.t.length-1]];
  P('p17',[{x:o.rawt,y:o.raw,name:'Hourly',type:'scatter',mode:'lines',line:{color:css('--jp'),width:1},opacity:.3,hovertemplate:'%{y:.1f} PSU<extra>hourly</extra>'},
    {x:o.t,y:o.obs,name:'Tides averaged out',type:'scatter',mode:'lines',line:{color:css('--jp'),width:2.6},hovertemplate:'%{y:.1f} PSU<extra>tide-averaged</extra>'},
    {x:o.t,y:o.mod,name:'Model',type:'scatter',mode:'lines',line:{color:css('--ce'),width:2.2,dash:'dot'},hovertemplate:'%{y:.1f} PSU<extra>model</extra>'}],
    base({xaxis:{type:'date',range:rng},yaxis:{title:{text:'salinity (PSU)'},rangemode:'tozero'}}));
  P('p17b',[{x:o.qd.t,y:o.qd.v.map(Qc),type:'scatter',mode:'lines+markers',line:{color:css('--ce'),width:2},marker:{size:5},hovertemplate:'%{x|%b %d}: %{y:,.0f} '+Qu()+'<extra>Saco River</extra>'}],base({showlegend:false,margin:{l:56,r:12,t:6,b:36},xaxis:{type:'date',range:rng},yaxis:{title:{text:'river ('+Qu()+')'}}}));
  P('p17c',[{x:o.t,y:o.tr.map(Lm),type:'scatter',mode:'lines',line:{color:css('--ri'),width:2},hovertemplate:'%{x|%b %d}: %{y:.1f} '+Lu()+'<extra>tidal range</extra>'}],base({showlegend:false,margin:{l:56,r:12,t:6,b:38},xaxis:{type:'date',range:rng},yaxis:{title:{text:'tidal range ('+Lu()+')'}}}));
  const sc=o.sc, pick=f=>sc.tr.map((x,i)=>i).filter(i=>sc.ok[i]===f), pt=(f,n,c)=>{ const k=pick(f); return {x:k.map(i=>Lm(sc.tr[i])),y:k.map(i=>sc.sr[i]),text:k.map(i=>sc.d[i]),name:n,type:'scatter',mode:'markers',marker:{size:9,color:c,line:{color:css('--card'),width:2}},hovertemplate:'%{text}: tidal range %{x:.1f} '+Lu()+', swing %{y:.1f} PSU<extra></extra>'}; };
  const good=pick(true).map(i=>sc.tr[i]), xr=[Math.min(...good),Math.max(...good)];
  P('p18',[pt(true,'river low or normal',css('--jp')),pt(false,'river high',css('--ri')),
    {x:xr.map(Lm),y:xr.map(x=>o.inter+o.slope*x),name:'trend, river low or normal',type:'scatter',mode:'lines',line:{color:css('--ink2'),width:2,dash:'dash'},hoverinfo:'skip'}],
    base({xaxis:{title:{text:'tidal range ('+Lu()+')'}},yaxis:{title:{text:'salinity swing per tide (PSU)'},rangemode:'tozero'}}));
  const p=o.par, se=p.se, li=document.getElementById('odelist');
  if(li) li.innerHTML=[`τ = <b>${p.tau.toFixed(1)} ± ${se[0].toFixed(1)} days</b> (how fast salinity adjusts)`,`S_eq = <b>${p.Seq.toFixed(1)} ± ${se[1].toFixed(1)} PSU</b> at average flow and tide`,
    `b_Q = <b>${p.bq.toFixed(1)} ± ${se[2].toFixed(1)} PSU</b> per unit of ln(Q), or ${(p.bq*Math.LN2).toFixed(1)} PSU each time the flow doubles (Q̄ = ${p.Q0.toFixed(1)} m³/s)`,`b_T = <b>${p.bt>=0?'+':''}${p.bt.toFixed(1)} ± ${se[3].toFixed(1)} PSU per m</b> of tidal range (T̄R = ${p.TR0.toFixed(2)} m)`,
    `Fit: R² = ${p.R2.toFixed(2)}, typical error ${p.rmse.toFixed(1)} PSU. The ± values are honest error bars, widened because each step is so similar to the last.`].map(x=>'<li>'+x+'</li>').join(''); };
CH.same=()=>{ const e=R.events, m=R.msl; if(!e||!m||!document.getElementById('psame')) return; const r=e.records;
  const gap=(r.ft2024-r.ft1978)*0.3048, slr=m.slope*(r.y2024-r.y1978), rest=gap-slr, cv=x=>unit==='us'? x*39.37 : x*100, u=unit==='us'?'in':'cm';
  P('psame',[{y:[''],x:[cv(slr)],type:'bar',orientation:'h',name:'higher sea since 1978',marker:{color:css('--ce')},text:[cv(slr).toFixed(1)+' '+u+' · higher sea'],textposition:'inside',insidetextanchor:'middle',textfont:{color:'#fff',size:13},hovertemplate:'sea-level rise 1978→2024: %{x:.1f} '+u+'<extra></extra>'},
    {y:[''],x:[cv(rest)],type:'bar',orientation:'h',name:'bigger storm / tide',marker:{color:css('--jp')},text:[cv(rest).toFixed(1)+' '+u],textposition:'inside',insidetextanchor:'middle',textfont:{color:'#fff',size:13},hovertemplate:'storm and tide difference: %{x:.1f} '+u+'<extra></extra>'}],
    base({barmode:'stack',height:170,margin:{l:10,r:10,t:30,b:40},legend:{orientation:'h',y:1.35,x:0},xaxis:{title:{text:'how much higher the 2024 record was than 1978 ('+u+')'},range:[0,cv(gap)*1.02]},yaxis:{visible:false}})); };
CH.flood=()=>{ const f=R.flood; if(!f||!document.getElementById('pflood')) return;
  P('pflood',[{x:f.yr,y:f.days,type:'bar',marker:{color:css('--ce')},hovertemplate:'%{x}: %{y} days<extra>water reached the 12 ft minor flood level</extra>',name:'each year'},
    {x:f.dec.map(d=>d[0]+5),y:f.dec.map(d=>d[1]),type:'scatter',mode:'lines+markers',line:{color:css('--grb'),width:3,shape:'hvh'},marker:{size:6},name:'decade average',hovertemplate:'%{x:.0f}s: %{y:.1f} days per year<extra>decade average</extra>'}],
    base({bargap:.1,xaxis:{title:{text:'year'}},yaxis:{title:{text:'days the water reached 12 ft'},rangemode:'tozero'}})); };
CH.map=()=>{ if(!document.getElementById('pmap')||!R.coast) return; const k=Math.cos(43.46*Math.PI/180), tr=[];
  R.coast.lines.forEach(l=>tr.push({x:l.map(p=>p[0]),y:l.map(p=>p[1]),type:'scatter',mode:'lines',line:{color:css('--ink2'),width:1.3},hoverinfo:'skip',showlegend:false}));
  // the buoy colors follow the measurement picked with the buttons (salinity on pages without buttons)
  const mv=document.querySelector('.tabs')? v8 : 'sal_psu', B=R.coast.buoys.filter(b=>b[{sal_psu:'sal',temp_c:'tmp',do_mgl:'do'}[mv]]!=null);
  const MS={sal_psu:{f:'sal',cv:x=>x,u:'PSU',t:'salinity',w:'average salinity',d:1,cs:[[0,'#BFE0EC'],[1,'#163E70']]},
            temp_c:{f:'tmp',cv:T,u:Tu(),t:'water temperature',w:'average water temperature',d:1,cs:[[0,'#FCE6B6'],[0.5,'#F79026'],[1,'#860038']]},
            do_mgl:{f:'do',cv:x=>x,u:'mg/L',t:'dissolved oxygen',w:'average oxygen',d:1,cs:[[0,'#DDEB97'],[0.5,'#2E9B80'],[1,'#0E4A3C']]}}[mv];
  const sal=B.map(b=>MS.cv(b[MS.f])), spread=Math.max(...sal)-Math.min(...sal), padv=Math.max(spread*.25,.3);
  tr.push({x:[-70.3605],y:[43.4727],text:['Camp Ellis wave buoy'],type:'scatter',mode:'markers+text',textposition:'middle right',marker:{size:10,color:css('--muted'),symbol:'diamond'},textfont:{color:css('--ink2'),size:11},hoverinfo:'text',showlegend:false});
  tr.push({x:B.map(b=>b.lon),y:B.map(b=>b.lat),text:B.map(b=>`<b>${b.name}</b>`),type:'scatter',mode:'markers+text',textposition:B.map(b=>({'Jordan Point':'middle left','Wood Island':'bottom center','Old Orchard Beach':'middle right','Goose Rocks Beach':'middle right'})[b.name]||'top right'),
    textfont:{color:css('--ink'),size:12},marker:{size:20,color:sal,colorscale:MS.cs,cmin:Math.min(...sal)-padv,cmax:Math.max(...sal)+padv*.5,line:{color:css('--card'),width:2},
    colorbar:{title:{text:MS.t+' ('+MS.u+')',side:'right'},thickness:10,len:.55,y:.3}},customdata:sal,hovertemplate:'%{text}: '+MS.w+' %{customdata:.1f} '+MS.u+'<extra></extra>',showlegend:false});
  P('pmap',tr,base({margin:{l:4,r:4,t:4,b:4},xaxis:{visible:false,range:[-70.45,-70.29]},yaxis:{visible:false,range:[43.385,43.555],scaleanchor:'x',scaleratio:1/k},
    annotations:[{x:-70.33,y:43.505,text:'Saco Bay',showarrow:false,font:{size:13,color:css('--muted')}},{x:-70.415,y:43.452,text:'Saco River',showarrow:false,font:{size:11,color:css('--ink2')}},
      {x:-70.322,y:43.433,text:'Biddeford Pool',showarrow:false,font:{size:11,color:css('--ink2')}},{x:-70.398,y:43.522,text:'Old Orchard Beach',xanchor:'right',showarrow:false,font:{size:11,color:css('--ink2')}},
      {x:-70.292,y:43.389,text:'coastline © OpenStreetMap',showarrow:false,font:{size:9,color:css('--muted')},xanchor:'right'}].filter(a=>innerWidth>=620||a.text.startsWith('coastline'))})); };
// ---- added January 2027
const Im=m=>unit==='us'? m*39.3701 : m*100, Iu=()=>unit==='us'?'in':'cm', Pm=h=>unit==='us'? h*.02953 : h, Pu=()=>unit==='us'?'inHg':'hPa';
const halfBand=(x,q,f,col,ya)=>[{x,y:q[2].map(f),type:'scatter',mode:'lines',line:{width:0},hoverinfo:'skip',showlegend:false,yaxis:ya},{x,y:q[0].map(f),type:'scatter',mode:'lines',line:{width:0},fill:'tonexty',fillcolor:col,hoverinfo:'skip',showlegend:false,yaxis:ya}];
CH.storm=()=>{ const s=R.storm; if(!s) return; const tr=[], rows=[['wind',Wm,Wu(),'wind','#163E70','rgba(22,62,112,.14)','y',0],['hs',Lm,Lu(),'waves','#0096D6','rgba(0,150,214,.17)','y2',1],['pres',Pm,Pu(),'air pressure','#675894','rgba(103,88,148,.17)','y3',unit==='us'?2:0]];
  rows.forEach(([k,f,u,n,c,b,ya,d])=>{ tr.push(...halfBand(s.x,s[k],f,b,ya),{x:s.x,y:s[k][1].map(f),type:'scatter',mode:'lines',line:{color:c,width:3},yaxis:ya,customdata:s.x.map(h=>h===0?'at the peak':Math.abs(h)+' h '+(h<0?'before':'after')),hovertemplate:'%{customdata}: %{y:.'+d+'f} '+u+'<extra>'+n+'</extra>'}); });
  const g=css('--grid'), ax=(t,dom,x)=>Object.assign({title:{text:t},domain:dom,gridcolor:g,zeroline:false},x);
  P('pstorm',tr,base({showlegend:false,margin:{l:64,r:12,t:10,b:46},yaxis:ax('wind ('+Wu()+')',[.7,1],{rangemode:'tozero'}),yaxis2:ax('waves ('+Lu()+')',[.36,.64],{rangemode:'tozero'}),yaxis3:ax('pressure ('+Pu()+')',[0,.3]),
    xaxis:{anchor:'y3',title:{text:'hours before and after the biggest waves'},tickvals:[-48,-36,-24,-12,0,12,24,36,48],ticktext:['−48','−36','−24','−12','0','+12','+24','+36','+48'],gridcolor:g,zeroline:false},shapes:[{type:'line',x0:0,x1:0,yref:'paper',y0:0,y1:1,line:{color:css('--ink2'),width:1.5,dash:'dot'}}]})); };
CH.lag=()=>{ const g=R.lag, el=document.getElementById('plag'); if(!g||!el) return; const col={sun:['#FFC425','#231F20','#B98600'],air:['#F26649','#fff','#F26649'],shallow:['#2E9B80','#fff','#2E9B80'],soil:['#8A6A3B','#fff','#8A6A3B'],sea:['#163E70','#fff','#163E70']};
  const nm=n=>n.replace(/\{depth:(\d+)\}/g,(_,c)=>unit==='us'? Math.round(c/2.54)+' in' : c+' cm'), D=g.rows.map(r=>({...r,x:new Date(r.date+'T12:00')})), a=D[0].x, z=D[D.length-1].x; let h='<div class="lagm">';
  for(let y=a.getFullYear(),m=a.getMonth(); new Date(y,m,1)<=z; m++){ const d0=new Date(y,m,1), n=new Date(d0.getFullYear(),d0.getMonth()+1,0).getDate(), mine=D.filter(r=>r.x.getMonth()===d0.getMonth()&&r.x.getFullYear()===d0.getFullYear());
    h+='<div><h4>'+d0.toLocaleDateString('en-US',{month:'long'})+'</h4><div class="lagd">'+['S','M','T','W','T','F','S'].map(w=>'<small>'+w+'</small>').join('')+'<span style="background:none"></span>'.repeat(d0.getDay());
    for(let i=1;i<=n;i++){ const k=mine.filter(r=>r.x.getDate()===i); h+= k.length? `<span class="on" style="background:${[...new Set(k.map(r=>col[r.k][0]))].length>1?'linear-gradient(135deg,'+[...new Set(k.map(r=>col[r.k][0]))].map((c,j,A)=>c+' '+(j*100/A.length)+'% '+((j+1)*100/A.length)+'%').join(',')+')':col[k[0].k][0]};color:${col[k[0].k][2]}"><span style="background:none;color:${col[k[0].k][1]}">${i}</span></span>` : '<span>'+i+'</span>'; }
    h+='</div><ul class="lagl">'+mine.map(r=>`<li><i style="background:${col[r.k][0]}"></i><b>${r.x.toLocaleDateString('en-US',{month:'short',day:'numeric'})}</b><span>${nm(r.n)}</span></li>`).join('')+'</ul></div>'; }
  el.innerHTML=h+'</div>'; };
CH.baro=()=>{ const b=R.baro; if(!b) return; const w=document.getElementById('pbarow');
  if(w){ const arrow=(x,y,l,sw)=>`<path d="M${x} ${y}v${l}" stroke="#675894" stroke-width="${sw}" stroke-linecap="round"/><path d="M${x-sw*1.5} ${y+l-2}h${sw*3}l${-sw*1.5} ${sw*2}z" fill="#675894"/>`, dots=(x0,n)=>{ let o='',s=7; for(let i=0;i<n;i++){ s=(s*73+41)%997; const X=x0+s%250; s=(s*73+41)%997; o+=`<circle cx="${X}" cy="${44+s%78}" r="3.6" fill="#7DB7D2" opacity=".75"/>`; } return o; };
    w.innerHTML=`<svg class="whyb" viewBox="0 0 640 270" role="img" aria-label="Under high pressure the sea is pushed down. Under low pressure it bulges up."><rect width="640" height="270" rx="14" fill="#F3F9FB"/>${dots(40,64)}${dots(350,20)}
      <path d="M0 214C60 214 90 222 165 222S270 210 320 206S410 176 475 176S580 206 640 208V256Q640 270 626 270H14Q0 270 0 256Z" fill="#0097A0" opacity=".85"/><path d="M0 206H640" stroke="#231F20" stroke-width="1.6" stroke-dasharray="6 6" opacity=".55"/><text x="8" y="199" font-size="13" fill="#4E5E66" font-family="Figtree,sans-serif">usual level</text>
      ${arrow(105,132,58,7)}${arrow(165,132,62,7)}${arrow(225,132,54,7)}${arrow(445,128,22,3.5)}${arrow(505,128,22,3.5)}<path d="M232 243H372" stroke="#fff" stroke-width="4" stroke-linecap="round"/><path d="M370 235l14 8l-14 8z" fill="#fff"/>
      <g font-family="Figtree,sans-serif" fill="#231F20" text-anchor="middle"><text x="165" y="28" font-size="18" font-weight="800">High pressure: more air</text><text x="475" y="28" font-size="18" font-weight="800">Low pressure: less air</text><g fill="#fff" font-size="15" font-weight="700"><text x="130" y="248">pushed down</text><text x="475" y="212">bulges up</text></g></g></svg>`; }
  P('pbaro',[...halfBand(b.x.map(Pm),[b.lo,b.md,b.hi],Im,'rgba(0,150,214,.17)'),{x:b.x.map(Pm),y:b.md.map(Im),type:'scatter',mode:'lines+markers',line:{color:css('--ce'),width:3},marker:{size:8},hovertemplate:'%{x:.'+(unit==='us'?1:0)+'f} '+Pu()+': %{y:+.0f} '+Iu()+'<extra></extra>'}],
    base({showlegend:false,xaxis:{title:{text:'air pressure ('+Pu()+')'}},yaxis:{title:{text:'above the tide tables ('+Iu()+')'},zeroline:true,zerolinecolor:css('--muted')}})); };
CH.mud=()=>{ const m=R.mud; if(!m) return; const st={'Goose Rocks Beach':[css('--grb'),'triangle-up','solid',3],'Old Orchard Beach':[css('--fb'),'diamond','solid',3],'Wood Island':[css('--wi'),'square','dash',2.5],'Jordan Point':['#7A898F','circle','dot',2.5]}, el=document.getElementById('pmudm');
  if(el){ const p=m.map.pts, lab={'Old Orchard Beach':[14,5,'start'],'Jordan Point':[-4,-16,'end'],'Wood Island':[0,34,'middle'],'Goose Rocks Beach':[16,6,'start']};
    el.innerHTML=`<div class="mudm"><svg viewBox="0 0 ${m.map.w} ${m.map.h}" role="img" aria-label="Map of the four buoys"><rect width="100%" height="100%" fill="#ECE9E1"/><path d="${m.map.water}" fill="#8ECFD2" fill-rule="evenodd"/>${Object.entries(p).filter(([n])=>st[n]).map(([n,q])=>`<circle cx="${q[0]}" cy="${q[1]}" r="17" fill="${st[n][0]}" stroke="#fff" stroke-width="5"/>`).join('')}<path d="M${p.ce[0]} ${p.ce[1]-15}l15 15l-15 15l-15 -15z" fill="#163E70" stroke="#fff" stroke-width="4"/><text x="${p.ce[0]+26}" y="${p.ce[1]+9}" font-size="27" font-weight="700" font-family="Figtree,sans-serif" fill="#163E70">waves measured here</text></svg>
      <ul><li><i style="background:${st['Old Orchard Beach'][0]}"></i><span><b>Old Orchard Beach</b><br>just off an open beach</span></li><li><i style="background:${st['Goose Rocks Beach'][0]}"></i><span><b>Goose Rocks Beach</b><br>just off an open beach</span></li><li><i style="background:${st['Wood Island'][0]}"></i><span><b>Wood Island</b><br>farther out, in the path of the river’s water</span></li><li><i style="background:${st['Jordan Point'][0]}"></i><span><b>Jordan Point</b><br>inside the river, sheltered from waves</span></li></ul></div>`; }
  const f=x=>unit==='us'? (x*3.28084).toFixed(0) : x.toFixed(1), x=m.e.map((v,i)=> i===0?'under '+f(m.e[1]):i===m.e.length-1?'over '+f(v):f(v)+' to '+f(m.e[i+1]));
  P('pmud',Object.keys(st).map(n=>({x,y:m.s[n],name:n,type:'scatter',mode:'lines+markers',line:{color:st[n][0],width:st[n][3],dash:st[n][2]},marker:{size:9,symbol:st[n][1]},hovertemplate:'%{y:.1f} NTU<extra>'+n+'</extra>'})),
    base({xaxis:{title:{text:'wave height at Camp Ellis ('+Lu()+')'},type:'category'},yaxis:{title:{text:'cloudiness (NTU)'},rangemode:'tozero'}})); };
CH.pulse=()=>{ const p=R.pulse; if(!p) return; const c={'Jordan Point':['--jp','solid'],'Wood Island':['--wi','solid'],'Old Orchard Beach':['--fb','dash'],'Goose Rocks Beach':['--grb','dot']}, qm=Math.max(...p.q.map(v=>Qc(v[1]))), st=Math.pow(10,Math.floor(Math.log10(qm))), dt=[1,2,5].map(k=>k*st).concat([st/2]).sort((a,b)=>a-b).find(k=>qm/k<=4)||st;
  P('ppulse',[{type:'bar',x:p.q.map(v=>v[0]+' 12:00'),y:p.q.map(v=>Qc(v[1])),yaxis:'y2',name:'river flow',marker:{color:'rgba(125,183,210,.42)'},hovertemplate:'%{x|%b %-d}: %{y:,.0f} '+Qu()+'<extra>river flow</extra>'},
    ...Object.keys(c).map(n=>({x:p.t,y:p.s[n],name:n,type:'scatter',mode:'lines',line:{color:css(c[n][0]),width:2.4,dash:c[n][1]},hovertemplate:'%{x|%b %-d, %-I %p}: %{y:.1f} PSU<extra>'+n+'</extra>'}))],
    base({margin:{l:52,r:64,t:10,b:36},xaxis:{type:'date',tickformat:'%b %-d',nticks:innerWidth<620?5:9},yaxis:{title:{text:'salinity (PSU)'},range:[0,35],dtick:10,overlaying:'y2'},yaxis2:{title:{text:'river flow ('+Qu()+')'},side:'right',showgrid:false,range:[0,qm*1.12],dtick:dt,tickformat:',d'}})); };
function calc(){ const out=document.getElementById('calcout'); if(!out) return; const v=id=>parseFloat(document.getElementById(id).value);
  const W=v('c-w'),h=v('c-h'),U=v('c-u'),Q=v('c-q'),S=v('c-s'),dS=v('c-ds'),So=v('c-so'), om=2*Math.PI/(12.4206*3600), gg=9.81;
  if([W,h,U,Q,S,dS,So].some(x=>!isFinite(x)||x<=0)){ out.innerHTML='<tr><td>Enter a positive number in every box.</td></tr>'; return; }
  const L=2*U/om, grad=dS/L, A=W*h, Kx=Q*S/(A*grad), Ri=(gg*7.7e-4*So)*Q/(W*U**3), reg=Ri<0.08?'well mixed':Ri<0.8?'partially mixed':'strongly layered (salt wedge)';
  out.innerHTML=`<tr><th>Result</th><th>Value</th></tr><tr><td>How far the tide carries water (tidal excursion)</td><td>${(L/1000).toFixed(1)} km</td></tr>
   <tr><td>Salinity change along the estuary ∂S/∂x</td><td>${(grad*1000).toFixed(2)} PSU per km</td></tr><tr><td>Horizontal mixing K<sub>x</sub></td><td>${Kx.toLocaleString(undefined,{maximumFractionDigits:0})} m²/s</td></tr>
   <tr><td>Estuarine Richardson number Ri<sub>E</sub></td><td>${Ri.toFixed(2)}: <span class="regime">${reg}</span></td></tr><tr><td>Share of fresh water at Jordan Point</td><td>${(Math.max(0,1-S/So)*100).toFixed(0)}%</td></tr>`; }
document.querySelectorAll('#calc input').forEach(i=>i.addEventListener('input',calc));
document.querySelectorAll('.tabs button').forEach(b=>b.onclick=()=>{ v8=b.dataset.v; CH.anova(); CH.map(); });

function drawAll(){ texts(); for(const k in CH){ try{ CH[k](); }catch(e){ console.warn('chart',k,e); } } calc(); }
function setUnit(u){ unit=u; try{localStorage.setItem('une-units',u==='si'?'metric':'imperial')}catch(e){} drawAll(); }
document.getElementById('u-us').onclick=()=>setUnit('us'); document.getElementById('u-si').onclick=()=>setUnit('si');
function curTheme(){ const r=document.documentElement; return r.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); }
function syncTheme(){ const t=curTheme(); document.getElementById('th-light').setAttribute('aria-pressed',t==='light'); document.getElementById('th-dark').setAttribute('aria-pressed',t==='dark'); }
function setTheme(t){ document.documentElement.dataset.theme=t; try{localStorage.setItem('buoy-theme',t)}catch(e){} syncTheme(); drawAll(); }
document.getElementById('th-light').onclick=()=>setTheme('light'); document.getElementById('th-dark').onclick=()=>setTheme('dark');
try{ const t=localStorage.getItem('buoy-theme'); if(t) document.documentElement.dataset.theme=t; }catch(e){}
syncTheme();
matchMedia('(prefers-color-scheme: dark)').addEventListener('change',()=>{ syncTheme(); drawAll(); });
if (window.Plotly) drawAll(); else window.addEventListener('load',()=>window.Plotly&&drawAll());
