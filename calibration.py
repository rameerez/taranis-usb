# SPDX-License-Identifier: GPL-3.0-or-later
"""HID calibration shared by the loader and local dashboard. No DFU here."""

from contextlib import contextmanager
import ctypes
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import time

import hid

HOME = Path.home() / ".taranis-usb"
PROFILE = HOME / "profile.json"
PRODUCT = "Taranis USB X9D Plus"
DEFAULT = dict(ranges=[[0, 2048, 4095] for _ in range(8)], centered=11, invert=0,
               dead=20, margin=16, jitter=6)


def encode(cfg, token):
    if not isinstance(cfg, dict) or set(cfg) != set(DEFAULT):
        raise ValueError("Invalid profile. Use a Taranis USB settings export.")
    ranges = cfg.get("ranges")
    if not isinstance(ranges, list) or len(ranges) != 8:
        raise ValueError("Provide all eight axis ranges.")
    for i, row in enumerate(ranges):
        if not isinstance(row, list) or len(row) != 3 or not all(type(v) is int for v in row):
            raise ValueError(f"A{i} needs minimum, center and maximum.")
        lo, mid, hi = row
        if not (0 <= lo < mid < hi <= 4095 and hi-lo >= 1600 and mid-lo >= 500 and hi-mid >= 500):
            raise ValueError(f"A{i} needs more travel or a better center measurement.")
    for key, limit in (("centered", 255), ("invert", 255), ("dead", 100), ("margin", 50), ("jitter", 24)):
        if type(cfg.get(key)) is not int or not 0 <= cfg[key] <= limit:
            raise ValueError(f"{key} must be a whole number from 0 to {limit}.")
    return struct.pack("<4s24H6BH", b"TUC1", *(n for row in ranges for n in row),
                       cfg["centered"], cfg["invert"], cfg["dead"], cfg["margin"],
                       cfg["jitter"], 0, token)


def write_private(path, text):
    path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        tmp.write(text)
    os.replace(tmp.name, path)


def load():
    cfg = json.loads(PROFILE.read_text()) if PROFILE.is_file() else DEFAULT
    encode(cfg, 1)
    return cfg


@contextmanager
def joystick():
    # Keep macOS games able to read the pad while this short-lived handle is open.
    if sys.platform == "darwin":
        lib = ctypes.CDLL(hid.__file__)
        lib.hid_darwin_set_open_exclusive(0)
    candidates = [d for d in hid.enumerate(0x1209, 1)
                  if d["product_string"] == PRODUCT and d["release_number"] == 0x300
                  and d["usage_page"] in (0, 1) and d["usage"] in (0, 4)]
    if len(candidates) != 1:
        raise OSError("Connect exactly one running Taranis USB joystick.")
    dev = hid.device()
    dev.open_path(candidates[0]["path"])
    try:
        yield dev
    finally:
        dev.close()


def snapshot(dev):
    for attempt in range(3):
        try:
            data = bytes(dev.get_feature_report(0, 61))
            break
        except OSError:
            if attempt == 2:
                raise
            time.sleep(0.02)
    if data[:1] == b"\0":
        data = data[1:]
    if len(data) != 60 or data[:4] != b"TUR1":
        raise OSError("Unsupported Taranis USB calibration report.")
    nums = struct.unpack_from("<16HIH", data, 4)
    return dict(raw=nums[:8], output=nums[8:16], buttons=nums[16], token=nums[17])


def apply(dev, cfg, save=False):
    old = snapshot(dev)["token"]
    token = old % 65535 + 1
    packet = encode(cfg, token)
    if dev.send_feature_report(b"\0" + packet) < len(packet):
        raise OSError("Short calibration transfer.")
    for _ in range(20):
        time.sleep(0.01)
        state = snapshot(dev)
        if state["token"] == token:
            if save:
                write_private(PROFILE, json.dumps(cfg, indent=2) + "\n")
            return state
    raise OSError("The radio did not acknowledge the profile. Nothing saved.")


def restore():
    for _ in range(15):
        try:
            with joystick() as dev:
                apply(dev, load())
                return
        except OSError:
            time.sleep(0.2)
    raise OSError("Could not verify the joystick profile. Check HID permissions and retry start.")
