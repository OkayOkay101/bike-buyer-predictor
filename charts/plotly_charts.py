import pandas as pd
import plotly.graph_objects as go

PALETTE = {
    "primary": "#2563EB",
    "primary_soft": "#DBEAFE",
    "yes": "#10B981",
    "yes_soft": "#D1FAE5",
    "no": "#EF4444",
    "no_soft": "#FEE2E2",
    "amber": "#F59E0B",
    "slate": "#64748B",
    "bg": "#F8FAFC",
    "card": "#FFFFFF",
    "border": "#E2E8F0",
    "text": "#0F172A",
    "muted": "#475569",
}

FONT_FAMILY = "Prompt, Sarabun, Inter, -apple-system, BlinkMacSystemFont, sans-serif"


def _base_layout(
    fig: go.Figure,
    height: int = 310,
    margin: dict | None = None,
    show_legend: bool = True,
) -> go.Figure:
    fig.update_layout(
        title=None,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT_FAMILY, color=PALETTE["text"], size=12),
        height=height,
        margin=margin or dict(l=16, r=24, t=16, b=46 if show_legend else 20),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.16,
            xanchor="center",
            x=0.5,
            font=dict(size=12),
        ),
    )
    return fig


def _empty_figure(title: str = "", message: str = "ไม่มีข้อมูลในเงื่อนไขที่เลือก", height: int = 280) -> go.Figure:
    _ = title
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font=dict(size=14, color=PALETTE["muted"], family=FONT_FAMILY),
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _base_layout(fig, height=height, show_legend=False)


def make_confidence_gauge(confidence: float, prediction: str) -> go.Figure:
    bar_color = PALETTE["yes"] if prediction == "Yes" else PALETTE["no"]
    label = "มีแนวโน้มซื้อ (Yes)" if prediction == "Yes" else "ไม่มีแนวโน้มซื้อ (No)"
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=round(confidence, 2),
            number={"suffix": "%", "font": {"size": 32, "color": PALETTE["text"], "family": FONT_FAMILY}},
            title={
                "text": f"ความมั่นใจโมเดล<br><span style='font-size:13px;color:{bar_color}'>{label}</span>",
                "font": {"size": 13, "color": PALETTE["muted"], "family": FONT_FAMILY},
            },
            gauge={
                "axis": {"range": [0, 100], "dtick": 25, "tickwidth": 1, "tickcolor": PALETTE["border"]},
                "bar": {"color": bar_color, "thickness": 0.72},
                "bgcolor": "#F1F5F9",
                "borderwidth": 0,
                "steps": [
                    {"range": [0, 50], "color": "#F1F5F9"},
                    {"range": [50, 75], "color": "#E2E8F0"},
                    {"range": [75, 100], "color": PALETTE["yes_soft"] if prediction == "Yes" else PALETTE["no_soft"]},
                ],
            },
        )
    )
    return _base_layout(fig, height=235, margin=dict(l=32, r=32, t=44, b=12), show_legend=False)


def make_vote_breakdown_bar(vote_yes_pct: float, vote_no_pct: float) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=["1/d"],
            x=[round(vote_yes_pct, 1)],
            name=f"ซื้อ (Yes) {vote_yes_pct:.1f}%",
            orientation="h",
            marker_color=PALETTE["yes"],
            text=f"{vote_yes_pct:.1f}%" if vote_yes_pct >= 14 else "",
            textposition="inside",
            insidetextanchor="middle",
            textangle=0,
            textfont=dict(color="white", size=12),
            hovertemplate="ซื้อ (Yes): %{x:.1f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            y=["1/d"],
            x=[round(vote_no_pct, 1)],
            name=f"ไม่ซื้อ (No) {vote_no_pct:.1f}%",
            orientation="h",
            marker_color=PALETTE["no"],
            text=f"{vote_no_pct:.1f}%" if vote_no_pct >= 14 else "",
            textposition="inside",
            insidetextanchor="middle",
            textangle=0,
            textfont=dict(color="white", size=12),
            hovertemplate="ไม่ซื้อ (No): %{x:.1f}%<extra></extra>",
        )
    )
    fig.update_layout(barmode="stack")
    fig.update_xaxes(range=[0, 100], visible=False)
    fig.update_yaxes(visible=False)
    return _base_layout(fig, height=115, margin=dict(l=8, r=8, t=8, b=36), show_legend=True)


