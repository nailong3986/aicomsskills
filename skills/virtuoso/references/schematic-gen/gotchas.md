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
- **Negative numbers must use the `=` form.** `vcli schematic place --x -3.0` is rejected (`unexpected
  argument '-3'`) because the value is parsed as an option; same for `set-param --value -10u`. Always write
  `--x=-3.0` / `--value=-10u`. Silent-failure variant: with stderr redirected, a whole row of `place`
  calls looks successful while the cellview stays empty — check `schematic list-instances` instead of trusting
  exit codes.
- **analogLib terminals: read them from symbol.oa, not from SKILL.** In IC617 the bridge returns
  `inst~>instTerms` objects but every property access (`t~>name`, `t~>bBox`) errors, and `label-term`
  only says "master has no terminal X". Fast oracle:
  `strings /<master>/symbol.oa | grep -xE "[A-Za-z][A-Za-z0-9_]{0,11}" | sort -u` where
  `AL=/home/EDA_TOOLS/Cadence/IC617/tools/dfII/etc/cdslib/artist/analogLib`. Result here: vcvs/vccs/switch/
  cap/res/vpulse/vsin/vdc/idc all have **only PLUS and MINUS**; there is **no four-terminal ideal opamp**
  in this analogLib — model the ideal stage in Spectre netlist mode instead.
- **place fails silently — count instances, don't trust exit codes.** Building a two-device cell, the first
  `place` (MN) failed while `check` still reported 4 errors and `netlist` still returned success; the
  subcircuit simply contained one transistor. After every placement batch, assert
  `schematic list-instances | count == expected` (devices + pins). In this session a TG needed 6 entries
  (2 MOS + 4 pins); 5 exposed the dropped device.
- **A wire that crosses a bulk pin shorts the net.** `Net "IN" shorted to net "gnd!"` came from an IN wire
  running vertically through both transistors' `B` pins. Route the shared node around the bulks (IN over the
  top, OUT under the bottom) and the check goes back to `(0 0)`.
- **Do not measure a switch's Ron with an ideal current source.** A switch in series with an ideal
  current source is a multi-solution structure: Spectre can settle on "switch off, current supplied
  elsewhere". Measured on the same TG: current-source method read 89 kΩ while a 0 V ammeter source read
  341 Ω (260× apart). Use a 0 V voltage source as the ammeter and sweep the input instead, plus a 1 GΩ
  bleed resistor so the off-state node is not floating.
- **Measuring a switch's Ron: three methods, only one is right.** (1) An ideal current source in series with
  the switch is a multi-root circuit — Spectre settled on "switch off" and reported 89 kΩ where the true Ron
  was ~340 Ω. (2) Clamping the output to 0 V with an ammeter fixes the root but changes the bias: an NMOS then
  sees `Vgs = VDD` regardless of input level, so the Ron-vs-Vin curve is physically meaningless. (3) Correct:
  keep the 10 µA source, add a **1 MΩ resistor from the switch output back to its input** (kills the
  off-state root, negligible loading since Ron ≪ 1 MΩ), and compute `Ron = (V(in) − V(out)) / I`. With that
  method the textbook behaviour reproduces cleanly: NMOS 60 Ω→56 kΩ, PMOS 86 Ω→36 kΩ, CMOS TG 57–124 Ω flat.
  Always sanity-check the *clk level* too — one run silently used 0.9 V and the TG curve collapsed onto the
  PMOS curve alone.
- **Gate and body pins of 
mos2v/pmos2v sit on the SAME horizontal line** (gate at the instance
  origin, body at +0.25 in x). A bias wire drawn horizontally to the right from the gate will land on the
  body instead: the netlist then shows e.g. `M7 (mp net23 vdd! VBP) pch` - the gate is a floating internal
  net and the bias is on the bulk, so the device ignores the bias entirely (symptom: sweeping the bias
  voltage changes the operating point by ~1 mV). Always route gate nets to the **left** (away from the body)
  and verify the netlist shows the gate, not the fourth node, carrying the bias net:
  `M7 (mp VBP vdd! vdd!)`.
- **One cellview per script invocation.** Editing the DUT, saving, then opening the TESTBENCH and editing it in the
  same script silently misfires: the second group of set-param calls can land on the wrong cellview, and
  sim netlist returns createNetlist returned nil while the netlist FILE on disk stays the previous one. The
  symptom is a whole sweep returning identical numbers (6 grid points, same gain/GBW/power). After every netlist,
  verify freshness: stat -c %y the netlist file, or grep the key parameter line (e.g. IREF (...) isource dc=160u)
  and confirm it reflects what you just set. Split cross-cell edits into separate script runs.

## 层次化重建实测事实（2026-12-08，模式③ 全真实器件 SC 放大级）

1. **`symbol.generate` 的判据是端子数**：既有 `symbol` 视图存在时它只写部分端子（实测 6/14）并仍报
   `success`；在**没有** symbol 视图的新 cell 上复制 schematic 再生成，才能写全 14 个。
2. **`vcvs` 端子语义是 `(out+ out- in+ in-)`**。把理想误差放大器画成子电路（4 个自定义 ipin +
   1 枚 `analogLib/vcvs`），引脚顺序由自己定义，可彻底避开端子顺序歧义。
3. **电平移位源极性**：`V1 (OUTP nx) dc=0.44` 会让 `OUTP = nx − 0.44`；画反了会把共模环从
   负反馈变成正反馈。症状是"静态点偏高、闭环打满轨"，而此时器件值全对。
4. **大小写分裂是系统性风险**：`VBPT`/`VBNL`/`VBN2` 三处内部网与端口不一致，会让三个电流源
   栅极同时悬空。改名后判据是网表里大写计数归零。
5. **OSSHNL-109**：`createNetlist returned nil` 且两侧 `schCheck` 都是 0 错误时，先看网表文件
   时间戳是否更新；解法是每次都 `schCheck(cv)` 再 `dbSave(cv)`，`dbSave` 自身不更新抽取戳。
6. **端子坐标必须显式打开 master 视图**：用 `inst~>master~>terminals`（惰性对象）取
   `pin~>figs~>bBox` 恒为 nil；`dbOpenCellViewByType(lib cell "symbol" "" "r")` 打开后再取才有值。
