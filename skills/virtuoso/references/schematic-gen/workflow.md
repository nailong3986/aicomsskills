# Process: mandatory loop, design cases, error catalog

Part of the `schematic-gen` skill. Load it only when the task needs it; `SKILL.md` is the entry point.

## 11. MANDATORY: design → simulate → edit schematic → simulate again

**A design is never "done" because the schematic is drawn.** It is done when simulation says so, and every fix must land back in the schematic.

The loop, with no shortcuts:

```
1. Draw / size the schematic (DUT + symbol + TB).
2. Schematic check → (0 0), save.
3. vcli sim netlist --recreate  →  run Spectre (DC + AC + tran).
4. Compare to spec. If any metric misses: go to 5.  If all pass: go to 6.
5. EDIT THE SCHEMATIC (vcli schematic set-param / place / wire), check, save.
   → back to 3. Never simulate a hand-edited netlist as the deliverable.
6. PVT signoff: 7 corners (tt/ss/ff/sf/fs × −40/27/125 ℃ × VDD ±10%).
   If a corner fails: go to 5, re-size or re-topology; iterate until all corners pass.
7. Only then report. Attach the corner table and the iteration trail.
```

Hard rules (each one was violated once and cost a cycle):
- **Hand-patched netlists are for exploration only.** If a fix works in a patched `input.scs`, it does not exist yet — put it in the schematic, re-netlist, re-verify. Otherwise the signoff is fiction.
- **`vcli sim netlist --recreate` drops the analyses.** The generated file has devices, subckt and sources but no `dcOp`/`ac`/`tran` statements (those live in ADE state). Append them yourself before running, e.g. `dcOp dc` + `ac ac start=1 stop=1e10 dec=20`. Symptom of forgetting: run reports `0 errors` but no `*.ac` file appears.
- **Keep an iteration trail** (variable → old → new → metric before/after). It is what makes a later "why is it like this" answerable, and it is what the report should quote.
- **Report provenance honestly** per `spectre-netlist-gotchas` §9.3: netlist source (vcli-generated vs hand-written), whether C&S/check was run, PSF or metrics produced, and the terminal state of every process.

**Measured case (opamp3_diodeload signoff, 2026-12-04)**: nominal passed (10.00 dB) but PVT signoff failed 3/7 corners
(ss/125 ℃/1.62 V → **−0.09 dB**, vout pinned at 1.15 V; ss/−40 ℃ → 9.33 dB; ff/−40 ℃ → 8.72 dB).
Sizing alone hit a **hard conflict**: hot corners need large W3 to pull vout off the rail, cold corners need small W3
to keep Vov4 high; the whole W1/W3/W5/VCM space topped out at min ≈ 8.4 dB.
Fix that reached 7/7 PASS: **add an output bleed current sink** (M10 PMOS mirror 5 µA → M9 diode → M8 NMOS sinking
≈3.75 µA from vout, M3/M4 widened to 1 µm). Lower load current raises gm1/gm3 *and* pulls the output DC down —
both failure mechanisms at once. Result: gain 9.86–11.62 dB, UGF 1.19–1.81 MHz, PM 105–109°, 56–70 µW.

## 12b. Working on a hand-built schematic (`size-only`)

When the user points at an existing library/cell/view and asks for sizing, do **not** regenerate the circuit:

1. Read the cellview: devices, masters, ports, connectivity, existing TB. Record a topology snapshot and the
   initial parameters.
2. Agree an explicit **parameter whitelist** with bounds (W/L, m, nf), and state separately whether bias,
   compensation, supply or load are in scope — they are not automatically "sizing".
3. Run a fresh baseline simulation of the untouched cell **first**; every later number is compared to it.
4. Iterate inside the whitelist only. After each edit verify the connection list, instance masters and ports are
   unchanged; a topology change is a separate, authorized step.
5. Keep the closed loop (`edit → check → save → netlist --recreate → simul → measure`) and the case record.
6. If the target cannot be met inside the whitelist, report the bottleneck and propose the topology change instead
   of silently crossing the boundary.

Full mode matrix and reuse rules: [design-modes.md](../../../optimizer/references/design-modes.md).

## 13. Design case record — the unit of learning is a case, not a picture

A finished schematic is **not** transferable knowledge. What transfers is a **case**: reproducible specs, a
topology family, starting sizes, the simulation history, and the verdict. Store one JSON per design under
`design_cases/<case_id>.json` and quote it in the report.

