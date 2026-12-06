---
name: spectre-netlist-gotchas
description: |
  独立仿真（不经 Virtuoso ADE）时 Spectre 网表模式的关键坑。
  适用于：(1) 编写 `simulator lang=spectre` 的 .scs 测试台；
  (2) 噪声分析出现离谱数值（兆伏级噪声）——oprobe 拓扑接错；
  (3) vsource 里写 `ac=1` 报 SFE-30——原生 Spectre 语法要用 `mag=1`；
  (4) 写 `oprobe=<节点名>` 报 SFE-1997——它必须是电路元件而不是节点；
  (5) 解析 Spectre 的 PSF ASCII 输出（dc_op.dc、ac_gain.ac、noise_an.noise）；
  (6) 反相放大器拓扑的相位裕度计算；
  (7) 小信号阶跃测压摆率结果不对——必须用大信号；
  (8) 用 DC 扫描求 ICMR——要看晶体管工作区字段，不能看共模增益（≈0）；
  (9) ADE 生成的网表报 SFE-868——`oa/lib/../` 这种模型路径只在 ADE 交互模式下有效。
author: Codex
version: 1.0.0
date: 2026-04-07
allowed-tools: Bash(*/spectre *) Read Write
---

# Spectre 网表模式避坑指南

这些经验来自独立 Spectre 仿真（不经过 ADE/Virtuoso），涵盖 vsource 语法、噪声分析设置、
PSF ASCII 解析、以及反相拓扑的相位裕度计算。

## 1. vsource 的 AC 激励：用 `mag=` 而不是 `ac=`；`type=dc` 不会抑制 AC

### 问题
两种失效模式，都表现为「AC 响应全为零但没有任何报错」：

**A）** 用 `ac=1` 会触发 **SFE-30**（原生 Spectre 语法里的非法参数）。

**B）** 任何 vsource 只要没写 `mag=`，**AC 响应默认就是零**——不论写不写 `type=dc` 都一样。
AC 小信号幅度默认值是 0。实测：`vsource dc=1.0` 与 `vsource dc=1.0 type=dc` 在每个频点上
都给出 `(0.0 0.0)`。**`type=dc` 不是原因，缺 `mag=` 才是。**

### 根因
- `ac=` 只是 SPICE 兼容语法；原生 Spectre 用 `mag=` 表示 AC 幅度
- 所有 vsource 的默认 AC 幅度都是 `mag=0`，必须显式设置
- 典型陷阱：为 DC 分析配好了直流源，忘了给 AC 分析加 `mag=1`

### 修正
```spectre
// ✗ 错 —— 仅 SPICE 兼容语法，触发 SFE-30
Vip (vip 0) vsource dc=0.9 ac=1

// ✗ 错 —— 没有 mag= → AC 响应为零（写不写 type=dc 都一样）
VVDDA (VDDA 0) vsource dc=3.3
VVDDA (VDDA 0) vsource dc=3.3 type=dc   // 同样结果 —— AC 仍为零

// ✓ 对 —— 纯 AC 激励
Vip (vip 0) vsource dc=0.9 mag=1

// ✓ 对 —— 直流电源叠加 AC 扰动（做 PSRR 测量）
VVDDA (VDDA 0) vsource dc=3.3 type=dc mag=1 srcType=dc
```

### 怎么发现的
跑 `spectre -h vsource` 能看到全部合法参数，其中相关的那一行是：
`mag=0 V (Small signal voltage)`。

现象：AC 分析正常跑完不报错，但所有节点电压都是 `(0.0 0.0)` 复数 →
先去检查激励源上有没有 `mag=1`。

---

## 2. 噪声分析的 oprobe：要并联电阻，不能用串联电阻

### 问题
把串联电阻当 oprobe 做噪声分析，结果会离谱地错（比如几百万 nV/√Hz，而不是几百）。
仿真照样 0 errors 结束——**完全不会警告结果不合理**。

### 根因
当 oprobe 是**串联电阻**（例如在 vout 与 CL 之间串 1Ω）时，Spectre 测的是
**该电阻两端的电压**，而不是输出节点的电压。

