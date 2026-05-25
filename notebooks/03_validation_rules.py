# ============================================================
# 03_validation_rules.py
# Data Quality Validation — Great Expectations
# ISO 13485 / 21 CFR Part 820 Rules
# Autor: Juan David Atará Delgado
# Fecha: Mayo 2026
# ============================================================

import pandas as pd
import sqlite3
import json
import os
from datetime import datetime

print("=== DATA QUALITY VALIDATION — ISO 13485 ===\n")

conn = sqlite3.connect("data/processed/qms_database.sqlite")

# ── Cargar datos ─────────────────────────────────────────────
nonconformances = pd.read_sql("SELECT * FROM nonconformances", conn)
capas           = pd.read_sql("SELECT * FROM capas",           conn)
test_results    = pd.read_sql("SELECT * FROM test_results",    conn)
lots            = pd.read_sql("SELECT * FROM lots",            conn)
products        = pd.read_sql("SELECT * FROM products",        conn)
audits          = pd.read_sql("SELECT * FROM supplier_audits", conn)
conn.close()

# ── Framework de validación manual ───────────────────────────
# (compatible con cualquier versión de great_expectations)
validation_results = []
total_checks = 0
total_passed = 0

def check(name, rule_description, passed, details="", critical=False):
    global total_checks, total_passed
    total_checks += 1
    status = "PASS" if passed else "FAIL"
    if passed:
        total_passed += 1
    validation_results.append({
        "check_id"        : f"CHK{str(total_checks).zfill(3)}",
        "rule"            : name,
        "description"     : rule_description,
        "status"          : status,
        "critical"        : critical,
        "details"         : details,
        "standard"        : "ISO 13485 / 21 CFR Part 820"
    })
    icon = "✅" if passed else ("🚨" if critical else "⚠️")
    print(f"{icon} [{status}] {name}")
    if not passed:
        print(f"      → {details}")

# ════════════════════════════════════════════════════════════
# BLOQUE 1 — COMPLETITUD DE DATOS
# ════════════════════════════════════════════════════════════
print("\n── BLOQUE 1: Completitud de Datos ──────────────────")

# CHK001
nulls = nonconformances["nc_id"].isnull().sum()
check("NC001 — NC ID completeness",
      "Every nonconformance record must have a unique NC ID",
      nulls == 0,
      f"{nulls} records missing NC ID", critical=True)

# CHK002
nulls = nonconformances["nc_date"].isnull().sum()
check("NC002 — NC Date completeness",
      "All NCs must have a recorded detection date",
      nulls == 0,
      f"{nulls} records missing date", critical=True)

# CHK003
nulls = nonconformances["nc_category"].isnull().sum()
check("NC003 — NC Category completeness",
      "All NCs must be categorized per QMS taxonomy",
      nulls == 0,
      f"{nulls} uncategorized NCs")

# CHK004
nulls = capas["capa_id"].isnull().sum()
check("CAPA001 — CAPA ID completeness",
      "Every CAPA must have a unique identifier",
      nulls == 0,
      f"{nulls} CAPAs missing ID", critical=True)

# CHK005
nulls = capas["owner"].isnull().sum()
check("CAPA002 — CAPA Owner assignment",
      "Every CAPA must be assigned to a responsible owner",
      nulls == 0,
      f"{nulls} CAPAs without owner", critical=True)

# ════════════════════════════════════════════════════════════
# BLOQUE 2 — VALIDEZ DE RANGOS (ISO 14971 Risk)
# ════════════════════════════════════════════════════════════
print("\n── BLOQUE 2: Validez de Rangos ─────────────────────")

# CHK006 — Severity 1-10
invalid = ((nonconformances["severity"] < 1) |
           (nonconformances["severity"] > 10)).sum()
check("RISK001 — Severity range",
      "Severity scores must be between 1 and 10 (ISO 14971)",
      invalid == 0,
      f"{invalid} records out of range [1-10]", critical=True)

