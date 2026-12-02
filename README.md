# CANalyst-II Linux Toolkit

Linux userspace toolkit and Agent-friendly CLI for the **Chuangxin Tech (创芯科技) CANalyst-II** dual-channel USB-CAN analyzer (`04d8:0053`), powered by `python-can[canalystii]` and `pyusb`/`libusb` — **no proprietary vendor `.so` required**.

> For AI Agents operating this repository, see [`AGENTS.md`](./AGENTS.md).

## Hardware Summary

| Item | Specification |
| :--- | :--- |
| Model | Chuangxin Tech `CANalyst-II` (USB `04d8:0053`) |
| Channels | 2 × High-Speed CAN (`CAN0` / `CAN1`), 3000V isolated |
| Protocol | Classic CAN 2.0A / 2.0B (up to 1 Mbps, max 8 bytes/frame) |
| CAN FD | Not supported (hardware limitation) |
| Linux Driver | Userspace `libusb-1.0` + `pyusb` + `python-can[canalystii]` |

## Project Structure

```text
.
├── AGENTS.md               # Operating guide & gotchas for AI Agents
├── README.md               # Project documentation
├── pyproject.toml          # uv / Python 3.11+ dependencies
├── uv.lock                 # Locked dependency versions
├── verify_can.py           # End-to-end hardware & python-can verification
├── can_cli.py              # JSON-capable CLI (info / selftest / send / recv)
└── udev/
    └── 99-canalyst.rules   # Non-root USB permission rule for 04d8:0053
```

## Quick Setup (Linux)

### 1. System dependency (`libusb`)
- **Arch Linux**: `sudo pacman -S libusb`
- **Ubuntu / Debian**: `sudo apt install -y libusb-1.0-0`

### 2. USB permissions (one-time, avoids `sudo`)
```bash
sudo cp udev/99-canalyst.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger --attr-match=idVendor=04d8 --attr-match=idProduct=0053
```

### 3. Install Python dependencies with `uv`
```bash
uv sync
```

### 4. Verify hardware
```bash
uv run python verify_can.py
```

## CLI Usage

```bash
# Check USB device presence (JSON)
uv run python can_cli.py info

# Hardware self-test loopback on CAN0 & CAN1 (JSON)
uv run python can_cli.py selftest --bitrate 500000

# Send a CAN frame on CAN0
uv run python can_cli.py send --channel 0 --bitrate 500000 --id 0x123 --data "11 22 33 44 55 66 77 88"

# Receive CAN frames (JSON output, 3 seconds)
uv run python can_cli.py recv --channel 0 --bitrate 500000 --duration 3 --json
```

## Python Example

```python
import can

with can.Bus(interface="canalystii", channel=0, bitrate=500000) as bus:
    bus.send(can.Message(arbitration_id=0x123, data=[1, 2, 3, 4], is_extended_id=False))
    msg = bus.recv(timeout=1.0)
    print(msg)
```
