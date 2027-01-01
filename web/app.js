/* Bike Buyer Predictor — Navigation & Bootstrap */
import {
  STATE,
  apiJson,
  fmtMoney,
  loadMeta,
  renderFilterPills,
  resizeVisibleCharts,
  setFilterChangeHandler,
  showConfirm,
  showToast,
} from "./js/core.js";
import { loadDashboard, renderCrossFilterChips, renderDemoSwitchChart } from "./js/dashboard.js";
import {
  handleAdminAdd,
  handleUploadSubmit,
  loadAdminCustomers,
  loadHistory,
  runCV,
  runGridSearch,
} from "./js/history_admin.js";
import {
  applyPreset,
  handlePredictSubmit,
  resetPredictForm,
  scheduleWhatIfPredict,
  switchKnnTab,
  syncSlidersFromForm,
} from "./js/predict.js";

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
    if (!STATE.dashboardLoaded) loadDashboard();
    else resizeVisibleCharts("view-dashboard");
  } else if (viewName === "history") {
    if (!STATE.historyLoaded) loadHistory();
    else resizeVisibleCharts("view-history");
  } else if (viewName === "admin") {
    if (STATE.activeAdminTab === "manage") loadAdminCustomers();
    else if (STATE.activeAdminTab === "eval") resizeVisibleCharts("view-admin");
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

function _bindWhatIfControls() {
  const whatIfToggle = document.getElementById("whatif-toggle");
  const whatIfSliders = document.getElementById("whatif-sliders");
  if (whatIfToggle) {
    whatIfToggle.addEventListener("change", () => {
      STATE.whatIf = whatIfToggle.checked;
      if (whatIfSliders) whatIfSliders.classList.toggle("hidden", !STATE.whatIf);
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
}

function _bindDashboardAndHistoryControls() {
  setFilterChangeHandler(loadDashboard);
  document.querySelectorAll("[data-demo-dim]").forEach((btn) => {
    btn.addEventListener("click", () => {
      STATE.activeDemoDim = btn.dataset.demoDim;
      document.querySelectorAll("[data-demo-dim]").forEach((b) => {
        b.classList.toggle("active", b.dataset.demoDim === STATE.activeDemoDim);
      });
      if (STATE.lastDashboardData) renderDemoSwitchChart(STATE.lastDashboardData);
    });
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
}

function _bindAdminControls() {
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
}

document.addEventListener("DOMContentLoaded", async () => {
  lucide.createIcons();

  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });
  document.querySelectorAll(".sub-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchAdminTab(btn.dataset.adminTab));
  });
  document.querySelectorAll("[data-knn-tab]").forEach((btn) => {
    btn.addEventListener("click", () => switchKnnTab(btn.dataset.knnTab));
  });

  document.getElementById("preset-yes").addEventListener("click", () => applyPreset("likely_yes"));
  document.getElementById("preset-no").addEventListener("click", () => applyPreset("likely_no"));
  document.getElementById("preset-reset").addEventListener("click", resetPredictForm);
  document.getElementById("predict-form").addEventListener("submit", handlePredictSubmit);
  document.getElementById("predict-form").addEventListener("change", () => {
    syncSlidersFromForm();
    scheduleWhatIfPredict();
  });

  _bindWhatIfControls();
  _bindDashboardAndHistoryControls();
  _bindAdminControls();

  try {
    await loadMeta();
  } catch (err) {
    showToast(`ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์: ${err.message}`, true);
  }
});
