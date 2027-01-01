/* Bike Buyer Predictor — View 2: Interactive Infographics Dashboard */
import {
  COLOR_INK,
  COLOR_YES,
  PLOTLY_CONFIG,
  STATE,
  apiJson,
  baseLayout,
  bindPlotlyClick,
  escHtml,
  fmtMoney,
  pctHeadroom,
  purgeChart,
  renderFilterPills,
  resizeVisibleCharts,
  showToast,
} from "./core.js";

const DASHBOARD_CHART_IDS = [
  "chart-commute",
  "chart-region",
  "chart-heatmap",
  "chart-demo-switch",
  "chart-income",
  "chart-age",
  "chart-cars",
  "chart-occupation",
  "chart-missing",
];

function toggleCrossFilter(filterKey, value) {
  const set = STATE.filters[filterKey];
  if (!set) return;
  if (set.has(value)) {
    set.delete(value);
  } else {
    set.add(value);
  }
  renderCrossFilterChips();
  loadDashboard();
}

export function renderCrossFilterChips() {
  const bar = document.getElementById("active-cross-filters");
  if (!bar) return;
  const chips = [
    ...[...STATE.filters.commutes].map((v) => ({ key: "commutes", val: v, text: `ระยะทาง: ${v}` })),
    ...[...STATE.filters.cars].map((v) => ({ key: "cars", val: v, text: `รถยนต์: ${v} คัน` })),
    ...[...STATE.filters.occupations].map((v) => ({ key: "occupations", val: v, text: `อาชีพ: ${v}` })),
  ];

  if (!chips.length) {
    bar.classList.add("hidden");
    bar.innerHTML = "";
    return;
  }

  bar.classList.remove("hidden");
  bar.innerHTML =
    `<span class="font-semibold text-stone-500">กรองข้ามมิติ (Cross-Filter):</span>` +
    chips
      .map((c) => `<button type="button" class="cross-chip" data-cf-key="${escHtml(c.key)}" data-cf-val="${escHtml(c.val)}">${escHtml(c.text)} <span aria-hidden="true">×</span></button>`)
      .join("");

  bar.querySelectorAll("[data-cf-key]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const k = btn.dataset.cfKey;
      const rawV = btn.dataset.cfVal;
      toggleCrossFilter(k, k === "cars" ? Number(rawV) : rawV);
    });
  });
}

function renderDashboardInsights(insights) {
  const box = document.getElementById("dashboard-insights");
  if (!box) return;
  if (!insights || !insights.total_rows || !insights.highlights?.length) {
    box.innerHTML = "";
    return;
  }
  const warnHtml = insights.low_sample_warning
    ? `<div class="insight-warning">หมายเหตุขนาดกลุ่มตัวอย่าง: ข้อมูลที่กรองได้มีเพียง ${insights.total_rows} รายการ (น้อยกว่า 30) — ควรระวังการตีความเปอร์เซ็นต์อัตราการซื้อ</div>`
    : "";
  const cardsHtml = insights.highlights
    .map(
      (h) => `
      <div class="insight-pill">
        <div class="text-[11px] font-medium text-stone-500">${escHtml(h.label)}</div>
        <div class="text-sm font-bold text-stone-950 font-mono-num mt-0.5">${escHtml(h.value)}</div>
        <div class="text-[11px] text-stone-500 mt-0.5">${escHtml(h.detail)}</div>
      </div>
    `
    )
    .join("");
  box.innerHTML = warnHtml + cardsHtml;
}

