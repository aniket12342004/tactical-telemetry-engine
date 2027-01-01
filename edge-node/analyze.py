import bisect
import csv
import math
import matplotlib.pyplot as plt


def load_csv(path):
    with open(path, "r") as f:
        return list(csv.DictReader(f))


def percentile(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, int(math.ceil((p / 100.0) * len(s))) - 1)
    return s[max(0, idx)]


def main():
    truth = load_csv("../truth_log.csv")
    ground = load_csv("../ground_log.csv")
    metrics = load_csv("../metrics_log.csv")

    t_times = [int(r["timestamp_ms"]) for r in truth]
    t_x = [float(r["true_x"]) for r in truth]
    t_y = [float(r["true_y"]) for r in truth]
    tx_x = [float(r["true_x"]) for r in truth if r["tx_sent"] == "1"]
    tx_y = [float(r["true_y"]) for r in truth if r["tx_sent"] == "1"]

    g_times = [int(r["timestamp_ms"]) for r in ground]
    g_x = [float(r["display_x"]) for r in ground]
    g_y = [float(r["display_y"]) for r in ground]

    # Align each Ground Station timestamp to the nearest Drone True timestamp
    errors = []
    err_elapsed_s = []
    t0 = t_times[0]

    for gt, gx, gy in zip(g_times, g_x, g_y):
        if gt < t_times[0] or gt > t_times[-1]:
            continue
        idx = bisect.bisect_left(t_times, gt)
        idx = min(idx, len(t_times) - 1)
        err = math.hypot(gx - t_x[idx], gy - t_y[idx])
        errors.append(err)
        err_elapsed_s.append((gt - t0) / 1000.0)

    # Latency & Bandwidth stats
    proc_us = [int(r["proc_us"]) for r in metrics]
    lags_ms = [int(r["lag_ms"]) for r in metrics]
    tx_count = len(tx_x)
    rx_count = len(metrics)

    naive_bytes = len(truth) * 150
    engine_bytes = tx_count * 52
    bw_saved = (1.0 - engine_bytes / naive_bytes) * 100.0

    print("\n================ BENCHMARK REPORT (COPY FOR README) ================")
    print(f"| Metric                         | Value                          |")
    print(f"| :---                           | :---                           |")
    print(f"| Naive 50Hz JSON Bandwidth      | {naive_bytes:,} bytes          |")
    print(f"| Physics-Aware Binary Engine    | {engine_bytes:,} bytes ({tx_count} pkts) |")
    print(f"| Bandwidth Saved                | **{bw_saved:.2f}%**            |")
    print(f"| Surviving Packets (40% loss)   | {rx_count} / {tx_count}        |")
    print(f"| Mean Tracking Error            | {sum(errors)/len(errors):.2f} m |")
    print(f"| Max Tracking Error (Post-Drop) | {max(errors):.2f} m            |")
    print(f"| Java Median Processing (p50)   | {percentile(proc_us, 50):.0f} µs |")
    print(f"| Java Tail Processing (p99)     | {percentile(proc_us, 99):.0f} µs |")
    print(f"| Average Simulated Radio Lag    | {sum(lags_ms)/len(lags_ms):.0f} ms |")
    print("====================================================================\n")

    # Build 2-panel engineering chart
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5), dpi=150)
    fig.patch.set_facecolor("white")

    # Panel 1: 2D Flight Trajectory
    ax1.plot(t_x, t_y, color="#0F172A", linewidth=2.2, label="Drone True Path (50Hz)")
    ax1.plot(g_x, g_y, color="#0D9488", linestyle="--", linewidth=2.0, label="Java Predicted Path (40% Loss)")
    ax1.scatter(tx_x, tx_y, color="#F97316", s=45, zorder=5, label=f"Radio TX Events ({tx_count} pkts)")
    ax1.axhline(30.0, color="#DC2626", linestyle=":", linewidth=1.8, label="Geofence Limit (Y = 30m)")
    ax1.set_title("2D Flight Trajectory Under 40% Packet Loss", fontsize=12, fontweight="bold")
    ax1.set_xlabel("X Position (meters)")
    ax1.set_ylabel("Y Position (meters)")
    ax1.legend(loc="upper left", fontsize=8.5)
    ax1.grid(True, alpha=0.3)

    # Panel 2: Tracking Error Over Time
    ax2.plot(err_elapsed_s, errors, color="#2563EB", linewidth=1.8, label="Tracking Error (m)")
    ax2.axhline(0.5, color="#16A34A", linestyle="--", linewidth=1.4, label="Trigger Threshold (0.5m)")
    ax2.fill_between(err_elapsed_s, errors, color="#2563EB", alpha=0.12)
    ax2.set_title("Live Tracking Error & Recovery Over Time", fontsize=12, fontweight="bold")
    ax2.set_xlabel("Flight Time (seconds)")
    ax2.set_ylabel("Position Error (meters)")
    ax2.legend(loc="upper right", fontsize=8.5)
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig("../telemetry_benchmark.png")
    print("[PLOTTER] Saved chart to telemetry_benchmark.png")
    plt.show()


if __name__ == "__main__":
    main()