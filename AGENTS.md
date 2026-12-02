# AGENTS.md — CANalyst-II Linux Operating Guide

This workspace (`~/aiwork/canalystii`) provides a ready-to-use Linux environment and CLI for operating a **Chuangxin Tech (创芯科技) CANalyst-II** dual-channel USB-CAN analyzer.

## 1. Hardware Identity & Hard Limits

- **Device**: Chuangxin Tech `CANalyst-II` (USB `04d8:0053`, Microchip VID / Chuangxin protocol)
- **Channels**: 2 independent high-speed CAN channels (`0` = CAN1, `1` = CAN2), 3000V three-way isolated
- **Protocol**: **Classic CAN 2.0A / 2.0B ONLY** (standard 11-bit & extended 29-bit IDs, data & remote frames, max **8 bytes/frame**)
- **Bitrate**: `10 kbps` – `1 Mbps` (software-configurable)
- **Hard limits (DO NOT assume otherwise)**:
  - **NO CAN FD support** (hardware does not support CAN FD frames or >8-byte payloads; connecting to an active CAN FD bus will cause bus errors).
  - **NOT a native Linux SocketCAN device** (no `can0`/`can1` network interfaces; do NOT run `ip link set can0`, `candump`, `cansend`, or `interface="socketcan"`).
  - **No vendor `.so` required**: uses the open-source pure-userspace `python-can[canalystii]` + `pyusb` + `libusb` stack.

## 2. Environment & Permissions

- **Runtime**: Always run commands via `uv` inside this directory (`cd ~/aiwork/canalystii && uv run python ...`).
- **Non-root USB access**: Configured via `/etc/udev/rules.d/99-canalyst.rules` (template in `udev/99-canalyst.rules`). **Do not use `sudo`** to run CAN scripts.
- If `USBError: [Errno 13] Access denied` occurs on a new host, install the udev rule:
  ```bash
  sudo cp udev/99-canalyst.rules /etc/udev/rules.d/
  sudo udevadm control --reload-rules
  sudo udevadm trigger --attr-match=idVendor=04d8 --attr-match=idProduct=0053
  ```

## 3. Preferred CLI Commands (JSON-friendly)

Use `can_cli.py` for quick diagnostics, sending, and capturing:

```bash
# Check USB presence (returns JSON)
uv run python can_cli.py info

# Hardware self-test loopback on CAN0 & CAN1 (no external wiring needed)
uv run python can_cli.py selftest --bitrate 500000

# Send a single frame (standard ID; add --extended for 29-bit ID)
uv run python can_cli.py send --channel 0 --bitrate 500000 --id 0x123 --data "11 22 33 44 55 66 77 88"

# Capture frames for N seconds in JSON format
uv run python can_cli.py recv --channel 0 --bitrate 500000 --duration 5 --json

# Capture both channels simultaneously
uv run python can_cli.py recv --channel 0,1 --bitrate 500000 --duration 5 --json
```

Full end-to-end environment check:
```bash
uv run python verify_can.py
```

## 4. Writing Custom Python Scripts

### Standard `python-can` pattern
```python
import can

with can.Bus(interface="canalystii", channel=0, bitrate=500000) as bus:
    bus.send(can.Message(arbitration_id=0x123, data=[0x01, 0x02], is_extended_id=False))
    msg = bus.recv(timeout=1.0)
```

### Low-level `canalystii` pattern (needed for hardware self-test `send_type=2` or custom timing)
```python
import canalystii
import usb.util

dev = canalystii.CanalystDevice(bitrate=500000)
try:
    ...
finally:
    dev.stop(0)
    dev.stop(1)
    usb.util.dispose_resources(dev._dev)
```

## 5. Critical Gotchas for Agents

1. **Exclusive USB Ownership (`Errno 16: Resource busy`)**:
   - Only **one process** (and one open `CanalystDevice` instance) can claim `04d8:0053` at a time.
   - Always use `with can.Bus(...)` so `shutdown()` runs on exit.
   - When using low-level `canalystii.CanalystDevice`, always call `usb.util.dispose_resources(dev._dev)` in `finally:` before opening another handle in the same process.
   - If a background capture script is still running, stop it before running another CAN command.
2. **Do Not Shadow `canalystii` Package Name**:
   - Keep `pyproject.toml` project name distinct (currently `canalystii-tools`) and do not create a local file/folder named `canalystii.py` or `canalystii/`, otherwise Python will shadow the PyPI `canalystii` package.
3. **Physical Bus Basics**:
   - Always verify bitrate matches the target bus (common: `125000`, `250000`, `500000`, `1000000`).
   - Check the 120Ω termination resistor DIP switches (`R1/R2`) on the analyzer when connecting to an isolated bench node.
   - A classic CAN frame sent on an unconnected channel with no other node to ACK will not be acknowledged (use `selftest` / `send_type=2` when testing without an external bus).

## 6. Recommended Libraries for Protocol & Data Analysis

Add on demand with `uv add <pkg>`:
- **DBC decoding/encoding**: `cantools`
- **Log recording / replay**: built into `python-can` (`.asc`, `.blf`, `.csv`, `.trc`)
- **UDS / ISO-TP (ISO 15765)**: `can-isotp`, `udsoncan`
- **CANopen**: `canopen`
- **Offline analysis & plotting**: `pandas`, `matplotlib`
