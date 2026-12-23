# SPDX-License-Identifier: GPL-3.0-or-later
"""No real USB, pairing files, or desktop services are touched."""
from pathlib import Path
import plistlib
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import autoconnect as auto


class Reconnect(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.radio = SimpleNamespace(bus=1, address=2, product="STM32  BOOTLOADER",
                                     bcdDevice=0x2200, serial_number="fixture")
        self.image = b"fixture-build"
        self.pin = home / "paired"
        self.pin.write_text(auto.tx.digest(b"fixture")+"\n"+auto.tx.digest(self.image)+"\n")
        self.profile = home / "profile"
        self.profile.write_text("{}")
        self.mock(auto.tx, "PIN", self.pin)
        self.mock(auto.tx, "image", return_value=self.image)
        self.execute = self.mock(auto.tx, "execute")
        self.mock(auto.calibration, "PROFILE", self.profile)
        self.load = self.mock(auto.calibration, "load")
        self.usb = self.mock(auto.usb.core, "find", return_value=[self.radio])
        self.mock(auto.usb.util, "dispose_resources")
        self.service = self.mock(auto.subprocess, "run")
        self.service.return_value.returncode = 0
        self.mock(auto, "AGENT", home / "test.plist")
        self.mock(auto, "UNIT", home / "test.service")
        self.mock(auto.os, "getuid", return_value=123)

    def mock(self, obj, key, *args, **kw):
        patcher = patch.object(obj, key, *args, **kw)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def test_start_once_per_connection(self):
        w = auto.Watcher()
        w.scan()
        w.scan()
        self.execute.assert_called_once_with("start", automatic=True)
        self.usb.return_value = []
        w.scan()
        self.usb.return_value = [self.radio]
        w.scan()
        self.radio.address += 1
        w.scan()
        self.assertEqual(self.execute.call_count, 3)

    def test_no_unknown_or_ambiguous_device(self):
        w = auto.Watcher()
        self.usb.return_value = [self.radio, self.radio]
        w.scan()
        self.usb.return_value = [self.radio]
        self.radio.serial_number = "unpaired"
        w.scan()
        self.radio.serial_number = "fixture"
        self.radio.product = "other"
        w.scan()
        self.execute.assert_not_called()

    def test_stop_after_error(self):
        w = auto.Watcher()
        self.execute.side_effect = auto.tx.Stop("failed")
        with self.assertRaises(auto.tx.Stop):
            w.scan()
        w.scan()
        self.execute.assert_called_once()

    def test_require_pair_image_and_profile(self):
        w = auto.Watcher()
        self.profile.unlink()
        with self.assertRaises(auto.tx.Stop):
            w.scan()
        self.profile.write_text("{}")
        self.load.side_effect = ValueError()
        with self.assertRaises(ValueError):
            auto.Watcher()
        self.load.side_effect = None
        auto.tx.image.return_value = b"changed"
        with self.assertRaises(auto.tx.Stop):
            auto.Watcher()
        self.pin.unlink()
        with self.assertRaises(auto.tx.Stop):
            auto.Watcher()
        self.execute.assert_not_called()

    def test_serial_checked_before_claim(self):
        with patch.object(auto.usb.util, "claim_interface") as claim:
            with self.assertRaisesRegex(auto.tx.Stop, "Different radio"):
                with auto.tx.connected(expected="someone else"):
                    self.fail("unexpectedly opened a different radio")
            claim.assert_not_called()

    def test_login_round_trip(self):
        for platform, path in (("darwin", auto.AGENT), ("linux", auto.UNIT)):
            with patch.object(auto.sys, "platform", platform):
                auto.login(True)
                if platform == "darwin":
                    args = plistlib.loads(path.read_bytes())["ProgramArguments"]
                    self.assertEqual(args[-1], "run")
                    self.assertEqual(args[0], auto.sys.executable)
                else:
                    self.assertIn('"-I" "-B"', path.read_text())
                with self.assertRaises(auto.tx.Stop):
                    auto.login(True)
                auto.login(False)
                self.assertFalse(path.exists())
                path.write_text("someone else's file")
                with self.assertRaises(auto.tx.Stop):
                    auto.login(False)
                self.assertTrue(path.exists())
        self.assertTrue(self.profile.exists())
        self.assertTrue(self.pin.exists())
