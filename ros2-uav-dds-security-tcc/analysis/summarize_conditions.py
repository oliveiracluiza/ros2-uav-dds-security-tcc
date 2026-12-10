#!/usr/bin/env python3

import csv
import statistics
from collections import defaultdict


INPUT = "flight_results.csv"
OUTPUT = "condition_summary.csv"

METRICS = [
    "rmse_xy_m",
    "error_xy_median_m",
    "error_xy_max_m",

    "rmse_altitude_m",
    "overshoot_altitude_m",
    "undershoot_altitude_m",

    "recv_mean_ms",
    "recv_median_ms",
    "recv_max_ms",

    "cpu_total_mean_pct",
    "memory_total_mean_mib",
]


# ------------------------------------------------------------
# Ler os 80 voos e separar pelas condições
# ------------------------------------------------------------

groups = defaultdict(list)

with open(INPUT, newline="") as f:

    reader = csv.DictReader(f)

    for row in reader:

        condition = (
            row["cpu_condition"],
            row["security"],
            row["profile"],
            row["rate_hz"],
        )

        groups[condition].append(row)


# ------------------------------------------------------------
# Calcular média e desvio padrão das 5 repetições
# ------------------------------------------------------------

summary = []

for condition, flights in groups.items():

    cpu, security, profile, rate = condition

    result = {
        "cpu_condition": cpu,
        "security": security,
        "profile": profile,
        "rate_hz": int(rate),
        "n": len(flights),
    }

    for metric in METRICS:

        values = [
            float(flight[metric])
            for flight in flights
        ]

        result[f"{metric}_mean"] = statistics.mean(values)
        result[f"{metric}_std"] = statistics.stdev(values)

    summary.append(result)


# ------------------------------------------------------------
# Organizar as condições
# ------------------------------------------------------------

summary.sort(
    key=lambda r: (
        r["cpu_condition"],
        r["security"],
        r["profile"],
        r["rate_hz"],
    )
)


# ------------------------------------------------------------
# Salvar
# ------------------------------------------------------------

with open(OUTPUT, "w", newline="") as f:

    writer = csv.DictWriter(
        f,
        fieldnames=summary[0].keys()
    )

    writer.writeheader()
    writer.writerows(summary)


print(f"Condições analisadas: {len(summary)}")
print(f"Arquivo salvo em: {OUTPUT}")