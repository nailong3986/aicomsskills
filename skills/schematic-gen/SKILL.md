---
name: schematic-gen
description: Generate Cadence Virtuoso schematics (opamps, differential pairs, bias) via vcli — compact layout, real wires, hierarchical testbench (DUT + symbol + TB) as the REQUIRED final form, and a MANDATORY sim→edit-schematic→sim loop that must pass DC/AC/tran and 7 PVT corners before delivery.
---

# Schematic Generation (vcli)

Rules learned from real builds (opamp2_miller, opamp3_diodeload, opamp3_tb). Follow them exactly; every rule here was paid for with a debugging session.

## BOOT: environment prerequisites (run before any design work)

Three processes must be alive before a single command works. If one is missing you get `connection_failed` or a license error — do not debug the circuit, fix the environment.

1. **License daemon (port 5288)** — `ss -ltn | grep 5288` must listen. Missing → `*ERROR* (DB-320001) Unable to obtain the 'Cadence(R) Design Framework II' license`. Env: `LM_LICENSE_FILE=5288@127.0.0.1`. Start the Cadence lmgrd/cdslmd as root first.
2. **Virtuoso session (GUI on :0)**
   ```bash
   export DISPLAY=:0
   export PATH=/home/EDA_TOOLS/Cadence/IC617/bin:/home/EDA_TOOLS/Cadence/MMSIM15.10.548/tools/bin:$PATH
   export LD_LIBRARY_PATH=/home/EDA_TOOLS/Cadence/IC617/tools.lnx86/lib/64bit:/home/EDA_TOOLS/Cadence/IC617/tools.lnx86/lib:$LD_LIBRARY_PATH
   cd ~/opamp_work && nohup virtuoso > /tmp/v.log 2>&1 &
   ```
   - `virtuoso` is not on a non-interactive PATH; the wrapper is `IC617/bin/virtuoso`.
   - Calling `IC617/tools/dfII/bin/64bit/virtuoso` directly dies with `libadeStateXML_sh.so: cannot open` — that is the missing `LD_LIBRARY_PATH` above.
   - cwd must be a directory whose `cds.lib` defines the design libs.
3. **vcli bridge daemon (port 37145)** — `vcli session list` must show `count >= 1`.
   - `~/.cdsinit` autoloads the bridge: `load("~/.local/share/virtuoso-cli/ramic_bridge.il")`.
   - Daemon binary: `~/.local/bin/virtuoso-daemon <host> <port>`.
   - `connection_failed … Connection refused` = Virtuoso or daemon absent. Restart in order: license → virtuoso → daemon.

**After a reboot or console logout — four checks that each cost a debugging session**

1. **VM IP may change (DHCP).** Read the real lease instead of assuming:
   `C:\ProgramData\VMware\vmnetdhcp.leases` → newest block with `client-hostname "cad01"`.
2. **X session must be a real user session, not the gdm greeter.** `DISPLAY=:0` fails with
   `No protocol specified` / `X Window Display Initialization failure` when the VM sits at the login screen:
   gdm owns the X server with `-auth /run/gdm/auth-for-gdm-*/database`, the user's `~/.Xauthority` is stale,
   and SSH sessions are `Type=tty, Remote=yes` (no seat). Diagnose with `xdpyinfo -display :0`;
   `xauth list` showing only `unix:10/11/12` entries and no active display is the same signal.
   **Fix: log in at the VM console** (an `xinit`-on-:1 workaround can start Virtuoso, but the user still has to log in for normal work).
3. **License: two files exist, only one matches this host.** `IC617/License/License.dat` has
   `SERVER Top f0761c13a509 5288` (wrong hostname AND wrong MAC) — lmgrd starts, prints its banner,
   never binds 5288, and no `cdslmd` child appears. Use `/home/EDA_TOOLS/license/license.dat`
   (`SERVER cad01 000c294666ab 5288`, `DAEMON cdslmd .../IC617/tools/bin/cdslmd`):
   ```bash
   su - root -c 'setsid nohup /home/EDA_TOOLS/Cadence/MMSIM15.10.548/bin/lmgrd \
     -c /home/EDA_TOOLS/license/license.dat -l /tmp/lic.log </dev/null >/dev/null 2>&1 &'
   lmstat -c 5288@127.0.0.1   # expect: license server UP (MASTER) + cdslmd UP
   ```
   `-nograph` runs are unaffected by X, but the bridge inside `.cdsinit` needs a real display.