低频时 CL 近似开路 → 串联电阻几乎无电流 → 其两端电压 ≈ 0。
输入到 oprobe 的「增益」因此变得极小（例如 10 Hz 处 7.5e-9 V/V，而不是 118 V/V），
折算到输入端的噪声就被放大 1/gain 倍，虚高得离谱。

### 修正：用一个大阻值并联电阻
```spectre
// ✗ 错 —— 串联探针，测的是电阻压降（低频 ≈ 0）
Rout_probe (vout vout_s) resistor r=1
CL_out (vout_s 0) capacitor c=CL
noise_an noise start=10 stop=100e3 dec=20 oprobe=Rout_probe iprobe=Vip

// ✓ 对 —— 并联探针，几乎不加载，测到完整 vout
CL_out (vout 0) capacitor c=CL
Rout_probe (vout 0) resistor r=1e12
noise_an noise start=10 stop=100e3 dec=20 oprobe=Rout_probe iprobe=Vip
```

1TΩ 并联电阻的好处：
- 它两端就是完整的输出电压 vout
- 对电路几乎不加载（1TΩ 远大于 OTA 的 Rout）
- Spectre 会正确地报告输出噪声电压谱密度

### 验证
看噪声 PSF 输出里低频处的 `"gain"` 字段，应当与 AC 增益一致
（例如 41.5 dB 的放大器约 118 V/V）。若 gain ≪ 1，说明 oprobe 接错了。

---

## 3. oprobe 必须是电路元件（SFE-1997）

### 问题
写节点名（例如 `oprobe=vout`）会报 **SFE-1997**。

### 修正
oprobe 需要的是电路**元件**（电阻、端口等），不是节点名。
用上面 §2 的 1TΩ 并联电阻写法。

---

## 4. PSF ASCII 格式（Spectre 23.1）

### DC（`dc_op.dc`）
```
VALUE
"M5:ids" "A" -9.966831545702541e-06 PROP(
"units" "A"
)
"vout" "V" 3.902670762490046e-01
```
格式规律：`"KEY" "UNIT" <浮点数>` —— key 是小写的 `m5:ids`，不是 `M5:id`。

### AC（`ac_gain.ac`）
```
VALUE
"freq" 1.000000000000000e+00
"vout" (-1.188805328346738e+02 1.182042857455499e-03)
```
格式规律：先一行 `"freq" <浮点数>`，随后相关的行是 `"vout" (<实部> <虚部>)`。

### 噪声（`noise_an.noise`）
```
VALUE
"freq" 1.000000000000000e+01
"M2" ( ... 各器件的噪声贡献 ... )
...
"out" 1.491e-03          ← 输出噪声 [V/√Hz]
"in"  1.254e-05          ← 输入折算噪声 [V/√Hz]
"gain" 1.189e+02         ← 传递函数 [V/V]
```

**关键**：`"in"` 字段的单位是 **V/√Hz**（不是 V²/Hz）。换算成 nV/√Hz：
```python
noise_nv = in_value * 1e9    # ✓ 对：V/√Hz → nV/√Hz

noise_nv = sqrt(in_value) * 1e9  # ✗ 错：把它当成 V²/Hz 了
```

可以查 TYPE 声明段确认单位：`"in" "V/sqrt(Hz)"`。

---

## 5. 反相放大器的相位裕度

### 问题
5 管 OTA（PMOS 差分对 + NMOS 镜像负载）是反相的：vip↑ → vout↓。
DC 处 `atan2(im, re)` 算出的相位约 ±180° 而不是 0°。
天真地套 `PM = 相位@GBW + 180°` 会得到 268° 或 −92° 这种值。

### 修正：折叠到 (0°, 180°)
```python
pm_raw = phase_at_gbw + 180.0   # 标准公式
pm = pm_raw % 360.0             # 归一化到 [0, 360)
if pm > 180.0:
    pm = 360.0 - pm             # 折叠到 [0, 180]
```

对单极点系统：PM ≈ 90°（正确）。折叠同时处理了 `atan2` 两个分支切点（DC 处 ±180°）的情况。

---

## 6. 压摆率测量：必须用大信号阶跃

### 问题
开环 OTA 瞬态仿真里用很小的阶跃（例如 1 mV），测出的压摆率会低得离谱
（例如 0.08 V/µs，而预期是 6+ V/µs）。

