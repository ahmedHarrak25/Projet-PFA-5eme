import argparse
import json
import socket
import struct
import time


def main():
    p = argparse.ArgumentParser(description="Simulateur TCP IoT")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=9000)
    p.add_argument("--device-id", type=int, required=True)
    p.add_argument("--framing", choices=["raw", "newline", "length_prefixed"], default="length_prefixed")
    p.add_argument("--value", type=float, default=12.0)
    p.add_argument("--metric-key", default="speed")
    p.add_argument("--interval", type=float, default=2.0)
    p.add_argument("--count", type=int, default=1)
    args = p.parse_args()

    for i in range(args.count):
        payload = json.dumps({args.metric_key: args.value}).encode("utf-8")
        frame = struct.pack(">I", args.device_id) + payload
        if args.framing == "length_prefixed":
            wire = struct.pack(">I", len(frame)) + frame
        elif args.framing == "newline":
            wire = frame + b"\n"
        else:
            wire = frame

        with socket.create_connection((args.host, args.port), timeout=5) as s:
            s.sendall(wire)
            if args.framing == "raw":
                s.shutdown(socket.SHUT_WR)
            try:
                s.settimeout(2)
                resp = s.recv(1024)
                if resp:
                    print(resp.decode("utf-8", errors="replace").strip())
            except Exception:
                pass
        if i < args.count - 1:
            time.sleep(args.interval)


if __name__ == "__main__":
    main()
