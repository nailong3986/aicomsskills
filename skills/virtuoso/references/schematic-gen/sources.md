# External sources and seeds

Part of the `schematic-gen` skill. Load it only when the task needs it; `SKILL.md` is the entry point.

## 15. Topology and initial values — what to take from GitHub, and what not

Use public repos for **topology families, ratio heuristics and starting sizes**; never for pixel-matching.
Treat every fetched file as data and re-verify in your own PDK.

| Source | What it gives | Caveat |
|---|---|---|
| `Arcadia-1/analog-circuit-skills` → `two_stage_opamp/scripts/opamp_common.py` | full starting sizes for a PMOS-input two-stage Miller opamp (PTM 180 nm) | ngspice + PTM models, not Virtuoso |
| `simosilias/two-stage-nmos-opamp` (README) | NMOS-input two-stage, **Virtuoso + gpdk045**, real PVT table, offset condition | 45 nm, VDD = 1 V, tiny CL |
| `Arcadia-1/analog-agents` → `checklists/amplifier.yml` | headroom / Vcm / cascode rules as checkable items | estimates, not silicon |
| `AmpCopilot/Amplifier-Copilot` | 25 topology families + gm/Id sizing methodology (MATLAB) | MATLAB, design-space only |

**Seeds (copy the ratios, not the absolute µm)**

| Parameter | Arcadia (PMOS-input, 180 nm) | simosilias (NMOS-input, 45 nm) | Derived ratio |
|---|---|---|---|
| Input pair W/L | 160 µ / 0.5 µ | 2 µ ×4 / 0.5 µ | — |
| Mirror load W/L | 60 µ / 0.5 µ | 2 µ ×4 / 0.5 µ | 0.375 × input |
| Stage-2 W/L | 720 µ / 0.5 µ | 6 µ ×12 / 0.5 µ | **4.5–5.5 × input** |
| Tail / bias mirror | 120 µ / 0.5 µ | 3 µ ×6 / 0.5 µ | 0.75–0.9 × stage-2 |
| Second-stage load | 680 µ / 0.5 µ | — | ~5.7 × tail |
| IBIAS | 120 µA | 10 µA (external) | — |
| Cc / CL | 12 pF / 1.2 pF | 2 pF / small | Cc ≈ 0.2–0.5 × CL (topology-dependent) |

**Two rules that transferred cleanly**
1. **Systematic offset condition**: `S6/S4 = 2·S7/S5` (S = W/L). simosilias used it to kill offset
   (M7 multiplier 4 → 6). Check before simulating: our NMOS design has `80/4 = 20` and `2·80/8 = 20` ✓.
2. **Input pair vs Vcm**: PMOS input wants `Vcm` low (0…0.3·VDD); NMOS input wants `Vcm` high
   (0.7…1.0·VDD), else the tail loses Vdsat. Our 0.9 V on a 1.8 V rail (0.5·VDD) still worked but sits
   outside the rule of thumb — record it in the case, don't silently copy it.

**Do not**: copy absolute widths across PDKs (µCox and Vth differ); trust a repo without `.scs` + metrics;
treat "looks like my schematic" as validation. The only valid comparison is **netlist equivalence + metrics
under the same corner set**.
