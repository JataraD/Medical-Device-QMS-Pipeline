# ============================================================
# 04_capa_analysis.py
# CAPA Analysis + FMEA Risk Matrix + Quality KPIs
# ISO 13485 / ISO 14971 / 21 CFR Part 820
# Autor: Juan David Atará Delgado
# Fecha: Mayo 2026
# ============================================================

import pandas as pd
import numpy as np
import sqlite3
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap
import os

print("=== CAPA ANALYSIS + FMEA RISK MATRIX ===\n")

os.makedirs("data/processed", exist_ok=True)
os.makedirs("assets", exist_ok=True)

conn = sqlite3.connect("data/processed/qms_database.sqlite")
nonconformances = pd.read_sql("SELECT * FROM nonconformances", conn)
capas           = pd.read_sql("SELECT * FROM capas",           conn)
test_results    = pd.read_sql("SELECT * FROM test_results",    conn)
lots            = pd.read_sql("SELECT * FROM lots",            conn)
products        = pd.read_sql("SELECT * FROM products",        conn)
conn.close()

# ════════════════════════════════════════════════════════════
# 1. FMEA RISK MATRIX
# ════════════════════════════════════════════════════════════
print("── 1. FMEA Risk Matrix ─────────────────────────────")

# Clasificación de riesgo por RPN
def classify_risk(rpn):
    if rpn >= 500:   return "Critical"
    elif rpn >= 200: return "High"
    elif rpn >= 100: return "Medium"
    else:            return "Low"

nonconformances["risk_level"] = nonconformances["rpn"].apply(classify_risk)

risk_summary = nonconformances.groupby(
    ["nc_category", "risk_level"]
).size().reset_index(name="count")

risk_pivot = risk_summary.pivot(
    index="nc_category",
    columns="risk_level",
    values="count"
).fillna(0).astype(int)

for col in ["Critical", "High", "Medium", "Low"]:
    if col not in risk_pivot.columns:
        risk_pivot[col] = 0

risk_pivot = risk_pivot[["Critical", "High", "Medium", "Low"]]
risk_pivot["Total"] = risk_pivot.sum(axis=1)
risk_pivot["RPN_avg"] = nonconformances.groupby("nc_category")["rpn"].mean().round(1)
risk_pivot = risk_pivot.sort_values("RPN_avg", ascending=False)

print("\nFMEA Risk Classification by NC Category:")
print(risk_pivot.to_string())
risk_pivot.to_csv("data/processed/fmea_risk_matrix.csv")

# ── Visualización Risk Matrix ────────────────────────────────
fig, axes = plt.subplots(1, 2, figsize=(16, 7))
fig.patch.set_facecolor("#0E1117")

# Plot 1 — Stacked bar por categoría
colors = {"Critical": "#E74C3C", "High": "#E67E22",
          "Medium": "#F1C40F", "Low": "#2ECC71"}

bottom = np.zeros(len(risk_pivot))
for level in ["Critical", "High", "Medium", "Low"]:
    axes[0].bar(
        range(len(risk_pivot)),
        risk_pivot[level],
        bottom=bottom,
        color=colors[level],
        label=level,
        alpha=0.9
    )
    bottom += risk_pivot[level].values

axes[0].set_xticks(range(len(risk_pivot)))
axes[0].set_xticklabels(
    risk_pivot.index, rotation=45, ha="right", fontsize=9, color="white"
)
axes[0].set_facecolor("#1A1A2E")
axes[0].tick_params(colors="white")
axes[0].set_title("FMEA Risk Distribution by NC Category",
                   color="white", fontsize=12, fontweight="bold")
axes[0].set_ylabel("Count", color="white")
axes[0].legend(loc="upper right", facecolor="#1A1A2E",
               labelcolor="white", fontsize=9)
axes[0].spines[["top","right","left","bottom"]].set_color("#333")

# Plot 2 — Heatmap Severity vs Occurrence
sev_bins = pd.cut(nonconformances["severity"],
                  bins=[0,3,6,8,10],
                  labels=["Low\n(1-3)","Medium\n(4-6)","High\n(7-8)","Critical\n(9-10)"])
occ_bins = pd.cut(nonconformances["occurrence"],
                  bins=[0,3,6,8,10],
                  labels=["Rare","Occasional","Frequent","Very Frequent"])

heatmap_data = pd.crosstab(sev_bins, occ_bins)

colors_hm = ["#2ECC71", "#F1C40F", "#E67E22", "#E74C3C"]
cmap = LinearSegmentedColormap.from_list("risk", colors_hm)

