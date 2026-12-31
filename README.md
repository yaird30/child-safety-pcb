# Child-Left-in-Car Safety System: custom PCB

A hardware-only warning system (no microcontroller) that detects a child left in a parked car. It was the final project of an Electrical Engineering lab course at Braude College, built with my lab partner Ido. The course version was wire-wrapped; I turned it into a real two-layer PCB.

![The assembled board](images/board_assembled.jpg)

## Demo
![Demo: door event, warning, then alarm](images/demo.gif)

Full video, 42 s, with sound:

https://github.com/user-attachments/assets/cec8000b-a814-4f8c-afee-43efe7ac2a5e

What happens:

| Time | Event |
|---|---|
| 0:07 | Weight is turned up: CHILD lights |
| 0:09 | Temperature is turned up: HOT lights |
| 0:11 | First DOOR press (driver gets in). DOOR stays lit for about 11 s, the long timer described [below](#verification-and-what-it-missed) |
| 0:26 | Second DOOR press (driver gets out): WARN 1 lights |
| 0:38 | ALARM blinks and the buzzer sounds |
| 0:40 | RESET stops the alarm |

| Enclosure | Bare board, front | Bare board, back |
|---|---|---|
| ![Printed enclosure](images/case_closed.jpg) | ![Bare board front](images/board_bare_front.jpg) | ![Bare board back](images/board_bare_back.jpg) |

## What it does
The board combines three inputs: weight on the child seat, driver door events and cabin temperature. Depending on the scenario it lights a warning, starts a blinking alarm, or sounds the buzzer when the cabin is hot. Potentiometers stand in for the weight and temperature sensors.

| | |
|---|---|
| Board | 140 x 105 mm, 2 layers, 67 components, 11 ICs, all through-hole |
| Main parts | LM339 comparator, 3x NE555, 74HCT logic, ADC0804, 2x 74HC85 |
| Power | USB-C (5 V) or bench supply |
| Tools | KiCad 10, Python, Freerouting, ngspice, Multisim |
| Checks | ERC: 0 errors, DRC: 0 violations |

## Design decisions
- **74HCT instead of 74HC after the 555 timers.** A 555 running at 5 V outputs about 3.3 V when high. That is below the 74HC threshold (about 3.5 V) but safely above the 2 V threshold of 74HCT.
- **Circuit as code.** `hardware/scripts/design.py` describes the circuit once, and scripts generate the schematic and the board from it.
- **Test points** for the ADC clock and the timing signals, so the board can be debugged with a scope.

## Verification, and what it missed
The netlist was simulated in ngspice across scenarios that include capacitor tolerance and a worst-case 555 output level. **224 of 229 checks pass** ([log](simulation/check_out.txt)). The five failures are real weaknesses of this revision:

| Failing scenario | Checks |
|---|---|
| Driver enters and leaves within 5 s: warning and alarm never start | 2 |
| Child removed during the warning: alarm still starts | 1 |
| Unlucky 555 state at power-up: false alarm | 1 |
| ADC never started, outputs stuck high: false "hot" signal | 1 |

The scenarios marked `FIX` in the log simulate a corrected circuit and pass. The fix has not been built.

Bugs found on the bench:

| Symptom | Cause | Fix |
|---|---|---|
| Buzzer on immediately at power-up | Transistor soldered backwards; found by measuring the output stage | Resoldered |
| Power switch did not switch off | 5 V was routed to both ends of the switch, so the schematic itself was wrong | Clip one switch leg |
| Door events ignored for 11 s | 1 Mohm x 10 uF on a 555 gives an 11 s pulse | Next revision: 100 kohm (1.1 s in simulation) |

**Lesson:** clean ERC and DRC reports mean the board matches the schematic. They do not mean the circuit is right.

## Enclosure
![Exploded 3D render of the enclosure](images/case_exploded_render.jpg)

3D-printed in PLA. An opening on the side leaves the test points reachable with a scope probe.

## Repository
- `hardware/`: KiCad project, schematic PDF, BOM, Gerbers, generator scripts
- `simulation/`: ngspice scenarios and results
- `media/`: demo video
- `case/`: 3D-printed PLA enclosure (STL and 3MF)

**If you build this revision,** apply the switch fix above first. Never connect USB and the bench supply together.

`hardware/scripts/build.sh` runs on Windows with Git Bash and KiCad 10. Set `FREEROUTING_CLI` to your Freerouting CLI. It overwrites the schematic and the board.

*I used Claude (AI) as an assistant for the scripts, simulations, debugging and enclosure.*
