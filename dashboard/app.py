# ============================================================
# app.py
# QMS Dashboard — Medical Device Quality Management
# ISO 13485 / 21 CFR Part 820 / Zimmer Biomet Style
# Autor: Juan David Atará Delgado
# Fecha: Mayo 2026
# ============================================================

import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import json
import os

st.set_page_config(
    page_title = "QMS Dashboard — Medical Device",
    page_icon  = "🔬",
    layout     = "wide"
)

# ── CSS personalizado ────────────────────────────────────────
st.markdown("""
<style>
.metric-card {
    background: #1E2130;
    border-radius: 8px;
    padding: 16px;
    border-left: 4px solid #3498DB;
    margin-bottom: 8px;
}
.critical { border-left-color: #E74C3C !important; }
.warning  { border-left-color: #E67E22 !important; }
.success  { border-left-color: #2ECC71 !important; }
.kpi-val  { font-size: 28px; font-weight: 700; color: white; }
.kpi-lbl  { font-size: 12px; color: #888; margin-top: 4px; }
</style>
""", unsafe_allow_html=True)

# ── Cargar datos ─────────────────────────────────────────────
@st.cache_data
def load_all():
    conn = sqlite3.connect("data/processed/qms_database.sqlite")
    ncs       = pd.read_sql("SELECT * FROM nonconformances", conn)
    capas     = pd.read_sql("SELECT * FROM capas",           conn)
    tests     = pd.read_sql("SELECT * FROM test_results",    conn)
    lots      = pd.read_sql("SELECT * FROM lots",            conn)
    products  = pd.read_sql("SELECT * FROM products",        conn)
    audits    = pd.read_sql("SELECT * FROM supplier_audits", conn)
    conn.close()

    val_results = pd.read_csv("data/processed/validation_results.csv")
    kpi_nc      = pd.read_csv("data/processed/kpi_nc_categoria.csv")
    kpi_capa    = pd.read_csv("data/processed/capa_dept_analysis.csv")
    kpi_test    = pd.read_csv("data/processed/kpi_test_results.csv")
    kpi_trend   = pd.read_csv("data/processed/kpi_tendencia_nc.csv")
    kpi_risk    = pd.read_csv("data/processed/kpi_product_risk.csv")
    fmea        = pd.read_csv("data/processed/fmea_risk_matrix.csv")

    with open("data/processed/final_kpis.json") as f:
        kpis = json.load(f)

    def classify_risk(rpn):
        if rpn >= 500:   return "Critical"
        elif rpn >= 200: return "High"
        elif rpn >= 100: return "Medium"
        else:            return "Low"

    ncs["risk_level"] = ncs["rpn"].apply(classify_risk)
    return ncs, capas, tests, lots, products, audits, val_results, \
           kpi_nc, kpi_capa, kpi_test, kpi_trend, kpi_risk, fmea, kpis

ncs, capas, tests, lots, products, audits, val_results, \
kpi_nc, kpi_capa, kpi_test, kpi_trend, kpi_risk, fmea, kpis = load_all()

# ── Header ───────────────────────────────────────────────────
st.title("🔬 QMS Dashboard — Medical Device Quality")
st.markdown(
    "**ISO 13485 | 21 CFR Part 820 | FMEA | CAPA Management** | "
    "Orthopaedic Devices Portfolio"
)
st.divider()

# ── KPIs principales ─────────────────────────────────────────
c1,c2,c3,c4,c5,c6 = st.columns(6)

c1.metric("Total NCs",         f"{kpis['total_ncs']:,}")
c2.metric("Critical NCs",      f"{kpis['critical_ncs']}",
          delta=f"RPN ≥ 500", delta_color="inverse")
c3.metric("Avg RPN",           f"{kpis['avg_rpn']}")
c4.metric("CAPA Closure Rate", f"{kpis['capa_closure_rate_pct']}%")
c5.metric("Test Pass Rate",    f"{kpis['test_pass_rate_pct']}%")
c6.metric("DQ Score",          f"{kpis['dq_score_pct']}%",
          delta="ISO 13485", delta_color="normal")

st.divider()

# ── Tabs ─────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "⚠️ FMEA & Risk",
    "📋 CAPA Management",
    "🧪 Test Results",
    "🏭 Supplier Quality",
    "✅ Data Validation"
])

