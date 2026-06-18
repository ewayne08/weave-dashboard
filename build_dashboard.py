"""
Generate Signal dashboard — single-page, laptop-viewport, interactive.
Self-contained HTML with embedded data and Chart.js.
"""
import json

def build():
    with open("analysis.json") as f:
        analysis = json.load(f)
    
    top5 = analysis["top5"]
    all_ranked = analysis["all_ranked"]
    methodology = analysis["methodology"]
    weekly = analysis.get("top5_weekly", [])
    
    weekly_by_user = {}
    for w in weekly:
        weeks = sorted(w.get("weekly_data", []), key=lambda x: x["week"])
        weekly_by_user[w["login"]] = weeks
    
    data_json = json.dumps({
        "top5": top5,
        "allRanked": all_ranked,
        "methodology": methodology,
        "weeklyByUser": weekly_by_user,
        "meta": {
            "since": analysis["since"],
            "totalContributors": analysis["total_contributors"],
            "totalPRs": analysis["total_prs"],
            "totalIssues": analysis["total_issues"],
            "reviewsSampled": analysis["total_reviews_sampled"],
            "analyzedAt": analysis["analyzed_at"],
        }
    })
    
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Signal — PostHog Engineering Impact</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js"></script>
<style>
  :root {{
    --bg: #0f1117; --card: #1c1e2a; --card-hover: #252838; --border: #2d3045;
    --text: #e1e4ed; --text-dim: #8b8fa3; --accent: #3b82f6;
    --gold: #f59e0b; --silver: #94a3b8; --bronze: #d97706;
    --green: #22c55e; --purple: #a855f7; --cyan: #06b6d4; --pink: #ec4899;
  }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
    background: var(--bg); color: var(--text);
    height: 100vh; overflow: hidden;
  }}
  .container {{ max-width:1440px; margin:0 auto; padding:12px 20px; height:100vh; display:flex; flex-direction:column; }}
  
  /* Header */
  header {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; flex-shrink:0; }}
  header h1 {{ font-size:20px; font-weight:700; letter-spacing:-0.3px; }}
  header h1 span {{ color:var(--accent); }}
  .subtitle {{ font-size:12px; color:var(--text-dim); margin-top:2px; }}
  .meta {{ display:flex; gap:16px; font-size:12px; color:var(--text-dim); flex-wrap:wrap; }}
  
  /* Main layout: 3 columns */
  .main {{ display:grid; grid-template-columns:280px 1fr 1fr; gap:10px; flex:1; min-height:0; }}
  
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:8px; padding:12px; overflow:hidden; }}
  .card h2 {{ font-size:11px; font-weight:600; color:var(--text-dim); text-transform:uppercase; letter-spacing:0.5px; margin-bottom:8px; }}
  
  /* Engineer list */
  .eng-list {{ display:flex; flex-direction:column; gap:4px; }}
  .eng-card {{
    display:grid; grid-template-columns:24px 32px 1fr auto;
    align-items:center; gap:8px; padding:8px 10px;
    background:var(--bg); border-radius:6px; cursor:pointer;
    transition:background 0.15s; border:1px solid transparent;
  }}
  .eng-card:hover {{ background:var(--card-hover); border-color:var(--border); }}
  .eng-card.selected {{ border-color:var(--accent); background:var(--card-hover); }}
  .rank {{ font-size:14px; font-weight:800; text-align:center; }}
  .rank-1 {{ color:var(--gold); }} .rank-2 {{ color:var(--silver); }} .rank-3 {{ color:var(--bronze); }}
  .rank-4,.rank-5 {{ color:var(--text-dim); }}
  .avatar {{ width:32px; height:32px; border-radius:50%; object-fit:cover; }}
  .eng-name {{ font-size:13px; font-weight:600; }}
  .eng-stats {{ font-size:10px; color:var(--text-dim); margin-top:1px; display:flex; gap:6px; }}
  .impact-badge {{ text-align:center; }}
  .impact-num {{ font-size:18px; font-weight:800; color:var(--accent); line-height:1; }}
  .impact-lbl {{ font-size:9px; color:var(--text-dim); text-transform:uppercase; }}
  
  /* Detail panel (below list) */
  .detail {{ margin-top:8px; padding:10px; background:var(--bg); border-radius:6px; }}
  .detail-head {{ display:flex; align-items:center; gap:8px; margin-bottom:8px; }}
  .detail-head img {{ width:36px; height:36px; border-radius:50%; }}
  .detail-head h3 {{ font-size:14px; }}
  .detail-head a {{ font-size:11px; color:var(--accent); text-decoration:none; }}
  .metrics {{ display:grid; grid-template-columns:repeat(4,1fr); gap:6px; margin-bottom:8px; }}
  .metric {{ text-align:center; padding:6px 4px; background:var(--card); border-radius:5px; }}
  .metric-val {{ font-size:15px; font-weight:700; }}
  .metric-lbl {{ font-size:10px; color:var(--text-dim); }}
  .dims {{ display:flex; flex-direction:column; gap:4px; }}
  .dim-row {{ display:grid; grid-template-columns:90px 1fr 30px; align-items:center; gap:6px; font-size:11px; }}
  .dim-label {{ color:var(--text-dim); }}
  .dim-bar-bg {{ height:5px; background:var(--bg); border-radius:3px; overflow:hidden; }}
  .dim-bar {{ height:100%; border-radius:3px; transition:width 0.4s; }}
  .dim-bar.delivery {{ background:var(--accent); }} .dim-bar.review {{ background:var(--purple); }}
  .dim-bar.scope {{ background:var(--cyan); }} .dim-bar.bug {{ background:var(--green); }}
  .dim-bar.consistency {{ background:var(--pink); }}
  .dim-val {{ text-align:right; font-weight:600; font-size:10px; }}
  .summary {{ font-size:11px; color:var(--text-dim); margin-top:6px; line-height:1.4; }}
  .tags {{ display:flex; gap:3px; flex-wrap:wrap; margin-top:5px; }}
  .tag {{ font-size:9px; padding:2px 6px; border-radius:3px; background:var(--border); color:var(--text-dim); }}
  .dot {{ width:6px; height:6px; border-radius:50%; display:inline-block; margin-right:2px; }}
  .dot.delivery {{ background:var(--accent); }} .dot.review {{ background:var(--purple); }}
  .dot.scope {{ background:var(--cyan); }} .dot.bug {{ background:var(--green); }}
  .dot.consistency {{ background:var(--pink); }}
  
  /* Charts */
  .chart-wrap {{ position:relative; height:100%; min-height:0; }}
  .chart-col {{ display:flex; flex-direction:column; gap:10px; }}
  
  /* Methodology */
  .method {{ grid-column:1/-1; flex-shrink:0; }}
  .method-grid {{ display:flex; flex-direction:column; gap:4px; }}
  .method-card {{ background:var(--bg); border-radius:5px; padding:6px 8px; }}
  .method-card h3 {{ font-size:11px; font-weight:600; margin-bottom:2px; display:flex; align-items:center; gap:4px; }}
  .method-wt {{ font-size:9px; padding:1px 5px; border-radius:3px; background:var(--card); color:var(--text-dim); }}
  .method-card p {{ font-size:9px; color:var(--text-dim); line-height:1.3; }}
  
  @media (max-width:800px) {{
    .main {{ grid-template-columns:1fr; }}
    body {{ height:auto; overflow:auto; }}
    .container {{ height:auto; }}
  }}
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1><span>Signal</span> &mdash; PostHog Engineering Impact</h1>
      <div class="subtitle">Who are the most impactful engineers? Not who wrote the most code &mdash; who moved the needle.</div>
    </div>
    <div class="meta">
      <span>&#128197; Last 90 days (since <span id="since"></span>)</span>
      <span>&#128101; <span id="contribs"></span> contributors</span>
      <span>&#128640; <span id="prs"></span> PRs merged</span>
      <span>&#128030; <span id="issues"></span> issues closed</span>
    </div>
  </header>
  
  <div class="main">
    <!-- Col 1: Top 5 + detail -->
    <div class="card" style="display:flex;flex-direction:column;">
      <h2>Top 5 Most Impactful Engineers</h2>
      <div class="eng-list" id="eng-list"></div>
      <div class="detail" id="detail"></div>
    </div>
    
    <!-- Col 2: Radar -->
    <div class="chart-col">
      <div class="card" style="flex:1;display:flex;flex-direction:column;">
        <h2>Impact Breakdown — click an engineer to highlight</h2>
        <div class="chart-wrap" style="flex:1;"><canvas id="radar"></canvas></div>
      </div>
      <div class="card" style="flex:1;display:flex;flex-direction:column;">
        <h2>Weekly Activity (commits)</h2>
        <div class="chart-wrap" style="flex:1;"><canvas id="weekly"></canvas></div>
      </div>
    </div>
    
    <!-- Col 3: Methodology + context -->
    <div class="chart-col">
      <div class="card" style="flex:1;">
        <h2>How Impact Is Measured</h2>
        <p style="font-size:10px;color:var(--text-dim);margin-bottom:8px;line-height:1.4;">
          Impact = weighted composite of five dimensions. Each is <strong>percentile-ranked</strong> (0&ndash;100) across all
          <span id="contribs2"></span> contributors, then weighted. You can validate every number: click an engineer to see raw stats behind each score.
        </p>
        <div class="method-grid" id="methods"></div>
      </div>
      <div class="card" style="flex:0 0 auto;">
        <h2>Data Sources</h2>
        <p style="font-size:10px;color:var(--text-dim);line-height:1.5;">
          <strong>Repo:</strong> PostHog/posthog (GitHub)<br>
          <strong>Period:</strong> <span id="since2"></span> &ndash; today (90 days)<br>
          <strong>PRs analyzed:</strong> <span id="prs2"></span> merged PRs<br>
          <strong>Reviews sampled:</strong> <span id="revs"></span> PRs with review data<br>
          <strong>Issues:</strong> <span id="issues2"></span> closed issues<br>
          <strong>Scoring:</strong> Percentile rank (not raw values) to prevent one outlier from compressing all scores
        </p>
      </div>
    </div>
  </div>
