#!/usr/bin/env python3
"""Agent-friendly CLI for CANalyst-II (04d8:0053) on Linux."""

import argparse
import json
import sys
import time
import usb.core
import usb.util
import canalystii
import can


def parse_data(data_str: str) -> list[int]:
    if not data_str.strip():
        return []
    tokens = data_str.replace(",", " ").split()
    return [int(t, 16) for t in tokens]


def cmd_info(args: argparse.Namespace) -> int:
    usb_dev = usb.core.find(idVendor=0x04D8, idProduct=0x0053)
    if usb_dev is None:
        result = {"found": False, "error": "USB device 04d8:0053 not found"}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1
    result = {
        "found": True,
        "bus": usb_dev.bus,
        "address": usb_dev.address,
        "vid": f"0x{usb_dev.idVendor:04x}",
        "pid": f"0x{usb_dev.idProduct:04x}",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_selftest(args: argparse.Namespace) -> int:
    dev = canalystii.CanalystDevice(bitrate=args.bitrate)
    results = {}
    ok = True
    try:
        for ch in (0, 1):
            dev.flush_tx_buffer(ch)
            payload = (0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x80 + ch)
            msg = canalystii.Message(
                can_id=0x123 + ch,
                timestamp=0,
                time_flag=0,
                send_type=2,  # hardware self-test
                remote=False,
                extended=False,
                data_len=8,
                data=payload,
            )
            dev.send(ch, [msg])
            time.sleep(0.1)
            rx = dev.receive(ch)
            matched = any(
                f.can_id == msg.can_id and tuple(f.data[: f.data_len]) == payload
                for f in rx
            )
            results[f"can{ch}"] = {
                "ok": matched,
                "rx_count": len(rx),
                "frames": [
                    {
                        "id": f"0x{f.can_id:X}",
                        "dlc": f.data_len,
                        "data": [f"0x{b:02X}" for b in f.data[: f.data_len]],
                    }
                    for f in rx
                ],
            }
            if not matched:
                ok = False
    finally:
        dev.stop(0)
        dev.stop(1)
        usb.util.dispose_resources(dev._dev)

    print(json.dumps({"ok": ok, "bitrate": args.bitrate, "channels": results}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


def cmd_send(args: argparse.Namespace) -> int:
    arb_id = int(args.id, 0)
    data = parse_data(args.data)
    with can.Bus(interface="canalystii", channel=args.channel, bitrate=args.bitrate) as bus:
        msg = can.Message(
            arbitration_id=arb_id,
            data=data,
            is_extended_id=args.extended,
            is_remote_frame=args.remote,
        )
        bus.send(msg)
    print(json.dumps({
        "ok": True,
        "channel": args.channel,
        "bitrate": args.bitrate,
        "id": f"0x{arb_id:X}",
        "extended": args.extended,
        "data": [f"0x{b:02X}" for b in data],
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_recv(args: argparse.Namespace) -> int:
    channels = [int(c.strip()) for c in str(args.channel).split(",")]
    frames = []
    deadline = time.monotonic() + args.duration
    with can.Bus(interface="canalystii", channel=channels, bitrate=args.bitrate) as bus:
        while time.monotonic() < deadline:
            remaining = max(0.01, deadline - time.monotonic())
            msg = bus.recv(timeout=min(0.2, remaining))
            if msg is not None:
                frame = {
                    "timestamp": msg.timestamp,
                    "channel": msg.channel,
                    "id": f"0x{msg.arbitration_id:X}",
                    "extended": msg.is_extended_id,
                    "remote": msg.is_remote_frame,
                    "dlc": msg.dlc,
                    "data": [f"{b:02X}" for b in msg.data],
                }
                frames.append(frame)
                if not args.json:
                    print(f"[{frame['timestamp']:.6f}] ch={frame['channel']} ID={frame['id']} "
                          f"DLC={frame['dlc']} Data={' '.join(frame['data'])}")
                if args.count and len(frames) >= args.count:
                    break
    if args.json:
        print(json.dumps({"count": len(frames), "frames": frames}, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="CANalyst-II CLI tool")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_info = sub.add_parser("info", help="Check USB device presence")
    p_info.set_defaults(func=cmd_info)

    p_self = sub.add_parser("selftest", help="Run hardware self-test loopback on CAN0 & CAN1")
    p_self.add_argument("--bitrate", type=int, default=500000)
    p_self.set_defaults(func=cmd_selftest)

    p_send = sub.add_parser("send", help="Send a single CAN frame")
    p_send.add_argument("--channel", type=int, default=0, choices=[0, 1])
    p_send.add_argument("--bitrate", type=int, default=500000)
    p_send.add_argument("--id", required=True, help="CAN ID, e.g. 0x123")
    p_send.add_argument("--data", default="", help="Hex bytes separated by space, e.g. '11 22 33 44'")
    p_send.add_argument("--extended", action="store_true")
    p_send.add_argument("--remote", action="store_true")
    p_send.set_defaults(func=cmd_send)

    p_recv = sub.add_parser("recv", help="Receive CAN frames")
    p_recv.add_argument("--channel", default="0", help="Channel index or comma-separated list, e.g. 0 or 0,1")
    p_recv.add_argument("--bitrate", type=int, default=500000)
    p_recv.add_argument("--duration", type=float, default=3.0, help="Listen duration in seconds")
    p_recv.add_argument("--count", type=int, default=0, help="Stop after N frames (0 = unlimited)")
    p_recv.add_argument("--json", action="store_true", help="Output JSON")
    p_recv.set_defaults(func=cmd_recv)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
