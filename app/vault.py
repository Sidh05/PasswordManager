import json
import os
import base64
import datetime
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import keyring

_BASE_DIR = os.path.expanduser("~/.password_manager")
_VAULT_PATH = os.path.join(_BASE_DIR, "vault.enc")
_SALT_PATH = os.path.join(_BASE_DIR, "salt.bin")
_PENDING_PATH = os.path.join(_BASE_DIR, "pending.json")

_KEYRING_SERVICE = "com.passwordmanager.host"
_KEYRING_KEY = "vault_key"


def _ensure_dir():
    os.makedirs(_BASE_DIR, exist_ok=True)


def _get_or_create_salt() -> bytes:
    _ensure_dir()
    if os.path.exists(_SALT_PATH):
        with open(_SALT_PATH, "rb") as f:
            return f.read()
    salt = os.urandom(16)
    with open(_SALT_PATH, "wb") as f:
        f.write(salt)
    return salt


def _derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=480_000,
    )
    return kdf.derive(password.encode())


def _encrypt(key: bytes, data: bytes) -> bytes:
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    return nonce + aesgcm.encrypt(nonce, data, None)


def _decrypt(key: bytes, data: bytes) -> bytes:
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(data[:12], data[12:], None)


def unlock(master_password: str) -> bool:
    """Derive key from master password, verify against vault, store in OS keychain."""
    salt = _get_or_create_salt()
    key = _derive_key(master_password, salt)
    if os.path.exists(_VAULT_PATH):
        try:
            with open(_VAULT_PATH, "rb") as f:
                raw = f.read()
            _decrypt(key, raw)
        except Exception:
            return False
    else:
        _ensure_dir()
        with open(_VAULT_PATH, "wb") as f:
            f.write(_encrypt(key, json.dumps([]).encode()))
    keyring.set_password(_KEYRING_SERVICE, _KEYRING_KEY, base64.b64encode(key).decode())
    return True


def lock():
    keyring.delete_password(_KEYRING_SERVICE, _KEYRING_KEY)


def _get_key() -> bytes:
    val = keyring.get_password(_KEYRING_SERVICE, _KEYRING_KEY)
    if not val:
        raise RuntimeError("Vault is locked — open the Password Manager app first")
    return base64.b64decode(val)


def load_entries() -> list:
    if not os.path.exists(_VAULT_PATH):
        return []
    key = _get_key()
    with open(_VAULT_PATH, "rb") as f:
        raw = f.read()
    return json.loads(_decrypt(key, raw))


def save_entries(entries: list):
    key = _get_key()
    _ensure_dir()
    with open(_VAULT_PATH, "wb") as f:
        f.write(_encrypt(key, json.dumps(entries).encode()))


def add_entry(entry: dict):
    entries = load_entries()
    url = entry.get("url", "").strip().lower()
    username = entry.get("username", "").strip().lower()

    found_match = False
    for e in entries:
        if (e.get("url", "").strip().lower() == url
                and e.get("username", "").strip().lower() == username):
            e["status"] = "old"
            found_match = True

    entry["status"] = "latest" if found_match else "single"
    entries.append(entry)
    save_entries(entries)


# --- Pending inbox (used when vault is locked) ---

def save_pending(entry: dict):
    _ensure_dir()
    pending = load_pending()
    pending.append(entry)
    with open(_PENDING_PATH, "w") as f:
        json.dump(pending, f, indent=2)


def load_pending() -> list:
    if not os.path.exists(_PENDING_PATH):
        return []
    try:
        with open(_PENDING_PATH) as f:
            return json.load(f)
    except Exception:
        return []


def clear_pending():
    if os.path.exists(_PENDING_PATH):
        os.remove(_PENDING_PATH)


def migrate_statuses():
    """Retroactively assign status fields to entries saved before the status system existed."""
    entries = load_entries()
    if not entries or all("status" in e for e in entries):
        return

    from collections import defaultdict
    groups = defaultdict(list)
    for i, e in enumerate(entries):
        key = (e.get("url", "").strip().lower(), e.get("username", "").strip().lower())
        groups[key].append(i)

    for indices in groups.values():
        if len(indices) == 1:
            entries[indices[0]]["status"] = "single"
        else:
            # Sort by saved_at ascending so the last one is the newest
            sorted_idx = sorted(indices, key=lambda i: entries[i].get("saved_at", ""))
            for i in sorted_idx[:-1]:
                entries[i]["status"] = "old"
            entries[sorted_idx[-1]]["status"] = "latest"

    save_entries(entries)


def merge_pending() -> int:
    """Move all pending entries into the vault. Returns count merged."""
    pending = load_pending()
    if not pending:
        return 0
    for entry in pending:
        add_entry(entry)  # applies dedup/status logic for each
    clear_pending()
    return len(pending)
