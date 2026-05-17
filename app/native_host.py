#!/usr/bin/env python3
"""
Native messaging host for the Password Manager browser extension.
Chrome/Opera launch this process and communicate via stdin/stdout
using the native messaging protocol (4-byte LE length prefix + JSON).
"""
import sys
import json
import struct
import os
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def read_message():
    raw = sys.stdin.buffer.read(4)
    if len(raw) < 4:
        return None
    length = struct.unpack("=I", raw)[0]
    data = sys.stdin.buffer.read(length)
    return json.loads(data.decode("utf-8"))


def send_message(msg: dict):
    data = json.dumps(msg).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("=I", len(data)))
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


def main():
    import vault  # imported here so path manipulation above takes effect first

    while True:
        message = read_message()
        if message is None:
            break

        entry = {
            "url": message.get("url", ""),
            "title": message.get("title", ""),
            "username": message.get("username", ""),
            "password": message.get("password", ""),
            "saved_at": datetime.datetime.now().isoformat(),
        }

        try:
            vault.add_entry(entry)
            send_message({"status": "ok", "message": "Saved to vault"})
        except RuntimeError:
            # Vault locked — queue for when user next opens the app
            vault.save_pending(entry)
            send_message({"status": "pending", "message": "App is locked — saved to inbox"})
        except Exception as e:
            send_message({"status": "error", "message": str(e)})


if __name__ == "__main__":
    main()
