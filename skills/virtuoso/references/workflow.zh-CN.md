# 流程：强制闭环、设计用例、错误目录

> `schematic-gen` 技能的中文分册，与英文同名文件一一对应；入口见 `../SKILL.md`。

## 11. 强制闭环：设计 → 仿真 → 改原理图 → 再仿真

**原理图画完不等于设计做完了。** 设计"做完"的唯一判据是仿真达标，而且**每一处修改都必须落回原理图**。

闭环流程，不允许跳步：

```
1. 画图/定尺寸（DUT + symbol + TB）。
2. schematic check → (0 0)，save。
3. vcli sim netlist --recreate → 跑 Spectre（DC + AC + tran）。
4. 与 spec 比对。有指标不达标 → 走 5；全部达标 → 走 6。
5. 改原理图（vcli schematic set-param / place / wire）→ check → save
   → 回到第 3 步。绝对不允许拿"手改过的网表"当交付结果。
6. PVT 签核：7 个 corner（tt/ss/ff/sf/fs × −40/27/125 ℃ × VDD ±10%）。
   有 corner 不达标 → 回到 5，改尺寸或改拓扑，直到全绿。
7. 才允许报告：附 corner 表 + 迭代轨迹。
```

硬规则（每一条都是踩过之后补的）：

- **手改网表只能用于探索。** 如果某个改动在补过的 `input.scs` 里有效，它**还不算存在**——必须落到原理图、
  重新 netlist、重新验证。否则签核就是假的。
- **`vcli sim netlist --recreate` 不会带上分析语句。** 生成的网表只有器件、subckt 和源，
  没有 `dcOp`/`ac`/`tran`（这些属于 ADE 状态）。跑之前自己追加：
  `dcOp dc` + `ac ac start=1 stop=1e10 dec=20`。忘掉的症状：仿真报 `0 errors`，但没有 `*.ac` 文件。
- **保留迭代轨迹**（变量 → 旧值 → 新值 → 指标前后）。它是"为什么变成这样"的唯一答案来源，也是报告该引用的东西。
- **交付必须写清口径**（见 `spectre-netlist-gotchas` §9.3）：网表来源（vcli 生成 / 手写）、
  是否做过 C&S/check、产出的是 PSF 还是指标、每个进程的终态。

**实测案例（opamp3_diodeload 签核，2026-12-04）**：标称工况过了（10.00 dB），但 PVT 签核 3/7 不达标
（ss/125 ℃/1.62 V → **−0.09 dB**，vout 被顶在 1.15 V；ss/−40 ℃ → 9.33 dB；ff/−40 ℃ → 8.72 dB）。
纯靠调尺寸撞上**硬冲突**：热角要大的 W3 把输出从轨上拉下来，冷角要小的 W3 保持 Vov4 高；
W1/W3/W5/VCM 整个空间扫下来最优折中只有 min ≈ 8.4 dB。
最终达到 7/7 全绿的改动：**在输出端加泄放电流源**（M10 PMOS 镜像 5 µA → M9 二极管 → M8 NMOS
从 vout 泄放约 3.75 µA，M3/M4 加宽到 1 µm）。负载电流降低同时抬高 gm1/gm3、又把输出直流拉回来——
两个失效机理一次解决。结果：增益 9.86–11.62 dB、UGF 1.19–1.81 MHz、PM 105–109°、56–70 µW。

## 13. 设计用例记录——学习单位是"用例"，不是"图"

画完的原理图**不是**可迁移的知识。可迁移的是一个**用例**：可复现的指标、拓扑族、起始尺寸、仿真历史、判定。
每个设计存一份 JSON 到 `design_cases/<case_id>.json`，报告里引用它。