</div>

<script>
const D = {data_json};
const colors = ['#3b82f6','#a855f7','#06b6d4','#22c55e','#ec4899'];

// Meta
document.getElementById('since').textContent = D.meta.since;
document.getElementById('since2').textContent = D.meta.since;
document.getElementById('contribs').textContent = D.meta.totalContributors;
document.getElementById('contribs2').textContent = D.meta.totalContributors;
document.getElementById('prs').textContent = D.meta.totalPRs.toLocaleString();
document.getElementById('prs2').textContent = D.meta.totalPRs.toLocaleString();
document.getElementById('issues').textContent = D.meta.totalIssues;
document.getElementById('issues2').textContent = D.meta.totalIssues;
document.getElementById('revs').textContent = D.meta.reviewsSampled;

let sel = 0;

function renderList() {{
  const el = document.getElementById('eng-list');
  el.innerHTML = '';
  D.top5.forEach((e, i) => {{
    const c = document.createElement('div');
    c.className = 'eng-card' + (i===sel?' selected':'');
    c.onclick = () => {{ sel=i; renderList(); renderDetail(); updateCharts(); }};
    c.innerHTML = `
      <div class="rank rank-${{i+1}}">#${{i+1}}</div>
      <img class="avatar" src="${{e.avatar}}&s=64" alt="${{e.login}}" loading="lazy"
           onerror="this.style.display='none'">
      <div><div class="eng-name">${{e.login}}</div>
        <div class="eng-stats"><span>${{e.prs_authored}} PRs</span><span>${{e.reviews_given}} reviews</span><span>${{e.active_weeks}}/${{e.total_weeks}}w</span></div>
      </div>
      <div class="impact-badge"><div class="impact-num">${{Math.round(e.impact_score)}}</div><div class="impact-lbl">impact</div></div>`;
    el.appendChild(c);
  }});
}}

