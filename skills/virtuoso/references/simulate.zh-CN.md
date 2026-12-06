# 仿真、闸门与参数搜索

> `schematic-gen` 技能的中文分册，与英文同名文件一一对应；入口见 `../SKILL.md`。

## 7. 仿真验证（vcli Ocean 流程，跑在 Virtuoso 里）

```bash
V=~/.local/bin/vcli-admin
$V sim setup --lib <lib> --cell <cell>_tb
$V sim run --analysis ac --start 1 --stop 1e10 --dec 20
$V sim measure --expr 'ymax(dB20(mag(VF("/vout"))))' --analysis ac   # VF 是 AC 访问器（VS 是 tran）
$V sim measure --expr 'value(phase(VF("/vout")) 1)' --analysis ac   # 极性闸门：≈0°
```

在虚拟机屏幕开图：skill exec 里 `plot(dB20(mag(VF("/vout"))))` / `plot(phase(VF("/vout")))`，或独立 ViVA：
`/home/EDA_TOOLS/Cadence/IC617/bin/viva -datadir ~/simulation/<cell>_tb/spectre/schematic/psf &`

## 9. 完工闸门

1. `vcli schematic check` → `(0 0)`（有错会阻断网表生成：OSSHNL-109/-514）。
2. `vcli schematic save`。
3. 重新生成的网表里确实包含你要的器件（`grep` 器件行确认）。

**仿真闸门**
4. 直流工作点健康（输出在中段、各管在饱和区）。
5. AC 仿真过极性闸门，增益量级符合拓扑预期（二极管负载 Av ≈ gm₁/(2·gm₃) 只有几倍；镜像负载 ≈ gm·ro 几十 dB）。
6. **7 个 PVT corner 全部达标**（见 §11 第 6 步）。没有 corner 表，就不算交付。

## 10. 指标驱动的参数优化（Spectre 在环）

当某个指标必须打到目标值（比如增益 6 dB → 10 dB），**不要靠手感试**。用有界一维/坐标搜索，把 Spectre 当目标函数。

**步骤**
1. **先写公式定边界。** 二极管负载增益 `Av = gm₁/(2·gm₃)`，`gm = 2·ID/Vov`，`Vov = sqrt(2·ID/(µCox·W/L))` → `Av ∝ sqrt((W/L)₁ / (W/L)₃)`。
   所以增益要 `W1↑`、`W3↓`；但 `W3↓` 会把负载过驱动压塌、毁了输出直流和线性度，必须设下界。
2. **一次评估 = 一次 Spectre 跑。** 写 `opt_eval.sh <变量...>`：开 DUT → `set-param` → check → save → `sim setup/run ac` → 打印 `value(mag(VF("/vout")) 1)`。搜索阶段用窄带（`stop=1e6 dec=5`），比全带宽快约一个数量级。
3. **搜索策略。** 先在最敏感变量上做黄金分割（Brent 一维），再做坐标下降换下一个变量。目标为最小化 `|Av - target|`，每个变量 8–12 次评估即收敛。
4. **两变量强耦合是常态**：W3 取第一步最优后，W1 一路饱和在边界只能到 9.74 dB——差的那点来自**偏置**（VCM 0.55 → 0.70 V），不是尺寸。搜索维度里一定要包含工作点。
5. **最优点复算 + 全带复验**（`start=1 stop=1e10 dec=20`）并重查直流工作点：搜索用窄带，交付要给全貌。

**实测案例（opamp3_diodeload）**：6.11 dB（W1=64u、W3=1.5u、VCM=0.55）→ **10.00 dB**（W1=180u、W3=0.875u、VCM=0.70，vout=0.9906 V）；f-3dB 794 kHz → 562 kHz（负载 gm 下降），UGW 1.41 MHz。增益对偏置天然敏感（两个 gm 都随 Vov 变）——报数时必须带上工作点。

**参考的 GitHub 项目**（都是 agent 工作流，不是数值求解器——搜索器得自己写）：
- `Arcadia-1/analog-agents`：`analog-design`（每个尺寸都要有手算依据、按 effort 限迭代次数）、`analog-evolve`（把经验沉淀成 checklist/wiki）、`checklists/*.yml`（按拓扑给检查项）。
- `GuoJiacheng0402/analog-pilot`：Virtuoso 迁移 + 后仿验证工具链。
- `uos1231234/dsh-plugin-virtuoso-layout`：只涉及版图侧。
