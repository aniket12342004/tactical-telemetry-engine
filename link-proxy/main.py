import random
import socket
import threading

LISTEN_IP = "127.0.0.1"
LISTEN_PORT = 5000          # Python Edge Node sends here

TARGET_IP = "127.0.0.1"
TARGET_PORT = 5001          # Java Ground Station listens here

PACKET_LOSS_RATE = 0.40     # Drop 40% of all packets (simulated jamming)
MIN_DELAY_MS = 50           # Minimum radio lag
MAX_DELAY_MS = 250          # Maximum radio lag (random jitter causes out-of-order delivery!)


def main():
    in_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    in_sock.bind((LISTEN_IP, LISTEN_PORT))
    in_sock.settimeout(0.5)  # Lets Windows respond to Ctrl+C immediately

    out_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    received = 0
    dropped = 0
    forwarded = 0

    print(f"[BAD RADIO PROXY] Listening on UDP {LISTEN_PORT} -> Forwarding to {TARGET_PORT}")
    print(f"[BAD RADIO PROXY] Sabotage Profile: {int(PACKET_LOSS_RATE * 100)}% loss | {MIN_DELAY_MS}-{MAX_DELAY_MS}ms jitter\n")

    def forward_after_delay(data: bytes, pkt_num: int, delay_ms: int):
        out_sock.sendto(data, (TARGET_IP, TARGET_PORT))
        print(f"[FWD  #{pkt_num:3d}] Delivered after {delay_ms:3d}ms lag")

    try:
        while True:
            try:
                data, _ = in_sock.recvfrom(1024)
            except socket.timeout:
                continue  # Loops back so Windows can catch Ctrl+C

            received += 1

            # 1. Randomly drop 40% of packets
            if random.random() < PACKET_LOSS_RATE:
                dropped += 1
                print(f"[DROP #{received:3d}] Jammed! (Total dropped: {dropped}/{received})")
                continue

            # 2. Randomly delay surviving packets (creates real out-of-order UDP!)
            delay_ms = random.randint(MIN_DELAY_MS, MAX_DELAY_MS)
            forwarded += 1
            timer = threading.Timer(delay_ms / 1000.0, forward_after_delay, args=[data, received, delay_ms])
            timer.daemon = True
            timer.start()
    except KeyboardInterrupt:
        print(f"\n[BAD RADIO PROXY] Stopped. Stats: {forwarded} forwarded, {dropped} dropped out of {received}.")
    finally:
        in_sock.close()
        out_sock.close()


if __name__ == "__main__":
    main()