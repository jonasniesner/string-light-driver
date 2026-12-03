# String Light Driver v0.4: ngspice simulations

Run `python3 run_sims.py`, then `python3 check_sims.py` (the CI regression checks). It needs ngspice and matplotlib.
Netlists, data and `results.json` go to `out/` (git-ignored); the plots are copied to `plots/` and, by `../export.sh`,
to `../renders/sim-*.png`. Models: `models.lib` (fitted to datasheet points, no vendor models; the v0.3 notes on the
P-FET, TPS61023 and DRV8833 models in [`../v0.3/sim/SIM.md`](../v0.3/sim/SIM.md) still apply). New in v0.4: a
behavioural **XC61CC4502** (4.5 V detect, 4.725 V release, 30 µs response, 0.7 µA).

## 1. Battery input: reverse polarity + 2S cut-off (`ovp.cir.in`)
Cell hot-plugged at 1 ms (1 µs edge, 0.1 Ω cell), 32 µF on BAT_P (C9 + the XIAO + boost input), 1 mA load.

| Cell | BAT_P max | BAT_P @ 300 ms | Cell current @ 300 ms | Inrush peak |
|---|---|---|---|---|
| 1S 3.0 V | 3.000 V | 3.000 V | 0.81 mA (load) | 41 mA |
| 1S 3.7 V | 3.700 V | 3.700 V | 1.00 mA (load) | 57 mA |
| 1S 4.2 V (full) | 4.200 V | 4.200 V | 1.14 mA (load) | 69 mA |
| 1S HV 4.35 V | 4.350 V | 4.350 V | 1.18 mA (load) | 73 mA |
| 2S 6.0 V (flat) | **0.000 V** | 0.000 V | 0.57 µA (U6) | 7 mA (C6 charge) |
| 2S 7.4 V | **0.000 V** | 0.000 V | 0.69 µA | 10 mA |
| 2S 8.4 V (full) | **0.000 V** | 0.000 V | 0.78 µA | 14 mA |
| 1S reversed | 0.000 V | 0.000 V | 0 µA | 0 |
| 2S reversed | 0.000 V | 0.000 V | 0 µA | 0 |

C6 holds Q2's gate at its source during the plug-in edge, so a 2S pack never conducts during the detector's 30 µs
response; R1·C6 (100 ms) gives every 1S cell a soft start (inrush < 75 mA into 32 µF).

![OVP](plots/ovp.png)

## 2. Boost (TPS61023, 4.71 V) and strings
Unchanged from v0.3 (same parts, same values): VOUT 4.685-4.710 V from 3.0-4.2 V and 10-500 mA; efficiency 93-96 %.
A typical 3xAA string at VM 4.71 V draws 106 mA (stock 3xAA box: 99-116 mA). With the 0R68 sense resistors the DRV8833
chops at 200 mV / 0.68 Ω = 294 mA per bridge: a resistorless string is held to 143 mA average (1087 mA without),
a normal 3xAA string is untouched (106 mA).

![Current limit](plots/hbridge_ilimit.png)
![Stock vs board](plots/stock_vs_board.png)
![Boost](plots/boost.png)

## CI assertions (`check_sims.py`)
Every 1S cell (3.0-4.35 V) reaches BAT_P within 50 mV with < 500 mA inrush; every 2S pack keeps BAT_P < 0.5 V and draws
< 2 µA; reversed cells give |BAT_P| < 0.1 V and < 1 µA; boost VOUT 4.6-4.8 V at every point; ISEN trip 294 mA; the
resistorless string stays below the trip average; the 3xAA string stays > 100 mA.
