import struct
from dataclasses import dataclass

# ! = Big-Endian (Network Byte Order, zero hidden padding)
# B = uint8 (1B), H = uint16 (2B), I = uint32 (4B), Q = uint64 (8B), 9f = nine float32s (36B)
# Total = 1 + 1 + 2 + 4 + 8 + 36 = 52 bytes
PACKET_FMT = "!BBHIQ9f"
PACKET_SIZE = struct.calcsize(PACKET_FMT)
MAGIC_BYTE = 0xAA  # 170 in decimal — our "secret handshake" to reject junk data


@dataclass
class TelemetryPacket:
    flags: int          # 1 = State Update, 2 = Heartbeat, 3 = EMCON (Stealth)
    drone_id: int       # 0 to 65535
    seq_num: int        # Increments by 1 every packet (drops old/out-of-order UDP)
    timestamp_ms: int   # Epoch time in milliseconds (for radio lag compensation)
    pos_x: float
    pos_y: float
    pos_z: float
    vel_x: float
    vel_y: float
    vel_z: float
    acc_x: float
    acc_y: float
    acc_z: float
    magic: int = MAGIC_BYTE

    def to_bytes(self) -> bytes:
        return struct.pack(
            PACKET_FMT,
            self.magic,
            self.flags,
            self.drone_id,
            self.seq_num,
            self.timestamp_ms,
            self.pos_x, self.pos_y, self.pos_z,
            self.vel_x, self.vel_y, self.vel_z,
            self.acc_x, self.acc_y, self.acc_z,
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> "TelemetryPacket":
        if len(data) != PACKET_SIZE:
            raise ValueError(f"Expected {PACKET_SIZE} bytes, got {len(data)}")

        unpacked = struct.unpack(PACKET_FMT, data)
        if unpacked[0] != MAGIC_BYTE:
            raise ValueError(f"Invalid magic byte: {hex(unpacked[0])}")

        return cls(
            magic=unpacked[0],
            flags=unpacked[1],
            drone_id=unpacked[2],
            seq_num=unpacked[3],
            timestamp_ms=unpacked[4],
            pos_x=unpacked[5], pos_y=unpacked[6], pos_z=unpacked[7],
            vel_x=unpacked[8], vel_y=unpacked[9], vel_z=unpacked[10],
            acc_x=unpacked[11], acc_y=unpacked[12], acc_z=unpacked[13],
        )