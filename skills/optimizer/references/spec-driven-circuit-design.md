# spec-driven-circuit-design

> Folded into the `optimizer` skill. Original standalone skill: `spec-driven-circuit-design`.

# Spec-Driven Circuit Design

Systematic flow: System Spec → Block Decomposition → Feasibility Check → Circuit Design → Verification

## Design Flow

```
┌─────────────────────────────────────────────────────┐
│ 1. CAPTURE: Define system-level specs               │
│    (gain, GBW, noise, power, area, ...)             │
├─────────────────────────────────────────────────────┤
│ 2. SANITY CHECK: Validate spec consistency          │
│    (contradictions? physically impossible?)          │
├─────────────────────────────────────────────────────┤
│ 3. DECOMPOSE: System → Block → Transistor specs     │
│    (budget allocation across stages)                 │
├─────────────────────────────────────────────────────┤
│ 4. FEASIBILITY: Check against process limits        │
│    (gm/Id lookup → can we meet each sub-spec?)      │
├─────────────────────────────────────────────────────┤
│ 5. SIZE: gm/Id design per transistor                │
│    (W/L, bias conditions)                            │
├─────────────────────────────────────────────────────┤
│ 6. VERIFY: Simulate and compare to spec             │
│    (AC, tran, DC, noise, PVT)                        │
├─────────────────────────────────────────────────────┤
│ 7. ITERATE: Adjust specs or design if needed        │
│    (relax conflicting specs, re-size)                │
└─────────────────────────────────────────────────────┘
```

## 1. Spec Capture Template

```json
{
  "project": "LDO_error_amp",
  "system_spec": {
    "function": "Error amplifier for 1.2V LDO",
    "topology": null,
    "process": "smic13mmrf",
    "vdd": 3.3,
    "temperature_range": [-40, 125]
  },
  "performance_spec": {
    "gain_db":           {"min": 70,   "target": 80,   "unit": "dB"},
    "gbw_mhz":           {"min": 5,    "target": 10,   "unit": "MHz"},
    "phase_margin_deg":  {"min": 55,   "target": 65,   "unit": "°"},
    "cl_pf":             {"nom": 10,                   "unit": "pF"},
    "cmrr_db":           {"min": 60,                   "unit": "dB"},
    "psrr_db":           {"min": 60,                   "unit": "dB"},
    "slew_rate_Vus":     {"min": 5,                    "unit": "V/µs"},
    "noise_uVrms":       {"max": 50,                   "unit": "µV_rms", "bw": "10Hz-100kHz"},
    "input_offset_mV":   {"max": 5,                    "unit": "mV"},
    "power_uW":          {"max": 200,                  "unit": "µW"},
    "output_swing_V":    {"min": 0.2, "max": 3.1,     "unit": "V"},
    "input_cm_range_V":  {"min": 0.5, "max": 2.5,     "unit": "V"},
    "area_um2":          {"max": 5000,                 "unit": "µm²"}
  },
  "constraints": {
    "supply_current_budget_uA": 60,
    "num_stages": null,
    "compensation": null,
    "notes": "Must drive 10pF capacitive load from LDO pass device gate"
  }
}
```

## 2. Spec Sanity Check

Before designing, validate that specs don't conflict:

### Fundamental Tradeoffs

```
CHECK 1: Gain × Bandwidth
  Single-stage max: gain ≈ gm/gds, fT ≈ gm/(2πCgs)
  → gain × BW ≈ fT/A_v_per_stage
  Rule: If gain_db > 50 AND gbw > 100MHz → need multi-stage
  
CHECK 2: Slew Rate vs Power
  SR = I_tail / CL
  → I_min = SR × CL = 5V/µs × 10pF = 50µA
  → P_min = VDD × I_min = 3.3V × 50µA = 165µW
  Spec says P_max = 200µW → feasible (35µW margin) ✓
  
CHECK 3: Noise vs Power
  Vn² ≈ (16kT)/(3·gm) over BW
  → gm_min for noise = 16kT·BW / (3·Vn²)
  → requires minimum current budget

CHECK 4: Gain vs Output Swing
  High gain → cascode → less swing
  If output_swing > VDD - 4×Vov → cannot use simple cascode
  
CHECK 5: CMRR vs Input Range
  Rail-to-rail input → NMOS + PMOS pair → CMRR harder
  Folded-cascode → better CMRR but limited input range

CHECK 6: Speed vs Area
  Large W for speed → more area
  Area_max = 5000µm² → limits total W
```

### Topology-Aware Power Calculation

```
Telescopic OTA:
  I_total = I_tail
  Branches: 1 (tail → diff pair → cascode load)

Folded-Cascode OTA:
  I_total = I_tail + 2 × I_fold
  = 2×Id_input + 2×I_fold
  Typically I_fold ≈ 1.2 × Id_input
  → I_total ≈ 4.4 × Id_input

Two-Stage Miller:
  I_total = I_tail_1 + I_stage2
  = 2×Id_input + Id_output
  Typically Id_output ≈ 3-5 × Id_input (for PM)

Three-Stage:
  I_total = I_1 + I_2 + I_3 + bias
```

Use `virtuoso design size` to compute per-transistor sizing:
```bash
virtuoso design size --gmid 14 --l 500e-9 --gm <gm_req> --pdk <pdk>
```

### Automated Feasibility via Virtuoso-CLI

