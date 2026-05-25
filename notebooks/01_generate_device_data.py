# ============================================================
# 01_generate_device_data.py
# Generación de dataset QMS — Dispositivos Ortopédicos
# Simulación ISO 13485 / 21 CFR Part 820
# Autor: Juan David Atará Delgado
# Fecha: Mayo 2026
# ============================================================

import pandas as pd
import numpy as np
from faker import Faker
import random
from datetime import datetime, timedelta
import os

fake = Faker()
np.random.seed(42)
random.seed(42)

# ── Parámetros ───────────────────────────────────────────────
N_PRODUCTS       = 50
N_LOTS           = 200
N_NONCONFORMANCES = 300
N_CAPAS          = 180
N_SUPPLIERS      = 25
N_AUDITS         = 80
N_TEST_RESULTS   = 500

# ── Catálogos clínicos ───────────────────────────────────────
product_families = [
    "Total Knee System", "Total Hip System", "Shoulder Implant",
    "Spinal Fixation", "Trauma Plate", "Bone Cement"
]

device_classes = ["Class II", "Class III"]

nc_categories = [
    "Dimensional Out of Spec", "Surface Defect", "Sterility Failure",
    "Labeling Error", "Documentation Gap", "Supplier Deviation",
    "Process Deviation", "Test Failure", "Packaging Defect",
    "Biocompatibility Issue"
]

nc_dispositions = [
    "Use As Is", "Rework", "Scrap", "Return to Supplier", "Pending Review"
]

capa_types = ["Corrective Action", "Preventive Action", "Both"]
capa_status = ["Open", "In Progress", "Closed", "Overdue"]

root_causes = [
    "Equipment Calibration", "Operator Error", "Raw Material Variability",
    "Process Parameter Drift", "Supplier Non-compliance",
    "Design Specification Gap", "Environmental Condition",
    "Software Error", "Documentation Deficiency"
]

suppliers = [f"SUP{str(i).zfill(3)}" for i in range(1, N_SUPPLIERS+1)]
supplier_names = [fake.company() for _ in range(N_SUPPLIERS)]
supplier_map = dict(zip(suppliers, supplier_names))

# ── Tabla 1: Productos ───────────────────────────────────────
print("Generando tabla de productos...")

products = pd.DataFrame({
    "product_id"     : [f"PRD{str(i).zfill(4)}" for i in range(1, N_PRODUCTS+1)],
    "product_name"   : [f"{random.choice(product_families)} {fake.lexify('??-###')}"
                        for _ in range(N_PRODUCTS)],
    "product_family" : [random.choice(product_families) for _ in range(N_PRODUCTS)],
    "device_class"   : np.random.choice(device_classes, N_PRODUCTS, p=[0.6, 0.4]),
    "supplier_id"    : np.random.choice(suppliers, N_PRODUCTS),
    "spec_version"   : [f"v{random.randint(1,5)}.{random.randint(0,9)}"
                        for _ in range(N_PRODUCTS)],
    "approval_date"  : [fake.date_between(start_date="-5y", end_date="-1y")
                        for _ in range(N_PRODUCTS)],
})

# ── Tabla 2: Lotes de producción ─────────────────────────────
print("Generando tabla de lotes...")

def random_date(start_days=-730, end_days=0):
    return datetime.now() + timedelta(days=random.randint(start_days, end_days))

lots = pd.DataFrame({
    "lot_id"         : [f"LOT{str(i).zfill(5)}" for i in range(1, N_LOTS+1)],
    "product_id"     : np.random.choice(products["product_id"], N_LOTS),
    "manufacture_date": [random_date(-730, -30).strftime("%Y-%m-%d")
                         for _ in range(N_LOTS)],
    "expiry_date"    : [random_date(180, 1825).strftime("%Y-%m-%d")
                        for _ in range(N_LOTS)],
    "quantity"       : np.random.randint(50, 500, N_LOTS),
    "manufacturing_site": np.random.choice(
        ["Bogotá Plant", "Warsaw Plant", "Winterthur Plant"], N_LOTS),
    "lot_status"     : np.random.choice(
        ["Released", "Quarantine", "Rejected", "Under Review"],
        N_LOTS, p=[0.75, 0.10, 0.08, 0.07]),
})

