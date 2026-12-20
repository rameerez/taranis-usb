# FrSky Taranis X9D Plus · FPV simulator controls and button map

This guide maps all 8 axes and 28 buttons on the original **Taranis X9D+** using Taranis USB. If your rear label reads **X9D**, check the [model markings and OpenTX version](https://github.com/rameerez/taranis-usb#is-my-taranis-x9d-compatible) before setup.

## Which switch do I flip to arm an FPV drone in a simulator?

**Start with SF.** It is the long two-position switch on the top left. It stays where you put it, so you can feel whether your simulated quad is armed. The matching long switch on the top right, **SH**, springs back when released. That makes it useful for a one-shot action like resetting a simulator.

The labels on the case tell you *which control* you touched. The model, receiver channels and flight controller decide *what it does*. A second pilot's SF might do something completely different. See the [original FrSky X9D Plus manual, page 1](https://horejsi.cz/DataFilesEN/hyperion/FRS-X9DPLUS-MAN.pdf) for the front view, lever lengths and factory switch types.

## A sensible first flight

Choose **Mode 2** and **direct throttle**. These are recommended simulator bindings. The USB driver reports controls and leaves action assignments to the game.

| Game action | Physical control | Zero-based | If numbering starts at 1 |
| --- | --- | --- | --- |
| Arm / disarm | **SF** · maintained switch | B1 | Button 2 |
| Restart while disarmed | **SH** · spring switch | B0 | Button 1 |
| Pause | **PAGE** | B23 | Button 24 |
| Fullscreen | **MENU** | B22 | Button 23 |

1. Keep the radio's **power switch off**. Start the USB joystick and focus the game. If necessary tap a trim to wake gamepad detection. Check the game shows the right device.
2. With the game disarmed, put SF in the position where **B1 is released**. Move the left stick fully down. Let the other three axes spring to center.
3. Close setup. Flip SF once to its active position. Check the game shows armed. Ease up on the left stick for liftoff. Hover varies with the model, battery and attitude. Half stick can be a lot of thrust.
4. Land, return SF to its inactive position, confirm disarmed, then pull SH to reset. If you enter setup, change profiles or regain focus with SF active, return it to off before trying again.

**Prefer another switch?** In a game with **Listen** beside an action, click it while disarmed and move one control. Start a three-position lever in the middle and move it toward the desired end. For a held switch, release and engage it again. For a knob or slider, move from near the middle toward one end. Choose a latching action for a switch that stays put. If the game offers toggle-on-press only, a momentary button is easier to reason about. Keep reset separate from arm.

**Game only shows numbers?** Run `python taranis.py calibrate` and press **Listen**. It will tell you the exact name and both number conventions. Return to the game to assign it. The panel cannot edit other games' settings. Some operating systems and game engines reorder the axes, so verify each indicator.

## The two sticks

| Move this | Axis | Mode 2 function | What it should do |
| --- | --- | --- | --- |
| Right stick right | A0 | Roll | Bank right |
| Right stick forward, away from you | A1 | Pitch | Tip the nose down |
| Left stick up | A2 | Throttle | Increase motor command |
| Left stick right | A3 | Yaw | Turn the nose right |

All four movements above increase the USB value. In a game that expects positive Y down, reverse pitch once. For games that ask for a channel sequence, bind by function. The report order here is roll, pitch, throttle, yaw. A game asking for roll, pitch, **yaw**, **throttle** gets **A0, A1, A3, A2**. The bottom of A2 is −1 at the joystick and 0% in the game. Disable spring centering for that axis on a typical free-moving Mode 2 throttle.

If your throttle is physically on the right, match the **Spring** toggles to your actual gimbals in calibration and change the stick assignments in a game that supports other modes.

## Every auxiliary control

The table suggests one possible set of functions. Start with the four defaults above and leave the rest unassigned until you need them. In normal radio operation a pilot can send switches as AUX channels or keep them local to the transmitter. USB button numbers have no fixed relationship to a receiver's AUX channels. See Betaflight's [Receiver tab](https://betaflight.com/docs/wiki/app/receiver-tab) and [Modes tab](https://betaflight.com/docs/wiki/app/auxiliary-tab).

| Label | Hardware | USB control | An example outside the simulator |
| --- | --- | --- | --- |
| SA | Short, three positions | B2 down, B3 up | Flight mode selection, such as Angle / Horizon / Acro |
| SB | Long, three positions | B4 down, B5 up | Lost-model beeper on one end |
| SC | Long, three positions | B6 down, B7 up | Select rates if the aircraft is configured for it |
| SD | Short, three positions | B8 down, B9 up | A deliberately separate recovery mode, or leave unused |
| SE | Short, three positions | B10 down, B11 up | Camera selection on a multi-camera aircraft |
| SF | Long, two positions | B1 active | Maintained ARM switch |
| SG | Short, three positions | B12 down, B13 up | Telemetry announcements or an unused spare |
| SH | Long, spring return | B0 pulled | Momentary prearm, trainer input or a spoken status check |
| S1 | Rotary knob | A4 | Radio volume |
| S2 | Rotary knob | A5 | Camera control on a compatible rig |
| LS | Left side slider | A6 | Gimbal pan or fixed-wing flaps |
| RS | Right side slider | A7 | Gimbal tilt |
| Left horizontal trim | Left / right | B14 / B15 | Yaw trim on a conventional Mode 2 model |
| Left vertical trim | Down / up | B16 / B17 | Throttle trim on a conventional Mode 2 model |
| Right horizontal trim | Left / right | B18 / B19 | Roll trim |
| Right vertical trim | Down / up | B20 / B21 | Pitch trim |
| MENU / PAGE / EXIT | Front keys | B22 / B23 / B24 | Open, navigate or leave radio screens |
| + / − / ENT | Front keys | B25 / B26 / B27 | Change a value or confirm a choice |

**Three positions, two contacts.** At center both contacts are released. For SA, down holds B2 and up holds B3. If you bind one end as an action, moving back to center releases it. There is no third button to hunt for. The USB program reports the trim keys as buttons and never alters the stick centers when you tap them. Leave trims neutral on a quad and solve drift in calibration.

## Choose a layout for the kind of flying you want

- **FPV racing and freestyle** · Use Acro with a fixed camera, a familiar arm switch and one rate profile. The sticks command rotation speed. Centering the right stick stops the commanded rotation and leaves you banked. To level, command opposite roll or pitch, then center. Leave camera and sensitivity knobs unbound so you can reproduce a lap.
- **Learning orientation** · In a simulator offering Angle, releasing roll and pitch commands level flight. Horizon blends leveling near center with rate-like behavior at larger inputs. Neither choice guarantees altitude hold. For Acro practice, start slowly and stay in Acro so the recovery motion becomes familiar.
- **Filming** · Choose softer rates if that matches your real camera rig. Use a slider to tilt a movable camera only when the model actually has one. On a fixed-camera quad, set the angle before the flight. A steeper camera tilt generally calls for a more nose-down attitude to keep the horizon in view.

Betaflight's [flight modes guide](https://betaflight.com/docs/wiki/guides/current/Modes) explains why Acro is active when self-level modes are off. Airmode concerns control authority at low throttle. It is separate from auto-leveling.

## Match a real quad in the simulator

1. **Check the input display first.** Hold each physical stop. Check ±100% at both ends, 0% on the three released spring axes and 0% commanded throttle at the low stop. Check diagonal corners too. Use native stick travel if the real gimbals allow full corners.
2. **Apply shaping once.** Start with zero extra game deadband and expo on an already calibrated USB profile. Then match your real rate model, center sensitivity, full-stick degrees per second, expo and throttle curve. Matching the same numeric slider in different rate models can give different motion.
3. **Match what you see.** Copy camera tilt, aspect ratio and field of view, checking whether the game measures horizontal or vertical FOV. Use a consistent frame rate and display. Keep the game local to the controller when possible.
4. **Compare one maneuver at a time.** Try a hover, a slow bank and recovery, a full yaw turn and a throttle cut. Compare time to rotate, altitude loss and recovery. Tweak one variable, then repeat. A center error calls for calibration. A correct center with an overly fast roll calls for a rates adjustment.
5. **Know the limits.** USB removes the radio link from this test. Motors, battery sag, wind, camera latency, prop wash and radio failsafe behavior depend on the aircraft and simulator. A matching stick display verifies inputs only.

## Before touching a real aircraft

**Remove propellers for bench checks.** A real aircraft has no simulator reset. Verify channel directions, switch positions, arming conditions and link-loss behavior independently with the aircraft's own tools. A beeper helps locate a downed model. Prearm adds a separate arming step. Flip-over recovery can drive motors and deserves a deliberate, isolated control. Never infer any of those assignments from these USB bindings.

Consult the flight controller's [safety guide](https://betaflight.com/docs/wiki/guides/current/Safety), [arming checks](https://betaflight.com/docs/wiki/guides/current/Arming-Sequence-And-Safety) and [failsafe procedure](https://betaflight.com/docs/wiki/guides/current/Failsafe) for the installed version.

[Back to USB joystick setup and calibration](https://github.com/rameerez/taranis-usb#first-use)
