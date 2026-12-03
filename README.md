# virtuoso-skills

面向 **Cadence Virtuoso / Spectre** 模拟集成电路设计的 agent skill 库，附带一个「症状 → skill」路由工具。

这些 skill 不是给人看的教程，而是给 AI agent 在真实 EDA 环境里干活时读的操作手册：里面写的是具体命令、API 签名、返回码，以及**踩过的坑**。

## 里面有什么

```
skills/            30 个 skill（每个目录一个 SKILL.md，部分带脚本/参考/示例）
tools/
  skill_router.py  索引构建 + 中文症状路由
  SKILLS_INDEX.md  30 个 skill 的总览表（含失误复盘区）
  .skill-aliases.json  中文症状词 → skill 的别名表
memory/
  miss-log.jsonl   「本该查却没查」的事故记录
CLAUDE.md          工作区强制规则（1% 规则 + 症状速查表 + 红旗思维清单）
```

## 怎么用

```bash
# 1. 建索引（新增/修改 skill 后跑一次）
python tools/skill_router.py build

# 2. 遇到问题时先路由，再动手
python tools/skill_router.py route "截图截到错窗口 模态框挡住"
#   [38] virtuoso-gui-debug   .claude/skills/virtuoso-gui-debug/SKILL.md

# 3. 看总览
python tools/skill_router.py list
```

把 `CLAUDE.md` 放到你的工作区根目录，agent 就会在动手前先查 skill，而不是现场试错。

## skill 分类

| 用途 | skill |
|---|---|
| 画图 / 建库 | `schematic-gen`、`analog-artist-symbol`、`cell-explore`、`digital-import` |
| 仿真 | `sim-setup`、`sim-run`、`sim-sweep`、`sim-measure`、`spectre-netlist-gotchas`、`spectre-netlist-template`、`ocean-netlist-regen`、`maestro`、`maestro-read-results` |
| 优化 / 设计方法 | `circuit-optimizer`、`gm-over-id`、`amp-copilot`、`spec-driven-circuit-design`、`veriloga` |
| 环境 / 连接 / GUI | `tunnel-connect`、`verify-virtuoso-cli`、`diag`、`virtuoso-gui-debug`、`virastack-auto-allow`、`pstack-vcli` |
| 元技能 | `skill-exec`、`skill-review`、`skill-shell-gotchas`、`history-evolve`、`porting-skill` |
| 共享资料 | `_shared`、`references` |

## `schematic-gen` 的改动（本仓库的主要修改）

原版只讲「怎么放器件、怎么连线」。本版重写后加入了三块实战内容：

1. **层次化交付为强制形态** —— DUT 原理图 + `symbol` 视图 + `_tb` 测试台三段式；负载电容放测试台而非 DUT 内部；`vdc` 的 AC 激励用 `acm=1`；每次 AC 后过**极性闸门**（`value(phase(VF("/vout")) 1)` ≈ 0°，180° 说明输入接反）。
2. **`BOOT` 段：环境自举** —— license(5288) → Virtuoso(`DISPLAY=:0` + `LD_LIBRARY_PATH`) → vcli bridge(37145) 三步；缺一个先修环境，不要怀疑电路。附 IC617 下截图/窗口/对话框的坑（`vcli window screenshot` 不可用、模态框会吞掉 `plot()`）。
3. **指标驱动的参数优化** —— 先写公式定边界（如二极管负载 `Av ∝ √((W/L)₁/(W/L)₃)`），再用黄金分割 + 坐标下降，把 Spectre 当目标函数，**并把偏置/工作点纳入搜索维度**（实测：只调尺寸卡在 9.74 dB，抬高 VCM 后突破到 10.00 dB）。

## 来源与致谢

skill 库基于 [deanyou/virtuoso-cli](https://github.com/deanyou/virtuoso-cli)（MIT）整理，`schematic-gen` 及其规则、路由工具、失误日志由本仓库作者重写/新增。原始版权与许可见 `LICENSE`、`NOTICE`。

## 许可

MIT。见 [LICENSE](LICENSE)。