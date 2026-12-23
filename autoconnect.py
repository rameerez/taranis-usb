#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Restore a previously paired X9D Plus on USB arrival. No pairing or building."""
import argparse
import os
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import time

# The login service runs this file in isolated mode.
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import calibration
import taranis as tx
import usb.core
import usb.util

LABEL = "io.github.rameerez.taranis-usb"
AGENT = Path.home() / "Library" / "LaunchAgents" / (LABEL + ".plist")
UNIT = Path.home() / ".config" / "systemd" / "user" / (LABEL + ".service")
TRANSIENT = (OSError, usb.core.USBError, usb.core.NoBackendError)


def approved():
    tx.require(tx.PIN.is_file(), "Pair a confirmed pre-2019 X9D Plus first.")
    pin = tx.PIN.read_text().splitlines()
    tx.require(len(pin) == 2 and all(re.fullmatch("[0-9a-f]{64}", part) for part in pin),
               "Check the local pairing file.")
    tx.require(tx.digest(tx.image()) == pin[1], "Different build. Review before pairing again.")
    tx.require(calibration.PROFILE.is_file(), "Save your own calibration first.")
    calibration.load()
    return pin[0]


def attached():
    """Only enumerate bootloaders. Never open a gamepad while waiting."""
    devices = list(usb.core.find(find_all=True, idVendor=0x0483, idProduct=0xDF11))
    try:
        if len(devices) != 1:
            return None
        dev = devices[0]
        if dev.bcdDevice != 0x2200 or dev.product != "STM32  BOOTLOADER" or not dev.serial_number:
            return None
        return dev.bus, dev.address, tx.digest(dev.serial_number.encode("ascii"))
    finally:
        for device in devices:
            usb.util.dispose_resources(device)


class Watcher:
    def __init__(self):
        self.identity = approved()
        self.previous = None

    def scan(self):
        found = attached()
        if found is None:
            self.previous = None
            return
        if found == self.previous or found[2] != self.identity:
            return
        # Latch before starting. A failed transfer must not repeat in a loop.
        self.previous = found
        tx.require(approved() == self.identity, "Pairing changed. Restart auto-connect.")
        tx.execute("start", automatic=True)


def watch():
    watcher = Watcher()
    if sys.platform in ("darwin", "linux"):
        import fcntl
        # Keep the handle alive for the lifetime of the watcher.
        lock = (tx.PIN.parent / "watch.lock").open("a")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise tx.Stop("Another auto-connect watcher is already running.") from None
    print("Waiting for your paired X9D Plus. Leave the power switch OFF.", flush=True)
    while True:
        try:
            watcher.scan()
        except (tx.Stop, ValueError):
            print("Checks failed. Check pairing and calibration before reconnecting.", flush=True)
        except TRANSIENT:
            # The USB bus may disappear briefly during suspend or enumeration.
            time.sleep(1)
        time.sleep(0.8)


def service():
    # Keep the venv path. Resolving the Python symlink would skip its packages.
    args = [sys.executable, "-I", "-B", str(ROOT / "autoconnect.py"), "run"]
    if sys.platform == "darwin":
        data = plistlib.dumps(dict(Label=LABEL, ProgramArguments=args, RunAtLoad=True,
                                  KeepAlive=True, ThrottleInterval=30,
                                  EnvironmentVariables={"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"}))
        return AGENT, data
    tx.require(sys.platform == "linux", "Login startup supports macOS and Linux with systemd. Use run instead.")
    def quote(arg):
        tx.require(not any(ord(c) < 32 for c in arg), "Use a simple checkout path.")
        escaped = arg.replace("\\", "\\\\").replace('"', '\\"').replace('%', '%%').replace('$', '$$')
        return '"' + escaped + '"'
    cmd = " ".join(map(quote, args))
    return UNIT, ("[Unit]\nDescription=Taranis USB reconnect\n[Service]\n"
                  f"ExecStart={cmd}\nRestart=on-failure\nRestartSec=30\n"
                  "NoNewPrivileges=yes\n[Install]\nWantedBy=default.target\n").encode()


def login(install):
    path, data = service()
    tx.require(os.getuid() != 0, "Use your desktop user, without sudo.")
    if install:
        approved()
        path.parent.mkdir(parents=True, exist_ok=True)
        tx.require(not path.is_symlink() and not path.exists(), "Login item exists. Remove it before reinstalling.")
        with path.open("xb") as file:
            file.write(data)
    else:
        tx.require(path.is_file() and not path.is_symlink() and path.read_bytes() == data,
                   "No matching login item for this checkout and Python environment.")
    if sys.platform == "darwin":
        domain = f"gui/{os.getuid()}"
        if install:
            subprocess.run(["launchctl", "bootstrap", domain, str(path)], check=True)
        else:
            target = f"{domain}/{LABEL}"
            if subprocess.run(["launchctl", "print", target], capture_output=True).returncode == 0:
                subprocess.run(["launchctl", "bootout", target], check=True)
    else:
        ctl = ["systemctl", "--user"]
        if install:
            subprocess.run(ctl + ["daemon-reload"], check=True)
        subprocess.run(ctl + ["enable" if install else "disable", "--now", path.name], check=True)
    if not install:
        path.unlink()
        if sys.platform == "linux":
            subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    print("Auto-connect enabled at login." if install else "Auto-connect removed. Pairing and calibration retained.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "install", "remove"])
    command = parser.parse_args().command
    os.umask(0o077)
    try:
        if command == "run":
            watch()
        else:
            login(command == "install")
    except KeyboardInterrupt:
        return 0
    except (tx.Stop, ValueError, *TRANSIENT, subprocess.CalledProcessError) as error:
        print(f"Stopped. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