# CHK007 — Occurrence 1-10
invalid = ((nonconformances["occurrence"] < 1) |
           (nonconformances["occurrence"] > 10)).sum()
check("RISK002 — Occurrence range",
      "Occurrence scores must be between 1 and 10 (FMEA standard)",
      invalid == 0,
      f"{invalid} records out of range [1-10]", critical=True)

# CHK008 — Detection 1-10
invalid = ((nonconformances["detection"] < 1) |
           (nonconformances["detection"] > 10)).sum()
check("RISK003 — Detection range",
      "Detection scores must be between 1 and 10 (FMEA standard)",
      invalid == 0,
      f"{invalid} records out of range [1-10]", critical=True)

# CHK009 — RPN calculation
nonconformances["rpn_check"] = (
    nonconformances["severity"] *
    nonconformances["occurrence"] *
    nonconformances["detection"]
)
rpn_mismatch = (nonconformances["rpn"] != nonconformances["rpn_check"]).sum()
check("RISK004 — RPN calculation integrity",
      "RPN must equal Severity × Occurrence × Detection",
      rpn_mismatch == 0,
      f"{rpn_mismatch} RPN values incorrectly calculated", critical=True)

# CHK010 — High RPN must have CAPA
high_rpn = nonconformances[nonconformances["rpn"] >= 200]
high_rpn_no_capa = (high_rpn["capa_required"] == 0).sum()
check("RISK005 — High RPN CAPA requirement",
      "All NCs with RPN ≥ 200 must require a CAPA (ISO 14971)",
      high_rpn_no_capa == 0,
      f"{high_rpn_no_capa} high-RPN NCs without CAPA requirement",
      critical=True)

# ════════════════════════════════════════════════════════════
# BLOQUE 3 — INTEGRIDAD REFERENCIAL
# ════════════════════════════════════════════════════════════
print("\n── BLOQUE 3: Integridad Referencial ────────────────")

# CHK011 — CAPA → NC linkage
valid_nc_ids = set(nonconformances["nc_id"])
capa_nc_ids  = set(capas["nc_id"])
orphan_capas = capa_nc_ids - valid_nc_ids
check("RI001 — CAPA-NC referential integrity",
      "Every CAPA must reference a valid NC record",
      len(orphan_capas) == 0,
      f"{len(orphan_capas)} CAPAs reference non-existent NCs",
      critical=True)

# CHK012 — Test results → Lot linkage
valid_lot_ids  = set(lots["lot_id"])
test_lot_ids   = set(test_results["lot_id"])
orphan_tests   = test_lot_ids - valid_lot_ids
check("RI002 — Test-Lot referential integrity",
      "All test results must reference a valid production lot",
      len(orphan_tests) == 0,
      f"{len(orphan_tests)} test results reference invalid lots",
      critical=True)

# CHK013 — NC → Lot linkage
nc_lot_ids   = set(nonconformances["lot_id"])
orphan_ncs   = nc_lot_ids - valid_lot_ids
check("RI003 — NC-Lot referential integrity",
      "All NCs must reference a valid production lot",
      len(orphan_ncs) == 0,
      f"{len(orphan_ncs)} NCs reference invalid lots",
      critical=True)

# ════════════════════════════════════════════════════════════
# BLOQUE 4 — REGLAS DE NEGOCIO CLÍNICAS (GCP/GMP)
# ════════════════════════════════════════════════════════════
print("\n── BLOQUE 4: Reglas de Negocio Clínicas ────────────")

# CHK014 — Sterility NCs deben tener CAPA siempre
sterility_ncs = nonconformances[
    nonconformances["nc_category"] == "Sterility Failure"]
sterility_no_capa = (sterility_ncs["capa_required"] == 0).sum()
check("GMP001 — Sterility CAPA mandatory",
      "100% of Sterility Failures must have CAPA (21 CFR 820.100)",
      sterility_no_capa == 0,
      f"{sterility_no_capa} sterility failures without CAPA",
      critical=True)

