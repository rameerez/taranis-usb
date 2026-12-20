# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the actual loader against a simulated bootloader, never real USB."""
import contextlib
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import calibration as c
import taranis as t


class MockDFU:
    def __init__(self):
        self.rom = b"Taranis BootLoader - 2.1.6".ljust(32768, b"\0")
        self.app = b"opentx-taranis-plus".ljust(512*1024-32768, b"\0")
        self.sram = bytearray(t.LIMIT)
        self.pointer = None
        self.transfers = []
        self.state = 2
        self.running = False
        self.fail_readback = False

    def ctrl_transfer(self, typ, op, block, interface, data, timeout=None):
        assert interface == 0
        if typ == 0xa1 and op == 3:
            return bytes((0, 0, 0, 0, self.state, 0))
        if typ == 0x21 and op == 6:
            self.state = 2
            return 0
        if typ == 0x21 and op == 1:
            if not block:
                if not data:
                    assert self.pointer == t.RAM and self.transfers
                    self.running = True
                    self.state = 7
                    return 0
                assert len(data) == 5 and data[0] == 0x21
                self.pointer = int.from_bytes(data[1:], "little")
                assert self.pointer in (t.RAM, t.ROM, t.ROM+32768)
                self.state = 5
                return 5
            assert block >= 2 and self.pointer == t.RAM
            off = (block-2)*2048
            assert len(data) <= 2048 and off+len(data) <= len(self.sram)
            self.sram[off:off+len(data)] = data
            self.transfers.append((off, len(data)))
            self.state = 5
            return len(data)
        if typ == 0xa1 and op == 2:
            off = (block-2)*2048
            if self.pointer == t.ROM:
                return self.rom[off:off+data]
            if self.pointer == t.ROM+32768:
                return self.app[off:off+data]
            if self.fail_readback and self.transfers:
                return bytes(data)
            return self.sram[off:off+data]
        raise AssertionError((typ, op, block))


class Loader(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        home = Path(self.tmp.name)
        self.hw = MockDFU()
        self.dfu = t.Dfu(self.hw)
        self.data = struct.pack("<16I", 0x20010000, *([t.RAM+65]*15)).ljust(4100, b"\0")

        @contextlib.contextmanager
        def connection():
            yield self.dfu, "unit-A"

        for p in (patch.object(t, "PIN", home/"pin"), patch.object(t, "PROFILE", home/"p"),
                  patch.object(t, "active", side_effect=lambda: self.hw.running),
                  patch.object(t, "connected", connection), patch.object(t, "restore"),
                  patch.object(t, "image", side_effect=lambda: self.data)):
            p.start()
            self.addCleanup(p.stop)

    def test_pair_then_start(self):
        t.execute("probe")
        t.execute("pair")
        self.assertFalse(self.hw.transfers)
        t.execute("start")
        self.assertTrue(self.hw.running)
        self.assertEqual(self.hw.sram[:len(self.data)], self.data)
        self.assertEqual(self.hw.transfers, [(0,2048), (2048,2048), (4096,4)])

    def test_bad_readback(self):
        t.execute("pair")
        self.hw.fail_readback = True
        with self.assertRaisesRegex(t.Stop, "RAM readback"):
            t.execute("start")
        self.assertFalse(self.hw.running)

    def test_unknown_target(self):
        for label in (b"other", b"opentx-taranis-plus-2019", b"opentx-x9dp2019"):
            self.hw.app = label.ljust(len(self.hw.app), b"\0")
            with self.assertRaises(t.Stop):
                t.execute("pair")
        self.assertFalse(self.hw.transfers)

    def test_wrong_device(self):
        t.PIN.write_text("unit-B\n123\n")
        with self.assertRaisesRegex(t.Stop, "Different radio"):
            t.execute("start")
        self.assertFalse(self.hw.transfers)

    def test_changed_binary(self):
        t.execute("pair")
        self.data += b"oops"
        with self.assertRaisesRegex(t.Stop, "Different local build"):
            t.execute("start")
        self.assertFalse(self.hw.transfers)

    def test_bounds_and_vectors(self):
        for bad in (b"", self.data[:68], self.data + bytes(t.LIMIT),
                    self.data[:4] + (t.ROM+65).to_bytes(4,"little") + self.data[8:]):
            if len(bad) == 68:
                bad = bad[:4] + (t.RAM+69).to_bytes(4,"little") + bad[8:]
            with self.assertRaises(t.Stop):
                t.validate_image(bad, t.digest(bad))
        with self.assertRaises(t.Stop):
            self.dfu.read(t.RAM, t.LIMIT+1)
        with self.assertRaises(t.Stop):
            self.dfu._point(0)
        self.assertFalse(self.hw.transfers)



class FakeJoystick:
    def __init__(self):
        self.token = 0

    def get_feature_report(self, number, length):
        assert number == 0 and length == 61
        return struct.pack("<4s16HIH18x", b"TUR1", *([2047]*16), 0, self.token)

    def send_feature_report(self, packet):
        assert packet[:5] == b"\0TUC1" and len(packet) == 61
        self.token = int.from_bytes(packet[-2:], "little")
        return len(packet)


class Calibration(unittest.TestCase):
    def test_profile(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(c, "PROFILE", Path(tmp)/"data"):
            dev = FakeJoystick()
            cfg = dict(c.DEFAULT, invert=5)
            self.assertEqual(c.apply(dev, cfg, save=True)["token"], 1)
            self.assertEqual(c.load(), cfg)
            c.apply(dev, c.DEFAULT)
            self.assertEqual(c.load(), cfg)

    def test_invalid_profiles(self):
        for cfg in [None, [], {}, dict(c.DEFAULT, unrelated=True)]:
            with self.assertRaises(ValueError):
                c.encode(cfg, 1)
        for kw in [dict(jitter=25), dict(invert=257), dict(ranges=[[0,0,4095]]*8),
                   dict(dead=-1), dict(margin=51), dict(ranges=[[0,2048,4095]]*7)]:
            with self.assertRaises(ValueError):
                c.encode(dict(c.DEFAULT, **kw), 1)


class Discovery(unittest.TestCase):
    def test_ambiguous_device(self):
        with patch.object(t.usb.core, "find", return_value=[MockDFU(), MockDFU()]):
            with self.assertRaises(t.Stop), t.connected():
                self.fail("must reject multiple devices")