```bash
# Quick feasibility: check if gm/gain/fT limits support the spec
# Using process lookup table

# 1. What gain can L=500n achieve?
virtuoso skill exec 'desVar("L" 500e-9) desVar("VGS" 0.5)' 
virtuoso sim run --analysis dc --param saveOppoint=t --timeout 60
virtuoso sim measure --analysis dcOp \
  --expr 'value(getData("/NM0:gm" ?result "dcOpInfo"))' \
  --expr 'value(getData("/NM0:gds" ?result "dcOpInfo"))'
# → single-stage gain = gm/gds ≈ 140 → 43dB
# → need 2 stages for 70dB (43+43 > 70 ✓)

# 2. What fT at this bias point?
virtuoso sim measure --analysis dcOp \
  --expr 'value(getData("/NM0:cgs" ?result "dcOpInfo"))'
# → fT = gm/(2π·Cgs) → check if > GBW requirement
```

## 3. Spec Decomposition

### Two-Stage Miller OTA Example

```
System Spec:  Gain=70dB, GBW=10MHz, CL=10pF, PM=60°
─────────────────────────────────────────────────────

Stage 1 (Diff Input + Cascode Load):
  ├── gain₁ ≥ 35dB (45 V/V)
  ├── gm₁ = 2π × GBW × Cc ≈ 2π × 10M × 3p = 188µS
  ├── Input pair: gm/Id=12-15, L=500n (noise + gain)
  ├── Load mirror: gm/Id=6-8, L=500n (low noise)
  └── Tail source: I_tail = 2 × Id_input

Stage 2 (Common Source):
  ├── gain₂ ≥ 35dB (45 V/V)  
  ├── gm₂ = 2π × GBW × CL = 2π × 10M × 10p = 628µS
  │   (for PM: gm₂ > 2.2 × gm₁ × CL/Cc)
  ├── Output device: gm/Id=8-10, L=300n (speed)
  └── Bias load: gm/Id=6, L=1µm (gain)

Compensation:
  ├── Cc = 0.22 × CL = 2.2pF (rule of thumb)
  │   Or: Cc > gm₁/(2π × GBW) to set dominant pole
  ├── Rz = 1/gm₂ (zero cancellation)
  └── PM ≈ 90° - arctan(GBW/fp₂) 
      fp₂ = gm₂/CL → check PM > 60°

Current Budget:
  ├── Stage 1: I_tail = 2 × 15.7µA = 31.4µA
  ├── Stage 2: I₂ = gm₂/(gm/Id₂) = 628/10 = 62.8µA
  ├── Bias: ~5µA
  └── Total: ~100µA → P = 3.3V × 100µA = 330µW
      ⚠ Exceeds 200µW budget!

→ DECISION: Relax GBW to 5MHz or increase power budget
```

### Decomposition Rules

| System Spec | Decomposition Rule |
|-------------|-------------------|
| Total Gain | Distribute across stages: A_total = A₁ × A₂ × ... |
| GBW | Sets gm₁ via Cc (Miller) or CL (single-stage) |
| Phase Margin | Determines Cc/Rz and gm₂/gm₁ ratio |
| Slew Rate | SR = I_tail/Cc (differential) or I/CL (output) |
| Noise | Input pair dominates → size gm₁, W₁ |
| CMRR | Tail source output impedance + matching |
| PSRR | Cascode + bias rejection ratio |
| Power | Sum of all branch currents × VDD |
| Swing | Limits Vov → constrains gm/Id range |
| Area | Sum of all W×L → constrains W choices |

## 4. Feasibility Matrix

After decomposition, build a feasibility matrix:

```
Transistor  Role          gm/Id  L      W      Id      Vov    OK?
──────────────────────────────────────────────────────────────────
M1,M2       input_pair    14     500n   2.7µm  13.5µA  92mV   ✓
M3,M4       active_load   7      500n   1.2µm  13.5µA  242mV  ✓
M5          tail_source   6      1µm    2.0µm  27µA    280mV  ✓
M6          output_gm     10     300n   6.0µm  50µA    160mV  ✓
M7          output_load   6      1µm    3.0µm  50µA    280mV  ✓
──────────────────────────────────────────────────────────────────
Total area: 2×(2.7×0.5) + 2×(1.2×0.5) + (2×1) + (6×0.3) + (3×1)
          = 2.7 + 1.2 + 2.0 + 1.8 + 3.0 = 10.7 µm²  ✓ (<5000)
Total Id:   27 + 50 + 5 = 82µA → P = 271µW  ⚠ (>200µW)
```

## 5. Simulation Verification Plan

```bash
# 1. DC: Operating point check
virtuoso sim setup --lib myLib --cell myOTA_TB
virtuoso sim run --analysis dc --param saveOppoint=t
virtuoso sim measure --analysis dcOp \
  --expr 'value(VDC("/OUT"))' \
  --expr 'value(IDC("/M1/D"))'

# 2. AC: Gain & bandwidth
virtuoso sim run --analysis ac --start 1 --stop 1e10 --dec 20
virtuoso sim measure --analysis ac \
  --expr 'dB20(value(VF("/OUT") 1))'               # DC gain
  --expr 'cross(dB20(VF("/OUT")) 0 1 "falling")'   # GBW
  --expr 'value(phase(VF("/OUT")) <ugb>) + 180'     # PM

# 3. Transient: Slew rate & settling
virtuoso sim run --analysis tran --stop 20u
virtuoso sim measure --analysis tran \
  --expr 'ymax(VT("/OUT"))' \
  --expr 'slewRate(VT("/OUT"))'

# 4. Noise
virtuoso sim run --analysis noise --start 10 --stop 100e3 --dec 20
# integrated noise = sqrt(integral of Sn(f))

# 5. PVT corners
virtuoso sim corner --file corners.json
```

## 6. Spec Iteration Decision Tree

