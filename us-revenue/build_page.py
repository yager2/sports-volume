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
</style></head><body>
__LOCK__
<header><div class="wrap"><h1>US online revenue: state data vs reported</h1>
<div class="mute small">DraftKings, Flutter (FanDuel) and Rush Street Interactive · <a href="../__STATE__/">← state tracker</a> · <a href="#" id="dlModel">model.json</a> · <a href="#" id="dlRep">reported revenue CSV</a></div></div></header>
<main class="wrap">

<h2 id="est">Estimate for <span id="curq"></span></h2>
<div class="mute small" id="estnote"></div>
<div class="grid" id="tiles"></div>
<h3 style="margin-top:14px">Where the estimate comes from, by month (state GGR, $M)</h3>
<div class="scroll"><table id="mtab"></table></div>

<h2 id="bt">How close state data gets to reported revenue</h2>
<div class="mute small">Each quarter: company GGR added up across the states it operates in, then multiplied by the revenue ÷ GGR ratio of earlier quarters (only quarters already reported before that one). The gap to what the company then reported is the out-of-sample error.</div>
<div class="tabs" id="btabs"></div>
<div class="leg"><span><i style="background:#5fd38d"></i>Reported revenue</span><span><i style="background:#e9c46a"></i>Estimate (state GGR × prior ratio)</span><span><i style="background:#93b3a2"></i>State GGR</span></div>
<div id="btchart"></div>
<div class="leg"><span><i style="background:#7fb8ff"></i>Revenue ÷ state GGR</span></div>
<div id="ratiochart"></div>
<div class="scroll"><table id="bttab"></table></div>

<h2 id="err">Error summary</h2>
<div class="scroll"><table id="errtab"></table></div>

<h2 id="kal">Kalshi hold vs sportsbook hold</h2>
<div class="mute small">Each dot is a month: Kalshi straight hold (your file, kalshi_hold_monthly.csv) against the company's sportsbook hold in the states that report handle by operator. The line is what the model uses for months states haven't published yet.</div>
<div class="grid" id="kalgrid"></div>

<h2 id="src">Sources: reported revenue</h2>
<details><summary class="mute">Every reported figure used, with a link to the SEC filing it came from (click to open)</summary><div class="scroll"><table id="srctab"></table></div></details>

