import logging
import os
import time
import pandas as pd
import streamlit as st

from charts.plotly_charts import (
    PALETTE,
    make_buy_rate_bar,
    make_confidence_gauge,
    make_cv_folds_bar,
    make_grid_search_curve,
    make_history_timeline,
    make_income_distribution,
    make_missing_values_bar,
    make_radar_comparison,
    make_target_donut,
    make_vote_breakdown_bar,
)
from core.analytics import (
    compute_age_group_buy_rate,
    compute_buy_rate_by,
    compute_dataset_kpis,
    compute_history_kpis,
    compute_missing_summary,
    compute_radar_profile,
    filter_dataset,
)
from core.data_service import (
    COMMUTE_ORDER,
    DEMO_PRESETS,
    add_customer_row,
    append_history,
    clear_history,
    delete_customer_by_id,
    file_signature,
    load_dataset,
    load_history,
)
from core.model_service import (
    DEFAULT_K,
    build_and_fit_model,
    predict_with_explanation,
    run_grid_search,
    run_stratified_cv,
)
from ui.theme import inject_theme_css, render_chart_title, render_hero, render_kpi_card, render_sidebar_brand

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

st.set_page_config(
    page_title="Bike Buyer Predictor (K-NN)",
    page_icon="🚴‍♂️",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_theme_css()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FILE_PATH = os.environ.get("BIKE_DATA_PATH", os.path.join(BASE_DIR, "bike_buyers.csv"))
HISTORY_PATH = os.environ.get("BIKE_HISTORY_PATH", os.path.join(BASE_DIR, "prediction_history.csv"))

MODE_USER = "🚴‍♂️ โหมดผู้ใช้ (ทำนายผล)"
MODE_DASHBOARD = "📊 แดชบอร์ดอินโฟกราฟิก"
MODE_HISTORY = "📜 ประวัติการทำนาย"
MODE_ADMIN = "🔒 โหมดแอดมิน (จัดการข้อมูล)"


@st.cache_resource(show_spinner=False)
def get_cached_model_and_data(path: str, sig: tuple[int, int]):
    _ = sig
    df_loaded = load_dataset(path)
    fitted = build_and_fit_model(df_loaded)
    return fitted, df_loaded


if not os.path.exists(FILE_PATH):
    st.error(f"ไม่พบไฟล์ข้อมูล กรุณาตรวจสอบว่ามีไฟล์นี้อยู่หรือไม่:\n{FILE_PATH}")
    st.stop()

model, df = get_cached_model_and_data(FILE_PATH, file_signature(FILE_PATH))
global_kpis = compute_dataset_kpis(df)


def _unique_options(col: str, fallback: list[str]) -> list[str]:
    vals = [str(v) for v in df[col].dropna().unique().tolist()]
    return vals if vals else fallback


EDU_OPTS = _unique_options("Education", ["Bachelors", "High School"])
OCC_OPTS = _unique_options("Occupation", ["Professional", "Manual"])
COMMUTE_OPTS = [c for c in COMMUTE_ORDER if c in set(_unique_options("Commute Distance", COMMUTE_ORDER))] or _unique_options("Commute Distance", COMMUTE_ORDER)
REGION_OPTS = _unique_options("Region", ["Pacific", "Europe", "North America"])


def _init_form_defaults() -> None:
    defaults = {
        "inp_marital": "Single",
        "inp_gender": "Male",
        "inp_income": 50000,
        "inp_children": 0,
        "inp_education": EDU_OPTS[0],
        "inp_occupation": OCC_OPTS[0],
        "inp_home_owner": "Yes",
        "inp_cars": 1,
        "inp_commute": COMMUTE_OPTS[0],
        "inp_region": REGION_OPTS[0],
        "inp_age": 30,
        "last_result": None,
        "last_input": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _apply_preset(preset: dict) -> None:
    st.session_state["inp_marital"] = preset["Marital Status"]
    st.session_state["inp_gender"] = preset["Gender"]
    st.session_state["inp_income"] = int(preset["Income"])
    st.session_state["inp_children"] = int(preset["Children"])
    st.session_state["inp_education"] = preset["Education"] if preset["Education"] in EDU_OPTS else EDU_OPTS[0]
    st.session_state["inp_occupation"] = preset["Occupation"] if preset["Occupation"] in OCC_OPTS else OCC_OPTS[0]
    st.session_state["inp_home_owner"] = preset["Home Owner"]
    st.session_state["inp_cars"] = int(preset["Cars"])
    st.session_state["inp_commute"] = preset["Commute Distance"] if preset["Commute Distance"] in COMMUTE_OPTS else COMMUTE_OPTS[0]
    st.session_state["inp_region"] = preset["Region"] if preset["Region"] in REGION_OPTS else REGION_OPTS[0]
    st.session_state["inp_age"] = int(preset["Age"])


_init_form_defaults()

# ----------------------------------------
# Sidebar Navigation & System Status
# ----------------------------------------
render_sidebar_brand(global_kpis["total_rows"], global_kpis["buy_rate_pct"], DEFAULT_K)
st.sidebar.markdown("---")
mode = st.sidebar.radio(
    "เลือกโหมดการทำงาน:",
    [MODE_USER, MODE_DASHBOARD, MODE_HISTORY, MODE_ADMIN],
)


# ----------------------------------------
# 1. โหมดผู้ใช้ (ทำนายผล) — Default Landing
# ----------------------------------------
if mode == MODE_USER:
    render_hero(
        "ระบบทำนายพฤติกรรมการซื้อจักรยานด้วยโมเดล K-NN",
        "กรอกคุณลักษณะลูกค้า 11 รายการ หรือเลือกเคสตัวอย่างเพื่อทำนายแนวโน้มพร้อมกราฟอธิบายเหตุผลจากเพื่อนบ้านใกล้สุด (K=18)",
    )

    p1, p2, p3 = st.columns([1.15, 1.15, 0.7])
    with p1:
        if st.button("✨ ตัวอย่าง: ซื้อ (Yes)", use_container_width=True):
            _apply_preset(DEMO_PRESETS["likely_yes"])
            st.rerun()
    with p2:
        if st.button("🧪 ตัวอย่าง: ไม่ซื้อ (No)", use_container_width=True):
            _apply_preset(DEMO_PRESETS["likely_no"])
            st.rerun()
    with p3:
        if st.button("↺ รีเซ็ต", use_container_width=True):
            st.session_state["last_result"] = None
            st.session_state["last_input"] = None
            _apply_preset(
                {
                    "Marital Status": "Single",
                    "Gender": "Male",
                    "Income": 50000,
                    "Children": 0,
                    "Education": EDU_OPTS[0],
                    "Occupation": OCC_OPTS[0],
                    "Home Owner": "Yes",
                    "Cars": 1,
                    "Commute Distance": COMMUTE_OPTS[0],
                    "Region": REGION_OPTS[0],
                    "Age": 30,
                }
            )
            st.rerun()

    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown('<div class="section-label">👤 ข้อมูลส่วนตัว</div>', unsafe_allow_html=True)
            marital = st.selectbox("สถานภาพ (Marital Status)", ["Single", "Married"], key="inp_marital")
            gender = st.selectbox("เพศ (Gender)", ["Male", "Female"], key="inp_gender")
            age = st.number_input("อายุ (Age / ปี)", min_value=18, max_value=100, step=1, key="inp_age")
            children = st.number_input("จำนวนบุตร (Children / คน)", min_value=0, max_value=10, step=1, key="inp_children")
        with c2:
            st.markdown('<div class="section-label">💼 อาชีพและการเงิน</div>', unsafe_allow_html=True)
            income = st.number_input("รายได้ต่อปี (Income / USD)", min_value=0, step=1000, key="inp_income")
            education = st.selectbox("ระดับการศึกษา (Education)", EDU_OPTS, key="inp_education")
            occupation = st.selectbox("อาชีพ (Occupation)", OCC_OPTS, key="inp_occupation")
            home_owner = st.selectbox("เป็นเจ้าของบ้าน (Home Owner)", ["Yes", "No"], key="inp_home_owner")
        with c3:
            st.markdown('<div class="section-label">🚗 การเดินทาง</div>', unsafe_allow_html=True)
            cars = st.number_input("จำนวนรถยนต์ (Cars / คัน)", min_value=0, max_value=10, step=1, key="inp_cars")
            commute = st.selectbox("ระยะทางไปทำงาน (Commute Distance)", COMMUTE_OPTS, key="inp_commute")
            region = st.selectbox("ภูมิภาค (Region)", REGION_OPTS, key="inp_region")
            st.markdown("<div style='height: 1.7rem;'></div>", unsafe_allow_html=True)
            predict_clicked = st.button("🔍 ทำนายผล", use_container_width=True, type="primary")

    if predict_clicked:
        input_data = pd.DataFrame(
            {
                "Marital Status": [marital],
                "Gender": [gender],
                "Income": [income],
                "Children": [children],
                "Education": [education],
                "Occupation": [occupation],
                "Home Owner": [home_owner],
                "Cars": [cars],
                "Commute Distance": [commute],
                "Region": [region],
                "Age": [age],
            }
        )
        result = predict_with_explanation(model, df, input_data)
        append_history(input_data, result["prediction"], HISTORY_PATH)
        st.session_state["last_result"] = result
        st.session_state["last_input"] = input_data

    res = st.session_state.get("last_result")
    last_inp = st.session_state.get("last_input")
    if res is not None and last_inp is not None:
        pred = res["prediction"]
        conf = res["confidence"]
        if pred == "Yes":
            st.markdown(
                f'<div class="result-yes"><b>🎉 ผลการทำนาย:</b> ลูกค้ารายนี้ <b>มีแนวโน้มที่จะซื้อจักรยาน</b> '
                f'(ความมั่นใจ <b>{conf:.2f}%</b> · โหวตถ่วงน้ำหนัก 1/d: ซื้อ {res["vote_yes_pct"]:.1f}% vs ไม่ซื้อ {res["vote_no_pct"]:.1f}%)</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div class="result-no"><b>❌ ผลการทำนาย:</b> ลูกค้ารายนี้ <b>ไม่มีแนวโน้มที่จะซื้อจักรยาน</b> '
                f'(ความมั่นใจ <b>{conf:.2f}%</b> · โหวตถ่วงน้ำหนัก 1/d: ซื้อ {res["vote_yes_pct"]:.1f}% vs ไม่ซื้อ {res["vote_no_pct"]:.1f}%)</div>',
                unsafe_allow_html=True,
            )

        st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)
        vis_l, vis_r = st.columns([1, 1.15])
        with vis_l:
            with st.container(border=True):
                render_chart_title("🎯 ความมั่นใจและคะแนนโหวตเพื่อนบ้าน (K=18)")
                st.plotly_chart(make_confidence_gauge(conf, pred), use_container_width=True)
                st.plotly_chart(
                    make_vote_breakdown_bar(res["vote_yes_pct"], res["vote_no_pct"]),
                    use_container_width=True,
                )
        with vis_r:
            with st.container(border=True):
                render_chart_title("🕸️ เปรียบเทียบโปรไฟล์ลูกค้ากับค่าเฉลี่ย (สเกล 0–100)")
                radar_data = compute_radar_profile(df, last_inp)
                st.plotly_chart(make_radar_comparison(radar_data), use_container_width=True)
                st.dataframe(radar_data["raw_table"], use_container_width=True, hide_index=True)

        with st.expander("🔎 ดูรายละเอียดเพื่อนบ้านใกล้สุด 18 รายการ (K=18 Nearest Neighbors)", expanded=False):
            st.caption("เพื่อนบ้านที่ระยะห่าง (Distance) น้อยกว่าจะมีน้ำหนักโหวต (Weight = 1/d) มากกว่าในการตัดสินคลาส")
            st.dataframe(res["neighbors_df"], use_container_width=True, hide_index=True)


# ----------------------------------------
# 2. แดชบอร์ดอินโฟกราฟิก (NEW)
# ----------------------------------------
elif mode == MODE_DASHBOARD:
    render_hero(
        "📊 แดชบอร์ดอินโฟกราฟิกและวิเคราะห์ข้อมูลลูกค้า",
        "สำรวจพฤติกรรมการซื้อจักรยานจากชุดข้อมูลฝึกสอน พร้อมตัวกรองแบบโต้ตอบ (Interactive Filter)",
    )

    with st.container(border=True):
        f1, f2, f3 = st.columns([1.3, 1.0, 1.2])
        all_regions = sorted([str(v) for v in df["Region"].dropna().unique()])
        all_genders = sorted([str(v) for v in df["Gender"].dropna().unique()])
        age_min = int(df["Age"].dropna().min()) if not df["Age"].dropna().empty else 18
        age_max = int(df["Age"].dropna().max()) if not df["Age"].dropna().empty else 90
        with f1:
            sel_regions = st.multiselect("ภูมิภาค (Region)", all_regions, default=all_regions)
        with f2:
            sel_genders = st.multiselect("เพศ (Gender)", all_genders, default=all_genders)
        with f3:
            sel_age = st.slider("ช่วงอายุ (Age)", min_value=age_min, max_value=age_max, value=(age_min, age_max))

    reg_arg = None if set(sel_regions) == set(all_regions) else sel_regions
    gen_arg = None if set(sel_genders) == set(all_genders) else sel_genders
    age_arg = None if sel_age == (age_min, age_max) else sel_age
    fdf = filter_dataset(df, regions=reg_arg, genders=gen_arg, age_range=age_arg)
    kpis = compute_dataset_kpis(fdf)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("จำนวนลูกค้าที่กรอง", f"{kpis['total_rows']:,}", f"จากทั้งหมด {len(df):,} รายการ", PALETTE["primary"])
    with k2:
        render_kpi_card(
            "อัตราการซื้อจักรยาน",
            f"{kpis['buy_rate_pct']:.1f}%",
            f"ซื้อ {kpis['yes_count']:,} · ไม่ซื้อ {kpis['no_count']:,}",
            PALETTE["yes"],
        )
    with k3:
        render_kpi_card(
            "รายได้เฉลี่ย (USD/ปี)",
            f"${kpis['avg_income']:,.0f}",
            f"ซื้อ ${kpis['buyer_avg_income']:,.0f} · ไม่ซื้อ ${kpis['non_buyer_avg_income']:,.0f}",
            PALETTE["primary"],
        )
    with k4:
        render_kpi_card(
            "อายุเฉลี่ย / ความสมบูรณ์",
            f"{kpis['avg_age']:.1f} ปี",
            f"ข้อมูลสมบูรณ์ {kpis['completeness_pct']:.2f}%",
            PALETTE["amber"],
        )

    st.markdown("<div style='height: 0.7rem;'></div>", unsafe_allow_html=True)

    r1a, r1b = st.columns(2)
    with r1a:
        with st.container(border=True):
            render_chart_title("สัดส่วนการซื้อจักรยาน (Yes vs No)")
            st.plotly_chart(make_target_donut(kpis["yes_count"], kpis["no_count"]), use_container_width=True)
    with r1b:
        with st.container(border=True):
            render_chart_title("อัตราการซื้อตามระยะทางไปทำงาน")
            commute_df = compute_buy_rate_by(fdf, "Commute Distance", order=COMMUTE_ORDER)
            st.plotly_chart(
                make_buy_rate_bar(commute_df, "Commute Distance", horizontal=True),
                use_container_width=True,
            )

    r2a, r2b = st.columns(2)
    with r2a:
        with st.container(border=True):
            render_chart_title("อัตราการซื้อตามภูมิภาค (Region)")
            reg_df = compute_buy_rate_by(fdf, "Region")
            st.plotly_chart(make_buy_rate_bar(reg_df, "Region"), use_container_width=True)
    with r2b:
        with st.container(border=True):
            render_chart_title("อัตราการซื้อตามอาชีพ (Occupation)")
            occ_df = compute_buy_rate_by(fdf, "Occupation")
            st.plotly_chart(
                make_buy_rate_bar(occ_df, "Occupation", horizontal=True),
                use_container_width=True,
            )

    r3a, r3b = st.columns(2)
    with r3a:
        with st.container(border=True):
            render_chart_title("การกระจายรายได้แยกตามผลการซื้อ")
            st.plotly_chart(make_income_distribution(fdf), use_container_width=True)
    with r3b:
        with st.container(border=True):
            render_chart_title("อัตราการซื้อตามช่วงอายุ")
            age_df = compute_age_group_buy_rate(fdf)
            st.plotly_chart(make_buy_rate_bar(age_df, "Age Group"), use_container_width=True)

    r4a, r4b = st.columns(2)
    with r4a:
        with st.container(border=True):
            render_chart_title("อัตราการซื้อตามจำนวนรถยนต์ที่มี")
            cars_df = compute_buy_rate_by(fdf, "Cars")
            if not cars_df.empty:
                cars_df["Cars"] = cars_df["Cars"].apply(lambda x: f"{int(float(x))} คัน")
            st.plotly_chart(make_buy_rate_bar(cars_df, "Cars"), use_container_width=True)
    with r4b:
        with st.container(border=True):
            render_chart_title("คุณภาพข้อมูล: ค่าว่างรายคอลัมน์ (Missing Values)")
            miss_df = compute_missing_summary(fdf)
            st.plotly_chart(make_missing_values_bar(miss_df), use_container_width=True)


# ----------------------------------------
# 3. โหมดประวัติการทำนาย
# ----------------------------------------
elif mode == MODE_HISTORY:
    render_hero(
        "📜 ประวัติการทำนายและสถิติการใช้งาน",
        "ตรวจสอบผลทำนายย้อนหลัง กรองตามผลลัพธ์ ส่งออกเป็นไฟล์ CSV หรือล้างประวัติอย่างปลอดภัย",
    )

    history_df = load_history(HISTORY_PATH)
    if history_df.empty:
        st.info("ยังไม่มีประวัติการทำนายในระบบ ลองไปที่โหมดผู้ใช้เพื่อทำการทดสอบทำนายดูครับ")
    else:
        hkpis = compute_history_kpis(history_df)
        h1, h2, h3, h4 = st.columns(4)
        with h1:
            render_kpi_card("จำนวนการทำนายทั้งหมด", f"{hkpis['total']:,} ครั้ง", "ล่าสุดไปเก่าสุด", PALETTE["primary"])
        with h2:
            render_kpi_card("ทำนายว่าซื้อ (Yes)", f"{hkpis['yes_count']:,} ครั้ง", f"คิดเป็น {hkpis['yes_pct']:.1f}%", PALETTE["yes"])
        with h3:
            render_kpi_card("ทำนายว่าไม่ซื้อ (No)", f"{hkpis['no_count']:,} ครั้ง", f"คิดเป็น {hkpis['no_pct']:.1f}%", PALETTE["no"])
        with h4:
            render_kpi_card("รายได้เฉลี่ยลูกค้าที่ทำนาย", f"${hkpis['avg_income']:,.0f}", "หน่วย USD/ปี", PALETTE["amber"])

        st.markdown("<div style='height: 0.7rem;'></div>", unsafe_allow_html=True)
        hc1, hc2 = st.columns(2)
        with hc1:
            with st.container(border=True):
                render_chart_title("สัดส่วนผลทำนายย้อนหลัง")
                st.plotly_chart(
                    make_target_donut(hkpis["yes_count"], hkpis["no_count"]),
                    use_container_width=True,
                )
        with hc2:
            with st.container(border=True):
                render_chart_title("สรุปจำนวนการทำนายตามช่วงเวลา")
                if len(history_df) >= 2:
                    st.plotly_chart(make_history_timeline(history_df), use_container_width=True)
                else:
                    st.info("ต้องมีประวัติอย่างน้อย 2 รายการเพื่อแสดงแนวโน้มตามเวลา")

        with st.container(border=True):
            ctrl1, ctrl2, ctrl3 = st.columns([1.2, 1.0, 1.4])
            with ctrl1:
                result_filter = st.selectbox("กรองตามผลการทำนาย", ["ทั้งหมด", "Yes", "No"])
            with ctrl2:
                st.markdown("<div style='height: 1.7rem;'></div>", unsafe_allow_html=True)
                st.download_button(
                    "📥 Export CSV",
                    data=history_df.to_csv(index=False).encode("utf-8-sig"),
                    file_name="prediction_history.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
            with ctrl3:
                confirm_clear = st.checkbox("ยืนยันล้างประวัติทั้งหมด")
                if st.button("🗑️ ล้างประวัติทั้งหมด", disabled=not confirm_clear, use_container_width=True):
                    clear_history(HISTORY_PATH)
                    st.success("ล้างประวัติการทำนายเรียบร้อยแล้ว!")
                    st.rerun()

            view_df = history_df if result_filter == "ทั้งหมด" else history_df[history_df["Predicted_Result"] == result_filter]
            front_cols = [c for c in ["Timestamp", "Predicted_Result"] if c in view_df.columns]
            rest_cols = [c for c in view_df.columns if c not in front_cols]
            st.dataframe(view_df[front_cols + rest_cols], use_container_width=True, hide_index=True)


# ----------------------------------------
# 4. โหมดแอดมิน (จัดการข้อมูล) — 4 Tabs
# ----------------------------------------
elif mode == MODE_ADMIN:
    render_hero(
        "🔒 พื้นที่สำหรับผู้ดูแลระบบ (Admin Console)",
        "ตรวจสอบชุดข้อมูลฝึกสอน ประเมินประสิทธิภาพด้วย Stratified K-Fold ค้นหาค่า K ด้วย GridSearchCV และจัดการข้อมูลลูกค้า",
    )

    tab_data, tab_cv, tab_grid, tab_crud = st.tabs(
        [
            "📋 ชุดข้อมูล",
            "🧪 ประเมิน K-Fold",
            "🎯 หาค่า K",
            "✏️ เพิ่ม / ลบ",
        ]
    )

    with tab_data:
        ak1, ak2, ak3, ak4 = st.columns(4)
        with ak1:
            render_kpi_card("ข้อมูลทั้งหมด", f"{global_kpis['total_rows']:,}", "bike_buyers.csv", PALETTE["primary"])
        with ak2:
            render_kpi_card("Purchased = Yes", f"{global_kpis['yes_count']:,}", f"{global_kpis['buy_rate_pct']:.1f}%", PALETTE["yes"])
        with ak3:
            render_kpi_card("Purchased = No", f"{global_kpis['no_count']:,}", f"{100 - global_kpis['buy_rate_pct']:.1f}%", PALETTE["no"])
        with ak4:
            render_kpi_card("ความสมบูรณ์ข้อมูล", f"{global_kpis['completeness_pct']:.2f}%", f"ค่าว่าง {int(df.isna().sum().sum())} ช่อง", PALETTE["amber"])

        st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)
        with st.container(border=True):
            sf0, sf1, sf2 = st.columns([1.0, 1.3, 1.0])
            with sf0:
                search_id = st.text_input("ค้นหาด้วย ID", placeholder="เช่น 12496")
            with sf1:
                admin_region = st.multiselect("กรองตามภูมิภาค", sorted([str(v) for v in df["Region"].dropna().unique()]), default=[])
            with sf2:
                admin_target = st.selectbox("กรองตามผลซื้อจริง", ["ทั้งหมด", "Yes", "No"])
            admin_view = df.copy()
            if search_id.strip():
                admin_view = admin_view[admin_view["ID"].astype(str).str.contains(search_id.strip(), na=False)]
            if admin_region:
                admin_view = admin_view[pd.Series(admin_view["Region"], index=admin_view.index).isin(admin_region)]
            if admin_target != "ทั้งหมด":
                admin_view = admin_view[admin_view["Purchased Bike"] == admin_target]
            st.caption(f"แสดง {len(admin_view):,} จากทั้งหมด {len(df):,} รายการ")
            st.dataframe(admin_view, use_container_width=True, hide_index=True)

    with tab_cv:
        with st.container(border=True):
            st.subheader("🧪 ประเมินประสิทธิภาพโมเดลด้วย Stratified K-Fold Cross-Validation")
            cv_k = st.slider("เลือกจำนวน Folds (K):", min_value=2, max_value=10, value=5)
            if st.button("🚀 เริ่มการทดสอบ Cross-Validation", type="primary"):
                with st.spinner("กำลังคำนวณ Cross-Validation..."):
                    st.session_state["cv_result"] = run_stratified_cv(model, df, n_splits=cv_k)

            cv_res = st.session_state.get("cv_result")
            if cv_res is not None:
                st.success(f"ทดสอบสำเร็จด้วย Stratified {cv_res['n_splits']}-Fold Cross-Validation!")
                m1, m2, m3, m4 = st.columns(4)
                with m1:
                    render_kpi_card("ความแม่นยำเฉลี่ย (Mean)", f"{cv_res['mean_accuracy']:.2f}%", "", PALETTE["primary"])
                with m2:
                    render_kpi_card("ส่วนเบี่ยงเบน (Std Dev)", f"±{cv_res['std_accuracy']:.2f}%", "", PALETTE["amber"])
                with m3:
                    render_kpi_card("ต่ำสุด (Min Fold)", f"{cv_res['min_accuracy']:.2f}%", "", PALETTE["slate"])
                with m4:
                    render_kpi_card("สูงสุด (Max Fold)", f"{cv_res['max_accuracy']:.2f}%", "", PALETTE["yes"])
                st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)
                render_chart_title("ความแม่นยำราย Fold (Stratified K-Fold Cross-Validation)")
                st.plotly_chart(make_cv_folds_bar(cv_res["fold_df"], cv_res["mean_accuracy"]), use_container_width=True)
                st.dataframe(cv_res["fold_df"], use_container_width=True, hide_index=True)

    with tab_grid:
        with st.container(border=True):
            st.subheader("🎯 ค้นหาค่า K และรูปแบบน้ำหนักที่ดีที่สุด (GridSearchCV)")
            st.caption("ทดสอบ K = 1–30 คู่กับ weights แบบ uniform และ distance ด้วย 5-Fold Cross-Validation")
            if st.button("🔎 เริ่มค้นหาค่า K ที่ดีที่สุด", type="primary"):
                with st.spinner("กำลังค้นหาค่าไฮเปอร์พารามิเตอร์ที่เหมาะสมที่สุด..."):
                    st.session_state["grid_result"] = run_grid_search(model, df)

            gs_res = st.session_state.get("grid_result")
            if gs_res is not None:
                st.success("🎉 ค้นหาค่า K เสร็จสิ้น!")
                g1, g2, g3 = st.columns(3)
                with g1:
                    render_kpi_card("ค่า K ที่ดีที่สุด (Best K)", str(gs_res["best_k"]), "ช่วงทดสอบ 1–30", PALETTE["yes"])
                with g2:
                    render_kpi_card("รูปแบบ Weight ที่ดีที่สุด", gs_res["best_weights"], "uniform vs distance", PALETTE["primary"])
                with g3:
                    render_kpi_card("ความแม่นยำสูงสุด", f"{gs_res['best_score']:.2f}%", "5-Fold CV Accuracy", PALETTE["yes"])
                st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)
                render_chart_title("เปรียบเทียบความแม่นยำตามค่า K (1–30): Uniform vs Distance")
                st.plotly_chart(
                    make_grid_search_curve(
                        gs_res["curve_df"],
                        gs_res["best_k"],
                        gs_res["best_weights"],
                        gs_res["best_score"],
                    ),
                    use_container_width=True,
                )

    with tab_crud:
        with st.container(border=True):
            st.subheader("➕ เพิ่มข้อมูลลูกค้าใหม่เข้าชุดข้อมูลฝึกสอน")
            with st.form("add_data_form"):
                c1, c2, c3 = st.columns(3)
                next_id = int(df["ID"].max()) + 1 if not df.empty else 1
                with c1:
                    new_id = st.number_input("รหัสลูกค้า (ID)", min_value=next_id, value=next_id, step=1)
                    new_marital = st.selectbox("สถานภาพ (Marital Status)", ["Single", "Married"])
                    new_gender = st.selectbox("เพศ (Gender)", ["Male", "Female"])
                    new_income = st.number_input("รายได้ต่อปี (Income)", min_value=0, value=40000, step=1000)
                    new_purchased = st.selectbox("ผลการซื้อจริง (Purchased Bike)", ["Yes", "No"])
                with c2:
                    new_children = st.number_input("จำนวนบุตร (Children)", min_value=0, max_value=10, value=0)
                    new_education = st.selectbox("ระดับการศึกษา (Education)", EDU_OPTS)
                    new_occupation = st.selectbox("อาชีพ (Occupation)", OCC_OPTS)
                    new_home_owner = st.selectbox("เป็นเจ้าของบ้าน (Home Owner)", ["Yes", "No"])
                with c3:
                    new_cars = st.number_input("จำนวนรถยนต์ (Cars)", min_value=0, max_value=10, value=1)
                    new_commute = st.selectbox("ระยะทางไปทำงาน (Commute Distance)", COMMUTE_OPTS)
                    new_region = st.selectbox("ภูมิภาค (Region)", REGION_OPTS)
                    new_age = st.number_input("อายุ (Age)", min_value=18, max_value=100, value=30)

                if st.form_submit_button("💾 บันทึกข้อมูลลงไฟล์ CSV", type="primary"):
                    row_dict = {
                        "ID": int(new_id),
                        "Marital Status": new_marital,
                        "Gender": new_gender,
                        "Income": new_income,
                        "Children": new_children,
                        "Education": new_education,
                        "Occupation": new_occupation,
                        "Home Owner": new_home_owner,
                        "Cars": new_cars,
                        "Commute Distance": new_commute,
                        "Region": new_region,
                        "Age": new_age,
                        "Purchased Bike": new_purchased,
                    }
                    add_customer_row(df, row_dict, FILE_PATH)
                    st.success(f"✅ บันทึกข้อมูล ID {int(new_id)} สำเร็จ! ระบบจะอัปเดตโมเดลโดยอัตโนมัติ")
                    time.sleep(0.3)
                    st.rerun()

        with st.container(border=True):
            st.subheader("🗑️ ลบข้อมูลลูกค้าออกจากฐานข้อมูล")
            st.caption("เลือกรหัส ID เพื่อตรวจสอบข้อมูลก่อนลบ (คำเตือน: ลบแล้วไม่สามารถกู้คืนได้)")
            available_ids = df["ID"].tolist()
            if available_ids:
                delete_id = st.selectbox("เลือก ID ที่ต้องการลบ:", available_ids)
                preview_row = df[df["ID"] == delete_id]
                st.dataframe(preview_row, use_container_width=True, hide_index=True)
                with st.form("delete_data_form"):
                    delete_button = st.form_submit_button("🗑️ ยืนยันการลบข้อมูล", type="primary")
                    if delete_button:
                        delete_customer_by_id(df, delete_id, FILE_PATH)
                        st.success(f"✅ ลบข้อมูล ID {delete_id} ออกจากระบบเรียบร้อยแล้ว!")
                        time.sleep(0.3)
                        st.rerun()
            else:
                st.info("ไม่มีข้อมูลในระบบให้ลบ")