4. **Bridge port is OS-assigned — do not assert 37145.** The bridge spawns
   `virtuoso-daemon <host> 0` and the CLI finds the session: `vcli session list` → e.g.
   `localhost-qstsking-36614`. Health check is `session list` count ≥ 1, never `ss | grep 37145`.

**Paths / stack facts**
- PDK: `~/opamp_work/cds.lib` → `tsmc18rfpdk` → `tsmc18rf` at `/home/qstsking/TSMC18/mylib/TSMC18_1P6M_MM_RF/tsmc18rf`; models `models/spectre/rf018.scs`; devices `nmos2v`/`pmos2v` (1.8 V). GaAs/other PDKs may differ — read `cds.lib` first.
- Spectre standalone:
  ```bash
  export MMSIM_HOME=/home/EDA_TOOLS/Cadence/MMSIM15.10.548
  export LM_LICENSE_FILE=5288@127.0.0.1
  $MMSIM_HOME/tools/bin/spectre -format psfascii -raw ./sim_dir tb.scs
  ```
  PSF is binary by default; `-format psfascii` makes `acRun.ac` / `dcOp.dc` greppable.

**Screen capture and windows (IC617 quirks)**
- `vcli window screenshot` does NOT work on IC617 → `DISPLAY=:0 gnome-screenshot -f /tmp/x.png`; add `-w` to capture only the focused window.
- Window control: `wmctrl -l`, `wmctrl -i -a <id>`, `wmctrl -i -r <id> -b add,hidden`, `xwininfo -root -tree` (install once: `yum install -y wmctrl`).
- A modal **“Select Waveform Database”** dialog blocks every later `plot()` and silently deletes the waves. Close it (`wmctrl -c`), and always call `openResults(<psf dir>)` before `plot()`.
- A maximized graph window hides the schematic in screenshots; focus the target first and capture with `-w`.

**Charts without matplotlib** — the host Python bundle has Pillow only. Parse PSF-ASCII (`"freq"` rows plus `"vout" (re im)`) and draw log-x axes manually; TrueType at `C:\Windows\Fonts\arial.ttf`.

## 0. REQUIRED final form: hierarchical design (DUT + symbol + TB)

Always deliver THREE cellviews for any amplifier/block — never a flat TB with MOS copies:

1. **DUT schematic** `<cell>` — the circuit itself (MOS, bias, NO load cap, NO stimulus sources). Pins: inputs/outputs only.
2. **Symbol view** `<cell>/symbol` — triangle/block symbol with pins matching the DUT terminals.
3. **Testbench `<cell>_tb`** — contains ONLY: `I0` (DUT symbol instance), vdc/idc stimulus sources, analogLib `vdd`/`gnd` symbols, and load caps `CL` at output nets.

- Load caps live in the **TB**, never inside the DUT.
- Globals: DUT uses `vdd!`/`gnd!` labels; TB drives them with a `vdc` whose PLUS wire is labeled `vdd!` and analogLib `gnd` symbols (their pins ARE the globals).
- AC stimulus: the input `vdc` for the AC-driven pin gets `acm=1` (AC magnitude). `dcv`/`acmag`/`dc` do NOT exist on vdc — correct CDF names are **`vdc`** (DC voltage), **`acm`** (AC mag), **`acp`** (AC phase).
- Polarity check after every AC run: `value(phase(VF("/vout")) 1)` must read ≈ 0° (non-inverting pin driven). 180° means vip/vin are swapped — fix wiring, not the sign in the report.

## 1. Symbol creation recipe (no vcli command — drive SKILL directly)

```lisp
cv = dbOpenCellViewByType("lib" "cell" "symbol" "schematicSymbol" "w")
; pins: net -> term -> rect fig -> pin   (signatures verified on IC617)
net = dbCreateNet(cv "vip")
tm  = dbCreateTerm(net "vip" "input")            ; dbCreateTerm takes NET first
fig = dbCreateRect(cv list("pin" "drawing") list(x1:y1 x2:y2))  ; 0.05 square at pin pt
pn  = dbCreatePin(net fig)                        ; dbCreatePin takes (net, fig)
; body art
dbCreateLine(cv list("device" "drawing") list(0:0.3 0.6:0))
dbCreateLabel(cv list("annotate" "drawing") x:y "+" "lowerLeft" "R0" "stick" 0.15) ; 8 args, font "stick"
; name labels: create then mark NLP, else they print literally
lbl = dbCreateLabel(cv list("annotate" "drawing") 0.3:0.42 "[@instanceName]" "centerCenter" "R0" "stick" 0.1)
lbl~>labelType = "NLPLabel"
; selection bbox
dbCreateRect(cv list("instance" "drawing") list(0:-0.3 0.6:0.3))
dbSave(cv)
```

