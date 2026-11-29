#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["ltchiptool"]
# ///
"""Serial flasher for Tuya S06 (T1-3S / BK7238) IR Blasters running ESPHome.

Why a custom flasher instead of plain `ltchiptool flash write`?
Newer Tuya S06 boards (PCB `S06-CB3S V1.3 2025-10-22` with T1-3S / BK7238) ship
with a Puya P25Q16H 2 MiB flash chip (JEDEC ID 0x85 0x20 0x15) that frequently
hangs mid-flash on 4K `CMD_FlashWrite4K` writes over UART.

This script:
  - Auto-detects ESPHome's compiled `firmware.uf2` (or accepts any `.uf2` /
    `firmware.bin` / `.crc.bin` path) and extracts the 0x011000 app partition.
  - Uses `bk7231tools`' native `BK7231Serial.connect()` at 115200 baud for
    reliable linking over pogo pins.
  - Writes 256-byte `CMD_FlashWrite` chunks by default (~0.54s per 4K sector —
    virtually identical to 4K speed while avoiding the 0x0B7000 4K-write hang).
  - Skips already-matching 4K sectors by on-chip CRC32 for instant resume (and
    faster reflashing when changing Wi-Fi credentials).
  - Prompts to reconnect automatically if a pogo pin slips mid-flash, verifies
    the full on-chip CRC32, and reboots straight into ESPHome.

Usage:
    uv run flasher/flash_s06.py
    uv run flasher/flash_s06.py path/to/firmware.uf2 --port /dev/cu.usbserial-0001
"""

from __future__ import annotations

import argparse
import glob
import sys
import time
from pathlib import Path
from zlib import crc32

import ltchiptool  # noqa: F401  # must be imported before uf2tool to avoid circular import
from bk7231tools.serial import BK7231Serial
from bk7231tools.serial.base import EraseSize
from bk7231tools.serial.base.packets import (
    BkFlashWrite4KCmnd,
    BkFlashWriteCmnd,
)
from serial import SerialException
from serial.tools import list_ports
from uf2tool import UploadContext
from uf2tool.models import UF2
from uf2tool.models.enums import OTAScheme

APP_START = 0x011000
UF2_MAGIC = b"UF2\n"
REPO_ROOT = Path(__file__).resolve().parent.parent
SILABS_VID = 0x10C4  # Silicon Labs CP210x
USB_UART_VIDS = {
    0x10C4,  # Silicon Labs CP210x
    0x1A86,  # WCH CH340 / CH341 / CH9102
    0x0403,  # FTDI FT232R / FT2232
    0x067B,  # Prolific PL2303
}


def detect_port() -> str:
    """Auto-detect a connected USB-to-UART adapter across macOS, Linux, and Windows."""
    ports = list(list_ports.comports())

    # Prefer known USB-UART bridges (CP2102 first), skipping Bluetooth / debug ports.
    candidates = [
        p
        for p in ports
        if p.vid in USB_UART_VIDS
        or any(
            hint in (p.device or "").lower()
            for hint in ("usbserial", "slab_usbtouart", "ttyusb", "ttyacm")
        )
    ]
    # On macOS, prefer /dev/cu.* over /dev/tty.*
    candidates.sort(
        key=lambda p: (
            0 if p.vid == SILABS_VID else 1,
            0 if p.device.startswith("/dev/cu.") else 1,
            p.device,
        )
    )

    if len(candidates) == 1:
        return candidates[0].device
    if len(candidates) > 1:
        if candidates[0].vid == SILABS_VID and sum(p.vid == SILABS_VID for p in candidates) == 1:
            return candidates[0].device
        listing = "\n".join(f"  - {p.device} ({p.description})" for p in candidates)
        sys.exit(f"Multiple USB-UART adapters found. Pass --port explicitly:\n{listing}")

    # Fallback glob for environments where pyserial metadata is sparse.
    fallback = sorted(
        glob.glob("/dev/cu.usbserial-*")
        + glob.glob("/dev/cu.SLAB_USBtoUART*")
        + glob.glob("/dev/ttyUSB*")
        + glob.glob("/dev/ttyACM*")
    )
    if fallback:
        return fallback[0]

    sys.exit(
        "No USB-UART adapter found. Connect your CP2102 adapter (and install Silicon Labs "
        "VCP drivers if needed), or specify the port explicitly with --port."
    )


