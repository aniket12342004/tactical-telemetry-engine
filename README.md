# Physics-Aware Tactical Telemetry Engine

A cross-language (Python-to-Java) real-time drone tracking and state-estimation pipeline designed for low-bandwidth, high-interference radio links.

Traditional drone telemetry systems continuously broadcast fixed-rate GPS updates (10-50 Hz), which can saturate narrow long-range channels, waste power, increase RF detectability, and break down under packet loss. This engine replaces constant polling with synchronized kinematic dead reckoning: the drone stays radio-silent during predictable flight while the ground station keeps an accurate live track.

![Telemetry benchmark](telemetry_benchmark.png)

## Tech stack

- **Java** - NIO `ByteBuffer`, concurrency (`ConcurrentHashMap`, `ScheduledExecutorService`), UDP sockets
- **Python** - `struct`, `socket`, `threading`, `matplotlib`
- **Concepts** - binary serialization, distributed systems, dead reckoning, fault injection

## Architecture

### Edge node (Python) - `edge-node/`

Simulates a 50 Hz autonomous flight profile - straight cruise, a sudden crosswind gust, and a banking turn - while running a shadow copy of the ground station's physics predictor:

```text
P = P0 + V0 * dt + 0.5 * A0 * dt^2
```

It transmits a custom 52-byte big-endian binary UDP packet only when real motion drifts more than 0.5 m from the predicted path, backed by a 2-second heartbeat for liveness detection.

### Fault-injection proxy - `link-proxy/`

The "Bad Radio" proxy sits between the drone and ground station and sabotages the UDP stream in real time: it drops 40% of packets and injects 50-250 ms of random per-packet jitter using independent timers, triggering authentic out-of-order arrival.

### Ground station (Java) - `ground-station/`

A multi-threaded UDP ingestion and tracking server (`DatagramSocket`, `ConcurrentHashMap`, `ScheduledExecutorService`) that:

- unpacks binary payloads via `ByteBuffer`
- drops stale out-of-order packets in O(1) time using sequence numbers
- compensates for radio lag using sender timestamps
- smooths post-loss position corrections via 250 ms linear convergence blending
- fires live geofence breach (`Y > 30 m`) and 5-second link-loss alerts

### Benchmarking and radar simulation - `edge-node/analyze.py`, `edge-node/simulate.py`

Logs synchronized flight truth, ground predictions, and microsecond latency metrics to CSV, then generates error-recovery charts and a real-time 2D tactical radar HUD replay showing RF jamming events and drift recovery.

## Measured performance (20-second jammed flight)

| Metric | Result |
| --- | --- |
| Bandwidth saved | **99.33%** - 988 bytes transmitted (19 binary packets) vs. 147,000 bytes for naive 50 Hz JSON streaming |
| Tracking accuracy under 40% loss | **1.11 m mean error** (12.58 m max post-drop spike), 12/19 packets surviving, 135 ms average radio lag |
| Java ingestion latency | **47 us median (p50)**, **1,805 us tail (p99)** packet-processing time |

Sample logs from this run are included: `truth_log.csv`, `ground_log.csv`, and `metrics_log.csv`.

## How to run

Start the three components in this order, each in its own terminal.

**1. Ground station (Java, UDP 5001)**

```bash
cd ground-station
javac *.java
java Main
```

**2. Bad Radio proxy (Python, UDP 5000 -> 5001)**

```bash
cd link-proxy
python main.py
```

**3. Edge node (Python)**

```bash
cd edge-node
python main.py
```

**4. Analysis and replay**

```bash
cd edge-node
python analyze.py    # benchmark report + charts
python simulate.py   # 2D tactical radar HUD replay
```

`analyze.py` and `simulate.py` need `matplotlib`:

```bash
pip install matplotlib
```

## Project structure

```text
.
|-- edge-node/        # Python drone simulator, protocol, kinematics, analysis
|-- link-proxy/       # Python fault-injection proxy (40% loss, 50-250 ms jitter)
|-- ground-station/   # Java UDP tracking server
|-- truth_log.csv     # synchronized flight truth
|-- ground_log.csv    # ground-station predictions
|-- metrics_log.csv   # per-packet lag / processing metrics
`-- telemetry_benchmark.png
```

## Notes

This is a simulation and systems-engineering project: flight, radio loss, and jamming are simulated locally over UDP, not measured on real drone hardware or a real RF link.
