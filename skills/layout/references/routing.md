# Routing — trunks, stubs, and what Virtuoso refuses

## 1. The safe pattern

For a net with pins in several columns:

```
trunk   : one straight run in a lane of its own (constant x, or constant y)
stub    : pin → turn → trunk, each stub at that pin's own y (or x)
```

Two wires per net is normal: one trunk, then one stub per pin. That keeps every junction a **T on the trunk** and
never a T on another stub.

## 2. What is actually fatal

| Symptom | Cause | Fix |
| --- | --- | --- |
| `create_wire: schCreateWire failed for net X` (no detail) | the path collides with an existing wire of another net, or ends on one of the same net (T-on-stub) | move the lane 0.3 away; or split into trunk + separate stubs |
| `Net "a" shorted to net "b"` in `check` | a stub crosses another net's trunk, or an endpoint landed on a foreign pin | re-lane; never "nudge and retry" more than twice — rebuild the cell instead |
| `dot on cross over` warning | two trunks cross with a junction dot | separate the lanes; a crossing must be avoided, not documented |
| `Pin "G" on instance "X": floating` | the wire went to `(x, y)` instead of the true gate `(x − 0.25, y)` | use the offsets in [pin-geometry.md](pin-geometry.md) |

## 3. Wires cannot be deleted one at a time

`cell.delete_view` is refused unless the library is in `VB_DELETE_ALLOW_LIBS`; arbitrary wire deletion has no
stable RPC. Consequences, learned the hard way:

- a wrong wire **stays**, and the next wire of that net will collide with it;
- patching a dirty cell accumulates errors (`(0 6)` → `(7 0)` in one session);
- the only reliable rollback is **a fresh cell**: re-place, re-label, then wire the verified set only.

So: wire incrementally *only* into a cell whose check is currently clean, and prefer abandoning a cell over
retrying inside it.

## 4. Order inside one net

1. Draw the **trunk** first (a single straight segment in the reserved lane).
2. Then each **stub**, one call per pin.
3. `check` after the trunk and after every 2–3 stubs; on the first `shorted` line, stop and re-lane.

## 5. When a stub must move

Recover the pin with `label_term` (it snaps to the true center), read the label position, and route from the
**label center** — that point is already on the net. The offset between label and pin is in
[pin-geometry.md](pin-geometry.md).

## 6. What labels may and may not do

- `vdd!` / `gnd!`: label-only is acceptable, and on a 50-device DUT it is the only practical form for the ground
  mesh.
- signal nets: a label preserves **connectivity** but hides an open. The netlist will be correct while the drawing
  lies. Draw the wire; use the label only as the fallback when a lane collision cannot be resolved.
- every labeled-as-wire fallback must be listed in the delivery note, so the reviewer knows which connections are
  label-carried rather than drawn.