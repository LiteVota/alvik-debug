"""Store one optional Wi-Fi profile protected by the current Windows user."""

from contextlib import suppress
import ctypes as ct
from ctypes import wintypes as w
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from windows_serial import bind, check, kernel


PROFILE_PATH = Path(os.environ["LOCALAPPDATA"]) / "Alvik Debug" / "wifi-profile.bin"


class Blob(ct.Structure):
    _fields_ = [("size", w.DWORD), ("data", ct.c_void_p)]


crypt32 = ct.WinDLL("crypt32", use_last_error=True)
protect = bind(crypt32, "CryptProtectData", w.BOOL, ct.POINTER(Blob), w.LPCWSTR,
               ct.c_void_p, ct.c_void_p, ct.c_void_p, w.DWORD, ct.POINTER(Blob))
unprotect = bind(crypt32, "CryptUnprotectData", w.BOOL, ct.POINTER(Blob), ct.c_void_p,
                 ct.c_void_p, ct.c_void_p, ct.c_void_p, w.DWORD, ct.POINTER(Blob))
free = bind(kernel, "LocalFree", ct.c_void_p, ct.c_void_p)


def transform(function, data):
    buffer = ct.create_string_buffer(data)
    original = Blob(len(data), ct.addressof(buffer))
    result = Blob()
    # Current user scope, with any system credential prompts disabled.
    check(function(ct.byref(original), None, None, None, None, 1, ct.byref(result)))
    try:
        return ct.string_at(result.data, result.size)
    finally:
        free(result.data)


def load_profile():
    try:
        data = PROFILE_PATH.read_bytes()
    except FileNotFoundError:
        return None
    profile = json.loads(transform(unprotect, data))
    if not isinstance(profile, list) or len(profile) != 2 or not all(isinstance(item, str) for item in profile):
        raise ValueError("Invalid saved Wi-Fi profile")
    return tuple(profile)


def save_profile(ssid, password):
    data = transform(protect, json.dumps([ssid, password]).encode("utf-8"))
    PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = NamedTemporaryFile(dir=PROFILE_PATH.parent, delete=False)
    try:
        with temporary:
            temporary.write(data)
        os.replace(temporary.name, PROFILE_PATH)
    finally:
        with suppress(FileNotFoundError):
            os.unlink(temporary.name)


def forget_profile():
    PROFILE_PATH.unlink(missing_ok=True)
