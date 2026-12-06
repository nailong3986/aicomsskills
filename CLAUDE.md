# Virtuoso skill 库：动手前先查

<EXTREMELY-IMPORTANT>

**动手之前，先查 skill。** 只要存在 1% 的可能某个 skill 与当前要做的事有关，就必须先读它。

**如果某个 skill 适用于当前任务，你没有选择权——必须用它。** 这不是可协商项，也不允许用「这个很简单」「我先试试看」把自己绕过去。

</EXTREMELY-IMPORTANT>

## 规则

1. **先查，再动。** 任何动作（包括问澄清问题、探索文件、跑第一条命令）之前，先确定有没有对应 skill。
2. **查询方式**（30 秒内完成）：
   ```bash
   python tools/skill_router.py route "<用中文描述你遇到的现象>"
   ```
   或直接读 `tools/SKILLS_INDEX.md`。
3. **宣布再执行。** 命中后先说一句 `Using <skill> to <purpose>`，再按 skill 的步骤做；skill 里有清单就转成 todo。
4. **优先级**：流程类 skill（`virtuoso-gui-debug`、`diag`）先行，再由领域类 skill 执行具体操作。

## 症状 → skill 快查表

| 你正要做什么 / 遇到什么 | 先读这个 skill |
|---|---|
| 截图、找窗口、窗口被挡、对话框弹着不动、要点击/输入回放 | `virtuoso-gui-debug` |
| 要出 Bode / 增益相位 / 瞬态曲线 | `sim-plot` |
| `connection refused` / session 为空 / 连不上 | `tunnel-connect` |
| license 报错、环境自检 | `verify-virtuoso-cli` / `diag` |
| PSF 读不出、网表内容不对、仿真结果是旧的 | `spectre-netlist-gotchas` → `ocean-netlist-regen` |
| 跑 AC/DC/tran、量指标、写表达式 | `sim-setup` → `sim-run` → `sim-measure`（`VF` 是 AC、`VS` 是 tran） |
| 指标不达标、要调尺寸 | `circuit-optimizer` → `gm-over-id` 取初值 |
| 画原理图 / 建 symbol / 搭 testbench | `schematic-gen`（层次化 DUT + symbol + TB） |
| 符号画得难看 | `analog-artist-symbol` |
| 要执行一段 SKILL 代码 | `skill-exec` |
| 复盘、沉淀经验 | `history-evolve` |

## 红旗思维（出现即停）

| 心里的想法 | 事实 |
|---|---|
| 「我先试试能不能截图」 | 截图有现成脚本，先读 `virtuoso-gui-debug` |
| 「窗口问题我用 wmctrl 摸一下」 | 已有 X11 对话框关闭器与按窗口 ID 截图的工具 |
| 「图我拿 Pillow 画一下就行」 | `sim-plot` 已实现同类图 |
| 「这个 skill 可能不适用」 | 1% 也要先读；读完不合适再放弃，成本很低 |
| 「我知道怎么做，不用查」 | 知道概念 ≠ 用对版本 |
| 「先做这一步，等下再查」 | 查在动作之前，不是之后 |

## 维护

- 新增/修改 skill 后：`python tools/skill_router.py build`
- 中文症状命中不佳：往 `tools/.skill-aliases.json` 加词（键为 skill 名）
- 每次「本该查却没查」：追加一条到 `memory/miss-log.jsonl`，索引顶部会显示

## 注意

技能已合并为 5 组（virtuoso / spectre / netlist / optimizer / search），细节在各组 rreferences/ 下；这些 skill 是**普通文件**，不是 agent 平台的插件技能：用文件读取的方式加载，不要指望自动调用。