# ============================================================
# 02_create_database.py
# Base de datos SQLite — QMS ISO 13485 / 21 CFR Part 820
# Autor: Juan David Atará Delgado
# Fecha: Mayo 2026
# ============================================================

import pandas as pd
import sqlite3
import os

print("=== QMS DATABASE SETUP — ISO 13485 ===\n")

# ── Cargar CSVs ──────────────────────────────────────────────
products        = pd.read_csv("data/raw/products.csv")
lots            = pd.read_csv("data/raw/lots.csv")
nonconformances = pd.read_csv("data/raw/nonconformances.csv")
capas           = pd.read_csv("data/raw/capas.csv")
audits          = pd.read_csv("data/raw/supplier_audits.csv")
test_results    = pd.read_csv("data/raw/test_results.csv")

# ── Crear base de datos ──────────────────────────────────────
os.makedirs("data/processed", exist_ok=True)
conn = sqlite3.connect("data/processed/qms_database.sqlite")

# ── Cargar tablas ────────────────────────────────────────────
print("Cargando tablas en SQLite...")
products.to_sql("products",         conn, if_exists="replace", index=False)
lots.to_sql("lots",                 conn, if_exists="replace", index=False)
nonconformances.to_sql("nonconformances", conn, if_exists="replace", index=False)
capas.to_sql("capas",               conn, if_exists="replace", index=False)
audits.to_sql("supplier_audits",    conn, if_exists="replace", index=False)
test_results.to_sql("test_results", conn, if_exists="replace", index=False)

# ── Índices para performance ─────────────────────────────────
cursor = conn.cursor()
cursor.executescript("""
    CREATE INDEX IF NOT EXISTS idx_nc_lot      ON nonconformances(lot_id);
    CREATE INDEX IF NOT EXISTS idx_nc_date     ON nonconformances(nc_date);
    CREATE INDEX IF NOT EXISTS idx_nc_category ON nonconformances(nc_category);
    CREATE INDEX IF NOT EXISTS idx_capa_nc     ON capas(nc_id);
    CREATE INDEX IF NOT EXISTS idx_capa_status ON capas(status);
    CREATE INDEX IF NOT EXISTS idx_test_lot    ON test_results(lot_id);
    CREATE INDEX IF NOT EXISTS idx_audit_sup   ON supplier_audits(supplier_id);
""")
print("✅ Índices creados\n")

# ── Query 1: NC por categoría con RPN promedio ───────────────
q1 = pd.read_sql("""
    SELECT
        nc_category,
        COUNT(*)                    AS total_ncs,
        ROUND(AVG(rpn), 1)          AS rpn_promedio,
        MAX(rpn)                    AS rpn_maximo,
        SUM(capa_required)          AS capas_requeridas,
        ROUND(SUM(capa_required) * 100.0 / COUNT(*), 1) AS pct_capa
    FROM nonconformances
    GROUP BY nc_category
    ORDER BY rpn_promedio DESC
""", conn)

print("=== NCs por Categoría (ordenado por RPN) ===")
print(q1.to_string(index=False))
q1.to_csv("data/processed/kpi_nc_categoria.csv", index=False)

# ── Query 2: CAPA performance ────────────────────────────────
q2 = pd.read_sql("""
    SELECT
        status,
        COUNT(*)                            AS total,
        ROUND(AVG(days_to_close), 1)        AS dias_promedio_cierre,
        SUM(CASE WHEN effectiveness = 'Effective'
            THEN 1 ELSE 0 END)              AS efectivas,
        ROUND(AVG(CASE WHEN days_to_close IS NOT NULL
            THEN days_to_close END), 1)     AS dias_reales_cierre
    FROM capas
    GROUP BY status
    ORDER BY total DESC
""", conn)

print("\n=== CAPA Performance ===")
print(q2.to_string(index=False))
q2.to_csv("data/processed/kpi_capa_performance.csv", index=False)

