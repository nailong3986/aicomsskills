---
name: spectre
description: Run and read Cadence Spectre simulations — DC, AC, transient, noise, PSS/pnoise — standalone from a netlist or through Maestro/ADE, and turn PSF output into metrics and plots. Use for simulation setup, execution, measurement, sweeps, corners, Maestro sessions and Verilog-A blocks. Schematic editing is in `virtuoso`; netlist rewriting/parsing is in `netlist`.
---

# Spectre

Two independent paths, pick the cheaper one:

- **netlist mode** (no Virtuoso needed): write or generate a `.scs`, run `spectre -format psfascii`, parse PSF.
  Fast, scriptable, ideal for corners and optimization loops.
- **Maestro / ADE** (GUI-owned state): use when the design's analyses, stimuli or outputs already live in an
  ADE state, or when a form-only option has no netlist API.

## Rules that decide whether the numbers are real

1. **`mag=` not `ac=`.** A `vsource` without `mag=1` has zero AC response — the run completes with 0 errors and
   every node reads `(0.0 0.0)`. `ac=1` is SPICE-only and raises SFE-30.
2. **`VF()` is AC, `VS()` is tran.** Mixing them silently returns the wrong waveform.
3. **`-format psfascii`.** Default PSF is binary and unparseable from scripts; ASCII gives `dcOp.dc`, `ac.ac`,
   `tran.tran`.
4. **A converged run is not a correct run.** Check the DC operating point (output mid-range, devices saturated)
   and the polarity gate (`phase ≈ 0°`) before believing gain or PM.
5. **Run on the task's VM, from the task's run.** Metrics come from Spectre executing in the VM the task names;
   Python orchestrates, parses and plots, it does not measure. Attribute every number to a `run_id` produced by the
   current candidate — a leftover PSF, or a run whose netlist predates the last edit, is history, not evidence.
   VM or license down → record the blocker, never substitute an approximate solver.

## Task → reference

| You are about to… | Read |
| --- | --- |
| configure simulator, model files, design variables (Ocean) | [sim-setup.md](references/sim-setup.md) |
| execute DC / AC / tran and locate the results | [sim-run.md](references/sim-run.md) |
| measure gain, bandwidth, PM, SR, gm, gm/Id | [sim-measure.md](references/sim-measure.md) |
| sweep a variable or a parameter space | [sim-sweep.md](references/sim-sweep.md) |
| plot Bode / transient / sweep / corner results | [sim-plot.md](references/sim-plot.md) |
| drive a Maestro session (tests, variables, outputs, lifecycle) | [maestro.md](references/maestro.md) |
| read Maestro results without the GUI | [maestro-read-results.md](references/maestro-read-results.md) |
| model behavior with Verilog-A | [veriloga.md](references/veriloga.md) |

## Delivery gate

A design is only "done" when the corner table exists: 7 corners (tt/ss/ff/sf/fs × −40/27/125 ℃ × VDD ±10%),
each with gain / UGF / PM / power / output DC. Report the operating point with every number — gain is
bias-sensitive by construction.