```
Simulation vs Spec comparison:
  
IF gain < spec:
  → Increase L (more gain per stage)
  → Add cascode (doubles gain per stage)
  → Add another stage
  
IF GBW < spec:
  → Increase gm₁ (more current or lower gm/Id)
  → Reduce Cc (but check PM)
  → Reduce parasitic capacitance (smaller L)
  
IF PM < spec:
  → Increase Cc (slower but more stable)
  → Increase gm₂/gm₁ ratio
  → Add Rz nulling resistor
  
IF SR < spec:
  → Increase tail current
  → Reduce Cc
  
IF noise > spec:
  → Increase gm₁ (larger W₁ or more current)
  → Increase L₁ (less 1/f noise)
  → Choose PMOS input pair (less 1/f)
  
IF power > spec:
  → Reduce GBW target (relax speed)
  → Use subthreshold (higher gm/Id)
  → Reduce number of branches
  
IF area > spec:
  → Reduce W (accept lower gm/Id)
  → Use minimum L where possible
  → Share bias structures
  
IF multiple specs conflict:
  → Present tradeoff to user with quantified options
  → "Relaxing GBW from 10MHz to 5MHz saves 40µW and 5µm²"
```

## Spec Templates for Common Circuits

### LDO Error Amplifier
```
Gain: 60-80dB | GBW: 1-10MHz | PM: >60° | CL: 5-50pF
PSRR: >50dB | Noise: <50µV | Power: <100µW
Key: High PSRR, moderate speed, drives pass device gate
```

### ADC Front-End (SHA)
```
Gain: >60dB | GBW: >100MHz | Settling: <ns | SR: >100V/µs
Noise: <100µV | Power: <mW | Linearity: >10-bit
Key: Speed and linearity dominate, power secondary
```

### Sensor Readout (Instrumentation)
```
Gain: 40-60dB | GBW: 100kHz-1MHz | CMRR: >100dB
Noise: <1µV/√Hz | Power: <10µW | Offset: <10µV
Key: Ultra-low noise, high CMRR, low power
```

### Comparator
```
Propagation delay: <ns | Sensitivity: <mV | Power: <µW
Metastability: recovery <1ns | Kickback: <mV
Key: Speed and sensitivity, not linear gain
```
## Common-mode feedback: the sign convention decides everything

For a differential stage whose load is a **PMOS current source** (source at VDD, drain at the outputs), the CMFB
error amplifier must be **non-inverting** with respect to the sensed common mode: when Vcm rises you need *less*
PMOS current, which means a *higher* gate voltage, so the error amp is

    E (vctrl 0 cms vref) vcvs gain=+20

and the PMOS gates are driven from ``vctrl``. Flip that sign and the loop becomes positive feedback - the outputs
sit on a rail. Measured on the same stage: 1.552 V output CM with the loop open (gate fixed at 0.9 V) vs 0.947 V
with the loop closed around a 0.9 V reference.

The same "which input is inverting" question bit the switched-capacitor integration (B12). Settle it with a DC
sweep before closing any loop: sweep the input around Vcm and look at the output slope - a falling slope means
that input is the INVERTING one.

## CMFB tracking error is set by the error-amplifier gain

With error-amp gain A_e the residual common-mode error is roughly Vref/A_e. Measured: +47 mV at A_e = 20 while
Vcm tracked Vref with slope 1.000 from 0.60 V to 1.20 V. Raising A_e to 200 brings the offset to about 5 mV.
Note the output CM was **independent of the input CM** (0.7 / 0.9 / 1.1 V gave the same result) - it is set by
the load, which is exactly why CMFB is mandatory for any differential stage with a current-source load.
## Replacing a fixed bias with a diode + mirror: size by equal Vsg

When an ideal bias voltage has to become a real bias network, match the diode's gate-source voltage to the device
it feeds rather than guessing a width:

    Vov = sqrt(2 * Id / (mu*Cox * W/L))          for both devices
    (W/L)_diode = (W/L)_main * (I_ref / I_main)  gives the same Vsg only when Vov is equal

Worked example (0.18 um, PMOS): M7 is 180u/2u at 700 uA -> Vov = 0.455 V, Vsg = 0.95 V. The diode carries the
40 uA reference, so W/L = 2*40u / (75u * 0.455^2) = 5.1, i.e. W ~ 10 um. A width sweep showed the real optimum at
8 um (43 dB at 4u, 48 dB at 6u, 82.8 dB at 8u, 44.8 dB at 10u) - square law overestimates by ~25 % in moderate
inversion, so always sweep +/-2 steps around the calculated value.

Effect measured on the two-stage opamp: replacing the fixed VBP with the self-generated one kept the tt gain
(83.2 -> 82.8 dB) and halved the supply-corner output drift (span 1.22 V -> 0.80 V). The residual drift came from
the two cascode gate biases that were still ideal - a reminder that *every* bias pin has to come from the network,
not just the dominant one.
## A diode + mirror bias with a fixed reference current is NOT temperature-flat

Replacing an ideal bias with a diode plus a mirror fixes the *supply* sensitivity (measured: output span across
VDD +/-10 % went from 1.22 V to 0.80 V, tt gain unchanged at 82.8 dB) but it does **not** fix temperature: with a
40 uA ideal reference the PMOS diode's Vsg drifts with temperature, the operating point walks from 0.28 V at
-40 C to 1.32 V at 125 C and the devices leave saturation (gain 82.8 dB -> 43-48 dB). Seven-corner table:

| corner | Vout | gain |
|---|---|---|
| tt/27/1.8 | 0.678 V | 82.8 dB |
| tt/-40/1.8 | 0.279 V | 45.5 dB |
| tt/125/1.8 | 1.322 V | 43.4 dB |
| ss/-40/1.62 | 1.430 V | 47.9 dB |
| ss/125/1.62 | 1.322 V | 41.6 dB |
| ff/-40/1.98 | 0.217 V | 32.2 dB |
| ff/125/1.98 | 1.261 V | 46.5 dB |

A bias that is flat over both PVT axes needs a **ratio-based (beta-multiplier) or PTAT reference** so that the
Vsg drift cancels; a fixed-current diode only sets the bias at one temperature.
## A beta-multiplier reference has a zero-current solution - it needs a real startup path

