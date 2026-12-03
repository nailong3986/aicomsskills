---
name: schematic-gen
description: Generate Cadence Virtuoso schematics (opamps, differential pairs, bias) via vcli — compact layout, real wires, hierarchical testbench (DUT + symbol + TB) as the REQUIRED final form, with Ocean AC verification.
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

1. `vcli schematic check` → `(0 0)` (errors block netlisting: OSSHNL-109/-514).
2. `vcli schematic save`.
3. AC sim passes the polarity gate and matches expected magnitude (diode-load Av ≈ gm₁/(2·gm₃) — a few ×; mirror load ≈ gm·ro — tens of dB).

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
