#!/usr/bin/env python3
import tkinter as tk
from tkinter import ttk, messagebox
import sys
import os
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vault


class LoginFrame(tk.Frame):
    def __init__(self, parent, on_unlock):
        super().__init__(parent, padx=60, pady=50)
        self._on_unlock = on_unlock

        tk.Label(self, text="Password Manager", font=("Helvetica", 22, "bold")).pack(pady=(0, 6))
        tk.Label(self, text="Enter your master password to unlock the vault.",
                 fg="#555").pack(pady=(0, 20))

        tk.Label(self, text="Master Password:").pack(anchor=tk.W)
        self._pw = tk.StringVar()
        pw_entry = tk.Entry(self, textvariable=self._pw, show="*", width=34,
                            font=("Helvetica", 13))
        pw_entry.pack(pady=(2, 4))
        pw_entry.bind("<Return>", lambda _: self._submit())
        pw_entry.focus()

        self._status = tk.Label(self, text="", fg="red")
        self._status.pack(pady=(0, 8))

        tk.Button(self, text="Unlock Vault", command=self._submit,
                  width=18, height=2, bg="#2980b9", fg="white",
                  activebackground="#3498db", relief=tk.FLAT).pack()

        tk.Label(self, text="(First run? Enter any password to create a new vault.)",
                 fg="#888", font=("Helvetica", 10)).pack(pady=(12, 0))

    def _submit(self):
        pw = self._pw.get()
        if not pw:
            return
        self._status.config(text="Unlocking…")
        self.update()
        if vault.unlock(pw):
            self._on_unlock()
        else:
            self._status.config(text="Incorrect master password.")
            self._pw.set("")


class VaultFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self._all_entries = []
        self._build_toolbar()
        self._build_search()
        self._build_table()
        self._build_actions()
        self.refresh()
        self._check_pending()
        self._schedule_poll()

    def _build_toolbar(self):
        bar = tk.Frame(self, padx=10, pady=8, bg="#2c3e50")
        bar.pack(fill=tk.X)
        tk.Label(bar, text="Password Manager", font=("Helvetica", 14, "bold"),
                 bg="#2c3e50", fg="white").pack(side=tk.LEFT)
        tk.Button(bar, text="＋ Add Entry", command=self._add_dialog,
                  bg="#27ae60", fg="white", relief=tk.FLAT,
                  padx=10, activebackground="#2ecc71").pack(side=tk.RIGHT, padx=4)

    def _build_search(self):
        frame = tk.Frame(self, padx=10, pady=6)
        frame.pack(fill=tk.X)
        tk.Label(frame, text="Search:").pack(side=tk.LEFT)
        self._search = tk.StringVar()
        self._search.trace_add("write", lambda *_: self._filter())
        tk.Entry(frame, textvariable=self._search, width=44).pack(side=tk.LEFT, padx=6)
        tk.Button(frame, text="Refresh", command=self.refresh).pack(side=tk.RIGHT)

    def _build_table(self):
        frame = tk.Frame(self)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 6))

        cols = ("Site / URL", "Username", "Password", "Saved At")
        self._tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="extended")
        widths = (230, 190, 120, 175)
        for col, w in zip(cols, widths):
            self._tree.heading(col, text=col, anchor=tk.W)
            self._tree.column(col, width=w, anchor=tk.W)

        # single = first/only save (blue), latest = newest of repeated saves (green)
        self._tree.tag_configure("single", background="#d6eaf8", foreground="#1a4a6e")
        self._tree.tag_configure("latest", background="#d5f5e3", foreground="#1a5c34")
        # "old" entries get no tag — default row colour

        vsb = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self._tree.bind("<Double-1>", self._reveal_password)
        self._tree.bind("<<TreeviewSelect>>", self._on_selection_change)
        # Ctrl+A / Cmd+A — select all visible rows
        self._tree.bind("<Control-a>", lambda _: self._select_all())
        self._tree.bind("<Meta-a>",    lambda _: self._select_all())

    def _build_actions(self):
        bar = tk.Frame(self, padx=10, pady=6)
        bar.pack(fill=tk.X)
        tk.Button(bar, text="Show Password", command=self._reveal_password).pack(side=tk.LEFT, padx=3)
        tk.Button(bar, text="Copy Password", command=self._copy_password).pack(side=tk.LEFT, padx=3)

        tk.Frame(bar, width=1, bg="#ccc").pack(side=tk.LEFT, fill=tk.Y, padx=6)

        tk.Button(bar, text="Select All",          command=self._select_all).pack(side=tk.LEFT, padx=3)
        tk.Button(bar, text="Select Old Versions", command=self._select_old).pack(side=tk.LEFT, padx=3)
        self._del_btn = tk.Button(bar, text="Delete Selected", command=self._delete, fg="red")
        self._del_btn.pack(side=tk.LEFT, padx=3)

        # Legend
        legend = tk.Frame(bar)
        legend.pack(side=tk.RIGHT, padx=4)
        for bg, fg, label in (
            ("#d6eaf8", "#1a4a6e", "First save"),
            ("#d5f5e3", "#1a5c34", "Updated"),
            ("#f0f0f0", "#888",    "Old version"),
        ):
            swatch = tk.Label(legend, text="  ", bg=bg, relief=tk.SOLID, bd=1)
            swatch.pack(side=tk.LEFT, padx=(6, 2))
            tk.Label(legend, text=label, fg=fg, font=("Helvetica", 10)).pack(side=tk.LEFT)

        self._count_label = tk.Label(bar, text="", fg="#888")
        self._count_label.pack(side=tk.RIGHT, padx=(0, 12))

    def refresh(self):
        try:
            self._all_entries = vault.load_entries()
        except Exception as e:
            messagebox.showerror("Vault Error", str(e))
            return
        self._filter()

    def _filter(self):
        term = self._search.get().lower()
        self._tree.delete(*self._tree.get_children())
        count = 0
        for i, e in enumerate(self._all_entries):
            if term and term not in e.get("url", "").lower() \
                    and term not in e.get("username", "").lower() \
                    and term not in e.get("title", "").lower():
                continue
            saved = e.get("saved_at", "")[:19].replace("T", " ")
            status = e.get("status", "single")
            tag = status if status in ("single", "latest") else "old"
            self._tree.insert("", tk.END, iid=str(i), tags=(tag,), values=(
                e.get("title") or e.get("url", ""),
                e.get("username", ""),
                "••••••••",
                saved,
            ))
            count += 1
        total = len(self._all_entries)
        self._count_label.config(
            text=f"{count} of {total} entries" if term else f"{total} entries"
        )

    def _selected_idx(self) -> int | None:
        sel = self._tree.selection()
        return int(sel[0]) if sel else None

    def _selected_indices(self) -> list:
        return [int(iid) for iid in self._tree.selection()]

    def _on_selection_change(self, _event=None):
        n = len(self._tree.selection())
        if n > 1:
            self._del_btn.config(text=f"Delete Selected ({n})")
        else:
            self._del_btn.config(text="Delete Selected")

    def _select_all(self):
        self._tree.selection_set(self._tree.get_children())

    def _select_old(self):
        old_iids = [
            iid for iid in self._tree.get_children()
            if "old" in self._tree.item(iid, "tags")
        ]
        if old_iids:
            self._tree.selection_set(old_iids)
        else:
            messagebox.showinfo("", "No old-version entries visible.")

    def _reveal_password(self, _event=None):
        idx = self._selected_idx()
        if idx is None:
            return
        entry = self._all_entries[idx]
        site = entry.get("title") or entry.get("url", "")
        pw = entry.get("password", "")
        messagebox.showinfo("Password", f"Site:     {site}\nUsername: {entry.get('username','')}\nPassword: {pw}")

    def _copy_password(self):
        idx = self._selected_idx()
        if idx is None:
            messagebox.showinfo("", "Select an entry first.")
            return
        pw = self._all_entries[idx].get("password", "")
        self.clipboard_clear()
        self.clipboard_append(pw)
        messagebox.showinfo("Copied", "Password copied to clipboard.")

    def _delete(self):
        indices = self._selected_indices()
        if not indices:
            messagebox.showinfo("", "Select one or more entries first.")
            return
        n = len(indices)
        noun = "entry" if n == 1 else f"{n} entries"
        if not messagebox.askyesno("Delete", f"Permanently delete {noun}?"):
            return
        entries = vault.load_entries()
        for i in sorted(indices, reverse=True):  # reverse order keeps indices valid
            del entries[i]
        vault.save_entries(entries)
        self.refresh()

    def _add_dialog(self):
        win = tk.Toplevel(self)
        win.title("Add Entry")
        win.geometry("380x300")
        win.resizable(False, False)
        win.grab_set()

        fields = {}
        for label in ("URL", "Title", "Username", "Password"):
            row = tk.Frame(win, padx=20, pady=5)
            row.pack(fill=tk.X)
            tk.Label(row, text=label + ":", width=10, anchor=tk.W).pack(side=tk.LEFT)
            var = tk.StringVar()
            e = tk.Entry(row, textvariable=var, width=30)
            if label == "Password":
                e.config(show="*")
            e.pack(side=tk.LEFT)
            fields[label.lower()] = var

        def save():
            if not fields["username"].get() or not fields["password"].get():
                messagebox.showwarning("Missing Fields", "Username and Password are required.",
                                       parent=win)
                return
            entry = {
                "url": fields["url"].get(),
                "title": fields["title"].get(),
                "username": fields["username"].get(),
                "password": fields["password"].get(),
                "saved_at": datetime.datetime.now().isoformat(),
            }
            vault.add_entry(entry)
            self.refresh()
            win.destroy()

        btn_row = tk.Frame(win)
        btn_row.pack(pady=10)
        tk.Button(btn_row, text="Save", command=save, width=12,
                  bg="#27ae60", fg="white", relief=tk.FLAT).pack(side=tk.LEFT, padx=6)
        tk.Button(btn_row, text="Cancel", command=win.destroy, width=10).pack(side=tk.LEFT)

    def _check_pending(self):
        pending = vault.load_pending()
        if not pending:
            return
        count = len(pending)
        noun = "credential" if count == 1 else "credentials"
        if messagebox.askyesno(
            "Pending Credentials",
            f"{count} {noun} were captured by the browser extension\n"
            "while the vault was locked.\n\nSave them to the vault now?"
        ):
            merged = vault.merge_pending()
            self.refresh()
            messagebox.showinfo("Saved", f"{merged} {noun} added to the vault.")
        else:
            vault.clear_pending()

    def _schedule_poll(self):
        pending = vault.load_pending()
        if pending:
            self._check_pending()
        self.after(5000, self._schedule_poll)


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Password Manager")
        self.root.geometry("780x540")
        self.root.minsize(640, 420)
        # 'clam' is needed so ttk.Treeview row tag background colours work on macOS
        ttk.Style(self.root).theme_use("clam")
        self._show_login()
        # Force window to front on macOS when launched from .app bundle
        self.root.lift()
        self.root.call("wm", "attributes", ".", "-topmost", True)
        self.root.after(200, lambda: self.root.call("wm", "attributes", ".", "-topmost", False))

    def _show_login(self):
        for w in self.root.winfo_children():
            w.destroy()
        LoginFrame(self.root, self._on_unlock).pack(expand=True)

    def _on_unlock(self):
        vault.migrate_statuses()  # no-op if all entries already have a status
        for w in self.root.winfo_children():
            w.destroy()
        VaultFrame(self.root).pack(fill=tk.BOTH, expand=True)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
