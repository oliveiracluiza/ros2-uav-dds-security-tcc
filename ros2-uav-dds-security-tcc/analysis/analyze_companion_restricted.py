#!/usr/bin/env python3

import csv
import re
import math
import bisect
import statistics
from pathlib import Path


# ------------------------------------------------------------
# Pastas dos experimentos
# ------------------------------------------------------------

BASE = Path.home() / "px4_ros2_ws" / "test_runs"

RUNS = [
    BASE / "insecure_fast_50hz_rep01_20261011_162325",
    BASE / "insecure_fast_50hz_rep02_20261011_162529",
    BASE / "insecure_fast_50hz_rep03_20261011_162743",
    BASE / "insecure_fast_50hz_rep04_20261011_163035",
    BASE / "insecure_fast_50hz_rep05_20261011_163259",

    BASE / "secure_fast_50hz_rep01_20261011_163546",
    BASE / "secure_fast_50hz_rep02_20261011_163802",
    BASE / "secure_fast_50hz_rep03_20261011_164031",
    BASE / "secure_fast_50hz_rep04_20261011_164304",
    BASE / "secure_fast_50hz_rep05_20261011_164511",
]

OUTPUT = (
    Path.home()
    / "px4_ros2_ws"
    / "analysis"
    / "companion_restricted_flight_results.csv"
)

# Exemplo:
# secure_fast_50hz_rep03_20261011_164031
NAME_PATTERN = re.compile(
    r"^(secure|insecure)_(slow|fast)_(10|50)hz_rep(\d+)_"
)


# ------------------------------------------------------------
# Funções pequenas de apoio
# ------------------------------------------------------------

def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def rmse(values):
    return math.sqrt(
        statistics.mean(v * v for v in values)
    )


def find_column(columns, word1, word2):
    return next(
        c for c in columns
        if word1 in c.lower() and word2 in c.lower()
    )


def number(value):
    return float(value) if value else 0.0


# ------------------------------------------------------------
# Processamento
# ------------------------------------------------------------

results = []

for folder in RUNS:

    match = NAME_PATTERN.match(folder.name)

    if not match:
        continue

    security, profile, rate, rep = match.groups()


    # --------------------------------------------------------
    # Leitura dos dados
    # --------------------------------------------------------

    reference = read_csv(folder / "reference_log.csv")
    flight = read_csv(folder / "flight_log.csv")
    metrics = read_csv(folder / "system_metrics.csv")


    # ========================================================
    # 1. CONTROLE: XY E ALTITUDE
    # ========================================================

    reference = [
        r for r in reference
        if "FIGURE8" in r["trajectory_phase"].upper()
    ]

    ref = sorted(
        (
            int(r["publish_monotonic_ns"]),
            float(r["x_ref"]),
            float(r["y_ref"]),
            -float(r["z_ref"])
        )
        for r in reference
    )

    ref_times = [r[0] for r in ref]

    start_time = ref_times[0]
    end_time = ref_times[-1]

    xy_errors = []
    altitude_errors = []


    for sample in flight:

        t = int(sample["recv_monotonic_ns"])

        if not (start_time <= t <= end_time):
            continue

        i = bisect.bisect_left(ref_times, t)

        if i == 0:
            j = 0

        elif i == len(ref):
            j = len(ref) - 1

        else:
            before = i - 1
            after = i

            if abs(ref_times[before] - t) <= abs(ref_times[after] - t):
                j = before
            else:
                j = after


        _, x_ref, y_ref, altitude_ref = ref[j]

        x = float(sample["x"])
        y = float(sample["y"])

        altitude = -float(sample["z"])


        error_xy = math.sqrt(
            (x - x_ref) ** 2 +
            (y - y_ref) ** 2
        )

        xy_errors.append(error_xy)


        altitude_errors.append(
            altitude - altitude_ref
        )


    rmse_xy = rmse(xy_errors)

    error_xy_median = statistics.median(xy_errors)
    error_xy_max = max(xy_errors)

    rmse_altitude = rmse(altitude_errors)

    overshoot = max(
        0.0,
        max(altitude_errors)
    )

    undershoot = max(
        0.0,
        -min(altitude_errors)
    )


    # ========================================================
    # 2. COMUNICAÇÃO: INTERVALOS ENTRE RECEPÇÕES
    # ========================================================

    recv_times = [
        int(r["recv_monotonic_ns"])
        for r in flight
    ]

    recv_intervals_ms = [
        (recv_times[i] - recv_times[i - 1]) / 1e6
        for i in range(1, len(recv_times))
    ]

    recv_mean = statistics.mean(recv_intervals_ms)
    recv_median = statistics.median(recv_intervals_ms)
    recv_max = max(recv_intervals_ms)


    # ========================================================
    # 3. CUSTO COMPUTACIONAL
    # ========================================================

    columns = metrics[0].keys()

    agent_cpu = find_column(columns, "agent", "cpu")
    logger_cpu = find_column(columns, "logger", "cpu")
    offboard_cpu = find_column(columns, "offboard", "cpu")

    agent_rss = find_column(columns, "agent", "rss")
    logger_rss = find_column(columns, "logger", "rss")
    offboard_rss = find_column(columns, "offboard", "rss")


    cpu_samples = []
    memory_samples = []

    for sample in metrics:

        cpu_total = (
            number(sample[agent_cpu]) +
            number(sample[logger_cpu]) +
            number(sample[offboard_cpu])
        )

        cpu_samples.append(cpu_total)


        memory_total = (
            number(sample[agent_rss]) +
            number(sample[logger_rss]) +
            number(sample[offboard_rss])
        ) / 1024.0

        memory_samples.append(memory_total)


    cpu_mean = statistics.mean(cpu_samples)
    memory_mean = statistics.mean(memory_samples)


    # ========================================================
    # UMA LINHA DO RESULTADO
    # ========================================================

    results.append({
        "condition": "px4_3cpu_pi_1cpu",
        "security": security,
        "profile": profile,
        "rate_hz": int(rate),
        "rep": int(rep),

        "rmse_xy_m": rmse_xy,
        "error_xy_median_m": error_xy_median,
        "error_xy_max_m": error_xy_max,

        "rmse_altitude_m": rmse_altitude,
        "overshoot_altitude_m": overshoot,
        "undershoot_altitude_m": undershoot,

        "recv_mean_ms": recv_mean,
        "recv_median_ms": recv_median,
        "recv_max_ms": recv_max,

        "cpu_total_mean_pct": cpu_mean,
        "memory_total_mean_mib": memory_mean,
    })


# ------------------------------------------------------------
# Organiza e salva
# ------------------------------------------------------------

results.sort(
    key=lambda r: (
        r["security"],
        r["rep"],
    )
)

with open(OUTPUT, "w", newline="") as f:

    writer = csv.DictWriter(
        f,
        fieldnames=results[0].keys()
    )

    writer.writeheader()
    writer.writerows(results)


print(f"Voos analisados: {len(results)}")
print(f"Arquivo salvo em: {OUTPUT}")