function renderDetail() {{
  const e = D.top5[sel], p = document.getElementById('detail');
  p.innerHTML = `
    <div class="detail-head">
      <img src="${{e.avatar}}&s=72" onerror="this.style.display='none'">
      <div><h3>${{e.login}}</h3><a href="https://github.com/${{e.login}}" target="_blank">View on GitHub &rarr;</a></div>
    </div>
    <div class="metrics">
      <div class="metric"><div class="metric-val">${{e.commits}}</div><div class="metric-lbl">Commits</div></div>
      <div class="metric"><div class="metric-val">${{e.prs_authored}}</div><div class="metric-lbl">PRs Merged</div></div>
      <div class="metric"><div class="metric-val">${{e.bugs_fixed}}</div><div class="metric-lbl">Bugs Fixed</div></div>
      <div class="metric"><div class="metric-val">${{e.max_streak}}w</div><div class="metric-lbl">Longest Streak</div></div>
    </div>
    <div class="dims">
      ${{[['Delivery',e.delivery_score,'delivery'],['Review Influence',e.review_score,'review'],
         ['Scope & Breadth',e.scope_score,'scope'],['Bug Resolution',e.bug_score,'bug'],
         ['Consistency',e.consistency_score,'consistency']].map(([l,s,c])=>`
        <div class="dim-row"><span class="dim-label"><span class="dot ${{c}}"></span>${{l}}</span>
          <div class="dim-bar-bg"><div class="dim-bar ${{c}}" style="width:${{s}}%"></div></div>
          <span class="dim-val">${{Math.round(s)}}</span></div>`).join('')}}
    </div>
    ${{e.impact_summary?`<div class="summary">${{e.impact_summary}}</div>`:''}}
    ${{e.areas&&e.areas.length?`<div class="tags">${{e.areas.map(a=>`<span class="tag">${{a}}</span>`).join('')}}</div>`:''}}`;
}}

