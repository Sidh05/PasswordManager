#!/usr/bin/env python3
"""
Run this once to install Python dependencies and generate extension icons.
  python3 setup.py
"""
import subprocess
import sys
import os
import struct
import zlib


def install_deps():
    req = os.path.join(os.path.dirname(__file__), "app", "requirements.txt")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", req])


def _make_png(size: int, r: int, g: int, b: int) -> bytes:
    """Create a minimal solid-color RGB PNG at the given square size."""
    def chunk(name: bytes, data: bytes) -> bytes:
        payload = name + data
        return (struct.pack(">I", len(data)) + payload +
                struct.pack(">I", zlib.crc32(payload) & 0xFFFFFFFF))

    sig  = b"\x89PNG\r\n\x1a\n"
    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
    raw  = (b"\x00" + bytes([r, g, b] * size)) * size   # filter=None, RGB row × height
    idat = chunk(b"IDAT", zlib.compress(raw))
    iend = chunk(b"IEND", b"")
    return sig + ihdr + idat + iend


def generate_icons():
    icons_dir = os.path.join(os.path.dirname(__file__), "extension", "icons")
    os.makedirs(icons_dir, exist_ok=True)
    for size in (16, 48, 128):
        path = os.path.join(icons_dir, f"icon{size}.png")
        with open(path, "wb") as f:
            f.write(_make_png(size, 44, 62, 80))   # #2c3e50 dark-navy
        print(f"  icon{size}.png")


if __name__ == "__main__":
    print("Installing Python dependencies…")
    install_deps()
    print("\nGenerating extension icons…")
    generate_icons()
    print("\nSetup complete!")
    print()
    print("Next steps:")
    print("  1. Load extension/ in Chrome:  chrome://extensions → Developer mode → Load unpacked")
    print("  2. Copy the Extension ID, then run:  bash install.sh")
    print("  3. Launch the app:  python3 app/main.py")
