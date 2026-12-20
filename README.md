# Taranis USB

Turn an **original FrSky Taranis X9D Plus** into a USB joystick for FPV simulators and games. Leave the power switch **OFF**. The tested radio ran from a USB data cable with a flat battery and a dark screen. The joystick program runs in RAM until you unplug it.

- **8 analog axes** with measured endpoints, independent centers, reversal and noise suppression.
- **28 digital inputs** including both ends of each three-position switch, both trim sets and all six front keys.
- **Listen** to identify any control by moving it. See its radio label, zero-based index and one-based game number.
- **Local calibration** with live preview, restore, export and import. The radio sends calibrated reports directly to the game. You can close the panel.

[Read the FPV pilot guide and complete control map](docs/pilot-guide.md) · [How it works](#how-it-works) · [Troubleshooting](#troubleshooting)

![Taranis USB calibration dashboard with two live sticks, eight axes, a Listen button and 28 contacts. Example readings.](docs/panel.png)

## Before connecting

This is experimental software for **private simulator testing**. Hardware verified on one **pre-2019 X9D Plus running OpenTX**, using macOS and Chrome. Check the actual model and revision. The plain X9D, X9D Plus 2019, other radios, modified boards and other firmware builds are outside the tested target. A matching STM32 USB name alone proves very little. Leave the model checks intact.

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

## Next session

Plug in the powered-off radio. From the repository directory, run just this command.

```sh
.venv/bin/python taranis.py start
```

Open your game, select **Taranis USB X9D Plus** and move a control with the game in focus. Unplug USB to end the temporary session. Run `start` again after reconnecting. To check inputs later, run `.venv/bin/python taranis.py calibrate` and press **Listen**. The panel identifies a control without editing any game's bindings.

### Moving to another computer

Build and pair on that computer. In **Calibration ranges & response**, use **Export** on the first machine, then **Import**, preview and **Save profile** on the second. Use this only for the same physical radio. Pairing and settings live in `~/.taranis-usb/`. The exported profile contains calibration numbers only. Keep the `paired` file private. The panel uses a temporary loopback URL and a session token. Close it with Ctrl+C, or close the tab and let the server time out after ten idle minutes.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| The screen stays dark | Expected. Check `probe` or the joystick name on the computer. |
| No bootloader | Try a direct USB data cable, unplug other bootloaders, leave the switch off and reconnect. If the joystick is already running, use `start` to reapply settings. |
| Unsupported label or different radio | Stop and verify the revision, installed firmware and pairing. Do not remove the identity checks or flash a different firmware just to pass them. |
| Profile cannot be applied | Close other calibration panels, check HID permissions and retry `start`. A second computer needs its own pairing. |
| Stick rests off-center or throttle never reaches idle | Capture centers hands-off, sweep to the physical stops and verify that **Spring** is off for the free throttle. Remove stale game calibration. |
| Small twitches | Start with the default 2% spring deadband, 1.6% margin at each end and 6 raw counts of noise rejection. Check the raw values before increasing filtering. |
| Wrong direction | Change **Reverse** for that axis or invert it in the game. Use one layer only. |
| A three-way switch seems to have no middle button | Middle releases both contacts. Move to an end while listening. |
| Game ignores the controller | Focus the tab and press a key on the radio. Check that the game supports generic HID, since Xbox-only games may require a separate mapper. |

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