def make_radar_comparison(radar_data: dict) -> go.Figure:
    metrics = radar_data["metrics"]
    theta = metrics + [metrics[0]]
    fig = go.Figure()
    series_cfg = [
        ("ลูกค้าที่กรอก", radar_data["customer"], PALETTE["primary"], "rgba(37,99,235,0.22)"),
        ("เฉลี่ยผู้ซื้อ (Yes)", radar_data["buyer_avg"], PALETTE["yes"], "rgba(16,185,129,0.12)"),
        ("เฉลี่ยไม่ซื้อ (No)", radar_data["non_buyer_avg"], PALETTE["no"], "rgba(239,68,68,0.10)"),
    ]
    for name, vals, color, fill_color in series_cfg:
        r = vals + [vals[0]]
        fig.add_trace(
            go.Scatterpolar(
                r=r,
                theta=theta,
                fill="toself",
                fillcolor=fill_color,
                name=name,
                line=dict(color=color, width=2.2),
            )
        )
    fig.update_layout(
        polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(visible=True, range=[0, 100], dtick=25, tickfont=dict(size=10), gridcolor=PALETTE["border"]),
            angularaxis=dict(tickfont=dict(size=12), gridcolor=PALETTE["border"]),
        )
    )
    return _base_layout(fig, height=295, margin=dict(l=64, r=64, t=24, b=52), show_legend=True)


def make_target_donut(yes_count: int, no_count: int, title: str = "") -> go.Figure:
    if yes_count + no_count == 0:
        return _empty_figure(title)
    fig = go.Figure(
        go.Pie(
            labels=["ซื้อ (Yes)", "ไม่ซื้อ (No)"],
            values=[yes_count, no_count],
            hole=0.58,
            marker=dict(colors=[PALETTE["yes"], PALETTE["no"]], line=dict(color="#FFFFFF", width=2)),
            textinfo="percent",
            textposition="inside",
            textfont=dict(size=13, color="#FFFFFF"),
            hovertemplate="%{label}: %{value:,} รายการ (%{percent})<extra></extra>",
        )
    )
    fig.add_annotation(
        text=f"<b>{yes_count + no_count:,}</b><br><span style='font-size:11px;color:{PALETTE['muted']}'>รายการ</span>",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=18, color=PALETTE["text"], family=FONT_FAMILY),
    )
    return _base_layout(fig, height=295, margin=dict(l=16, r=16, t=12, b=44), show_legend=True)


def make_buy_rate_bar(
    rate_df: pd.DataFrame,
    x_col: str,
    title: str = "",
    horizontal: bool = False,
) -> go.Figure:
    if rate_df.empty:
        return _empty_figure(title)
    colors = [
        PALETTE["yes"] if v >= 50.0 else PALETTE["primary"]
        for v in rate_df["Buy Rate (%)"]
    ]
    hover_text = [f"{r:.1f}% ({y:,}/{t:,} คน)" for r, y, t in zip(rate_df["Buy Rate (%)"], rate_df["Yes"], rate_df["Total"], strict=False)]
    short_text = [f"{r:.1f}%" for r in rate_df["Buy Rate (%)"]]
    if horizontal:
        fig = go.Figure(
            go.Bar(
                y=rate_df[x_col].astype(str),
                x=rate_df["Buy Rate (%)"],
                orientation="h",
                marker_color=colors,
                text=short_text,
                textposition="outside",
                hovertext=hover_text,
                hovertemplate="%{y}: %{hovertext}<extra></extra>",
                cliponaxis=False,
            )
        )
        max_x = max(85.0, float(rate_df["Buy Rate (%)"].max()) + 18.0)
        fig.update_xaxes(range=[0, min(115.0, max_x)], title="อัตราการซื้อ (%)", gridcolor=PALETTE["border"])
        fig.update_yaxes(autorange="reversed")
        return _base_layout(fig, height=295, margin=dict(l=16, r=44, t=12, b=40), show_legend=False)

    fig = go.Figure(
        go.Bar(
            x=rate_df[x_col].astype(str),
            y=rate_df["Buy Rate (%)"],
            marker_color=colors,
            text=short_text,
            textposition="outside",
            hovertext=hover_text,
            hovertemplate="%{x}: %{hovertext}<extra></extra>",
            cliponaxis=False,
        )
    )
    max_y = max(85.0, float(rate_df["Buy Rate (%)"].max()) + 16.0)
    fig.update_yaxes(range=[0, min(115.0, max_y)], title="อัตราการซื้อ (%)", gridcolor=PALETTE["border"])
    return _base_layout(fig, height=295, margin=dict(l=44, r=16, t=16, b=40), show_legend=False)


def make_income_distribution(df: pd.DataFrame) -> go.Figure:
    if df.empty or "Income" not in df.columns:
        return _empty_figure()
    valid = df.dropna(subset=["Income", "Purchased Bike"])
    if valid.empty:
        return _empty_figure()
    fig = go.Figure()
    for label, name, color in [("Yes", "ซื้อ (Yes)", PALETTE["yes"]), ("No", "ไม่ซื้อ (No)", PALETTE["no"])]:
        sub = pd.Series(valid.loc[valid["Purchased Bike"] == label, "Income"])
        if not sub.empty:
            fig.add_trace(
                go.Histogram(
                    x=sub,
                    name=name,
                    marker_color=color,
                    opacity=0.68,
                    nbinsx=15,
                )
            )
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(title="รายได้ (USD/ปี)", gridcolor=PALETTE["border"])
    fig.update_yaxes(title="จำนวนลูกค้า", gridcolor=PALETTE["border"])
    _base_layout(fig, height=305, margin=dict(l=44, r=16, t=36, b=44), show_legend=True)
    fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5))
    return fig