im = axes[1].imshow(heatmap_data.values, cmap=cmap, aspect="auto")
axes[1].set_xticks(range(len(heatmap_data.columns)))
axes[1].set_yticks(range(len(heatmap_data.index)))
axes[1].set_xticklabels(heatmap_data.columns, color="white", fontsize=9)
axes[1].set_yticklabels(heatmap_data.index, color="white", fontsize=9)
axes[1].set_title("Risk Heatmap — Severity vs Occurrence",
                   color="white", fontsize=12, fontweight="bold")
axes[1].set_xlabel("Occurrence", color="white")
axes[1].set_ylabel("Severity", color="white")
axes[1].set_facecolor("#1A1A2E")

for i in range(len(heatmap_data.index)):
    for j in range(len(heatmap_data.columns)):
        axes[1].text(j, i, str(heatmap_data.values[i, j]),
                    ha="center", va="center",
                    color="white", fontweight="bold", fontsize=11)

plt.colorbar(im, ax=axes[1]).ax.yaxis.set_tick_params(color="white")
plt.tight_layout()
plt.savefig("assets/01_fmea_risk_matrix.png", dpi=150,
            bbox_inches="tight", facecolor="#0E1117")
plt.close()
print("✅ FMEA Risk Matrix guardada")

# ════════════════════════════════════════════════════════════
# 2. CAPA PERFORMANCE ANALYSIS
# ════════════════════════════════════════════════════════════
print("\n── 2. CAPA Performance Analysis ────────────────────")

capa_kpis = {
    "Total CAPAs"             : len(capas),
    "Closed on time (≤90d)"   : int((capas["days_to_close"] <= 90).sum()),
    "Overdue"                 : int((capas["status"] == "Overdue").sum()),
    "Effectiveness rate"      : f"{(capas['effectiveness']=='Effective').sum()/len(capas)*100:.1f}%",
    "Avg days to close"       : f"{capas['days_to_close'].mean():.1f} days",
    "Open > 60 days"          : int((capas[capas['status']=='Open']['days_to_close'].isna()).sum()),
}

print("\nCAPA KPIs:")
for k, v in capa_kpis.items():
    print(f"  {k:<30}: {v}")

# CAPA por departamento
dept_analysis = capas.groupby("department").agg(
    total        = ("capa_id", "count"),
    closed       = ("status", lambda x: (x == "Closed").sum()),
    overdue      = ("status", lambda x: (x == "Overdue").sum()),
    avg_days     = ("days_to_close", "mean"),
    effective    = ("effectiveness", lambda x: (x == "Effective").sum())
).round(1).reset_index()

dept_analysis["closure_rate"] = (
    dept_analysis["closed"] / dept_analysis["total"] * 100
).round(1)

print("\nCAPA Performance by Department:")
print(dept_analysis.to_string(index=False))
dept_analysis.to_csv("data/processed/capa_dept_analysis.csv", index=False)

# ── Visualización CAPA ───────────────────────────────────────
fig, axes = plt.subplots(1, 2, figsize=(14, 6))
fig.patch.set_facecolor("#0E1117")

# Plot 1 — Status donut
status_counts = capas["status"].value_counts()
status_colors = {
    "Closed": "#2ECC71", "In Progress": "#3498DB",
    "Open": "#F1C40F",   "Overdue": "#E74C3C"
}
colors_pie = [status_colors.get(s, "#888") for s in status_counts.index]

wedges, texts, autotexts = axes[0].pie(
    status_counts.values,
    labels=status_counts.index,
    colors=colors_pie,
    autopct="%1.1f%%",
    startangle=90,
    pctdistance=0.75,
    wedgeprops=dict(width=0.5)
)
for text in texts + autotexts:
    text.set_color("white")
axes[0].set_title("CAPA Status Distribution",
                   color="white", fontsize=12, fontweight="bold")
axes[0].set_facecolor("#1A1A2E")

# Plot 2 — Closure rate por departamento
axes[1].barh(
    dept_analysis["department"],
    dept_analysis["closure_rate"],
    color=["#2ECC71" if r >= 50 else "#E74C3C"
           for r in dept_analysis["closure_rate"]],
    alpha=0.9
)
axes[1].axvline(x=50, color="white", linestyle="--", alpha=0.5, linewidth=1)
axes[1].set_xlabel("Closure Rate (%)", color="white")
axes[1].set_title("CAPA Closure Rate by Department",
                   color="white", fontsize=12, fontweight="bold")
axes[1].set_facecolor("#1A1A2E")
axes[1].tick_params(colors="white")
axes[1].spines[["top","right","left","bottom"]].set_color("#333")

plt.tight_layout()
plt.savefig("assets/02_capa_performance.png", dpi=150,
            bbox_inches="tight", facecolor="#0E1117")
