# Gotchas — incidents already paid for

Each entry is a real failure from a live build, with the fix that worked. Keep the shape: symptom → cause → fix.

## G1. The drawing is a field of dots at fit view

- **Symptom**: 51 devices placed, `Navigator` shows 51 instances, the canvas shows dots; nothing is readable.
- **Cause**: coordinates were given in grid steps (x=40) while `schematic.place` takes **user units** — the drawing
  spans 20× the intended width.
- **Fix**: integer user units (`x=2, y=9`); re-place rather than zoom.

## G2. A wire that "should" join the gate leaves the pin floating

- **Symptom**: `Warning: Pin "G" on instance "MP5": floating input/output`, then a `shorted` error.
- **Cause**: the gate is at `(x − 0.25, y)`; the wire was drawn to `(x, y)` and passed into the body.
- **Fix**: offsets in [pin-geometry.md](pin-geometry.md); verify one device before wiring twenty.

## G3. `Net "d1p" shorted to net "gnd!"`

- **Symptom**: a diode-stack net shorted to ground after adding its last leg.
- **Cause**: the leg's final segment ran through `MD2.B`, the bulk pin, which sits at `(x + 0.6, y)`.
- **Fix**: route the last leg on the **far side** of the bulk pin, or leave that net label-carried and say so.

## G4. Ports placed on terminals short two nets

- **Symptom**: `Terminal 'outp' shorted to terminal 'outn'`.
- **Cause**: DUT pins were created at coordinates that coincided with `M8.G` / `M9.G`, tying both outputs to
  `VBN2`.
- **Fix**: put pins **outside** the device field (`x = −3`, `x = 53`), never on a terminal coordinate.

## G5. Same-net second wire refused

- **Symptom**: `schCreateWire failed for net outp` with no detail, while the first wire of that net succeeded.
- **Cause**: the new stub would end on an existing wire of the same net (T-on-stub), which Virtuoso rejects.
- **Fix**: draw the **trunk** first, then stubs that each land on the trunk; never stub-to-stub.

## G6. Everything is fine, then one batch turns `(0 6)` into `(7 0)`

- **Cause**: patching a cell that already contains mis-laned wires — every retry adds colliding geometry.
- **Fix**: rebuild a fresh cell (`<cell>2`) and re-add only the nets that passed. Wires have no reliable per-wire
  delete.

## G7. The symbol has fewer terminals than the schematic has pins

- **Symptom**: TB instance can only reach 6 of 14 pins; clocks never driven; Spectre exits 0 with `out = 0`.
- **Cause**: `schematic.generate` reported 14 pins but wrote 6 terminals, and will not overwrite an existing
  symbol; deleting the view is refused outside `VB_DELETE_ALLOW_LIBS`.
- **Fix**: hand the symbol deletion to a human (`Design → Delete View`), regenerate, then assert
  `length(cv~>terminals)` equals the schematic's pin count **before** building the TB.