Traps:
- `dbCreateRect` bbox is **two points** `list(x1:y1 x2:y2)`, not a flat 4-list.
- `dbCreateLabel` needs **8 args** (font `"stick"` before height).
- `cdsTerm("vip")` labels do NOT evaluate on hand-made symbols — omit them; the TB wire labels already show pin names.
- `[@instanceName]` / `[@cellName]` **must** get `~>labelType = "NLPLabel"`.
- Standard opamp triangle: base x=0 (y ±0.3), apex (0.6,0); pins vip (0,0.15) vin (0,-0.15) vout (0.6,0); "+" near vip, "−" near vin.

## 2. Placing a self-made symbol instance

`vcli schematic place --master opamplib/<cell>/symbol` **FAILS** (vcli routes through `dbCreateInst`, which rejects hand-made symbols). Bypass via skill exec:

```lisp
master = dbOpenCellViewByType("opamplib" "<cell>" "symbol" "schematicSymbol" "r")
schCreateInst(cv master "I0" x:y "R0")
```

analogLib masters (`vdc`, `vdd`, `gnd`, `cap`, `idc`) place fine with `vcli schematic place`.

## 3. TB wiring pattern (verified on opamp3_tb)

- I0 at (3.0, 0.25) → vip@(3.0,0.4), vin@(3.0,0.1), vout@(3.6,0.25) for the standard triangle.
- VIP vdc at (0,0.4) → straight wire into vip (like a reference TB); VIN vdc at (0,−0.9) → L-route to vin; VDD0 at (0,2.0) with vdd symbol at (0,2.5); gnd symbols under every source MINUS; CL at (4.75,0) hanging off the vout wire with gnd at (4.75,−0.7).
- Wires connect to symbol pins by exact coordinates — verify with `it~>net~>name` after placement (`FLOAT` = missed pin).

## 4. Wiring rules (flat schematics — still apply inside DUT)

- **Real `vcli schematic wire` for every local net.** Stub+label is allowed ONLY for globals `vdd!`/`gnd!`. No interface/pin substitutes for wires.
- **Compact spacing**: 1.0–1.5 between device columns; no big empty gaps.
- One net = one name: a wire labeled `vout` touching a wire labeled `n1` triggers `DB-270004 Illegal bus reference`. Draw merged nodes entirely under ONE net name (diode-load outputs: the whole output column is `vout`).
- clap hyphen bug: coordinates starting with `-` need equals form `--x=-1.0` and `--` separator before wire point lists: `vcli schematic wire --net N -- -0.75,2.1875 -0.75,2.4375`.
- Stray nets: a wire created under a wrong name then partially deleted can block redraw on the same path (schCreateWire returns nil). Delete figs of that net by bbox first, then redraw.

## 5. CDF param names (IC617 + tsmc18rf + analogLib)

| master | params |
|---|---|
| tsmc18rf nmos2v/pmos2v | `w`, `l`, `fingers`, `m` |
| analogLib cap | `c` |
| analogLib res | `r` |
| analogLib idc | **`idc`** (NOT `dc`) |
| analogLib vdc | **`vdc`** (DC volts), **`acm`**, **`acp`** (NOT `dc`/`dcv`/`acmag`) |

## 6. Pin offsets (R0, from origin, grid 0.0625)

- nmos2v bbox ((-0.425,-0.48125)(0.825,0.28125)): G@(0,0) B@(0.25,0) D@(0.25,0.1875) S@(0.25,-0.1875)
- pmos2v: G@(0,0) B@(0.25,0) D@(0.25,-0.1875) S@(0.25,0.1875)
- analogLib cap/res/idc/vdc: PLUS@(0,0) MINUS@(0,-0.375); R90 maps MINUS→(+0.375,0)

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