plt.close()
print("✅ CAPA Performance chart guardado")

# ════════════════════════════════════════════════════════════
# 3. TENDENCIA NC + SPC (Statistical Process Control)
# ════════════════════════════════════════════════════════════
print("\n── 3. NC Trend + SPC Analysis ──────────────────────")

tendencia = pd.read_csv("data/processed/kpi_tendencia_nc.csv")

# Control limits (SPC)
mean_nc    = tendencia["total_ncs"].mean()
std_nc     = tendencia["total_ncs"].std()
ucl        = mean_nc + 3 * std_nc   # Upper Control Limit
lcl        = max(0, mean_nc - 3 * std_nc)  # Lower Control Limit

out_of_control = tendencia[
    (tendencia["total_ncs"] > ucl) |
    (tendencia["total_ncs"] < lcl)
]

print(f"\nSPC Control Chart:")
print(f"  Mean (CL):  {mean_nc:.1f} NCs/month")
print(f"  UCL (+3σ):  {ucl:.1f}")
print(f"  LCL (-3σ):  {lcl:.1f}")
print(f"  Out of control points: {len(out_of_control)}")

fig, ax = plt.subplots(figsize=(14, 5))
fig.patch.set_facecolor("#0E1117")
ax.set_facecolor("#1A1A2E")

ax.plot(tendencia["mes"], tendencia["total_ncs"],
        color="#3498DB", linewidth=2, marker="o", markersize=5, label="NCs/month")
ax.axhline(y=mean_nc, color="#2ECC71", linestyle="-",
           linewidth=1.5, label=f"Mean ({mean_nc:.1f})")
ax.axhline(y=ucl, color="#E74C3C", linestyle="--",
           linewidth=1.5, label=f"UCL ({ucl:.1f})")
ax.axhline(y=lcl, color="#E74C3C", linestyle="--",
           linewidth=1.5, label=f"LCL ({lcl:.1f})")
ax.fill_between(tendencia["mes"], lcl, ucl, alpha=0.1, color="#2ECC71")

if len(out_of_control) > 0:
    ax.scatter(out_of_control["mes"], out_of_control["total_ncs"],
               color="#E74C3C", s=100, zorder=5, label="Out of Control")

ax.set_xticklabels(tendencia["mes"], rotation=45, ha="right",
                    fontsize=8, color="white")
ax.tick_params(colors="white")
ax.set_title("SPC Control Chart — Monthly NC Trend",
              color="white", fontsize=12, fontweight="bold")
ax.set_ylabel("NC Count", color="white")
ax.legend(facecolor="#1A1A2E", labelcolor="white", fontsize=9)
ax.spines[["top","right","left","bottom"]].set_color("#333")

plt.tight_layout()
plt.savefig("assets/03_spc_control_chart.png", dpi=150,
            bbox_inches="tight", facecolor="#0E1117")
plt.close()
print("✅ SPC Control Chart guardado")

# ════════════════════════════════════════════════════════════
# 4. KPI RESUMEN FINAL
# ════════════════════════════════════════════════════════════
print("\n── 4. Quality KPI Summary ──────────────────────────")

import json
with open("data/processed/validation_summary.json") as f:
    val_summary = json.load(f)

final_kpis = {
    "total_ncs"              : len(nonconformances),
    "critical_ncs"           : int((nonconformances["risk_level"]=="Critical").sum()),
    "high_rpn_ncs"           : int((nonconformances["rpn"] >= 200).sum()),
    "avg_rpn"                : round(nonconformances["rpn"].mean(), 1),
    "max_rpn"                : int(nonconformances["rpn"].max()),
    "total_capas"            : len(capas),
    "capa_closure_rate_pct"  : round((capas["status"]=="Closed").sum()/len(capas)*100, 1),
    "capa_effectiveness_pct" : round((capas["effectiveness"]=="Effective").sum()/len(capas)*100, 1),
    "overdue_capas"          : int((capas["status"]=="Overdue").sum()),
    "test_pass_rate_pct"     : round((test_results["pass_fail"]=="PASS").sum()/len(test_results)*100, 1),
    "dq_score_pct"           : val_summary["dq_score"],
    "critical_findings"      : val_summary["critical_failures"],
}

with open("data/processed/final_kpis.json", "w") as f:
    json.dump(final_kpis, f, indent=2)

print("\nFinal Quality KPIs:")
for k, v in final_kpis.items():
    print(f"  {k:<30}: {v}")

print("\n✅ Análisis CAPA + FMEA completado")
print("✅ Figuras guardadas en assets/")
print("✅ KPIs guardados en data/processed/final_kpis.json")