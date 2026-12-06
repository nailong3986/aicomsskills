---
name: spec-driven-circuit-design
description: 指标驱动的模拟电路设计——把系统指标逐层分解为模块级/晶体管级要求，用仿真验证可行性并迭代。适用于：定义放大器指标、判断指标是否可达、把系统需求分解到电路模块，或用户说"设计指标""指标评审""这个指标可行吗""指标拆解"时使用。
allowed-tools: Bash(*/virtuoso *) Read Write Edit
---

# 指标驱动的电路设计

系统化流程：系统指标 → 模块分解 → 可行性检查 → 电路设计 → 验证

## 设计流程

```
┌─────────────────────────────────────────────────────┐
│ 1. 采集：定义系统级指标                              │
│    （增益、GBW、噪声、功耗、面积……）                 │
├─────────────────────────────────────────────────────┤
│ 2. 合理性检查：验证指标之间是否自洽                  │
│    （有没有互相矛盾？物理上是否不可能？）            │
├─────────────────────────────────────────────────────┤
│ 3. 分解：系统 → 模块 → 晶体管级指标                  │
│    （在各级之间分配预算）                            │
├─────────────────────────────────────────────────────┤
│ 4. 可行性：对照工艺极限检查                          │
│    （查 gm/Id 表 → 每个子指标能不能做到？）          │
├─────────────────────────────────────────────────────┤
│ 5. 定尺寸：按 gm/Id 逐管设计                        │
│    （W/L、偏置条件）                                 │
├─────────────────────────────────────────────────────┤
│ 6. 验证：仿真并对照指标                              │
│    （AC、tran、DC、噪声、PVT）                       │
├─────────────────────────────────────────────────────┤
│ 7. 迭代：按需调整指标或设计                          │
│    （放宽冲突指标，重新定尺寸）                      │
└─────────────────────────────────────────────────────┘
```

## 1. 指标采集模板

```json
{
  "project": "LDO_error_amp",
  "system_spec": {
    "function": "1.2V LDO 的误差放大器",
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
    "noise_uVrms":       {"max": 50,   "unit": "µV_rms", "bw": "10Hz-100kHz"},
    "input_offset_mV":   {"max": 5,                    "unit": "mV"},
    "power_uW":          {"max": 200,                  "unit": "µW"},
    "output_swing_V":    {"min": 0.2,  "max": 3.1,     "unit": "V"},
    "input_cm_range_V":  {"min": 0.5,  "max": 2.5,     "unit": "V"},
    "area_um2":          {"max": 5000,                 "unit": "µm²"}
  },
  "constraints": {
    "supply_current_budget_uA": 60,
    "num_stages": null,
    "compensation": null,
    "notes": "要驱动 LDO 调整管栅极的 10pF 容性负载"
  }
}
```

## 2. 指标合理性检查

动手设计之前，先验证指标之间不冲突：

### 基本权衡关系

```
检查 1：增益 × 带宽
  单级上限：gain ≈ gm/gds，fT ≈ gm/(2πCgs)
  → gain × BW ≈ fT / 单级 Av
  规律：若 gain_db > 50 且 gbw > 100MHz → 必须用多级

检查 2：压摆率 vs 功耗
  SR = I_tail / CL
  → I_min = SR × CL = 5V/µs × 10pF = 50µA
  → P_min = VDD × I_min = 3.3V × 50µA = 165µW
  指标要求 P_max = 200µW → 可行（余量 35µW）✓

检查 3：噪声 vs 功耗
  Vn² ≈ (16kT)/(3·gm) 在带宽内积分
  → 满足噪声所需 gm_min = 16kT·BW / (3·Vn²)
  → 这决定了最小电流预算

检查 4：增益 vs 输出摆幅
  高增益 → 用 cascode → 摆幅变小
  若 output_swing > VDD − 4×Vov → 不能用简单 cascode

检查 5：CMRR vs 输入范围
  轨到轨输入 → NMOS + PMOS 互补对 → CMRR 更难做
  Folded-cascode → CMRR 更好但输入范围受限

检查 6：速度 vs 面积
  为提速加大 W → 面积变大
  Area_max = 5000µm² → 限制了总 W
```

### 按拓扑估算功耗

