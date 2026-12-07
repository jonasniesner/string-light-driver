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
| 2S 6.0 V (flat) | **0.000 V** | 0.000 V | 1.84 µA (U6 + Q1 gate bias) | 10 mA (C6 charge) |
| 2S 7.4 V | **0.000 V** | 0.000 V | 2.11 µA | 13 mA |
| 2S 8.4 V (full) | **0.000 V** | 0.000 V | 2.30 µA | 15 mA |
| 1S reversed | 0.000 V | 0.000 V | 0.41 µA (bias resistors) | 0 |
| 2S reversed | 0.000 V | 0.000 V | 0.78 µA | 0 |
| 1S reversed + USB (BAT_P held at 4.2 V) | 4.198 V | 4.198 V | 0.37 µA (into the cell: leakage only) | 0 |

C6 holds Q2's gate at its source during the plug-in edge, so a 2S pack never conducts during the detector's 30 µs
response; R1·C6 (100 ms) gives every 1S cell a soft start (inrush < 75 mA into 32 µF).

![OVP](plots/ovp.png)

## 2. Boost (TPS61089, `boost89.cir.in`) and strings
Behavioural TPS61089 at both LIGHT VOLTAGE settings, 3.0-4.2 V cell, 50-600 mA out: **OFF (3xAA) 4.66-4.68 V,
ON (4xAA) 6.24-6.26 V**, efficiency 88-95 %. The "1S reversed + USB" row of the OVP table covers AI review P1 (Q1's gate follows
the cell, so USB on BAT_P does not reverse-charge it).

Current limit: AISEN and BISEN share one sense node, R17 ∥ R18 = 0.34 Ω, so the DRV8833 chops at 200 mV / 0.34 Ω =
**588 mA for both outputs together**. A resistorless string is held to 168 mA average at VM 4.7 V (1087 mA with no
limit) and 320 mA at VM 6.27 V (2085 mA with no limit); a typical 3xAA string is untouched (110 mA at 4.71 V, a fresh
3xAA box gives 116 mA).

The older TPS61023 run (`boost.cir.in`, `plots/boost.png`) is kept for comparison with v0.3; v0.4 uses `boost89`.

![Boost TPS61089](plots/boost89.png)
![Current limit](plots/hbridge_ilimit.png)
![Stock vs board](plots/stock_vs_board.png)

## CI assertions (`check_sims.py`)
Every 1S cell (3.0-4.35 V) reaches BAT_P within 50 mV with < 500 mA inrush; every 2S pack keeps BAT_P < 0.5 V and draws
< 3 µA; reversed cells give |BAT_P| < 0.1 V and < 1 µA; boost VOUT 4.6-4.8 V (OFF) and 6.1-6.5 V (ON) at every point, efficiency > 85 %; shared ISEN trip 588 mA; the
resistorless string stays below the trip average; the 3xAA string stays > 100 mA.