def make_missing_values_bar(miss_df: pd.DataFrame) -> go.Figure:
    if miss_df.empty:
        return _empty_figure(message="ข้อมูลสมบูรณ์ 100% ไม่มีค่าว่าง 🎉", height=280)
    fig = go.Figure(
        go.Bar(
            x=miss_df["Column"],
            y=miss_df["Missing Count"],
            marker_color=PALETTE["amber"],
            text=[f"{c}" for c in miss_df["Missing Count"]],
            textposition="outside",
            hovertext=[f"{c} ช่อง ({p}%)" for c, p in zip(miss_df["Missing Count"], miss_df["Missing (%)"], strict=False)],
            hovertemplate="%{x}: %{hovertext}<extra></extra>",
            cliponaxis=False,
        )
    )
    max_y = max(5, int(miss_df["Missing Count"].max()) + 3)
    fig.update_yaxes(range=[0, max_y], title="จำนวนค่าว่าง", gridcolor=PALETTE["border"])
    return _base_layout(fig, height=295, margin=dict(l=44, r=16, t=16, b=40), show_legend=False)


def make_cv_folds_bar(fold_df: pd.DataFrame, mean_acc: float) -> go.Figure:
    if fold_df.empty:
        return _empty_figure()
    fig = go.Figure(
        go.Bar(
            x=fold_df["Fold"],
            y=fold_df["Accuracy (%)"],
            marker_color=PALETTE["primary"],
            text=[f"{v:.2f}%" for v in fold_df["Accuracy (%)"]],
            textposition="outside",
            cliponaxis=False,
        )
    )
    fig.add_hline(
        y=mean_acc,
        line_dash="dash",
        line_color=PALETTE["yes"],
        annotation_text=f"Mean {mean_acc:.2f}%",
        annotation_position="top left",
        annotation_yshift=10,
        annotation_bgcolor="rgba(255,255,255,0.88)",
    )
    fig.update_yaxes(range=[0, 108], title="Accuracy (%)", gridcolor=PALETTE["border"])
    return _base_layout(fig, height=330, margin=dict(l=44, r=20, t=24, b=36), show_legend=False)


def make_grid_search_curve(
    curve_df: pd.DataFrame,
    best_k: int,
    best_weights: str,
    best_score: float,
) -> go.Figure:
    if curve_df.empty:
        return _empty_figure()
    fig = go.Figure()
    for w_name, color in [("distance", PALETTE["primary"]), ("uniform", PALETTE["slate"])]:
        sub = curve_df[curve_df["Weights"] == w_name]
        if not sub.empty:
            fig.add_trace(
                go.Scatter(
                    x=sub["K"],
                    y=sub["Accuracy (%)"],
                    mode="lines+markers",
                    name=f"weights = {w_name}",
                    line=dict(color=color, width=2.4),
                    marker=dict(size=6),
                )
            )
    fig.add_trace(
        go.Scatter(
            x=[best_k],
            y=[best_score],
            mode="markers+text",
            name=f"Best (K={best_k}, {best_weights})",
            marker=dict(color=PALETTE["yes"], size=14, symbol="star"),
            text=[f"K={best_k} ({best_score:.2f}%)"],
            textposition="top center",
        )
    )
    fig.update_xaxes(title="จำนวนเพื่อนบ้าน (K)", dtick=2, gridcolor=PALETTE["border"])
    fig.update_yaxes(title="CV Accuracy (%)", gridcolor=PALETTE["border"])
    _base_layout(fig, height=350, margin=dict(l=48, r=20, t=38, b=44), show_legend=True)
    fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5))
    return fig


def make_history_timeline(history_df: pd.DataFrame) -> go.Figure:
    if history_df.empty or "Timestamp" not in history_df.columns:
        return _empty_figure(message="ยังไม่มีประวัติการทำนาย")
    tmp = history_df.copy()
    tmp["Date"] = pd.to_datetime(tmp["Timestamp"], errors="coerce").dt.strftime("%Y-%m-%d")
    tmp = tmp.dropna(subset=["Date"])
    if tmp.empty:
        return _empty_figure(message="ไม่สามารถอ่านวันที่จากประวัติได้")
    grouped = tmp.groupby(["Date", "Predicted_Result"]).size().unstack(fill_value=0).reset_index()
    fig = go.Figure()
    for col, label, color in [("Yes", "ซื้อ (Yes)", PALETTE["yes"]), ("No", "ไม่ซื้อ (No)", PALETTE["no"])]:
        if col in grouped.columns:
            fig.add_trace(go.Bar(x=grouped["Date"], y=grouped[col], name=label, marker_color=color))
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title="วันที่")
    fig.update_yaxes(title="จำนวนครั้ง", gridcolor=PALETTE["border"])
    _base_layout(fig, height=305, margin=dict(l=44, r=16, t=36, b=44), show_legend=True)
    fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5))
    return fig
