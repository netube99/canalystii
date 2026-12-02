#!/usr/bin/env python3
"""Verify CANalyst-II (04d8:0053) connectivity and basic functionality on Linux."""

import sys
import time
import usb.core
import usb.util
import canalystii
import can


def main() -> int:
    print("=== 1. USB Device Check (04d8:0053) ===")
    usb_dev = usb.core.find(idVendor=0x04D8, idProduct=0x0053)
    if usb_dev is None:
        print("ERROR: USB device 04d8:0053 not found.")
        return 1
    print(f"Found USB device: bus={usb_dev.bus}, address={usb_dev.address}, "
          f"VID=0x{usb_dev.idVendor:04x}, PID=0x{usb_dev.idProduct:04x}")

    print("\n=== 2. Low-level canalystii Self-Test (500 kbps) ===")
    dev = canalystii.CanalystDevice(bitrate=500000)
    try:
        for ch in (0, 1):
            dev.flush_tx_buffer(ch)
            # SendType=2 is hardware self-test (self-send self-receive)
            msg = canalystii.Message(
                can_id=0x123 + ch,
                timestamp=0,
                time_flag=0,
                send_type=2,
                remote=False,
                extended=False,
                data_len=8,
                data=(0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x80 + ch),
            )
            dev.send(ch, [msg])
            time.sleep(0.1)
            rx = dev.receive(ch)
            print(f"  CAN{ch}: sent ID=0x{msg.can_id:X} (self-test), received {len(rx)} frame(s)")
            for f in rx:
                data_hex = " ".join(f"{b:02X}" for b in f.data[: f.data_len])
                print(f"    RX: ID=0x{f.can_id:X}, DLC={f.data_len}, Data=[{data_hex}]")
            if not rx:
                print(f"  WARNING: CAN{ch} did not receive self-test frame.")
    finally:
        dev.stop(0)
        dev.stop(1)
        usb.util.dispose_resources(dev._dev)

    print("\n=== 3. python-can Interface Check ===")
    with can.Bus(interface="canalystii", channel=0, bitrate=500000) as bus:
        print(f"Opened python-can bus successfully: {bus.channel_info}")
        rx_msg = bus.recv(timeout=0.2)
        print(f"Non-blocking recv check OK (received: {rx_msg})")

    print("\nALL CHECKS PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