```json
{
  "case_id": "two-stage-miller-nmos-input",
  "date": "2026-12-04",
  "pdk": "tsmc18rf", "vdd_v": 1.8, "cl_pf": 10, "vcm_v": 0.9,
  "topology_family": "NMOS diff pair + PMOS current-mirror load + PMOS common-source + Miller Cc",
  "ports": ["VINP", "VINN", "IBIAS", "VOUT"],
  "targets": {"gain_db": {"min": 70}, "ugf_mhz": {"min": 5}, "pm_deg": {"min": 60},
              "power_uw": {"max": 600}, "vout_v": {"min": 0.40, "max": 1.10}},
  "corners": ["tt/27/1.8", "ss/125/1.62", "ss/-40/1.62", "ff/-40/1.98",
              "ff/125/1.98", "sf/27/1.8", "fs/27/1.8"],
  "start_sizes": {"M1_M2": "16u/0.8u", "M3_M4": "4u/0.8u", "M5": "8u/0.8u",
                  "M6": "28u/0.8u", "M7": "75u/0.8u", "M0": "4u/0.8u", "Cc_pf": 2},
  "iterations": [
    {"step": 1, "change": "M6/M7 28/75 -> 40/40", "gain_db": 79.69, "ugf_mhz": 10.59,
     "pm_deg": 32.8, "power_uw": 242, "vout_v": 0.713, "verdict": "PM below 60 -> add Cc"},
    {"step": 2, "change": "Cc 2p -> 4p", "pm_deg": 45.3, "verdict": "still low -> raise 2nd pole"},
    {"step": 3, "change": "M6/M7 40/40 -> 80/80", "pm_deg": 62.2, "ugf_mhz": 7.07, "power_uw": 428},
    {"step": 4, "change": "Cc 4p -> 5p", "pm_deg": 66.1, "ugf_mhz": 4.83, "verdict": "UGF below 5 -> widen input pair"},
    {"step": 5, "change": "M1/M2 16u -> 22u", "gain_db": 79.76, "ugf_mhz": 6.00,
     "pm_deg": 64.9, "power_uw": 429, "vout_v": 0.735, "verdict": "PASS all 7 corners"}
  ],
  "outcome": {"status": "PASS", "min_gain_db": 75.32, "min_ugf_mhz": 5.04,
              "min_pm_deg": 64.0, "max_power_uw": 466, "vout_range_v": [0.447, 1.015]},
  "artifacts": ["reports/两级Miller运放设计交付.md", "simdata/opamp_n_tb.scs"],
  "lessons": ["M7 mirror ratio sets the output DC point: 18.7x pulled vout to 0.03V",
              "Cc is the PM knob, but it eats UGF; widen the input pair to buy UGF back"]
}
```

**Rules**
- One case = one JSON. `iterations[]` must be **numeric** (metric before/after + verdict + next action).
  Screenshots are evidence, never the record.
- `verdict` quotes the actual limit (`PM below 60`), so a later reader can tell a real fail from taste.
- Keep the failing iterations. A case with only the final sizes teaches nothing.
- **Never move the target to make it pass.** When the miss is small (e.g. 0.16 dB), keep `targets` untouched and
  add `outcome.alternate_verdict = {status, condition}` instead. Changing the target erases the topology's real
  ceiling, which is exactly the knowledge the next design needs.
- Same design, new PDK → **new case** (`case_id` suffix), never overwrite; link them with `supersedes`.
- §10 is the search engine; §13 is the **memory** of what the engine found.

## 14. Error catalog — maintain it, don't just survive it

Every `schematic check` error, every Spectre failure, every "0 errors but no `*.ac`" mystery becomes an entry.
Two tiers:

1. **`memory/error-catalog.jsonl`** — append-only, one line per incident:
   ```json
   {"id": "DB-270004/vbn-bulk", "date": "2026-12-04", "phase": "check",
    "symptom_re": "Illegal bus reference.*vbn|Net \"vbn\" shorted to net \"gnd!\"",
    "cause": "a wire crossed M8's bulk pin (B), tying vbn to gnd!",
    "fix": "delete the net's figures (dbFindNetByName -> net~>figs -> dbDeleteObject), redraw around the pin",
    "check_cmd": "vcli schematic check", "pdks": ["tsmc18rf"], "hits": 1}
   ```
2. **§12 of this skill** — the promoted, human-readable table. Promotion rule: **2+ hits**, or a fix that
   changes the workflow.

**Triage loop**
```
check / sim fails
  -> search error-catalog by symptom (regex on the message)
       found     -> apply the recorded fix, bump "hits"
       not found -> fix it -> append entry -> if it cost > 1 cycle, promote to §12
```
- Never delete an entry. Obsolete after a tool/PDK change → `"status": "obsolete"`, keep the id.
- Record the **reproducing command** (`check_cmd`), not just the message.
- Always record the *phase* (`check` / `symbol` / `netlist` / `sim` / `plot`) — same message, different cause.
- This catalog is the only asset that gets monotonically more valuable as designs accumulate.