# ── Query 3: Supplier quality scorecard ──────────────────────
q3 = pd.read_sql("""
    SELECT
        sa.supplier_id,
        COUNT(sa.audit_id)              AS total_audits,
        ROUND(AVG(sa.score), 1)         AS score_promedio,
        SUM(sa.critical_findings)       AS critical_total,
        SUM(sa.major_findings)          AS major_total,
        SUM(CASE WHEN sa.result = 'Rejected'
            THEN 1 ELSE 0 END)          AS rechazados,
        ROUND(SUM(CASE WHEN sa.result = 'Approved'
            THEN 1 ELSE 0 END) * 100.0
            / COUNT(*), 1)              AS approval_rate_pct
    FROM supplier_audits sa
    GROUP BY sa.supplier_id
    HAVING total_audits >= 2
    ORDER BY score_promedio DESC
    LIMIT 10
""", conn)

print("\n=== Top 10 Suppliers por Score ===")
print(q3.to_string(index=False))
q3.to_csv("data/processed/kpi_supplier_scorecard.csv", index=False)

# ── Query 4: Test pass/fail por tipo ─────────────────────────
q4 = pd.read_sql("""
    SELECT
        test_type,
        COUNT(*)                                    AS total_tests,
        SUM(CASE WHEN pass_fail = 'PASS'
            THEN 1 ELSE 0 END)                      AS passed,
        SUM(CASE WHEN pass_fail = 'FAIL'
            THEN 1 ELSE 0 END)                      AS failed,
        ROUND(SUM(CASE WHEN pass_fail = 'PASS'
            THEN 1 ELSE 0 END) * 100.0
            / COUNT(*), 1)                          AS pass_rate_pct,
        ROUND(AVG(result_value), 2)                 AS avg_value,
        ROUND(MIN(result_value), 2)                 AS min_value,
        ROUND(MAX(result_value), 2)                 AS max_value
    FROM test_results
    GROUP BY test_type
    ORDER BY pass_rate_pct ASC
""", conn)

print("\n=== Test Results por Tipo ===")
print(q4.to_string(index=False))
q4.to_csv("data/processed/kpi_test_results.csv", index=False)

# ── Query 5: Tendencia mensual de NCs ────────────────────────
q5 = pd.read_sql("""
    SELECT
        SUBSTR(nc_date, 1, 7)           AS mes,
        COUNT(*)                        AS total_ncs,
        ROUND(AVG(rpn), 1)              AS rpn_promedio,
        SUM(capa_required)              AS capas_abiertas,
        SUM(CASE WHEN severity >= 8
            THEN 1 ELSE 0 END)          AS ncs_criticas
    FROM nonconformances
    GROUP BY SUBSTR(nc_date, 1, 7)
    ORDER BY mes
""", conn)

q5.to_csv("data/processed/kpi_tendencia_nc.csv", index=False)
print(f"\n✅ Tendencia mensual: {len(q5)} meses de datos")

# ── Query 6: Dispositivos de alto riesgo ─────────────────────
q6 = pd.read_sql("""
    SELECT
        p.product_family,
        p.device_class,
        COUNT(DISTINCT n.nc_id)         AS total_ncs,
        ROUND(AVG(n.rpn), 1)            AS rpn_promedio,
        MAX(n.rpn)                      AS rpn_maximo,
        SUM(CASE WHEN n.severity >= 8
            THEN 1 ELSE 0 END)          AS ncs_criticas,
        ROUND(SUM(n.capa_required) * 100.0
            / COUNT(*), 1)              AS pct_capa_required
    FROM nonconformances n
    JOIN lots l         ON n.lot_id = l.lot_id
    JOIN products p     ON l.product_id = p.product_id
    GROUP BY p.product_family, p.device_class
    ORDER BY rpn_promedio DESC
""", conn)

print("\n=== Risk Profile por Familia de Producto ===")
print(q6.to_string(index=False))
q6.to_csv("data/processed/kpi_product_risk.csv", index=False)

conn.close()
print("\n✅ Base de datos QMS creada: data/processed/qms_database.sqlite")
print("✅ Todos los KPIs guardados en data/processed/")