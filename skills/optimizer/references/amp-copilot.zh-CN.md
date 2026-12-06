---
name: amp-copilot
description: 放大器设计副驾——拓扑选型、按 gm/Id 查找表定尺寸、PVT corner 验证、以及可移植到新工艺的设计。适用于：设计放大器（OTA、运放、比较器）、由指标选拓扑、给晶体管定尺寸、给新工艺做特性化。关键词命中：amplifier、OTA、opamp、gain-bandwidth、CMRR、PSRR、slew rate。
allowed-tools: Bash(*/virtuoso *) Read Write
---

# 放大器副驾

系统化的放大器设计流程：指标 → 拓扑 → gm/Id 定尺寸 → 仿真 → PVT 验证。

思路来自 [Amplifier-Copilot](https://github.com/AmpCopilot/Amplifier-Copilot)（25 种拓扑、7400+ 个已特性化设计、4 个工艺节点）。

## 设计流程总览

```
  ┌─────────────────────────────────────────────┐
  │  1. 指标采集                                │
  │     增益、GBW、CL、VDD、PM、CMRR……          │
  ├─────────────────────────────────────────────┤
  │  2. 拓扑选型                                │
  │     指标匹配 → 最佳拓扑                     │
  ├─────────────────────────────────────────────┤
  │  3. 工艺特性化（gm/Id）                     │
  │     扫 VGS × L → 生成查找表                 │
  │     存到 process_data/<pdk>/                │
  ├─────────────────────────────────────────────┤
  │  4. 晶体管定尺寸                            │
  │     按角色取 gm/Id → 逐管 W/L               │
  ├─────────────────────────────────────────────┤
  │  5. 仿真与验证                              │
  │     DC → AC → tran → PVT corner             │
  └─────────────────────────────────────────────┘
```

## 1. 指标采集

用结构化格式收集设计要求：

```json
{
  "name": "bandgap_ota",
  "topology": null,
  "process": "smic13mmrf",
  "vdd": 1.2,
  "specs": {
    "gain_db": {"min": 60, "target": 70},
    "gbw_mhz": {"min": 5, "target": 10},
    "phase_margin_deg": {"min": 60},
    "cl_pf": 5,
    "cmrr_db": {"min": 60},
    "psrr_db": {"min": 50},
    "slew_rate_Vus": {"min": 5},
    "power_uw": {"max": 200},
    "input_range": "rail-to-rail",
    "output_range": {"min_headroom_mv": 200}
  }
}
```

## 2. 拓扑选型

### 25 种放大器拓扑（摘自 Amplifier-Copilot 数据库）

**单级：**
| 拓扑 | 增益 | 速度 | 面积 | 适用场景 |
|---|---|---|---|---|
| Telescopic（套筒式） | 40–60dB | 高 | 小 | 高速、摆幅受限 |
| Folded-Cascode（折叠共源共栅） | 50–70dB | 中高 | 中 | 通用 |
| Recycling FC（电流复用折叠） | 60–80dB | 高 | 中 | 提升速度 |
| Current-Mirror（电流镜负载） | 40–50dB | 中 | 小 | 简单负载 |

**两级：**
| 拓扑 | 增益 | 速度 | 面积 | 适用场景 |
|---|---|---|---|---|
| Miller OTA（密勒补偿） | 60–80dB | 中 | 中 | 通用 |
| Ahuja Comp | 70–90dB | 中高 | 中 | PSRR 更好 |
| Indirect Comp（间接补偿） | 70–90dB | 高 | 中 | 高速两级 |

**多级 / 特殊：**
| 拓扑 | 增益 | 速度 | 面积 | 适用场景 |
|---|---|---|---|---|
| 3-stage NMC（三级嵌套密勒） | 80–120dB | 低 | 大 | 超高增益 |
| Rail-to-Rail（轨到轨） | 50–70dB | 中 | 大 | 满摆幅输入输出 |
| Class-AB（甲乙类） | 50–70dB | 中 | 中 | 大驱动能力 |
| Comparator（比较器） | — | 极高 | 小 | 判决电路 |

### 选型逻辑

```
若 增益 > 80dB → 多级（Miller、NMC）
若 增益 50–80dB 且 gbw > 100MHz → recycling FC / 间接补偿
若 增益 50–80dB 且 gbw < 100MHz → 折叠共源共栅 / 密勒
若 增益 < 50dB → 套筒式 / 电流镜
若 输入范围 == "轨到轨" → 轨到轨拓扑
若 输出摆幅 > VDD−400mV → 甲乙类输出
若 功耗 < 10µW → 亚阈值（gm/Id > 20）
```

## 3. 工艺特性化（gm/Id 查找表）

### 工艺数据目录结构

按工艺保存特性化数据，供多个设计复用：

```
process_data/
├── smic13mmrf/
│   ├── config.json          # 工艺元数据
│   ├── nmos_lookup.json     # NMOS gm/Id 表
│   ├── pmos_lookup.json     # PMOS gm/Id 表
│   └── corners.json         # PVT corner 定义
├── tsmc22ull/
│   ├── config.json
│   ├── nmos_lookup.json
│   ├── pmos_lookup.json
│   └── corners.json
└── tsmc65/
    └── ...
```

### 工艺配置（`config.json`）

```json
{
  "name": "smic13mmrf",
  "node": "130nm",
  "vdd_options": [1.2, 3.3],
  "nmos_device": "n12",
  "pmos_device": "p12",
  "l_min": 120e-9,
  "l_values": [200e-9, 300e-9, 500e-9, 1e-6, 2e-6],
  "w_default": 1e-6,
  "vgs_range": [0.2, 1.2],
  "vgs_step": 0.05,
  "model_file": "/foundry/smic/013mmrf/.../ms013_io33_v2p6_7p_spe.lib",
  "model_sections": ["tt", "res_tt", "dio_tt", "bjt_tt", "mim_tt"],
  "testbench": {
    "lib": "FT0001A_SH",
    "nmos_cell": "gmid",
    "pmos_cell": "gmid_pmos",
    "nmos_inst": "/NM0",
    "pmos_inst": "/PM0"
  }
}
```

### 查找表格式（`nmos_lookup.json`）

```json
{
  "process": "smic13mmrf",
  "device": "n12",
  "w": 1e-6,
  "data": [
    {
      "l": 500e-9,
      "points": [
        {"vgs":0.35, "gmid":20.68, "gain":184.4, "id":0.88e-6,  "idw":0.88, "vov":-0.008, "ft":1.037e9, "vth":0.358, "gds":4.77e-9, "cgs":5.4e-14},
        {"vgs":0.40, "gmid":17.38, "gain":179.5, "id":2.29e-6,  "idw":2.29, "vov":0.042,  "ft":1.793e9, "vth":0.358, "gds":12.8e-9, "cgs":6.2e-14},
        {"vgs":0.45, "gmid":13.93, "gain":163.3, "id":5.01e-6,  "idw":5.01, "vov":0.092,  "ft":2.752e9, "vth":0.358, "gds":42.7e-9, "cgs":8.1e-14},
        {"vgs":0.50, "gmid":11.00, "gain":140.1, "id":9.31e-6,  "idw":9.31, "vov":0.142,  "ft":3.765e9, "vth":0.358, "gds":66.4e-9, "cgs":12e-14},
        {"vgs":0.60, "gmid":7.19,  "gain":95.0,  "id":22.64e-6, "idw":22.64,"vov":0.242,  "ft":5.633e9, "vth":0.358, "gds":171e-9,  "cgs":18e-14}
      ]
    },
    {
      "l": 200e-9,
      "points": [...]
    }
  ]
}
```

### 特性化脚本（通过 virtuoso-cli）

要给新工艺做特性化，跑下面这条自动化流程：

```bash
# 1. 配置仿真环境
virtuoso sim setup --lib <LIB> --cell <GMID_TB> --view schematic
virtuoso skill exec 'resultsDir("/tmp/process_char")'
virtuoso skill exec 'modelFile(list("<model_path>" "tt") ...)'

# 2. 扫 VGS × L 并提取工作点
for L in 200e-9 300e-9 500e-9 1e-6 2e-6; do
  for VGS in $(seq 0.20 0.05 1.20); do
    virtuoso skill exec "desVar(\"L\" $L)"
    virtuoso skill exec "desVar(\"VGS\" $VGS)"
    virtuoso skill exec 'run()' --timeout 60

    # 提取全部 oppoint 参数
    virtuoso sim measure --analysis dcOp \
      --expr 'value(getData("/NM0:gm" ?result "dcOpInfo"))' \
      --expr 'value(getData("/NM0:ids" ?result "dcOpInfo"))' \
      --expr 'value(getData("/NM0:gds" ?result "dcOpInfo"))' \
      --expr 'value(getData("/NM0:vth" ?result "dcOpInfo"))' \
      --expr 'value(getData("/NM0:cgs" ?result "dcOpInfo"))' \
      --format json
  done
done

# 3. 解析结果成查找表 JSON
# 4. 保存到 process_data/<pdk>/nmos_lookup.json
```

## 4. 晶体管定尺寸

### 按角色选 gm/Id

放大器里每只管子都有角色，角色决定其最优 gm/Id：

```
def size_transistor(role, spec, lookup_table):
    # 按角色选 gm/Id
    gmid_target = {
        "input_pair":    12-15,  # 在噪声、增益、速度之间平衡
        "cascode":       8-12,   # 中等 Vov 以保住余度
        "current_mirror": 5-8,   # 低 gm → 噪声贡献小
        "tail_source":    5-8,   # 匹配优先于速度
        "output_stage":   8-12,  # 平衡摆幅与驱动
        "high_swing":    15-20,  # 压小 Vov 换摆幅
        "high_speed":     4-6,   # 最大化 fT
    }[role]

    # 由 gm 需求算 Id
    Id = gm_required / gmid_target

    # 在选定 L 下查 Id/W
    IdW = interpolate(lookup_table, gmid_target, L)

    # 算 W
    W = Id / IdW

    return W, L, Id, gmid_target
```

### 两级密勒 OTA 定尺寸示例

```
器件     角色           gm/Id   L      W       Id
─────────────────────────────────────────────────────
M1,M2    输入对         14      500n   2.7µm   13.5µA
M3,M4    镜像负载       6       500n   1.0µm   13.5µA
M5       尾电流源       6       1µm    2.0µm   27µA
M6       输出 gm 管     10      300n   8.0µm   50µA
M7       输出负载       6       1µm    3.0µm   50µA
Cc       补偿电容       -       -      1.5pF   -
Rc       调零电阻       -       -      2kΩ     -
```

## 5. PVT Corner 验证

### 标准 corner 集合

```json
{
  "corners": [
    {"name": "tt_25",   "section": "tt", "temp": 25,   "vdd_scale": 1.0},
    {"name": "ss_125",  "section": "ss", "temp": 125,  "vdd_scale": 0.9},
    {"name": "ff_m40",  "section": "ff", "temp": -40,  "vdd_scale": 1.1},
    {"name": "sf_25",   "section": "sf", "temp": 25,   "vdd_scale": 1.0},
    {"name": "fs_25",   "section": "fs", "temp": 25,   "vdd_scale": 1.0}
  ]
}
```

### 验证指标（13 项性能参数）

```bash
# 每个 corner 跑完，提取：
virtuoso sim measure --analysis ac \
  --expr 'dB20(value(VF("/OUT") 1))'                    # 直流增益
  --expr 'cross(dB20(VF("/OUT")) 0 1 "falling")'        # UGB
  --expr 'value(phase(VF("/OUT")) <ugb>)+180'           # 相位裕度

virtuoso sim measure --analysis tran \
  --expr 'slewRate(VT("/OUT") 10 90 "rising")'          # 上升压摆率
  --expr 'slewRate(VT("/OUT") 90 10 "falling")'         # 下降压摆率
  --expr 'settlingTime(VT("/OUT") <final> 0.1)'         # 0.1% 建立时间

# CMRR（需要专用测试台）
# PSRR（需要专用测试台）
# 输入失调、噪声、功耗
```

### Pass/Fail 报告

```
                    tt_25   ss_125  ff_m40  sf_25   fs_25   指标
Gain (dB)           72.1    68.3    74.8    70.2    71.5    >60 ✓
GBW (MHz)           8.2     5.8     11.3    7.9     8.5     >5  ✓
PM (°)              65      71      58      63      67      >60 ⚠
SR+ (V/µs)          8.1     5.2     12.4    7.8     8.3     >5  ✓
Power (µW)          32      28      38      31      33      <50 ✓
```

## 工艺可移植性

### 移植到新工艺

切换到新 PDK（例如 TSMC 22nm）时：

1. **建测试台**：单管 NMOS + PMOS，把 VGS/L 设为设计变量
2. **跑特性化**：`virtuoso process char --lib myLib --cell gmid_n --inst /NM0 --type nmos --output process_data/tsmc22ull`
3. **保存查找表**：自动生成于 `process_data/tsmc22ull/nmos_lookup.json`
4. **重新定尺寸**：`virtuoso design size --gmid 14 --l 100e-9 --gm 188e-6 --pdk tsmc22ull`
5. **验证**：用新模型跑 PVT corner

### 用 Verilog-A 理想模型做快速验证

进入晶体管级设计之前，先用理想行为模型验证指标能否成立。
用 `/veriloga` skill 造一个符合目标指标的理想运放：

```bash
# 按你的目标增益/GBW/SR 建理想运放
# 仿真验证该拓扑能否达到这些指标
# 这样能在投入晶体管定尺寸之前就发现指标冲突
```

**gm/Id 的目标值跨工艺保持不变**——变的只是查找表（Id/W、增益、fT 与 gm/Id 的关系）。这正是可移植性的核心价值。

### 与工艺相关的关键参数

| 参数 | 是否随工艺变化 | 影响 |
|---|---|---|
| gm/Id 目标 | 否 | 设计意图不变 |
| 给定 gm/Id 下的 Id/W | **是** | W 要改 |
| 给定 gm/Id 下的自增益 | **是** | 可能需要换 L |
| 给定 gm/Id 下的 fT | **是** | 速度上限变化 |
| Vth | **是** | 偏置点偏移 |
| 最小 L | **是** | L 下限变化 |

## 速查：SKILL 工作点参数

```
gm, gds, ids, vth, vdsat, cgs, cgd, cgg, gmbs
self_gain (= gm/gds), gmoverid (= gm/id), ft, region
```

取值方式：`getData("/INST:param" ?result "dcOpInfo")`
或：`OS("/INST" "param")`（波形数据）