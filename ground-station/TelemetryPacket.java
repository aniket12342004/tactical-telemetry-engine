import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public record TelemetryPacket(
        int magic,
        int flags,
        int droneId,
        long seqNum,
        long timestampMs,
        float posX, float posY, float posZ,
        float velX, float velY, float velZ,
        float accX, float accY, float accZ
) {
    public static final int PACKET_SIZE = 52;
    public static final int MAGIC_BYTE = 0xAA;

    public static TelemetryPacket fromBytes(byte[] data) {
        if (data.length != PACKET_SIZE) {
            throw new IllegalArgumentException(
                    "Expected " + PACKET_SIZE + " bytes, got " + data.length);
        }

        ByteBuffer buf = ByteBuffer.wrap(data).order(ByteOrder.BIG_ENDIAN);

        int magic = buf.get() & 0xFF; // Unsigned byte conversion
        if (magic != MAGIC_BYTE) {
            throw new IllegalArgumentException(
                    "Invalid magic byte: 0x" + Integer.toHexString(magic));
        }

        int flags = buf.get() & 0xFF;
        int droneId = buf.getShort() & 0xFFFF;
        long seqNum = Integer.toUnsignedLong(buf.getInt());
        long timestampMs = buf.getLong();

        float posX = buf.getFloat();
        float posY = buf.getFloat();
        float posZ = buf.getFloat();

        float velX = buf.getFloat();
        float velY = buf.getFloat();
        float velZ = buf.getFloat();

        float accX = buf.getFloat();
        float accY = buf.getFloat();
        float accZ = buf.getFloat();

        return new TelemetryPacket(
                magic, flags, droneId, seqNum, timestampMs,
                posX, posY, posZ, velX, velY, velZ, accX, accY, accZ
        );
    }
}