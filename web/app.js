/* Bike Buyer Predictor — Swiss Editorial Light Frontend */

const STATE = {
  meta: null,
  activeView: "predict",
  activeAdminTab: "add",
  activeKnnTab: "weights",
  activeDemoDim: "education",
  whatIf: false,
  lastPredictRes: null,
  lastDashboardData: null,
  filters: {
    regions: new Set(),
    genders: new Set(),
    ageMin: null,
    ageMax: null,
    commutes: new Set(),
    occupations: new Set(),
    cars: new Set(),
  },
  adminPage: { q: "", offset: 0, limit: 25, total: 0 },
  dashboardLoaded: false,
  historyLoaded: false,
};

let _predictAbortController = null;
let _whatIfTimer = null;

const PLOTLY_CONFIG = { responsive: true, displayModeBar: false };
const PLOTLY_FONT = { family: "IBM Plex Sans Thai, sans-serif", color: "#57534E", size: 12 };
const COLOR_YES = "#047857";
const COLOR_NO = "#DC2626";
const COLOR_NEUTRAL = "#A8A29E";
const COLOR_INK = "#0C0A09";

function escHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtMoney(n) {
  if (n == null || Number.isNaN(Number(n))) return "–";
  return "$" + Math.round(Number(n)).toLocaleString("en-US");
}

function showToast(message, isError = false) {
  const container = document.getElementById("toast-container");
  if (!container) {
    console.error(message);
    return;
  }
  const el = document.createElement("div");
  el.className = `toast-item${isError ? " error" : ""}`;
  el.setAttribute("role", "status");
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3400);
}

let _activeModalCleanup = null;

function showConfirm(title, body, onConfirm) {
  if (_activeModalCleanup) _activeModalCleanup();
  const modal = document.getElementById("confirm-modal");
  const confirmBtn = document.getElementById("modal-confirm");
  const cancelBtn = document.getElementById("modal-cancel");
  const prevFocused = document.activeElement;
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").textContent = body;
  modal.classList.remove("hidden");
  cancelBtn.focus();

  const onKeyDown = (e) => {
    if (e.key === "Escape") {
      cleanup();
    }
  };
  const onBackdropClick = (e) => {
    if (e.target === modal) {
      cleanup();
    }
  };

  const cleanup = () => {
    modal.classList.add("hidden");
    confirmBtn.onclick = null;
    cancelBtn.onclick = null;
    document.removeEventListener("keydown", onKeyDown);
    modal.removeEventListener("click", onBackdropClick);
    _activeModalCleanup = null;
    if (prevFocused && typeof prevFocused.focus === "function") {
      prevFocused.focus();
    }
  };

  _activeModalCleanup = cleanup;
  document.addEventListener("keydown", onKeyDown);
  modal.addEventListener("click", onBackdropClick);
  cancelBtn.onclick = cleanup;
  confirmBtn.onclick = async () => {
    cleanup();
    try {
      await onConfirm();
    } catch (err) {
      showToast(err?.message || "ดำเนินการไม่สำเร็จ", true);
    }
  };
}

function resizeVisibleCharts(sectionId) {
  const sec = document.getElementById(sectionId);
  if (!sec || sec.classList.contains("hidden")) return;
  requestAnimationFrame(() => {
    sec.querySelectorAll(".js-plotly-plot").forEach((el) => {
      if (el.offsetParent === null) return;
      try {
        Plotly.Plots.resize(el);
      } catch (_) {}
    });
  });
}

function purgeChart(id, emptyMessage = null) {
  const el = document.getElementById(id);
  if (!el) return;
  try {
    Plotly.purge(el);
  } catch (_) {}
  if (emptyMessage !== null) {
    el.innerHTML = `<div class="h-full flex items-center justify-center text-sm text-stone-500">${escHtml(emptyMessage)}</div>`;
  }
}

function bindPlotlyClick(id, handler) {
  const el = document.getElementById(id);
  if (!el || typeof el.on !== "function") return;
  if (typeof el.removeAllListeners === "function") {
    el.removeAllListeners("plotly_click");
  }
  el.on("plotly_click", handler);
}

async function apiJson(url, options = {}) {
  const resp = await fetch(url, options);
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `HTTP ${resp.status}`);
  }
  return data;
}

function fillSelect(id, values, defaultVal = null) {
  const el = document.getElementById(id);
  if (!el) return;
  el.innerHTML = values.map((v) => `<option value="${escHtml(v)}">${escHtml(v)}</option>`).join("");
  if (defaultVal && values.includes(defaultVal)) {
    el.value = defaultVal;
  }
}

/* ==================== INITIALIZATION ==================== */

async function loadMeta() {
  const meta = await apiJson("/api/meta");
  STATE.meta = meta;

  document.getElementById("status-pill-text").textContent =
    `${meta.total_rows.toLocaleString("en-US")} รายการ · K=${meta.model.k}`;

  const opts = meta.options;
  const fieldMap = [
    ["f-gender", "Gender", "Male"],
    ["f-marital", "Marital Status", "Single"],
    ["f-education", "Education", "Bachelors"],
    ["f-occupation", "Occupation", "Professional"],
    ["f-home", "Home Owner", "Yes"],
    ["f-commute", "Commute Distance", "0-1 Miles"],
    ["f-region", "Region", "Pacific"],
    ["a-gender", "Gender", "Male"],
    ["a-marital", "Marital Status", "Single"],
    ["a-education", "Education", "Bachelors"],
    ["a-occupation", "Occupation", "Professional"],
    ["a-home", "Home Owner", "Yes"],
    ["a-commute", "Commute Distance", "0-1 Miles"],
    ["a-region", "Region", "Pacific"],
  ];
  for (const [id, col, def] of fieldMap) {
    fillSelect(id, opts[col] || [], def);
  }
  document.getElementById("a-id").value = meta.next_id;

  // Initialize dashboard filter pills
  STATE.filters.regions = new Set(opts["Region"] || []);
  STATE.filters.genders = new Set(opts["Gender"] || []);
  STATE.filters.ageMin = meta.age_bounds.min;
  STATE.filters.ageMax = meta.age_bounds.max;

  document.getElementById("filter-age-min").value = meta.age_bounds.min;
  document.getElementById("filter-age-max").value = meta.age_bounds.max;
  renderFilterPills();
}

function renderFilterPills() {
  const opts = STATE.meta?.options || {};
  const regionBox = document.getElementById("filter-regions");
  const regions = opts["Region"] || [];
  if (regionBox.children.length !== regions.length) {
    regionBox.innerHTML = regions
      .map(
        (r) =>
          `<button type="button" class="filter-pill" data-filter-region="${escHtml(r)}" aria-pressed="true">${escHtml(r)}</button>`
      )
      .join("");
    regionBox.querySelectorAll("[data-filter-region]").forEach((btn) => {
      btn.onclick = () => {
        const val = btn.dataset.filterRegion;
        if (STATE.filters.regions.has(val) && STATE.filters.regions.size > 1) {
          STATE.filters.regions.delete(val);
        } else {
          STATE.filters.regions.add(val);
        }
        renderFilterPills();
        loadDashboard();
      };
    });
  }
  regionBox.querySelectorAll("[data-filter-region]").forEach((btn) => {
    const active = STATE.filters.regions.has(btn.dataset.filterRegion);
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", String(active));
  });

  const genderBox = document.getElementById("filter-genders");
  const genders = opts["Gender"] || [];
  if (genderBox.children.length !== genders.length) {
    genderBox.innerHTML = genders
      .map(
        (g) =>
          `<button type="button" class="filter-pill" data-filter-gender="${escHtml(g)}" aria-pressed="true">${escHtml(g)}</button>`
      )
      .join("");
    genderBox.querySelectorAll("[data-filter-gender]").forEach((btn) => {
      btn.onclick = () => {
        const val = btn.dataset.filterGender;
        if (STATE.filters.genders.has(val) && STATE.filters.genders.size > 1) {
          STATE.filters.genders.delete(val);
        } else {
          STATE.filters.genders.add(val);
        }
        renderFilterPills();
        loadDashboard();
      };
    });
  }
  genderBox.querySelectorAll("[data-filter-gender]").forEach((btn) => {
    const active = STATE.filters.genders.has(btn.dataset.filterGender);
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", String(active));
  });
}

