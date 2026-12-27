import argparse
import json
import socket
import struct
import time


def main():
    p = argparse.ArgumentParser(description="Simulateur UDP IoT")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=9001)
    p.add_argument("--device-id", type=int, required=True)
    p.add_argument("--value", type=float, default=12.0)
    p.add_argument("--metric-key", default="speed")
    p.add_argument("--interval", type=float, default=2.0)
    p.add_argument("--count", type=int, default=1)
    args = p.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for i in range(args.count):
        payload = json.dumps({args.metric_key: args.value}).encode("utf-8")
        datagram = struct.pack(">I", args.device_id) + payload
        sock.sendto(datagram, (args.host, args.port))
        print(f"sent udp device={args.device_id} bytes={len(datagram)}")
        if i < args.count - 1:
            time.sleep(args.interval)
    sock.close()


if __name__ == "__main__":
    main()
