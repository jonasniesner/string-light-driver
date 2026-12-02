---
title: Supported fairy lights
description: 2-wire one-way, 2-wire anti-parallel and 3-wire strings, 2xAA vs 3xAA, and how to tell which you have.
---

The board drives ordinary low-voltage LED strings that normally run from a 2xAA or 3xAA battery box: two 2-wire
strings (one on **A1/A2**, one on **B1/B2**) or one 3-wire string. Mains-powered strings and addressable (WS2812-type)
strings are not supported.

## 2-wire, one-way (`single`)
The most common kind: every LED faces the same way. Current one way lights the string; reversed, it stays dark.
The firmware drives one side of the H-bridge with PWM and holds the other low, so you get a plain dimmable light with
the effects. If it stays dark, swap the two wires.

## 2-wire, anti-parallel (`dual`)
Two groups of LEDs wired back to back on the same two wires: current one way lights group **A**, reversed lights
group **B** (often two colours, or alternate bulbs for "chasing" modes). The H-bridge flips polarity: to light both
at once it alternates every few milliseconds, so each group gets half the time. In Home Assistant the string shows as
one light whose colour-temperature slider balances A against B (ESPHome firmware; the Zigbee firmware supports `single`
only for now).

## 3-wire (two groups + common)
Wire **COM = A1, G1 = B1, G2 = B2** (printed on both sides of the board).
- **Common-anode** (common is +): hold A high, and bridge B lights G1, G2, both or neither, each independently PWM'd.
- **Common-cathode** (common is −): hold A low; G1 and G2 alone work directly, both at once needs alternation (each
  ≤ 50 %). For full independence wire **COM = A2, G1 = A1, G2 = B1** instead.

3-wire support is in the hardware; the firmware for it is still to be written.

## 2xAA vs 3xAA strings
The board always drives the strings from **4.71 V** (the boost, what a fresh 3xAA pack gives under load) and sets
brightness with PWM. Each output has a 294 mA hardware current limit as a safety net.
- **3xAA (4.5 V) strings** are the design target: the "3xAA" profile runs them at **100 %** for the same brightness as
  fresh batteries (simulated 106 mA against 116 mA on a brand-new pack), and it doesn't fade as the cell drains.
- **5 V (USB) strings:** 100 %.
- **2xAA (3 V) strings** often have no series resistor and rely on the cells' internal resistance. The current limit
  stops them drawing over 1 A, but chops them hard, so the "2xAA" profile caps the duty instead (start around 0.5),
  or add a small series resistor (10-22 Ω) in the string's lead. Untested on this board: report your results.

## How to tell which you have
1. **One-way or anti-parallel:** run the string from its battery box, then reverse the two wires (or the cells).
   Dark when reversed = **one-way**. Lights both ways (the same LEDs or different ones) = **anti-parallel**.
2. **3-wire, anode or cathode:** put a 3 V coin cell (or 2xAA) between the common wire and one group wire. If it
   lights with **+ on the common**, it is common-anode.
3. **2xAA or 3xAA:** count the cells in the box (2 = 3 V, 3 = 4.5 V). Also measure the current at full brightness
   with a meter in series: it tells you the string's draw (often around 100 mA) and whether two strings fit in the
   USB budget.