/* ==================== NAVIGATION ==================== */

function switchView(viewName) {
  STATE.activeView = viewName;
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    const isActive = btn.dataset.view === viewName;
    btn.classList.toggle("active", isActive);
    if (isActive) {
      btn.setAttribute("aria-current", "page");
    } else {
      btn.removeAttribute("aria-current");
    }
  });
  document.querySelectorAll(".view-panel").forEach((sec) => {
    sec.classList.toggle("hidden", sec.id !== `view-${viewName}`);
  });

  if (viewName === "dashboard") {
    if (!STATE.dashboardLoaded) {
      loadDashboard();
    } else {
      resizeVisibleCharts("view-dashboard");
    }
  } else if (viewName === "history") {
    if (!STATE.historyLoaded) {
      loadHistory();
    } else {
      resizeVisibleCharts("view-history");
    }
  } else if (viewName === "admin") {
    if (STATE.activeAdminTab === "manage") {
      loadAdminCustomers();
    } else if (STATE.activeAdminTab === "eval") {
      resizeVisibleCharts("view-admin");
    }
  } else if (viewName === "predict") {
    resizeVisibleCharts("view-predict");
  }
}

function switchAdminTab(tabName) {
  STATE.activeAdminTab = tabName;
  document.querySelectorAll(".sub-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.adminTab === tabName);
  });
  ["add", "manage", "upload", "eval"].forEach((t) => {
    document.getElementById(`admin-tab-${t}`).classList.toggle("hidden", t !== tabName);
  });
  if (tabName === "manage") {
    loadAdminCustomers();
  } else if (tabName === "eval") {
    resizeVisibleCharts("view-admin");
  }
}

/* ==================== VIEW 1: PREDICT ==================== */

function syncSlidersFromForm() {
  const inc = Number(document.getElementById("f-income").value || 60000);
  const age = Number(document.getElementById("f-age").value || 35);
  const cars = Number(document.getElementById("f-cars").value || 0);
  const sInc = document.getElementById("slider-income");
  const sAge = document.getElementById("slider-age");
  const sCars = document.getElementById("slider-cars");
  if (sInc) {
    sInc.value = String(Math.max(Number(sInc.min), Math.min(Number(sInc.max), inc)));
    document.getElementById("slider-income-val").textContent = fmtMoney(inc);
  }
  if (sAge) {
    sAge.value = String(Math.max(Number(sAge.min), Math.min(Number(sAge.max), age)));
    document.getElementById("slider-age-val").textContent = `${age} ปี`;
  }
  if (sCars) {
    sCars.value = String(Math.max(Number(sCars.min), Math.min(Number(sCars.max), cars)));
    document.getElementById("slider-cars-val").textContent = `${cars} คัน`;
  }
}

function applyPreset(presetKey, silent = false) {
  const presets = STATE.meta?.presets || {};
  const p = presets[presetKey];
  if (!p) return;
  document.getElementById("f-marital").value = p["Marital Status"];
  document.getElementById("f-gender").value = p["Gender"];
  document.getElementById("f-income").value = p["Income"];
  document.getElementById("f-children").value = p["Children"];
  document.getElementById("f-education").value = p["Education"];
  document.getElementById("f-occupation").value = p["Occupation"];
  document.getElementById("f-home").value = p["Home Owner"];
  document.getElementById("f-cars").value = p["Cars"];
  document.getElementById("f-commute").value = p["Commute Distance"];
  document.getElementById("f-region").value = p["Region"];
  document.getElementById("f-age").value = p["Age"];
  syncSlidersFromForm();
  if (STATE.whatIf) {
    scheduleWhatIfPredict();
  } else if (!silent) {
    showToast("โหลดโปรไฟล์ตัวอย่างแล้ว — กดวิเคราะห์เพื่อดูผล");
  }
}

function resetPredictForm() {
  applyPreset("likely_yes", true);
  document.getElementById("predict-result").classList.add("hidden");
  document.getElementById("predict-empty").classList.remove("hidden");
}

function buildPredictPayload(saveHistory) {
  return {
    marital_status: document.getElementById("f-marital").value,
    gender: document.getElementById("f-gender").value,
    income: Number(document.getElementById("f-income").value),
    children: Number(document.getElementById("f-children").value),
    education: document.getElementById("f-education").value,
    occupation: document.getElementById("f-occupation").value,
    home_owner: document.getElementById("f-home").value,
    cars: Number(document.getElementById("f-cars").value),
    commute_distance: document.getElementById("f-commute").value,
    region: document.getElementById("f-region").value,
    age: Number(document.getElementById("f-age").value),
    save_history: saveHistory,
  };
}

async function runPredictRequest(saveHistory) {
  if (_predictAbortController) {
    _predictAbortController.abort();
  }
  _predictAbortController = new AbortController();
  const payload = buildPredictPayload(saveHistory);
  const res = await apiJson("/api/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal: _predictAbortController.signal,
  });
  STATE.lastPredictRes = res;
  renderPredictionResult(res);
  if (res.saved_to_history) {
    STATE.historyLoaded = false;
  }
}

function scheduleWhatIfPredict() {
  if (!STATE.whatIf) return;
  clearTimeout(_whatIfTimer);
  _whatIfTimer = setTimeout(async () => {
    try {
      await runPredictRequest(false);
    } catch (err) {
      if (err?.name !== "AbortError") {
        showToast(`จำลอง What-If ไม่สำเร็จ: ${err.message}`, true);
      }
    }
  }, 250);
}

async function handlePredictSubmit(e) {
  e.preventDefault();
  const btn = document.getElementById("btn-predict");
  btn.disabled = true;

  try {
    await runPredictRequest(!STATE.whatIf);
  } catch (err) {
    if (err?.name !== "AbortError") {
      showToast(`ทำนายไม่สำเร็จ: ${err.message}`, true);
    }
  } finally {
    btn.disabled = false;
  }
}

function switchKnnTab(tabName) {
  STATE.activeKnnTab = tabName;
  document.querySelectorAll("[data-knn-tab]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.knnTab === tabName);
  });
  document.getElementById("panel-knn-weights").classList.toggle("hidden", tabName !== "weights");
  document.getElementById("panel-knn-map").classList.toggle("hidden", tabName !== "map");
  if (STATE.lastPredictRes) {
    if (tabName === "map") {
      renderNeighborMap(STATE.lastPredictRes);
    } else {
      renderNeighborWeights(STATE.lastPredictRes);
    }
  }
  resizeVisibleCharts("view-predict");
}

