# BOYNIRSi — Boykisser Theme & Boot Logo Mod for FNIRSI 2C53T

A custom **Boykisser ("BOYNIRSi")** UI theme, 8-frame animated main menu icons, full-screen `320×240` boot splash, and `BOYNIRSi` firmware logo patch for the **FNIRSI 2C53T** (oscilloscope / multimeter / signal generator) running **[zombu4/fnirsi-2c53t-firmware-rewrite](https://github.com/zombu4/fnirsi-2c53t-firmware-rewrite)** (`v1.4.19`).

Built in the original dark gunmetal & electric-blue technical aesthetic — **zero firmware CPU instructions are modified**, factory calibration (`0x08006000`) is untouched, and everything is 100% reversible over USB without opening the case.

---

## Previews

### Live Hardware Screenshots (captured directly from the 2C53T LCD)
![Live 4-screen main menu collage](docs/live_menu.png)

### Boot Splash (`2:/LOGO/LOGO2C53T.jpg`, 320×240) & Animated Charging Screen (`162..167.jpg`)
![Boot splash and animated charging screen preview](docs/charging_preview.png)

### Embedded Animated Logo Patch (`FU**NIRSi` → `BOYNIRSi`)
Used on **Settings → About** and as the animated falling-dot boot logo when `LOGO2C53T.jpg` is not present:

![Boot logo comparison](docs/logo_comparison.png)

### Full Theme Sheet (USB Sharing Screen, Menu Animations & Charging Screen)
![Full theme preview](docs/theme_preview.png)

---

## What's Included

| Path | Description |
|---|---|
| `ui/` | **52 modified baseline 4:4:4 JPEGs** (`36.jpg`, `43..54.jpg`, `87.jpg`, `162..167.jpg`, `168..199.jpg`): 4 distinct Mauzymice-style Boykisser engineer poses × 8 animated main-menu frames, custom *USB Sharing* screen (`87.jpg`), and **full 6-frame animated Boykisser charging screen** (`162..167.jpg`). All other 131 system UI icons stay clean original `zombu4`. |
| `boot/LOGO2C53T.jpg` | Full-screen `320×240` cyber-HUD boot splash with probe-arcing Boykisser, live dual-trace scope box, `BOYNIRSi 2C53T` badge, and *"You like probing circuits, don't you?"*. |
| `boot/logo_boynirsi.bin` | `3395`-byte `194×35` 4bpp bitmap replacing `assets/pictures/logo.bin` (`FU**NIRSi` → `BOYNIRSi`, keeping the dotless `i` aligned with the falling orange dot sprite). |
| `scripts/fnirsi_tool.py` | Python USB CDC utility for **full flash/calibration backup**, byte-verified UI & splash upload, and software reset. |
| `scripts/patch_logo.py` | Surgical in-place patcher that injects `boot/logo_boynirsi.bin` into an official `zombu4` `APP_2C53T_V1.4.19_*.bin` image (verifies SHA-256 of the original logo before patching). |
| `udev/60-fnirsi.rules` | Linux udev rule granting non-root user access to `/dev/ttyACM*` (`2E3C:2C53`) and ignoring ModemManager. |

---

## Requirements

* **FNIRSI 2C53T** running **[zombu4/fnirsi-2c53t-firmware-rewrite](https://github.com/zombu4/fnirsi-2c53t-firmware-rewrite) `v1.4.19`** (for the 2C53T **only** — do not flash onto 2C23T or 2C53P).
* Python 3.9+ with `pyserial`:
  ```bash
  pip install pyserial
  ```
* **Linux users:** install the udev rule once so `/dev/ttyACM0` works without `sudo`:
  ```bash
  sudo cp udev/60-fnirsi.rules /etc/udev/rules.d/
  sudo udevadm control --reload-rules
  sudo udevadm trigger --subsystem-match=tty --action=add
  ```

---

## Installation

### 1. Make a Full Backup First (Recommended)
With the meter powered on and connected over USB (`2E3C:2C53`):
```bash
python3 scripts/fnirsi_tool.py backup ./my_2c53t_backup
```
This saves a double-verified dump of your factory bootloader, unique factory calibration page (`0x08006000`), full 1 MB internal flash, all `3:/System file/*` images, and the full 16 MB external SPI flash. **Keep this backup private — never commit it to a public repo.**

### 2. Install the Boykisser UI Theme & Boot Splash
```bash
# Upload and byte-verify all 52 Boykisser UI assets to 3:/System file/
python3 scripts/fnirsi_tool.py upload-ui ui/

# Upload and byte-verify the 320x240 boot splash to 2:/LOGO/LOGO2C53T.jpg
python3 scripts/fnirsi_tool.py upload-splash boot/LOGO2C53T.jpg

# Reboot to see the new splash & animated menu immediately
python3 scripts/fnirsi_tool.py reset
```
*(Want the animated falling-dot `BOYNIRSi` text boot logo instead of the static full-screen splash? Run `python3 scripts/fnirsi_tool.py remove-splash`.)*

### 3. (Optional) Patch `BOYNIRSi` Logo into Firmware (`About` + Falling-Dot Boot Logo)
Download the official `APP_2C53T_V1.4.19_261225.bin` from [zombu4's releases](https://github.com/zombu4/fnirsi-2c53t-firmware-rewrite/releases), then patch it:
```bash
python3 scripts/patch_logo.py APP_2C53T_V1.4.19_261225.bin APP_2C53T_V1.4.19_261228.bin
```
Flash `APP_2C53T_V1.4.19_261228.bin` via the standard upgrade mode:
1. Power off the meter, hold **MENU** and press **Power** while connected via USB (`IAP` drive appears).
2. Copy `APP_2C53T_V1.4.19_261228.bin` to the `IAP` drive and run `sync` (on Linux) / wait for the meter to finish flashing and reboot.

*(Alternatively, if building `zombu4/fnirsi-2c53t-firmware-rewrite` from source, drop `boot/logo_boynirsi.bin` over `assets/pictures/logo.bin` and run `make`.)*

---

## Rollback to Stock / Original `zombu4`

* **Restore UI icons from your backup:**
  ```bash
  python3 scripts/fnirsi_tool.py upload-ui ./my_2c53t_backup/stock_system_files
  python3 scripts/fnirsi_tool.py remove-splash
  ```
* **Restore original firmware:** enter `MENU + Power` (`IAP`) and copy the official FNIRSI `APP_2C53T_V1.3.0_*.bin` (or unpatched `zombu4` `.bin`). Factory calibration is never overwritten.

---

## Credits & License

* Base firmware, USB protocol, and original UI layout: **[zombu4/fnirsi-2c53t-firmware-rewrite](https://github.com/zombu4/fnirsi-2c53t-firmware-rewrite)** (Non-Commercial License).
* Original Boykisser ("Silly Cat") character design: **Mauzymice**.
* Companion desktop app for Linux/macOS/Windows: **[zombu4/fnirsi-companion](https://github.com/zombu4/fnirsi-companion)**.
* This mod is strictly **non-commercial**, fan-made, and provided as-is.
