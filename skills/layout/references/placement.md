# Placement — decide the columns before the first `place`

The grid is 0.0625 user units. Coordinates passed to `vcli rpc call --method schematic.place` are **user units**
(integers are fine; `x=2, y=9` means two units right, nine up). A first attempt at "grid steps" (x=40) produces a
drawing 20× too wide whose symbols are dots at fit view.

## 1. Sort the devices into functional columns

| Column | Holds |
|---|---|
| A | input pair + tail (and the first bias branch) |
| B | mirror/current-source loads, level-shift diodes, cascodes |
| C | second stage (common-source + its load) |
| D | compensation (Cc, Rz), feedback dividers |
| E+ | switched-capacitor banks, one row per clock phase |

Keep a **channel** of at least 1 unit between columns: 0.5 for a single trunk, 1.0+ if several nets must pass.

## 2. Spacing that survives routing

| Quantity | Value used, measured |
| --- | --- |
| device pitch inside a column | 1.5–2.0 units (pins at ±0.1875, so <1.0 overlaps) |
| row pitch between a device and its neighbour | 2.0 units |
| trunk lane separation in one channel | 0.3 units (0.25 collides with pins) |
| stub length from pin to trunk | ≥0.3 units |

Widen before you shrink: an empty channel costs nothing, a short can cost a rebuild.

## 3. Orientation and the pin footprint

`R0` for both `nmos2v` and `pmos2v`: gate on the **left**, drain/source on the right. That means a column's inputs
arrive from the left and its outputs leave to the right — do not mirror a device to "make the drawing nicer",
because every pin coordinate changes with the orientation.

Pin offsets per master are tabulated in [pin-geometry.md](pin-geometry.md). The three that matter for placement:

- `G = (x − 0.25, y)` — **not** `(x, y)`;
- `D/S = (x + 0.25, y ± 0.1875)`, the sign differs between NMOS and PMOS;
- passives: `PLUS = (x, y)`, `MINUS = (x, y − 0.375)`.

## 4. Reserve the label space

`label_term` draws a stub and a text label **0.25–0.33 away from the pin center** (measured: gate labels at
`x−0.33`, drain labels at `y+0.27`, source labels at `y−0.29`). If two devices sit closer than ~0.6 units their
labels overlap and later reads become ambiguous. Labels are also how you recover coordinates when
`instTerm~>bBox` returns nil — see [pin-geometry.md](pin-geometry.md).

## 5. Order of operations

1. Draw the column skeleton on paper: which devices, which column, what y.
2. Assign each net to a channel lane, and note where its trunk runs.
3. `place` all devices, `set_param` each, `save`.
4. Only then wire — one net at a time, checking after each (see [verification.md](verification.md)).

Steps 1–2 are cheap and reversible; step 3 onwards is not.