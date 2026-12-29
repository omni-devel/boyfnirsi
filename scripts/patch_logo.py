#!/usr/bin/env python3
"""
Patch the 3395-byte 4bpp boot/About logo inside an official zombu4 FNIRSI 2C53T firmware binary
("FU**NIRSi" -> "BOYNIRSi") without shifting any code, pointers, or vector tables.
"""

import argparse
import hashlib
import os
import sys

ORIG_LOGO_LEN = 3395
ORIG_LOGO_SHA256 = "c1da6e90d8486851af22752137b456cb8d58f006d7d709eafac07cb43e94ce12"
DEFAULT_NEW_LOGO = os.path.join(os.path.dirname(__file__), "..", "boot", "logo_boynirsi.bin")


def find_orig_logo_offset(fw: bytes) -> int:
    # Fast path for v1.4.19
    if len(fw) >= 0x0444E4 + ORIG_LOGO_LEN:
        if hashlib.sha256(fw[0x0444E4 : 0x0444E4 + ORIG_LOGO_LEN]).hexdigest() == ORIG_LOGO_SHA256:
            return 0x0444E4
    # Fallback scan across all 4-byte aligned offsets
    for off in range(0, len(fw) - ORIG_LOGO_LEN + 1, 4):
        if hashlib.sha256(fw[off : off + ORIG_LOGO_LEN]).hexdigest() == ORIG_LOGO_SHA256:
            return off
    return -1


def main():
    p = argparse.ArgumentParser(description="Patch BOYNIRSi 4bpp logo into zombu4 FNIRSI 2C53T firmware .bin")
    p.add_argument("input_bin", help="Path to official zombu4 APP_2C53T_V1.4.x_*.bin")
    p.add_argument("output_bin", help="Output path (use vendor pattern, e.g. APP_2C53T_V1.4.19_261228.bin)")
    p.add_argument("--logo", default=DEFAULT_NEW_LOGO, help="Path to 3395-byte 4bpp replacement logo")
    args = p.parse_args()

    with open(args.input_bin, "rb") as f:
        fw = bytearray(f.read())
    with open(args.logo, "rb") as f:
        new_logo = f.read()

    if len(new_logo) != ORIG_LOGO_LEN:
        sys.exit(f"Error: replacement logo must be exactly {ORIG_LOGO_LEN} bytes (got {len(new_logo)})")

    off = find_orig_logo_offset(fw)
    if off < 0:
        sys.exit("Error: original zombu4 logo.bin not found in input firmware (wrong version or already patched?)")

    fw[off : off + ORIG_LOGO_LEN] = new_logo
    with open(args.output_bin, "wb") as f:
        f.write(fw)

    print(f"Patched logo at offset 0x{off:06X} ({ORIG_LOGO_LEN} bytes) -> {args.output_bin}")
    print(f"Output SHA-256: {hashlib.sha256(fw).hexdigest()}")


if __name__ == "__main__":
    main()
