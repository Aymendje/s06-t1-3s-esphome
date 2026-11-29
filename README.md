# Tuya S06 (T1-3S / BK7238) — Solderless ESPHome Conversion

Convert cheap Tuya **S06** Wi-Fi IR blasters (`S06-CB3S V1.3` PCB with a **`T1-3S` / `BK7238`** module) to 100% local **ESPHome + Home Assistant** control — **with zero soldering**.

<p align="center">
  <img src="images/flashing-setup.jpg" alt="Complete solderless flashing setup: CP2102 USB-to-TTL adapter wired to the 3D-printed pogo-pin jig on an S06 PCB powered via Micro-USB" width="760">
</p>

## What's Included

- **Parametric 3D-printed pogo-pin jig** ([`hardware/pogo-jig/`](hardware/pogo-jig/)) — OpenSCAD source + ready-to-slice STLs for both the snap-fit jig (`s06-pogo-jig.stl`) and a 5-size bore calibration strip (`bore-fit-strip.stl`).
- **Reliable BK7238 / Puya `P25Q16H` serial flasher** ([`flasher/flash_s06.py`](flasher/flash_s06.py)) — auto-detects both your CP2102 port and compiled ESPHome `firmware.uf2`, writes in 256-byte chunks to avoid the `0x0B7000` 4K-write hang, skips matching CRC32 sectors for instant resume, auto-prompts to reconnect on pin slips, verifies full on-chip CRC32, and reboots into ESPHome.
- **Verified ESPHome configs & Home Assistant examples** ([`esphome/`](esphome/)) — verified GPIO map extracted from decrypted stock Tuya `user_param_key`, batch-ready `name_add_mac_suffix: true`, generic NEC / Pronto / Raw IR actions, and a complete HDMI/KVM button example.

### Quick Start (TL;DR)

Once the pogo jig is printed and wired (**`TXD → RX1`**, **`RXD → TX1`**, **`GND → GND`**, and S06 powered via a **5 V USB-A** wall charger):

```bash
cp esphome/secrets.yaml.example esphome/secrets.yaml   # add your 2.4 GHz Wi-Fi & keys
uvx --python 3.12 esphome compile esphome/s06-ir-blaster.yaml
uv run flasher/flash_s06.py                            # tap CEN (Pin 3) -> GND when prompted
```

---

## Supported Hardware

| Field | Value |
|---|---|
| Product | Tuya Wi-Fi Infrared Remote Control — **Model `S06`** |
| Batch / FCC ID | Batch `A2604` / FCC ID `2ANK8-S06` |
| Power / IR | DC 5 V / 1 A (Micro-USB or USB-C depending on unit), 38 kHz IR TX + RX |
| PCB Revision | **`S06-CB3S V1.3` (`2025-10-22`)**, 45 × 45 mm, 1.6 mm thick |
| Wireless Module | **`T1-3S`** (Beken **BK7238** — pin-compatible replacement for CB3S) |
| SPI Flash | **Puya `P25Q16H`** (2 MiB, JEDEC ID `0x85 0x20 0x15`) |
| Bootloader | `BK7238_T1_2_0_0` |

> [!NOTE]
> Even though the PCB silkscreen reads `S06-CB3S V1.3`, newer production batches ship with a **T1-3S (BK7238)** module rather than a CB3S (BK7231N). Pop the bottom cover off (no screws — pry gently around the seam with a plastic spudger) and verify `T1-3S` on the RF shield before flashing.

| Bottom Casing Label | Bare PCB (`S06-CB3S V1.3` / `T1-3S`) |
| :---: | :---: |
| <img src="images/s06-casing-label.jpg" alt="S06 bottom label showing Model S06 and FCC ID 2ANK8-S06" width="340"> | <img src="images/s06-pcb-top.jpg" alt="S06-CB3S V1.3 2025-10-22 PCB with T1-3S module" width="340"> |

### Verified GPIO Pinout

Extracted and verified from the decrypted stock Tuya `user_param_key` partition (`0x1F5000`):