Building a ratio-based (beta-multiplier) reference to replace a fixed current source looks like four devices plus a
resistor, but DC analysis happily converges on the **degenerate zero-current state**: every mirror carries 0 A and
all node voltages settle without violating a single equation. Two symptoms:

1. The bias chain reports a few hundred uA of leakage and the amplifier output sits at 0 V while spectre logs
   ``0 errors``;
2. Adding a weak 1 Mohm starter from VDD to the mirror node (about 1.8 uA) does **not** necessarily push the loop
   out of that state - the mirror current has to exceed the starter current for the loop to latch on.

Correct approach, in this order:

- verify the reference **standalone but with a proper load** - a resistor (say 10 kohm to VDD) or a diode, NOT a
  0 V ideal source. A 0 V source clamps the output transistor's Vds to zero so the mirror cannot deliver any
  current at all (measured: ``VS:p = 0`` while the internal nodes looked perfectly healthy at 0.88/0.27/0.14 V);
- only then wire it into the bias chain, and add a **startup transistor** (gate at VDD, drain at the mirror output)
  rather than a resistor, so the injected current shuts off once the loop is running.
## gm/Id look-up tables in Spectre netlist mode (no Ocean needed)

Spectre accepts device operating-point parameters directly in the save statement:

    save M1:ids M1:gm M1:gds M1:vth M1:vgs M1:vds M1:cgs M1:cdd M1:gmoverid

They land in the sweep file as `"M1:gm" "S" 1.52e-03 PROP(...)`, one block per swept point, so a lookup table
needs nothing more than a single-transistor DC sweep per L. Measured tsmc18rf (W = 10 um, VDS = 0.9 V, tt, 27 C):

| L | gm/Id | Vov | Id/W | self gain | fT |
|---|---|---|---|---|---|
| 0.18 um | 7.6 | 0.167 V | 46.8 uA/um | 36 | 24.4 GHz |
| 0.5 um | 8.1 | 0.194 V | 17.4 uA/um | 147 | 5.4 GHz |
| 1 um | 8.2 | 0.198 V | 9.6 uA/um | 244 | 1.9 GHz |
| 2 um | 8.3 | 0.200 V | 4.6 uA/um | 422 | 0.52 GHz |

PMOS is far weaker: at L = 0.5 um and gm/Id 7.8 the fT is only 0.98 GHz and Id/W 3.49 uA/um.

**This table explains a whole class of "GBW won't budge" problems**: an opamp whose mirror load and cascodes sit at
L = 2 um carries signal current through devices with fT of a few hundred MHz, so GBW cannot exceed that no matter how
Cc is tuned. Rebuilding the same topology with the L = 0.5 um group moved GBW from 110 MHz to 290 MHz (x2.65) and
cost 24 dB of gain - exactly the trade the table predicts.

## The second stage must be sized from the FIRST stage's actual output level

Step 5 of the gm/Id flow gives W from the design Vov, but the second-stage device sees `Vgs = Vout1` from the first
stage, which is set by the mirror load (about 1.1 V here), not by the assumed overdrive. Sizing M6 for Vov = 0.19 V
while its real Vgs implies Vov = 0.63 V gave a 7x current mismatch (16.8 mA vs 2.36 mA) and a rail-stuck output.
Always re-derive the second stage from the simulated `Vout1`: W = 2*Id / (muCox*(W/L scale)*Vov_real^2).
## A bias network fixes the bias nodes, not the output common mode

Building the whole bias chain (one resistor + diode + mirrors) replacing every ideal source is worth doing - measured,
the reference node stayed within +/-3.2 % over seven corners and the PMOS bias tracked the supply as VDD - Vsg. But
the amplifier output still drifted 0.22-1.51 V across the same corners, because the second stage's gate is the first
stage's output level, which is set by the mirror load's Vsg and therefore does NOT scale with the PMOS bias.

Both biases are individually correct and the operating point still walks: the bias network sets the DC *currents*,
while the output CM has to be closed by common-mode feedback. That is exactly why the textbook puts 5.3.1 (bias) and
5.3.2 (CMFB) next to each other. Do not expect a supply-tracking bias to centre the output.

Also note: with the L = 0.5 um device group the intrinsic gain drops (147 vs 422 at L = 2 um), so the output is *more*
sensitive to current mismatch than the slow design was - the bandwidth-for-gain trade shows up as CM fragility.
## Passive switched-capacitor CMFB corrects but cannot set the CM exactly

A symmetric switched-capacitor CMFB built as sense caps plus a hold cap (charge dump, no amplifier) does move the
output common mode - measured CM 0.095 V -> 0.40 V while the control node walked 1.03 V -> 0.90 V - but it settles
with a fixed offset, here -497 mV. Two mechanisms cause it: the nominal resistor tying the control node back to the
bias network demands a standing error current (10 Mohm saturated the loop outright, 1 Gohm only reduced the offset),
and the gate capacitance of the driven load divides the injected charge.

The equilibrium of a passive dump is "zero net charge per cycle", which is NOT "CM = Vref" once any leakage path
exists. Making the control node a virtual ground - an amplifier between the sense network and the load gate - puts
the error at Vref/A_cmfb, exactly like a continuous-time resistive CMFB. That is what the textbook's symmetric-OTA
CMFB does, and it is the missing piece in this build.
## Measure the CM plant BEFORE tuning the CMFB loop

Before wrestling with an integrator's sign or its capacitor, sweep the controlled quantity against the control
voltage with an ideal source and look at the slope. On the two-stage fully differential build the CM-vs-Vctrl curve
was:

