# Verification — driving `check` to `(0 0)` and proving the netlist

## 1. The loop

```bash
vcli rpc call --method schematic.check  --params '{}'     # read the count: (errors warnings)
vcli rpc call --method schematic.save   --params '{}'
vcli sim netlist --lib <lib> --cell <cell>                # the oracle
```

`check` returns a pair, e.g. `"(0 6)"` = 0 errors, 6 warnings — **that is not a pass** for delivery (warnings are
floating nets and unconnected pins). Target is `(0 0)`.

Details of each error live in the CIW log, not in the RPC reply:

```bash
grep -E 'shorted|Floating|floating|Error:' ~/CDS.log | tail -20
```

## 2. One net at a time

Add a net → `check` → read → if clean keep, if not **stop**. The measured failure mode of batching:

| batch | check |
| --- | --- |
| baseline (labels only + 6 verified wires) | `(0 6)` |
| + 4 hand-computed wires (`tailp`, `o1p`, `o1n` diagonals) | **`(6 0)`** |
| patched in place | `(7 0)` |

So the loop is per-net, and recovery is a fresh cell (see [routing.md](routing.md) §3).

## 3. The netlist is the real judge of the drawing

A clean `check` proves the drawing is self-consistent; the netlist proves it is the circuit you meant. Compare
**device lines**, not counts:

```bash
vcli sim netlist --lib booklib --cell <dut>
grep -E '^(M|C|R|E)[A-Za-z0-9]' ~/simulation/<dut>/spectre/schematic/netlist/input.scs | sort
# vs. the reference .scs you are reproducing, sorted the same way
```

Measured example (mode-3 SC amplifier): 53 device lines identical to the hand-written netlist, including
`M7 (outn o1n vdd! vdd!) pch l=1u w=544u`. That is the equivalence evidence a report should quote.

`netlist` also **drops analyses** (no `dcOp`, `tran1`, `ac`): append them (and the stimuli that belong in the TB)
before running Spectre, and strip hierarchical saves referencing an instance that no longer exists.

## 4. What "done" means for this group

| Gate | Requirement |
| --- | --- |
| drawing | `schematic check` → `(0 0)` |
| netlist | device lines match the intended circuit (names, terminals, sizes) |
| simulation | Spectre exits 0 **and** the DC operating point / polarity gate are sane |
| delivery | the 7-corner table exists for this exact version |

A drawing that looks right and netlists wrong is the failure mode this gate exists to catch.