function renderHeatmap(hm) {
  if (!hm || !hm.z || !hm.z.length) {
    purgeChart("chart-heatmap", "ไม่พบข้อมูลสำหรับเมทริกซ์ 2 มิติ");
    return;
  }
  const textMatrix = hm.z.map((row, ri) =>
    row.map((val, ci) => (val == null ? "–" : `${val}%<br>(${hm.yes_counts[ri][ci]}/${hm.totals[ri][ci]})`))
  );
  const customMatrix = hm.z.map((row, ri) =>
    row.map((val, ci) => (val == null ? "ไม่มีข้อมูล" : `${val}% (ซื้อ ${hm.yes_counts[ri][ci]}/${hm.totals[ri][ci]} ราย)`))
  );

  Plotly.react(
    "chart-heatmap",
    [
      {
        type: "heatmap",
        x: hm.x_labels,
        y: hm.y_labels,
        z: hm.z,
        text: textMatrix,
        texttemplate: "%{text}",
        textfont: { size: 10, family: "JetBrains Mono, monospace" },
        customdata: customMatrix,
        hovertemplate: "<b>%{y} × %{x}</b><br>อัตราการซื้อ: %{customdata}<extra></extra>",
        colorscale: [[0, "#F5F5F4"], [0.45, "#A7F3D0"], [1, "#047857"]],
        zmin: 0,
        zmax: 100,
        showscale: true,
        colorbar: { title: "% ซื้อ", thickness: 12, ticksuffix: "%" },
        xgap: 2,
        ygap: 2,
      },
    ],
    baseLayout({
      margin: { t: 10, b: 40, l: 86, r: 20 },
      xaxis: { side: "bottom", gridcolor: "rgba(0,0,0,0)" },
      yaxis: { autorange: "reversed", gridcolor: "rgba(0,0,0,0)" },
    }),
    PLOTLY_CONFIG
  );
}

export function renderDemoSwitchChart(d) {
  if (!d) return;
  const dimMap = {
    education: { rows: d.by_education || [], col: "Education" },
    marital: { rows: d.by_marital || [], col: "Marital Status" },
    home_owner: { rows: d.by_home_owner || [], col: "Home Owner" },
  };
  const active = dimMap[STATE.activeDemoDim] || dimMap.education;
  if (!active.rows.length) {
    purgeChart("chart-demo-switch", "ไม่พบข้อมูลตามเงื่อนไขที่กรอง");
    return;
  }
  const rev = active.rows.toReversed();
  const vals = rev.map((r) => r["Buy Rate (%)"]);
  const maxVal = Math.max(...vals, 0);
  Plotly.react(
    "chart-demo-switch",
    [
      {
        type: "bar",
        orientation: "h",
        y: rev.map((r) => r[active.col]),
        x: vals,
        customdata: rev.map((r) => [r.Yes, r.Total]),
        text: rev.map((r) => `${r["Buy Rate (%)"]}% (${r.Yes}/${r.Total})`),
        textposition: "outside",
        cliponaxis: false,
        marker: { color: vals.map((v) => (v === maxVal ? COLOR_YES : "#57534E")) },
        hovertemplate: "<b>%{y}</b><br>อัตราการซื้อ: %{x}%<br>ซื้อ %{customdata[0]} / %{customdata[1]} ราย<extra></extra>",
      },
    ],
    baseLayout({
      margin: { t: 10, b: 34, l: 118, r: 78 },
      xaxis: { range: [0, pctHeadroom(vals, 85)], ticksuffix: "%", gridcolor: "#F5F5F4" },
      yaxis: { automargin: true, gridcolor: "#F5F5F4" },
    }),
    PLOTLY_CONFIG
  );
}

function _parseClampedAgeRange(bounds) {
  const rawMin = document.getElementById("filter-age-min").value.trim();
  const rawMax = document.getElementById("filter-age-max").value.trim();
  const parsedMin = rawMin === "" || Number.isNaN(Number(rawMin)) ? bounds.min : Number(rawMin);
  const parsedMax = rawMax === "" || Number.isNaN(Number(rawMax)) ? bounds.max : Number(rawMax);
  let ageMin = Math.max(bounds.min, Math.min(bounds.max, parsedMin));
  let ageMax = Math.max(bounds.min, Math.min(bounds.max, parsedMax));
  if (ageMin > ageMax) [ageMin, ageMax] = [ageMax, ageMin];
  document.getElementById("filter-age-min").value = ageMin;
  document.getElementById("filter-age-max").value = ageMax;
  return [ageMin, ageMax];
}