| Vctrl (V) | CM (V) |
|---|---|
| 0.70 | 1.467 |
| 0.75 | 1.368 |
| 0.80 | 0.827 |
| 0.85 | 0.557 |
| 0.90 | 0.411 |

i.e. the target CM = 0.9 V is reachable only in a ~10 mV window around Vctrl = 0.79 V, and the local plant gain is
**-10.8 V/V**. With an amplifier of gain ~50 the loop gain is ~540 before the integrator, so *any* integration
oscillates - the two polarities tried gave "runs away to -836 mV" and "limit cycle between the rails" respectively.
Enlarging the integration capacitor only slows the ring, it does not fix it.

Two lessons:

1. Budget the loop gain against the plant: a healthy CMFB needs |T| ~ 20-40 total. If the plant alone gives 10, the
   amplifier has almost no margin left.
2. If the plant is that steep, linearise it first - bring both devices of the output stage into saturation around
   the nominal CM (the steep region is where one of them sits in triode), or use a truly differential common-mode
   loop whose plant is inherently gentle. That is a sizing/topology decision, not a compensation tweak.
## Budget the CMFB loop gain against the measured plant, not against intuition

Three plant sweeps on the same differential stage (CM vs control voltage) gave:

| second stage | region | slope at CM = 0.9 V |
|---|---|---|
| 20 um | full range | -10.8 V/V |
| 20 um | saturated (CM 0.08-0.31 V only) | -1.16 V/V |
| 10 um (resized by current matching) | full range | -20.7 V/V |

The gentle region is never where you want the CM: with current-source loads the operating point *is* the crossing of
two current sources, so K_plant near the target is gm/gds-steep by construction. Resizing only moves the crossing.

Design rule: keep |T| = A_cmfb * K_plant at 20-40.
- K_plant 1-3 (resistive load, or a truly differential CM loop) -> an ordinary amplifier, A = 10-40;
- K_plant 10-20 (current-source load) -> A = 1-3, i.e. a buffer/attenuator, NOT a high-gain amp.

A 50x amplifier against K_plant = 20 gives T = 1000 and any integrator rings; that is exactly what the two failed
CMFB polarities showed. The passive dump version has A = 1 but its effective gain is diluted by the charge divider
Cs/(Cs+Chold) and by leakage, which is why it settled stably yet with a 0.5 V static error.
## A switched-capacitor CMFB sense cap must be switched on BOTH plates

Wiring the sense capacitor permanently from the output to the control node looks natural and is wrong: because the
output is a stiff source, the charge moved per cycle becomes Cs*(Vctrl - Vref) and the loop's equilibrium is
Vctrl = Vref, completely independent of the common mode. Measured with the outputs clamped by ideal sources:

| forced CM | Vctrl, cap tied to output | Vctrl, cap switched on both plates |
|---|---|---|
| 0.60 V | 0.9031 V | 0.6015 V |
| 0.90 V | 0.9031 V | 0.9031 V |
| 1.20 V | 0.9031 V | 1.2052 V |

So put one plate at Vref and switch the other: sample to outp/outn in phi1, dump to the control node in phi2. With
that fix the loop responds and, for a buffer gain of A ~ 5-7, the residual CM error fell from 497 mV (passive) to
**63.5 mV**; larger gains (10-20) made it worse again (ringing), exactly as the A*K_plant budget predicts.
## Realizing an ideal op-amp does not just cost gain - it introduces an input common-mode window

Moving a switched-capacitor amplifier from an ideal VCVS to a transistor-level op-amp kept the output common mode
regulated (SC-CMFB brought it to +64 mV) but the differential gain collapsed to zero. The internal nodes said why:
the op-amp input node, which is a *floating gate node* in an SC network, sat at -0.13 V in the amplifying phase and
0.72-0.77 V during the reset phase, while the NMOS input pair needs 0.7-1.2 V to conduct. The input pair was simply
off, so the first stage railed and no signal passed.

This is the essence of the ideal-to-real gap for SC circuits: an ideal op-amp has no input common-mode range, a real
one does, and the virtual-ground node of an SC network does not guarantee one. Widening the reset switch from 10u to
40u only moved the reset-phase value from 0.721 V to 0.774 V - the node is clamped by the C1/C2 divider, not by the
switch.

Fixes to try, in order: a high-value DC path from the op-amp input to Vcm (10 Mohm, time constant >> clock period),
or a genuine input-common-mode servo (sense the first-stage input CM and drive the tail), both without touching the
SC network itself.
## For SC virtual-ground nodes, the input pair polarity is a design variable

An SC amplifier's summing node is a floating gate node whose voltage is set by charge, and in this 0.18 um process it
swings LOW during the amplifying phase. With an NMOS input pair (Vth 0.49 V) the node measured -0.13 V in phi2 and
0.72-0.77 V in phi1 - the pair was off, the first stage railed and the differential gain was exactly zero.

Switching the first stage to a **PMOS input pair** (40u/0.5u, NMOS current-source loads) fixed it outright:

| input pair | node in phi1 | node in phi2 |
|---|---|---|
| NMOS | 0.72-0.77 V | -0.13 V (off) |
| PMOS | 0.900 V | 0.970 V (true virtual ground) |

So when an SC loop "has no differential gain" while its output common mode is fine, check the summing-node voltage
against the input pair's common-mode range before touching compensation. A 10 Mohm DC path to Vcm does not help -
it sets the average but not the instantaneous swing - and widening the reset switch from 10u to 40u moved the reset
value only 0.05 V.
## Verify the op-amp alone, in a closed loop, before wiring it into an SC network

Three rounds of chasing a "no differential gain" symptom inside the switched-capacitor loop were wasted because the
op-amp itself was never checked on its own. Two concrete traps found once that was done:

1. **An open-loop op-amp rails, so an open-loop DC+AC test tells you nothing.** Measure it as a unity-gain buffer
   (INN tied to the output); then the DC point and the AC gain are both meaningful.
