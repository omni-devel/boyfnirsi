# BOYNIRSi — Boykisser Theme, Live Theme Switcher & Continuity Fix for FNIRSI 2C53T

A custom **Boykisser ("BOYNIRSi")** firmware build, live **`Settings → Theme` (`Boykisser` / `Default`)** switcher, **Multimeter `Continuity` restore bugfix**, 8-frame animated main menu icons, full-screen `320×240` boot splash, and animated charging screen for the **FNIRSI 2C53T** (oscilloscope / multimeter / signal generator), built on **[zombu4/fnirsi-2c53t-firmware-rewrite](https://github.com/zombu4/fnirsi-2c53t-firmware-rewrite)** (`v1.4.19`).

Factory calibration (`0x08006000`) is untouched, and everything is 100% reversible over USB without opening the case.

---

## Key Features

### 1. Live `Settings → Theme` Switcher (`Boykisser` / `Default`)
![System Settings Theme selector](docs/settings_theme.png)

* **Instant zero-delay switching** right from **System Settings → Theme** (persisted in flash settings record `0x08006130` byte `+9`).
* Keeps clean **Default** `zombu4` UI assets in `3:/System file/1..199.jpg` and **Boykisser** overrides in `3:/System file/301..499.jpg` (`N + 300`), with a 32-byte RAM negative-lookup cache (`THEME_MISS`) so unmodified icons incur zero extra SPI flash reads.
* Switches everything cleanly: main menu animated icons, top-bar battery/charging icons, off-state charging animation, USB Sharing screen, boot splash (`LOGO2C53T.jpg` vs classic falling-dot animation), and `Settings → About` logo (`BOYNIRSi` vs `FU**NIRSi`).

### 2. Multimeter `Continuity` Restore Bugfix
Fixes an upstream timing/UART race where leaving or powering off the multimeter in **Continuity** mode and returning to **Multimeter** (auto-restoring the last function) left the SD7502 DMM ASIC stuck in **DC Voltage** (`~-0.0001` floating reading, no continuity beep) while the MCU UI showed `Continuity`:
* Tracks SD7502's 10-byte `AA 55 ... m0 ... AA` hardware ACK frames (`V2_DMM_ACK`) in USART2 RX ISR (`src/meter_link_39.s`).
* Fixes `dvom_TX` (`fn_0803e3f4`) frame truncation (previously 10 ms delay < 10.42 ms 9600-baud frame time) with TX completion wait, ACK polling, automatic single retry, and post-ACK settle gap.
* Adds 120 ms post-wake settle in `meter_track`, per-key pacing in `dmm_function_set` (`src/usb_remote.s`), and cold-boot `0x20001024 = 0xFF` initialization (`src/parts/system_bring_up_p4.inc`).

---

## Previews

### Live Hardware Screenshots (captured directly from the 2C53T LCD)
![Live 4-screen main menu collage](docs/live_menu.png)

### Boot Splash (`2:/LOGO/LOGO2C53T.jpg`, 320×240) & Animated Charging Screen (`162..167.jpg`)
![Boot splash and animated charging screen preview](docs/charging_preview.png)

### Embedded Animated Logo (`FU**NIRSi` ↔ `BOYNIRSi`)
Used on **Settings → About** and as the animated falling-dot boot logo:

![Boot logo comparison](docs/logo_comparison.png)

### Full Theme Sheet (USB Sharing Screen, Menu Animations & Charging Screen)
![Full theme preview](docs/theme_preview.png)

---

## What's Included

| Path | Description |
|---|---|
| `firmware/APP_2C53T_V1.4.19_BOYNIRSI.bin` | Prebuilt `v1.4.19` Boynirsi firmware with **`Settings → Theme`** (`Boykisser` / `Default`) and the **Continuity restore fix**. |
| `firmware/boynirsi_v1.4.19.patch` & `firmware/src/` | Complete Thumb-2 assembly diff and modified source files (`theme.s`, `meter_link_39.s`, `usb_remote.s`, `settings_record.s`, etc.) plus full `LICENSE`. |
| `ui/` | **52 modified baseline 4:4:4 JPEGs** (`36.jpg`, `43..54.jpg`, `87.jpg`, `162..167.jpg`, `168..199.jpg`): 4 Mauzymice-style Boykisser engineer poses × 8 animated main-menu frames, custom *USB Sharing* screen (`87.jpg`), and 6-frame animated Boykisser charging screen (`162..167.jpg`). |
| `boot/LOGO2C53T.jpg` | Full-screen `320×240` cyber-HUD boot splash (`2:/LOGO/LOGO2C53T.jpg`, shown when `Theme = Boykisser`). |
| `boot/logo_boynirsi.bin` | `3395`-byte `194×35` 4bpp `BOYNIRSi` bitmap embedded in the firmware alongside the original `FU**NIRSi` bitmap. |
| `scripts/fnirsi_tool.py` | Python USB CDC utility (`--port auto`) for full flash/calibration backup, dual-theme installation (`install-themes`), live theme switching (`set-theme`), live LCD screenshots (`screenshot`), and software reset. |
| `scripts/patch_logo.py` | Optional in-place logo patcher for stock `zombu4` `.bin` builds. |
| `udev/60-fnirsi.rules` | Linux udev rule granting non-root access to `/dev/ttyACM*` (`2E3C:2C53`) and ignoring ModemManager. |

---

## Requirements

* **FNIRSI 2C53T** (for the 2C53T **only** — do not flash onto 2C23T or 2C53P).
* Python 3.9+ with `pyserial` (and `pillow` for PNG screenshots):
  ```bash
  pip install pyserial pillow
  ```
* **Linux users:** install the udev rule once so `/dev/ttyACM*` works without `sudo`:
  ```bash
  sudo cp udev/60-fnirsi.rules /etc/udev/rules.d/
  sudo udevadm control --reload-rules
  sudo udevadm trigger --subsystem-match=tty --action=add
  ```

---

## Installation

### 1. Make a Full Backup First (Recommended)
With the meter running `zombu4` `v1.4.x` and connected over USB (`2E3C:2C53`):
```bash
python3 scripts/fnirsi_tool.py backup ./my_2c53t_backup
```
This saves a double-verified dump of your factory bootloader, unique factory calibration page (`0x08006000`), full 1 MB internal flash, all `3:/System file/*` images, and the full 16 MB external SPI flash. **Keep this backup private — never commit it to a public repo.**

### 2. Flash the Boynirsi Firmware
1. Power off the meter, hold **MENU** and press **Power** while connected via USB (`IAP` drive appears).
2. Copy `firmware/APP_2C53T_V1.4.19_BOYNIRSI.bin` to the `IAP` drive as `APP_2C53T.bin` and run `sync` (on Linux) / wait for the meter to finish flashing.
3. Power on the meter in normal mode.

### 3. Install Both Themes (`Default` + `Boykisser`) & Boot Splash
```bash
# If 3:/System file/1..199.jpg already holds clean Default zombu4 UI:
python3 scripts/fnirsi_tool.py install-themes \
  --boykisser-ui ui/ \
  --splash boot/LOGO2C53T.jpg

# Or to sync both Default (1..199.jpg) and Boykisser (301..499.jpg) at once:
python3 scripts/fnirsi_tool.py install-themes \
  --default-ui /path/to/zombu4_ui/ \
  --boykisser-ui ui/ \
  --splash boot/LOGO2C53T.jpg
```
Now you can switch anytime between **Boykisser** and **Default** directly on the meter in **System Settings → Theme** (or via `python3 scripts/fnirsi_tool.py set-theme default|boykisser`).

---

## Building from Source

Apply `firmware/boynirsi_v1.4.19.patch` on top of `zombu4/fnirsi-2c53t-firmware-rewrite` `v1.4.19`, copy `boot/logo_boynirsi.bin` to `assets/pictures/logo_boynirsi.bin`, and build with `arm-none-eabi-binutils`:
```bash
patch -p1 < firmware/boynirsi_v1.4.19.patch
cp boot/logo_boynirsi.bin assets/pictures/logo_boynirsi.bin
make
```

---

## Rollback to Stock / Original `zombu4`

* Switch to **Default** in **System Settings → Theme**, or enter `MENU + Power` (`IAP`) and copy the official FNIRSI `APP_2C53T_V1.3.0_*.bin` / unpatched `zombu4` `.bin`. Factory calibration is never overwritten.

---

## Credits & License

* Base firmware, USB protocol, and original UI layout: **[zombu4/fnirsi-2c53t-firmware-rewrite](https://github.com/zombu4/fnirsi-2c53t-firmware-rewrite)** (Non-Commercial License, included in full at `firmware/LICENSE`).
* Original Boykisser ("Silly Cat") character design: **Mauzymice**.
* Companion desktop app for Linux/macOS/Windows: **[zombu4/fnirsi-companion](https://github.com/zombu4/fnirsi-companion)**.
* This mod is strictly **non-commercial**, fan-made, and provided as-is.