function renderNeighborWeights(res) {
  const neighbors = res.neighbors || [];
  if (!neighbors.length) {
    purgeChart("chart-neighbor-weights", "ไม่พบข้อมูลเพื่อนบ้าน");
    return;
  }
  const rev = [...neighbors].reverse();
  const labels = rev.map((n) => `#${n.Rank} (ID ${n.ID})`);
  const weights = rev.map((n) => Number(n.Weight));
  const colors = rev.map((n) => (n["Purchased Bike"] === "Yes" ? COLOR_YES : COLOR_NO));
  const customData = rev.map((n) => [n["Purchased Bike"], Number(n.Distance).toFixed(4), fmtMoney(n.Income), n.Region ?? "–"]);
  const maxW = Math.max(...weights, 0.1);

  Plotly.react(
    "chart-neighbor-weights",
    [
      {
        type: "bar",
        orientation: "h",
        y: labels,
        x: weights,
        customdata: customData,
        marker: { color: colors, opacity: 0.88 },
        text: weights.map((w) => w.toFixed(3)),
        textposition: "outside",
        cliponaxis: false,
        hovertemplate:
          "<b>%{y}</b><br>ผลจริง: %{customdata[0]}<br>น้ำหนัก (1/d): %{x:.4f}<br>ระยะทาง (d): %{customdata[1]}<br>รายได้: %{customdata[2]} · %{customdata[3]}<extra></extra>",
      },
    ],
    baseLayout({
      margin: { t: 10, b: 36, l: 112, r: 54 },
      xaxis: {
        title: { text: "น้ำหนักโหวต (1/d)", standoff: 8 },
        range: [0, maxW * 1.22],
        gridcolor: "#F5F5F4",
      },
      yaxis: { automargin: true, tickfont: { size: 10 } },
    }),
    PLOTLY_CONFIG
  );
}

function renderNeighborMap(res) {
  const nmap = res.neighbor_map;
  if (!nmap || !nmap.query) {
    purgeChart("chart-neighbor-map", "ไม่พบข้อมูลแผนภาพ PCA");
    return;
  }
  const bgYes = nmap.background.filter((p) => p.purchased_bike === "Yes");
  const bgNo = nmap.background.filter((p) => p.purchased_bike !== "Yes");
  const nYes = nmap.neighbors.filter((p) => p.purchased_bike === "Yes");
  const nNo = nmap.neighbors.filter((p) => p.purchased_bike !== "Yes");
  const q = nmap.query;
  const [v1, v2] = nmap.explained_variance_pct || [0, 0];

  // Connector lines from query to each K=18 neighbor
  const lineX = [];
  const lineY = [];
  nmap.neighbors.forEach((n) => {
    lineX.push(q.x, n.x, null);
    lineY.push(q.y, n.y, null);
  });

  Plotly.react(
    "chart-neighbor-map",
    [
      {
        type: "scatter",
        mode: "markers",
        name: "ชุดข้อมูล: ซื้อ (Yes)",
        x: bgYes.map((p) => p.x),
        y: bgYes.map((p) => p.y),
        marker: { color: COLOR_YES, size: 5, opacity: 0.16 },
        hoverinfo: "skip",
      },
      {
        type: "scatter",
        mode: "markers",
        name: "ชุดข้อมูล: ไม่ซื้อ (No)",
        x: bgNo.map((p) => p.x),
        y: bgNo.map((p) => p.y),
        marker: { color: "#A8A29E", size: 5, opacity: 0.18 },
        hoverinfo: "skip",
      },
      {
        type: "scatter",
        mode: "lines",
        name: "เส้นเชื่อม K=18",
        x: lineX,
        y: lineY,
        line: { color: "#D6D3D1", width: 1 },
        hoverinfo: "skip",
        showlegend: false,
      },
      {
        type: "scatter",
        mode: "markers",
        name: "เพื่อนบ้าน K=18 (Yes)",
        x: nYes.map((n) => n.x),
        y: nYes.map((n) => n.y),
        customdata: nYes.map((n) => [n.rank, n.id, Number(n.distance).toFixed(4), Number(n.weight).toFixed(3)]),
        marker: { color: COLOR_YES, size: 9, line: { color: "#FFFFFF", width: 1.2 } },
        hovertemplate:
          "<b>เพื่อนบ้าน #%{customdata[0]} (ID %{customdata[1]})</b><br>ผลจริง: Yes<br>ระยะทางจริง (d): %{customdata[2]}<br>น้ำหนัก (1/d): %{customdata[3]}<extra></extra>",
      },
      {
        type: "scatter",
        mode: "markers",
        name: "เพื่อนบ้าน K=18 (No)",
        x: nNo.map((n) => n.x),
        y: nNo.map((n) => n.y),
        customdata: nNo.map((n) => [n.rank, n.id, Number(n.distance).toFixed(4), Number(n.weight).toFixed(3)]),
        marker: { color: COLOR_NO, size: 9, line: { color: "#FFFFFF", width: 1.2 } },
        hovertemplate:
          "<b>เพื่อนบ้าน #%{customdata[0]} (ID %{customdata[1]})</b><br>ผลจริง: No<br>ระยะทางจริง (d): %{customdata[2]}<br>น้ำหนัก (1/d): %{customdata[3]}<extra></extra>",
      },
      {
        type: "scatter",
        mode: "markers",
        name: "ลูกค้าที่กรอก",
        x: [q.x],
        y: [q.y],
        marker: { color: COLOR_INK, size: 13, symbol: "star", line: { color: "#FFFFFF", width: 1.5 } },
        hovertemplate: "<b>ลูกค้าที่กรอก</b><br>PC1: %{x:.2f}, PC2: %{y:.2f}<extra></extra>",
      },
    ],
    baseLayout({
      margin: { t: 28, b: 42, l: 48, r: 16 },
      xaxis: { title: { text: `PC1 (${v1}% variance)`, standoff: 8 }, gridcolor: "#F5F5F4", zeroline: false },
      yaxis: { title: { text: `PC2 (${v2}% variance)`, standoff: 8 }, gridcolor: "#F5F5F4", zeroline: false },
      legend: { orientation: "h", y: 1.14, x: 0, font: { size: 10 } },
    }),
    PLOTLY_CONFIG
  );

  const noteEl = document.getElementById("pca-variance-note");
  if (noteEl) {
    noteEl.textContent = `หมายเหตุ: แผนภาพฉายมิติ Feature Space เหลือ 2 แกนด้วย PCA (อธิบายความแปรปรวนรวม ${(v1 + v2).toFixed(1)}%) — ค่า Distance (d) ใน Tooltip คือระยะทาง Euclidean จริงในมิติเต็ม`;
  }
}

