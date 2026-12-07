# Pin geometry — where the terminal really is

## 1. Measured master offsets (relative to the instance origin, `R0`)

| Master | G / PLUS | D / MINUS | S | B |
| --- | --- | --- | --- | --- |
| `tsmc18rf/nmos2v` | `(x − 0.25, y)` | `(x + 0.25, y + 0.1875)` | `(x + 0.25, y − 0.1875)` | `(x + 0.6, y)` |
| `tsmc18rf/pmos2v` | `(x − 0.25, y)` | `(x + 0.25, y − 0.1875)` | `(x + 0.25, y + 0.1875)` | `(x + 0.6, y)` |
| `analogLib/cap`, `.../res` | `PLUS = (x, y)` | — | `MINUS = (x, y − 0.375)` | — |
| `analogLib/vdc`, `.../vsin`, `.../vpulse` | `PLUS = (x, y)` | — | `MINUS = (x, y − 0.375)` | — |
| `analogLib/vcvs` | **terminals are `NC+ NC- PLUS MINUS`** | | | |

**The gate is at `x − 0.25`, not `x`.** Every wire drawn to `(x, y)` for a gate misses the pin, leaves
`Pin "G" … floating`, and then lands inside the device body where it shorts to whatever is under it. This single
offset accounted for two rounds of "the wire is refused / the net is shorted".

## 2. The vcvs trap

`analogLib/vcvs` has four terminals named `NC+`, `NC-`, `PLUS`, `MINUS`. The netlister emits them in the order
`(PLUS MINUS NC+ NC-)`, while Spectre reads a vcvs as `(out+ out- in+ in-)`. So:

- to make `E (vbnlx 0 cmo1 ref1)`, put `vbnl` on **PLUS**, `gnd!` on **MINUS**, `cmo1` on **NC+**, `ref1` on **NC-**.

Getting this backwards produces a perfectly valid netlist with the loop inverted — the simulation runs, converges,
and the loop latches. `schematic.assign_net` did **not** override an earlier `label_term` in our runs; prefer
labeling once, correctly.

## 3. Reading geometry when the API returns nil

`instTerm~>bBox` and `instTerm~>pin~>figs` come back **nil** in IC617 through this bridge (a 46-line dump returned
`NIL` for every terminal). Two workarounds, both verified:

**a) label offsets.** `label_term` snaps to the true pin center and draws its label 0.25–0.33 away. Dump the label
shapes and subtract:

```
LBL o1p 2.2500 11.5188     → drain pin at (2.25, 11.8125)   [label 0.29 below the pin]
LBL VBNL 5.6312 12.0000    → gate  pin at (5.75, 12.0)      [label 0.12 left of the pin]
```

**b) symbol-view shapes.** For a symbol cellview, `cv~>shapes` **does** carry the pin rectangles:

```
RECT 0.0000 -0.3750 … RECT 1.8125 0.0000     → input pins at x=0, outputs at x=1.8125
```

Open the symbol with view type `schematicSymbol`; `type=symbol` reported 0 terminals while
`schematicSymbol` reported the real set.

## 4. Symbols are generated, not authored

`schematic.generate` builds the symbol from the schematic's pins, but in our runs it **only mapped part of them**
(6 of 14) and reported the full list anyway. A stale symbol is not replaced by re-running generate; deleting the
view is refused unless the library is in `VB_DELETE_ALLOW_LIBS`, and `ddDeleteObj` through `skill.exec` returned
without effect. Practical consequence:

- if a symbol's terminal count does not match the schematic's pin count, stop and have a human delete the symbol
  view in the GUI (`Design → Delete View`), then regenerate;
- verify with `length(cv~>terminals)` on the symbol before building the TB — do not trust the generator's reply.