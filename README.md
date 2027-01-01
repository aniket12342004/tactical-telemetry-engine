# Physics-Aware Tactical Telemetry Engine

A cross-language (Python-to-Java) drone telemetry engine that replaces fixed-rate position streaming with synchronized kinematic dead reckoning over binary UDP — built for low-bandwidth, lossy radio links. This is a simulation with fault injection, not real flight hardware.

## The problem

Traditional telemetry broadcasts GPS updates at a fixed 10-50 Hz. That saturates narrow long-range channels, wastes power, and still produces a jumpy track when packets are lost. If both ends run the same physics model, the drone only needs to transmit when reality disagrees with the prediction.

## Architecture

```text
Python edge node (50 Hz sim)      "Bad Radio" proxy          Java ground station
edge-node/                        link-proxy/                ground-station/
┌──────────────────────┐  UDP    ┌──────────────────┐  UDP  ┌──────────────────────┐
│ flight simulation    │ ──────► │ 40% packet loss  │ ────► │ ByteBuffer decode    │
│ dead reckoning       │ 52-byte │ 50-250 ms jitter │       │ sequence/stale drop  │
│ send if drift > 0.5m │ binary  │ out-of-order     │       │ lag compensation     │
│ + heartbeat          │ packets │ delivery         │       │ blending, alerts     │
└──────────────────────┘         └──────────────────┘       └──────────────────────┘
```

## Core modules

- **Edge node (`edge-node/`, Python)** — simulates 3D flight at 50 Hz (cruise, crosswind gust, banking turn). It dead-reckons its own predicted position, `P = P0 + V0*dt + 0.5*A0*dt^2`, and transmits only when actual motion drifts more than **0.5 m** from that prediction, plus a periodic heartbeat.
- **Link proxy (`link-proxy/`, Python)** — the "Bad Radio": forwards UDP while injecting 40% loss, 50-250 ms jitter, and out-of-order delivery, so resilience is measured, not assumed.
- **Ground station (`ground-station/`, Java)** — decodes packets with NIO `ByteBuffer`, tracks drones in a `ConcurrentHashMap`, extrapolates each track between updates, and raises geofence / link-loss alerts.

## Protocol

A fixed **52-byte big-endian binary UDP packet** (Python `struct` ↔ Java `ByteBuffer`) carrying drone ID, sequence number, timestamp, and position/velocity/acceleration state. No JSON, no per-packet parsing overhead, and the sequence number lets the receiver detect loss and reordering.

## Resilience

- Stale or out-of-sequence packets are dropped, never applied backwards.
- Lag compensation projects each received state forward to "now" before use.
- Corrections are blended into the predicted track instead of snapping, so the displayed position stays smooth under jitter.
- Heartbeats distinguish a quiet, predictable drone from a lost link; geofence breaches raise alerts.

## Benchmark

![Telemetry benchmark](telemetry_benchmark.png)

| Metric | Result |
|---|---|
| Bandwidth saved vs fixed-rate streaming | **99.33%** (988 vs 147,000 bytes) |
| Mean tracking error | **1.11 m** |
| Ground-station processing, p50 | **47 µs** |
| Link conditions | 40% loss, 50-250 ms jitter, out-of-order |

Raw logs (`truth_log.csv`, `ground_log.csv`, `metrics_log.csv`) are in the repo root; `edge-node/analyze.py` regenerates the analysis.

## Project structure

```text
edge-node/        Python flight simulation, kinematics, protocol, analysis
link-proxy/       Python fault-injection UDP proxy
 ground-station/   Java UDP receiver, tracking, alerts
*.csv, *.png      benchmark logs and chart
```

## How to run

Start each component in its own terminal, in this order:

```bash
# 1. Ground station (Java)
cd ground-station && javac *.java && java Main

# 2. Bad Radio proxy (Python)
cd link-proxy && python main.py

# 3. Edge node (Python)
cd edge-node && python main.py
```

## Roadmap

- Multiple simultaneous drones with per-drone track quality scoring
- Adaptive drift threshold based on link quality
- Live map visualization of predicted vs corrected tracks
