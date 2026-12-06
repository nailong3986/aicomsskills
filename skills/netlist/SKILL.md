---
name: netlist
description: Generate, regenerate, clean, patch and parse Spectre netlists — add stimuli and analyses to a bare subcircuit, fix ADE model-path breakage, recover after schematic edits, re-target a netlist to another PDK, and extract values from PSF-ASCII. Use when a netlist is stale, missing analyses, fails to read models, or must move to a new node. Live schematic editing is in `virtuoso`; running the simulator is in `spectre`.
---

# Netlist

The netlist is a **derived artifact**: it should be regenerated from the schematic, not hand-edited into the
deliverable. This skill covers the cases where it must be touched anyway — and how to prove the touch is honest.

## Four things that always bite

1. **`netlist --recreate` drops the analyses.** The regenerated `.scs` has devices, subckt and sources but no
   `dcOp` / `ac` / `tran` (those live in ADE state). Append them yourself; the symptom of forgetting is
   `0 errors` with no `*.ac` file.
2. **ADE model paths break standalone.** `include "…/oa/smic13mmrf_1233//../models/…lib"` resolves in ADE's
   OA-aware mode and fails under plain `spectre`. Patch to an absolute path (and re-patch after every regen).
3. **No excitation means no answer.** A subcircuit-only netlist needs a testbench: sources, analyses, load.
4. **`0 errors` is not "the netlist is right".** Grep that your devices and analyses are actually in the file.

## Task → reference

| You are about to… | Read |
| --- | --- |
| add stimuli + analyses to a bare subcircuit netlist | [spectre-netlist-template.md](references/spectre-netlist-template.md) |
| debug SFE-30 / SFE-1997 / SFE-868 / SFE-2296, PSF formats, PM on inverting stages | [spectre-netlist-gotchas.md](references/spectre-netlist-gotchas.md) |
| recover after schematic edits (nil run, OSSHNL-109, stale netlist) | [ocean-netlist-regen.md](references/ocean-netlist-regen.md) |
| move a netlist / Maestro setup to another PDK or node | [porting-skill.md](references/porting-skill.md) |

## Definition of a clean netlist

- every `include` resolves from the machine that will run `spectre`;
- device count and D/G/S/B match the connection table read back from the cellview;
- analyses present and named consistently (parse `*.ac`, not a hard-coded filename);
- `grep` evidence pasted into the report — not just "simulation passed".

Chinese manuals sit next to each reference as `<name>.zh-CN.md` (human-facing; agents can stay on the English file).
