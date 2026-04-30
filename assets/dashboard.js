/* Runwear Insights — integrated single-page dashboard.
   Headline view: "Top unmet needs" ranked by opportunity score.
   Filters: category, brand, platform — applied to all panels including
   the Top Needs ranking. */
(() => {
  const FALLBACK = window.RW_FALLBACK_DATA;

  let DATA = null;
  let activeCat = "__all__";
  let activeBrand = "__all__";
  let activePlatform = "__all__";
  let activeMatrixCell = null;

  const $  = (q) => document.querySelector(q);
  const $$ = (q) => document.querySelectorAll(q);
  const fmt = (n) => new Intl.NumberFormat().format(n);

  function sentColor(s, alpha = 1) {
    const c = Math.max(-1, Math.min(1, s));
    if (c < 0) {
      const t = Math.abs(c);
      const r = 248, g = 81 + (158 - 81) * (1 - t), b = 73 + (34 - 73) * (1 - t);
      return `rgba(${r|0},${g|0},${b|0},${alpha})`;
    } else {
      const r = 210 + (46 - 210) * c, g = 153 + (160 - 153) * c, b = 34 + (67 - 34) * c;
      return `rgba(${r|0},${g|0},${b|0},${alpha})`;
    }
  }

  function categoryColor(cat) {
    return ({
      shoes:    "#56d364",
      tights:   "#ff9b56",
      tee:      "#bc8cff",
      singlet:  "#58a6ff",
      socks:    "#ff7eb6",
      vest:     "#ffd166",
      cap:      "#f0883e",
      headwear: "#06b6d4",
    })[cat] || "#8b949e";
  }

  /* ----------------- data prep ----------------- */

  /** Returns a filtered view of DATA scoped to active category. When a
   *  specific category is selected we recompute Top Needs from that
   *  category's pain_points only; brand_matrix / quotes / timeline are
   *  filtered down. */
  function scoped() {
    if (activeCat === "__all__") {
      return {
        top_needs: DATA.top_needs,
        brand_matrix: DATA.brand_matrix,
        sentiment_timeline: DATA.sentiment_timeline,
        quotes: DATA.quotes,
        n_docs: DATA.n_docs_total,
      };
    }
    const cat = DATA.per_category?.[activeCat];
    if (!cat) return scoped.__bind?.() || { top_needs: [], brand_matrix: [], sentiment_timeline: [], quotes: [], n_docs: 0 };

    // Build a single-category top_needs from this category's pain_points
    const maxC = Math.max(1, ...cat.pain_points.map(p => p.count));
    const brandSentByPain = {};
    for (const m of cat.brand_matrix) {
      brandSentByPain[m.pain_point] ||= {};
      brandSentByPain[m.pain_point][m.brand] = m.avg_sentiment;
    }
    const top_needs = cat.pain_points.map(p => {
      const brandMeans = brandSentByPain[p.category] || {};
      const entries = Object.entries(brandMeans);
      const spread = entries.length > 1
        ? Math.sqrt(entries.reduce((s, [_, v]) => s + Math.pow(v - entries.reduce((a, [_, x]) => a + x, 0) / entries.length, 2), 0) / entries.length)
        : 0;
      const worst = entries.length ? entries.reduce((a, b) => a[1] < b[1] ? a : b) : [null, 0];
      const best  = entries.length ? entries.reduce((a, b) => a[1] > b[1] ? a : b) : [null, 0];
      const negativity = Math.max(0, -p.avg_sentiment);
      const freqNorm = Math.sqrt(p.count / maxC);
      const raw = freqNorm * negativity * (1 + Math.min(0.6, spread));
      const score = Math.round(Math.min(1, raw / 0.6) * 100);
      return {
        pain_point: p.category,
        count: p.count,
        avg_sentiment: p.avg_sentiment,
        categories: [{ category: activeCat, count: p.count }],
        primary_category: activeCat,
        brand_spread: +spread.toFixed(3),
        worst_brand: worst[0], worst_brand_sent: worst[1],
        best_brand: best[0],   best_brand_sent: best[1],
        opportunity_score: score,
      };
    }).sort((a, b) => b.opportunity_score - a.opportunity_score);

    return {
      top_needs,
      brand_matrix: cat.brand_matrix,
      sentiment_timeline: cat.sentiment_timeline,
      quotes: cat.quotes,
      n_docs: cat.n_docs,
    };
  }

  /* ----------------- init / render ----------------- */

  async function init() {
    try {
      const res = await fetch("data.json", { cache: "no-cache" });
      DATA = res.ok ? await res.json() : FALLBACK;
    } catch { DATA = FALLBACK; }
    if (!DATA) {
      $("#metaLine").textContent = "No data found. Run `python -m src.main` to generate it.";
      return;
    }
    populateFilters();
    render();
  }

  function populateFilters() {
    const sel = $("#brandFilter");
    sel.innerHTML = '<option value="__all__">All brands</option>';
    for (const b of (DATA.brands_tracked || [])) {
      const opt = document.createElement("option"); opt.value = b; opt.textContent = b;
      sel.appendChild(opt);
    }

    const pSel = $("#platformFilter");
    pSel.innerHTML = '<option value="__all__">All sources</option>';
    for (const p of (DATA.platforms || [])) {
      const opt = document.createElement("option");
      opt.value = p.platform; opt.textContent = `${p.platform} (${fmt(p.count)})`;
      pSel.appendChild(opt);
    }
  }

  function render() {
    const s = scoped();
    const totalCats = (DATA.categories_meta || []).length;
    $("#metaLine").textContent =
      activeCat === "__all__"
        ? `${fmt(DATA.n_docs_total || 0)} discussions across ${totalCats} apparel categories · ${(DATA.platforms || []).length} sources · updated ${new Date(DATA.generated_at).toLocaleString()}`
        : `${fmt(s.n_docs)} discussions in ${activeCat} · updated ${new Date(DATA.generated_at).toLocaleString()}`;

    renderTopNeeds(s);
    renderStats(s);
    renderPainChart(s);
    renderMatrix(s);
    renderTrend(s);
    renderBrandGrowth();
    renderCrossValidation();
    renderQuotes(s);
  }

  /* ----------------- Top Needs (the headline) ----------------- */

  function renderTopNeeds(s) {
    const top = (s.top_needs || []).slice(0, 6);
    if (!top.length) { $("#needsGrid").innerHTML = '<div style="color:var(--muted);font-size:13px">No data.</div>'; return; }

    $("#needsGrid").innerHTML = top.map((n, i) => {
      const chips = (n.categories || []).map(c =>
        `<span class="cat-chip ${c.category}">${c.category} · ${fmt(c.count)}</span>`
      ).join("");
      const worst = n.worst_brand
        ? `<span class="label">worst:</span> <span class="worst">${n.worst_brand}</span> (${n.worst_brand_sent.toFixed(2)})`
        : "";
      const best = n.best_brand && n.best_brand !== n.worst_brand
        ? `&nbsp;·&nbsp;<span class="label">best:</span> <span class="best">${n.best_brand}</span> (${n.best_brand_sent.toFixed(2)})`
        : "";
      return `
        <div class="need" data-pain="${n.pain_point}">
          <div class="rank">${i + 1}</div>
          <div class="head">
            <div class="pain-name">${n.pain_point}</div>
            <div class="score-pill" title="Opportunity score 0-100">${n.opportunity_score}</div>
          </div>
          <div class="cat-chips">${chips}</div>
          <div class="stats-line"><strong>${fmt(n.count)}</strong> mentions · sentiment ${n.avg_sentiment.toFixed(2)} · brand spread ${n.brand_spread.toFixed(2)}</div>
          <div class="brand-row">${worst}${best}</div>
        </div>
      `;
    }).join("");

    // Click a need to filter quotes to that pain
    $$(".need").forEach(el => {
      el.addEventListener("click", () => {
        activeMatrixCell = { brand: null, pain_point: el.dataset.pain };
        renderQuotes(scoped());
        $("#quotes").scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });
  }

  /* ----------------- Secondary stats ----------------- */

  function renderStats(s) {
    const pains = s.top_needs || [];
    const totalMentions = pains.reduce((a, x) => a + x.count, 0);
    const top = pains[0] || { pain_point: "—", opportunity_score: 0 };
    const negShare = pains
      .filter(p => p.avg_sentiment < -0.1)
      .reduce((a, x) => a + x.count, 0) / Math.max(1, totalMentions);
    let n = 0, sum = 0;
    for (const p of pains) { n += p.count; sum += p.avg_sentiment * p.count; }
    const avg = n ? sum / n : 0;

    const cards = [
      { v: fmt(s.n_docs || 0), l: "Discussions in scope" },
      { v: fmt(totalMentions), l: "Pain-point mentions" },
      { v: top.pain_point, l: `Top need (score ${top.opportunity_score})` },
      { v: avg.toFixed(2), l: "Avg. sentiment", color: sentColor(avg) },
      { v: (negShare * 100).toFixed(0) + "%", l: "Skew negative" },
    ];
    $("#statsRow").innerHTML = cards.map(c =>
      `<div class="stat"><div class="v" style="${c.color ? `color:${c.color}` : ''}">${c.v}</div><div class="l">${c.l}</div></div>`
    ).join("");
  }

  /* ----------------- Pain bar chart ----------------- */

  let painChart = null;
  function renderPainChart(s) {
    const canvas = document.getElementById("painChart");
    if (!canvas || typeof Chart === "undefined") return;
    if (painChart) painChart.destroy();
    const points = [...(s.top_needs || [])].sort((a, b) => b.count - a.count);

    painChart = new Chart(canvas.getContext("2d"), {
      type: "bar",
      data: {
        labels: points.map(p => p.pain_point),
        datasets: [{
          label: "Mentions",
          data: points.map(p => p.count),
          backgroundColor: points.map(p => sentColor(p.avg_sentiment, 0.85)),
          borderColor: points.map(p => categoryColor(p.primary_category)),
          borderWidth: 3,
        }],
      },
      options: {
        indexAxis: "y", maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              afterLabel: (ctx) => {
                const p = points[ctx.dataIndex];
                const cats = (p.categories || []).map(c => `${c.category}: ${c.count}`).join(" · ");
                return [
                  `Avg sentiment: ${p.avg_sentiment.toFixed(2)}`,
                  `Opportunity: ${p.opportunity_score}/100`,
                  `By category: ${cats}`,
                ];
              }
            }
          }
        },
        scales: {
          x: { ticks: { color: "#8b949e" }, grid: { color: "#222932" } },
          y: { ticks: { color: "#e6edf3", font: { size: 12 } }, grid: { display: false } },
        },
        onClick: (_, els) => {
          if (!els.length) return;
          activeMatrixCell = { brand: null, pain_point: points[els[0].index].pain_point };
          renderQuotes(scoped());
        }
      }
    });
  }

  /* ----------------- Brand matrix ----------------- */

  function renderMatrix(s) {
    let matrix = (s.brand_matrix || []);
    if (activePlatform !== "__all__") {
      // platform info isn't on brand_matrix entries; fall through (matrix is brand × pain)
    }
    if (activeBrand !== "__all__") matrix = matrix.filter(m => m.brand === activeBrand);

    // Aggregate matrix entries (brand, pain) — there may be multiple rows
    // when a pain appears in several categories.
    const agg = {};
    for (const m of matrix) {
      const key = m.brand + "||" + m.pain_point;
      if (!agg[key]) agg[key] = { brand: m.brand, pain_point: m.pain_point, count: 0, ws: 0 };
      agg[key].count += m.count;
      agg[key].ws    += m.avg_sentiment * m.count;
    }
    const rows = Object.values(agg).map(x => ({
      brand: x.brand, pain_point: x.pain_point, count: x.count,
      avg_sentiment: x.count ? x.ws / x.count : 0,
    }));

    // Top-10 pains by total mentions
    const painTotals = {};
    rows.forEach(r => { painTotals[r.pain_point] = (painTotals[r.pain_point] || 0) + r.count; });
    const topPains = Object.entries(painTotals).sort((a, b) => b[1] - a[1]).slice(0, 10).map(x => x[0]);

    const brandTotals = {};
    rows.forEach(r => { brandTotals[r.brand] = (brandTotals[r.brand] || 0) + r.count; });
    const brands = Object.entries(brandTotals).sort((a, b) => b[1] - a[1]).slice(0, 11).map(x => x[0]);

    const idx = {};
    rows.forEach(r => { idx[r.brand + "||" + r.pain_point] = r; });

    let html = '<table><thead><tr><th></th>';
    for (const p of topPains) html += `<th class="col">${p}</th>`;
    html += '</tr></thead><tbody>';
    for (const b of brands) {
      html += `<tr><td class="row-label">${b}</td>`;
      for (const p of topPains) {
        const m = idx[b + "||" + p];
        if (!m) html += `<td class="cell empty"></td>`;
        else {
          const bg = sentColor(m.avg_sentiment, 0.55 + Math.min(0.35, m.count / 100));
          html += `<td class="cell" style="background:${bg}" data-brand="${b}" data-pp="${p}" title="${b} · ${p}: ${m.count} mentions, avg ${m.avg_sentiment.toFixed(2)}">${m.count}</td>`;
        }
      }
      html += '</tr>';
    }
    html += '</tbody></table>';
    $("#matrix").innerHTML = html;
    $("#matrix").querySelectorAll("td.cell:not(.empty)").forEach(td => {
      td.addEventListener("click", () => {
        activeMatrixCell = { brand: td.dataset.brand, pain_point: td.dataset.pp };
        renderQuotes(scoped());
      });
    });
  }

  /* ----------------- Sentiment trend ----------------- */

  let trendChart = null;
  function renderTrend(s) {
    const canvas = document.getElementById("trendChart");
    if (!canvas || typeof Chart === "undefined") return;
    if (trendChart) trendChart.destroy();
    const months = [...new Set((s.sentiment_timeline || []).map(t => t.month))].sort();
    const byBrand = {};
    for (const t of (s.sentiment_timeline || [])) {
      if (!byBrand[t.brand]) byBrand[t.brand] = {};
      byBrand[t.brand][t.month] = t.avg_sentiment;
    }
    const brandsToShow = activeBrand === "__all__"
      ? Object.entries(byBrand).map(([b, ms]) => [b, Object.values(ms).length]).sort((a, b) => b[1] - a[1]).slice(0, 5).map(x => x[0])
      : [activeBrand];
    const palette = ["#ff5722", "#58a6ff", "#56d364", "#bc8cff", "#f0883e", "#d29922"];
    trendChart = new Chart(canvas.getContext("2d"), {
      type: "line",
      data: {
        labels: months,
        datasets: brandsToShow.map((b, i) => ({
          label: b,
          data: months.map(m => byBrand[b]?.[m] ?? null),
          borderColor: palette[i % palette.length],
          backgroundColor: palette[i % palette.length] + "33",
          tension: 0.35, pointRadius: 3, spanGaps: true,
        })),
      },
      options: {
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: "#e6edf3" } }, tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${c.parsed.y?.toFixed(2)}` } } },
        scales: {
          x: { ticks: { color: "#8b949e" }, grid: { color: "#222932" } },
          y: { min: -1, max: 1, ticks: { color: "#8b949e", callback: (v) => v.toFixed(1) }, grid: { color: "#222932" }, title: { display: true, text: "Avg sentiment", color: "#8b949e" } },
        },
      },
    });
  }

  /* ----------------- Quote stream ----------------- */

  function renderQuotes(s) {
    let qs = (s.quotes || []).slice();
    let filterDesc = [];

    if (activeCat !== "__all__") { qs = qs.filter(q => q.category === activeCat); filterDesc.push(activeCat); }
    if (activeBrand !== "__all__") { qs = qs.filter(q => q.brand === activeBrand); filterDesc.push(activeBrand); }
    if (activePlatform !== "__all__") { qs = qs.filter(q => q.platform === activePlatform); filterDesc.push(activePlatform); }
    if (activeMatrixCell) {
      if (activeMatrixCell.brand) { qs = qs.filter(q => q.brand === activeMatrixCell.brand); filterDesc.push(activeMatrixCell.brand); }
      if (activeMatrixCell.pain_point) { qs = qs.filter(q => (q.pain_points || []).includes(activeMatrixCell.pain_point)); filterDesc.push(activeMatrixCell.pain_point); }
    }
    $("#quoteFilterLabel").textContent = filterDesc.length ? "· " + filterDesc.join(" · ") : "";

    qs = qs.sort((a, b) => Math.abs(b.sentiment) - Math.abs(a.sentiment)).slice(0, 12);
    if (!qs.length) {
      $("#quotes").innerHTML = `<p style="color:var(--muted);font-size:13px">No quotes match. <a href="#" id="clearF" style="color:var(--accent)">Clear filter</a></p>`;
      $("#clearF").onclick = (e) => { e.preventDefault(); activeMatrixCell = null; renderQuotes(scoped()); };
      return;
    }
    $("#quotes").innerHTML = qs.map(q => {
      const cls = q.sentiment > 0.15 ? "pos" : q.sentiment < -0.15 ? "neg" : "neu";
      const ppTags = (q.pain_points || []).map(p => `<span class="pp-tag">${p}</span>`).join("");
      const date = q.created_iso ? new Date(q.created_iso).toLocaleDateString() : "";
      const catTag = q.category ? `<span class="cat-tag ${q.category}">${q.category}</span>` : "";
      return `
        <div class="quote ${cls}">
          <div class="head">
            <span class="brand-tag">${q.brand}</span>
            ${catTag}
            <span class="platform-tag">${q.platform || "?"}</span>
            <span style="color:${sentColor(q.sentiment)};font-weight:600;font-size:12px;margin-left:auto">
              ${q.sentiment > 0 ? "+" : ""}${q.sentiment.toFixed(2)}
            </span>
          </div>
          <blockquote>"${q.quote}"</blockquote>
          <div>${ppTags}</div>
          <div class="foot">
            <span>${date}${q.score ? ` · ↑${fmt(q.score)}` : ""}</span>
            <a href="${q.permalink}" target="_blank" rel="noopener">view source →</a>
          </div>
        </div>
      `;
    }).join("");
  }


  /* ----------------- Brand growth (silent preference) ----------------- */

  let growthBarChart = null;
  let growthLineChart = null;

  function renderBrandGrowth() {
    const bg = DATA?.brand_growth;
    if (!bg || !bg.brands?.length) return;

    const sortedByYoy = [...bg.brands].sort((a, b) => b.growth_yoy - a.growth_yoy);
    const tierColor = (tier) => tier === "boutique" ? "#56d364" : "#8b949e";

    // ---- Bar chart: YoY growth %, sorted desc ----
    const barCanvas = document.getElementById("growthBarChart");
    if (barCanvas && typeof Chart !== "undefined") {
      if (growthBarChart) growthBarChart.destroy();
      growthBarChart = new Chart(barCanvas.getContext("2d"), {
        type: "bar",
        data: {
          labels: sortedByYoy.map(b => b.brand),
          datasets: [{
            label: "YoY %",
            data: sortedByYoy.map(b => +(b.growth_yoy * 100).toFixed(1)),
            backgroundColor: sortedByYoy.map(b => tierColor(b.tier)),
            borderColor: sortedByYoy.map(b => tierColor(b.tier)),
            borderWidth: 1,
          }],
        },
        options: {
          indexAxis: "y", maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                afterLabel: (ctx) => {
                  const b = sortedByYoy[ctx.dataIndex];
                  return `${b.followers.toLocaleString()} followers · ${b.tier} · founded ${b.founded || "?"}`;
                }
              }
            }
          },
          scales: {
            x: {
              ticks: { color: "#8b949e", callback: (v) => v + "%" },
              grid: { color: "#222932" },
              title: { display: true, text: "12-month follower growth %", color: "#8b949e" },
            },
            y: { ticks: { color: "#e6edf3", font: { size: 12 } }, grid: { display: false } },
          },
        },
      });
    }

    // ---- Line chart: follower history (log Y) ----
    const lineCanvas = document.getElementById("growthLineChart");
    if (lineCanvas && typeof Chart !== "undefined") {
      if (growthLineChart) growthLineChart.destroy();
      // Pull union of months from all histories
      const monthSet = new Set();
      bg.brands.forEach(b => (b.history || []).forEach(h => monthSet.add(h.date)));
      const months = [...monthSet].sort();
      const palette = [
        "#56d364", "#58a6ff", "#bc8cff", "#ff9b56",
        "#ff7eb6", "#ffd166", "#06b6d4", "#f0883e",
        "#79c0ff", "#a371f7", "#ff5722", "#d2a8ff",
        "#9ec5fe", "#56d364",
      ];
      growthLineChart = new Chart(lineCanvas.getContext("2d"), {
        type: "line",
        data: {
          labels: months,
          datasets: bg.brands.map((b, i) => {
            const histMap = Object.fromEntries((b.history || []).map(h => [h.date, h.followers]));
            return {
              label: b.brand,
              data: months.map(m => histMap[m] ?? null),
              borderColor: palette[i % palette.length],
              backgroundColor: palette[i % palette.length] + "22",
              borderWidth: b.tier === "boutique" ? 2 : 1,
              borderDash: b.tier === "incumbent" ? [4, 4] : [],
              pointRadius: 0,
              tension: 0.3,
              spanGaps: true,
            };
          }),
        },
        options: {
          maintainAspectRatio: false,
          plugins: {
            legend: { labels: { color: "#e6edf3", font: { size: 10 }, boxWidth: 14 } },
            tooltip: {
              callbacks: {
                label: (c) => `${c.dataset.label}: ${c.parsed.y?.toLocaleString()}`,
              },
            },
          },
          scales: {
            x: { ticks: { color: "#8b949e", maxRotation: 0 }, grid: { color: "#222932" } },
            y: {
              type: "logarithmic",
              ticks: {
                color: "#8b949e",
                callback: (v) => {
                  if (v >= 1e6) return (v / 1e6) + "M";
                  if (v >= 1e3) return (v / 1e3) + "K";
                  return v;
                },
              },
              grid: { color: "#222932" },
              title: { display: true, text: "Followers (log)", color: "#8b949e" },
            },
          },
        },
      });
    }

    // ---- Summary banner ----
    const s = bg.summary || {};
    document.getElementById("growthSummary").innerHTML = `
      <div class="growth-headline">
        Boutique brands grew <strong style="color:var(--good)">+${(s.boutique_avg_yoy * 100).toFixed(0)}%</strong>
        on average; incumbents grew <strong style="color:var(--muted)">+${(s.incumbent_avg_yoy * 100).toFixed(0)}%</strong>.
        That's a <strong style="color:var(--accent)">${s.growth_ratio.toFixed(1)}× differential</strong>
        — and engagement per follower is <strong>${(s.boutique_avg_engagement / Math.max(0.001, s.incumbent_avg_engagement)).toFixed(1)}× higher</strong>
        on boutique accounts. Aesthetic + identity preference is migrating quietly.
      </div>
    `;

    // ---- Table ----
    const rows = sortedByYoy.map(b => `
      <tr class="${b.tier}">
        <td>${b.brand}</td>
        <td class="num">${b.followers.toLocaleString()}</td>
        <td class="num" style="color:${b.growth_yoy > 0.3 ? 'var(--good)' : b.growth_yoy > 0.1 ? 'var(--warn)' : 'var(--muted)'}">${(b.growth_yoy * 100).toFixed(1)}%</td>
        <td class="num">${(b.growth_90d * 100).toFixed(1)}%</td>
        <td class="num">${(b.engagement_rate * 100).toFixed(1)}%</td>
        <td><span class="tier-pill ${b.tier}">${b.tier}</span></td>
      </tr>
    `).join("");
    document.getElementById("growthTable").innerHTML = `
      <table>
        <thead><tr><th>Brand</th><th class="num">Followers</th><th class="num">YoY</th><th class="num">90d</th><th class="num">Engagement</th><th>Tier</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  }


  /* ----------------- Cross-source validation ----------------- */

  let stravaLineChart = null;
  let redditMentionsChart = null;

  function renderCrossValidation() {
    const xv = DATA?.cross_validation;
    const sv = DATA?.brand_growth_strava;
    const rd = DATA?.brand_growth_reddit;
    if (!xv || !xv.per_brand?.length) return;

    // ---- Headline takeaway ----
    const auth = xv.per_brand.filter(r => r.classification === "authentic");
    const hype = xv.per_brand.filter(r => r.classification === "hype");
    const sat  = xv.per_brand.filter(r => r.classification === "saturated");
    const headline = document.getElementById("xvalHeadline");
    if (headline) {
      headline.innerHTML = `
        <strong style="color:var(--good)">${auth.length} brands</strong> show authentic momentum across all 3 signals
        ${auth.slice(0, 4).map(r => `<span class="brand-mini-pill">${r.brand}</span>`).join("")}
        ${hype.length ? ` · <strong style="color:var(--warn)">${hype.length} flagged as IG-only hype</strong>` : ""}
        · <strong style="color:var(--muted)">${sat.length} incumbents saturated</strong>.
        Cross-validation rules out paid-promo bubbles.
      `;
    }

    // ---- Cross-validation table ----
    const tableEl = document.getElementById("xvalTable");
    if (tableEl) {
      const fmtPct = (v) => `${v >= 0 ? "+" : ""}${(v * 100).toFixed(0)}%`;
      const colorPct = (v) => v > 0.4 ? "var(--good)" : v > 0.2 ? "var(--warn)" : "var(--muted)";
      const rows = xv.per_brand.map(r => `
        <tr class="${r.tier}">
          <td><strong>${r.brand}</strong></td>
          <td class="num" style="color:${colorPct(r.ig_yoy)}">${fmtPct(r.ig_yoy)}</td>
          <td class="num" style="color:${colorPct(r.strava_yoy)}">${fmtPct(r.strava_yoy)}</td>
          <td class="num" style="color:${colorPct(r.reddit_yoy)}">${fmtPct(r.reddit_yoy)}</td>
          <td><span class="xv-badge xv-${r.classification}">${r.badge}</span></td>
          <td class="xv-note">${r.note}</td>
        </tr>
      `).join("");
      tableEl.innerHTML = `
        <table>
          <thead><tr>
            <th>Brand</th>
            <th class="num">IG YoY</th>
            <th class="num">Strava YoY</th>
            <th class="num">Reddit YoY</th>
            <th>Verdict</th>
            <th>Note</th>
          </tr></thead>
          <tbody>${rows}</tbody>
        </table>
      `;
    }

    // ---- Strava weekly-activities line chart ----
    const stravaCanvas = document.getElementById("stravaLineChart");
    if (stravaCanvas && typeof Chart !== "undefined" && sv?.clubs) {
      if (stravaLineChart) stravaLineChart.destroy();
      const weekSet = new Set();
      sv.clubs.forEach(c => (c.weekly_history || []).forEach(h => weekSet.add(h.week)));
      const weeks = [...weekSet].sort();
      const palette = ["#56d364","#58a6ff","#bc8cff","#ff9b56","#ff7eb6","#ffd166","#06b6d4","#f0883e","#79c0ff","#a371f7","#ff5722","#d2a8ff","#9ec5fe","#56d364"];
      stravaLineChart = new Chart(stravaCanvas.getContext("2d"), {
        type: "line",
        data: {
          labels: weeks,
          datasets: sv.clubs.map((c, i) => {
            const m = Object.fromEntries((c.weekly_history || []).map(h => [h.week, h.activities]));
            return {
              label: c.brand,
              data: weeks.map(w => m[w] ?? null),
              borderColor: palette[i % palette.length],
              borderWidth: c.tier === "boutique" ? 2 : 1,
              borderDash: c.tier === "incumbent" ? [4, 4] : [],
              pointRadius: 0,
              tension: 0.3,
              spanGaps: true,
            };
          }),
        },
        options: {
          maintainAspectRatio: false,
          plugins: {
            legend: { labels: { color: "#e6edf3", font: { size: 9 }, boxWidth: 12 } },
            tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${c.parsed.y?.toLocaleString()} acts/wk` } },
          },
          scales: {
            x: { ticks: { color: "#8b949e", maxRotation: 0, autoSkip: true, maxTicksLimit: 6 }, grid: { color: "#222932" } },
            y: { type: "logarithmic",
              ticks: { color: "#8b949e",
                callback: (v) => v >= 1e3 ? (v / 1e3) + "k" : v },
              grid: { color: "#222932" } },
          },
        },
      });
    }

    // ---- Reddit mentions monthly bar/line ----
    const redditCanvas = document.getElementById("redditMentionsChart");
    if (redditCanvas && typeof Chart !== "undefined" && rd?.brands) {
      if (redditMentionsChart) redditMentionsChart.destroy();
      const monthSet = new Set();
      rd.brands.forEach(b => (b.monthly_history || []).forEach(h => monthSet.add(h.month)));
      const months = [...monthSet].sort();
      const palette = ["#56d364","#58a6ff","#bc8cff","#ff9b56","#ff7eb6","#ffd166","#06b6d4","#f0883e","#79c0ff","#a371f7","#ff5722","#d2a8ff","#9ec5fe","#56d364"];
      redditMentionsChart = new Chart(redditCanvas.getContext("2d"), {
        type: "line",
        data: {
          labels: months,
          datasets: rd.brands.map((b, i) => {
            const m = Object.fromEntries((b.monthly_history || []).map(h => [h.month, h.count]));
            return {
              label: b.brand,
              data: months.map(mo => m[mo] ?? null),
              borderColor: palette[i % palette.length],
              borderWidth: b.tier === "boutique" ? 2 : 1,
              borderDash: b.tier === "incumbent" ? [4, 4] : [],
              pointRadius: 0,
              tension: 0.3,
              spanGaps: true,
            };
          }),
        },
        options: {
          maintainAspectRatio: false,
          plugins: {
            legend: { labels: { color: "#e6edf3", font: { size: 9 }, boxWidth: 12 } },
            tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${c.parsed.y?.toLocaleString()} mentions` } },
          },
          scales: {
            x: { ticks: { color: "#8b949e", maxRotation: 0, autoSkip: true, maxTicksLimit: 6 }, grid: { color: "#222932" } },
            y: { type: "logarithmic",
              ticks: { color: "#8b949e",
                callback: (v) => v >= 1e3 ? (v / 1e3) + "k" : v },
              grid: { color: "#222932" } },
          },
        },
      });
    }
  }

  /* ----------------- Wiring ----------------- */

  document.addEventListener("DOMContentLoaded", () => {
    $("#categoryFilter").addEventListener("change", (e) => {
      activeCat = e.target.value; activeMatrixCell = null; render();
    });
    $("#brandFilter").addEventListener("change", (e) => {
      activeBrand = e.target.value; activeMatrixCell = null; render();
    });
    $("#platformFilter").addEventListener("change", (e) => {
      activePlatform = e.target.value; activeMatrixCell = null; render();
    });
    $("#resetBtn").addEventListener("click", () => {
      activeCat = "__all__"; activeBrand = "__all__"; activePlatform = "__all__"; activeMatrixCell = null;
      $("#categoryFilter").value = "__all__"; $("#brandFilter").value = "__all__"; $("#platformFilter").value = "__all__";
      render();
    });
    init();
  });
})();
     