function renderPredictionResult(res) {
  document.getElementById("predict-empty").classList.add("hidden");
  document.getElementById("predict-result").classList.remove("hidden");

  const isYes = res.prediction === "Yes";
  const card = document.getElementById("verdict-card");
  card.style.borderLeftColor = isYes ? COLOR_YES : COLOR_NO;

  document.getElementById("verdict-badge").innerHTML = isYes
    ? `<span class="badge-yes">มีแนวโน้มซื้อ · YES</span>`
    : `<span class="badge-no">มีแนวโน้มไม่ซื้อ · NO</span>`;

  document.getElementById("verdict-title").textContent = isYes
    ? "ลูกค้ารายนี้มีแนวโน้มจะซื้อจักรยาน"
    : "ลูกค้ารายนี้มีแนวโน้มจะไม่ซื้อจักรยาน";

  const kCount = res.neighbors?.length || STATE.meta?.model?.k || 18;
  document.getElementById("verdict-subtitle").textContent =
    `ผลโหวตถ่วงน้ำหนัก 1/d จากเพื่อนบ้านใกล้เคียง ${kCount} รายการ: ซื้อ ${res.vote_yes_pct.toFixed(1)}% เทียบกับ ไม่ซื้อ ${res.vote_no_pct.toFixed(1)}%`;

  document.getElementById("verdict-confidence").textContent = `${res.confidence_pct.toFixed(1)}%`;
  document.getElementById("vote-yes-label").textContent = `${res.vote_yes_pct.toFixed(1)}%`;
  document.getElementById("vote-no-label").textContent = `${res.vote_no_pct.toFixed(1)}%`;
  document.getElementById("vote-yes-bar").style.width = `${res.vote_yes_pct}%`;
  document.getElementById("vote-no-bar").style.width = `${res.vote_no_pct}%`;

  // Radar Chart — upright radial ticks along open 45-deg diagonal, zero spoke/center overlap
  const axes = [...res.radar.axes, res.radar.axes[0]];
  const closeArr = (arr) => [...arr, arr[0]];
  const radarHover = "<b>%{theta}</b><br>คะแนนสเกล: %{r:.1f}/100<extra>%{fullData.name}</extra>";
  Plotly.react(
    "chart-radar",
    [
      {
        type: "scatterpolar",
        r: closeArr(res.radar.customer),
        theta: axes,
        fill: "toself",
        fillcolor: "rgba(4, 120, 87, 0.16)",
        line: { color: COLOR_YES, width: 2.2 },
        marker: { size: 5, color: COLOR_YES },
        hovertemplate: radarHover,
        name: "ลูกค้าที่กรอก",
      },
      {
        type: "scatterpolar",
        r: closeArr(res.radar.buyer_avg),
        theta: axes,
        line: { color: COLOR_INK, width: 1.5, dash: "dash" },
        marker: { size: 4, color: COLOR_INK },
        hovertemplate: radarHover,
        name: "ค่าเฉลี่ยกลุ่มซื้อ",
      },
      {
        type: "scatterpolar",
        r: closeArr(res.radar.non_buyer_avg),
        theta: axes,
        line: { color: COLOR_NEUTRAL, width: 1.5, dash: "dot" },
        marker: { size: 4, color: COLOR_NEUTRAL },
        hovertemplate: radarHover,
        name: "ค่าเฉลี่ยกลุ่มไม่ซื้อ",
      },
    ],
    {
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: PLOTLY_FONT,
      margin: { t: 36, b: 64, l: 56, r: 56 },
      polar: {
        bgcolor: "rgba(0,0,0,0)",
        radialaxis: {
          visible: true,
          range: [0, 100],
          angle: 45,
          tickangle: 0,
          showline: false,
          ticks: "",
          tickvals: [25, 50, 75, 100],
          tickfont: { size: 10, color: "#6B655F" },
          gridcolor: "#E7E5E4",
        },
        angularaxis: {
          rotation: 90,
          direction: "clockwise",
          tickfont: { size: 12, color: "#0C0A09" },
          gridcolor: "#E7E5E4",
          linecolor: "#D6D3D1",
        },
      },
      legend: { orientation: "h", y: -0.22, x: 0.5, xanchor: "center", font: { size: 11 } },
    },
    PLOTLY_CONFIG
  );

  // Raw Comparison Strip
  const rawEl = document.getElementById("radar-raw-list");
  rawEl.innerHTML = res.radar.raw_table
    .map((row) => {
      const isIncome = row.Metric === "รายได้";
      const f = (v) => (isIncome ? fmtMoney(v) : Number(v).toLocaleString("en-US"));
      return `
        <div class="p-2.5 rounded-lg bg-stone-50 border border-stone-200/80">
          <div class="flex items-center justify-between text-xs">
            <span class="font-medium text-stone-600">${escHtml(row.Metric)}</span>
            <span class="font-mono-num font-bold text-stone-950">${f(row.Customer)}</span>
          </div>
          <div class="flex items-center justify-between text-[11px] text-stone-500 mt-1 font-mono-num">
            <span>กลุ่มซื้อ: ${f(row["Buyer Avg"])}</span>
            <span>ไม่ซื้อ: ${f(row["Non-Buyer Avg"])}</span>
          </div>
        </div>
      `;
    })
    .join("");

  const noteEl = document.getElementById("predict-history-note");
  if (noteEl) {
    noteEl.textContent = res.saved_to_history === false
      ? "โหมดทดลอง What-If: ไม่ได้บันทึกลง prediction_history.csv"
      : "บันทึกผลลง prediction_history.csv อัตโนมัติแล้ว";
  }

  // Render active K=18 visual tab (1/d weights or 2D PCA map)
  if (STATE.activeKnnTab === "map") {
    renderNeighborMap(res);
  } else {
    renderNeighborWeights(res);
  }

  // Neighbors Table
  const tbody = document.getElementById("neighbors-tbody");
  tbody.innerHTML = res.neighbors
    .map(
      (n) => `
      <tr>
        <td class="font-mono-num text-stone-500">#${escHtml(n.Rank)}</td>
        <td class="font-mono-num font-medium">${escHtml(n.ID)}</td>
        <td>${n["Purchased Bike"] === "Yes" ? '<span class="badge-yes">Yes</span>' : '<span class="badge-no">No</span>'}</td>
        <td class="font-mono-num">${Number(n.Distance).toFixed(4)}</td>
        <td class="font-mono-num font-semibold text-stone-900">${Number(n.Weight).toFixed(3)}</td>
        <td class="font-mono-num">${fmtMoney(n.Income)}</td>
        <td class="font-mono-num">${escHtml(n.Age ?? "–")}</td>
        <td>${escHtml(n["Commute Distance"] ?? "–")}</td>
        <td class="font-mono-num">${escHtml(n.Cars ?? "–")}</td>
        <td>${escHtml(n.Region ?? "–")}</td>
      </tr>
    `
    )
    .join("");
}

/* ==================== VIEW 2: DASHBOARD ==================== */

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