# ── Tabla 3: No conformidades ────────────────────────────────
print("Generando tabla de no conformidades...")

nc_dates = [random_date(-730, 0) for _ in range(N_NONCONFORMANCES)]

nonconformances = pd.DataFrame({
    "nc_id"          : [f"NC{str(i).zfill(5)}" for i in range(1, N_NONCONFORMANCES+1)],
    "lot_id"         : np.random.choice(lots["lot_id"], N_NONCONFORMANCES),
    "nc_date"        : [d.strftime("%Y-%m-%d") for d in nc_dates],
    "nc_category"    : np.random.choice(nc_categories, N_NONCONFORMANCES),
    "severity"       : np.random.randint(1, 11, N_NONCONFORMANCES),  # 1-10
    "occurrence"     : np.random.randint(1, 11, N_NONCONFORMANCES),  # 1-10
    "detection"      : np.random.randint(1, 11, N_NONCONFORMANCES),  # 1-10
    "disposition"    : np.random.choice(nc_dispositions, N_NONCONFORMANCES),
    "root_cause"     : np.random.choice(root_causes, N_NONCONFORMANCES),
    "detected_by"    : np.random.choice(
        ["QC Inspection", "Customer Complaint", "Supplier Audit",
         "Internal Audit", "Production"], N_NONCONFORMANCES),
    "capa_required"  : np.random.choice([1, 0], N_NONCONFORMANCES, p=[0.7, 0.3]),
    "reported_by"    : [fake.name() for _ in range(N_NONCONFORMANCES)],
})

# RPN = Severity × Occurrence × Detection
nonconformances["rpn"] = (
    nonconformances["severity"] *
    nonconformances["occurrence"] *
    nonconformances["detection"]
)

# ── Tabla 4: CAPAs ───────────────────────────────────────────
print("Generando tabla de CAPAs...")

nc_with_capa = nonconformances[
    nonconformances["capa_required"] == 1
]["nc_id"].tolist()[:N_CAPAS]

capa_open_dates = [random_date(-600, -10) for _ in range(N_CAPAS)]
capa_due_dates  = [
    d + timedelta(days=random.randint(30, 90))
    for d in capa_open_dates
]
capa_close_dates = []
statuses = []

for i, (open_d, due_d) in enumerate(zip(capa_open_dates, capa_due_dates)):
    status = np.random.choice(capa_status, p=[0.15, 0.30, 0.45, 0.10])
    statuses.append(status)
    if status == "Closed":
        close_d = due_d + timedelta(days=random.randint(-10, 20))
        capa_close_dates.append(close_d.strftime("%Y-%m-%d"))
    else:
        capa_close_dates.append(None)

capas = pd.DataFrame({
    "capa_id"        : [f"CAPA{str(i).zfill(5)}" for i in range(1, N_CAPAS+1)],
    "nc_id"          : nc_with_capa,
    "capa_type"      : np.random.choice(capa_types, N_CAPAS),
    "open_date"      : [d.strftime("%Y-%m-%d") for d in capa_open_dates],
    "due_date"       : [d.strftime("%Y-%m-%d") for d in capa_due_dates],
    "close_date"     : capa_close_dates,
    "status"         : statuses,
    "effectiveness"  : np.random.choice(
        ["Effective", "Partially Effective", "Not Effective", "Pending"],
        N_CAPAS, p=[0.50, 0.20, 0.10, 0.20]),
    "owner"          : [fake.name() for _ in range(N_CAPAS)],
    "department"     : np.random.choice(
        ["Quality", "Manufacturing", "Engineering",
         "Supplier Quality", "Regulatory"], N_CAPAS),
})

# Días para cerrar
capas["days_to_close"] = capas.apply(
    lambda r: (pd.to_datetime(r["close_date"]) - pd.to_datetime(r["open_date"])).days
    if r["close_date"] else None, axis=1
)

# ── Tabla 5: Auditorías de proveedores ───────────────────────
print("Generando tabla de auditorías...")

