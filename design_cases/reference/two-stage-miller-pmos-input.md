# 参考电路档案（Reference）

用于第三个用例 `two-stage-miller-pmos-input` 的对照来源。抓取日期：2026-12-05。

## A. 结构参考：Arcadia-1/analog-circuit-skills

- 文件：`two_stage_opamp/assets/netlist/two_stage_opamp.cir.tmpl`（1.7 KB，PTM 180 nm）
- 用途：**器件角色与连接关系**（拓扑骨架），不用其尺寸做交付
- 端口：`INP` / `INN` / `OUT` / `VDD` / `VSS`

网表骨架（已抓取原文要点）：

```
.subckt two_stage_opamp INP INN OUT VDD VSS

* PMOS bias mirror: M7 二极管接法，IBIAS 从 PBIAS 抽电流
M7 PBIAS PBIAS VDD VDD PMOS
* 第一级 PMOS 电流源 + PMOS 差分对
M5 C PBIAS VDD VDD PMOS            ← 尾电流源（源在 VDD）
M0 A INN C VDD PMOS                ← 输入对（INN）
M1 B INP C VDD PMOS                ← 输入对（INP）
* NMOS 电流镜负载
M3 A A VSS VSS NMOS                ← 二极管侧
M4 B A VSS VSS NMOS                ← 输出侧（镜像）
* 第二级：NMOS 共源 + PMOS 电流源负载
M6 OUT PBIAS VDD VDD PMOS          ← 负载（源在 VDD）
M2 OUT B VSS VSS NMOS              ← 共源放大
* Miller 补偿
CCOMP B OUT {cc}

.ends two_stage_opamp
```

注意：这是**PMOS 输入**版本，与用例 #1（NMOS 输入）互为镜像。信号链：
`INP/INN → M0/M1（PMOS 对，源在 C 节点）→ 镜像负载 M3/M4 → B 节点 → M2（NMOS 共源）→ OUT`。

## B. 数值参考：simosilias/two-stage-nmos-opamp

- 文件：`README.md`（3.1 KB）+ `simulation_results/opamp/**`（Virtuoso OA，gpdk045）
- 用途：**实测指标基准**（同族、NMOS 输入版本）
- 环境：gpdk045（45 nm PTM）、VDD = 1 V、CL 很小

| 指标 | min | typ | max | 规格 |
|---|---|---|---|---|
| A₀ (dB) | 41.87 | 47.59 | 49.74 | > 30 |
| BW (kHz) | 3098 | 4335 | 6072 | > 500 |
| PM (°) | 50.53 | 55.97 | 59.68 | > 45 |
| I_sup (µA) | 34.76 | 35.51 | 36.24 | < 50 |
| V_offset (mV) | 0.889 | 1.157 | 1.825 | < 20 |
| SR (V/ms) | 3431 | 4113 | 4985 | > 1 |

设计决策（原文）：
- PM 修正：初版 PM = 38.19°，把 Miller 电容 1 pF → 2 pF，压低 UGF、拉开第二极点；
- 失调修正：M7 倍增 4 → 6，满足 `S6/S4 = 2·S7/S5`。

## C. 尺寸种子（Arcadia `two_stage_opamp/scripts/opamp_common.py`）

```
VDD=1.8  VCM=0.9  IBIAS=120u  CC=12p  CL=1.2p  L_ALL=0.5u
M0/M1 (输入对)   W=160u  m=1
M3/M4 (镜像负载) W=60u   m=1
M2    (第二级)   W=720u  m=1
M5/M7 (尾/偏置)  W=120u  m=1
M6    (第二级负载) W=680u m=1
```

比例：`W2/W1 ≈ 4.5`、`W6/W5 ≈ 5.7`、`W3/W1 ≈ 0.375`、`Cc/CL = 10`。

## D. 对比口径（写进用例时）

- 结构对比：器件角色 / 连接 / 端口，**不比外观**；
- 数值对比：本用例在 tsmc18rf / 1.8 V / 10 pF 下自己的实测 vs simosilias 的 45 nm / 1 V 结果，
  **只能比 normalized 量**（dB、PM、UGF/Isup 比），并注明 VDD/CL/工艺差异；
- 镜像对照：本用例（PMOS 输入）应与用例 #1（NMOS 输入）在同环境下的指标接近——
  这是对“镜像等价”假设的直接检验，偏差 > 3 dB 就要写进 lessons。