2. **Headroom, computed before layout.** With Vcm = 0.9 V and a 1.8 V supply:
   - NMOS input pair: tail headroom = Vcm - (Vth + Vov_pair). At Vov = 0.19 V that is only 0.1 V, the tail device
     falls into triode and the pair is starved (measured tail node 0.10 V, Idd 0.5 mA). Widening the pair to push
     Vov to 0.14 V buys 0.26 V and the tail saturates;
   - PMOS input pair: the pair's source needs Vcm + Vsg = 0.9 + 0.9 = 1.8 V - the entire supply - so there is *no*
     room for a tail source at all (measured tail node 1.66 V, Vsd 0.14 V, first stage collapsed).

So an SC virtual-ground node swinging to ~0.16 V does suggest a PMOS pair, but at Vcm = 0.9 V in 1.8 V that topology
is infeasible. The lookup table gives the alternative directly: gm/Id >= 13 (Vov <= 0.15) for the input pair and
Vov <= 0.2 for the tail, then W follows from Id/W.
## Validating a fully-differential op-amp: neither an open-loop nor a single-ended buffer test works

- Open loop rails, so DC/AC say nothing.
- A single-ended unity-gain buffer is equally invalid: taking outp as the output and feeding it to INN leaves the
  loop only half closed. Derivation: INP -> Id(M1) up -> o1p down -> M6 off -> outp up (so outp is *non-inverting*
  w.r.t. INP); feeding outp to INN instead drives Id(M2) and moves **outn**, not outp. Measured: outp 0.163 V,
  outn 1.80 V, first stage railed, "gain" -181 dB.

The usable measurement is **differential feedback**: outp tied to INN and outn tied to INP (unity gain), with the
test signal injected differentially through two equal resistors into those same nodes. Only then does the loop close
around the differential pair and you can read both the DC operating point and the differential gain.

For a switched-capacitor amplifier the SC network itself supplies that differential feedback; a differential gain of
only 0.12-0.18 there means the op-amp's differential gain is short, not that the loop is mis-wired.
## Dump per-device ids/vgs/vds; a "currents match but the node sits at a rail" is an undefined CM

Two sizing attempts on a two-stage op-amp were both read the wrong way by hand calculations (Vov + body effect in
short-channel devices). The per-device dump settled it in one run:

``save X1.M1:ids X1.M1:vgs X1.M1:vds ...`` for every device, then read the operating region per transistor.

| attempt | input pair | mirror load | second stage |
|---|---|---|---|
| loads 57u, VBP 1.095 | 0.251 mA, vds **0.026** (triode) | 0.251 mA, saturated | **7.3 nA, off** |
| loads 550u, VBP 1.20 | 0.279 mA, vds **1.55** (saturated) | 0.279 mA, vds **-0.03** (triode) | 1.05 mA, vds 0.386 (triode) |

In both cases the *currents were perfectly matched* (0.251 = 0.251, 0.279 = 0.279) yet the stage was broken. Reason:
when a current-source load and the differential pair carry exactly equal currents, **the output node voltage is
free** - it drifts until one device hits the triode edge, which is exactly what the dumps show (o1 = 0.18 V then
1.77 V).

So "currents match" is not the criterion; the criterion is that every device is in saturation at a *defined* node
voltage. A differential stage needs common-mode feedback on **its own output as well** - not just on the amplifier
output. Realise the first-stage CMFB before touching the second stage's sizes.
## A first-stage CMFB is what finally biased the two-stage op-amp

Adding a continuous common-mode loop around the **first stage's** output (100 kOhm sense from o1p/o1n, error
amplifier driving the PMOS load gate, target 1.1 V) turned nine triode/off devices into nine saturated ones:

| device | before | after |
|---|---|---|
| input pair | vds 0.026 V (triode) or 1.55 V (loads in triode) | 0.866 V, saturated |
| mirror loads | -0.030 V (triode) | -0.651 V, saturated |
| tail | 0.157 V (triode) | 0.283 V, saturated |
| second stage | 7 nA (off) | 1.35 V, saturated |
| PMOS loads | -0.011 V (triode) | -0.451 V, saturated |

The op-amp then measured, in a differential closed loop (R2/R1 = 10k/10k, i.e. gain -1), a slope of **-0.974** on a
DC sweep of the differential input (+/-2 mV) - a 2.6 % error, implying about 38x (32 dB) open-loop gain. Note the
first-stage CMFB gain matters: with A1 = 30 the same circuit diverged (nodes ran to -37 V); A1 = 1 was stable.

So the build order is: bias every stage first (per-device dump), give **each** differential node its own common-mode
loop, and only then close the switched-capacitor signal loop.
## An error amplifier wired as A*(cm - ref) has no operating point - add the DC offset in series

Both common-mode loops in the fully-differential build were written as ``E (vbp 0 cmo1 ref1) vcvs gain=A``, i.e.
vbp = A*(cmo1 - ref1). That form has **zero output exactly where the loop should balance** (cmo1 = ref1), and 0 V on
the PMOS load gate means maximum current, so the loop can never find a consistent solution: the control node ran to
1.457 V, the buffer multiplied that to 3.6 V, the second-stage PMOS shut off and the outputs pinned at 0 V.

Fix: keep the error amp as a pure difference but put the nominal value back with a series source:

    E1  (vbpx 0 cmo1 ref1) vcvs gain=A
    VS1 (vbp vbpx)         vsource dc=1.095      ; equilibrium vbp = 1.095

With that, the SC loop closed for the first time: the virtual ground held 1.128 V in the amplifying phase and the
differential gain rose from 0.00 to 0.09 (peaks 0.41). Lengthening the amplifying phase from 400 ns to 2 us did not
improve it (0.09 -> 0.11), so the remaining attenuation is in the SC charge transfer, not the op-amp's speed.
## A/B the testbench: swap the op-amp, keep the SC network, and the guilty block names itself