### 根因
小信号阶跃得到的是**带宽受限**的响应，不是**压摆率受限**的响应。
输出按时间常数 τ = 1/(2π·GBW) 的指数规律跟随，最大 dV/dt 由带宽决定，而不是尾电流。

1 mV 输入 × 119 V/V 增益 = 119 mV 输出摆幅——OTA 始终没有进入压摆受限区，
因为尾电流在任何时刻都能跟上信号变化。

只有当差分对被完全导到一边、输出电流被钳在 I_tail 时，才出现压摆受限。

### 修正
用足够大的阶跃把差分对完全倒向一侧（≫ 输入对 2×Vov）：
```spectre
// ✗ 错 —— 小信号，测到的是带宽而不是压摆率
Vip (vip 0) vsource dc=VICM mag=1 type=pulse \
  val0=VICM val1=VICM+1m delay=500n rise=1n fall=1n width=1u period=3u

// ✓ 对 —— 100mV 阶跃可把 PMOS 差分对完全倒向（Vov ≈ 120mV）
Vip (vip 0) vsource dc=VICM mag=1 type=pulse \
  val0=VICM val1=VICM+100m delay=500n rise=1n fall=1n width=1u period=3u
```

### 验证
- 理论 SR = I_tail / CL（例如 10 µA / 1 pF = 10 V/µs）
- 实测 SR 应在理论值的 50–100% 区间
- 若实测远小于理论，说明阶跃幅度太小

---

## 7. 用 DC 扫描求 ICMR：看晶体管工作区，不要看共模增益

### 问题
同时扫两个输入（VICM）再算 dVout/dVICM，得到的是**共模增益 ≈ 0**，
而不是差模增益。对没有 CMFB 的开环 OTA 这是正常现象，但用它判断 ICMR 毫无意义。

### 根因
ICMR 关心的是 OTA 维持**差模**增益的输入范围，而共模扫描只考验共模抑制能力。
在整个有效 ICMR 范围内，Vout 几乎不变。

### 修正：检查饱和工作区
DC 扫描的 PSF 里，每只管子的 `region` 字段都被保存（需 `save M1:oppoint ...`）。BSIM 工作区编码：
- 0 = 截止，1 = 线性，2 = 饱和，3 = 亚阈值

ICMR = **所有**晶体管都保持在饱和区（region=2）的那段范围：
```python
# 从 dc_sweep PSF 解析 "M1:region" ... "M5:region"
all_sat = [all(regions[f"M{j}"][i] == 2 for j in range(1, 6))
           for i in range(len(vicm_vals))]
icmr_lo = next(v for v, s in zip(vicm_vals, all_sat) if s)
icmr_hi = next(v for v, s in zip(reversed(vicm_vals), reversed(all_sat)) if s)
```

### 输出摆幅（同一份数据即可得出）
输出摆幅由输出管的余度决定：
- Vout_min = Vov_M4（NMOS 负载进入线性区）
- Vout_max = Vtail − |Vov_M2|（PMOS 输出管进入线性区）

从 `dc_op.dc` 的工作点数据里读 `vdsat`：
```python
vov_m4 = abs(op["m4:vdsat"])     # NMOS 负载过驱动
vov_m2 = abs(op["m2:vdsat"])     # PMOS 差分对过驱动
vtail  = op["vtail"]
output_swing = (vtail - vov_m2) - vov_m4
```

---

## 8. ADE 生成的网表：直接调用会因模型路径失败（SFE-868）

### 问题
对 ADE 生成的网表直接跑 `spectre input.scs`，报 SFE-868：
```
ERROR (SFE-868): Cannot open the input file
  '.../oa/smic13mmrf_1233/../models/spectre/ms013_io33_v2p6_7p_spe.lib'
ERROR (SFE-868): Cannot open the input file 'tt'
spectre terminated prematurely due to fatal error.
```

