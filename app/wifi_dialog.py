"""Wi-Fi setup dialog for the initial USB-to-Wi-Fi handoff."""

import string
import tkinter as tk
from tkinter import simpledialog, ttk

from wifi_profile import forget_profile, load_profile


class WifiDialog(simpledialog.Dialog):
    def __init__(self, parent, translate):
        self.t = translate
        self.result = None
        super().__init__(parent, self.t("wifi_title"))

    def body(self, master):
        error = ""
        try:
            profile = load_profile()
        except (OSError, ValueError):
            profile = None
            error = self.t("wifi_profile_error")
        name, password = profile or ("", "")
        self.ssid = tk.StringVar(self, name)
        self.password = tk.StringVar(self, password)
        self.remember = tk.BooleanVar(self, bool(profile))
        ttk.Label(master, text=self.t("wifi_hint"), wraplength=350).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(2, 10))
        ttk.Label(master, text=self.t("wifi_ssid")).grid(row=1, column=0, sticky="w", padx=(0, 8))
        entry = ttk.Entry(master, textvariable=self.ssid, width=28)
        entry.grid(row=1, column=1, sticky="ew")
        ttk.Label(master, text=self.t("wifi_password")).grid(row=2, column=0, sticky="w")
        ttk.Entry(master, textvariable=self.password, show="•", width=28).grid(
            row=2, column=1, sticky="ew", pady=(5, 0))
        ttk.Checkbutton(master, text=self.t("wifi_remember"), variable=self.remember).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.status = ttk.Label(master, text=error, wraplength=350)
        self.status.grid(row=4, column=0, columnspan=2, sticky="w")
        return entry

    def buttonbox(self):
        buttons = ttk.Frame(self, padding=(8, 0, 8, 8))
        ttk.Button(buttons, text=self.t("wifi_forget"), command=self.forget).pack(side="left", padx=(0, 12))
        ttk.Button(buttons, text=self.t("wifi_connect"), command=self.ok).pack(side="right")
        ttk.Button(buttons, text=self.t("cancel"), command=self.cancel).pack(side="right", padx=(0, 6))
        buttons.pack(fill="x")
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def forget(self):
        try:
            forget_profile()
        except OSError:
            self.status.configure(text=self.t("wifi_profile_error"))
            return
        self.ssid.set("")
        self.password.set("")
        self.remember.set(False)
        self.status.configure(text=self.t("wifi_forgotten"))
        self.initial_focus.focus_set()

    def validate(self):
        ssid = self.ssid.get().encode("utf-8")
        password = self.password.get()
        size = len(password.encode("utf-8"))
        valid_key = len(password) == 64 and all(char in string.hexdigits for char in password)
        if not 1 <= len(ssid) <= 32 or not (8 <= size <= 63 or valid_key):
            self.status.configure(text=self.t("wifi_invalid"))
            return False
        return True

    def apply(self):
        self.result = (self.ssid.get(), self.password.get(), self.remember.get())
