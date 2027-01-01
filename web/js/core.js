/* Bike Buyer Predictor — Shared State, API & UI Helpers */

export const STATE = {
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

export const PLOTLY_CONFIG = { responsive: true, displayModeBar: false };
export const PLOTLY_FONT = { family: "IBM Plex Sans Thai, sans-serif", color: "#57534E", size: 12 };
export const COLOR_YES = "#047857";
export const COLOR_NO = "#DC2626";
export const COLOR_NEUTRAL = "#A8A29E";
export const COLOR_INK = "#0C0A09";

export function escHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function fmtMoney(n) {
  if (n == null || Number.isNaN(Number(n))) return "–";
  return "$" + Math.round(Number(n)).toLocaleString("en-US");
}

export function showToast(message, isError = false) {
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

export function showConfirm(title, body, onConfirm) {
  if (_activeModalCleanup) _activeModalCleanup();
  const modal = document.getElementById("confirm-modal");
  const confirmBtn = document.getElementById("modal-confirm");
  const cancelBtn = document.getElementById("modal-cancel");
  const prevFocused = document.activeElement;
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").textContent = body;
  modal.classList.remove("hidden");
  cancelBtn.focus();

  const ac = new AbortController();
  const cleanup = () => {
    modal.classList.add("hidden");
    ac.abort();
    _activeModalCleanup = null;
    if (prevFocused && typeof prevFocused.focus === "function") {
      prevFocused.focus();
    }
  };

  _activeModalCleanup = cleanup;
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") cleanup();
  }, { signal: ac.signal });
  modal.addEventListener("click", (e) => {
    if (e.target === modal) cleanup();
  }, { signal: ac.signal });
  cancelBtn.addEventListener("click", cleanup, { signal: ac.signal });
  confirmBtn.addEventListener("click", async () => {
    cleanup();
    try {
      await onConfirm();
    } catch (err) {
      showToast(err?.message || "ดำเนินการไม่สำเร็จ", true);
    }
  }, { signal: ac.signal });
}

export function resizeVisibleCharts(sectionId) {
  const sec = document.getElementById(sectionId);
  if (!sec || sec.classList.contains("hidden") || typeof Plotly === "undefined") return;
  requestAnimationFrame(() => {
    sec.querySelectorAll(".js-plotly-plot").forEach((el) => {
      if (el.offsetParent !== null && el._fullLayout) {
        Plotly.Plots.resize(el);
      }
    });
  });
}

export function purgeChart(id, emptyMessage = null) {
  const el = document.getElementById(id);
  if (!el) return;
  if (typeof Plotly !== "undefined" && el._fullLayout) {
    Plotly.purge(el);
  }
  if (emptyMessage !== null) {
    el.innerHTML = `<div class="h-full flex items-center justify-center text-sm text-stone-500">${escHtml(emptyMessage)}</div>`;
  }
}

export function bindPlotlyClick(id, handler) {
  const el = document.getElementById(id);
  if (!el || typeof el.on !== "function") return;
  if (typeof el.removeAllListeners === "function") {
    el.removeAllListeners("plotly_click");
  }
  el.on("plotly_click", handler);
}

export async function apiJson(url, options = {}) {
  const resp = await fetch(url, options);
  const rawText = await resp.text();
  let data = {};
  if (rawText) {
    try {
      data = JSON.parse(rawText);
    } catch (err) {
      if (resp.ok) {
        throw new Error(`Invalid JSON response: ${err.message}`, { cause: err });
      }
    }
  }
  if (!resp.ok) {
    throw new Error(data.detail || `HTTP ${resp.status}`);
  }
  return data;
}

export function fillSelect(id, values, defaultVal = null) {
  const el = document.getElementById(id);
  if (!el) return;
  el.innerHTML = values.map((v) => `<option value="${escHtml(v)}">${escHtml(v)}</option>`).join("");
  if (defaultVal && values.includes(defaultVal)) {
    el.value = defaultVal;
  }
}

export function baseLayout(extra = {}) {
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

export function pctHeadroom(values, floor = 75) {
  const mx = Math.max(...values, 0);
  return Math.min(115, Math.max(floor, Math.ceil(mx * 1.18)));
}

let _onFilterChange = () => {};

export function setFilterChangeHandler(fn) {
  _onFilterChange = fn;
}

function _renderPillGroup(boxId, items, attrName, stateSet) {
  const box = document.getElementById(boxId);
  if (!box) return;
  const dataProp = attrName === "data-filter-region" ? "filterRegion" : "filterGender";
  if (box.children.length !== items.length) {
    box.innerHTML = items
      .map((val) => `<button type="button" class="filter-pill" ${attrName}="${escHtml(val)}" aria-pressed="true">${escHtml(val)}</button>`)
      .join("");
    box.querySelectorAll(`[${attrName}]`).forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = btn.dataset[dataProp];
        if (stateSet.has(val) && stateSet.size > 1) {
          stateSet.delete(val);
        } else {
          stateSet.add(val);
        }
        renderFilterPills();
        _onFilterChange();
      });
    });
  }
  box.querySelectorAll(`[${attrName}]`).forEach((btn) => {
    const active = stateSet.has(btn.dataset[dataProp]);
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", String(active));
  });
}

export function renderFilterPills() {
  const opts = STATE.meta?.options || {};
  _renderPillGroup("filter-regions", opts["Region"] || [], "data-filter-region", STATE.filters.regions);
  _renderPillGroup("filter-genders", opts["Gender"] || [], "data-filter-gender", STATE.filters.genders);
}

export async function loadMeta() {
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

  STATE.filters.regions = new Set(opts["Region"] || []);
  STATE.filters.genders = new Set(opts["Gender"] || []);
  STATE.filters.ageMin = meta.age_bounds.min;
  STATE.filters.ageMax = meta.age_bounds.max;

  document.getElementById("filter-age-min").value = meta.age_bounds.min;
  document.getElementById("filter-age-max").value = meta.age_bounds.max;
  renderFilterPills();
}