### 根因
ADE 用 OA 相对路径的写法生成模型 include：
```
include ".../oa/smic13mmrf_1233//../models/spectre/ms013_io33_v2p6_7p_spe.lib"
include "tt"
```
那个 `..` 从 `smic13mmrf_1233/` 往上跳一级进到 `oa/`，最终解析成
`oa/models/spectre/`——这个目录并不存在。当 ADE 通过 `runSimulation`
配合 `+adespetkn=adespe` 调用 spectre 时，走的是 OA 感知的路径解析，绕过了这个文件系统问题；
而独立运行 spectre 只做普通文件系统的 `..` 遍历，于是失败。

### 修正：跑之前先改成绝对路径
```bash
# 找到正确路径（从 oa/ 再往上一级）：
# .../0.13um_1p3m_8k/oa/smic13mmrf_1233/../  →  .../0.13um_1p3m_8k/oa/  （错的）
# 正确应为： .../0.13um_1p3m_8k/models/spectre/...

# 把两行坏掉的 include 换成一行直接 include + section：
sed -i \
  -e 's|include ".*/oa/smic13mmrf_1233//../models/spectre/ms013_io33_v2p6_7p_spe.lib"|include "/foundry/smic/013mmrf/pdk/20250911/cadence/0.13um_1p3m_8k/models/spectre/ms013_io33_v2p6_7p_spe.lib" section=tt|' \
  -e '/^include "tt"$/d' \
  input.scs
```

或手工替换：
```
// ✗ ADE 生成（独立跑会坏）
include ".../oa/smic13mmrf_1233//../models/spectre/ms013_io33_v2p6_7p_spe.lib"
include "tt"

// ✓ 直接路径（独立 spectre 可用）
include "/foundry/smic/013mmrf/pdk/20250911/cadence/0.13um_1p3m_8k/models/spectre/ms013_io33_v2p6_7p_spe.lib" section=tt
```

### 注意：重新生成网表会覆盖补丁
每次 `vcli sim netlist --recreate` 都会重新写出带坏 ADE 路径的 input.scs。
若用独立 spectre，每次重新生成网表后都要重新打补丁。

### 另外：`vcli sim run` 在这种失败下也会报 success
`run()` 只要 spectre 被拉起就返回 resultsDir（非 nil 即被 Ocean 视为成功），
根本还没检查 spectre 的退出码。务必自己核验：
```bash
tail -2 <resultsDir>/psf/spectre.out
# ✓ "spectre completes with 0 errors"
# ✗ "spectre terminated prematurely due to fatal error"
ls <resultsDir>/psf/*.dc 2>/dev/null || echo "NO DATA FILES — sim failed"
```

---
## 9. PVT / LVT 角与 MC：section 要配对，交付要说清口径

### 9.1 实例化 LVT 器件 → 检查同角的 `*_lvt` section

`nch_lvt` / `pch_lvt` 这类 LVT 器件通常挂在**独立的 LVT section**（如 `tt_lvt`、
`ss_lvt`、`ff_lvt`）下。把 LVT 器件实例化在普通角 section（`tt`/`ss`/`ff`）里，
结果通常不是干脆的报错，而是**默默用错模型**：要么 PDK 找不到该器件而失败，
要么仿真跑完了、指标却来自普通 VT 的模型文件（偏乐观）。

所以：**实例化 `nch_lvt` 等时，先确认当前角有对应的 `*_lvt` section**，
并确认网表里的 `include` 行带的是 LVT 模型文件：

```spectre
// ✗ LVT 器件 + 普通角 section —— 器件与 section 不匹配
include "....lib" section=tt
nch_lvt m1 (d g s b) nch_lvt w=1u l=0.18u

// ✓ LVT 器件 + 同角 LVT section
include "....lib" section=tt_lvt
nch_lvt m1 (d g s b) nch_lvt w=1u l=0.18u
```

自检：网表里所有 `nch_lvt`/`pch_lvt` 实例，与 `include ... section=...` 行的角名一一对应。

### 9.2 `stat_mis_lvt` 只属 mismatch / MC 路径

`stat_mis_lvt` 是 **mismatch / MC**（失配统计、Monte Carlo）路径用的 section/开关，
**不是**"跑一个 LVT 前仿"就必须存在的东西：

- 单角 LVT 前仿（PVT 里的一个角）→ 用该角的 `*_lvt` section 就够了，
  不需要 `stat_mis_lvt`；