function buildDashboardQuery() {
  const opts = STATE.meta.options || {};
  const bounds = STATE.meta.age_bounds || { min: 18, max: 90 };
  const params = new URLSearchParams();
  const setFilters = [
    ["regions", STATE.filters.regions, (opts["Region"] || []).length],
    ["genders", STATE.filters.genders, (opts["Gender"] || []).length],
    ["commutes", STATE.filters.commutes, Infinity],
    ["occupations", STATE.filters.occupations, Infinity],
    ["cars", STATE.filters.cars, Infinity],
  ];
  for (const [key, setVal, maxSize] of setFilters) {
    if (setVal.size > 0 && setVal.size < maxSize) {
      params.set(key, [...setVal].join(","));
    }
  }
  const [ageMin, ageMax] = _parseClampedAgeRange(bounds);
  if (ageMin > bounds.min || ageMax < bounds.max) {
    params.set("age_min", String(ageMin));
    params.set("age_max", String(ageMax));
  }
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

export async function loadDashboard() {
  if (!STATE.meta) return;
  try {
    const data = await apiJson(`/api/dashboard${buildDashboardQuery()}`);
    STATE.lastDashboardData = data;
    renderDashboard(data);
    STATE.dashboardLoaded = true;
    resizeVisibleCharts("view-dashboard");
  } catch (err) {
    showToast(`โหลดแดชบอร์ดไม่สำเร็จ: ${err.message}`, true);
  }
}

function renderDashboardKpis(k) {
  const totalRows = Number(k.total_rows || 0);
  document.getElementById("kpi-total").textContent = `${totalRows.toLocaleString("en-US")} รายการ`;
  document.getElementById("kpi-completeness").textContent = `ความสมบูรณ์ข้อมูล ${Number(k.completeness_pct || 0).toFixed(1)}%`;
  document.getElementById("kpi-buy-rate").textContent = `${Number(k.buy_rate_pct || 0).toFixed(1)}%`;
  document.getElementById("kpi-yes-no").textContent = `ซื้อ ${Number(k.yes_count || 0).toLocaleString()} / ไม่ซื้อ ${Number(k.no_count || 0).toLocaleString()}`;
  document.getElementById("kpi-income").textContent = fmtMoney(k.avg_income);
  document.getElementById("kpi-income-split").textContent = `ซื้อ ${fmtMoney(k.buyer_avg_income)} · ไม่ซื้อ ${fmtMoney(k.non_buyer_avg_income)}`;
  document.getElementById("kpi-age").textContent = k.avg_age != null && !Number.isNaN(Number(k.avg_age)) ? `${Number(k.avg_age).toFixed(1)} ปี` : "–";
  return totalRows;
}

function renderPrimaryCrossFilterCharts(d) {
  const commuteVals = d.by_commute.map((r) => r["Buy Rate (%)"]);
  const maxCommute = Math.max(...commuteVals, 0);
  Plotly.react(
    "chart-commute",
    [
      {
        type: "bar",
        x: d.by_commute.map((r) => r["Commute Distance"]),
        y: commuteVals,
        customdata: d.by_commute.map((r) => [r.Yes, r.Total]),
        text: commuteVals.map((v) => `${v}%`),
        textposition: "outside",
        cliponaxis: false,
        marker: { color: d.by_commute.map((r) => (STATE.filters.commutes.has(r["Commute Distance"]) || r["Buy Rate (%)"] === maxCommute ? COLOR_YES : "#D6D3D1")) },
        hovertemplate: "<b>%{x}</b><br>อัตราการซื้อ: %{y}%<br>ซื้อ %{customdata[0]} / %{customdata[1]} ราย<br><i>คลิกเพื่อกรอง</i><extra></extra>",
      },
    ],
    baseLayout({ yaxis: { range: [0, pctHeadroom(commuteVals, 75)], ticksuffix: "%", gridcolor: "#F5F5F4" }, margin: { t: 28, b: 42, l: 46, r: 14 } }),
    PLOTLY_CONFIG
  );
  bindPlotlyClick("chart-commute", (ev) => {
    const val = ev?.points?.[0]?.x;
    if (val) toggleCrossFilter("commutes", String(val));
  });

  const regionVals = d.by_region.map((r) => r["Buy Rate (%)"]);
  const maxRegion = Math.max(...regionVals, 0);
  Plotly.react(
    "chart-region",
    [
      {
        type: "bar",
        x: d.by_region.map((r) => r["Region"]),
        y: regionVals,
        customdata: d.by_region.map((r) => [r.Yes, r.Total]),
        text: d.by_region.map((r) => `${r["Buy Rate (%)"]}% (${r.Yes}/${r.Total})`),
        textposition: "outside",
        cliponaxis: false,
        marker: { color: regionVals.map((v, i) => (v === maxRegion ? COLOR_YES : i % 2 === 1 ? "#44403C" : "#A8A29E")) },
        hovertemplate: "<b>%{x}</b><br>อัตราการซื้อ: %{y}%<br>ซื้อ %{customdata[0]} / %{customdata[1]} ราย<br><i>คลิกเพื่อกรองภูมิภาค</i><extra></extra>",
      },
    ],
    baseLayout({ yaxis: { range: [0, pctHeadroom(regionVals, 80)], ticksuffix: "%", gridcolor: "#F5F5F4" }, margin: { t: 28, b: 42, l: 46, r: 14 } }),
    PLOTLY_CONFIG
  );
  bindPlotlyClick("chart-region", (ev) => {
    const val = ev?.points?.[0]?.x;
    if (!val) return;
    const allRegions = STATE.meta?.options?.Region || [];
    STATE.filters.regions = STATE.filters.regions.size === 1 && STATE.filters.regions.has(val) ? new Set(allRegions) : new Set([String(val)]);
    renderFilterPills();
    loadDashboard();
  });
}

function renderSecondaryDashboardCharts(d) {
  Plotly.react(
    "chart-income",
    [
      { type: "histogram", x: d.income_distribution.yes, name: "ซื้อจักรยาน (Yes)", opacity: 0.72, marker: { color: COLOR_YES }, nbinsx: 16 },
      { type: "histogram", x: d.income_distribution.no, name: "ไม่ซื้อจักรยาน (No)", opacity: 0.55, marker: { color: "#A8A29E" }, nbinsx: 16 },
    ],
    baseLayout({
      barmode: "overlay",
      margin: { t: 38, b: 50, l: 52, r: 16 },
      xaxis: { title: { text: "รายได้ต่อปี (USD)", standoff: 10 }, tickprefix: "$", gridcolor: "#F5F5F4", automargin: true },
      yaxis: { title: { text: "จำนวนลูกค้า", standoff: 10 }, gridcolor: "#F5F5F4", automargin: true },
      legend: { orientation: "h", y: 1.14, x: 0, font: { size: 11 } },
    }),
    PLOTLY_CONFIG
  );

  const ageVals = d.by_age_group.map((r) => r["Buy Rate (%)"]);
  Plotly.react(
    "chart-age",
    [
      {
        type: "bar",
        x: d.by_age_group.map((r) => r["Age Group"]),
        y: ageVals,
        customdata: d.by_age_group.map((r) => [r.Yes, r.Total]),
        text: ageVals.map((v) => `${v}%`),
        textposition: "outside",
        cliponaxis: false,
        marker: { color: COLOR_YES, opacity: 0.85 },
        hovertemplate: "<b>%{x}</b><br>อัตราการซื้อ: %{y}%<br>ซื้อ %{customdata[0]} / %{customdata[1]} ราย<extra></extra>",
      },
    ],
    baseLayout({ yaxis: { range: [0, pctHeadroom(ageVals, 75)], ticksuffix: "%", gridcolor: "#F5F5F4" }, margin: { t: 28, b: 42, l: 46, r: 14 } }),
    PLOTLY_CONFIG
  );

  const carVals = d.by_cars.map((r) => r["Buy Rate (%)"]);
  Plotly.react(
    "chart-cars",
    [
      {
        type: "bar",
        x: d.by_cars.map((r) => r["CarsLabel"]),
        y: carVals,
        customdata: d.by_cars.map((r) => [r.Yes, r.Total]),
        text: carVals.map((v) => `${v}%`),
        textposition: "outside",
        cliponaxis: false,
        marker: { color: d.by_cars.map((_, idx) => (idx <= 1 ? COLOR_YES : "#A8A29E")) },
        hovertemplate: "<b>%{x}</b><br>อัตราการซื้อ: %{y}%<br>ซื้อ %{customdata[0]} / %{customdata[1]} ราย<br><i>คลิกเพื่อกรอง</i><extra></extra>",
      },
    ],
    baseLayout({ yaxis: { range: [0, pctHeadroom(carVals, 80)], ticksuffix: "%", gridcolor: "#F5F5F4" }, margin: { t: 28, b: 42, l: 46, r: 14 } }),
    PLOTLY_CONFIG
  );
  bindPlotlyClick("chart-cars", (ev) => {
    const num = parseInt(String(ev?.points?.[0]?.x || ""), 10);
    if (!Number.isNaN(num)) toggleCrossFilter("cars", num);
  });
}

function renderOccupationAndMissingCharts(d) {
  const occRev = d.by_occupation.toReversed();
  const occVals = occRev.map((r) => r["Buy Rate (%)"]);
  Plotly.react(
    "chart-occupation",
    [
      {
        type: "bar",
        orientation: "h",
        y: occRev.map((r) => r["Occupation"]),
        x: occVals,
        customdata: occRev.map((r) => [r.Yes, r.Total]),
        text: occVals.map((v) => `${v}%`),
        textposition: "outside",
        cliponaxis: false,
        marker: { color: COLOR_INK, opacity: 0.85 },
        hovertemplate: "<b>%{y}</b><br>อัตราการซื้อ: %{x}%<br>ซื้อ %{customdata[0]} / %{customdata[1]} ราย<br><i>คลิกเพื่อกรอง</i><extra></extra>",
      },
    ],
    baseLayout({
      margin: { t: 12, b: 36, l: 118, r: 52 },
      xaxis: { range: [0, pctHeadroom(occVals, 75)], ticksuffix: "%", gridcolor: "#F5F5F4" },
      yaxis: { automargin: true, gridcolor: "#F5F5F4" },
    }),
    PLOTLY_CONFIG
  );
  bindPlotlyClick("chart-occupation", (ev) => {
    const val = ev?.points?.[0]?.y;
    if (val) toggleCrossFilter("occupations", String(val));
  });

  const missingTotal = d.missing_summary.reduce((acc, r) => acc + Number(r["Missing Count"]), 0);
  document.getElementById("missing-badge").textContent =
    missingTotal > 0 ? `พบค่าว่างรวม ${missingTotal} ช่อง (${d.missing_summary.length} คอลัมน์)` : "ไม่พบค่าว่าง (100% ครบถ้วน)";

  if (d.missing_summary.length > 0) {
    const mRev = d.missing_summary.toReversed();
    const maxMiss = Math.max(...mRev.map((r) => Number(r["Missing Count"])), 1);
    Plotly.react(
      "chart-missing",
      [
        {
          type: "bar",
          orientation: "h",
          y: mRev.map((r) => r["Column"]),
          x: mRev.map((r) => r["Missing Count"]),
          text: mRev.map((r) => `${r["Missing Count"]} (${r["Missing (%)"]}%)`),
          textposition: "outside",
          cliponaxis: false,
          marker: { color: "#D97706" },
        },
      ],
      baseLayout({
        margin: { t: 12, b: 48, l: 118, r: 90 },
        xaxis: { range: [0, Math.ceil(maxMiss * 1.28)], title: { text: "จำนวนช่องที่ว่าง", standoff: 12 }, gridcolor: "#F5F5F4", automargin: true },
        yaxis: { automargin: true, gridcolor: "#F5F5F4" },
      }),
      PLOTLY_CONFIG
    );
  } else {
    purgeChart("chart-missing", "ชุดข้อมูลที่กรองไม่มีค่าว่าง");
  }
}

function renderDashboard(d) {
  const totalRows = renderDashboardKpis(d.kpis || {});
  renderCrossFilterChips();
  renderDashboardInsights(d.insights);

  if (totalRows === 0) {
    DASHBOARD_CHART_IDS.forEach((id) => purgeChart(id, "ไม่พบข้อมูลตามเงื่อนไขที่กรอง"));
    document.getElementById("missing-badge").textContent = "ไม่มีข้อมูลตามตัวกรอง";
    return;
  }

  renderPrimaryCrossFilterCharts(d);
  renderHeatmap(d.heatmap);
  renderDemoSwitchChart(d);
  renderSecondaryDashboardCharts(d);
  renderOccupationAndMissingCharts(d);
}
