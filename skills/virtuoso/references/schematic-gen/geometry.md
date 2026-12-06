# Schematic geometry (symbol, placement, wires, pins, params)

Part of the `schematic-gen` skill. Load it only when the task needs it; `SKILL.md` is the entry point.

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

## 8. Deleting / rebuilding a cell

If the cell might be open in ANY edit window: first `dbRevertCellView` the modified cellviews and `hiCloseWindow` its windows, THEN `ddDeleteObj`. Otherwise the delete silently fails and new content lands on top of the old (net collisions like `gnd!` shorted to `d1`).
