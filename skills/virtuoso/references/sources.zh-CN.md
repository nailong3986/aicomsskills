# 外部来源与初值

> `schematic-gen` 技能的中文分册，与英文同名文件一一对应；入口见 `../SKILL.md`。

## 15. 拓扑与初值——GitHub 上该拿什么、不该拿什么

用公开仓库拿**拓扑族、比例经验、起始尺寸**；绝不用来逐像素比对。抓下来的一律当数据看，在自己的 PDK 里重新验证。

| 来源 | 提供什么 | 注意 |
|---|---|---|
| `Arcadia-1/analog-circuit-skills` → `two_stage_opamp/scripts/opamp_common.py` | PMOS 输入两级 Miller 运放的整套起始尺寸（PTM 180 nm） | ngspice + PTM 模型，不是 Virtuoso |
| `simosilias/two-stage-nmos-opamp`（README） | NMOS 输入两级、**Virtuoso + gpdk045**、真实 PVT 表、失调条件 | 45 nm、VDD=1 V、CL 很小 |
| `Arcadia-1/analog-agents` → `checklists/amplifier.yml` | 余度 / Vcm / cascode 的可检查规则 | 估算，不是硅数据 |
| `AmpCopilot/Amplifier-Copilot` | 25 种拓扑族 + gm/Id 定尺寸方法（MATLAB） | MATLAB，只给设计空间 |

**可用的种子（抄比例，别抄绝对 µm）**

| 参数 | Arcadia（PMOS 输入，180 nm） | simosilias（NMOS 输入，45 nm） | 推出的比例 |
|---|---|---|---|
| 输入对 W/L | 160 µ / 0.5 µ | 2 µ×4 / 0.5 µ | — |
| 镜像负载 W/L | 60 µ / 0.5 µ | 2 µ×4 / 0.5 µ | 输入对的 0.375 倍 |
| 第二级 W/L | 720 µ / 0.5 µ | 6 µ×12 / 0.5 µ | **输入对的 4.5–5.5 倍** |
| 尾电流/偏置镜 | 120 µ / 0.5 µ | 3 µ×6 / 0.5 µ | 第二级的 0.75–0.9 倍 |
| 第二级负载 | 680 µ / 0.5 µ | — | 尾电流的约 5.7 倍 |
| IBIAS | 120 µA | 10 µA（外部） | — |
| Cc / CL | 12 pF / 1.2 pF | 2 pF / 小 | Cc ≈ CL 的 0.2–0.5（看拓扑） |

**两条能直接迁移的规则**
1. **系统性失调条件**：`S6/S4 = 2·S7/S5`（S = W/L）。simosilias 用它消失调（M7 倍增 4 → 6）。
   仿真前先算一遍：本项目 NMOS 版 `80/4 = 20`，`2·80/8 = 20` ✓。
2. **输入对类型 vs Vcm**：PMOS 输入要求 Vcm 偏低（0…0.3·VDD）；NMOS 输入要求 Vcm 偏高（0.7…1.0·VDD），
   否则尾管失去 Vdsat。本项目 1.8 V 供电用 0.9 V（0.5·VDD）仍然工作，但落在经验区间之外——
   要写进用例，不要默默照抄。

**不要做**：跨 PDK 抄绝对宽度（µCox 和 Vth 都不一样）；相信没有 `.scs` 和指标的仓库；
把"看起来像我的图"当验证。唯一有效的比对是**网表等价 + 同一套 corner 下的指标**。