<h2 id="how">Method and caveats</h2>
<div id="notes"></div>
</main>
<script>
const NOTES=[
"<b>State side.</b> Monthly GGR by operator from each state's own report (the same data as the tracker), mapped to parent company. Where a state reports only a total in a month, the company's share of that state from its first months of operator-level data is used; before a state's data starts (e.g. PA before Jul 2023), the month is back-filled from the company's other states. Columns <i>direct / share / back-filled</i> in model.json show the mix for every quarter.",
"<b>Reported side.</b> DraftKings: Sportsbook / iGaming revenue (company-wide, includes Ontario; 'Sports' from 2026 also includes retail and prediction markets). Flutter: US segment Sportsbook / iGaming (iGaming includes poker; PokerStars US is in International during 2024–Mar 2026). Rush Street: no casino/sports split is reported, so it is compared on total 'United States and Canada' revenue (includes Ontario and retail).",
"<b>Why revenue is below GGR.</b> Reported revenue is after promotional credits and (for iGaming) some state taxes are netted differently, and excludes Ontario on the state side. The ratio captures all of that; it moves slowly, so last year's ratio predicts this year's well.",
"<b>Current quarter.</b> Months states have published are used as reported. Missing months: the average of the last two published months × how that month compared with those two months a year and two years earlier (handle for sportsbook, GGR for casino). For sportsbook the hold is then swapped for the Kalshi-implied hold of the month (fit line above). Hide-one-month tests: casino months land within about 4–5%; sportsbook months within about 17% with the Kalshi hold vs 20–22% without it.",
"<b>Range.</b> Combines the backtest error of the revenue ratio with the error of the estimated months (weighted by how much of the quarter is estimated).",
"<b>Checks and gaps.</b> Flutter: 2024 and 2025 quarters add exactly to the full-year US figures in the FY2025 10-K; Q4 2023 is that 10-K's FY2023 column minus Q1–Q3 2023, and its total ($1,408M) matches the Q4 2024 earnings release. Flutter 2022 quarters are not on EDGAR (it filed in the US only from 2024). Rush Street: every year's Q1–Q3 add exactly to the nine-month figure printed in that year's Q3 10-Q; Q4s are not used because the annual geographic split could not be read. DraftKings: 2023–2025 from the quarterly tables in its 10-Ks; Q1 2026 read word for word; from Q2 2026 'Sports' includes prediction markets (moved from Other), which state data does not cover. Ontario is in reported revenue but not in state data."];
const $=s=>document.querySelector(s),M=v=>v==null?"–":"$"+(v/1e6).toFixed(0)+"M",P=v=>v==null?"–":(v>=0?"+":"")+(v*100).toFixed(1)+"%",esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const NAME={DKNG:"DraftKings",FLUT:"Flutter (FanDuel US)",RSI:"Rush Street"},PROD={igaming:"iGaming",osb:"Sportsbook",online:"Online total"};
let D,R,sel=null;
PAGE_LOCK.data().then(x=>{D=x.model;R=parseCSV(x.reported_csv);draw();$("#dlModel").onclick=e=>{e.preventDefault();PAGE_LOCK.saveText("model.json",JSON.stringify(x.model,null,1),"application/json")};$("#dlRep").onclick=e=>{e.preventDefault();PAGE_LOCK.saveText("reported.csv",x.reported_csv,"text/csv")}});
function parseCSV(t){const L=[];let row=[],f="",q=false;for(let i=0;i<t.length;i++){const c=t[i];if(q){if(c=='"'){if(t[i+1]=='"'){f+='"';i++}else q=false}else f+=c}else if(c=='"')q=true;else if(c==","){row.push(f);f=""}else if(c=="\n"){row.push(f);L.push(row);row=[];f=""}else if(c!="\r")f+=c}if(f||row.length){row.push(f);L.push(row)}const h=L.shift();return L.filter(r=>r.length==h.length).map(r=>Object.fromEntries(h.map((k,i)=>[k,r[i]])))}
function lineChart(el,qs,series,o={}){const W=1100,H=o.h||260,l=60,r=10,t=10,b=26;let vals=series.flatMap(s=>s.v).filter(v=>v!=null);let mx=Math.max(...vals),mn=o.zero===false?Math.min(...vals):0;if(o.zero===false){const p=(mx-mn)*.1;mx+=p;mn-=p}
const x=i=>l+(W-l-r)*(qs.length<2?.5:i/(qs.length-1)),y=v=>t+(H-t-b)*(1-(v-mn)/(mx-mn||1));let g="";for(let k=0;k<=4;k++){const v=mn+(mx-mn)*k/4;g+=`<line x1="${l}" x2="${W-r}" y1="${y(v)}" y2="${y(v)}" stroke="#1f3f30"/><text x="${l-6}" y="${y(v)+4}" text-anchor="end">${o.fmt?o.fmt(v):(v/1e6).toFixed(0)}</text>`}
qs.forEach((q,i)=>{if(qs.length<14||i%2==0)g+=`<text x="${x(i)}" y="${H-8}" text-anchor="middle">${q.replace("Q"," Q")}</text>`});
for(const s of series){let d="",pen=false;s.v.forEach((v,i)=>{if(v==null){pen=false;return}d+=(pen?"L":"M")+x(i)+","+y(v);pen=true});g+=`<path d="${d}" fill="none" stroke="${s.c}" stroke-width="${s.w||2}" ${s.dash?'stroke-dasharray="5 4"':""}/>`;s.v.forEach((v,i)=>{if(v!=null)g+=`<circle cx="${x(i)}" cy="${y(v)}" r="${s.r||2.5}" fill="${s.c}"><title>${qs[i]} ${s.n}: ${o.fmt?o.fmt(v):M(v)}</title></circle>`})}
el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" width="100%">${g}</svg>`}
function draw(){const cur=D.current[0].quarter;$("#curq").textContent=cur.replace("Q"," Q");
$("#estnote").innerHTML=`Months already published by states are used as reported; the rest are estimated (see method). Latest Kalshi month: ${Object.keys(D.kalshi_month).slice(-1)[0]} straight hold ${(Object.values(D.kalshi_month).slice(-1)[0]*100).toFixed(2)}%.`;
const C=D.current.filter(c=>c.estimate_final);
$("#tiles").innerHTML=C.map(c=>`<div class="card"><h3>${NAME[c.ticker]} · ${PROD[c.product]}</h3><div class="big">${M(c.estimate_final)}</div><div class="rng small">range ${M(c.range_low)} – ${M(c.range_high)} (±${(c.range_pct*100).toFixed(1)}%)</div>
<div class="small mute">State GGR ${M(c.state_ggr)} (${Math.round(c.estimated_part/c.state_ggr*100)}% estimated) × ${c.ratio_used.toFixed(3)} (${c.method}; backtest error ${(c.mape_used*100).toFixed(1)}%)</div>${yoy(c)}</div>`).join("");
const ms=[...new Set(C.flatMap(c=>Object.keys(c.months)))].sort();
$("#mtab").innerHTML=`<tr><th>Company · product</th>${ms.map(m=>`<th>${m}</th>`).join("")}<th>Quarter</th></tr>`+C.filter(c=>c.product!="online"||c.ticker=="RSI").map(c=>`<tr><td>${NAME[c.ticker]} · ${PROD[c.product]}</td>${ms.map(m=>{const e=c.est_months[m]>0;return`<td class="${e?"rng":""}" title="${e?"estimated":"published by states"}">${M(c.months[m])}${e?" est":""}</td>`}).join("")}<td>${M(c.state_ggr)}</td></tr>`).join("");
const keys=[...new Set(D.rows.filter(r=>r.reported).map(r=>r.ticker+"|"+r.product))];sel=sel||keys[0];
$("#btabs").innerHTML=keys.map(k=>{const[t,p]=k.split("|");return`<button class="${k==sel?"on":""}" data-k="${k}">${NAME[t]} · ${PROD[p]}</button>`}).join("");
document.querySelectorAll("#btabs button").forEach(b=>b.onclick=()=>{sel=b.dataset.k;draw()});drawBT();drawErr();drawKal();drawSrc();$("#notes").innerHTML=NOTES.map(n=>`<div class="note">${n}</div>`).join("")}
function yoy(c){const ly=c.quarter.replace(/^(\d{4})/,y=>y-1),r=D.rows.find(x=>x.ticker==c.ticker&&x.product==c.product&&x.quarter==ly);return r&&r.reported?`<div class="small">vs ${ly.replace("Q"," Q")} reported ${M(r.reported)}: <span class="${c.estimate_final>=r.reported?"up":"down"}">${P(c.estimate_final/r.reported-1)}</span></div>`:""}
function drawBT(){const[t,p]=sel.split("|");const rows=D.rows.filter(r=>r.ticker==t&&r.product==p);const cur=D.current.find(c=>c.ticker==t&&c.product==p);const qs=rows.map(r=>r.quarter);
const est=rows.map(r=>{const m=r.error_seasonal!=null&&cur&&cur.method.startsWith("same")?r.estimate_seasonal:r.estimate;return m});if(cur){const i=qs.indexOf(cur.quarter);if(i>=0)est[i]=cur.estimate_final}
const ggr=rows.map((r,i)=>cur&&r.quarter==cur.quarter?cur.state_ggr:r.state_ggr);
lineChart($("#btchart"),qs,[{n:"State GGR",v:ggr,c:"#93b3a2",w:1.5,dash:1},{n:"Reported",v:rows.map(r=>r.reported),c:"#5fd38d",w:2.5,r:3.5},{n:"Estimate",v:est,c:"#e9c46a"}]);
lineChart($("#ratiochart"),qs,[{n:"Ratio",v:rows.map(r=>r.ratio),c:"#7fb8ff"}],{h:150,zero:false,fmt:v=>v.toFixed(2)});
$("#bttab").innerHTML=`<tr><th>Quarter</th><th>State GGR</th><th title="share of GGR from states reporting the company directly / from share estimates / back-filled">direct · share · back-filled</th><th>Reported</th><th>Ratio</th><th>Estimate (4Q avg)</th><th>Error</th><th>Estimate (same Q LY)</th><th>Error</th><th>Source</th></tr>`+rows.map(r=>{const g=r.state_ggr||1,src=r.source?`<a href="${esc(r.source)}" target="_blank" rel="noopener">filing</a>`:"";return`<tr><td>${r.quarter}</td><td>${M(r.state_ggr)}</td><td class="mute">${Math.round(r.ggr_direct/g*100)} · ${Math.round(r.ggr_share/g*100)} · ${Math.round(r.ggr_backcast/g*100)}%</td><td>${M(r.reported)}</td><td>${r.ratio?r.ratio.toFixed(3):"–"}</td><td>${M(r.estimate)}</td><td class="${cls(r.error)}">${P(r.error)}</td><td>${M(r.estimate_seasonal)}</td><td class="${cls(r.error_seasonal)}">${P(r.error_seasonal)}</td><td>${src}</td></tr>`}).reverse().join("")}
const cls=e=>e==null?"":Math.abs(e)<.05?"up":Math.abs(e)>.1?"down":"";
function drawErr(){const keys=[...new Set(D.rows.filter(r=>r.error!=null).map(r=>r.ticker+"|"+r.product))];const mean=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:null;
$("#errtab").innerHTML=`<tr><th>Company · product</th><th>Quarters tested</th><th>Mean abs error (4Q avg ratio)</th><th>Mean abs error (same Q last year)</th><th>Within 5%</th><th>Worst quarter</th></tr>`+keys.map(k=>{const[t,p]=k.split("|"),r=D.rows.filter(x=>x.ticker==t&&x.product==p&&x.error!=null),e=r.map(x=>Math.abs(x.error)),s=D.rows.filter(x=>x.ticker==t&&x.product==p&&x.error_seasonal!=null).map(x=>Math.abs(x.error_seasonal)),w=r.reduce((a,b)=>Math.abs(b.error)>Math.abs(a.error)?b:a);return`<tr><td>${NAME[t]} · ${PROD[p]}</td><td>${r.length}</td><td>${(mean(e)*100).toFixed(1)}%</td><td>${s.length?(mean(s)*100).toFixed(1)+"%":"–"}</td><td>${e.filter(x=>x<.05).length} of ${e.length}</td><td>${w.quarter} (${P(w.error)})</td></tr>`}).join("")}
function drawKal(){$("#kalgrid").innerHTML=Object.entries(D.kalshi_fit).map(([t,f])=>{const W=360,H=240,l=40,b=28,pts=f.points,xs=pts.map(p=>p[1]),ys=pts.map(p=>p[2]),x0=Math.min(...xs)*.9,x1=Math.max(...xs)*1.05,y0=Math.min(...ys)*.9,y1=Math.max(...ys)*1.05,X=v=>l+(W-l-8)*(v-x0)/(x1-x0),Y=v=>8+(H-8-b)*(1-(v-y0)/(y1-y0));
let g=`<line x1="${X(x0)}" x2="${X(x1)}" y1="${Y(f.a+f.b*x0)}" y2="${Y(f.a+f.b*x1)}" stroke="#e9c46a" stroke-width="2"/>`;pts.forEach(p=>g+=`<circle cx="${X(p[1])}" cy="${Y(p[2])}" r="4" fill="#5fd38d"><title>${p[0]}: Kalshi ${(p[1]*100).toFixed(2)}%, ${t} ${(p[2]*100).toFixed(1)}%</title></circle>`);
g+=`<text x="${l}" y="${H-6}">Kalshi straight hold ${(x0*100).toFixed(1)}% → ${(x1*100).toFixed(1)}%</text><text x="4" y="14">${(y1*100).toFixed(0)}%</text><text x="4" y="${H-b}">${(y0*100).toFixed(0)}%</text>`;
return`<div class="card"><h3>${NAME[t]}</h3><svg viewBox="0 0 ${W} ${H}" width="100%">${g}</svg><div class="small mute">book hold = ${(f.a*100).toFixed(1)}% + ${f.b.toFixed(2)} × Kalshi · r = ${f.r.toFixed(2)} · ${f.n} months</div></div>`}).join("")}
function drawSrc(){const rows=R.filter(r=>r.product!="online").sort((a,b)=>a.ticker.localeCompare(b.ticker)||b.quarter.localeCompare(a.quarter));
$("#srctab").innerHTML=`<tr><th>Company</th><th>Quarter</th><th>Line item (as printed)</th><th>Revenue</th><th>Filing</th><th>Notes</th></tr>`+rows.map(r=>`<tr><td>${r.ticker}</td><td>${r.quarter}</td><td>${esc(r.line_item)}</td><td>${M(+r.revenue)}</td><td><a href="${esc(r.source_url)}" target="_blank" rel="noopener">${esc(r.source_url.split("/").pop())}</a></td><td style="text-align:left;white-space:normal" class="small mute">${esc(r.note)}</td></tr>`).join("")}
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
    print("encrypted page data written:", pagecrypt.publish(OUT, data))


if __name__ == "__main__":
    main()
