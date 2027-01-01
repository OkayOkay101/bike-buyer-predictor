import html
import streamlit as st

THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Prompt:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Prompt', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background-color: #F8FAFC;
    color: #0F172A;
}

/* Maximize usable width at 1280x800 without horizontal clipping */
.block-container {
    padding-top: 1.15rem !important;
    padding-bottom: 2.2rem !important;
    padding-left: 1.5rem !important;
    padding-right: 1.5rem !important;
    max-width: 100% !important;
}

.stDeployButton, [data-testid="stToolbar"] > div:first-child {
    visibility: hidden;
}

/* Compact Sidebar */
[data-testid="stSidebar"] {
    background-color: #FFFFFF;
    border-right: 1px solid #E2E8F0;
    min-width: 255px !important;
    max-width: 270px !important;
}

.brand-box {
    background: linear-gradient(135deg, #1E40AF 0%, #2563EB 60%, #10B981 100%);
    color: #FFFFFF;
    padding: 0.9rem 1rem;
    border-radius: 14px;
    margin-bottom: 0.85rem;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.16);
}
.brand-box h3 {
    margin: 0;
    font-size: 1.02rem;
    font-weight: 700;
    color: #FFFFFF !important;
}
.brand-box p {
    margin: 0.2rem 0 0 0;
    font-size: 0.76rem;
    opacity: 0.92;
}

.status-card {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 0.75rem 0.85rem;
    margin-top: 0.6rem;
    font-size: 0.80rem;
    color: #334155;
}
.status-row {
    display: flex;
    justify-content: space-between;
    padding: 0.18rem 0;
}
.status-val {
    font-weight: 600;
    color: #0F172A;
}

/* Hero Banner */
.hero-header {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-left: 5px solid #2563EB;
    border-radius: 14px;
    padding: 0.9rem 1.25rem;
    margin-bottom: 0.85rem;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
}
.hero-header h1 {
    margin: 0;
    font-size: 1.42rem;
    font-weight: 700;
    color: #0F172A;
    line-height: 1.25;
}
.hero-header p {
    margin: 0.25rem 0 0 0;
    font-size: 0.88rem;
    color: #475569;
}

/* KPI Cards — uniform height & non-wrapping numeric values */
.kpi-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
    padding: 0.85rem 1rem;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
    min-height: 98px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}
.kpi-label {
    font-size: 0.78rem;
    color: #64748B;
    font-weight: 500;
    line-height: 1.25;
}
.kpi-value {
    font-size: 1.32rem;
    font-weight: 700;
    color: #0F172A;
    line-height: 1.25;
    white-space: nowrap;
}
.kpi-sub {
    font-size: 0.74rem;
    color: #475569;
    line-height: 1.25;
}

/* Section & Chart Titles */
.section-label {
    font-size: 0.92rem;
    font-weight: 600;
    color: #1E3A8A;
    margin-bottom: 0.4rem;
    white-space: nowrap;
}
.chart-title {
    font-size: 0.94rem;
    font-weight: 600;
    color: #0F172A;
    margin-bottom: 0.15rem;
    line-height: 1.3;
}

/* Primary Buttons in Ocean Blue */
div.stButton > button[kind="primary"],
div.stFormSubmitButton > button[kind="primary"] {
    background-color: #2563EB !important;
    border-color: #2563EB !important;
    color: #FFFFFF !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    white-space: nowrap !important;
}
div.stButton > button[kind="primary"]:hover,
div.stFormSubmitButton > button[kind="primary"]:hover {
    background-color: #1D4ED8 !important;
    border-color: #1D4ED8 !important;
}

div.stButton > button,
div.stDownloadButton > button,
div.stFormSubmitButton > button {
    border-radius: 10px !important;
    font-size: 0.88rem !important;
}

button[data-baseweb="tab"] {
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    padding-left: 0.75rem !important;
    padding-right: 0.75rem !important;
}

.result-yes {
    background: #ECFDF5;
    border: 1px solid #A7F3D0;
    border-left: 5px solid #10B981;
    border-radius: 14px;
    padding: 0.9rem 1.15rem;
    color: #065F46;
}
.result-no {
    background: #FEF2F2;
    border: 1px solid #FECACA;
    border-left: 5px solid #EF4444;
    border-radius: 14px;
    padding: 0.9rem 1.15rem;
    color: #991B1B;
}
</style>
"""


def inject_theme_css() -> None:
    st.markdown(THEME_CSS, unsafe_allow_html=True)


def render_hero(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="hero-header">
            <h1>{html.escape(title)}</h1>
            <p>{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_chart_title(title: str) -> None:
    st.markdown(f'<div class="chart-title">{html.escape(title)}</div>', unsafe_allow_html=True)


def render_kpi_card(label: str, value: str, sub: str = "", accent: str = "#2563EB") -> None:
    safe_accent = html.escape(accent)
    st.markdown(
        f"""
        <div class="kpi-card" style="border-top: 3px solid {safe_accent};">
            <div class="kpi-label">{html.escape(label)}</div>
            <div class="kpi-value">{html.escape(value)}</div>
            <div class="kpi-sub">{html.escape(sub)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_brand(total_rows: int, buy_rate_pct: float, k_val: int = 18) -> None:
    st.sidebar.markdown(
        """
        <div class="brand-box">
            <h3>🚴‍♂️ Bike Buyer Predictor</h3>
            <p>K-NN Analytics & Prediction Suite</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        f"""
        <div class="status-card">
            <div style="font-weight:600;margin-bottom:0.35rem;color:#0F172A;">📌 สถานะระบบปัจจุบัน</div>
            <div class="status-row"><span>ชุดข้อมูลฝึกสอน</span><span class="status-val">{total_rows:,} รายการ</span></div>
            <div class="status-row"><span>อัตราซื้อพื้นฐาน</span><span class="status-val">{buy_rate_pct:.1f}%</span></div>
            <div class="status-row"><span>โมเดล</span><span class="status-val">KNN (K={k_val}, distance)</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
