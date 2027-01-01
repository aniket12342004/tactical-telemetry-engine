import csv
import math
import socket
import time
from kinematics import KinematicState, Vec3, distance, predict_position
from protocol import PACKET_SIZE, TelemetryPacket

TARGET_IP = "127.0.0.1"
TARGET_PORT = 5000  # Routes through the Bad Radio Proxy

TICK_HZ = 50
DT = 1.0 / TICK_HZ
DRIFT_THRESHOLD_M = 0.5
HEARTBEAT_INTERVAL_MS = 2000
FLIGHT_DURATION_S = 20.0


def get_acceleration(elapsed_s: float) -> Vec3:
    if 6.0 <= elapsed_s < 8.0:
        return Vec3(0.0, 4.5, 0.2)
    elif 8.0 <= elapsed_s < 14.0:
        angle = (elapsed_s - 8.0) * 0.8
        return Vec3(-3.0 * math.sin(angle), -3.0 * math.cos(angle), 0.0)
    else:
        return Vec3(0.0, 0.0, 0.0)


def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    pos = Vec3(0.0, 0.0, 50.0)
    vel = Vec3(20.0, 0.0, 0.0)
    acc = Vec3(0.0, 0.0, 0.0)

    shadow_state: KinematicState | None = None
    seq_num = 0
    total_ticks = 0
    packets_sent = 0
    start_time = time.time()

    print(f"[EDGE NODE] Starting {FLIGHT_DURATION_S}s flight @ {TICK_HZ}Hz (Logging to ../truth_log.csv)...")

    with open("../truth_log.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp_ms", "true_x", "true_y", "true_z", "tx_sent"])

        while True:
            now_s = time.time()
            elapsed_s = now_s - start_time
            if elapsed_s >= FLIGHT_DURATION_S:
                break

            now_ms = int(now_s * 1000)
            total_ticks += 1

            acc = get_acceleration(elapsed_s)
            pos = Vec3(
                x=pos.x + vel.x * DT + 0.5 * acc.x * DT * DT,
                y=pos.y + vel.y * DT + 0.5 * acc.y * DT * DT,
                z=pos.z + vel.z * DT + 0.5 * acc.z * DT * DT,
            )
            vel = Vec3(
                x=vel.x + acc.x * DT,
                y=vel.y + acc.y * DT,
                z=vel.z + acc.z * DT,
            )

            reason = None
            flags = 1

            if shadow_state is None:
                reason = "INIT"
            else:
                predicted_pos = predict_position(shadow_state, now_ms)
                drift = distance(pos, predicted_pos)

                if drift > DRIFT_THRESHOLD_M:
                    reason = f"DRIFT ({drift:.2f}m)"
                    flags = 1
                elif (now_ms - shadow_state.timestamp_ms) >= HEARTBEAT_INTERVAL_MS:
                    reason = "HEARTBEAT"
                    flags = 2

            tx_flag = 0
            if reason is not None:
                seq_num += 1
                pkt = TelemetryPacket(
                    flags=flags,
                    drone_id=7,
                    seq_num=seq_num,
                    timestamp_ms=now_ms,
                    pos_x=pos.x, pos_y=pos.y, pos_z=pos.z,
                    vel_x=vel.x, vel_y=vel.y, vel_z=vel.z,
                    acc_x=acc.x, acc_y=acc.y, acc_z=acc.z,
                )
                sock.sendto(pkt.to_bytes(), (TARGET_IP, TARGET_PORT))
                packets_sent += 1
                tx_flag = 1

                shadow_state = KinematicState(pos=pos, vel=vel, acc=acc, timestamp_ms=now_ms)
                print(f"[{elapsed_s:5.2f}s] TX seq={seq_num:3d} | {reason:15s} | pos=({pos.x:6.1f}, {pos.y:5.1f}, {pos.z:4.1f})")

            writer.writerow([now_ms, f"{pos.x:.3f}", f"{pos.y:.3f}", f"{pos.z:.3f}", tx_flag])
            time.sleep(DT)

    sock.close()
    print(f"\n[EDGE NODE] Flight complete. Sent {packets_sent} packets ({packets_sent * PACKET_SIZE} bytes) across {total_ticks} ticks.")


if __name__ == "__main__":
    main()