# CHK015 — Biocompatibility NCs críticos
biocompat_ncs = nonconformances[
    nonconformances["nc_category"] == "Biocompatibility Issue"]
biocompat_no_capa = (biocompat_ncs["capa_required"] == 0).sum()
check("GMP002 — Biocompatibility CAPA mandatory",
      "Biocompatibility issues must always require CAPA (ISO 10993)",
      biocompat_no_capa == 0,
      f"{biocompat_no_capa} biocompatibility issues without CAPA")

# CHK016 — CAPAs overdue
overdue_capas = (capas["status"] == "Overdue").sum()
overdue_pct   = overdue_capas / len(capas) * 100
check("CAPA003 — CAPA overdue rate",
      "Overdue CAPAs must be < 10% of total open CAPAs",
      overdue_pct < 10,
      f"{overdue_capas} CAPAs overdue ({overdue_pct:.1f}% of total)")

# CHK017 — CAPA closure time
closed_capas    = capas[capas["status"] == "Closed"]
late_closure    = (closed_capas["days_to_close"] > 90).sum()
late_closure_pct = late_closure / len(closed_capas) * 100
check("CAPA004 — CAPA closure time",
      "Closed CAPAs should be resolved within 90 days",
      late_closure_pct < 20,
      f"{late_closure} CAPAs closed after 90 days ({late_closure_pct:.1f}%)")

# CHK018 — Test specs definidas
missing_specs = ((test_results["spec_min"].isnull()) |
                 (test_results["spec_max"].isnull())).sum()
check("TEST001 — Test specifications completeness",
      "All test results must have defined acceptance criteria",
      missing_specs == 0,
      f"{missing_specs} tests without acceptance criteria",
      critical=True)

# CHK019 — Pass/Fail consistencia
test_results["pf_check"] = test_results.apply(
    lambda r: "PASS" if r["spec_min"] <= r["result_value"] <= r["spec_max"]
    else "FAIL", axis=1)
pf_mismatch = (test_results["pass_fail"] != test_results["pf_check"]).sum()
check("TEST002 — Pass/Fail calculation integrity",
      "Pass/Fail status must be consistent with spec limits",
      pf_mismatch == 0,
      f"{pf_mismatch} incorrect Pass/Fail assignments",
      critical=True)

# CHK020 — Supplier audit scores
invalid_scores = ((audits["score"] < 0) |
                  (audits["score"] > 100)).sum()
check("SUP001 — Supplier audit score range",
      "Supplier audit scores must be between 0 and 100",
      invalid_scores == 0,
      f"{invalid_scores} invalid audit scores")

# ── Resultados finales ───────────────────────────────────────
results_df = pd.DataFrame(validation_results)
results_df.to_csv("data/processed/validation_results.csv", index=False)

passed   = (results_df["status"] == "PASS").sum()
failed   = (results_df["status"] == "FAIL").sum()
critical_fails = ((results_df["status"] == "FAIL") &
                  (results_df["critical"] == True)).sum()

dq_score = round(passed / total_checks * 100, 1)

print(f"""
╔══════════════════════════════════════════╗
║     DATA QUALITY VALIDATION SUMMARY      ║
╠══════════════════════════════════════════╣
║  Total checks run:    {total_checks:<20}║
║  Passed:              {passed:<20}║
║  Failed:              {failed:<20}║
║  Critical failures:   {critical_fails:<20}║
║  Data Quality Score:  {str(dq_score)+'%':<20}║
╚══════════════════════════════════════════╝
""")

# Guardar resumen
summary = {
    "timestamp"        : datetime.now().isoformat(),
    "total_checks"     : int(total_checks),
    "passed"           : int(passed),
    "failed"           : int(failed),
    "critical_failures": int(critical_fails),
    "dq_score"         : float(dq_score),
    "standard"         : "ISO 13485 / 21 CFR Part 820"
}

with open("data/processed/validation_summary.json", "w") as f:
    json.dump(summary, f, indent=2)

print("✅ Resultados guardados en data/processed/")