# ════════════════════════════════════════════════════════════
# TAB 1 — FMEA & RISK
# ════════════════════════════════════════════════════════════
with tab1:
    st.subheader("FMEA Risk Analysis — ISO 14971")

    c1, c2 = st.columns(2)

    with c1:
        # RPN por categoría
        fig = px.bar(
            kpi_nc.sort_values("rpn_promedio", ascending=True),
            x="rpn_promedio", y="nc_category", orientation="h",
            color="rpn_promedio",
            color_continuous_scale="RdYlGn_r",
            title="Average RPN by NC Category",
            labels={"rpn_promedio": "Avg RPN",
                    "nc_category": "NC Category"},
            text="rpn_promedio"
        )
        fig.update_traces(texttemplate="%{text:.0f}", textposition="outside")
        fig.add_vline(x=200, line_dash="dash", line_color="red",
                      annotation_text="High Risk Threshold (RPN=200)")
        fig.update_layout(
            plot_bgcolor="#1A1A2E", paper_bgcolor="#0E1117",
            font_color="white", height=420,
            coloraxis_showscale=False
        )
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        # Risk level donut
        risk_counts = ncs["risk_level"].value_counts().reset_index()
        risk_counts.columns = ["risk_level", "count"]
        color_map = {
            "Critical": "#E74C3C", "High": "#E67E22",
            "Medium": "#F1C40F",   "Low": "#2ECC71"
        }
        fig2 = px.pie(
            risk_counts, names="risk_level", values="count",
            title="NC Distribution by Risk Level (ISO 14971)",
            color="risk_level", color_discrete_map=color_map,
            hole=0.45
        )
        fig2.update_layout(
            plot_bgcolor="#1A1A2E", paper_bgcolor="#0E1117",
            font_color="white", height=420
        )
        st.plotly_chart(fig2, use_container_width=True)

    # Risk matrix table
    st.subheader("Product Family Risk Profile")
    risk_color = kpi_risk.copy()
    st.dataframe(
        kpi_risk.style
        .background_gradient(subset=["rpn_promedio"], cmap="RdYlGn_r")
        .background_gradient(subset=["ncs_criticas"], cmap="Reds")
        .format({"rpn_promedio": "{:.1f}", "pct_capa_required": "{:.1f}%"}),
        use_container_width=True
    )

    # SPC chart
    st.subheader("SPC Control Chart — Monthly NC Trend")
    mean_nc = kpi_trend["total_ncs"].mean()
    std_nc  = kpi_trend["total_ncs"].std()
    ucl     = mean_nc + 3 * std_nc
    lcl     = max(0, mean_nc - 3 * std_nc)

    fig3 = go.Figure()
    fig3.add_trace(go.Scatter(
        x=kpi_trend["mes"], y=kpi_trend["total_ncs"],
        mode="lines+markers", name="NCs/month",
        line=dict(color="#3498DB", width=2),
        marker=dict(size=6)
    ))
    fig3.add_hline(y=mean_nc, line_color="#2ECC71",
                   line_dash="solid", annotation_text=f"CL={mean_nc:.1f}")
    fig3.add_hline(y=ucl, line_color="#E74C3C",
                   line_dash="dash", annotation_text=f"UCL={ucl:.1f}")
    fig3.add_hline(y=lcl, line_color="#E74C3C",
                   line_dash="dash", annotation_text=f"LCL={lcl:.1f}")
    fig3.update_layout(
        plot_bgcolor="#1A1A2E", paper_bgcolor="#0E1117",
        font_color="white", height=350,
        xaxis=dict(tickangle=45),
        title="Statistical Process Control — NC Count"
    )
    st.plotly_chart(fig3, use_container_width=True)

