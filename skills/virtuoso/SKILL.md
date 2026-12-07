---
name: virtuoso
description: Operate Cadence Virtuoso through vcli — draw and edit schematics, symbols, hierarchical testbenches; browse cellviews; import digital/PDK products; drive and debug the GUI; manage the license/display/bridge. Use for any live Virtuoso editing or GUI work. Simulation is in `spectre`; netlist hygiene is in `netlist`.
---

# Virtuoso

Live Cadence work through `vcli-admin` (SKILL over the bridge, X11 for the GUI). Python/bash runs on the client;
SKILL runs inside the selected Virtuoso process.

## Three rules that are never optional

**R1 — Hierarchical form.** Every block is delivered as DUT schematic + `symbol` view + a separate `<cell>_tb`.
Load capacitors live in the TB; compensation (Cc) lives in the DUT. Details: [schematic-gen.md](references/schematic-gen.md).

**R2 — Every fix lands in the cellview.** Simulate → `set-param`/`place`/`wire` → `check` → `save` →
`netlist --recreate` → simulate again, until DC/AC/tran and all 7 PVT corners pass. A hand-patched netlist is
exploration, never a deliverable.

**R3 — Order after any edit.** `schematic check` → `(0 0)` → `save` → `netlist --recreate`, then `grep` the
regenerated netlist to confirm your device is really there.

**R0 — The real solver runs on this task's VM.** Every number must come from Cadence Spectre executing in the VM
this task names. Python may orchestrate it, compute seeds, parse PSF and plot — it is never the measurement, and an
old PSF is never the current result. If the VM or license is unreachable, record the blocker and stop; do not swap in
a substitute solver. Which design a task starts from is decided by its work mode —
`fresh-design` / `size-only` / `resume` — see [design-modes.md](../optimizer/references/design-modes.md).

## Choose the smallest interface

- one-off SKILL: `skill-exec` (raw `client.execute_skill` / `load_il` is a supported escape hatch);
- structured edits: `vcli schematic place|wire|pin|label-term|set-param|check|save`;
- when SKILL is blocked: X11 (`virtuoso-gui-debug`, `diag`), never blind clicking.

## Task → reference

| You are about to… | Read |
| --- | --- |
| draw a schematic, build a symbol, wire a TB, size devices | [schematic-gen.md](references/schematic-gen.md) (+ [schematic-gen/](references/schematic-gen/) references) |
| decide the layout before drawing: columns, channels, pin geometry, shorted/floating nets | [../layout/SKILL.md](../layout/SKILL.md) |
| make a symbol look right (SVG → OA) | [analog-artist-symbol.md](references/analog-artist-symbol.md) |
| browse libraries/cells/instances/nets | [cell-explore.md](references/cell-explore.md) |
| import GDS / Verilog / post-P&R products | [digital-import.md](references/digital-import.md) |
| a cellview won't open, a lock is held, a dialog deadlocks the CIW | [diag.md](references/diag.md) |
| screenshot, window focus, dialog dismissal, click/type replay | [virtuoso-gui-debug.md](references/virtuoso-gui-debug.md) |
| auto-approve the ViraStack permission prompt | [virastack-auto-allow.md](references/virastack-auto-allow.md) |
| `connection refused`, empty session, tunnel/profile setup | [tunnel-connect.md](references/tunnel-connect.md) |
| prove the bridge still works / post-change verification | [verify-virtuoso-cli.md](references/verify-virtuoso-cli.md) |
| run SKILL code (capabilities, quoting, error return) | [skill-exec.md](references/skill-exec.md) |
| SKILL + shell/IPC gotchas (ipcBeginProcess, sh(), fprintf) | [skill-shell-gotchas.md](references/skill-shell-gotchas.md) |
| work on the vcli repository itself | [pstack-vcli.md](references/pstack-vcli.md) |

## Before a live operation

Read [schematic-gen/environment.md](references/schematic-gen/environment.md): license (5288) → Virtuoso on `:0`
(needs a real console login) → bridge (`vcli session list`; the port is OS-assigned, never assume 37145).
A cold VM also needs the DHCP lease checked for the current IP.