function renderCrossFilterChips() {
  const bar = document.getElementById("active-cross-filters");
  if (!bar) return;
  const chips = [];
  STATE.filters.commutes.forEach((v) =>
    chips.push({ key: "commutes", val: v, text: `ระยะทาง: ${v}` })
  );
  STATE.filters.cars.forEach((v) =>
    chips.push({ key: "cars", val: v, text: `รถยนต์: ${v} คัน` })
  );
  STATE.filters.occupations.forEach((v) =>
    chips.push({ key: "occupations", val: v, text: `อาชีพ: ${v}` })
  );

  if (!chips.length) {
    bar.classList.add("hidden");
    bar.innerHTML = "";
    return;
  }

  bar.classList.remove("hidden");
  bar.innerHTML =
    `<span class="font-semibold text-stone-500">กรองข้ามมิติ (Cross-Filter):</span>` +
    chips
      .map(
        (c) =>
          `<button type="button" class="cross-chip" data-cf-key="${escHtml(c.key)}" data-cf-val="${escHtml(c.val)}">${escHtml(c.text)} <span aria-hidden="true">×</span></button>`
      )
      .join("");

  bar.querySelectorAll("[data-cf-key]").forEach((btn) => {
    btn.onclick = () => {
      const k = btn.dataset.cfKey;
      const rawV = btn.dataset.cfVal;
      const v = k === "cars" ? Number(rawV) : rawV;
      toggleCrossFilter(k, v);
    };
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
    row.map((val, ci) => {
      const tot = hm.totals[ri][ci];
      const yes = hm.yes_counts[ri][ci];
      return val == null ? "–" : `${val}%<br>(${yes}/${tot})`;
    })
  );
  const customMatrix = hm.z.map((row, ri) =>
    row.map((val, ci) => {
      const tot = hm.totals[ri][ci];
      const yes = hm.yes_counts[ri][ci];
      return val == null ? "ไม่มีข้อมูล" : `${val}% (ซื้อ ${yes}/${tot} ราย)`;
    })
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
        colorscale: [
          [0, "#F5F5F4"],
          [0.45, "#A7F3D0"],
          [1, "#047857"],
        ],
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

function renderDemoSwitchChart(d) {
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
  const rev = [...active.rows].reverse();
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

async function loadDashboard() {
  if (!STATE.meta) return;
  const opts = STATE.meta.options || {};
  const allRegions = opts["Region"] || [];
  const allGenders = opts["Gender"] || [];
  const bounds = STATE.meta?.age_bounds || { min: 18, max: 90 };

  const params = new URLSearchParams();
  if (STATE.filters.regions.size > 0 && STATE.filters.regions.size < allRegions.length) {
    params.set("regions", [...STATE.filters.regions].join(","));
  }
  if (STATE.filters.genders.size > 0 && STATE.filters.genders.size < allGenders.length) {
    params.set("genders", [...STATE.filters.genders].join(","));
  }
  if (STATE.filters.commutes.size > 0) {
    params.set("commutes", [...STATE.filters.commutes].join(","));
  }
  if (STATE.filters.occupations.size > 0) {
    params.set("occupations", [...STATE.filters.occupations].join(","));
  }
  if (STATE.filters.cars.size > 0) {
    params.set("cars", [...STATE.filters.cars].join(","));
  }
  const rawMin = document.getElementById("filter-age-min").value.trim();
  const rawMax = document.getElementById("filter-age-max").value.trim();
  let ageMin = rawMin === "" || Number.isNaN(Number(rawMin)) ? bounds.min : Number(rawMin);
  let ageMax = rawMax === "" || Number.isNaN(Number(rawMax)) ? bounds.max : Number(rawMax);
  ageMin = Math.max(bounds.min, Math.min(bounds.max, ageMin));
  ageMax = Math.max(bounds.min, Math.min(bounds.max, ageMax));
  if (ageMin > ageMax) {
    [ageMin, ageMax] = [ageMax, ageMin];
  }
  document.getElementById("filter-age-min").value = ageMin;
  document.getElementById("filter-age-max").value = ageMax;
  if (ageMin > bounds.min || ageMax < bounds.max) {
    params.set("age_min", String(ageMin));
    params.set("age_max", String(ageMax));
  }

  const qs = params.toString() ? `?${params.toString()}` : "";
  try {
    const data = await apiJson(`/api/dashboard${qs}`);
    STATE.lastDashboardData = data;
    renderDashboard(data);
    STATE.dashboardLoaded = true;
    resizeVisibleCharts("view-dashboard");
  } catch (err) {
    showToast(`โหลดแดชบอร์ดไม่สำเร็จ: ${err.message}`, true);
  }
}

function baseLayout(extra = {}) {
  return {
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: PLOTLY_FONT,
    margin: { t: 18, b: 42, l: 48, r: 16 },
    xaxis: { gridcolor: "#F5F5F4", linecolor: "#E7E5E4", zeroline: false },
    yaxis: { gridcolor: "#F5F5F4", linecolor: "#E7E5E4", zeroline: false },
    ...extra,
  };
}

function pctHeadroom(values, floor = 75) {
  const mx = Math.max(...values, 0);
  return Math.min(115, Math.max(floor, Math.ceil(mx * 1.18)));
}

function renderDashboard(d) {
  const k = d.kpis || {};
  const totalRows = Number(k.total_rows || 0);
  document.getElementById("kpi-total").textContent = `${totalRows.toLocaleString("en-US")} รายการ`;
  document.getElementById("kpi-completeness").textContent = `ความสมบูรณ์ข้อมูล ${Number(k.completeness_pct || 0).toFixed(1)}%`;
  document.getElementById("kpi-buy-rate").textContent = `${Number(k.buy_rate_pct || 0).toFixed(1)}%`;
  document.getElementById("kpi-yes-no").textContent = `ซื้อ ${Number(k.yes_count || 0).toLocaleString()} / ไม่ซื้อ ${Number(k.no_count || 0).toLocaleString()}`;
  document.getElementById("kpi-income").textContent = fmtMoney(k.avg_income);
  document.getElementById("kpi-income-split").textContent = `ซื้อ ${fmtMoney(k.buyer_avg_income)} · ไม่ซื้อ ${fmtMoney(k.non_buyer_avg_income)}`;
  document.getElementById("kpi-age").textContent = k.avg_age != null && !Number.isNaN(Number(k.avg_age)) ? `${Number(k.avg_age).toFixed(1)} ปี` : "–";

  renderCrossFilterChips();
  renderDashboardInsights(d.insights);

  if (totalRows === 0) {
    [
      "chart-commute",
      "chart-region",
      "chart-heatmap",
      "chart-demo-switch",
      "chart-income",
      "chart-age",
      "chart-cars",
      "chart-occupation",
      "chart-missing",
    ].forEach((id) => purgeChart(id, "ไม่พบข้อมูลตามเงื่อนไขที่กรอง"));
    document.getElementById("missing-badge").textContent = "ไม่มีข้อมูลตามตัวกรอง";
    return;
  }

  // 1. Commute Distance (Click-to-Cross-Filter)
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
        marker: {
          color: d.by_commute.map((r) =>
            STATE.filters.commutes.has(r["Commute Distance"]) || r["Buy Rate (%)"] === maxCommute ? COLOR_YES : "#D6D3D1"
          ),
          line: { width: 0 },
        },
        hovertemplate: "<b>%{x}</b><br>อัตราการซื้อ: %{y}%<br>ซื้อ %{customdata[0]} / %{customdata[1]} ราย<br><i>คลิกเพื่อกรอง</i><extra></extra>",
      },
    ],
    baseLayout({
      yaxis: { range: [0, pctHeadroom(commuteVals, 75)], ticksuffix: "%", gridcolor: "#F5F5F4" },
      margin: { t: 28, b: 42, l: 46, r: 14 },
    }),
    PLOTLY_CONFIG
  );
  bindPlotlyClick("chart-commute", (ev) => {
    const val = ev?.points?.[0]?.x;
    if (val) toggleCrossFilter("commutes", String(val));
  });

  // 2. Region (Click-to-Cross-Filter)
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
        marker: {
          color: regionVals.map((v, i) => (v === maxRegion ? COLOR_YES : i % 2 === 1 ? "#44403C" : "#A8A29E")),
        },
        hovertemplate: "<b>%{x}</b><br>อัตราการซื้อ: %{y}%<br>ซื้อ %{customdata[0]} / %{customdata[1]} ราย<br><i>คลิกเพื่อกรองภูมิภาค</i><extra></extra>",
      },
    ],
    baseLayout({
      yaxis: { range: [0, pctHeadroom(regionVals, 80)], ticksuffix: "%", gridcolor: "#F5F5F4" },
      margin: { t: 28, b: 42, l: 46, r: 14 },
    }),
    PLOTLY_CONFIG
  );
  bindPlotlyClick("chart-region", (ev) => {
    const val = ev?.points?.[0]?.x;
    if (!val) return;
    const allRegions = STATE.meta?.options?.Region || [];
    if (STATE.filters.regions.size === 1 && STATE.filters.regions.has(val)) {
      STATE.filters.regions = new Set(allRegions);
    } else {
      STATE.filters.regions = new Set([String(val)]);
    }
    renderFilterPills();
    loadDashboard();
  });

  // 2B. 2D Heatmap & Demographics Switcher
  renderHeatmap(d.heatmap);
  renderDemoSwitchChart(d);

  // 3. Income Histogram (legend at top — zero overlap!)
  Plotly.react(
    "chart-income",
    [
      {
        type: "histogram",
        x: d.income_distribution.yes,
        name: "ซื้อจักรยาน (Yes)",
        opacity: 0.72,
        marker: { color: COLOR_YES },
        nbinsx: 16,
      },
      {
        type: "histogram",
        x: d.income_distribution.no,
        name: "ไม่ซื้อจักรยาน (No)",
        opacity: 0.55,
        marker: { color: "#A8A29E" },
        nbinsx: 16,
      },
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

  // 4. Age Group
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
    baseLayout({
      yaxis: { range: [0, pctHeadroom(ageVals, 75)], ticksuffix: "%", gridcolor: "#F5F5F4" },
      margin: { t: 28, b: 42, l: 46, r: 14 },
    }),
    PLOTLY_CONFIG
  );

  // 5. Cars (Click-to-Cross-Filter)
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
    baseLayout({
      yaxis: { range: [0, pctHeadroom(carVals, 80)], ticksuffix: "%", gridcolor: "#F5F5F4" },
      margin: { t: 28, b: 42, l: 46, r: 14 },
    }),
    PLOTLY_CONFIG
  );
  bindPlotlyClick("chart-cars", (ev) => {
    const label = String(ev?.points?.[0]?.x || "");
    const num = parseInt(label, 10);
    if (!Number.isNaN(num)) toggleCrossFilter("cars", num);
  });

  // 6. Occupation (Horizontal Bar + Click-to-Cross-Filter)
  const occRev = [...d.by_occupation].reverse();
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

  // 7. Missing Values
  const missingTotal = d.missing_summary.reduce((acc, r) => acc + Number(r["Missing Count"]), 0);
  document.getElementById("missing-badge").textContent =
    missingTotal > 0 ? `พบค่าว่างรวม ${missingTotal} ช่อง (${d.missing_summary.length} คอลัมน์)` : "ไม่พบค่าว่าง (100% ครบถ้วน)";

  if (d.missing_summary.length > 0) {
    const mRev = [...d.missing_summary].reverse();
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
        xaxis: {
          range: [0, Math.ceil(maxMiss * 1.28)],
          title: { text: "จำนวนช่องที่ว่าง", standoff: 12 },
          gridcolor: "#F5F5F4",
          automargin: true,
        },
        yaxis: { automargin: true, gridcolor: "#F5F5F4" },
      }),
      PLOTLY_CONFIG
    );
  } else {
    purgeChart("chart-missing", "ชุดข้อมูลที่กรองไม่มีค่าว่าง");
  }
}