- 只有要跑**失配 / 统计 MC**（per-instance mismatch、Monte Carlo 收敛统计）时，
  `stat_mis_lvt` 才是必需的。

把它当成所有 LVT 前仿的前置条件，要么白跑一次（section 找不到直接失败），
要么把普通前仿误当成 MC 流程。

### 9.3 交付口径：必须写清这四项

交付仿真结果时，**每一项都要写明**，不能只贴一个指标数字：

| 必须写清 | 含义 | 不合格写法 |
|---|---|---|
| **网表来源** | vcli 闭环 / SKILL 生成 / 手写 Spectre | 手写 netlist 却写成"vcli 跑通" |
| **C&S / 连线检查** | Connectivity & Schematic 检查是否做过、结论是什么 | 只写"仿真通过" |
| **PSF 或指标** | 实际产出的是 PSF 文件，还是解析出来的指标 | 两者都没有 |
| **各自进程终态** | 每个子进程（netlist / spectre / MC）最终是退出、超时还是被杀 | MC 还在跑就写"全部完成" |

**三条硬红线：**

1. **手写 Spectre 不算 vcli 闭环。** 手写 `.scs` + `spectre` 跑出来的结果，只能写成
   "手写 netlist + standalone Spectre"，不能写成"vcli 仿真通过 / vcli 闭环验证"。
   两者流程不同：前者没有 OA 数据、没有 C&S、没有 vcli 的 netlist 生成与回写链路。
2. **缺模型 / SFE-23 / `no tran output` 不得入指标。** 模型文件缺失（include 找不到）、
   SFE-23 之类的致命错误、或 "no tran output"（分析没产出结果）出现时，这次仿真的
   结果**一律不进指标表**——只能进"失败 / 未完成"清单。先把错误修掉再重跑。
3. **MC 未退出不得标全部完成。** Monte Carlo 只要还有一个进程在跑（或被超时杀掉），
   状态就是"未完成"，不能写"全部完成 / 已收敛"。要写清楚：已完成多少 / 总共多少、
   进程终态是什么。

---
## 10. `vcli sim netlist --recreate` 不会带上分析语句

### 现象
重新生成网表后，`spectre` 一路跑到 `0 errors`，但**找不到 `*.ac` / `*.tran` 文件** —— 除非你自己补了 `dcOp`，否则连 `dcOp.dc` 都没有。

### 根因
`--recreate` 是**从原理图**重新生成网表：器件、subckt、源、以及 `simulatorOptions ... temp=27` 都会写进去，
但分析语句（`dc`、`ac`、`tran`）属于 **ADE 状态**，不在原理图里，所以不会被写进新的 `input.scs`。

跑之前先确认：
```bash
grep -nE "^(dcOp|ac|tran|noise)" input.scs   # 空输出 = 没有分析语句
```

### 修法 —— 自己追加
```bash
grep -q "^dcOp" input.scs || echo "dcOp dc" >> input.scs
grep -qE "^ac " input.scs || echo "ac ac start=1 stop=1e10 dec=20" >> input.scs
# tran 示例：echo "tran tran stop=20u" >> input.scs
```
PSF 文件名跟着分析名走（`acRun.ac` 还是 `ac.ac`），所以解析时用 `*.ac` 通配，不要写死文件名。

### 相关
- 手改网表只能用于**探索**；改动必须落到原理图再重新 netlist（见 `schematic-gen` §11）。
- §8 里的 include 路径坑，每次重新 netlist 之后都要重新打补丁。

---
## 速查：Spectre 帮助命令

```bash
spectre -h vsource    # vsource 的全部参数（mag、dc、type……）
spectre -h noise      # 噪声分析选项（oprobe、iprobe……）
spectre -h resistor   # 电阻元件参数
```

## 备注
- 这些坑针对**网表模式**（`spectre file.scs`），不适用于 ADE 驱动的仿真
- 在 ADE/Virtuoso 里，噪声设置由 GUI 处理，上述问题不会出现
- PSF ASCII 格式在不同 Spectre 版本间可能有细微差异；务必先用一个小测试文件验证
- 另见：`skill-shell-gotchas`（SKILL/IPC 集成问题）