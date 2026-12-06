# Simulation, gates and parameter search

Part of the `schematic-gen` skill. Load it only when the task needs it; `SKILL.md` is the entry point.

## 7. Sim verification (Ocean via vcli, runs inside Virtuoso)

```bash
V=~/.local/bin/vcli-admin
$V sim setup --lib <lib> --cell <cell>_tb
$V sim run --analysis ac --start 1 --stop 1e10 --dec 20
$V sim measure --expr 'ymax(dB20(mag(VF("/vout"))))' --analysis ac   # VF = AC accessor (VS is tran)
$V sim measure --expr 'value(phase(VF("/vout")) 1)' --analysis ac   # polarity gate: ~0°
```

Open plots on the VM screen: `plot(dB20(mag(VF("/vout"))))` / `plot(phase(VF("/vout")))` via skill exec, or ViVA standalone:
`/home/EDA_TOOLS/Cadence/IC617/bin/viva -datadir ~/simulation/<cell>_tb/spectre/schematic/psf &`

## 9. Gates before done

Two gates, both mandatory — see §11 for the full loop.

**Structural gate**
1. `vcli schematic check` → `(0 0)` (errors block netlisting: OSSHNL-109/-514).
2. `vcli schematic save`.
3. Regenerated netlist contains the intended devices (`grep` the device lines).

**Simulation gate**
4. DC operating point sane (output mid-range, all devices in saturation).
5. AC passes the polarity gate and matches the expected magnitude (diode-load `Av ≈ gm₁/(2·gm₃)` — a few ×; mirror load `≈ gm·ro` — tens of dB).
6. All 7 PVT corners meet spec (§11 step 6). **No corner table, no delivery.**

## 10. Spec-driven parameter optimization (spectre in the loop)

When a metric must hit a target (e.g. gain 6 dB → 10 dB), do NOT hand-tune by eye. Use a bounded 1-D/coordinate search with Spectre as the objective function.

**Recipe**
1. **Physics seed + bounds first.** Write the governing equation, then bound each variable by real constraints:
   - diode-load gain `Av = gm₁/(2·gm₃)` with `gm = 2·ID/Vov` and `Vov = sqrt(2·ID/(µCox·W/L))` → `Av ∝ sqrt((W/L)₁ / (W/L)₃)`.
   - So gain needs `W1↑` and `W3↓` — but `W3↓` collapses the load's overdrive, output DC and linearity; bound it.
2. **One eval = one Spectre run.** Make a shell `opt_eval.sh <vars...>` that: open DUT → `set-param` each var → check → save → `sim setup/run ac` → print `value(mag(VF("/vout")) 1)`. Keep it narrow-band (`stop=1e6 dec=5`) during search — 10× faster than full band.
3. **Search.** Golden-section (Brent 1-D) on the most sensitive variable, then coordinate descent on the next. Minimize `|Av - target|`. Converges in 8–12 evals per variable.
4. **Two-variable coupling is real**: with W3 at its phase-1 optimum, W1 saturated near its bound (9.74 dB ceiling) — the missing dB came from **bias** (VCM 0.55 → 0.70 V), not sizing. Always include the operating point as a search dimension.
5. **Confirm at the optimum, then re-verify full band** (`start=1 stop=1e10 dec=20`) and re-check DC op — search runs use a narrow sweep, delivery needs the whole picture.

**Measured case (opamp3_diodeload)**: 6.11 dB (W1=64u, W3=1.5u, VCM=0.55) → **10.00 dB** (W1=180u, W3=0.875u, VCM=0.70, vout=0.9906 V); f-3dB 794 kHz → 562 kHz (load gm reduced), UGW 1.41 MHz. Gain is bias-sensitive by nature (both gm depend on Vov) — report the operating point with the number.

**GitHub references consulted** (agent-workflow, not numeric solvers — the search itself had to be written):
- `Arcadia-1/analog-agents` — `analog-design` (hand-calc rationale per sizing, effort-bounded iterations), `analog-evolve` (extract lessons into checklists/wiki), `checklists/*.yml` per topology.
- `GuoJiacheng0402/analog-pilot` — Virtuoso migration + post-layout verify tooling.
- `uos1231234/dsh-plugin-virtuoso-layout` — layout side only.
