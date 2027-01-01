public class DroneState {
    private static final double BLEND_DURATION_MS = 250.0; // Smooth out jumps over 250ms

    public final int droneId;
    public long lastSeq;
    public long anchorTimeMs;
    public long lastReceivedMs;

    public float posX, posY, posZ;
    public float velX, velY, velZ;
    public float accX, accY, accZ;

    // Blending state: stores the temporary gap between old displayed pos and new true pos
    private float blendOffsetX = 0f, blendOffsetY = 0f, blendOffsetZ = 0f;
    private long blendStartMs = 0L;

    public DroneState(TelemetryPacket pkt, long receivedMs) {
        this.droneId = pkt.droneId();
        applyAnchor(pkt, receivedMs);
    }

    /**
     * Updates the physics anchor and returns the raw "jump distance" (in meters)
     * that is now being smoothly blended out instead of teleporting.
     */
    public synchronized float updateWithBlending(TelemetryPacket pkt, long receivedMs) {
        // 1. Where was the drone being drawn RIGHT BEFORE this packet arrived?
        float[] oldDisplayPos = getDisplayPosition(receivedMs);

        // 2. Re-anchor to the new packet's true physics
        applyAnchor(pkt, receivedMs);

        // 3. Where does the NEW physics say the drone is right now (including radio lag)?
        float[] newTruePos = predictRawPosition(receivedMs);

        // 4. Save the difference so we can shrink it smoothly to zero over 250ms
        this.blendOffsetX = oldDisplayPos[0] - newTruePos[0];
        this.blendOffsetY = oldDisplayPos[1] - newTruePos[1];
        this.blendOffsetZ = oldDisplayPos[2] - newTruePos[2];
        this.blendStartMs = receivedMs;

        return (float) Math.sqrt(
                blendOffsetX * blendOffsetX +
                blendOffsetY * blendOffsetY +
                blendOffsetZ * blendOffsetZ
        );
    }

    private void applyAnchor(TelemetryPacket pkt, long receivedMs) {
        this.lastSeq = pkt.seqNum();
        this.anchorTimeMs = pkt.timestampMs();
        this.lastReceivedMs = receivedMs;

        this.posX = pkt.posX();
        this.posY = pkt.posY();
        this.posZ = pkt.posZ();

        this.velX = pkt.velX();
        this.velY = pkt.velY();
        this.velZ = pkt.velZ();

        this.accX = pkt.accX();
        this.accY = pkt.accY();
        this.accZ = pkt.accZ();
    }

    /**
     * Pure dead-reckoning position (exact math, no visual smoothing).
     */
    public synchronized float[] predictRawPosition(long nowMs) {
        double dt = Math.max(0.0, (nowMs - anchorTimeMs) / 1000.0);
        float x = (float) (posX + velX * dt + 0.5 * accX * dt * dt);
        float y = (float) (posY + velY * dt + 0.5 * accY * dt * dt);
        float z = (float) (posZ + velZ * dt + 0.5 * accZ * dt * dt);
        return new float[]{x, y, z};
    }

    /**
     * Operator display position: blends out any correction gap over 250ms.
     */
    public synchronized float[] getDisplayPosition(long nowMs) {
        float[] raw = predictRawPosition(nowMs);
        double elapsedBlend = nowMs - blendStartMs;

        if (elapsedBlend >= BLEND_DURATION_MS || blendStartMs == 0L) {
            return raw; // Blending finished — 100% locked onto true predicted path
        }

        // Shrinks linearly from 1.0 (at packet arrival) down to 0.0 (250ms later)
        float remaining = (float) (1.0 - (elapsedBlend / BLEND_DURATION_MS));
        return new float[]{
                raw[0] + blendOffsetX * remaining,
                raw[1] + blendOffsetY * remaining,
                raw[2] + blendOffsetZ * remaining
        };
    }

    public synchronized long getLastSeq() {
        return lastSeq;
    }

    public synchronized long getSilentMs(long nowMs) {
        return nowMs - lastReceivedMs;
    }
}