def detect_firmware() -> Path:
    """Find the most recently compiled ESPHome firmware.uf2 in this repository."""
    default_candidates = [
        REPO_ROOT / "esphome/.esphome/build/s06-ir-blaster/.pioenvs/s06-ir-blaster/firmware.uf2",
        Path("esphome/.esphome/build/s06-ir-blaster/.pioenvs/s06-ir-blaster/firmware.uf2"),
    ]
    for candidate in default_candidates:
        if candidate.is_file():
            return candidate

    found = sorted(
        {
            p.resolve()
            for root in (REPO_ROOT / "esphome/.esphome/build", Path(".esphome/build"))
            if root.is_dir()
            for p in root.glob("*/.pioenvs/*/firmware.uf2")
            if p.is_file()
        },
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if len(found) == 1:
        return found[0]
    if len(found) > 1:
        listing = "\n".join(f"  - {p}" for p in found)
        sys.exit(
            f"Multiple compiled firmware.uf2 files found. Pass one explicitly:\n{listing}"
        )

    sys.exit(
        "No compiled firmware.uf2 found. Compile ESPHome first:\n"
        "  cp esphome/secrets.yaml.example esphome/secrets.yaml   # edit Wi-Fi & keys\n"
        "  uvx --python 3.12 esphome compile esphome/s06-ir-blaster.yaml"
    )


def load_firmware(path: Path) -> tuple[bytes, str]:
    """Load a BK72xx app image from a UF2 archive or raw .crc.bin file."""
    if not path.is_file():
        sys.exit(f"Firmware file not found: {path}")

    header = path.read_bytes()[:4]
    if header == UF2_MAGIC:
        with path.open("rb") as f:
            uf2 = UF2(f)
            uf2.read(block_tags=False)
            ctx = UploadContext(uf2)
            parts = ctx.collect_data(OTAScheme.FLASHER_SINGLE)

        if APP_START not in parts:
            offsets = ", ".join(f"0x{off:06X}" for off in sorted(parts)) or "none"
            sys.exit(
                f"UF2 file {path} does not contain an app partition at 0x{APP_START:06X} "
                f"(found: {offsets}). Make sure it was built with `bk72xx: board: t1-3s`."
            )

        data = parts[APP_START].getvalue()
        board = getattr(ctx, "board_name", None) or "unknown"
        return data, f"UF2 (board={board}, extracted 0x{APP_START:06X})"

    data = path.read_bytes()
    if not data:
        sys.exit(f"Firmware file is empty: {path}")
    return data, "raw .crc.bin"


def write_sector(
    bk: BK7231Serial,
    addr: int,
    blk: bytes,
    preferred_chunk: str = "256",
) -> str:
    """Write one 4 KiB sector using 256B/128B/64B CMD_FlashWrite (or optional 4K).

    Raises ValueError if the bootloader stops responding (caller can reconnect
    and retry with a smaller chunk size).
    """
    if preferred_chunk == "4k":
        bk.flash_erase_block(addr, EraseSize.SECTOR_4K)
        try:
            bk.command(BkFlashWrite4KCmnd(addr, blk))
            bk.check_crc(addr, blk)
            return "4K"
        except ValueError as e4k:
            bk.drain()
            print(
                f"  [0x{addr:06X}] 4K write failed ({e4k}); falling back to smaller chunks...",
                flush=True,
            )
            chunk_sizes = (256, 128, 64)
    else:
        start = int(preferred_chunk)
        chunk_sizes = tuple(s for s in (256, 128, 64) if s <= start)

    for chunk_size in chunk_sizes:
        sub = 0
        try:
            bk.drain()
            bk.flash_erase_block(addr, EraseSize.SECTOR_4K)
            for sub in range(0, 4096, chunk_size):
                chunk = blk[sub : sub + chunk_size]
                if chunk.strip(b"\xff"):
                    bk.command(BkFlashWriteCmnd(addr + sub, chunk))
            bk.check_crc(addr, blk)
            return f"{chunk_size}B"
        except ValueError as e:
            bk.drain()
            print(
                f"  [0x{addr + sub:06X}] {chunk_size}B write failed ({e})",
                flush=True,
            )
            if "No response received" in str(e):
                # BK7238 ROM bootloader wedged (e.g. Puya P25Q16H 4K-write hang):
                # fail fast so caller can prompt for CEN->GND reset and resume.
                raise

    raise ValueError(
        f"Failed to write sector 0x{addr:06X} with {', '.join(f'{c}B' for c in chunk_sizes)} chunks"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Flash ESPHome firmware (.uf2 or .crc.bin) onto a Tuya S06 (T1-3S / BK7238).",
    )
    parser.add_argument(
        "firmware",
        nargs="?",
        type=Path,
        default=None,
        help="Path to compiled ESPHome firmware (.uf2, firmware.bin, or .crc.bin). Auto-detected if omitted.",
    )
    parser.add_argument(
        "-p",
        "--port",
        default=None,
        help="Serial port (e.g. /dev/cu.usbserial-0001, /dev/ttyUSB0, COM3). Auto-detected if omitted.",
    )
    parser.add_argument(
        "-b",
        "--baud",
        type=int,
        default=115200,
        help="Flashing baud rate (default: 115200; safest over pogo pins).",
    )
    parser.add_argument(
        "-c",
        "--chunk-size",
        choices=("256", "128", "64", "4k"),
        default="256",
        help="Flash write chunk mode (default: 256 = avoids BK7238/P25Q16H 4K hang at ~same speed).",
    )
    parser.add_argument(
        "-t",
        "--timeout",
        type=float,
        default=180.0,
        help="Bootloader link timeout in seconds (default: 180).",
    )
    parser.add_argument(
        "--no-reboot",
        action="store_true",
        help="Do not reboot the chip automatically after verification.",
    )
    return parser.parse_args()


def open_link(port: str, baud: int, timeout: float, prompt: str) -> BK7231Serial:
    """Open serial link, connect to BK72xx bootloader, and unprotect flash."""
    print(prompt, flush=True)
    bk = BK7231Serial(
        port=port,
        baudrate=baud,
        link_baudrate=115200,
        link_timeout=timeout,
        cmnd_timeout=3.0,
    )
    bk.info = lambda *msg: print(" ", *msg, flush=True)
    try:
        bk.connect()
        print(
            f"Linked! Chip: {bk.chip_type} | Bootloader: {bk.bootloader_type} | Flash: {bk.flash_params}",
            flush=True,
        )
        bk.flash_unprotect()
        return bk
    except Exception:
        bk.close()
        raise


def main() -> int:
    args = parse_args()
    fw_path = args.firmware or detect_firmware()
    full_data, source_desc = load_firmware(fw_path)
    port = args.port or detect_port()
    chunk_mode = args.chunk_size

    print(f"Firmware: {fw_path} ({len(full_data):,} bytes, {source_desc})", flush=True)
    print(f"Port:     {port} @ {args.baud} baud (chunk mode: {chunk_mode})", flush=True)

    bk: BK7231Serial | None = None
    try:
        bk = open_link(
            port=port,
            baud=args.baud,
            timeout=args.timeout,
            prompt=(
                f"Waiting for BK7238 bootloader (timeout {args.timeout:.0f}s) — "
                "tap CEN (Pin 3) -> GND or power-cycle USB..."
            ),
        )

        total = len(full_data)
        end_addr = APP_START + total
        t0 = time.time()
        skipped = 0
        written = 0
        addr = APP_START
        sector_failures: dict[int, int] = {}

        while addr < end_addr:
            off = addr - APP_START
            blk = full_data[off : off + 4096]
            if len(blk) < 4096:
                blk += b"\xff" * (4096 - len(blk))

            try:
                if bk.read_flash_range_crc(addr, addr + 4096) == crc32(blk):
                    skipped += 1
                    addr += 4096
                    continue

                mode = write_sector(bk, addr, blk, preferred_chunk=chunk_mode)
            except ValueError as err:
                msg = str(err)
                if "No response received" not in msg and "Incomplete response" not in msg:
                    raise
                sector_failures[addr] = sector_failures.get(addr, 0) + 1
                # Always drop out of 4K immediately; for 256B/128B only step down if
                # the same sector fails twice (a single drop is usually a pogo pin bump).
                if chunk_mode == "4k":
                    chunk_mode = "256"
                elif sector_failures[addr] >= 2:
                    if chunk_mode == "256":
                        chunk_mode = "128"
                    elif chunk_mode == "128":
                        chunk_mode = "64"
                print(
                    f"\n⚠️  Bootloader link lost at 0x{addr:06X} ({msg}).",
                    flush=True,
                )
                bk.close()
                bk = None
                bk = open_link(
                    port=port,
                    baud=args.baud,
                    timeout=args.timeout,
                    prompt=(
                        f"Re-seat jig & tap CEN (Pin 3) -> GND (or power-cycle USB) to resume at "
                        f"0x{addr:06X} using {chunk_mode}B chunks..."
                    ),
                )
                continue

            written += 1
            pct = min(100.0, (addr + 4096 - APP_START) * 100.0 / total)
            if written == 1 or written % 10 == 0 or addr + 4096 >= end_addr:
                print(
                    f"  0x{addr:06X} [{pct:5.1f}%] ({mode}, {time.time() - t0:4.1f}s)",
                    flush=True,
                )
            addr += 4096

        print(
            f"Sectors written: {written}, skipped (already matching): {skipped}. "
            "Verifying full CRC32...",
            flush=True,
        )
        bk.check_crc(APP_START, full_data)
        print(f"100% CRC32 verified in {time.time() - t0:.1f}s!", flush=True)

        if not args.no_reboot:
            print("Rebooting into ESPHome...", flush=True)
            bk.reboot_chip()
            print("Done! Device rebooted into ESPHome.", flush=True)
    except SerialException as err:
        print(
            f"\n❌ Serial connection lost ({err}).\n"
            "   Re-seat your CP2102 USB adapter and re-run — already-written sectors will be skipped automatically.",
            file=sys.stderr,
        )
        return 1
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130
    finally:
        if bk is not None:
            bk.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
