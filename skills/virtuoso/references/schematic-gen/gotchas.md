# Gotchas that cost cycles

Part of the `schematic-gen` skill. Load it only when the task needs it; `SKILL.md` is the entry point.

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