```json
{
  "case_id": "two-stage-miller-nmos-input",
  "date": "2026-12-04",
  "pdk": "tsmc18rf", "vdd_v": 1.8, "cl_pf": 10, "vcm_v": 0.9,
  "topology_family": "NMOS 差分对 + PMOS 电流镜负载 + PMOS 共源第二级 + Miller Cc",
  "ports": ["VINP", "VINN", "IBIAS", "VOUT"],
  "targets": {"gain_db": {"min": 70}, "ugf_mhz": {"min": 5}, "pm_deg": {"min": 60},
              "power_uw": {"max": 600}, "vout_v": {"min": 0.40, "max": 1.10}},
  "corners": ["tt/27/1.8", "ss/125/1.62", "ss/-40/1.62", "ff/-40/1.98",
              "ff/125/1.98", "sf/27/1.8", "fs/27/1.8"],
  "start_sizes": {"M1_M2": "16u/0.8u", "M6": "28u/0.8u", "M7": "75u/0.8u", "Cc_pf": 2},
  "iterations": [
    {"step": 1, "change": "M6/M7 28/75 -> 40/40", "gain_db": 79.69, "ugf_mhz": 10.59,
     "pm_deg": 32.8, "power_uw": 242, "vout_v": 0.713, "verdict": "PM 低于 60 -> 加 Cc"},
    {"step": 2, "change": "Cc 2p -> 4p", "pm_deg": 45.3, "verdict": "仍偏低 -> 抬第二极点"},
    {"step": 3, "change": "M6/M7 40/40 -> 80/80", "pm_deg": 62.2, "ugf_mhz": 7.07, "power_uw": 428},
    {"step": 4, "change": "Cc 4p -> 5p", "pm_deg": 66.1, "ugf_mhz": 4.83, "verdict": "UGF 低于 5 -> 加宽输入对"},
    {"step": 5, "change": "M1/M2 16u -> 22u", "gain_db": 79.76, "ugf_mhz": 6.00,
     "pm_deg": 64.9, "power_uw": 429, "vout_v": 0.735, "verdict": "7 corner 全 PASS"}
  ],
  "outcome": {"status": "PASS", "min_gain_db": 75.32, "min_ugf_mhz": 5.04,
              "min_pm_deg": 64.0, "max_power_uw": 466, "vout_range_v": [0.447, 1.015]},
  "artifacts": ["reports/两级Miller运放设计交付.md", "simdata/opamp_n_tb.scs"],
  "lessons": ["M7 镜比决定输出直流点：18.7 倍直接把 vout 拉到 0.03 V",
              "Cc 是 PM 的旋钮，但会吃掉 UGF；靠加宽输入对把 UGF 换回来"]
}
```

**规则**
- 一个用例一份 JSON。`iterations[]` 必须**数字化**（改动前后指标 + 判定 + 下一步动作）。截图是证据，不是记录。
- `verdict` 要引用真实判据（`PM 低于 60`），后人才能分清"真不达标"和"口味不同"。
- **失败的迭代要留着。** 只留下最终尺寸的用例，学不到任何东西。
- **不要把判据改成刚好通过。** 差得很小（例如 0.16 dB）时，保持 `targets` 不动，另加
  `outcome.alternate_verdict = {status, condition}`。改判据会抹掉这个拓扑的真实上限，
  而那恰恰是下一个设计最需要的信息。
- 同设计换工艺 → **新建用例**（`case_id` 加后缀），不要覆盖；用 `supersedes` 关联。
- §10 是搜索器，§13 是搜索结果的**记忆**。

## 14. 错误目录——要维护，不能只扛过去

每个 `schematic check` 报错、每次 Spectre 失败、每个"0 errors 却没有 `*.ac`"的悬案，都变成一条记录。分两层：

1. **`memory/error-catalog.jsonl`** —— 只追加，一次事故一行：
   ```json
   {"id": "DB-270004/vbn-bulk", "date": "2026-12-04", "phase": "check",
    "symptom_re": "Illegal bus reference.*vbn|Net \"vbn\" shorted to net \"gnd!\"",
    "cause": "走线穿过 M8 的衬底引脚(B)，把 vbn 接到了 gnd!",
    "fix": "删掉该网图形(dbFindNetByName -> net~>figs -> dbDeleteObject)，绕开引脚重画",
    "check_cmd": "vcli schematic check", "pdks": ["tsmc18rf"], "hits": 1}
   ```
2. **本 skill §12** —— 晋升后的人类可读表。晋升规则：**命中 ≥2 次**，或该修法改变了工作流。

**排查回路**
```
check / 仿真失败
  -> 按报错信息在 error-catalog 里正则检索
       命中     -> 应用记录的修法，hits +1
       未命中   -> 先修好 -> 追加记录 -> 若超过一个迭代周期才修好，晋升到 §12
```
- 记录**永不删除**；因工具/PDK 变更失效时标 `"status": "obsolete"`，保留 id。
- 记下**能复现的命令**（`check_cmd`），不只是报错文字。
- 一定记 `phase`（`check` / `symbol` / `netlist` / `sim` / `plot`）——同一句报错在不同阶段成因不同。
- 这个目录是唯一**随设计数量单调增值**的资产。
