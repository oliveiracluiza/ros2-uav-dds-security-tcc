#!/usr/bin/env python3

import csv
import statistics
from pathlib import Path


# ------------------------------------------------------------
# Arquivos
# ------------------------------------------------------------

BASE = Path.home() / "px4_ros2_ws" / "analysis"

INPUT = BASE / "companion_restricted_flight_results.csv"
OUTPUT = BASE / "companion_restricted_summary.csv"


# ------------------------------------------------------------
# Leitura
# ------------------------------------------------------------

with open(INPUT, newline="") as f:
    rows = list(csv.DictReader(f))


# ------------------------------------------------------------
# Métricas usadas na análise
# ------------------------------------------------------------

METRICS = [
    "rmse_xy_m",
    "error_xy_median_m",
    "error_xy_max_m",
    "rmse_altitude_m",

    "recv_mean_ms",
    "recv_median_ms",
    "recv_max_ms",

    "cpu_total_mean_pct",
    "memory_total_mean_mib",
]


# ------------------------------------------------------------
# Resumo por condição de segurança
# ------------------------------------------------------------

results = []

for security in ["insecure", "secure"]:

    group = [
        r for r in rows
        if r["security"] == security
    ]

    result = {
        "security": security,
        "n": len(group),
    }

    for metric in METRICS:

        values = [
            float(r[metric])
            for r in group
        ]

        result[metric + "_mean"] = statistics.mean(values)
        result[metric + "_std"] = statistics.stdev(values)

    results.append(result)


# ------------------------------------------------------------
# Salvar
# ------------------------------------------------------------

with open(OUTPUT, "w", newline="") as f:

    writer = csv.DictWriter(
        f,
        fieldnames=results[0].keys()
    )

    writer.writeheader()
    writer.writerows(results)


print(f"Condições resumidas: {len(results)}")
print(f"Arquivo salvo em: {OUTPUT}")