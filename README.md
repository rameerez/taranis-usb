# Taranis USB · FrSky Taranis X9D Plus joystick for FPV simulators

Use a **FrSky Taranis X9D Plus (X9D+)** as a USB HID joystick for FPV drone simulators and games, even with a dead battery. On the tested pre-2019 OpenTX radio, a Mini-USB data cable powered the controls with the switch **OFF** and the screen dark. The program runs in RAM until you unplug it. No firmware flashing or trainer cable is required.

[Project website](https://rameerez.github.io/taranis-usb/) · [Identify your radio](#is-my-taranis-x9d-compatible) · [Set up the joystick](#first-use) · [Automatic reconnect](#automatic-reconnect) · [FPV controls and button map](docs/pilot-guide.md) · [Troubleshooting](#troubleshooting)

- **8 analog axes** with measured endpoints, independent centers, reversal and noise suppression.
- **28 digital inputs** including both ends of each three-position switch, both trim sets and all six front keys.
- **Listen** to identify any control by moving it. See its radio label, zero-based index and one-based game number.
- **Local calibration** with live preview, restore, export and import. The radio sends calibrated reports directly to the game. You can close the panel.

## Is my Taranis X9D compatible?

The tested transmitter's rear label says **Taranis X9D**. Its installed OpenTX firmware identifies it as an **X9D Plus**. Use these shared markings to recognize the radio family, then confirm the hardware revision and run `python taranis.py probe` before pairing.

| Where to look | What the tested radio shows |
| --- | --- |
| Radio family | FrSky 2.4 GHz ACCST Digital Telemetry Radio System |
| Manufacturer | FrSky Electronic Co., Ltd. · Made in China |
| Case and conformity marking | Taranis X9D · CE 2200 |
| FCC ID | **XYFX91216DK** · product code **X91216DK** |
| Printed electrical rating | **DC 7.2V 260mA** (7.2 V DC, 260 mA) |
| Rear ports | DSC · USB · HEADPHONES. Use the Mini-USB data port. |
| OpenTX target | `opentx-taranis-plus` · pre-2019 X9D Plus |
| USB with the radio switched off | STM32 BOOTLOADER · USB VID:PID `0483:DF11` |

The [FrSky FCC label exhibit](https://fcc.report/FCC-ID/XYFX91216DK/1997136.pdf) documents the shared ID and rating. The [FrSky X9D Plus manual](https://horejsi.cz/DataFilesEN/hyperion/FRS-X9DPLUS-MAN.pdf) shows the controls. The rating is printed on the transmitter. **Never apply 7.2 V to the USB port.** This software does not charge the battery.

**A matching sticker alone is insufficient.** The plain X9D and X9D Plus 2019 are outside the tested target. If the model or the probe result is uncertain, stop before pairing. Keep serial numbers, USB device fingerprints and pairing files private.

![Taranis USB calibration dashboard with two live sticks, eight axes, a Listen button and 28 contacts. Example readings.](docs/panel.png)

## Before connecting

This is experimental software for **private simulator testing**. Hardware verified on one **pre-2019 X9D Plus running OpenTX**, using macOS and Chrome. Other radios, modified boards and other firmware builds are unverified. Leave the model checks intact.

This project uses the shared [pid.codes test identifier 1209:0001](https://pid.codes/1209/0001/). It is **not unique** and is restricted to private testing. Never use it on devices you distribute, sell or manufacture. This repository distributes source only. Acquire an appropriate USB identifier before shipping hardware.

Keep aircraft disconnected. The program reads physical inputs directly, bypassing OpenTX model settings. It does not configure a receiver, operate a drone, charge cells or initialize the RF transmitter. Back up your radio settings through the usual vendor tools before experimenting. Only use source you trust.

## First use

On **macOS** with Homebrew, install the build tools once.

```sh
brew install python@3.13 llvm lld libusb
git clone https://github.com/rameerez/taranis-usb.git
cd taranis-usb
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python build.py --private-test
```

On **Ubuntu 24.04**, start with `sudo apt install git python3-venv clang llvm lld libusb-1.0-0`, then use the same commands from `git clone` onward with `python3` for venv creation. The desktop user needs permission for the specific bootloader USB device and the joystick HID interface. Avoid running the loader as root. Linux hardware and Windows USB drivers still need independent testing. The joystick requires a game that accepts generic USB HID input.

Connect the rear Mini-USB port with a **data cable**. Keep the power switch off throughout. Disconnect any other STM32 bootloader devices. If you have confirmed the model, run these commands in order.

```sh
python taranis.py probe
python taranis.py pair --model x9d-plus
python taranis.py start
python taranis.py calibrate
```

1. **Probe** checks for the expected bootloader and model markers. Stop if the model is uncertain.
2. **Pair** approves this radio and this build locally. Repeat after changing the build. Pairing itself sends no joystick image.
3. **Start** loads and verifies the RAM program, waits for the joystick to appear, then applies your saved profile.
4. **Calibrate** opens a private browser tab. Leave the game disarmed. Select **Calibrate**, lower the throttle, release the spring sticks and capture their resting positions. Sweep both sticks to every corner, rotate S1 and S2 fully and sweep both side sliders. Pause at each stop. Preview and save when all eight axes reach both ends.

For a typical Mode 2 setup, the left stick at the bottom should show **0% / −100%**, and the right should show **0% / 0%** at rest. In a game, the bottom of the throttle axis should command **0% power**. Start with **SF** for maintained arm/disarm and **SH** for reset while disarmed. See the [pilot guide](docs/pilot-guide.md) for the other controls.

Keep the calibration tab focused while measuring. Switch back to your game to pause calibration reads. An interrupted center capture needs to be repeated. Close the calibration tab before a long flight.

## Automatic reconnect

After pairing and **saving calibration**, try the watcher once. From the project directory, keep this terminal open while you play.

```sh
.venv/bin/python autoconnect.py run
```

With the simulator disarmed, unplug USB and reconnect the powered-off radio. Allow several seconds for verification, then focus the game and move a stick. Check the game sees eight axes and 28 buttons. The watcher runs locally, detects the paired bootloader and reuses the checked RAM loader. It never builds, pairs, flashes or changes a running joystick. Each new USB attachment gets one attempt. On failure check the cable, build and profile before trying again.

For hands-off startup on **macOS** or a **Linux desktop with systemd**, stop the foreground watcher with Ctrl+C, then opt in once.

```sh
.venv/bin/python autoconnect.py install
```

This starts a per-user background process and launches it at login. It checks the USB bus about once a second, even with no browser open. Keep the checkout and virtual environment at their current paths. Only install from a trusted local directory. Do not run a second watcher or a manual loader at the same time.

Before using firmware tools or moving the checkout, unplug the radio and **remove the login item** from the same directory. This leaves pairing and calibration in place.

```sh
.venv/bin/python autoconnect.py remove
```

Linux hardware remains unverified. Windows has no supported background installer here. For another transmitter, try its built-in USB Joystick mode with RF off. A generic STM32 bootloader does not establish compatibility.

### Using a coding agent

Copy this request to an agent running on the computer with the USB cable. Pairing, a physical calibration sweep and confirming the hardware need the pilot.

> Help me connect a FrSky Taranis to a simulator. Check for a working joystick first. Review https://github.com/rameerez/taranis-usb and use a local virtual environment. For private simulator use only, verify the pre-2019 X9D Plus model and supported OpenTX probe result. Ask me to confirm before pairing or loading RAM. Never flash, change USB drivers, bypass a check, upload identifiers or run the loader as root. Keep the radio off and aircraft disconnected. Help me save calibration, test reconnect and optionally enable login startup with my permission. Leave the game disarmed.

## Next session

With auto-connect on, plug in the powered-off radio and wait for the joystick. For manual startup with the watcher off, run this command from the repository directory.

```sh
.venv/bin/python taranis.py start
```

Open your game, select **Taranis USB X9D Plus** and move a control with the game in focus. Unplug USB to end the temporary session. If the watcher is off, run `start` again after reconnecting. To check inputs later, run `.venv/bin/python taranis.py calibrate` and press **Listen**. The panel identifies a control without editing any game's bindings.

### Moving to another computer

Build and pair on that computer. In **Calibration ranges & response**, use **Export** on the first machine, then **Import**, preview and **Save profile** on the second. Use this only for the same physical radio. Pairing and settings live in `~/.taranis-usb/`. The exported profile contains calibration numbers only. Keep the `paired` file private. The panel uses a temporary loopback URL and a session token. Close it with Ctrl+C, or close the tab and let the server time out after ten idle minutes.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| The screen stays dark | Expected. Check `probe` or the joystick name on the computer. |
| My Mac sees STM32 BOOTLOADER instead of a joystick | This is the initial DFU device. Follow [First use](#first-use) to confirm the model, pair and start. After unplugging, repeat [Next session](#next-session). |
| No bootloader | Try a direct USB data cable, unplug other bootloaders, leave the switch off and reconnect. If the joystick is already running, use `start` to reapply settings. |
| Unsupported label or different radio | Stop and verify the revision, installed firmware and pairing. Do not remove the identity checks or flash a different firmware just to pass them. |
| Profile cannot be applied | Close other calibration panels, check HID permissions and retry `start`. A second computer needs its own pairing. |
| Stick rests off-center or throttle never reaches idle | Capture centers hands-off, sweep to the physical stops and verify that **Spring** is off for the free throttle. Remove stale game calibration. |
| Small twitches | Start with the default 2% spring deadband, 1.6% margin at each end and 6 raw counts of noise rejection. Check the raw values before increasing filtering. |
| Wrong direction | Change **Reverse** for that axis or invert it in the game. Use one layer only. |
| A three-way switch seems to have no middle button | Middle releases both contacts. Move to an end while listening. |
| Game ignores the controller | Focus the tab and press a key on the radio. Check that the game supports generic HID, since Xbox-only games may require a separate mapper. |
| A game sees six axes instead of eight | On the tested Mac, Firefox exposed the four stick axes, S1, S2 and all 28 buttons. Chrome also exposed LS and RS. Games can support both counts for the named Taranis USB X9D Plus. Never identify the model from the shared USB ID alone. |
| Sticks freeze together | Close calibration and diagnostic tools that request HID feature reports. Test with the game alone. For timing checks, read the regular joystick stream passively. |

## How it works

The host follows the STM32 ROM protocol documented in [ST AN3156](https://www.st.com/resource/en/application_note/an3156-usb-dfu-protocol-used-in-the-stm32-bootloader-stmicroelectronics.pdf). It checks the USB descriptors, reads the installed image in memory to identify a supported OpenTX build, and checks the paired device and local image digests. Program data goes only to a fixed 16 KiB SRAM window at `0x20008000`. The loader compares the bytes read back and rechecks the installed image before jumping into RAM. It has no flash erase command or user-supplied target address. These checks reduce mistakes and cannot establish the safety of arbitrary code.

[Board mapping](firmware/mapping.h) follows the [OpenTX Taranis hardware definitions](https://github.com/opentx/opentx/blob/2.3/radio/src/targets/taranis/hal.h) and [key handling](https://github.com/opentx/opentx/blob/2.3/radio/src/targets/taranis/keys_driver.cpp). The joystick exposes a 20-byte input report with eight little-endian 16-bit axes (0 to 4094, exactly 2047 at center), 28 button bits and four padding bits. A 60-byte HID feature report carries calibration and live measurements. The optional S3 modification, power switch, trainer port and output devices are outside this map.

### Verification

On the tested radio, physical sweeps reached both endpoints on all eight axes. Every one of the 28 digital contacts changed state. A stationary sample of 2,996 consecutive calibrated input reports had no output variation. Other units will need their own calibration.

The [test workflow](.github/workflows/test.yml) builds from source, exercises a simulated bootloader, runs C mapping and response tests, and tests the dashboard in Chromium using synthetic readings. To run locally after building, use the commands below.

```sh
python -m unittest discover -s tests -v
for test in mapping response; do
  cc -std=c11 -Wall -Wextra -Werror -Ifirmware tests/$test.c -o build/$test
  build/$test
done
python -m pip install playwright
python -m playwright install chromium
python tests/panel_browser.py
```

## License

Taranis USB is licensed under [GPL-3.0-or-later](LICENSE). The builder fetches a pinned, checksum-verified revision of [libopencm3](https://github.com/libopencm3/libopencm3) under its upstream LGPL terms. This independent project is unaffiliated with FrSky, OpenTX or Betaflight.
