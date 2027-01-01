import bisect
import csv
import math
import matplotlib.pyplot as plt
import matplotlib.animation as animation


def load_csv(path):
    with open(path, "r") as f:
        return list(csv.DictReader(f))


def main():
    truth = load_csv("../truth_log.csv")
    ground = load_csv("../ground_log.csv")
    metrics = load_csv("../metrics_log.csv")

    t0 = int(truth[0]["timestamp_ms"])
    t_ms = [int(r["timestamp_ms"]) for r in truth]
    t_sec = [(t - t0) / 1000.0 for t in t_ms]
    t_x = [float(r["true_x"]) for r in truth]
    t_y = [float(r["true_y"]) for r in truth]

    g_ms = [int(r["timestamp_ms"]) for r in ground]
    g_x = [float(r["display_x"]) for r in ground]
    g_y = [float(r["display_y"]) for r in ground]

    # Match each TX packet against metrics_log to see which ones were JAMMED
    survived_seqs = {int(r["seq_num"]) for r in metrics}
    tx_events = []
    seq = 0
    for i, r in enumerate(truth):
        if r["tx_sent"] == "1":
            seq += 1
            tx_events.append((t_sec[i], t_x[i], t_y[i], seq, seq in survived_seqs))

    # --- Setup Dark Tactical Radar HUD ---
    fig, ax = plt.subplots(figsize=(11, 6.5), dpi=110)
    fig.patch.set_facecolor("#0B1120")
    ax.set_facecolor("#0F172A")

    all_x = t_x + g_x
    all_y = t_y + g_y
    pad_x = (max(all_x) - min(all_x)) * 0.12 + 10
    pad_y = (max(all_y) - min(all_y)) * 0.18 + 10
    y_max = max(max(all_y) + pad_y, 45.0)

    ax.set_xlim(min(all_x) - pad_x, max(all_x) + pad_x)
    ax.set_ylim(min(all_y) - pad_y, y_max)
    ax.grid(True, color="#1E293B", linestyle="--", linewidth=0.8)
    ax.tick_params(colors="#94A3B8")
    for spine in ax.spines.values():
        spine.set_color("#334155")

    ax.set_title("TACTICAL TELEMETRY ENGINE — LIVE FLIGHT & INTERFERENCE SIMULATION",
                 color="#F8FAFC", fontsize=12, fontweight="bold", pad=12)
    ax.set_xlabel("East-West Position X (meters)", color="#94A3B8")
    ax.set_ylabel("North-South Position Y (meters)", color="#94A3B8")

    # Geofence danger zone (Y > 30m)
    ax.axhline(30.0, color="#EF4444", linestyle="--", linewidth=1.6, label="Geofence Limit (Y = 30m)")
    ax.axhspan(30.0, y_max, color="#EF4444", alpha=0.10)

    # Animated trails & markers
    true_trail, = ax.plot([], [], color="#38BDF8", linewidth=2.0, alpha=0.85, label="Drone True Path")
    java_trail, = ax.plot([], [], color="#10B981", linewidth=2.0, linestyle="--", alpha=0.9, label="Java Ground Prediction")
    error_tether, = ax.plot([], [], color="#F43F5E", linewidth=1.5, linestyle=":", alpha=0.9)

    true_drone, = ax.plot([], [], marker="^", color="#38BDF8", markersize=11, linestyle="None")
    java_ghost, = ax.plot([], [], marker="o", color="#10B981", markersize=10,
                          markerfacecolor="none", markeredgewidth=2.2, linestyle="None")

    tx_ok_pts, = ax.plot([], [], marker="o", color="#F59E0B", markersize=6,
                         linestyle="None", label="Radio TX (Delivered)")
    tx_jam_pts, = ax.plot([], [], marker="X", color="#EF4444", markersize=9,
                          linestyle="None", label="Radio TX (JAMMED / Dropped)")

    ax.legend(loc="lower right", facecolor="#0F172A", edgecolor="#334155",
              labelcolor="#E2E8F0", fontsize=8.5)

    # Tactical HUD readout box (top-left)
    hud_text = ax.text(
        0.02, 0.96, "", transform=ax.transAxes, verticalalignment="top",
        fontfamily="monospace", fontsize=9.5, color="#E2E8F0",
        bbox=dict(boxstyle="round,pad=0.5", facecolor="#020617", edgecolor="#334155", alpha=0.9)
    )

    # Flashing alert banner (top-center)
    alert_text = ax.text(
        0.50, 0.94, "", transform=ax.transAxes, ha="center", va="top",
        fontfamily="monospace", fontsize=11, fontweight="bold", color="#FFFFFF",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#DC2626", edgecolor="#FCA5A5", alpha=0.0)
    )

    # Step by 2 frames (50Hz -> 25 FPS at 40ms interval = exact 1x real-time playback)
    frames = list(range(0, len(truth), 2))

    def update(frame_idx):
        now_ms = t_ms[frame_idx]
        elapsed = t_sec[frame_idx]
        cx, cy = t_x[frame_idx], t_y[frame_idx]

        # 1. Update True Drone
        true_trail.set_data(t_x[:frame_idx + 1], t_y[:frame_idx + 1])
        true_drone.set_data([cx], [cy])

        # 2. Update Java Ground Station estimate up to current timestamp
        g_idx = bisect.bisect_right(g_ms, now_ms) - 1
        if g_idx >= 0:
            jx, jy = g_x[g_idx], g_y[g_idx]
            java_trail.set_data(g_x[:g_idx + 1], g_y[:g_idx + 1])
            java_ghost.set_data([jx], [jy])
            error_tether.set_data([cx, jx], [cy, jy])
            drift_m = math.hypot(cx - jx, cy - jy)
            geofence_breach = jy > 30.0
            link_status = "LOCKED (DEAD RECKONING)"
        else:
            drift_m = 0.0
            geofence_breach = False
            link_status = "ACQUIRING SIGNAL..."

        # 3. Plot radio packets sent so far (Delivered vs Jammed)
        ok_x, ok_y, jam_x, jam_y = [], [], [], []
        recent_jam = None
        for ts, px, py, s_num, survived in tx_events:
            if ts <= elapsed:
                if survived:
                    ok_x.append(px)
                    ok_y.append(py)
                else:
                    jam_x.append(px)
                    jam_y.append(py)
                    if elapsed - ts < 1.2:
                        recent_jam = s_num

        tx_ok_pts.set_data(ok_x, ok_y)
        tx_jam_pts.set_data(jam_x, jam_y)

        # 4. Determine flight phase
        if 6.0 <= elapsed < 8.0:
            phase = "CROSSWIND GUST (!)"
        elif 8.0 <= elapsed < 14.0:
            phase = "BANKING TURN"
        else:
            phase = "STRAIGHT CRUISE (RADIO SILENT)"

        hud_text.set_text(
            f"TIME   : {elapsed:5.2f}s / {t_sec[-1]:.1f}s\n"
            f"PHASE  : {phase}\n"
            f"LINK   : {link_status}\n"
            f"DRIFT  : {drift_m:5.2f} m\n"
            f"TX/RX  : {len(ok_x) + len(jam_x)} sent | {len(jam_x)} JAMMED"
        )

        # 5. Trigger live warning banners
        if recent_jam is not None:
            alert_text.set_text(f"[!] RF INTERFERENCE — PACKET #{recent_jam} JAMMED")
            alert_text.get_bbox_patch().set_facecolor("#DC2626")
            alert_text.get_bbox_patch().set_alpha(0.92)
        elif 6.0 <= elapsed < 8.0:
            alert_text.set_text("[!] WIND GUST DETECTED — RE-ANCHORING PHYSICS")
            alert_text.get_bbox_patch().set_facecolor("#D97706")
            alert_text.get_bbox_patch().set_alpha(0.92)
        elif geofence_breach:
            alert_text.set_text("[!] ALERT: GEOFENCE BREACH (Y > 30m)")
            alert_text.get_bbox_patch().set_facecolor("#B91C1C")
            alert_text.get_bbox_patch().set_alpha(0.92)
        else:
            alert_text.set_text("")
            alert_text.get_bbox_patch().set_alpha(0.0)

        return (true_trail, java_trail, error_tether, true_drone, java_ghost,
                tx_ok_pts, tx_jam_pts, hud_text, alert_text)

    ani = animation.FuncAnimation(
        fig, update, frames=frames, interval=40, blit=False, repeat=False
    )
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()