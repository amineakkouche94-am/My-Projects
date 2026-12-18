# My Projects

**Mohamed Amine Akkouche**, M1 Electronics, Electrical Energy and Automation (E3A), Université Paris-Saclay.
Looking for an engineering apprenticeship (alternance) from September 2027 in embedded systems, electronics,
industrial automation, robotics or verification and validation.

**Website: [amineakkouche94-am.github.io/My-Projects](https://amineakkouche94-am.github.io/My-Projects/)**

[![1](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/01-fpga-fir-uart.yml/badge.svg)](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/01-fpga-fir-uart.yml) [![2](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/02-virtual-stm32-control-unit.yml/badge.svg)](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/02-virtual-stm32-control-unit.yml) [![3](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/03-embedded-sil-validation.yml/badge.svg)](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/03-embedded-sil-validation.yml) [![4](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/04-industrial-plc-automation.yml/badge.svg)](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/04-industrial-plc-automation.yml) [![5](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/05-ros2-autonomous-inspection-robot.yml/badge.svg)](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/05-ros2-autonomous-inspection-robot.yml) [![6](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/06-arm-cortex-m4-stm32f407.yml/badge.svg)](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/06-arm-cortex-m4-stm32f407.yml) [![7](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/07-mininumpy-pure-python.yml/badge.svg)](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/07-mininumpy-pure-python.yml)

Seven engineering projects, from a multiplier-free FIR filter on an FPGA to a ROS 2 inspection robot. Each folder is
self-contained: source code, automated tests, recorded results, documentation and an engineering report (PDF).

| # | Project | Domain | Key result | Report |
|---|---|---|---|---|
| 1 | [Distributed-arithmetic FIR filter with UART streaming](01-fpga-fir-uart/) | FPGA / digital design | All 16,777,216 tap combinations bit-exact against the golden model, 0 mismatches | [PDF](01-fpga-fir-uart/report/main.pdf) |
| 2 | [Thermal control unit firmware for STM32 (Cortex-M4F)](02-virtual-stm32-control-unit/) | Embedded firmware | Host and target-model UART streams byte-identical in all 10 scenarios; 58 C unit tests, 99.3 % line coverage | [PDF](02-virtual-stm32-control-unit/report/main.pdf) |
| 3 | [Software-in-the-loop validation of the controller](03-embedded-sil-validation/) | Verification and validation | 18 scenarios, 55 checks: 48 of 52 requirement checks pass; 4 deviations traced to two design weaknesses | [PDF](03-embedded-sil-validation/report/main.pdf) |
| 4 | [Virtual commissioning of a PLC-controlled transfer unit](04-industrial-plc-automation/) | Industrial automation | 18/18 scenarios and 136/136 checks pass in three complete runs; E-stop to outputs-off 101.9 ms on the wire | [PDF](04-industrial-plc-automation/report/main.pdf) |
| 5 | [Autonomous inspection robot in ROS 2 and Gazebo](05-ros2-autonomous-inspection-robot/) | Robotics | 63/63 acceptance checks and 0 contacts in 18 Gazebo runs (6 scenarios × 3 seeds), judged against ground truth | [PDF](05-ros2-autonomous-inspection-robot/report/main.pdf) |
| 6 | [Cortex-M4 embedded systems on the STM32F407](06-arm-cortex-m4-stm32f407/) | Embedded systems | 69 tests pass: 42/42 on-target checks and 51/51 instruction-level tests | [PDF](06-arm-cortex-m4-stm32f407/report/main.pdf) |
| 7 | [Mini NumPy, an array library written in pure Python](07-mininumpy-pure-python/) | Software / numerical computing | 73 tests pass on Python 3.10–3.13; 10/10 injected faults detected; up to 243× speed-up over the naive twin | [PDF](07-mininumpy-pure-python/report/main.pdf) |

## Layout

```
My-Projects/
├── 01-fpga-fir-uart/                       FPGA / digital design
├── 02-virtual-stm32-control-unit/          Embedded firmware
├── 03-embedded-sil-validation/             Verification and validation
├── 04-industrial-plc-automation/           Industrial automation
├── 05-ros2-autonomous-inspection-robot/    Robotics
├── 06-arm-cortex-m4-stm32f407/             Embedded systems
├── 07-mininumpy-pure-python/               Software / numerical computing
├── website/                                 source of the website (generator, text, tests)
├── docs/                                    the published website (GitHub Pages)
└── .github/workflows/                       one test workflow per project
```

Every project folder follows the same structure: `README.md` (overview, results, how to run), `docs/`
(requirements, architecture, design decisions, verification plan), `tests/`, `results/` and `report/`.

## Running a project

```bash
git clone https://github.com/amineakkouche94-am/My-Projects.git
```

```bash
cd My-Projects/01-fpga-fir-uart
```

Then follow the commands in that folder's README (section "How to run").

## Contact

[amineakkouche94@gmail.com](mailto:amineakkouche94@gmail.com) · [LinkedIn](https://www.linkedin.com/in/akkouche-mohamed-amine-46067b306) · [Website](https://amineakkouche94-am.github.io/My-Projects/) · [GitHub](https://github.com/amineakkouche94-am)

## Licence

MIT (see [LICENSE](LICENSE)). Each project folder has its own `LICENSE`; third-party files keep their own licences.
