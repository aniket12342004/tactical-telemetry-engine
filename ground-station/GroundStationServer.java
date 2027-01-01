import java.io.FileWriter;
import java.io.PrintWriter;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public class GroundStationServer {
    private static final float GEOFENCE_MAX_Y = 30.0f;
    private static final long TIMEOUT_MS = 5000;

    private final int port;
    private final Map<Integer, DroneState> drones = new ConcurrentHashMap<>();
    private PrintWriter groundLog;
    private PrintWriter metricsLog;

    public GroundStationServer(int port) {
        this.port = port;
    }

    public void start() throws Exception {
        // autoFlush = true ensures all rows are saved even when stopped with Ctrl+C
        groundLog = new PrintWriter(new FileWriter("../ground_log.csv"), true);
        groundLog.println("timestamp_ms,display_x,display_y,raw_x,raw_y");

        metricsLog = new PrintWriter(new FileWriter("../metrics_log.csv"), true);
        metricsLog.println("seq_num,lag_ms,proc_us,jump_m");

        // Run prediction loop at 20Hz (every 50ms) for a smooth plotted trajectory
        ScheduledExecutorService predictorLoop = Executors.newSingleThreadScheduledExecutor();
        predictorLoop.scheduleAtFixedRate(this::runPredictionTick, 50, 50, TimeUnit.MILLISECONDS);

        try (DatagramSocket socket = new DatagramSocket(port)) {
            System.out.println("[GROUND STATION] Listening on UDP port " + port + " (Logging to CSV)...");
            byte[] buffer = new byte[1024];

            while (true) {
                DatagramPacket udpPacket = new DatagramPacket(buffer, buffer.length);
                socket.receive(udpPacket);

                long startNs = System.nanoTime();
                long nowMs = System.currentTimeMillis();
                byte[] payload = Arrays.copyOf(udpPacket.getData(), udpPacket.getLength());

                try {
                    TelemetryPacket pkt = TelemetryPacket.fromBytes(payload);
                    handlePacket(pkt, nowMs, startNs);
                } catch (IllegalArgumentException e) {
                    System.out.println("[REJECTED INVALID] " + e.getMessage());
                }
            }
        } finally {
            predictorLoop.shutdownNow();
            groundLog.close();
            metricsLog.close();
        }
    }

    private void handlePacket(TelemetryPacket pkt, long nowMs, long startNs) {
        DroneState state = drones.get(pkt.droneId());

        if (state != null && pkt.seqNum() <= state.getLastSeq()) {
            System.out.printf("[DROPPED STALE] Drone %d | seq=%3d (last=%d)%n",
                    pkt.droneId(), pkt.seqNum(), state.getLastSeq());
            return;
        }

        float jumpMeters = 0f;
        if (state == null) {
            drones.put(pkt.droneId(), new DroneState(pkt, nowMs));
        } else {
            jumpMeters = state.updateWithBlending(pkt, nowMs);
        }

        long procUs = (System.nanoTime() - startNs) / 1_000;
        long lagMs = nowMs - pkt.timestampMs();

        synchronized (metricsLog) {
            metricsLog.printf("%d,%d,%d,%.3f%n", pkt.seqNum(), lagMs, procUs, jumpMeters);
        }

        String type = (pkt.flags() == 2) ? "HEARTBEAT" : "DELTA_FIX";
        System.out.printf("[RX %-9s] Drone %d | seq=%3d | lag=%3dms | proc=%3dµs | blend=%.2fm%n",
                type, pkt.droneId(), pkt.seqNum(), lagMs, procUs, jumpMeters);
    }

    private void runPredictionTick() {
        long nowMs = System.currentTimeMillis();
        for (DroneState drone : drones.values()) {
            long silentMs = drone.getSilentMs(nowMs);
            if (silentMs > TIMEOUT_MS) {
                continue; // Flight ended — stop logging predictions
            }

            float[] display = drone.getDisplayPosition(nowMs);
            float[] raw = drone.predictRawPosition(nowMs);

            synchronized (groundLog) {
                groundLog.printf("%d,%.3f,%.3f,%.3f,%.3f%n",
                        nowMs, display[0], display[1], raw[0], raw[1]);
            }
        }
    }
}