# ════════════════════════════════════════════════════════════
# TAB 2 — CAPA MANAGEMENT
# ════════════════════════════════════════════════════════════
with tab2:
    st.subheader("CAPA Management — 21 CFR Part 820.100")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total CAPAs",    len(capas))
    c2.metric("Overdue",        kpis["overdue_capas"],
              delta="Action required", delta_color="inverse")
    c3.metric("Closure Rate",   f"{kpis['capa_closure_rate_pct']}%")
    c4.metric("Effectiveness",  f"{kpis['capa_effectiveness_pct']}%")

    c1, c2 = st.columns(2)

    with c1:
        # Status donut
        status_counts = capas["status"].value_counts().reset_index()
        status_counts.columns = ["status", "count"]
        sc_map = {
            "Closed":"#2ECC71","In Progress":"#3498DB",
            "Open":"#F1C40F","Overdue":"#E74C3C"
        }
        fig4 = px.pie(
            status_counts, names="status", values="count",
            title="CAPA Status Distribution",
            color="status", color_discrete_map=sc_map, hole=0.4
        )
        fig4.update_layout(
            plot_bgcolor="#1A1A2E", paper_bgcolor="#0E1117",
            font_color="white"
        )
        st.plotly_chart(fig4, use_container_width=True)

    with c2:
        # Closure rate por departamento
        fig5 = px.bar(
            kpi_capa.sort_values("closure_rate"),
            x="closure_rate", y="department", orientation="h",
            color="closure_rate",
            color_continuous_scale="RdYlGn",
            title="CAPA Closure Rate by Department (%)",
            text="closure_rate"
        )
        fig5.update_traces(texttemplate="%{text:.1f}%",
                           textposition="outside")
        fig5.add_vline(x=50, line_dash="dash", line_color="white",
                       annotation_text="Target 50%")
        fig5.update_layout(
            plot_bgcolor="#1A1A2E", paper_bgcolor="#0E1117",
            font_color="white", coloraxis_showscale=False
        )
        st.plotly_chart(fig5, use_container_width=True)

    # CAPA overdue table
    overdue = capas[capas["status"] == "Overdue"][[
        "capa_id","nc_id","capa_type","open_date",
        "due_date","department","owner"
    ]]
    if len(overdue) > 0:
        st.warning(f"🚨 {len(overdue)} CAPAs are OVERDUE — immediate action required")
        st.dataframe(overdue, use_container_width=True)

# ════════════════════════════════════════════════════════════
# TAB 3 — TEST RESULTS
# ════════════════════════════════════════════════════════════
with tab3:
    st.subheader("Device Testing Results — Pass/Fail Analysis")

    c1, c2 = st.columns(2)

    with c1:
        fig6 = px.bar(
            kpi_test.sort_values("pass_rate_pct"),
            x="test_type", y="pass_rate_pct",
            color="pass_rate_pct",
            color_continuous_scale="RdYlGn",
            title="Pass Rate by Test Type (%)",
            text="pass_rate_pct"
        )
        fig6.update_traces(texttemplate="%{text:.1f}%",
                           textposition="outside")
        fig6.add_hline(y=80, line_dash="dash", line_color="white",
                       annotation_text="Target 80%")
        fig6.update_layout(
            plot_bgcolor="#1A1A2E", paper_bgcolor="#0E1117",
            font_color="white", coloraxis_showscale=False,
            xaxis=dict(tickangle=45)
        )
        st.plotly_chart(fig6, use_container_width=True)

    with c2:
        # Distribución pass/fail
        pf_counts = tests["pass_fail"].value_counts().reset_index()
        pf_counts.columns = ["result", "count"]
        fig7 = px.pie(
            pf_counts, names="result", values="count",
            title="Overall Test Pass/Fail Distribution",
            color="result",
            color_discrete_map={"PASS":"#2ECC71","FAIL":"#E74C3C"},
            hole=0.4
        )
        fig7.update_layout(
            plot_bgcolor="#1A1A2E", paper_bgcolor="#0E1117",
            font_color="white"
        )
        st.plotly_chart(fig7, use_container_width=True)

    st.dataframe(
        kpi_test.style
        .background_gradient(subset=["pass_rate_pct"], cmap="RdYlGn")
        .format({"pass_rate_pct": "{:.1f}%",
                 "avg_value": "{:.2f}",
                 "min_value": "{:.2f}",
                 "max_value": "{:.2f}"}),
        use_container_width=True
    )

