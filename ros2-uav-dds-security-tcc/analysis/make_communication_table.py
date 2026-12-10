#!/usr/bin/env python3

import csv


INPUT = "condition_summary.csv"
OUTPUT = "table_communication.csv"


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

    return f"{mean:.2f} ± {std:.2f}"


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

                "recv_mean_insecure_ms":
                    mean_std(insecure, "recv_mean_ms"),

                "recv_mean_secure_ms":
                    mean_std(secure, "recv_mean_ms"),

                "recv_median_insecure_ms":
                    mean_std(insecure, "recv_median_ms"),

                "recv_median_secure_ms":
                    mean_std(secure, "recv_median_ms"),

                "recv_max_insecure_ms":
                    mean_std(insecure, "recv_max_ms"),

                "recv_max_secure_ms":
                    mean_std(secure, "recv_max_ms"),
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