audits = pd.DataFrame({
    "audit_id"       : [f"AUD{str(i).zfill(4)}" for i in range(1, N_AUDITS+1)],
    "supplier_id"    : np.random.choice(suppliers, N_AUDITS),
    "audit_date"     : [fake.date_between(start_date="-2y", end_date="today")
                        for _ in range(N_AUDITS)],
    "audit_type"     : np.random.choice(
        ["Routine", "For Cause", "Qualification", "Re-audit"], N_AUDITS),
    "score"          : np.random.randint(50, 101, N_AUDITS),
    "critical_findings": np.random.randint(0, 6, N_AUDITS),
    "major_findings" : np.random.randint(0, 10, N_AUDITS),
    "minor_findings" : np.random.randint(0, 15, N_AUDITS),
    "result"         : np.random.choice(
        ["Approved", "Conditional", "Rejected"], N_AUDITS, p=[0.65, 0.25, 0.10]),
    "next_audit_due" : [fake.date_between(start_date="today", end_date="+2y")
                        for _ in range(N_AUDITS)],
})

# ── Tabla 6: Resultados de pruebas ───────────────────────────
print("Generando tabla de resultados de pruebas...")

test_types = [
    "Dimensional Inspection", "Tensile Strength", "Fatigue Test",
    "Biocompatibility", "Sterility", "Packaging Integrity",
    "Hardness Test", "Surface Roughness", "Coating Adhesion"
]

test_results = pd.DataFrame({
    "test_id"        : [f"TST{str(i).zfill(6)}" for i in range(1, N_TEST_RESULTS+1)],
    "lot_id"         : np.random.choice(lots["lot_id"], N_TEST_RESULTS),
    "test_type"      : np.random.choice(test_types, N_TEST_RESULTS),
    "test_date"      : [fake.date_between(start_date="-2y", end_date="today")
                        for _ in range(N_TEST_RESULTS)],
    "result_value"   : np.round(np.random.uniform(50, 150, N_TEST_RESULTS), 3),
    "spec_min"       : [75.0] * N_TEST_RESULTS,
    "spec_max"       : [125.0] * N_TEST_RESULTS,
    "unit"           : np.random.choice(["MPa", "N", "µm", "CFU/device", "%"],
                                        N_TEST_RESULTS),
    "equipment_id"   : [f"EQP{str(random.randint(1,20)).zfill(3)}"
                        for _ in range(N_TEST_RESULTS)],
    "operator"       : [fake.name() for _ in range(N_TEST_RESULTS)],
})

test_results["pass_fail"] = np.where(
    (test_results["result_value"] >= test_results["spec_min"]) &
    (test_results["result_value"] <= test_results["spec_max"]),
    "PASS", "FAIL"
)

# ── Guardar CSVs ─────────────────────────────────────────────
os.makedirs("data/raw", exist_ok=True)

products.to_csv("data/raw/products.csv",             index=False)
lots.to_csv("data/raw/lots.csv",                     index=False)
nonconformances.to_csv("data/raw/nonconformances.csv", index=False)
capas.to_csv("data/raw/capas.csv",                   index=False)
audits.to_csv("data/raw/supplier_audits.csv",        index=False)
test_results.to_csv("data/raw/test_results.csv",     index=False)

print("\n✅ Dataset QMS generado:")
print(f"   Productos:        {len(products):,}")
print(f"   Lotes:            {len(lots):,}")
print(f"   No conformidades: {len(nonconformances):,}")
print(f"   CAPAs:            {len(capas):,}")
print(f"   Auditorías:       {len(audits):,}")
print(f"   Test results:     {len(test_results):,}")
print(f"\n   RPN promedio:     {nonconformances['rpn'].mean():.1f}")
print(f"   RPN máximo:       {nonconformances['rpn'].max()}")
print(f"   CAPAs overdue:    {(capas['status']=='Overdue').sum()}")
print(f"   Test pass rate:   {(test_results['pass_fail']=='PASS').mean()*100:.1f}%")
print(f"\n   Guardado en data/raw/")