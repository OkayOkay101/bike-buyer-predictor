/* Bike Buyer Predictor — View 1: Prediction, What-If & K-NN Visuals */
import {
  COLOR_INK,
  COLOR_NEUTRAL,
  COLOR_NO,
  COLOR_YES,
  PLOTLY_CONFIG,
  PLOTLY_FONT,
  STATE,
  apiJson,
  baseLayout,
  escHtml,
  fmtMoney,
  purgeChart,
  resizeVisibleCharts,
  showToast,
} from "./core.js";

let _predictAbortController = null;
let _whatIfTimer = null;

export function syncSlidersFromForm() {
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

export function applyPreset(presetKey, silent = false) {
  const p = (STATE.meta?.presets || {})[presetKey];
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

export function resetPredictForm() {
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

export function scheduleWhatIfPredict() {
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

export async function handlePredictSubmit(e) {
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

export function switchKnnTab(tabName) {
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
  const rev = neighbors.toReversed();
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
      xaxis: { title: { text: "น้ำหนักโหวต (1/d)", standoff: 8 }, range: [0, maxW * 1.22], gridcolor: "#F5F5F4" },
      yaxis: { automargin: true, tickfont: { size: 10 } },
    }),
    PLOTLY_CONFIG
  );
}

function _buildNeighborScatterTrace(points, name, color, label) {
  return {
    type: "scatter",
    mode: "markers",
    name,
    x: points.map((n) => n.x),
    y: points.map((n) => n.y),
    customdata: points.map((n) => [n.rank, n.id, Number(n.distance).toFixed(4), Number(n.weight).toFixed(3)]),
    marker: { color, size: 9, line: { color: "#FFFFFF", width: 1.2 } },
    hovertemplate: `<b>เพื่อนบ้าน #%{customdata[0]} (ID %{customdata[1]})</b><br>ผลจริง: ${label}<br>ระยะทางจริง (d): %{customdata[2]}<br>น้ำหนัก (1/d): %{customdata[3]}<extra></extra>`,
  };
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

  const lineX = [];
  const lineY = [];
  nmap.neighbors.forEach((n) => {
    lineX.push(q.x, n.x, null);
    lineY.push(q.y, n.y, null);
  });

  Plotly.react(
    "chart-neighbor-map",
    [
      { type: "scatter", mode: "markers", name: "ชุดข้อมูล: ซื้อ (Yes)", x: bgYes.map((p) => p.x), y: bgYes.map((p) => p.y), marker: { color: COLOR_YES, size: 5, opacity: 0.16 }, hoverinfo: "skip" },
      { type: "scatter", mode: "markers", name: "ชุดข้อมูล: ไม่ซื้อ (No)", x: bgNo.map((p) => p.x), y: bgNo.map((p) => p.y), marker: { color: "#A8A29E", size: 5, opacity: 0.18 }, hoverinfo: "skip" },
      { type: "scatter", mode: "lines", name: "เส้นเชื่อม K=18", x: lineX, y: lineY, line: { color: "#D6D3D1", width: 1 }, hoverinfo: "skip", showlegend: false },
      _buildNeighborScatterTrace(nYes, "เพื่อนบ้าน K=18 (Yes)", COLOR_YES, "Yes"),
      _buildNeighborScatterTrace(nNo, "เพื่อนบ้าน K=18 (No)", COLOR_NO, "No"),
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

function renderPredictionVerdict(res) {
  const isYes = res.prediction === "Yes";
  document.getElementById("verdict-card").style.borderLeftColor = isYes ? COLOR_YES : COLOR_NO;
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
}

function renderPredictionRadar(radar) {
  const axes = [...radar.axes, radar.axes[0]];
  const closeArr = (arr) => [...arr, arr[0]];
  const radarHover = "<b>%{theta}</b><br>คะแนนสเกล: %{r:.1f}/100<extra>%{fullData.name}</extra>";
  Plotly.react(
    "chart-radar",
    [
      { type: "scatterpolar", r: closeArr(radar.customer), theta: axes, fill: "toself", fillcolor: "rgba(4, 120, 87, 0.16)", line: { color: COLOR_YES, width: 2.2 }, marker: { size: 5, color: COLOR_YES }, hovertemplate: radarHover, name: "ลูกค้าที่กรอก" },
      { type: "scatterpolar", r: closeArr(radar.buyer_avg), theta: axes, line: { color: COLOR_INK, width: 1.5, dash: "dash" }, marker: { size: 4, color: COLOR_INK }, hovertemplate: radarHover, name: "ค่าเฉลี่ยกลุ่มซื้อ" },
      { type: "scatterpolar", r: closeArr(radar.non_buyer_avg), theta: axes, line: { color: COLOR_NEUTRAL, width: 1.5, dash: "dot" }, marker: { size: 4, color: COLOR_NEUTRAL }, hovertemplate: radarHover, name: "ค่าเฉลี่ยกลุ่มไม่ซื้อ" },
    ],
    {
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: PLOTLY_FONT,
      margin: { t: 36, b: 64, l: 56, r: 56 },
      polar: {
        bgcolor: "rgba(0,0,0,0)",
        radialaxis: { visible: true, range: [0, 100], angle: 45, tickangle: 0, showline: false, ticks: "", tickvals: [25, 50, 75, 100], tickfont: { size: 10, color: "#6B655F" }, gridcolor: "#E7E5E4" },
        angularaxis: { rotation: 90, direction: "clockwise", tickfont: { size: 12, color: "#0C0A09" }, gridcolor: "#E7E5E4", linecolor: "#D6D3D1" },
      },
      legend: { orientation: "h", y: -0.22, x: 0.5, xanchor: "center", font: { size: 11 } },
    },
    PLOTLY_CONFIG
  );

  document.getElementById("radar-raw-list").innerHTML = radar.raw_table
    .map((row) => {
      const isIncome = row.Metric === "รายได้";
      const fmt = (v) => (isIncome ? fmtMoney(v) : Number(v).toLocaleString("en-US"));
      return `
        <div class="p-2.5 rounded-lg bg-stone-50 border border-stone-200/80">
          <div class="flex items-center justify-between text-xs">
            <span class="font-medium text-stone-600">${escHtml(row.Metric)}</span>
            <span class="font-mono-num font-bold text-stone-950">${fmt(row.Customer)}</span>
          </div>
          <div class="flex items-center justify-between text-[11px] text-stone-500 mt-1 font-mono-num">
            <span>กลุ่มซื้อ: ${fmt(row["Buyer Avg"])}</span>
            <span>ไม่ซื้อ: ${fmt(row["Non-Buyer Avg"])}</span>
          </div>
        </div>
      `;
    })
    .join("");
}

function renderNeighborsTable(neighbors) {
  document.getElementById("neighbors-tbody").innerHTML = neighbors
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

function renderPredictionResult(res) {
  document.getElementById("predict-empty").classList.add("hidden");
  document.getElementById("predict-result").classList.remove("hidden");
  renderPredictionVerdict(res);
  renderPredictionRadar(res.radar);

  const noteEl = document.getElementById("predict-history-note");
  if (noteEl) {
    noteEl.textContent = res.saved_to_history === false
      ? "โหมดทดลอง What-If: ไม่ได้บันทึกลง prediction_history.csv"
      : "บันทึกผลลง prediction_history.csv อัตโนมัติแล้ว";
  }

  if (STATE.activeKnnTab === "map") {
    renderNeighborMap(res);
  } else {
    renderNeighborWeights(res);
  }
  renderNeighborsTable(res.neighbors);
}