## 8. Deleting / rebuilding a cell

If the cell might be open in ANY edit window: first `dbRevertCellView` the modified cellviews and `hiCloseWindow` its windows, THEN `ddDeleteObj`. Otherwise the delete silently fails and new content lands on top of the old (net collisions like `gnd!` shorted to `d1`).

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

## 12. Schematic-edit gotchas (found during the signoff fix)

- **`vss!` is NOT a global net in this flow — use `gnd!`.** The netlister writes `global 0 vdd!`; a net named `vss!`
  stays a floating local node. Symptom: whole "ground" sits at ~2.5 V, every bias node absurd, vout > VDD.
  Rule: ground = `gnd!` (maps to `0`), supply = `vdd!`. If a design must keep the name `vss!`, add it to `global`.
- **`analogLib/isource` defaults to `type=sine`.** Setting only `idc=10u` leaves `type=sine` in the netlist and the
  DC bias current vanishes (node floats to >VDD). `set-param type dc` often fails on this CDF — use `analogLib/idc`
  instead, which netlists as `isource dc=10u type=dc`.
- **`vcli schematic conn` assigns a net name but does not draw the wire.** Pins stay `floating input/output`.
  Either draw wires to exact pin centers, or use `label-term` (which snaps to the pin center by name).
- **Pin centers: `label-term` knows them, SKILL often doesn't.** `instTerm~>bBox` and `instTerm~>pin~>figs` come back
  `nil` in IC617 via the bridge. Practical recipe: `label-term <inst> <term> probe`, then dump the net's label bbox —
  its center is the pin; label stubs are drawn 0.25 away from the pin (use the far end as the wire target).
- **Reserve space before placing new devices.** Pin geometry is fixed per master (see §6); a naive column stack
  can put drain and source stubs on the same x as a neighbour's bulk tie. Sketch the pin coordinates on paper first.
- **After any edit: `schematic check` → `(0 0)` → `save` → `netlist --recreate`, in that order.** A save before a clean
  check just persists the short.
- **Verify the regenerated netlist actually contains your change** before simulating:
  `grep -E "^\s+M(8|9|10) \(" input.scs` — if the device is missing, the cellview edit did not take
  (or you netlisted the wrong cell/TB).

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

## 16. Single-stage gain ceiling — don't tune W against physics

A 5-transistor OTA is one stage: `Av = gm1·(ro2 ∥ ro4)`. That ceiling is set by channel length and bias, not by
width. Measured on tsmc18rf / 1.8 V / CL=10 pF (case `ota5t-single-stage`):

| Variant | Gain | Note |
|---|---|---|
| 5T, L_in=0.8µ, L_mirror=2µ, tail 20 µA | **44.1 dB** (tt) | already at the long-channel end of the 5T range |
| same, corner ss/125/1.62 | **27.8 dB** | hot: gm and ro both drop, single stage has nothing to catch it |
| 5T + tail 40 µA + input 24µ | 44.1 dB, UGF 5.8 MHz | current buys speed, **not** gain |
| 5T, mirror L 2µ→4µ | **collapsed** (out 0.19 V, −27 dB) | mirror L is not a free knob |

Textbook range: 20–28 dB at minimum L, 30–40 dB at L≈0.5–1 µm, 40–50 dB for long-channel 5T. Above 60 dB needs
**cascode or a second stage** — that is a structural change, not sizing.

**Cascode rules learned the hard way**
- **A cascode needs its own bias branch.** Tying the cascode gate to the mirror node (self-biased, gate = its own
  drain) collapses the branch: our 7T attempt measured **6.6 dB, out 0.377 V**. Generate a VCP with a separate
  PMOS diode fed by a mirrored current (`VCP ≈ VDD − |Vgs|`), then bias the cascode gates from VCP.
- **Cascode buys gain but moves the poles.** The public folded-cascode reference
  (`l4hu/cmos-folded-cascode-opamp`) reports 62 dB but **PM = −89.66°** — unstable. Budget the compensation
  (larger Cc or a nulling resistor Rz ≈ 1/gm) in the same iteration, or you trade "gain short" for "unstable".
- **Polarity of a 5T OTA**: the non-inverting input is the one on the **diode side** (M1). Wiring INP to the
  mirror-output side gives phase 180° at DC — caught by the polarity gate, not by eyeballing the drawing.
