#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Use the original X9D Plus as a temporary USB joystick. Leave its power switch OFF."""

import argparse
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import struct
import sys
import time

from calibration import PRODUCT, PROFILE, restore, write_private

import usb.core
import usb.util

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
RAM = 0x20008000
ROM = 0x08000000
BLOCK = 2048
LIMIT = 16 * 1024
PIN = Path.home() / ".taranis-usb" / "paired"
# Test ID shared by multiple projects. Never identify an active gamepad by PID alone.
TEST_IDS = {"idVendor": 0x1209, "idProduct": 0x0001}


class Stop(RuntimeError):
    """Stop the operation and give the operator a short recovery message."""


def require(condition, message):
    if not condition:
        raise Stop(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate_image(data, expected):
    require(digest(data) == expected, "Image checksum mismatch. Rebuild before pairing.")
    require(64 < len(data) <= LIMIT and len(data) % 4 == 0, "Invalid RAM image length.")
    stack, *vectors = struct.unpack_from("<16I", data)
    require(stack == 0x20010000, "Invalid stack address.")
    require(all(RAM + 64 <= v < RAM + len(data) and v & 1 for v in vectors),
            "An exception vector points outside the RAM image.")


def image():
    binary = BUILD / "pad.bin"
    checksum = BUILD / "pad.sha256"
    require(binary.is_file() and checksum.is_file(), "First run python3 build.py --private-test")
    data = binary.read_bytes()
    validate_image(data, checksum.read_text().strip())
    return data


class Dfu:
    """Small subset of ST AN3156. All writes and execution use a fixed SRAM base."""

    def __init__(self, device):
        self.dev = device

    def _in(self, request, block, size):
        data = bytes(self.dev.ctrl_transfer(0xA1, request, block, 0, size, timeout=2000))
        require(len(data) == size, "Incomplete USB response.")
        return data

    def _out(self, request, block, data=b""):
        size = self.dev.ctrl_transfer(0x21, request, block, 0, data, timeout=2000)
        require(size == len(data), "Short transfer. Reconnect USB.")

    def status(self, initial=False):
        status = self._in(3, 0, 6)
        # Some hosts leave DFU in errNOTDONE at enumeration. Acknowledge only that case.
        if initial and status[0] == 10 and status[4] == 10:
            self._out(4, 0)
            return self.status()
        require(status[0] == 0, f"DFU status {status[0]}. Stop and reconnect the radio.")
        return status[4], int.from_bytes(status[1:4], "little")

    def complete(self):
        for _ in range(8):
            state, delay = self.status()
            if state == 5:
                return
            require(state == 4 and delay <= 1000, "Unexpected DFU transition.")
            time.sleep(max(0.003, delay / 1000))
        raise Stop("No completion from the USB bootloader.")

    def idle(self, initial=False):
        require(self.status(initial)[0] == 2, "Device is busy. Reconnect the powered-off radio.")

    def abort(self):
        self._out(6, 0)
        self.idle()

    def _point(self, base):
        require(base in (ROM, ROM + 32768, RAM), "Unsupported address.")
        self.idle()
        self._out(1, 0, b"\x21" + struct.pack("<I", base))
        self.complete()

    def read(self, base, size):
        bounds = {ROM: 32768, ROM + 32768: 512 * 1024 - 32768, RAM: LIMIT}
        require(0 < size <= bounds.get(base, 0), "Read outside allowed region.")
        self._point(base)
        self.abort()
        data = bytearray()
        for offset in range(0, size, BLOCK):
            data.extend(self._in(2, 2 + offset // BLOCK, min(BLOCK, size - offset)))
        self.abort()
        return bytes(data)

    def identify(self):
        # The ST DFU descriptor is common to many devices. Never use it as model proof.
        boot = self.read(ROM, 32768)
        match = re.search(rb"Taranis BootLoader - ([0-9]+\.[0-9]+\.[0-9]+)", boot)
        require(match, "Unknown bootloader. Only the original OpenTX X9D Plus is supported.")
        app = self.read(ROM + 32768, 512 * 1024 - 32768)
        # Require the model-specific OpenTX build string and reject later revisions.
        label = app.lower()
        require(b"opentx-taranis-plus" in label and b"x9dp2019" not in label
                and not re.search(rb"taranis[-_ ]?plus[-_ ]?2019", label),
                "No supported OpenTX X9D Plus build label. No RAM download attempted.")
        return match.group(1).decode("ascii"), digest(boot + app)

    def load(self, data, expected, fingerprint):
        validate_image(data, expected)
        before = self.read(ROM, 32768)
        require(self.read(RAM, len(data)) != before[:len(data)], "SRAM selection check failed.")
        self._point(RAM)
        for offset in range(0, len(data), BLOCK):
            part = data[offset:offset + BLOCK]
            require(RAM + offset + len(part) <= 0x2000C000, "Invalid transfer window.")
            require(self.status()[0] == 5, "DFU is not ready to receive RAM data.")
            self._out(1, 2 + offset // BLOCK, part)
            self.complete()
        self.abort()
        require(self.read(RAM, len(data)) == data, "RAM readback failed. Stopping.")
        require(self.identify()[1] == fingerprint, "Installed image changed. Stopping.")
        print(f"Verified {len(data)} bytes in RAM and checked the installed image.")
        self._point(RAM)
        self._out(1, 0)
        try:
            self.status()
        except usb.core.USBError:
            # A device may disconnect immediately on Leave DFU. Confirm the new HID below.
            pass


@contextmanager
def connected(expected=None):
    devices = list(usb.core.find(find_all=True, idVendor=0x0483, idProduct=0xDF11))
    require(len(devices) == 1, "Connect exactly one powered-off X9D Plus with a USB data cable.")
    dev = devices[0]
    try:
        require(dev.product == "STM32  BOOTLOADER" and dev.bcdDevice == 0x2200
                and dev.serial_number, "Unexpected bootloader descriptor.")
        serial = digest(dev.serial_number.encode("ascii"))
        if expected is not None:
            require(serial == expected, "Different radio. No interface claimed.")
        interface = dev.get_active_configuration()[(0, 0)]
        require((interface.bInterfaceClass, interface.bInterfaceSubClass,
                 interface.bInterfaceProtocol) == (254, 1, 2), "Unexpected USB interface.")
        usb.util.claim_interface(dev, 0)
        dfu = Dfu(dev)
        dfu.idle(initial=True)
        yield dfu, serial
    finally:
        usb.util.dispose_resources(dev)


def active():
    for dev in usb.core.find(find_all=True, **TEST_IDS):
        try:
            if dev.product == PRODUCT and dev.bcdDevice == 0x0300:
                return True
        except usb.core.USBError:
            continue
        finally:
            usb.util.dispose_resources(dev)
    return False


def execute(command, *, automatic=False):
    if automatic:
        require(command == "start", "Automatic mode only supports start.")
    if active():
        if automatic:
            return  # Do not change calibration or interrupt a game in progress.
        if command == "start":
            restore()
        print(f"{PRODUCT} is already connected. Unplug USB to leave joystick mode.")
        return
    if command == "start":
        require(PIN.is_file(), "First run python3 taranis.py pair --model x9d-plus")
        approved = PIN.read_text().splitlines()
        require(len(approved) == 2, "Invalid local pairing. Pair again.")
    connection = connected(expected=approved[0]) if automatic else connected()
    with connection as (dfu, serial):
        if command == "start":
            require(serial == approved[0], "Different radio. No download attempted.")
        version, fingerprint = dfu.identify()
        print(f"OpenTX Taranis Plus detected. Bootloader {version}.")
        if command == "probe":
            return
        data = image()
        if command == "pair":
            if PIN.exists() and PIN.read_text().splitlines()[:1] != [serial] and PROFILE.exists():
                raise Stop("Move the existing profile.json to a safe place before pairing another radio.")
            write_private(PIN, f"{serial}\n{digest(data)}\n")
            print("Paired this radio and local build. Run python3 taranis.py start")
            return
        require(command == "start", "Unknown operation.")
        require(digest(data) == approved[1], "Different local build. Review it and pair again.")
        dfu.load(data, approved[1], fingerprint)
    for _ in range(80):
        time.sleep(0.15)
        if active():
            restore()
            print(f"{PRODUCT} connected. Keep the switch OFF and open your game.")
            return
    raise Stop("No joystick appeared. Unplug USB and check the troubleshooting guide.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("probe", help="Identify the radio without downloading to RAM.")
    pair = sub.add_parser("pair", help="Approve the connected radio and local image on this computer.")
    pair.add_argument("--model", choices=["x9d-plus"], required=True,
                      help="Confirm an original, pre-2019 X9D Plus.")
    sub.add_parser("start", help="Run the paired local joystick image until power is removed.")
    panel = sub.add_parser("calibrate", help="Open the private calibration and test panel.")
    panel.add_argument("--no-browser", action="store_true", help="Only print the local URL.")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.command == "calibrate":
            from panel import serve
            serve(not args.no_browser)
        else:
            execute(args.command)
    except (Stop, usb.core.USBError, usb.core.NoBackendError, OSError, ValueError) as error:
        print(f"Stopped. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
