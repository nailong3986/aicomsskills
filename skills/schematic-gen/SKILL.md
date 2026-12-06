---
name: schematic-gen
description: Generate Cadence Virtuoso schematics (opamps, differential pairs, bias) via vcli — compact layout, real wires, hierarchical testbench (DUT + symbol + TB) as the REQUIRED final form, and a MANDATORY sim→edit-schematic→sim loop that must pass DC/AC/tran and 7 PVT corners before delivery.
---

# Schematic Generation (vcli)

Rules learned from real builds (opamp2_miller, opamp3_diodeload, opamp3_tb). Follow them exactly; every rule here was paid for with a debugging session.

## 0. REQUIRED final form: hierarchical design (DUT + symbol + TB)

Always deliver THREE cellviews for any amplifier/block — never a flat TB with MOS copies:

1. **DUT schematic** `<cell>` — the circuit itself (MOS, bias, NO load cap, NO stimulus sources). Pins: inputs/outputs only.
2. **Symbol view** `<cell>/symbol` — triangle/block symbol with pins matching the DUT terminals.
3. **Testbench `<cell>_tb`** — contains ONLY: `I0` (DUT symbol instance), vdc/idc stimulus sources, analogLib `vdd`/`gnd` symbols, and load caps `CL` at output nets.

- Load caps live in the **TB**, never inside the DUT.
- Globals: DUT uses `vdd!`/`gnd!` labels; TB drives them with a `vdc` whose PLUS wire is labeled `vdd!` and analogLib `gnd` symbols (their pins ARE the globals).
- AC stimulus: the input `vdc` for the AC-driven pin gets `acm=1` (AC magnitude). `dcv`/`acmag`/`dc` do NOT exist on vdc — correct CDF names are **`vdc`** (DC voltage), **`acm`** (AC mag), **`acp`** (AC phase).
- Polarity check after every AC run: `value(phase(VF("/vout")) 1)` must read ≈ 0° (non-inverting pin driven). 180° means vip/vin are swapped — fix wiring, not the sign in the report.


## How to use this skill

This file is the **entry point**. It holds the three rules that are never optional and a table that maps
the task at hand to the one reference that has the details. Load a reference only when the task needs it —
do not read the whole catalog.

**R1 — Hierarchical form is mandatory.** DUT schematic + its `symbol` view + a separate `<cell>_tb`
testbench. CL lives in the TB, compensation (Cc) lives in the DUT.

**R2 — Design is finished only when simulation says so, and every fix lands in the schematic.**
simulate → edit the cellview (`set-param` / `place` / `wire`) → `check` → `save` → `netlist --recreate` →
simulate again, until DC/AC/tran and all 7 PVT corners pass. A hand-patched netlist is exploration, never
a deliverable. Full loop: [workflow.md](references/workflow.md).

**R3 — Order of operations after any edit:** `schematic check` → `(0 0)` → `save` → `netlist --recreate`.
Saving before a clean check just persists the short. Then `grep` the regenerated netlist to confirm the
device you added is really there.

## Task → reference

| You are about to… | Read |
| --- | --- |
| start from a cold VM, fix license/display/bridge | [environment.md](references/environment.md) |
| create a symbol, place parts, wire, set W/L, delete a cell | [geometry.md](references/geometry.md) |
| run DC/AC/tran, apply the gates, search sizes with Spectre in the loop | [simulate.md](references/simulate.md) |
| run the mandatory loop, record a design case, maintain the error catalog | [workflow.md](references/workflow.md) |
| hit a check error, a shorted net, a collapsed bias, or a gain ceiling | [gotchas.md](references/gotchas.md) |
| pull topology skeletons / initial sizes from GitHub | [sources.md](references/sources.md) |