/* ==================== VIEW 3: HISTORY ==================== */

async function loadHistory() {
  try {
    const data = await apiJson("/api/history");
    renderHistory(data);
    STATE.historyLoaded = true;
  } catch (err) {
    showToast(`โหลดประวัติไม่สำเร็จ: ${err.message}`, true);
  }
}

function renderHistory(data) {
  const k = data.kpis;
  document.getElementById("hkpi-total").textContent = k.total.toLocaleString("en-US");
  document.getElementById("hkpi-yes").textContent = `${k.yes_pct.toFixed(1)}%`;
  document.getElementById("hkpi-split").textContent = `Yes ${k.yes_count} / No ${k.no_count}`;
  document.getElementById("hkpi-income").textContent = fmtMoney(k.avg_income);
  document.getElementById("history-count-label").textContent = `${k.total} รายการ`;

  // Donut
  if (k.total > 0) {
    Plotly.newPlot(
      "chart-history-donut",
      [
        {
          type: "pie",
          hole: 0.58,
          labels: ["ซื้อจักรยาน (Yes)", "ไม่ซื้อจักรยาน (No)"],
          values: [k.yes_count, k.no_count],
          marker: { colors: [COLOR_YES, "#D6D3D1"] },
          textinfo: "percent",
        },
      ],
      {
        paper_bgcolor: "rgba(0,0,0,0)",
        plot_bgcolor: "rgba(0,0,0,0)",
        font: PLOTLY_FONT,
        margin: { t: 10, b: 36, l: 10, r: 10 },
        legend: { orientation: "h", y: -0.1, x: 0.5, xanchor: "center" },
      },
      PLOTLY_CONFIG
    );
  } else {
    document.getElementById("chart-history-donut").innerHTML =
      `<div class="h-full flex items-center justify-center text-sm text-stone-400">ยังไม่มีประวัติการทำนาย</div>`;
  }

  // Timeline
  if (data.timeline.length > 0) {
    Plotly.newPlot(
      "chart-history-timeline",
      [
        {
          type: "bar",
          x: data.timeline.map((t) => t.date),
          y: data.timeline.map((t) => t.yes),
          name: "ซื้อ (Yes)",
          marker: { color: COLOR_YES },
        },
        {
          type: "bar",
          x: data.timeline.map((t) => t.date),
          y: data.timeline.map((t) => t.no),
          name: "ไม่ซื้อ (No)",
          marker: { color: "#A8A29E" },
        },
      ],
      baseLayout({
        barmode: "stack",
        margin: { t: 36, b: 40, l: 42, r: 14 },
        legend: { orientation: "h", y: 1.15, x: 0, font: { size: 11 } },
      }),
      PLOTLY_CONFIG
    );
  } else {
    document.getElementById("chart-history-timeline").innerHTML =
      `<div class="h-full flex items-center justify-center text-sm text-stone-400">ยังไม่มีข้อมูลไทม์ไลน์</div>`;
  }

  // Table
  const tbody = document.getElementById("history-tbody");
  if (!data.records.length) {
    tbody.innerHTML = `<tr><td colspan="9" class="text-center text-stone-400 py-8">ยังไม่มีรายการทำนาย</td></tr>`;
    return;
  }
  tbody.innerHTML = data.records
    .map(
      (r) => `
      <tr>
        <td class="font-mono-num text-xs text-stone-500">${escHtml(r.Timestamp ?? "–")}</td>
        <td>${r.Predicted_Result === "Yes" ? '<span class="badge-yes">Yes</span>' : '<span class="badge-no">No</span>'}</td>
        <td>${escHtml(r.Gender ?? "–")}</td>
        <td class="font-mono-num">${escHtml(r.Age ?? "–")}</td>
        <td class="font-mono-num">${fmtMoney(r.Income)}</td>
        <td>${escHtml(r.Occupation ?? "–")}</td>
        <td>${escHtml(r["Commute Distance"] ?? "–")}</td>
        <td class="font-mono-num">${escHtml(r.Cars ?? "–")}</td>
        <td>${escHtml(r.Region ?? "–")}</td>
      </tr>
    `
    )
    .join("");
}

/* ==================== VIEW 4: ADMIN ==================== */

