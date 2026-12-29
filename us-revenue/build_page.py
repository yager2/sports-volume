"""Write the US revenue page to docs/<PAGE_DIR>/: index.html plus data.enc.json, which holds
model.json and reported.csv encrypted with the dashboard passcode (NY_DASH_PASSWORD secret; see
state-gaming-tracker/tracker/pagecrypt.py). Nothing is written to docs unencrypted; without the
secret the data file is left as it is."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "state-gaming-tracker"))
from tracker import pagecrypt  # noqa: E402
from build_site import PAGE_DIR as STATE_DIR, USREV_DIR as PAGE_DIR  # noqa: E402

OUT = os.path.join(HERE, "..", "docs", PAGE_DIR)

PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
__HEAD__<title>Dashboard</title>
<style>
:root{color-scheme:dark;--ink:#e6f2ea;--line:#1f3f30;--bg:#0b1d15;--panel:#112a1f;--card:#143326;--ink:#e6f2ea;--mute:#93b3a2;--line:#1f3f30;--accent:#5fd38d;--slab:#e9c46a;--up:#6be29a;--down:#ff8a7a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:0 16px}header{background:var(--panel);border-bottom:1px solid var(--line);padding:14px 0}
h1{font-size:20px;margin:0}h2{font-size:17px;margin:28px 0 6px}h3{font-size:14px;margin:0 0 6px}a{color:var(--accent)}
.mute{color:var(--mute)}.small{font-size:12px}.tabs{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}
.tabs button{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:5px 10px;cursor:pointer}
.tabs button.on{background:var(--accent);color:#08170f;border-color:var(--accent)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:10px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px}
.big{font-size:24px;font-weight:700}.rng{color:var(--slab)}
table{border-collapse:collapse;width:100%;font-size:12.5px}th,td{padding:4px 6px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}th{color:var(--mute);font-weight:600}.scroll{overflow-x:auto}
.up{color:var(--up)}.down{color:var(--down)}svg text{fill:var(--mute);font-size:11px}
.leg{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--mute)}.leg i{display:inline-block;width:12px;height:3px;vertical-align:middle;margin-right:5px}
.note{background:var(--panel);border-left:3px solid var(--slab);padding:8px 12px;margin:8px 0;font-size:13px}
.co{border-left:4px solid var(--c);background:linear-gradient(90deg,color-mix(in srgb,var(--c) 10%,transparent),transparent 40%);border-radius:10px;padding:4px 16px 16px;margin:22px 0}
.co h2{display:flex;align-items:center;gap:10px}.dot{width:12px;height:12px;border-radius:50%;background:var(--c);display:inline-block}
.co .card{border-top:3px solid var(--c)}.co .card.tot{background:color-mix(in srgb,var(--c) 18%,var(--card))}
.nav{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}.nav a{text-decoration:none;color:var(--ink);border:1px solid var(--line);border-radius:20px;padding:3px 12px;font-size:13px}
.nav a.cc{border-color:var(--c);background:color-mix(in srgb,var(--c) 22%,transparent)}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:12px}
tr.cr td:first-child{border-left:4px solid var(--c);padding-left:8px;font-weight:600}
.inp{color:var(--slab)}.chip{font-size:11px;border:1px solid var(--line);border-radius:10px;padding:0 6px;color:var(--mute)}
details summary{cursor:pointer;margin:6px 0}
</style></head><body>
__LOCK__
<header><div class="wrap"><h1>US online revenue: state data vs reported</h1>
<div class="mute small">Estimates from state regulator data, checked against what the companies report to the SEC · <a href="../__STATE__/">← state tracker</a> · <a href="#" id="dlModel">model.json</a> · <a href="#" id="dlRep">reported revenue CSV</a></div>
<nav class="nav" id="nav"></nav></div></header>
<main class="wrap">
<h2>Estimate for <span id="curq"></span> at a glance</h2>
<div class="mute small" id="estnote"></div>
<div class="scroll"><table id="glance"></table></div>
<div id="cos"></div>
<h2 id="kal">Kalshi hold vs sportsbook hold</h2>
<div class="mute small">Each dot is a month: Kalshi straight hold (kalshi_hold_monthly.csv) against the company's sportsbook hold in states that report handle by operator. The line is what the model uses for months states haven't published yet.</div>
<div class="grid" id="kalgrid"></div>
<h2 id="src">Sources: reported revenue</h2>
<div id="srcs"></div>
<h2 id="how">Method and caveats</h2>
<div id="notes"></div>
</main>
<script>
const NOTES=[
"<b>State side.</b> Monthly GGR by operator from each state's own report (the same data as the tracker), mapped to parent company. Where a state reports only a total in a month, the company's share of that state from its first months of operator-level data is used; before a state's data starts (e.g. PA before Jul 2023), the month is back-filled from the company's other states. Columns <i>direct / share / back-filled</i> in model.json show the mix for every quarter.",
"<b>Reported side.</b> DraftKings: Sportsbook / iGaming revenue (company-wide, includes Ontario; 'Sports' from 2026 also includes retail and prediction markets). Flutter: US segment Sportsbook / iGaming (iGaming includes poker; PokerStars US is in International during 2024–Mar 2026). Rush Street: no casino/sports split is reported, so it is compared on total 'United States and Canada' revenue (includes Ontario and retail).",
"<b>Why revenue is below GGR.</b> Reported revenue is after promotional credits and (for iGaming) some state taxes are netted differently, and excludes Ontario on the state side. The ratio captures all of that; it moves slowly, so last year's ratio predicts this year's well.",
"<b>Current quarter.</b> Months states have published are used as reported. Missing months: the average of the last two published months × how that month compared with those two months a year and two years earlier (handle for sportsbook, GGR for casino). For sportsbook the hold is then swapped for the Kalshi-implied hold of the month (fit line above). Hide-one-month tests: casino months land within about 4–5%; sportsbook months within about 17% with the Kalshi hold vs 20–22% without it.",
"<b>Your inputs.</b> Other revenue and prediction-market contra-revenue for the current quarter are typed in by hand (us-revenue/data/adjustments.csv) and shown in yellow; they are added to the state-based sportsbook and iGaming estimates to give total US revenue. The range covers the state-based parts only.",
"<b>Range.</b> Combines the backtest error of the revenue ratio with the error of the estimated months (weighted by how much of the quarter is estimated).",
"<b>Checks and gaps.</b> Flutter: 2024 and 2025 quarters add exactly to the full-year US figures in the FY2025 10-K; Q4 2023 is that 10-K's FY2023 column minus Q1–Q3 2023, and its total ($1,408M) matches the Q4 2024 earnings release. Flutter 2022 quarters are not on EDGAR (it filed in the US only from 2024). Rush Street: every year's Q1–Q3 add exactly to the nine-month figure printed in that year's Q3 10-Q; Q4s are not used because the annual geographic split could not be read. DraftKings: 2023–2025 from the quarterly tables in its 10-Ks; Q1 2026 read word for word; from Q2 2026 'Sports' includes prediction markets (moved from Other), which state data does not cover. Ontario is in reported revenue but not in state data."];
const $=s=>document.querySelector(s),M=v=>v==null?"–":(v<0?"−$":"$")+Math.round(Math.abs(v/1e6)).toLocaleString("en-US")+"M",P=v=>v==null?"–":(v>=0?"+":"")+(v*100).toFixed(1)+"%",esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const CO={DKNG:{n:"DraftKings",c:"#53b83a"},FLUT:{n:"FanDuel (Flutter US)",c:"#1e8fff"},RSI:{n:"Rush Street (BetRivers)",c:"#9b6bff"}};
const NAME=Object.fromEntries(Object.entries(CO).map(([k,v])=>[k,v.n])),PROD={igaming:"iGaming",osb:"Sportsbook",online:"Online total"};
let D,R;
let LA=null;
PAGE_LOCK.data().then(x=>{D=x.model;LA=x.latam||null;R=parseCSV(x.reported_csv);draw();$("#dlModel").onclick=e=>{e.preventDefault();PAGE_LOCK.saveText("model.json",JSON.stringify(x.model,null,1),"application/json")};$("#dlRep").onclick=e=>{e.preventDefault();PAGE_LOCK.saveText("reported.csv",x.reported_csv,"text/csv")}});
function parseCSV(t){const L=[];let row=[],f="",q=false;for(let i=0;i<t.length;i++){const c=t[i];if(q){if(c=='"'){if(t[i+1]=='"'){f+='"';i++}else q=false}else f+=c}else if(c=='"')q=true;else if(c==","){row.push(f);f=""}else if(c=="\n"){row.push(f);L.push(row);row=[];f=""}else if(c!="\r")f+=c}if(f||row.length){row.push(f);L.push(row)}const h=L.shift();return L.filter(r=>r.length==h.length).map(r=>Object.fromEntries(h.map((k,i)=>[k,r[i]])))}
function lineChart(el,qs,series,o={}){const W=o.w||1100,H=o.h||260,l=60,r=10,t=10,b=26;let vals=series.flatMap(s=>s.v).filter(v=>v!=null);let mx=Math.max(...vals),mn=o.zero===false?Math.min(...vals):0;if(o.zero===false){const p=(mx-mn)*.1;mx+=p;mn-=p}
const x=i=>l+(W-l-r)*(qs.length<2?.5:i/(qs.length-1)),y=v=>t+(H-t-b)*(1-(v-mn)/(mx-mn||1));let g="";for(let k=0;k<=4;k++){const v=mn+(mx-mn)*k/4;g+=`<line x1="${l}" x2="${W-r}" y1="${y(v)}" y2="${y(v)}" stroke="#1f3f30"/><text x="${l-6}" y="${y(v)+4}" text-anchor="end">${o.fmt?o.fmt(v):(v/1e6).toFixed(0)}</text>`}
qs.forEach((q,i)=>{if(qs.length<(o.w?8:14)||i%(o.w?3:2)==0)g+=`<text x="${x(i)}" y="${H-8}" text-anchor="middle">${q.replace("Q"," Q")}</text>`});
for(const s of series){let d="",pen=false;s.v.forEach((v,i)=>{if(v==null){pen=false;return}d+=(pen?"L":"M")+x(i)+","+y(v);pen=true});g+=`<path d="${d}" fill="none" stroke="${s.c}" stroke-width="${s.w||2}" ${s.dash?'stroke-dasharray="5 4"':""}/>`;s.v.forEach((v,i)=>{if(v!=null)g+=`<circle cx="${x(i)}" cy="${y(v)}" r="${s.r||2.5}" fill="${s.c}"><title>${qs[i]} ${s.n}: ${o.fmt?o.fmt(v):M(v)}</title></circle>`})}
el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" width="100%">${g}</svg>`}
const cls=e=>e==null?"":Math.abs(e)<.05?"up":Math.abs(e)>.1?"down":"";
const mean=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:null;
const cur=t=>D.current.filter(c=>c.ticker==t&&c.estimate_final),tot=t=>(D.totals||[]).find(x=>x.ticker==t);
const ly=(t,p)=>{const q=D.current[0].quarter.replace(/^(\d{4})/,y=>y-1),r=R.find(x=>x.ticker==t&&x.product==p&&x.quarter==q);return r?+r.revenue:null};
const vs=(v,l)=>l?`<span class="${v>=l?"up":"down"}">${P(v/l-1)}</span>`:"–";
function draw(){const q=D.current[0].quarter;$("#curq").textContent=q.replace("Q"," Q");
 const km=Object.keys(D.kalshi_month).slice(-1)[0];
 $("#estnote").innerHTML=`State-based figures use every month states have published so far; missing months are estimated (yellow). Latest Kalshi month: ${km}, straight hold ${(D.kalshi_month[km]*100).toFixed(2)}%. Yellow amounts are your inputs.`;
 $("#nav").innerHTML=Object.entries(CO).map(([t,c])=>`<a class="cc" style="--c:${c.c}" href="#co-${t}">${c.n}</a>`).join("")+`<a href="#kal">Kalshi hold</a><a href="#src">Sources</a><a href="#how">Method</a>`;
 // at a glance: one row per company
 $("#glance").innerHTML=`<tr><th>Company</th><th>Total US revenue</th><th>Range</th><th>vs ${q.replace(/^(\d{4})/,y=>y-1).replace("Q"," Q")}</th><th>Sportsbook</th><th>iGaming</th><th>Other</th></tr>`+Object.keys(CO).map(t=>{const T=tot(t),c=Object.fromEntries(cur(t).map(x=>[x.product,x]));
  if(T)return`<tr class="cr" style="--c:${CO[t].c}"><td>${CO[t].n}</td><td><b>${M(T.estimate)}</b></td><td class="mute">${M(T.range_low)} – ${M(T.range_high)}</td><td>${vs(T.estimate,T.last_year.total)}</td><td>${M(T.sportsbook_net)}</td><td>${M(c.igaming&&c.igaming.estimate_final)}</td><td class="inp">${M(T.other)}</td></tr>`;
  const o=c.online;return o?`<tr class="cr" style="--c:${CO[t].c}"><td>${CO[t].n}</td><td><b>${M(o.estimate_final)}</b> <span class="chip">US + Canada online</span></td><td class="mute">${M(o.range_low)} – ${M(o.range_high)}</td><td>${vs(o.estimate_final,ly(t,"online"))}</td><td colspan="3" class="mute small">Rush Street reports no sportsbook / casino split</td></tr>`:""}).join("");
 $("#cos").innerHTML=Object.keys(CO).map(section).join("");
 Object.keys(CO).forEach(t=>prods(t).forEach(p=>drawChart(t,p)));
 drawLatam();drawKal();drawSrc();$("#notes").innerHTML=NOTES.map(n=>`<div class="note">${n}</div>`).join("")}
const prods=t=>t=="RSI"?["online"]:["osb","igaming"];
function section(t){const c=CO[t],T=tot(t),C=Object.fromEntries(cur(t).map(x=>[x.product,x])),q=D.current[0].quarter;
 let tiles="";
 if(T){tiles+=`<div class="card tot"><h3>Total US revenue</h3><div class="big">${M(T.estimate)}</div><div class="small mute">range ${M(T.range_low)} – ${M(T.range_high)}</div><div class="small">vs ${T.last_year_quarter.replace("Q"," Q")} reported ${M(T.last_year.total)}: ${vs(T.estimate,T.last_year.total)}</div></div>`}
 for(const p of prods(t)){const x=C[p];if(!x)continue;const contra=T&&p=="osb"?T.parts.filter(z=>z.applies_to=="osb"):[];const net=x.estimate_final+contra.reduce((a,z)=>a+z.amount,0);
  tiles+=`<div class="card"><h3>${PROD[p]}</h3><div class="big">${M(contra.length?net:x.estimate_final)}</div><div class="small mute">range ${M(x.range_low+(net-x.estimate_final))} – ${M(x.range_high+(net-x.estimate_final))}</div>${contra.map(z=>`<div class="small inp">incl. ${M(z.amount)} ${esc(z.label.toLowerCase())}</div>`).join("")}<div class="small mute">State GGR ${M(x.state_ggr)} (${Math.round(x.estimated_part/x.state_ggr*100)}% estimated) × ${x.ratio_used.toFixed(3)} (${x.method})</div><div class="small">vs last year ${vs(contra.length?net:x.estimate_final,ly(t,p))}</div></div>`}
 if(T)tiles+=`<div class="card"><h3>Other revenue</h3><div class="big inp">${M(T.other)}</div><div class="small mute">your input · ${esc(T.parts.filter(z=>z.applies_to=="other").map(z=>z.label).join(", "))}</div><div class="small">vs last year ${M(T.last_year.other)}: ${vs(T.other,T.last_year.other)}</div></div>`;
 const build=T?`<h3 style="margin-top:14px">How the total adds up</h3><table style="max-width:560px">${T.parts.map(z=>`<tr><td class="${z.kind=="input"?"inp":""}">${esc(z.label)}${z.kind=="input"?' <span class="chip">your input</span>':""}</td><td class="${z.kind=="input"?"inp":""}">${M(z.amount)}</td></tr>`).join("")}<tr><td><b>Total US revenue</b></td><td><b>${M(T.estimate)}</b></td></tr></table>`:"";
 const ms=[...new Set(Object.values(C).flatMap(x=>Object.keys(x.months)))].sort();
 const mt=`<h3 style="margin-top:14px">State GGR by month ($M)</h3><div class="scroll"><table><tr><th></th>${ms.map(m=>`<th>${m}</th>`).join("")}<th>Quarter</th></tr>${prods(t).filter(p=>C[p]).map(p=>`<tr><td>${PROD[p]}</td>${ms.map(m=>{const e=C[p].est_months[m]>0;return`<td class="${e?"rng":""}" title="${e?"estimated":"published by states"}">${M(C[p].months[m])}${e?" est":""}</td>`}).join("")}<td>${M(C[p].state_ggr)}</td></tr>`).join("")}</table></div>`;
 const charts=prods(t).map(p=>{const r=D.rows.filter(x=>x.ticker==t&&x.product==p&&x.error!=null),e=r.map(x=>Math.abs(x.error));
  return`<div><h3>${PROD[p]}: state estimate vs reported</h3><div class="leg"><span><i style="background:${c.c}"></i>Reported</span><span><i style="background:#e9c46a"></i>Estimate</span><span><i style="background:#93b3a2"></i>State GGR</span></div><div id="ch-${t}-${p}"></div><div class="small mute">Average miss ${e.length?(mean(e)*100).toFixed(1)+"%":"–"} over ${e.length} quarters · within 5% in ${e.filter(x=>x<.05).length}</div>${qtable(t,p)}</div>`}).join("");
 return`<section class="co" id="co-${t}" style="--c:${c.c}"><h2><span class="dot"></span>${c.n} · ${q.replace("Q"," Q")}</h2><div class="grid">${tiles}</div>${build}${mt}<h3 style="margin-top:18px">Track record</h3><div class="two">${charts}</div>${t=="RSI"?latam():""}</section>`}
function latam(){if(!LA)return"";const n=LA.next,s=LA.summary,h=LA.history,last=h[h.length-1],ly=h.find(r=>r.quarter==n.quarter.replace(/^(\d{4})/,y=>y-1)),Q=x=>x.replace("Q"," Q"),k=v=>Math.round(v/1000)+"k",lk=v=>v==null?"–":(v>=0?"+":"")+(v*100).toFixed(1)+" pts";
 const tiles=`<div class="card tot"><h3>Latin America revenue</h3><div class="big">${M(n.estimate)}</div><div class="small mute">range ${M(n.range_low)} – ${M(n.range_high)} (±${(n.range_pct*100).toFixed(0)}%, the backtest's average miss)</div><div class="small">vs ${ly?Q(ly.quarter):""} reported ${ly?M(ly.revenue_k*1000):"–"}: ${ly?vs(n.estimate,ly.revenue_k*1000):"–"}</div><div class="small mute">Colombia, Mexico and Peru · not in the US total above</div></div>
 <div class="card"><h3>Users × revenue per user</h3><div class="big">${M(n.mau_arp)}</div><div class="small mute">${k(n.mau)} monthly users (${Q(last.quarter)} ${k(+last.mau)} × the usual Q4 lift) × $${n.arpmau.toFixed(2)} a month × 3</div><div class="small mute">$${(+last.arpmau).toFixed(0)} in ${Q(last.quarter)}, ${n.arpmau<+last.arpmau?"cut":"raised"} ${Math.abs((n.arpmau/+last.arpmau-1)*100).toFixed(1)}% for soccer results</div></div>
 <div class="card"><h3>Same as last quarter</h3><div class="big">${M(n.naive)}</div><div class="small mute">${Q(last.quarter)} reported</div><div class="small mute">On its own this runs ~${Math.abs(s.naive.bias*100).toFixed(0)}% low: the business keeps growing</div></div>
 <div class="card"><h3>Soccer luck (book's view)</h3><div class="big ${n.luck>=0?"up":"down"}">${lk(n.luck)}</div><div class="small mute">${Q(n.quarter)} so far vs ${lk(n.luck_prev)} in ${Q(last.quarter)}. Negative = results favoured bettors.</div><div class="small mute">~${n.luck_elasticity.toFixed(1)}% revenue per user per point</div></div>`;
 const lift=n.mau/+last.mau,luckCh=n.luck-n.luck_prev,arpCh=n.arpmau/+last.arpmau-1;
 const how=`<h3 style="margin-top:14px">How the estimate is calculated</h3><table style="max-width:760px">
 <tr><th style="text-align:left">Step</th><th style="text-align:left">Working</th><th>Result</th></tr>
 <tr><td style="text-align:left">1. Users</td><td style="text-align:left" class="small">${Q(last.quarter)} monthly users ${k(+last.mau)} × ${lift.toFixed(2)} (median Q3 → Q4 change in past years)</td><td>${k(n.mau)}</td></tr>
 <tr><td style="text-align:left">2. Revenue per user</td><td style="text-align:left" class="small">${Q(last.quarter)} $${(+last.arpmau).toFixed(2)} × e<sup>${n.luck_elasticity.toFixed(2)} × (${lk(n.luck)} − ${lk(n.luck_prev)})</sup> soccer-luck change of ${(luckCh*100).toFixed(1)} pts → ${arpCh>=0?"+":""}${(arpCh*100).toFixed(1)}%</td><td>$${n.arpmau.toFixed(2)}</td></tr>
 <tr><td style="text-align:left">3. Users × revenue per user</td><td style="text-align:left" class="small">${k(n.mau)} × $${n.arpmau.toFixed(2)} × 3 months</td><td>${M(n.mau_arp)}</td></tr>
 <tr><td style="text-align:left">4. Same as last quarter</td><td style="text-align:left" class="small">${Q(last.quarter)} reported Latin America revenue</td><td>${M(n.naive)}</td></tr>
 <tr><td style="text-align:left"><b>5. Estimate</b></td><td style="text-align:left" class="small">average of 3 and 4: (${M(n.mau_arp)} + ${M(n.naive)}) ÷ 2</td><td><b>${M(n.estimate)}</b></td></tr>
 <tr><td style="text-align:left">6. Range</td><td style="text-align:left" class="small">± ${(n.range_pct*100).toFixed(1)}%, this method's average miss in past quarters (leaving out the two Colombian tax-change quarters)</td><td>${M(n.range_low)} – ${M(n.range_high)}</td></tr></table>
 <div class="small mute" style="max-width:760px">Why average? Step 4 alone has run ~${Math.abs(s.naive.bias*100).toFixed(0)}% low (the business keeps growing); step 3 alone is unbiased but noisier (${(s.mau_arp.mape*100).toFixed(0)}% average miss). The average missed by ${(s.blend.mape*100).toFixed(1)}% on average over ${s.blend.n} quarters. Soccer luck = the hold a typical favourite-heavy book would have made at fair closing odds, from football-data.co.uk (Liga MX + Europe's top five leagues); the ${n.luck_elasticity.toFixed(1)} sensitivity is fitted on past quarters within each Colombian tax regime.</div>`;
 const tab=`<details><summary class="small mute">Quarter by quarter (users, revenue per user, forecasts)</summary><div class="scroll"><table><tr><th>Quarter</th><th>Reported</th><th>Users (MAU)</th><th>$/user/month</th><th>Forecast</th><th>Miss</th><th>Soccer luck</th><th style="text-align:left">Source</th></tr>${h.slice().reverse().map(r=>{const b=LA.backtest.find(x=>x.quarter==r.quarter),ok=b&&b.blend!=null;return`<tr><td>${r.quarter}</td><td>${M(r.revenue_k*1000)}</td><td>${r.mau?k(+r.mau):"–"}</td><td>${r.arpmau?"$"+(+r.arpmau).toFixed(0):"–"}</td><td>${ok?M(b.blend):"–"}</td><td class="${ok?cls(b.err_blend):""}">${ok?P(b.err_blend):"–"}</td><td>${lk(LA.luck_quarterly[r.quarter])}</td><td style="text-align:left;white-space:normal" class="small mute">${esc(r.source)}</td></tr>`}).join("")}</table></div></details>`;
 return`<h3 style="margin-top:22px">Latin America (Colombia, Mexico, Peru) · ${Q(n.quarter)} estimate</h3><div class="grid">${tiles}</div>${how}
 <div class="leg" style="margin-top:10px"><span><i style="background:#9b6bff"></i>Reported</span><span><i style="background:#e9c46a"></i>Forecast made a quarter ahead</span></div><div id="ch-latam"></div>
 <div class="small mute">Forecast = average of "users × revenue per user" and "same as last quarter". Average miss ${(s.blend.mape*100).toFixed(1)}% over ${s.blend.n} quarters (${(s.blend.mape_ex_tax_switch*100).toFixed(1)}% leaving out Q1 2025 and Q1 2026, when Colombian tax changes moved bonusing). Q4s are the 10-K full year minus the 10-Q nine months.</div>${tab}
 <div class="note small">The biggest driver is Colombian tax policy, not sport: the 2025 deposit VAT (heavy bonusing; revenue per user fell from $39 to $27) and its replacement by a 16% GGR tax in 2026 (revenue per user jumped to $54). Watch tax news and management's bonusing comments first. Soccer luck uses football-data.co.uk results and closing odds (Liga MX + Europe's top five leagues).</div>`}
function drawLatam(){if(!LA||!$("#ch-latam"))return;const h=LA.history,qs=h.map(r=>r.quarter).concat([LA.next.quarter]);
 const rep=h.map(r=>r.revenue_k*1000).concat([null]),f=qs.map(q=>{const b=LA.backtest.find(x=>x.quarter==q);return b&&b.blend!=null?b.blend:null});f[f.length-1]=LA.next.estimate;
 lineChart($("#ch-latam"),qs,[{n:"Reported",v:rep,c:"#9b6bff",w:2.5,r:3.5},{n:"Forecast",v:f,c:"#e9c46a",dash:1}],{h:230})}
function qtable(t,p){const rows=D.rows.filter(r=>r.ticker==t&&r.product==p);
 return`<details><summary class="small mute">Quarter by quarter</summary><div class="scroll"><table><tr><th>Quarter</th><th>State GGR</th><th>Reported</th><th>Ratio</th><th>Estimate</th><th>Miss</th><th></th></tr>${rows.slice().reverse().map(r=>`<tr><td>${r.quarter}</td><td>${M(r.state_ggr)}</td><td>${M(r.reported)}</td><td>${r.ratio?r.ratio.toFixed(3):"–"}</td><td>${M(r.estimate)}</td><td class="${cls(r.error)}">${P(r.error)}</td><td>${r.source?`<a href="${esc(r.source)}" target="_blank" rel="noopener">filing</a>`:""}</td></tr>`).join("")}</table></div></details>`}
function drawChart(t,p){const rows=D.rows.filter(r=>r.ticker==t&&r.product==p),c=D.current.find(x=>x.ticker==t&&x.product==p),qs=rows.map(r=>r.quarter);
 const est=rows.map(r=>r.estimate);if(c){const i=qs.indexOf(c.quarter);if(i>=0)est[i]=c.estimate_final}
 const ggr=rows.map(r=>c&&r.quarter==c.quarter?c.state_ggr:r.state_ggr);
 lineChart($(`#ch-${t}-${p}`),qs,[{n:"State GGR",v:ggr,c:"#93b3a2",w:1.5,dash:1},{n:"Reported",v:rows.map(r=>r.reported),c:CO[t].c,w:2.5,r:3.5},{n:"Estimate",v:est,c:"#e9c46a"}],prods(t).length>1?{w:540,h:230}:{h:230})}
function drawKal(){$("#kalgrid").innerHTML=Object.entries(D.kalshi_fit).map(([t,f])=>{const col=CO[t].c,W=360,H=240,l=40,b=28,pts=f.points,xs=pts.map(p=>p[1]),ys=pts.map(p=>p[2]),x0=Math.min(...xs)*.9,x1=Math.max(...xs)*1.05,y0=Math.min(...ys)*.9,y1=Math.max(...ys)*1.05,X=v=>l+(W-l-8)*(v-x0)/(x1-x0),Y=v=>8+(H-8-b)*(1-(v-y0)/(y1-y0));
 let g=`<line x1="${X(x0)}" x2="${X(x1)}" y1="${Y(f.a+f.b*x0)}" y2="${Y(f.a+f.b*x1)}" stroke="#e9c46a" stroke-width="2"/>`;pts.forEach(p=>g+=`<circle cx="${X(p[1])}" cy="${Y(p[2])}" r="4" fill="${col}"><title>${p[0]}: Kalshi ${(p[1]*100).toFixed(2)}%, ${t} ${(p[2]*100).toFixed(1)}%</title></circle>`);
 g+=`<text x="${l}" y="${H-6}">Kalshi straight hold ${(x0*100).toFixed(1)}% → ${(x1*100).toFixed(1)}%</text><text x="4" y="14">${(y1*100).toFixed(0)}%</text><text x="4" y="${H-b}">${(y0*100).toFixed(0)}%</text>`;
 return`<div class="card" style="border-top:3px solid ${col}"><h3>${CO[t].n}</h3><svg viewBox="0 0 ${W} ${H}" width="100%">${g}</svg><div class="small mute">book hold = ${(f.a*100).toFixed(1)}% + ${f.b.toFixed(2)} × Kalshi · r = ${f.r.toFixed(2)} · ${f.n} months</div></div>`}).join("")}
function drawSrc(){$("#srcs").innerHTML=Object.keys(CO).map(t=>{const rows=R.filter(r=>r.ticker==t&&(r.product!="online"||t=="RSI")).sort((a,b)=>b.quarter.localeCompare(a.quarter));
 return`<details style="border-left:4px solid ${CO[t].c};padding-left:10px;margin:6px 0"><summary>${CO[t].n}: ${rows.length} figures from SEC filings</summary><div class="scroll"><table><tr><th>Quarter</th><th>Line item (as printed)</th><th>Revenue</th><th>Filing</th><th>Notes</th></tr>${rows.map(r=>`<tr><td>${r.quarter}</td><td>${esc(r.line_item)}</td><td>${M(+r.revenue)}</td><td><a href="${esc(r.source_url)}" target="_blank" rel="noopener">${esc(r.source_url.split("/").pop())}</a></td><td style="text-align:left;white-space:normal" class="small mute">${esc(r.note)}</td></tr>`).join("")}</table></div></details>`}).join("")}
</script></body></html>
"""


def main():
    os.makedirs(OUT, exist_ok=True)
    page = (PAGE.replace("__HEAD__", pagecrypt.HEAD_META).replace("__LOCK__", pagecrypt.lock_html("usrevDashKey"))
            .replace("__STATE__", STATE_DIR))
    with open(os.path.join(OUT, "index.html"), "w") as f:
        f.write(page)
    data = {"model": json.load(open(os.path.join(HERE, "data", "model.json"))),
            "reported_csv": open(os.path.join(HERE, "data", "reported.csv"), encoding="utf-8", newline="").read()}
    lat = os.path.join(HERE, "latam", "latam_model.json")
    if os.path.exists(lat):
        data["latam"] = json.load(open(lat))
    print("encrypted page data written:", pagecrypt.publish(OUT, data))


if __name__ == "__main__":
    main()
