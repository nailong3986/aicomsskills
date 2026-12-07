---
name: layout
description: Decide the schematic's geometry before drawing — functional columns, channel assignment, device orientation and spacing, then placement and real wires with a check after every net. Use when a schematic renders as a tangle, when check reports shorted or floating nets, when a pin's coordinates don't match what you assumed, or before placing devices in a DUT that must pass `check → (0 0)`.
---

# Layout

Placement and routing are a **separate decision from connectivity**. The topology (what connects to what) is
settled in `optimizer`; this group decides where every device sits and which channel every net runs in — before
the first `place`, because a wrong guess costs a rebuild (wires cannot be deleted one by one).

## Three rules

**R1 — Plan the channels before the devices.** Group devices into functional columns (input pair, mirror/load,
second stage, compensation, switches). Widen the spacing until each column has an empty channel beside it. A
device dropped first and routed later is the failure mode this group exists to prevent.

**R2 — One channel per net, one stub per pin.** A net's trunk lives in its own x (or y) lane; every pin joins it
with a short stub at that pin's own y. Do **not** route a second net through the same lane, and do not end a stub
on another wire of the same net — Virtuoso refuses same-net T junctions.

**R3 — Real wires for local nets; stubs+labels only for globals.** `vdd!`/`gnd!` may be label-connected. Any
local net that carries signal must be a drawn wire, because a label hides an open you cannot see.

## Task → reference

| You are about to… | Read |
| --- | --- |
| choose columns, spacing, orientation, grid | [placement.md](references/placement.md) |
| run trunks and stubs, avoid crossings and refusals | [routing.md](references/routing.md) |
| find a pin's true coordinates, match symbol terminals | [pin-geometry.md](references/pin-geometry.md) |
| drive `check` to `(0 0)` and prove the netlist | [verification.md](references/verification.md) |
| look up a symptom we already paid for | [gotchas.md](references/gotchas.md) |

## Delivery gate

`schematic check` must return **`(0 0)`** — zero errors *and* zero warnings — before `save` and
`netlist --recreate`. The regenerated netlist is the oracle: its device lines must match the circuit you meant
(net names and terminal order included), not merely its device count.