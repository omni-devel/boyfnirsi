#!/usr/bin/env python3
"""FNIRSI 2C53T (zombu4 V1.4.x / Boynirsi) USB CDC backup, dual-theme installer, screenshot, and control utility."""

import argparse
import glob
import hashlib
import json
import os
import struct
import time
import serial

SYNC = 0xA5
TYPE_REQ = 0x01
TYPE_ANS = 0x02
TYPE_STREAM = 0x03
TYPE_EVENT = 0x04


def detect_port() -> str:
    by_id = sorted(glob.glob("/dev/serial/by-id/*2C53T*")) + sorted(glob.glob("/dev/serial/by-id/*FNIRSI*"))
    if by_id:
        return os.path.realpath(by_id[0])
    for candidate in ("/dev/ttyACM0", "/dev/ttyACM1", "/dev/ttyACM2"):
        if os.path.exists(candidate):
            return candidate
    return "/dev/ttyACM0"


def crc16_ccitt(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


class FnirsiClient:
    def __init__(self, port: str = "auto", timeout: float = 10.0):
        if not port or port == "auto":
            port = detect_port()
        self.port = port
        for attempt in range(10):
            try:
                self.ser = serial.Serial(port, 115200, timeout=timeout, exclusive=True)
                break
            except serial.SerialException as e:
                if "busy" in str(e).lower() and attempt < 9:
                    time.sleep(0.5)
                    continue
                raise
        self.ser.dtr = False
        self.ser.reset_input_buffer()
        self.seq = 0

    def close(self):
        self.ser.close()

    def _read_exact(self, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = self.ser.read(n - len(buf))
            if not chunk:
                raise TimeoutError(f"Timed out waiting for {n} bytes (got {len(buf)})")
            buf.extend(chunk)
        return bytes(buf)

    def _read_frame(self):
        while True:
            b = self.ser.read(1)
            if not b:
                raise TimeoutError("Timed out waiting for frame sync 0xA5")
            if b[0] != SYNC:
                continue
            hdr = self._read_exact(2)
            length = struct.unpack("<H", hdr)[0]
            if length < 3 or length > 520:
                continue
            body = self._read_exact(length)
            crc_bytes = self._read_exact(2)
            expected_crc = struct.unpack("<H", crc_bytes)[0]
            if crc16_ccitt(hdr + body) != expected_crc:
                continue
            return body[0], body[1], body[2], body[3:]

    def request(self, cmd: int, payload: bytes = b"", retries: int = 3) -> bytes:
        last_err = None
        for _ in range(retries):
            self.seq = (self.seq + 1) & 0xFF
            seq = self.seq
            body = bytes([seq, TYPE_REQ, cmd]) + payload
            hdr = struct.pack("<H", len(body))
            crc = struct.pack("<H", crc16_ccitt(hdr + body))
            self.ser.write(bytes([SYNC]) + hdr + body + crc)
            self.ser.flush()
            try:
                while True:
                    rseq, rtype, rcmd, rpayload = self._read_frame()
                    if rtype in (TYPE_EVENT, TYPE_STREAM):
                        continue
                    if rtype == TYPE_ANS and rseq == seq and rcmd == cmd:
                        if not rpayload:
                            raise RuntimeError("Empty answer payload")
                        status = rpayload[0]
                        if status != 0:
                            raise RuntimeError(f"Command 0x{cmd:02X} failed with status {status}")
                        return rpayload[1:]
            except TimeoutError as e:
                last_err = e
                self.ser.reset_input_buffer()
        raise last_err

    def info(self) -> dict:
        data = self.request(0x00)
        proto_ver, caps = struct.unpack_from("<BI", data, 0)
        fw_text = data[5:21].split(b"\x00", 1)[0].decode("ascii", errors="replace")
        uid = data[21:33].hex()
        boot_slot, boot_ver, app_size, last_upd = struct.unpack_from("<BIII", data, 33)
        flash_id = self.request(0xF4).hex()
        return {
            "port": self.port,
            "protocol_version": proto_ver,
            "capabilities": f"0x{caps:08X}",
            "firmware_version": fw_text,
            "chip_uid": uid,
            "bootloader_slot": boot_slot,
            "bootloader_version": boot_ver,
            "application_size": app_size,
            "last_staged_update": last_upd,
            "external_flash_jedec": flash_id,
        }

    def keep_awake(self, on: bool):
        self.request(0x04, bytes([1 if on else 0]))

    def reset(self):
        self.request(0x02)

    def mem_read_range(self, start: int, total: int, label: str = "") -> bytes:
        out = bytearray()
        t0 = time.monotonic()
        off = 0
        while off < total:
            chunk_len = min(256, total - off)
            data = self.request(0xF0, struct.pack("<IH", start + off, chunk_len))
            if len(data) != chunk_len:
                raise RuntimeError(f"MEM_READ short read at 0x{start+off:08X}")
            out.extend(data)
            off += chunk_len
            if label and (off == total or (off % (64 * 1024) == 0)):
                dt = max(time.monotonic() - t0, 0.001)
                print(f"[{label}] {off}/{total} bytes ({off*100/total:.1f}%) - {off/dt/1024:.1f} KB/s", flush=True)
        return bytes(out)

    def spi_read_range(self, start: int, total: int, label: str = "") -> bytes:
        out = bytearray()
        t0 = time.monotonic()
        off = 0
        while off < total:
            chunk_len = min(256, total - off)
            data = self.request(0xF2, struct.pack("<IH", start + off, chunk_len))
            if len(data) != chunk_len:
                raise RuntimeError(f"FLASH_READ short read at 0x{start+off:06X}")
            out.extend(data)
            off += chunk_len
            if label and (off == total or (off % (512 * 1024) == 0)):
                dt = max(time.monotonic() - t0, 0.001)
                eta = (total - off) / max(off / dt, 1.0)
                print(f"[{label}] {off}/{total} ({off*100/total:.1f}%) - {off/dt/1024:.1f} KB/s, ETA {eta:.0f}s", flush=True)
        return bytes(out)

    def file_list(self, dir_path: str):
        entries = []
        idx = 0
        path_bytes = dir_path.encode("utf-8")
        while idx != 0xFFFF:
            data = self.request(0x70, struct.pack("<H", idx) + path_bytes)
            next_idx = struct.unpack_from("<H", data, 0)[0]
            pos = 2
            while pos < len(data):
                size, attr, nlen = struct.unpack_from("<IBB", data, pos)
                pos += 6
                name = data[pos : pos + nlen].decode("utf-8", errors="replace")
                pos += nlen
                entries.append({"name": name, "size": size, "attr": attr})
            idx = next_idx
        return entries

    def file_read(self, file_path: str) -> bytes:
        out = bytearray()
        offset = 0
        path_bytes = file_path.encode("utf-8")
        total = None
        while True:
            data = self.request(0x71, struct.pack("<I", offset) + path_bytes)
            fsize = struct.unpack_from("<I", data, 0)[0]
            chunk = data[4:]
            if total is None:
                total = fsize
            if not chunk:
                break
            out.extend(chunk)
            offset += len(chunk)
            if offset >= total:
                break
        if total is not None and len(out) != total:
            raise RuntimeError(f"FILE_READ size mismatch for {file_path}: {len(out)} != {total}")
        return bytes(out)

    def file_write(self, file_path: str, content: bytes):
        path_z = file_path.encode("utf-8") + b"\x00"
        total = len(content)
        max_chunk = 256
        offset = 0
        while offset < total or (total == 0 and offset == 0):
            chunk = content[offset : offset + max_chunk]
            payload = struct.pack("<II", offset, total) + path_z + chunk
            self.request(0x72, payload, retries=1)
            offset += len(chunk)
            if total == 0:
                break

    def file_delete(self, file_path: str):
        self.request(0x73, file_path.encode("utf-8"))

    def screenshot_rgb565(self) -> tuple[int, int, bytes]:
        """Captures live 320x240 raw RGB565 LCD via command 0x60 SCREENSHOT (stream frames then ANS)."""
        self.seq = (self.seq + 1) & 0xFF
        seq = self.seq
        body = bytes([seq, TYPE_REQ, 0x60])
        hdr = struct.pack("<H", len(body))
        crc = struct.pack("<H", crc16_ccitt(hdr + body))
        self.ser.write(bytes([SYNC]) + hdr + body + crc)
        self.ser.flush()
        buf = bytearray(320 * 240 * 2)
        while True:
            rseq, rtype, rcmd, rpayload = self._read_frame()
            if rtype == TYPE_EVENT:
                continue
            if rtype == TYPE_STREAM and rcmd == 0x60:
                off = struct.unpack_from("<I", rpayload, 0)[0]
                chunk = rpayload[4:]
                buf[off : off + len(chunk)] = chunk
            elif rtype == TYPE_ANS and rseq == seq and rcmd == 0x60:
                if rpayload[0] != 0:
                    raise RuntimeError(f"SCREENSHOT failed with status {rpayload[0]}")
                total, w, h, fmt = struct.unpack_from("<IHHB", rpayload, 1)
                return w, h, bytes(buf[:total])


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sync_remote_file(client: FnirsiClient, remote: str, data: bytes) -> bool:
    """Uploads `data` to `remote` only if different; verifies byte-for-byte. Returns True if written."""
    try:
        if client.file_read(remote) == data:
            return False
    except Exception:
        pass
    for attempt in range(1, 4):
        try:
            client.file_write(remote, data)
            if client.file_read(remote) != data:
                raise RuntimeError(f"Verify mismatch for {remote}!")
            return True
        except Exception as e:
            if attempt == 3:
                raise
            print(f"[sync] retry {attempt} for {remote}: {e}", flush=True)
            time.sleep(0.3)
    return True


def cmd_backup(client: FnirsiClient, outdir: str, full_spi: bool):
    os.makedirs(outdir, exist_ok=True)
    client.keep_awake(True)
    try:
        info = client.info()
        print("Device info:", json.dumps(info, indent=2), flush=True)
        with open(os.path.join(outdir, "device_info.json"), "w") as f:
            json.dump(info, f, indent=2)

        print("Reading bootloader + factory calibration (28 KB, double-verified)...", flush=True)
        boot_cal_1 = client.mem_read_range(0x08000000, 0x7000)
        boot_cal_2 = client.mem_read_range(0x08000000, 0x7000)
        if boot_cal_1 != boot_cal_2:
            raise RuntimeError("Double read of 0x08000000..0x08006FFF did not match!")

        full_internal = client.mem_read_range(0x08000000, 1024 * 1024, label="Internal 1MB")
        files_to_write = {
            "bootloader_and_cal_0x08000000_0x08006FFF.bin": boot_cal_1,
            "factory_bootloader_0x08000000_0x08005FFF.bin": boot_cal_1[:0x6000],
            "factory_calibration_0x08006000_0x08006FFF.bin": boot_cal_1[0x6000:0x7000],
            "internal_flash_full_1MB.bin": full_internal,
        }

        sys_dir = os.path.join(outdir, "stock_system_files")
        os.makedirs(sys_dir, exist_ok=True)
        entries = client.file_list("3:/System file")
        print(f"Backing up {len(entries)} files from 3:/System file...", flush=True)
        for i, e in enumerate(entries, 1):
            if e["attr"] & 0x10:
                continue
            data = client.file_read(f"3:/System file/{e['name']}")
            with open(os.path.join(sys_dir, e["name"]), "wb") as f:
                f.write(data)
            if i % 40 == 0 or i == len(entries):
                print(f"[System files] {i}/{len(entries)} saved", flush=True)

        if full_spi:
            spi_data = client.spi_read_range(0x000000, 16 * 1024 * 1024, label="External SPI 16MB")
            files_to_write["external_spi_flash_16MB.bin"] = spi_data
            files_to_write["drive3_system_2MB.bin"] = spi_data[: 2 * 1024 * 1024]
        else:
            files_to_write["drive3_system_2MB.bin"] = client.spi_read_range(0x000000, 2 * 1024 * 1024, label="Drive3 2MB")

        sums = []
        for fname, content in files_to_write.items():
            with open(os.path.join(outdir, fname), "wb") as f:
                f.write(content)
            sums.append(f"{sha256_bytes(content)}  {fname}")
        with open(os.path.join(outdir, "SHA256SUMS.txt"), "w") as f:
            f.write("\n".join(sums) + "\n")
        print("Backup completed cleanly!", flush=True)
    finally:
        try:
            client.keep_awake(False)
        except Exception:
            pass


def cmd_upload_ui(client: FnirsiClient, ui_dir: str, offset: int = 0):
    client.keep_awake(True)
    try:
        jpgs = sorted(
            [f for f in os.listdir(ui_dir) if f.endswith(".jpg") and f[:-4].isdigit()],
            key=lambda x: int(x[:-4]),
        )
        print(f"Syncing {len(jpgs)} UI images from {ui_dir} (ID offset +{offset})...", flush=True)
        written = 0
        for i, name in enumerate(jpgs, 1):
            num = int(name[:-4])
            if not (1 <= num <= 199):
                continue
            target_num = num + offset
            with open(os.path.join(ui_dir, name), "rb") as f:
                data = f.read()
            remote = f"3:/System file/{target_num}.jpg"
            if sync_remote_file(client, remote, data):
                written += 1
            if i % 10 == 0 or i == len(jpgs):
                print(f"[UI sync +{offset}] {i}/{len(jpgs)} checked ({written} updated)", flush=True)
        print(f"UI sync (+{offset}) complete: {written} files updated, all {len(jpgs)} verified byte-for-byte!", flush=True)
    finally:
        try:
            client.keep_awake(False)
        except Exception:
            pass


def cmd_install_themes(client: FnirsiClient, default_dir: str, boykisser_dir: str, splash_jpg: str = ""):
    """Installs dual-theme assets: Default UI in 1..199.jpg, Boykisser overrides in 301..499.jpg, and splash."""
    if default_dir:
        cmd_upload_ui(client, default_dir, offset=0)
    cmd_upload_ui(client, boykisser_dir, offset=300)
    if splash_jpg and os.path.isfile(splash_jpg):
        cmd_upload_splash(client, splash_jpg)


def cmd_upload_splash(client: FnirsiClient, jpg_path: str):
    with open(jpg_path, "rb") as f:
        data = f.read()
    client.keep_awake(True)
    try:
        remote = "2:/LOGO/LOGO2C53T.jpg"
        sync_remote_file(client, remote, data)
        print(f"Uploaded and verified {remote} ({len(data)} bytes) byte-for-byte!", flush=True)
    finally:
        try:
            client.keep_awake(False)
        except Exception:
            pass


def rgb565_to_image(w: int, h: int, raw: bytes):
    from PIL import Image
    rgb = bytearray(w * h * 3)
    idx = 0
    for i in range(0, w * h * 2, 2):
        v = raw[i] | (raw[i + 1] << 8)
        r = (v >> 11) & 0x1F
        g = (v >> 5) & 0x3F
        b = v & 0x1F
        rgb[idx] = (r << 3) | (r >> 2)
        rgb[idx + 1] = (g << 2) | (g >> 4)
        rgb[idx + 2] = (b << 3) | (b >> 2)
        idx += 3
    return Image.frombytes("RGB", (w, h), bytes(rgb))


def cmd_screenshot(client: FnirsiClient, out_path: str):
    w, h, raw = client.screenshot_rgb565()
    im = rgb565_to_image(w, h, raw)
    im.save(out_path)
    print(f"Saved screenshot to {out_path} ({w}x{h} RGB565)", flush=True)


def cmd_set_theme(client: FnirsiClient, theme_name: str, save: bool = False):
    theme_val = 0 if theme_name.lower() == "boykisser" else 1
    cur = client.request(0x50)  # SETTINGS_GET: backlight, sound, auto_off, startup, grid
    if len(cur) < 5:
        raise RuntimeError(f"Unexpected SETTINGS_GET response length: {len(cur)}")
    client.request(0x51, cur[:5] + bytes([theme_val]))
    print(f"Active theme set to {theme_name} ({theme_val})", flush=True)
    if save:
        client.request(0x52)
        print("Saved settings to flash (device restarting)!", flush=True)


def main():
    p = argparse.ArgumentParser(description="FNIRSI 2C53T (zombu4 v1.4.x / Boynirsi) USB tool")
    p.add_argument("--port", default="auto", help="Serial port (default: auto)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info", help="Print device and flash info")
    b = sub.add_parser("backup", help="Full backup of internal flash, calibration, and external SPI flash")
    b.add_argument("outdir", help="Output backup directory")
    b.add_argument("--drive3-only", action="store_true", help="Only dump Drive 3 (2 MB) instead of full 16 MB SPI")
    u = sub.add_parser("upload-ui", help="Upload and verify N.jpg UI images to 3:/System file/")
    u.add_argument("uidir", help="Directory containing N.jpg files (1..199)")
    u.add_argument("--offset", type=int, default=0, help="Target ID offset (0 for Default 1..199, 300 for Boykisser 301..499)")
    it = sub.add_parser("install-themes", help="Install both Default (1..199) and Boykisser (301..499) UI themes")
    it.add_argument("--default-ui", default="", help="Clean Default zombu4 UI directory (optional if 1..199 already clean)")
    it.add_argument("--boykisser-ui", required=True, help="Boykisser UI overrides directory (1..199 -> uploaded as 301..499)")
    it.add_argument("--splash", default="", help="Optional 320x240 Boykisser boot splash JPEG")
    s = sub.add_parser("upload-splash", help="Upload 320x240 boot splash to 2:/LOGO/LOGO2C53T.jpg")
    s.add_argument("jpg", help="Path to 320x240 baseline 4:4:4 JPEG")
    sub.add_parser("remove-splash", help="Delete 2:/LOGO/LOGO2C53T.jpg (restores animated text boot logo)")
    sc = sub.add_parser("screenshot", help="Capture live 320x240 LCD screenshot (.png or .bmp)")
    sc.add_argument("out", help="Output file path (.png or .bmp)")
    st = sub.add_parser("set-theme", help="Switch active UI theme over USB (boykisser or default)")
    st.add_argument("theme", choices=["boykisser", "default"])
    st.add_argument("--save", action="store_true", help="Persist to flash immediately (reboots device)")
    sub.add_parser("reset", help="Software reset the meter")
    args = p.parse_args()

    client = FnirsiClient(args.port)
    try:
        if args.cmd == "info":
            print(json.dumps(client.info(), indent=2))
        elif args.cmd == "backup":
            cmd_backup(client, args.outdir, full_spi=not args.drive3_only)
        elif args.cmd == "upload-ui":
            cmd_upload_ui(client, args.uidir, offset=args.offset)
        elif args.cmd == "install-themes":
            cmd_install_themes(client, args.default_ui, args.boykisser_ui, args.splash)
        elif args.cmd == "upload-splash":
            cmd_upload_splash(client, args.jpg)
        elif args.cmd == "remove-splash":
            client.file_delete("2:/LOGO/LOGO2C53T.jpg")
            print("Removed 2:/LOGO/LOGO2C53T.jpg")
        elif args.cmd == "screenshot":
            cmd_screenshot(client, args.out)
        elif args.cmd == "set-theme":
            cmd_set_theme(client, args.theme, save=args.save)
        elif args.cmd == "reset":
            client.reset()
            print("Software RESET sent!")
    finally:
        client.close()


if __name__ == "__main__":
    main()