| Function | T1-3S Pin | Silkscreen / Component | ESPHome Config |
|---|---|---|---|
| IR Transmitter (`infre`) | `P6` | `IR_LED` / `U3` → `LED1`–`LED6` | `remote_transmitter` (38 kHz, 50% duty) |
| IR Receiver (`infrr`) | `P26` | `IR_IN` / `U2` | `remote_receiver` (`inverted: true`, `pullup: true`) |
| Status LED (`wfst_pin`) | `P24` | `WIFI_LED` / `LED8` (blue) | `status_led` (`inverted: false`) |
| User / Reset Button (`reset_pin`) | `P9` | `KEY` (bottom tactile button) | `binary_sensor` (`inverted: true`, `pullup: true`) |
| UART1 RX (Flashing) | `P10` (`RX1`, Pin 15) | `RX1` test pad | Connect to CP2102 **`TXD`** |
| UART1 TX (Flashing) | `P11` (`TX1`, Pin 16) | `TX1` test pad | Connect to CP2102 **`RXD`** |
| Chip Enable / Reset | `CEN` (Pin 3) / `RST` (Pin 1) | Module top-edge castellated pads | Tap to **`GND`** (~0.2 s) to enter bootloader |

---

## Bill of Materials (BOM)

| Qty | Part | Specs / Notes | Example Link |
| :---: |---|---|---|
| 1+ | **Tuya S06 Wi-Fi IR Blaster** | `S06-CB3S V1.3` PCB with `T1-3S` (BK7238) module + 5 V USB-A wall charger & cable | [AliExpress (`1005006981165947`)](https://www.aliexpress.com/item/1005006981165947.html) |
| 1 | **CP2102 USB-to-TTL UART Adapter + Dupont Wires** | HiLetgo CP2102 5-pin module (`3V3`, `TXD`, `RXD`, `GND`, `+5V`) — **includes 5× female-to-female Dupont jumper wires** (any 3.3 V CP2102/FTDI adapter + F–F Dupont cables works) | [Amazon.ca (`B00LODGRV8`)](https://www.amazon.ca/dp/B00LODGRV8/) |
| 3 | **Spring Test Probe (Pogo) Pins** | MECCANIXITY 50 pcs: **1.3 mm tip**, **1.02 mm thimble**, **24.2 mm length**, **4.2 mm stroke** — the 1.02 mm thimble presses snugly into female Dupont headers with **no soldering** | [Amazon.ca (`B09T6Y9GVG`)](https://www.amazon.ca/dp/B09T6Y9GVG) |
| 1 | **3D-Printed Pogo-Pin Jig** | Printed in PLA or PETG (~10 g, no supports) | [`hardware/pogo-jig/s06-pogo-jig.stl`](hardware/pogo-jig/s06-pogo-jig.stl) |

> [!TIP]
> The CP2102 kit includes **5** female-to-female Dupont wires: 3 connect `TX1`, `RX1`, and `GND`, leaving 2 spares — use one spare wire to momentarily touch **`CEN` (Pin 3) → `GND`** to trigger the bootloader.

---

## 3D-Printed Pogo-Pin Jig

| Main Jig (`s06-pogo-jig.stl`) | Bore Fit Test Strip (`bore-fit-strip.stl`) |
| :---: | :---: |
| <img src="images/pogo-jig-render.png" alt="OpenSCAD render of the S06 pogo-pin jig" width="420"> | <img src="images/bore-fit-strip-render.png" alt="OpenSCAD render of the 1.6-2.0 mm bore calibration strip" width="360"> |

### Print Settings

- **Orientation:** Flat face down (as exported in the STL).
- **Supports:** None required.
- **Layer height / walls:** 0.20 mm layers, 3 perimeters, PLA or PETG.
- **Tolerance calibration (optional):** Print [`bore-fit-strip.stl`](hardware/pogo-jig/bore-fit-strip.stl) first (~10 minutes). It tests `1.6`, `1.7`, `1.8`, `1.9`, and `2.0 mm` bores at the exact `TX1`/`RX1` pitch. Pick the bore where your 1.3 mm-tip / 1.02 mm-thimble probes slide freely without wobbling (default in `s06-pogo-jig.stl` is `pin_bore = 1.60 mm`). To re-export with a different bore:

```bash
openscad -D 'part="jig"' -D 'pin_bore=1.70' -o s06-pogo-jig.stl hardware/pogo-jig/s06-pogo-jig.scad
```

### Jig Assembly

1. Drop **3 pogo pins** into the `TX1`, `RX1`, and `GND` tapered sleeves (spring tip pointing toward the PCB side).
2. Press a **female Dupont jumper connector** straight onto the 1.02 mm brass thimble of each pogo pin (snug friction fit — no solder needed).
3. Tuck the left edge of the S06 PCB under the **two fixed hooks**, then snap the remaining edges past the **flexible catches**.
4. **Check TX/RX clearance:** `TX1` and `RX1` are only ~2.5 mm apart. Make sure the two adjacent exposed pogo thimbles or Dupont pin sleeves cannot touch each other when compressed (a tiny sliver of Kapton/electrical tape or heat-shrink between them prevents shorts).

<p align="center">
  <img src="images/pogo-jig-mounted.jpg" alt="Close-up of the 3D-printed pogo-pin jig clamped onto the S06-CB3S V1.3 PCB" width="480">
</p>

---

## Wiring & Entering Bootloader Mode

<p align="center">
  <img src="images/s06-pinout-wiring.png" alt="Annotated S06-CB3S V1.3 pinout showing TX1, RX1, GND, CEN Pin 3, and RST Pin 1" width="560">
</p>

### Connections (TX and RX MUST be crossed!)

| CP2102 Adapter | S06 PCB (`T1-3S`) | Notes |
|---|---|---|
| **`TXD`** | **`RX1`** (Pin 15 pad) | Crossed: adapter TX → module RX |
| **`RXD`** | **`TX1`** (Pin 16 pad) | Crossed: adapter RX → module TX |
| **`GND`** | **`GND`** (pad beside `T1-3S`) | Common ground reference |
| `3V3` / `+5V` | **Leave disconnected** | Power the S06 from a 5 V **USB-A** wall charger/port to avoid brownouts |

> [!IMPORTANT]
> **USB-C units:** Some S06 batches ship with a USB-C port that omits the two 5.1 kΩ `CC1`/`CC2` pull-down resistors. Always power USB-C units with a **USB-A → USB-C cable** on a standard 5 V USB-A charger — a USB-C-to-C PD charger may supply 0 V and make the board look dead.

### Triggering the BK7238 UART Bootloader

Start the flasher first (it waits up to 3 minutes), then do **either** of the following:
- **Tap `CEN` (Pin 3) or `RST` (Pin 1) to `GND`** for ~0.2 seconds with a spare Dupont wire or tweezers, **or**
- **Unplug and replug** the S06 USB power cable.

The flasher links immediately on reset and begins writing.

---

## Flashing Guide

### Prerequisites

- [**`uv`**](https://docs.astral.sh/uv/) (recommended — handles Python 3.12, ESPHome, and `ltchiptool` automatically with zero manual virtualenv setup), *or* Python 3.10–3.12 with `pip`.
- **macOS / Windows CP2102 driver:** If `/dev/cu.usbserial-*` or `COMx` doesn't appear when you plug in the CP2102, install the [Silicon Labs CP210x VCP driver](https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers). Linux includes the `cp210x` kernel driver out of the box.

### Step 1 (Optional): Back Up Stock Tuya Firmware

If you ever want to inspect your board's factory Tuya config or revert to stock:

```bash
uvx --python 3.12 --with ltchiptool ltchiptool flash read bek7238 s06-stock-backup.bin
```

### Step 2: Create `secrets.yaml` and Compile ESPHome

```bash
cp esphome/secrets.yaml.example esphome/secrets.yaml
# Edit esphome/secrets.yaml with your 2.4 GHz Wi-Fi SSID/password, API key, and OTA password
# Tip: generate an API encryption key with: openssl rand -base64 32

uvx --python 3.12 esphome compile esphome/s06-ir-blaster.yaml
```

This builds `esphome/.esphome/build/s06-ir-blaster/.pioenvs/s06-ir-blaster/firmware.uf2`.

> [!TIP]
> Because `esphome/s06-ir-blaster.yaml` enables `name_add_mac_suffix: true`, **one compiled `firmware.uf2` can be flashed onto as many S06 units as you own** — each unit automatically announces itself with its unique MAC suffix (e.g. `s06-ir-blaster-a1b2c3.local`).

### Step 3: Flash Over Serial

`flash_s06.py` automatically finds both your CP2102 serial port and the compiled `firmware.uf2`:

```bash
uv run flasher/flash_s06.py
```

*(You can also pass an explicit `.uf2` / `.crc.bin` path or `--port` if needed.)*

<details>
<summary>Using plain <code>pip</code> / <code>venv</code> instead of <code>uv</code></summary>

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r flasher/requirements.txt
python flasher/flash_s06.py
```

</details>

When prompted (`Waiting for BK7238 bootloader...`), tap **`CEN` (Pin 3) → `GND`** (or power-cycle USB) and hold the jig steady for ~100 seconds:

```text
Firmware: .../firmware.uf2 (785,162 bytes, UF2 (board=t1-3s, extracted 0x011000))
Port:     /dev/cu.usbserial-0001 @ 115200 baud (chunk mode: 256)
Waiting for BK7238 bootloader (timeout 180s) — tap CEN (Pin 3) -> GND or power-cycle USB...
  BK72xx connected - protocol: FULL, chip: BK7238, bootloader: BK7238_T1_2_0_0, chip ID: 0x7238
Linked! Chip: 29240 | Bootloader: BkBootloaderType.BK7238_T1_2_0_0 | Flash: {'id': b'\x85 \x15', ..., 'size': 2097152}
  0x011000 [  0.5%] (256B,  0.6s)
  ...
  0x0D0000 [100.0%] (256B, 96.4s)
Sectors written: 192, skipped (already matching): 0. Verifying full CRC32...
100% CRC32 verified in 98.2s!
Rebooting into ESPHome...
Done! Device rebooted into ESPHome.
```

#### Why `flash_s06.py` instead of `ltchiptool flash write`?

Standard `ltchiptool flash write` uses 4 KiB `CMD_FlashWrite4K` writes, which can lock up the ROM bootloader mid-flash (commonly around `0x0B7000`) on the **BK7238 + Puya `P25Q16H`** flash combination. `flash_s06.py`:
1. Extracts the `0x011000` BK72xx app image straight out of ESPHome's `.uf2` (or accepts a raw `.crc.bin`).
2. Stays at **115200 baud** and writes **256-byte `CMD_FlashWrite` chunks** by default (~0.54 s per 4 KiB sector — nearly identical to 4K speed while avoiding the `0x0B7000` 4K-write hang).
3. Checks every 4 KiB sector's on-chip CRC32 before erasing — if a pogo pin slips at 85%, re-running skips all already-written sectors in seconds and resumes right where it left off.
4. Automatically prompts to reconnect and step down chunk size (`256B → 128B → 64B`) if the bootloader ever drops mid-flash.
5. Verifies the entire image via on-chip CRC32 and reboots straight into ESPHome.

### Step 4: Adopt in Home Assistant & Future OTA Updates

1. Disconnect the pogo jig and snap the S06 PCB back into its enclosure.
2. Home Assistant automatically discovers **`S06 IR Blaster`** (`s06-ir-blaster-xxxxxx`) under **Settings → Devices & Services → ESPHome**.
3. Enter your `api_encryption_key` from `esphome/secrets.yaml`.
4. All future firmware changes can be pushed wirelessly over Wi-Fi OTA — you never need to open the case again:

```bash
uvx --python 3.12 esphome run esphome/s06-ir-blaster.yaml
```

> [!TIP]
> **Reflashing to change Wi-Fi later?** Just update `esphome/secrets.yaml`, recompile, and either push over OTA (if the old network is still reachable) or clip the board back into the pogo jig and run `uv run flasher/flash_s06.py` — matching ESPHome sectors are automatically skipped, making reflashes even faster.

---

## Capturing & Sending IR Codes

The base config sets `remote_receiver: dump: all`, so you can capture codes from any physical remote immediately:

```bash
uvx --python 3.12 esphome logs esphome/s06-ir-blaster.yaml
```

Point your original remote at the S06 and press a button — ESPHome logs the decoded protocol (NEC address/command, Pronto hex, Samsung, Raw timings, etc.).

From there you can either:
- **Call Home Assistant actions directly** without re-flashing (see [`esphome/examples/home-assistant-scripts.yaml`](esphome/examples/home-assistant-scripts.yaml) for `send_ir_nec`, `send_ir_pronto`, and `send_ir_raw`), **or**
- **Bake dedicated Home Assistant buttons right onto the device** (see [`esphome/examples/kvm-switch.yaml`](esphome/examples/kvm-switch.yaml)).

---

## Troubleshooting

| Symptom | Likely Cause & Fix |
|---|---|
| USB-C S06 unit doesn't light up when plugged in | Many USB-C S06 batches omit the two **5.1 kΩ `CC1`/`CC2` pull-down resistors**, so USB-C-to-C PD chargers output 0 V. Use a **USB-A → USB-C cable** on a 5 V USB-A adapter. (Also note: once `0x011000` is erased during a partial flash, the LED stays off until flashing finishes — verify `3.3 V` on the `3V3` pad.) |
| Flasher never links (blue LED turns off on reset, then starts blinking normally ~3 s later) | **`TX` and `RX` are swapped** (must be crossed: `TXD → RX1`, `RXD → TX1`), or `GND` isn't making solid contact. Verify continuity from the T1-3S castellated pads to the CP2102 pins with a multimeter. |
| Immediate garbage / loopback echo when connecting | The `TX1` and `RX1` pogo barrels or Dupont pins are touching above the jig. Separate them with a tiny piece of tape or heat-shrink and verify no continuity between `TX` and `RX`. |
| Write fails or drops mid-flash | A pogo pin shifted while writing. Re-seat the jig and tap `CEN → GND` when prompted (or re-run `flash_s06.py`) — already-matching 4K sectors are skipped automatically so it resumes right where it left off. |
| `Serial connection lost` / `[Errno 6] Device not configured` | The CP2102 adapter (or USB-C dongle) briefly disconnected from your computer. Re-seat it firmly and re-run `uv run flasher/flash_s06.py` — already-written sectors will be skipped automatically. |
| `No USB-UART adapter found` | Install the Silicon Labs CP210x VCP driver (macOS/Windows), check your USB cable isn't charge-only, or pass `--port` explicitly. |
| Device boots into fallback AP (`s06-ir-blaster-xxxxxx`) | Verify your Wi-Fi network is **2.4 GHz** (BK7238 does not support 5 GHz) and double-check `wifi_ssid` / `wifi_password` in `esphome/secrets.yaml`. |

---

## Repository Structure

```text
.
├── LICENSE
├── README.md
├── esphome/
│   ├── s06-ir-blaster.yaml              # Generic ready-to-flash ESPHome config
│   ├── secrets.yaml.example             # Secrets template (copy to secrets.yaml)
│   └── examples/
│       ├── kvm-switch.yaml              # Custom NEC template buttons example
│       └── home-assistant-scripts.yaml  # HA script examples (NEC / Pronto / Raw)
├── flasher/
│   ├── flash_s06.py                     # BK7238/P25Q16H serial flasher (.uf2 & .crc.bin)
│   └── requirements.txt                 # pip alternative to `uv run`
├── hardware/
│   └── pogo-jig/
│       ├── s06-pogo-jig.scad            # Parametric OpenSCAD source
│       ├── s06-pogo-jig.stl             # Ready-to-print jig (pin_bore = 1.60 mm)
│       └── bore-fit-strip.stl           # 1.6–2.0 mm bore calibration test strip
└── images/
    ├── flashing-setup.jpg
    ├── s06-casing-label.jpg
    ├── s06-pcb-top.jpg
    ├── s06-pinout-wiring.png
    ├── pogo-jig-mounted.jpg
    ├── pogo-jig-render.png
    └── bore-fit-strip-render.png
```

## License

[MIT](LICENSE)