After many rounds of chasing a zero differential gain, replacing only the op-amp inside an otherwise untouched
switched-capacitor network settled it in one run:

| op-amp inside the same SC network | differential gain |
|---|---|
| behavioural (Ed/Ep/En + 1k + 2 pF) | **2.04** |
| transistor level | 0.09 - 0.11 |

So the SC network, clocking, capacitors and CMFB were all correct; the op-amp was the only offender. The discriminator
data said why: ``ap - an`` genuinely reached 0.134 V peak-peak inside the loop, yet ``outp - outn`` stayed at zero.

Root cause is a **common-mode range** mismatch that only shows up in the loop: an NMOS input pair needs
Vcm >= Vth + Vov + Vtail ~= 0.87 V, and the SC virtual-ground node sags to 0.58-0.85 V in the amplifying phase, so the
pair is off. Note the earlier "PMOS input pair is infeasible in 1.8 V" conclusion was wrong for a subtle reason: the
testbench forced Vcm = 0.9 V (source node would need 1.8 V, no headroom), whereas inside the real SC loop the node
sits at 0.58-0.85 V, which leaves 0.47 V of tail headroom and makes the PMOS pair perfectly feasible. Always evaluate
the input-pair polarity against the common mode the *loop* produces, not the one the testbench imposes.
## The input-pair polarity follows the common mode the LOOP produces

The SC loop settles its summing node at whatever the charge balance dictates - measured 0.6-0.9 V in the
amplifying phase. Two consequences for the op-amp:

- an NMOS input pair needs Vcm >= Vth + Vov + Vtail ~= 0.87 V, so it is OFF in that window (measured gain 0.09);
- a PMOS input pair works there, with 0.47 V of tail headroom, **provided the second stage is also PMOS** (a PMOS
  common-source lets a 1.1 V first-stage output still deliver a 0.9 V output; an NMOS common-source would need
  Vgs ~1.4 V).

Switching to that combination moved the same SC network from gain 0.09 / CM error +88 mV to **gain 0.56 / CM error
-1 mV** in one step.

A counter-intuitive side result: raising the first-stage CMFB sense resistors from 100 k to 10 M (to stop loading the
first stage) and shrinking Cc from 0.7 p to 0.2 p made both metrics *worse* (CM -66 mV, gain 0.15), because the DC
operating point of o1 drifted (1.03 V vs 0.62 V). In this loop the sense branch is also the DC path that defines the
operating point - do not treat it as pure loading.
## A common-mode loop that drives a current source can latch the wrong way - give it a startup path

The first-stage CMFB drives the PMOS tail current source. Two polarities were tried and both latched:

- ``E1 (vbptx 0 cmo1 ref1) gain=1`` : o1 fell to 0.22 V, the loop drained the tail harder (wrong direction, no fix);
- ``E1 (vbptx 0 ref1 cmo1) gain=1`` : o1 = 0.003 V - the loop raised vbpt to 2.21 V, the tail shut off, o1 stayed at
  ground, and since that made the error term larger the loop held itself there. Gain 0.2 did not help.

Diagnosis: the loop has no startup path. If the control node starts on the "off" side, the error signal drives it
further off-and stays. The classic fixes: a diode-connected startup branch from the opposite rail, a weak resistive
startup path, or make the CMFB trim a *resistive* bias (which cannot shut off) rather than a current-source gate.

Meanwhile, replacing the switched-capacitor output CMFB with a continuous resistive one of the same topology as the
first stage brought the output common mode to **0.895 V** (from 1.66 V) in one step - and removed a fatal rigid-branch
short (two ideal sources driving one node, reported as `FATAL: loop of rigid branches (shorts)`). Conctining two
ideal sources on a node is a wiring error, not a bias question.
## A switched-capacitor adder/summer is exact only if the floating node's switch parasitics are counted

Built the book's 图2.3 charge-redistribution adder (two 1 pF caps sampling in1/in2 in phi1 with the summing node
grounded, then both far plates grounded in phi2 so the summing node floats):

``V_s = -(Ca*in1 + Cb*in2)/(Ca + Cb + CL + Cpar)``

Measured for in1 = 0.7 V, in2 = 0.9 V: -0.217 V with CL = 0.05 pF and -0.238 V with CL = 2 pF.

The tell is that a **40x change in the hold capacitor moved the result by only 21 mV** - so the summing node carries
about **2.7 pF of parasitic** from ten transmission gates (W = 10u/30u, L = 0.18u). The topology is right; the ratio
is set by switch parasitics, not by the design capacitors.

Practical rules: keep TGs feeding a floating/summing node small; prefer a **virtual-ground** summing node (its
parasitic does not steal charge); or budget the parasitic explicitly. This is the same mechanism that dilutes the
charge transfer in the mode-3 SC loop, and a common hidden reason a computed SC gain does not show up in simulation.
## A node where two current sources oppose is a snap point - a common-mode loop cannot hold it by tuning

The first stage of the mode-3 amplifier is a PMOS tail (through the input pair) pulling up against NMOS
current-source loads pulling down. Walking the load gate VBNL and dumping every device's current showed:

| VBNL | o1 | tail | pair | load |
|---|---|---|---|---|
| 0.50 V | 1.692 V | 331 uA | 165 uA | 165 uA |
| 0.55 V | 0.077 V | 513 uA | 257 uA | 257 uA |
| 0.60-0.90 V | 0.01-0.04 V | 513 uA | 257 uA | 257 uA |

