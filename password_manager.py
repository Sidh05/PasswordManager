import csv
import os
import base64
import bcrypt
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

VAULT_FILE = "vault.csv"
MASTER_FILE = "master.key"
CSV_FIELDS = ["app", "username", "email", "url", "password"]
SALT = b"pm_static_salt16"  # fixed salt for key derivation


# ---------- Key derivation ----------

def derive_key(master_password: str) -> Fernet:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=SALT,
        iterations=480000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(master_password.encode()))
    return Fernet(key)


# ---------- Master password ----------

def is_first_run() -> bool:
    return not os.path.exists(MASTER_FILE)

def save_master_password(password: str):
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    with open(MASTER_FILE, "w") as f:
        f.write(hashed)

def verify_master_password(password: str) -> bool:
    with open(MASTER_FILE, "r") as f:
        stored_hash = f.read().strip().encode()
    return bcrypt.checkpw(password.encode(), stored_hash)


# ---------- CSV read / write ----------

def load_entries() -> list:
    # Returns a list of dicts, one per row -- like ArrayList<HashMap<String,String>>
    if not os.path.exists(VAULT_FILE):
        return []
    with open(VAULT_FILE, "r", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)

def save_entries(entries: list):
    with open(VAULT_FILE, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(entries)


# ---------- Encrypt / decrypt ----------

def encrypt(fernet: Fernet, text: str) -> str:
    return fernet.encrypt(text.encode()).decode()

def decrypt(fernet: Fernet, token: str) -> str:
    return fernet.decrypt(token.encode()).decode()


# ---------- CRUD operations ----------

def add_entry(fernet: Fernet):
    entry = {
        "app":      input("App name : "),
        "username": input("Username : "),
        "email":    input("Email    : "),
        "url":      input("URL      : "),
        "password": encrypt(fernet, input("Password : ")),
    }
    entries = load_entries()
    entries.append(entry)
    save_entries(entries)
    print("Entry saved.")

def search_entries(fernet: Fernet):
    query = input("Search (app / url): ").lower()
    entries = load_entries()

    # List comprehension -- like stream().filter() in Java
    results = [
        e for e in entries
        if query in e["app"].lower() or query in e["url"].lower()
    ]

    if not results:
        print("No matching entries.")
        return

    for e in results:
        print(f"\n  App      : {e['app']}")
        print(f"  Username : {e['username']}")
        print(f"  Email    : {e['email']}")
        print(f"  URL      : {e['url']}")
        print(f"  Password : {decrypt(fernet, e['password'])}")

def delete_entry(fernet: Fernet):
    query = input("Delete entry (app name): ").lower()
    entries = load_entries()
    updated = [e for e in entries if e["app"].lower() != query]

    if len(updated) == len(entries):
        print("No entry found with that app name.")
        return

    save_entries(updated)
    print(f"Deleted {len(entries) - len(updated)} entry/entries.")

def list_apps():
    entries = load_entries()
    if not entries:
        print("Vault is empty.")
        return
    print("\nStored apps:")
    for e in entries:
        print(f"  - {e['app']}  ({e['url']})")


# ---------- Menu ----------

def menu(fernet: Fernet):
    options = {
        "1": ("Add entry",     lambda: add_entry(fernet)),
        "2": ("Search",        lambda: search_entries(fernet)),
        "3": ("List all apps", lambda: list_apps()),
        "4": ("Delete entry",  lambda: delete_entry(fernet)),
        "5": ("Quit",          None),
    }

    while True:
        print("\n--- Password Manager ---")
        for key, (label, _) in options.items():
            print(f"  [{key}] {label}")

        choice = input("> ").strip()

        if choice == "5":
            print("Goodbye.")
            break
        elif choice in options:
            options[choice][1]()
        else:
            print("Invalid choice, try again.")


# ---------- Entry point (like public static void main) ----------

def main():
    if is_first_run():
        print("First time setup -- create a master password.")
        master = input("Master password: ")
        confirm = input("Confirm password: ")
        if master != confirm:
            print("Passwords do not match. Exiting.")
            return
        save_master_password(master)
        print("Master password set.")
    else:
        master = input("Master password: ")
        if not verify_master_password(master):
            print("Incorrect master password.")
            return

    fernet = derive_key(master)
    menu(fernet)


if __name__ == "__main__":
    main()
