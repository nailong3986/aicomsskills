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

## 技能结构：5 组入口 + references

30 个独立技能合并为 **5 个入口**，每个入口是一份薄的路由表（≤120 行），细节按主题放在
`references/` 下，加载哪份由入口决定。

| 组 | 管什么 | references（原技能） |
|---|---|---|
| **virtuoso** | 实时操作 Virtuoso：原理图/symbol/层次化 TB、浏览 cellview、数字导入、GUI 调试、license/显示/桥 | schematic-gen、analog-artist-symbol、cell-explore、digital-import、diag、skill-exec、virtuoso-gui-debug、verify-virtuoso-cli、tunnel-connect、virastack-auto-allow、skill-shell-gotchas、pstack-vcli |
| **spectre** | 仿真：DC/AC/tran/noise、Maestro、结果读取、扫描、画图、Verilog-A | sim-setup、sim-run、sim-measure、sim-sweep、sim-plot、maestro、maestro-read-results、veriloga |
| **netlist** | 网表卫生：补激励与分析、修模型路径、重生成、换 PDK、PSF 解析 | spectre-netlist-gotchas、spectre-netlist-template、ocean-netlist-regen、porting-skill |
| **optimizer** | 从指标到尺寸：指标分解、拓扑选择、gm/Id 初值、闭环搜索 | circuit-optimizer、gm-over-id、amp-copilot、spec-driven-circuit-design |
| **search** | 查东西与修库：症状路由、索引、失误日志、技能审计、历史进化 | skill-review、history-evolve |

设计意图来自 [virtuoso-bridge-lite](https://github.com/Arcadia-1/virtuoso-bridge-lite) 的“薄入口 + references”：
代理先读入口，命中任务再读一份 reference，避免把整套手册塞进上下文。

每个 reference 旁边的 `<name>.zh-CN.md` 是对应的中文版（给人读，代理可只用英文）。


## `schematic-gen` 的改动（本仓库的主要修改）

原版只讲「怎么放器件、怎么连线」。本版重写后加入了三块实战内容：

1. **层次化交付为强制形态** —— DUT 原理图 + `symbol` 视图 + `_tb` 测试台三段式；负载电容放测试台而非 DUT 内部；`vdc` 的 AC 激励用 `acm=1`；每次 AC 后过**极性闸门**（`value(phase(VF("/vout")) 1)` ≈ 0°，180° 说明输入接反）。
2. **`BOOT` 段：环境自举** —— license(5288) → Virtuoso(`DISPLAY=:0` + `LD_LIBRARY_PATH`) → vcli bridge(37145) 三步；缺一个先修环境，不要怀疑电路。附 IC617 下截图/窗口/对话框的坑（`vcli window screenshot` 不可用、模态框会吞掉 `plot()`）。
3. **指标驱动的参数优化** —— 先写公式定边界（如二极管负载 `Av ∝ √((W/L)₁/(W/L)₃)`），再用黄金分割 + 坐标下降，把 Spectre 当目标函数，**并把偏置/工作点纳入搜索维度**（实测：只调尺寸卡在 9.74 dB，抬高 VCM 后突破到 10.00 dB）。

## design_cases/ —— 设计用例库（数据资产，不是 skill）

skill 是**怎么做事**的操作手册；用例是**做过什么、结果如何**的证据。两者互补：

```
skills/            过程知识：命令、坑、判据、闭环流程
design_cases/      结果知识：每个设计的目标、起始尺寸、迭代轨迹、逐 corner 实测、结论
tools/             把“症状”路由到 skill 的脚本
memory/            “本该查却没查”的事故
```

### 目录内容

| 文件 | 作用 |
|---|---|
| `design_cases/README.md` | 用例 JSON 的字段规范 + 工具用法 |
| `design_cases/case_record.py` | 记录器：读 PSF 目录 → 算指标 → 追加迭代 → 判定 PASS/FAIL（**自包含，无外部依赖**） |
| `design_cases/<case_id>.json` | 每个设计一份：`targets` / `corners` / `start_sizes` / `iterations[]` / `outcome` / `lessons` |
| `design_cases/reference/*.md` | 从 GitHub 抓的参考电路档案（骨架、实测指标、作者已知问题） |

### 内置用例（截至 2026-12）

| 用例 | 状态 | 拓扑 |
|---|---|---|
| `two-stage-miller-nmos-input` | PASS | NMOS 输入 + PMOS 镜像 + PMOS 共源 + Miller Cc |
| `diode-load-diffamp` | PASS | MOS 二极管负载差分对 + 输出泄放电流源 |
| `two-stage-miller-pmos-input` | FAIL | 参考电路重构（PMOS 输入镜像版），6/7 corner，差 0.16 dB |
| `ota5t-single-stage` | FAIL | 五管 OTA 单级，热角增益 27.8 dB |

### 怎么用

```bash
python design_cases/case_record.py list
python design_cases/case_record.py show --case ota5t-single-stage
# 有新 PSF 时（<psf-root>/<prefix>tt_27_1.8/{*.ac,dcOp.dc}）：
python design_cases/case_record.py record --case <id> --psf <psf-root> --prefix <prefix>     --change "M5 8u -> 16u" --note "尾电流加倍"
```

### 为什么值得单独放

- 用例里的 `iterations[]` 是“**哪一步改动让指标怎么变**”的因果链，比任何教程都直接；
- `lessons` 是从失败里提炼的可迁移结论（例如“单级 5T 增益天花板 40–50 dB，调 W 无效”）；
- 失败用例（`status: FAIL` + `alternate_verdict`）保留判据的真实边界，不把“刚好通过”伪装成设计成功。

## 来源与致谢

skill 库基于 [deanyou/virtuoso-cli](https://github.com/deanyou/virtuoso-cli)（MIT）整理，`schematic-gen` 及其规则、路由工具、失误日志由本仓库作者重写/新增。原始版权与许可见 `LICENSE`、`NOTICE`。

## 许可

MIT。见 [LICENSE](LICENSE)。