# ════════════════════════════════════════════════════════════
# TAB 4 — SUPPLIER QUALITY
# ════════════════════════════════════════════════════════════
with tab4:
    st.subheader("Supplier Quality Scorecard")

    kpi_sup = pd.read_csv("data/processed/kpi_supplier_scorecard.csv")

    c1, c2 = st.columns(2)

    with c1:
        fig8 = px.bar(
            kpi_sup.sort_values("score_promedio"),
            x="score_promedio", y="supplier_id",
            orientation="h", color="score_promedio",
            color_continuous_scale="RdYlGn",
            title="Supplier Quality Score (Top 10)",
            text="score_promedio"
        )
        fig8.update_traces(texttemplate="%{text:.1f}",
                           textposition="outside")
        fig8.add_vline(x=75, line_dash="dash", line_color="white",
                       annotation_text="Min threshold 75")
        fig8.update_layout(
            plot_bgcolor="#1A1A2E", paper_bgcolor="#0E1117",
            font_color="white", coloraxis_showscale=False
        )
        st.plotly_chart(fig8, use_container_width=True)

    with c2:
        fig9 = px.scatter(
            kpi_sup,
            x="score_promedio", y="critical_total",
            size="total_audits", color="approval_rate_pct",
            color_continuous_scale="RdYlGn",
            title="Score vs Critical Findings",
            labels={"score_promedio":"Audit Score",
                    "critical_total":"Critical Findings",
                    "approval_rate_pct":"Approval Rate %"},
            hover_name="supplier_id"
        )
        fig9.update_layout(
            plot_bgcolor="#1A1A2E", paper_bgcolor="#0E1117",
            font_color="white"
        )
        st.plotly_chart(fig9, use_container_width=True)

    st.dataframe(
        kpi_sup.style
        .background_gradient(subset=["score_promedio"], cmap="RdYlGn")
        .background_gradient(subset=["critical_total"], cmap="Reds")
        .format({"score_promedio": "{:.1f}",
                 "approval_rate_pct": "{:.1f}%"}),
        use_container_width=True
    )

# ════════════════════════════════════════════════════════════
# TAB 5 — DATA VALIDATION
# ════════════════════════════════════════════════════════════
with tab5:
    st.subheader("Data Quality Validation — ISO 13485 Compliance")

    c1, c2, c3, c4 = st.columns(4)
    passed = (val_results["status"] == "PASS").sum()
    failed = (val_results["status"] == "FAIL").sum()
    critical = ((val_results["status"]=="FAIL") &
                (val_results["critical"]==True)).sum()

    c1.metric("Total Checks",     len(val_results))
    c2.metric("Passed",           passed,
              delta=f"{passed/len(val_results)*100:.1f}%")
    c3.metric("Failed",           failed,
              delta="Requires action", delta_color="inverse")
    c4.metric("Critical Failures", critical,
              delta="Immediate action", delta_color="inverse")

    # DQ Score gauge
    dq = kpis["dq_score_pct"]
    fig10 = go.Figure(go.Indicator(
        mode="gauge+number",
        value=dq,
        title={"text": "Data Quality Score", "font": {"color": "white"}},
        gauge={
            "axis"      : {"range": [0,100], "tickcolor": "white"},
            "bar"       : {"color": "#3498DB"},
            "steps"     : [
                {"range": [0, 60],  "color": "#E74C3C"},
                {"range": [60, 80], "color": "#E67E22"},
                {"range": [80, 100],"color": "#2ECC71"},
            ],
            "threshold" : {
                "line" : {"color":"white","width":4},
                "thickness": 0.75, "value": 85
            }
        },
        number={"suffix": "%", "font": {"color": "white"}}
    ))
    fig10.update_layout(
        paper_bgcolor="#0E1117",
        font_color="white", height=300
    )
    st.plotly_chart(fig10, use_container_width=True)

    # Validation results table
    status_colors = val_results["status"].map(
        {"PASS": "background-color: #1A3A1A",
         "FAIL": "background-color: #3A1A1A"}
    )

    st.dataframe(
        val_results[[
            "check_id","rule","description",
            "status","critical","details"
        ]].style.apply(
            lambda x: [
                "background-color: #1A3A1A" if v == "PASS"
                else "background-color: #3A1A1A"
                for v in x
            ], subset=["status"]
        ),
        use_container_width=True
    )

# ── Footer ────────────────────────────────────────────────────
st.divider()
st.caption(
    "QMS Pipeline: SQL (SQLite) + Python + Great Expectations + Streamlit + Plotly | "
    "ISO 13485 | 21 CFR Part 820 | ISO 14971 FMEA | "
    "Juan David Atará Delgado — 2026"
)