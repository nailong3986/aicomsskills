---
name: optimizer
description: Decide and size analog circuits from specs — decompose system requirements into block/transistor targets, pick a topology, set initial W/L from gm/Id, then search with Spectre in the loop until the 7-corner signoff passes. Use for spec review, topology choice, transistor sizing, and design-space exploration. Running simulations is in `spectre`; drawing the result is in `virtuoso`.
---

# Optimizer

Design is a search, not a guess. The order that works:

```
specs → sanity check → topology family → initial sizes (physics + gm/Id) → simulate
      → diagnose the failing mechanism → change the responsible knob → repeat
```

## Three rules

**R1 — Physics before search.** Write the governing equation and the bounds first. Diode-load `Av = gm1/(2gm3)`,
mirror load `Av = gm1(ro2∥ro4)`, `UGF = gm1/(2πCL)`. If the knob cannot move the metric (e.g. width against a
`gm·ro` ceiling), stop searching and change structure.

**R2 — One evaluation = one Spectre run.** Make the objective a script, not your hands: edit the cellview →
`check` → `save` → `netlist` → `spectre` → parse. Keep a narrow band during search, full band for delivery.

**R3 — Record the case, not just the result.** Each design gets a case JSON: targets, corners, start sizes,
`iterations[]` with metric before/after, outcome, lessons. Failing iterations stay in. Never relax `targets` to
make it pass — record `alternate_verdict` instead.

**R0 — Know which mode you are in before the first simulation.** `fresh-design` starts from this task's specs only
and must not auto-load an old cell, old sizes or old history; `size-only` edits a user-named library/cell/view
inside an explicit parameter whitelist and must not touch topology, wiring or symbol pins; `resume` continues the
same task only after identity/version checks. Simulate on the task's VM with its real Spectre — the search loop
converging is not a signoff, and only the full 7-corner set on the final version may be reported as passing. Read
[design-modes.md](references/design-modes.md) for the reuse matrix and the record contract.

## Task → reference

| You are about to… | Read |
| --- | --- |
| decide which mode a task is in, what it may reuse, and what must be recorded | [design-modes.md](references/design-modes.md) |
| write or freeze the pre-work brief (topology / deliverables / drawing / verification / evidence) | [design-brief-template.md](references/design-brief-template.md) |
| look up what a previous design already paid for (query / INDEX / cite) | [design-modes.md](references/design-modes.md) §四 |
| turn system specs into block/transistor targets, check feasibility | [spec-driven-circuit-design.md](references/spec-driven-circuit-design.md) |
| choose a topology family and size it from gm/Id | [amp-copilot.md](references/amp-copilot.md) |
| get initial W/L from the gm/Id lookup method | [gm-over-id.md](references/gm-over-id.md) |
| run a closed-loop optimizer (Bayesian / coordinate descent) | [circuit-optimizer.md](references/circuit-optimizer.md) |

## Known ceilings (measured, not folklore)

| Structure | Gain | Note |
| --- | --- | --- |
| 5T OTA, L≈0.5–1 µm | 30–40 dB | `gm·ro` single stage; hot corner drops hard |
| 5T, long channel, high L mirror | 40–50 dB | our build: 44.1 dB (tt) → 27.8 dB (ss/125) |
| Two-stage Miller | 75–85 dB | + second stage; needs Cc |
| Cascoded single stage | +20–30 dB over 5T | needs its **own bias branch**; PM moves |

Details and the failing attempts: [circuit-optimizer.md](references/circuit-optimizer.md) and the design-case
library in the repository root (`design_cases/`).