async function handleAdminAdd(e) {
  e.preventDefault();
  const payload = {
    id: Number(document.getElementById("a-id").value),
    purchased_bike: document.getElementById("a-purchased").value,
    marital_status: document.getElementById("a-marital").value,
    gender: document.getElementById("a-gender").value,
    income: Number(document.getElementById("a-income").value),
    children: Number(document.getElementById("a-children").value),
    education: document.getElementById("a-education").value,
    occupation: document.getElementById("a-occupation").value,
    home_owner: document.getElementById("a-home").value,
    cars: Number(document.getElementById("a-cars").value),
    commute_distance: document.getElementById("a-commute").value,
    region: document.getElementById("a-region").value,
    age: Number(document.getElementById("a-age").value),
  };

  try {
    const res = await apiJson("/api/admin/customers", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    showToast(`เพิ่มลูกค้า ID ${res.id} และเทรนโมเดลใหม่แล้ว (รวม ${res.total_rows} รายการ)`);
    await loadMeta();
    STATE.dashboardLoaded = false;
  } catch (err) {
    showToast(err.message, true);
  }
}

async function loadAdminCustomers() {
  const { q, offset, limit } = STATE.adminPage;
  try {
    const data = await apiJson(`/api/admin/customers?q=${encodeURIComponent(q)}&offset=${offset}&limit=${limit}`);
    STATE.adminPage.total = data.total;
    const start = data.total === 0 ? 0 : offset + 1;
    const end = Math.min(offset + limit, data.total);
    document.getElementById("admin-page-info").textContent = `${start}–${end} จาก ${data.total.toLocaleString()} รายการ`;
    document.getElementById("admin-prev").disabled = offset <= 0;
    document.getElementById("admin-next").disabled = offset + limit >= data.total;

    const tbody = document.getElementById("admin-customers-tbody");
    if (!data.items.length) {
      tbody.innerHTML = `<tr><td colspan="9" class="text-center text-stone-400 py-8">ไม่พบข้อมูลที่ตรงกับคำค้นหา</td></tr>`;
      return;
    }
    tbody.innerHTML = data.items
      .map(
        (c) => `
        <tr>
          <td class="font-mono-num font-medium">${escHtml(c.ID)}</td>
          <td>${c["Purchased Bike"] === "Yes" ? '<span class="badge-yes">Yes</span>' : '<span class="badge-no">No</span>'}</td>
          <td>${escHtml(c.Gender ?? "–")}</td>
          <td class="font-mono-num">${escHtml(c.Age ?? "–")}</td>
          <td class="font-mono-num">${fmtMoney(c.Income)}</td>
          <td>${escHtml(c.Occupation ?? "–")}</td>
          <td>${escHtml(c["Commute Distance"] ?? "–")}</td>
          <td>${escHtml(c.Region ?? "–")}</td>
          <td class="text-right">
            <button type="button" class="btn-danger-ghost !h-7 !px-2.5 text-xs" data-delete-id="${escHtml(c.ID)}">ลบ</button>
          </td>
        </tr>
      `
      )
      .join("");

    tbody.querySelectorAll("[data-delete-id]").forEach((btn) => {
      btn.onclick = () => {
        const cid = btn.dataset.deleteId;
        showConfirm("ลบข้อมูลลูกค้า", `ต้องการลบรหัสลูกค้า ID ${cid} ออกจากชุดข้อมูลและเทรนโมเดลใหม่หรือไม่?`, async () => {
          try {
            await apiJson(`/api/admin/customers/${encodeURIComponent(cid)}`, { method: "DELETE" });
            showToast(`ลบ ID ${cid} เรียบร้อยแล้ว`);
            await loadMeta();
            await loadAdminCustomers();
            STATE.dashboardLoaded = false;
          } catch (err) {
            showToast(err.message, true);
          }
        });
      };
    });
  } catch (err) {
    showToast(err.message, true);
  }
}

async function handleUploadSubmit(e) {
  e.preventDefault();
  const fileInput = document.getElementById("upload-file");
  if (!fileInput.files.length) return;
  const fd = new FormData();
  fd.append("file", fileInput.files[0]);

  try {
    const res = await apiJson("/api/admin/upload", { method: "POST", body: fd });
    showToast(`อัปโหลดสำเร็จ (${res.total_rows.toLocaleString()} รายการ) และเทรนโมเดลใหม่แล้ว`);
    fileInput.value = "";
    document.getElementById("upload-filename").textContent = "คลิกเพื่อเลือกไฟล์ .csv";
    await loadMeta();
    STATE.dashboardLoaded = false;
  } catch (err) {
    showToast(err.message, true);
  }
}

async function runCV() {
  const btn = document.getElementById("btn-run-cv");
  btn.disabled = true;
  btn.innerHTML = `<i data-lucide="loader-2" class="w-3.5 h-3.5 spin"></i><span>กำลังคำนวณ...</span>`;
  lucide.createIcons();

  try {
    const res = await apiJson("/api/admin/cv", { method: "POST" });
    document.getElementById("cv-metrics").classList.remove("hidden");
    document.getElementById("cv-mean").textContent = `${res.mean_accuracy_pct.toFixed(2)}%`;
    document.getElementById("cv-std").textContent = `±${res.std_accuracy_pct.toFixed(2)}%`;
    document.getElementById("cv-range").textContent = `${res.min_accuracy_pct.toFixed(1)}% – ${res.max_accuracy_pct.toFixed(1)}%`;

    Plotly.newPlot(
      "chart-cv",
      [
        {
          type: "bar",
          x: res.fold_scores.map((f) => f.fold),
          y: res.fold_scores.map((f) => f.accuracy_pct),
          text: res.fold_scores.map((f) => `${f.accuracy_pct.toFixed(1)}%`),
          textposition: "outside",
          cliponaxis: false,
          marker: { color: COLOR_YES, opacity: 0.85 },
        },
      ],
      baseLayout({
        yaxis: { range: [0, 108], ticksuffix: "%", gridcolor: "#F5F5F4" },
        margin: { t: 34, b: 42, l: 44, r: 12 },
        shapes: [
          {
            type: "line",
            x0: -0.5,
            x1: res.fold_scores.length - 0.5,
            y0: res.mean_accuracy_pct,
            y1: res.mean_accuracy_pct,
            layer: "below",
            line: { color: COLOR_INK, width: 1.5, dash: "dash" },
          },
        ],
        annotations: [
          {
            x: 1,
            xref: "paper",
            y: 1.06,
            yref: "paper",
            text: `— เส้นประ: ค่าเฉลี่ย ${res.mean_accuracy_pct.toFixed(1)}%`,
            showarrow: false,
            xanchor: "right",
            yanchor: "bottom",
            font: { size: 11, color: COLOR_INK },
          },
        ],
      }),
      PLOTLY_CONFIG
    );
    resizeVisibleCharts("view-admin");
  } catch (err) {
    showToast(err.message, true);
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<i data-lucide="play" class="w-3.5 h-3.5"></i><span>รัน 10-Fold CV</span>`;
    lucide.createIcons();
  }
}

async function runGridSearch() {
  const btn = document.getElementById("btn-run-gs");
  btn.disabled = true;
  btn.innerHTML = `<i data-lucide="loader-2" class="w-3.5 h-3.5 spin"></i><span>กำลังค้นหา K...</span>`;
  lucide.createIcons();

  try {
    const res = await apiJson("/api/admin/grid-search", { method: "POST" });
    document.getElementById("gs-metrics").classList.remove("hidden");
    document.getElementById("gs-best-k").textContent = `K = ${res.best_k}`;
    document.getElementById("gs-best-w").textContent = res.best_weights;
    document.getElementById("gs-best-score").textContent = `${res.best_score_pct.toFixed(2)}%`;

    Plotly.newPlot(
      "chart-gs",
      [
        {
          type: "scatter",
          mode: "lines+markers",
          x: res.curve.map((c) => c.k),
          y: res.curve.map((c) => c.distance_pct),
          name: "distance (1/d)",
          line: { color: COLOR_YES, width: 2.2 },
          marker: { size: 5 },
        },
        {
          type: "scatter",
          mode: "lines+markers",
          x: res.curve.map((c) => c.k),
          y: res.curve.map((c) => c.uniform_pct),
          name: "uniform",
          line: { color: "#A8A29E", width: 1.8, dash: "dot" },
          marker: { size: 4 },
        },
      ],
      baseLayout({
        margin: { t: 36, b: 42, l: 46, r: 14 },
        xaxis: { title: "จำนวนเพื่อนบ้าน (K)", dtick: 5, gridcolor: "#F5F5F4" },
        yaxis: { ticksuffix: "%", gridcolor: "#F5F5F4" },
        legend: { orientation: "h", y: 1.15, x: 0, font: { size: 11 } },
        shapes: [
          {
            type: "line",
            x0: res.current_k,
            x1: res.current_k,
            y0: 0,
            y1: 1,
            yref: "paper",
            line: { color: COLOR_INK, width: 1.3, dash: "dash" },
          },
        ],
        annotations: [
          {
            x: res.current_k,
            y: 1,
            yref: "paper",
            text: `K=${res.current_k}`,
            showarrow: false,
            yanchor: "bottom",
            font: { size: 10, color: COLOR_INK },
          },
        ],
      }),
      PLOTLY_CONFIG
    );
    resizeVisibleCharts("view-admin");
  } catch (err) {
    showToast(err.message, true);
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<i data-lucide="sparkles" class="w-3.5 h-3.5"></i><span>รัน GridSearch</span>`;
    lucide.createIcons();
  }
}

/* ==================== BOOTSTRAP ==================== */

document.addEventListener("DOMContentLoaded", async () => {
  lucide.createIcons();

  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });
  document.querySelectorAll(".sub-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchAdminTab(btn.dataset.adminTab));
  });

  document.getElementById("preset-yes").addEventListener("click", () => applyPreset("likely_yes"));
  document.getElementById("preset-no").addEventListener("click", () => applyPreset("likely_no"));
  document.getElementById("preset-reset").addEventListener("click", resetPredictForm);
  document.getElementById("predict-form").addEventListener("submit", handlePredictSubmit);

  // v3.1: K=18 visual tabs & Demographics switcher
  document.querySelectorAll("[data-knn-tab]").forEach((btn) => {
    btn.addEventListener("click", () => switchKnnTab(btn.dataset.knnTab));
  });
  document.querySelectorAll("[data-demo-dim]").forEach((btn) => {
    btn.addEventListener("click", () => {
      STATE.activeDemoDim = btn.dataset.demoDim;
      document.querySelectorAll("[data-demo-dim]").forEach((b) => {
        b.classList.toggle("active", b.dataset.demoDim === STATE.activeDemoDim);
      });
      if (STATE.lastDashboardData) {
        renderDemoSwitchChart(STATE.lastDashboardData);
      }
    });
  });

  // v3.1: What-If Simulator toggle & live synced sliders
  const whatIfToggle = document.getElementById("whatif-toggle");
  const whatIfSliders = document.getElementById("whatif-sliders");
  if (whatIfToggle) {
    whatIfToggle.addEventListener("change", () => {
      STATE.whatIf = whatIfToggle.checked;
      if (whatIfSliders) {
        whatIfSliders.classList.toggle("hidden", !STATE.whatIf);
      }
      if (STATE.whatIf) {
        syncSlidersFromForm();
        scheduleWhatIfPredict();
      }
    });
  }
  const bindSlider = (sliderId, inputId, labelId, fmt) => {
    const s = document.getElementById(sliderId);
    const inp = document.getElementById(inputId);
    const lbl = document.getElementById(labelId);
    if (!s || !inp || !lbl) return;
    s.addEventListener("input", () => {
      inp.value = s.value;
      lbl.textContent = fmt(Number(s.value));
      scheduleWhatIfPredict();
    });
  };
  bindSlider("slider-income", "f-income", "slider-income-val", (v) => fmtMoney(v));
  bindSlider("slider-age", "f-age", "slider-age-val", (v) => `${v} ปี`);
  bindSlider("slider-cars", "f-cars", "slider-cars-val", (v) => `${v} คัน`);

  document.getElementById("predict-form").addEventListener("change", () => {
    syncSlidersFromForm();
    scheduleWhatIfPredict();
  });

  document.getElementById("filter-age-min").addEventListener("change", loadDashboard);
  document.getElementById("filter-age-max").addEventListener("change", loadDashboard);
  document.getElementById("btn-filter-reset").addEventListener("click", () => {
    const opts = STATE.meta?.options || {};
    const bounds = STATE.meta?.age_bounds || { min: 18, max: 90 };
    STATE.filters.regions = new Set(opts["Region"] || []);
    STATE.filters.genders = new Set(opts["Gender"] || []);
    STATE.filters.commutes.clear();
    STATE.filters.occupations.clear();
    STATE.filters.cars.clear();
    document.getElementById("filter-age-min").value = bounds.min;
    document.getElementById("filter-age-max").value = bounds.max;
    renderFilterPills();
    renderCrossFilterChips();
    loadDashboard();
  });

  document.getElementById("btn-clear-history").addEventListener("click", () => {
    showConfirm("ล้างประวัติการทำนาย", "ต้องการลบประวัติการทำนายทั้งหมดออกจากระบบหรือไม่?", async () => {
      try {
        await apiJson("/api/history", { method: "DELETE" });
        showToast("ล้างประวัติการทำนายเรียบร้อยแล้ว");
        await loadHistory();
      } catch (err) {
        showToast(err.message, true);
      }
    });
  });

  document.getElementById("admin-add-form").addEventListener("submit", handleAdminAdd);
  document.getElementById("admin-upload-form").addEventListener("submit", handleUploadSubmit);
  document.getElementById("upload-file").addEventListener("change", (e) => {
    const f = e.target.files?.[0];
    document.getElementById("upload-filename").textContent = f ? f.name : "คลิกเพื่อเลือกไฟล์ .csv";
  });

  let searchTimer = null;
  document.getElementById("admin-search").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      STATE.adminPage.q = e.target.value;
      STATE.adminPage.offset = 0;
      loadAdminCustomers();
    }, 220);
  });
  document.getElementById("admin-prev").addEventListener("click", () => {
    STATE.adminPage.offset = Math.max(0, STATE.adminPage.offset - STATE.adminPage.limit);
    loadAdminCustomers();
  });
  document.getElementById("admin-next").addEventListener("click", () => {
    if (STATE.adminPage.offset + STATE.adminPage.limit < STATE.adminPage.total) {
      STATE.adminPage.offset += STATE.adminPage.limit;
      loadAdminCustomers();
    }
  });

  document.getElementById("btn-run-cv").addEventListener("click", runCV);
  document.getElementById("btn-run-gs").addEventListener("click", runGridSearch);

  try {
    await loadMeta();
  } catch (err) {
    showToast(`ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์: ${err.message}`, true);
  }
});
