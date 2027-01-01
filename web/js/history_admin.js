/* Bike Buyer Predictor — Views 3 & 4: History & Admin */
import {
  COLOR_INK,
  COLOR_YES,
  PLOTLY_CONFIG,
  PLOTLY_FONT,
  STATE,
  apiJson,
  baseLayout,
  escHtml,
  fmtMoney,
  loadMeta,
  purgeChart,
  resizeVisibleCharts,
  showConfirm,
  showToast,
} from "./core.js";

export async function loadHistory() {
  try {
    const data = await apiJson("/api/history");
    renderHistory(data);
    STATE.historyLoaded = true;
  } catch (err) {
    showToast(`โหลดประวัติไม่สำเร็จ: ${err.message}`, true);
  }
}

function _renderHistoryCharts(k, timeline) {
  if (k.total > 0) {
    Plotly.react(
      "chart-history-donut",
      [{ type: "pie", hole: 0.58, labels: ["ซื้อจักรยาน (Yes)", "ไม่ซื้อจักรยาน (No)"], values: [k.yes_count, k.no_count], marker: { colors: [COLOR_YES, "#D6D3D1"] }, textinfo: "percent" }],
      { paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: PLOTLY_FONT, margin: { t: 10, b: 36, l: 10, r: 10 }, legend: { orientation: "h", y: -0.1, x: 0.5, xanchor: "center" } },
      PLOTLY_CONFIG
    );
  } else {
    purgeChart("chart-history-donut", "ยังไม่มีประวัติการทำนาย");
  }

  if (timeline.length > 0) {
    Plotly.react(
      "chart-history-timeline",
      [
        { type: "bar", x: timeline.map((t) => t.date), y: timeline.map((t) => t.yes), name: "ซื้อ (Yes)", marker: { color: COLOR_YES } },
        { type: "bar", x: timeline.map((t) => t.date), y: timeline.map((t) => t.no), name: "ไม่ซื้อ (No)", marker: { color: "#A8A29E" } },
      ],
      baseLayout({ barmode: "stack", margin: { t: 36, b: 40, l: 42, r: 14 }, legend: { orientation: "h", y: 1.15, x: 0, font: { size: 11 } } }),
      PLOTLY_CONFIG
    );
  } else {
    purgeChart("chart-history-timeline", "ยังไม่มีข้อมูลไทม์ไลน์");
  }
}

function renderHistory(data) {
  const k = data.kpis;
  document.getElementById("hkpi-total").textContent = k.total.toLocaleString("en-US");
  document.getElementById("hkpi-yes").textContent = `${k.yes_pct.toFixed(1)}%`;
  document.getElementById("hkpi-split").textContent = `Yes ${k.yes_count} / No ${k.no_count}`;
  document.getElementById("hkpi-income").textContent = fmtMoney(k.avg_income);
  document.getElementById("history-count-label").textContent = `${k.total} รายการ`;

  _renderHistoryCharts(k, data.timeline || []);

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

export async function handleAdminAdd(e) {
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

export async function loadAdminCustomers() {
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
      btn.addEventListener("click", () => {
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
      });
    });
  } catch (err) {
    showToast(err.message, true);
  }
}

export async function handleUploadSubmit(e) {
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

export async function runCV() {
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

    Plotly.react(
      "chart-cv",
      [{ type: "bar", x: res.fold_scores.map((f) => f.fold), y: res.fold_scores.map((f) => f.accuracy_pct), text: res.fold_scores.map((f) => `${f.accuracy_pct.toFixed(1)}%`), textposition: "outside", cliponaxis: false, marker: { color: COLOR_YES, opacity: 0.85 } }],
      baseLayout({
        yaxis: { range: [0, 108], ticksuffix: "%", gridcolor: "#F5F5F4" },
        margin: { t: 34, b: 42, l: 44, r: 12 },
        shapes: [{ type: "line", x0: -0.5, x1: res.fold_scores.length - 0.5, y0: res.mean_accuracy_pct, y1: res.mean_accuracy_pct, layer: "below", line: { color: COLOR_INK, width: 1.5, dash: "dash" } }],
        annotations: [{ x: 1, xref: "paper", y: 1.06, yref: "paper", text: `— เส้นประ: ค่าเฉลี่ย ${res.mean_accuracy_pct.toFixed(1)}%`, showarrow: false, xanchor: "right", yanchor: "bottom", font: { size: 11, color: COLOR_INK } }],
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

export async function runGridSearch() {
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

    Plotly.react(
      "chart-gs",
      [
        { type: "scatter", mode: "lines+markers", x: res.curve.map((c) => c.k), y: res.curve.map((c) => c.distance_pct), name: "distance (1/d)", line: { color: COLOR_YES, width: 2.2 }, marker: { size: 5 } },
        { type: "scatter", mode: "lines+markers", x: res.curve.map((c) => c.k), y: res.curve.map((c) => c.uniform_pct), name: "uniform", line: { color: "#A8A29E", width: 1.8, dash: "dot" }, marker: { size: 4 } },
      ],
      baseLayout({
        margin: { t: 36, b: 42, l: 46, r: 14 },
        xaxis: { title: "จำนวนเพื่อนบ้าน (K)", dtick: 5, gridcolor: "#F5F5F4" },
        yaxis: { ticksuffix: "%", gridcolor: "#F5F5F4" },
        legend: { orientation: "h", y: 1.15, x: 0, font: { size: 11 } },
        shapes: [{ type: "line", x0: res.current_k, x1: res.current_k, y0: 0, y1: 1, yref: "paper", line: { color: COLOR_INK, width: 1.3, dash: "dash" } }],
        annotations: [{ x: res.current_k, y: 1, yref: "paper", text: `K=${res.current_k}`, showarrow: false, yanchor: "bottom", font: { size: 10, color: COLOR_INK } }],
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