// Radar
let radarChart;
function initRadar() {{
  const ctx = document.getElementById('radar').getContext('2d');
  if (radarChart) radarChart.destroy();
  radarChart = new Chart(ctx, {{
    type:'radar',
    data:{{
      labels:['Delivery','Review Influence','Scope & Breadth','Bug Resolution','Consistency'],
      datasets: D.top5.map((e,i) => ({{
        label:e.login,
        data:[e.delivery_score,e.review_score,e.scope_score,e.bug_score,e.consistency_score],
        borderColor:colors[i], backgroundColor:colors[i]+'15',
        borderWidth:i===sel?3:1.5, pointRadius:i===sel?4:2,
      }}))
    }},
    options:{{
      responsive:true, maintainAspectRatio:false,
      layout:{{ padding:{{ left:5, right:5, top:5, bottom:5 }} }},
      plugins:{{ legend:{{ position:'bottom', labels:{{ color:'#8b8fa3', font:{{size:9}}, boxWidth:8, padding:4 }} }} }},
      scales:{{ r:{{
        beginAtZero:true, max:100,
        ticks:{{ stepSize:25, color:'#4b5068', backdropColor:'transparent', font:{{size:9}} }},
        grid:{{ color:'#2d3045' }}, angleLines:{{ color:'#2d3045' }},
        pointLabels:{{ color:'#8b8fa3', font:{{size:10}} }}
      }} }}
    }}
  }});
}}

// Weekly
let weeklyChart;
function initWeekly() {{
  const ctx = document.getElementById('weekly').getContext('2d');
  const allW = new Set();
  Object.values(D.weeklyByUser).forEach(ws => ws.forEach(w => allW.add(w.week)));
  const sorted = [...allW].sort();
  const labels = sorted.map(t => new Date(t*1000).toLocaleDateString('en-US',{{month:'short',day:'numeric'}}));
  if (weeklyChart) weeklyChart.destroy();
  weeklyChart = new Chart(ctx, {{
    type:'line',
    data:{{ labels, datasets: D.top5.map((e,i) => {{
      const m={{}}; (D.weeklyByUser[e.login]||[]).forEach(w=>{{m[w.week]=w.commits}});
      return {{ label:e.login, data:sorted.map(w=>m[w]||0),
        borderColor:colors[i], fill:false, tension:0.3,
        borderWidth:i===sel?3:1.5, pointRadius:0 }};
    }}) }},
    options:{{
      responsive:true, maintainAspectRatio:false,
      interaction:{{ mode:'index', intersect:false }},
      plugins:{{ legend:{{ display:false }} }},
      scales:{{
        x:{{ ticks:{{ color:'#4b5068', font:{{size:9}}, maxRotation:0, autoSkip:true, maxTicksLimit:6 }}, grid:{{display:false}} }},
        y:{{ beginAtZero:true, ticks:{{ color:'#4b5068', font:{{size:9}} }}, grid:{{color:'#1c1e2a'}} }}
      }}
    }}
  }});
}}

function updateCharts() {{ initRadar(); initWeekly(); }}

// Methodology
const meth = D.methodology;
document.getElementById('methods').innerHTML = [
  ['Delivery','delivery',meth.delivery],['Review Influence','review',meth.review_influence],
  ['Scope & Breadth','scope',meth.scope_breadth],['Bug Resolution','bug',meth.bug_resolution],
  ['Consistency','consistency',meth.consistency]
].map(([n,c,info])=>`
  <div class="method-card"><h3><span class="dot ${{c}}"></span>${{n}} <span class="method-wt">${{Math.round(info.weight*100)}}%</span></h3>
  <p>${{info.description}}</p></div>`).join('');

renderList(); renderDetail(); initRadar(); initWeekly();
</script>
</body>
</html>"""
    
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Dashboard written to index.html ({len(html)} bytes)")

if __name__ == "__main__":
    build()