**There is no VBNL at which o1 = 1.10 V.** A 50 mV move on the load gate throws the output 1.6 V: the node's I-V
curve is a snap, not a soft characteristic. That is why the common-mode loop latched in whichever direction it
started - not a wrong polarity and not a gain that was too small. Two rounds of polarity/gain tuning were aimed at
the wrong layer.

The fix is to **soften the node**, not to tune the loop:

- put a resistor in parallel with the current-source load (R ~ Vov/I ~ 1 kOhm here);
- or diode-connect the load and put a resistor in series;
- or keep the load and make the CMFB a weak trim (A = 0.05-0.2) so the operating point stays near the design.

Also seen: the tail delivered 513 uA where 290 uA was designed (VBPT 1.110), i.e. always re-check the bias currents
against the design values before blaming the loop.

The same physics explains the 15-transistor op-amp's strong common-mode dependence of its offset (4.6 mV at 0.9 V vs
105 mV at 1.1 V): the first-stage gain swings with the operating point of an opposing-current node.
## In a multi-stage chain, bias set points are interdependent - solve them backwards, not stage by stage

Softening the first-stage node worked in isolation (parallel 7.5 kOhm resistors turned the 1.6 V snap into a
continuous 0.96 -> 0.32 -> 0.04 V curve), yet the same fix failed inside the full amplifier: with the load gate
fixed at the value that gave o1 = 1.1 V alone, the SC summing node collapsed to 0.18 V and the output followed it
down to 0.43 V.

The reason is that the set points form a chain:

    SC virtual ground (ap) -> PMOS-pair Vsg -> first-stage output (o1) -> second-stage Vsg -> output (outp)

and the output common-mode loop feeds back into the second stage's load. Moving any one set point moves the others,
so per-parameter tuning cannot converge - which is exactly why ten-plus rounds of "change one thing and re-run"
kept failing.

Correct procedure: fix the **last** node first (outp = 0.9 V), back out the second-stage gate level, then back out the
first-stage level and check it against the headroom the SC node allows:

    outp = 0.9  ->  o1 = outp + Vov(second stage)      ->  ap range from o1 <= ap + Vsg(pair) - Vov(pair)

Only then write all three biases into the netlist in one edit. Forward guess-and-check is not a substitute.
## Reading transient *peaks* as operating points cost two rounds of false diagnosis

The mode-3 amplifier's transient peaks showed `o1 = 0.095 V` and the conclusion "the first stage collapsed".
A DC op dump of the same netlist showed **o1 = 1.094 V, ap = 0.900, outp = 0.908** - the bias was correct all
along. The peaks were the clocked swing, not the operating point.

Rule: before diagnosing a bias problem in a clocked circuit, run `dcOp` and read the **DC operating point**.
Peak-to-peak numbers from `tran` say nothing about where a node is *biased*.

## The combination that closed the mode-3 loop (four changes at once)

1. **Reverse-solve the set points**: fix the output first (`outp = 0.9`), back out `o1 = 1.15`,
   then the SC node range. Solving forward is what failed for ten-plus rounds.
2. **Soften the first-stage node**: 7.5 kOhm in parallel with the NMOS current-source loads killed the 1.6 V snap
   (the load then acts as a trim device and the resistor carries the main current).
3. **Clamp the virtual ground hard**: 1 MOhm -> 200 kOhm. With 1 MOhm the RC time constant (~6 us) was comparable
   to the 1 us clock, so charge injection walked the summing node down to 0.18 V.
4. **Drive the NMOS load with the first-stage CMFB** (A = 0.5, reference 1.15 V) rather than the PMOS tail - on a
   softened node this loop has no dead zone.

Result at tt/27/1.8: differential gain **2.00** (range 1.82-2.26) and output common-mode error **+8 mV**.
At ff it holds 2.00. At ss it collapses (gain 0.09) because mobility halves the current at the same bias - an
honest corner failure that needs a self-bias (or per-corner tail current) to fix.
## Loop authority must oppose the corner drift

The mode-3 first-stage common-mode loop can only pull its node **down** (it drives NMOS current-sink loads).
Softening that node with a resistor made the node voltage track the bias current, so at the slow corner the node
fell by itself - in the *same* direction the loop could push - and the loop ran out of authority (gain collapsed to
0.09, common-mode error 104 mV).

Replacing the resistor with a **two-diode stack** inverts the corner behaviour: o1 ~ 2(Vth + Vov) rises at the slow
corner (higher Vth) and depends on current only as sqrt, so the loop always has room to pull it down.

Result across five corners: common-mode error **5-28 mV** (spec 50) with gain **1.71-1.93**, versus 0.09 and +104 mV
before. Design rule: check the *direction* in which the loop can act, then choose a softening element whose corner
drift runs the opposite way.
## Check where a "target" number actually came from before chasing it

I spent effort driving the 15-transistor op-amp toward **78 dB**. The 78.48 dB in the book's errata belongs to the
**chapter-3 ideal vcvs measurement** (P21), not to the transistor-level design target. Laying both numbers side by
side:

- the chapter-3 vcvs was simply configured with gain 8393 = 78.48 dB, and a test bench reproduced it exactly;
- the 15-transistor amplifier at L = 0.5 um cannot reach that: the gm/Id table gives an intrinsic gain of 147 (~43 dB)
  for that length, and two stages plus mirror loads land at **17.5-35.9 dB** measured across seven corners.

So the gap was a bookkeeping error on my side, not a design defect. Before iterating toward a number, trace which
chapter/figure it came from and whether the circuit that produced it was ideal or real.

Corner detail worth noting: the seven-corner run of that op-amp passes **stability on all seven** (PM 24-95 deg, vs
-24.9 deg before the Rz = 1/gm2 fix) and keeps 0.905-0.914 V output on six, but ss/125 collapses to 17.5 dB and
15.8 MHz. Same root cause as the mode-3 slow corner: a fixed-gate bias whose current halves when mobility drops.