```
Telescopic OTA：
  I_total = I_tail
  支路数：1（尾电流 → 差分对 → cascode 负载）

Fold-Cascode OTA：
  I_total = I_tail + 2 × I_fold
  = 2×Id_input + 2×I_fold
  典型取 I_fold ≈ 1.2 × Id_input
  → I_total ≈ 4.4 × Id_input

两级密勒：
  I_total = I_tail_1 + I_stage2
  = 2×Id_input + Id_output
  典型取 Id_output ≈ 3–5 × Id_input（为拿到相位裕度）

三级：
  I_total = I_1 + I_2 + I_3 + 偏置
```

用 `virtuoso design size` 计算逐管尺寸：
```bash
virtuoso design size --gmid 14 --l 500e-9 --gm <所需gm> --pdk <pdk>
```

### 用 Virtuoso-CLI 做自动化可行性检查

```bash
# 快速可行性：看 gm/增益/fT 极限能否支撑指标
# 用工艺查找表

# 1. L=500n 能做出多少增益？
virtuoso skill exec 'desVar("L" 500e-9) desVar("VGS" 0.5)'
virtuoso sim run --analysis dc --param saveOppoint=t --timeout 60
virtuoso sim measure --analysis dcOp \
  --expr 'value(getData("/NM0:gm" ?result "dcOpInfo"))' \
  --expr 'value(getData("/NM0:gds" ?result "dcOpInfo"))'
# → 单级增益 = gm/gds ≈ 140 → 43dB
# → 要 70dB 需要两级（43+43 > 70 ✓）

# 2. 这个偏置点的 fT 是多少？
virtuoso sim measure --analysis dcOp \
  --expr 'value(getData("/NM0:cgs" ?result "dcOpInfo"))'
# → fT = gm/(2π·Cgs) → 看是否大于 GBW 需求
```

## 3. 指标分解

### 两级密勒 OTA 示例

```
系统指标：Gain=70dB，GBW=10MHz，CL=10pF，PM=60°
─────────────────────────────────────────────────────

第一级（差分输入 + cascode 负载）：
  ├── gain₁ ≥ 35dB（45 V/V）
  ├── gm₁ = 2π × GBW × Cc ≈ 2π × 10M × 3p = 188µS
  ├── 输入对：gm/Id=12–15，L=500n（兼顾噪声与增益）
  ├── 负载镜像：gm/Id=6–8，L=500n（低噪声）
  └── 尾电流源：I_tail = 2 × Id_input

第二级（共源）：
  ├── gain₂ ≥ 35dB（45 V/V）
  ├── gm₂ = 2π × GBW × CL = 2π × 10M × 10p = 628µS
  │   （为保证 PM：gm₂ > 2.2 × gm₁ × CL/Cc）
  ├── 输出管：gm/Id=8–10，L=300n（速度优先）
  └── 偏置负载：gm/Id=6，L=1µm（增益优先）

补偿：
  ├── Cc = 0.22 × CL = 2.2pF（经验值）
  │   或：Cc > gm₁/(2π × GBW)，用于确定主极点
  ├── Rz = 1/gm₂（零点抵消）
  └── PM ≈ 90° − arctan(GBW/fp₂)
      fp₂ = gm₂/CL → 检查 PM > 60°

电流预算：
  ├── 第一级：I_tail = 2 × 15.7µA = 31.4µA
  ├── 第二级：I₂ = gm₂/(gm/Id₂) = 628/10 = 62.8µA
  ├── 偏置：约 5µA
  └── 合计：约 100µA → P = 3.3V × 100µA = 330µW
      ⚠ 超出 200µW 预算！

→ 决策：把 GBW 放宽到 5MHz，或提高功耗预算
```

### 分解规则

| 系统指标 | 分解规则 |
|---|---|
| 总增益 | 按级分配：A_total = A₁ × A₂ × … |
| GBW | 通过 Cc（密勒）或 CL（单级）反推 gm₁ |
| 相位裕度 | 决定 Cc/Rz 以及 gm₂/gm₁ 比例 |
| 压摆率 | SR = I_tail/Cc（差分）或 I/CL（输出级） |
| 噪声 | 以输入对为主导 → 决定 gm₁、W₁ |
| CMRR | 尾电流源的输出阻抗 + 匹配度 |
| PSRR | cascode 结构 + 偏置抑制比 |
| 功耗 | 各支路电流之和 × VDD |
| 摆幅 | 限制 Vov → 约束 gm/Id 取值范围 |
| 面积 | 所有 W×L 之和 → 约束 W 的取值 |

## 4. 可行性矩阵

分解之后，建立一张可行性矩阵：

