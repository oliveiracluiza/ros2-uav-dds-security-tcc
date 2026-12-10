#!/usr/bin/env python3

import csv


INPUT = "condition_summary.csv"
OUTPUT = "table_control.csv"


# Ler as 16 condições
with open(INPUT, newline="") as f:
    rows = list(csv.DictReader(f))


def find(cpu, security, profile, rate):
    return next(
        r for r in rows
        if r["cpu_condition"] == cpu
        and r["security"] == security
        and r["profile"] == profile
        and r["rate_hz"] == rate
    )


def mean_std(row, metric):
    mean = float(row[f"{metric}_mean"])
    std = float(row[f"{metric}_std"])

    return f"{mean:.3f} ± {std:.3f}"


table = []


for cpu in ["normal", "limited"]:
    for profile in ["slow", "fast"]:
        for rate in ["10", "50"]:

            insecure = find(
                cpu, "insecure", profile, rate
            )

            secure = find(
                cpu, "secure", profile, rate
            )

            table.append({
                "cpu_condition": cpu,
                "profile": profile,
                "rate_hz": rate,

                "rmse_xy_insecure_m":
                    mean_std(insecure, "rmse_xy_m"),

                "rmse_xy_secure_m":
                    mean_std(secure, "rmse_xy_m"),

                "error_xy_median_insecure_m":
                    mean_std(insecure, "error_xy_median_m"),

                "error_xy_median_secure_m":
                    mean_std(secure, "error_xy_median_m"),

                "error_xy_max_insecure_m":
                    mean_std(insecure, "error_xy_max_m"),

                "error_xy_max_secure_m":
                    mean_std(secure, "error_xy_max_m"),

                "rmse_altitude_insecure_m":
                    mean_std(insecure, "rmse_altitude_m"),

                "rmse_altitude_secure_m":
                    mean_std(secure, "rmse_altitude_m"),

                "overshoot_insecure_m":
                    mean_std(insecure, "overshoot_altitude_m"),

                "overshoot_secure_m":
                    mean_std(secure, "overshoot_altitude_m"),

                "undershoot_insecure_m":
                    mean_std(insecure, "undershoot_altitude_m"),

                "undershoot_secure_m":
                    mean_std(secure, "undershoot_altitude_m"),
            })


with open(OUTPUT, "w", newline="") as f:

    writer = csv.DictWriter(
        f,
        fieldnames=table[0].keys()
    )

    writer.writeheader()
    writer.writerows(table)


print(f"Linhas geradas: {len(table)}")
print(f"Tabela salva em: {OUTPUT}")