```
晶体管   角色          gm/Id  L      W      Id      Vov    OK?
─────────────────────────────────────────────────────────────────
M1,M2    输入对        14     500n   2.7µm  13.5µA  92mV   ✓
M3,M4    有源负载      7      500n   1.2µm  13.5µA  242mV  ✓
M5       尾电流源      6      1µm    2.0µm  27µA    280mV  ✓
M6       输出 gm 管    10     300n   6.0µm  50µA    160mV  ✓
M7       输出负载      6      1µm    3.0µm  50µA    280mV  ✓
─────────────────────────────────────────────────────────────────
总面积：2×(2.7×0.5) + 2×(1.2×0.5) + (2×1) + (6×0.3) + (3×1)
      = 2.7 + 1.2 + 2.0 + 1.8 + 3.0 = 10.7 µm²  ✓（<5000）
总电流：27 + 50 + 5 = 82µA → P = 271µW  ⚠（>200µW）
```

## 5. 仿真验证计划

```bash
# 1. DC：工作点检查
virtuoso sim setup --lib myLib --cell myOTA_TB
virtuoso sim run --analysis dc --param saveOppoint=t
virtuoso sim measure --analysis dcOp \
  --expr 'value(VDC("/OUT"))' \
  --expr 'value(IDC("/M1/D"))'

# 2. AC：增益与带宽
virtuoso sim run --analysis ac --start 1 --stop 1e10 --dec 20
virtuoso sim measure --analysis ac \
  --expr 'dB20(value(VF("/OUT") 1))'               # 直流增益
  --expr 'cross(dB20(VF("/OUT")) 0 1 "falling")'   # GBW
  --expr 'value(phase(VF("/OUT")) <ugb>) + 180'    # 相位裕度

# 3. 瞬态：压摆率与建立时间
virtuoso sim run --analysis tran --stop 20u
virtuoso sim measure --analysis tran \
  --expr 'ymax(VT("/OUT"))' \
  --expr 'slewRate(VT("/OUT"))'

# 4. 噪声
virtuoso sim run --analysis noise --start 10 --stop 100e3 --dec 20
# 积分噪声 = sqrt(Sn(f) 的积分)

# 5. PVT corner
virtuoso sim corner --file corners.json
```

## 6. 指标迭代决策树

```
仿真结果与指标对比：

若 增益 < 指标：
  → 加大 L（提高单级增益）
  → 加 cascode（单级增益翻倍）
  → 再加一级

若 GBW < 指标：
  → 提高 gm₁（加电流或降低 gm/Id）
  → 减小 Cc（但要复查相位裕度）
  → 减小寄生电容（缩小 L）

若 相位裕度 < 指标：
  → 加大 Cc（变慢但更稳）
  → 提高 gm₂/gm₁ 比例
  → 加 Rz 调零电阻

若 压摆率 < 指标：
  → 加大尾电流
  → 减小 Cc

若 噪声 > 指标：
  → 提高 gm₁（加宽 W₁ 或加电流）
  → 加大 L₁（降低 1/f 噪声）
  → 改用 PMOS 输入对（1/f 噪声更低）

若 功耗 > 指标：
  → 降低 GBW 目标（放宽速度）
  → 让器件工作在亚阈值区（gm/Id 更高）
  → 减少并联支路数

若 面积 > 指标：
  → 减少 W（接受更低的 gm/Id）
  → 能小则小，尽量用最小 L
  → 共用偏置结构

若 多个指标互相冲突：
  → 把量化后的取舍方案摆给用户
  → 例如："把 GBW 从 10MHz 放宽到 5MHz 可省 40µW 和 5µm²"
```

## 常见电路的指标模板

### LDO 误差放大器
```
增益：60–80dB | GBW：1–10MHz | PM：>60° | CL：5–50pF
PSRR：>50dB | 噪声：<50µV | 功耗：<100µW
要点：高 PSRR、中等速度，需驱动调整管栅极
```

### ADC 前端（采样保持）
```
增益：>60dB | GBW：>100MHz | 建立时间：<ns | SR：>100V/µs
噪声：<100µV | 功耗：<mW | 线性度：>10-bit
要点：速度与线性度占主导，功耗次要
```

### 传感器读出（仪表放大器）
```
增益：40–60dB | GBW：100kHz–1MHz | CMRR：>100dB
噪声：<1µV/√Hz | 功耗：<10µW | 失调：<10µV
要点：超低噪声、高 CMRR、低功耗
```

### 比较器
```
传输延迟：<ns | 灵敏度：<mV | 功耗：<µW
亚稳态恢复：<1ns | 回踢噪声：<mV
要点：速度与灵敏度，而非线性增益
```