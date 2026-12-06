# virtuoso-cli skill 库

**给 AI agent 用的 Cadence Virtuoso / Spectre 模拟集成电路设计技能包**：5 组技能 + 症状路由 +
工具（vcli）+ 4 个真实设计用例。对话里说“帮我画个两级运放”或“DAC 输出不对”，agent 能从这里查到
该怎么做，而不是从头试错。

> 技能不是给人看的教程，而是 agent 在真实 EDA 环境里干活时读的操作手册：具体命令、参数名、返回码，
> 以及**踩过的坑**。每条规则背后都有一次失败。

## 快速开始

```bash
git clone https://github.com/nailong3986/aicomsskills.git
cd aicomsskills

python scripts/skill_router.py route "仿真增益不够 相位裕度低"
#   [ 36] optimizer   skills/optimizer/SKILL.md
#   然后按入口表读 references/circuit-optimizer.md

python -m unittest discover -s tests -v     # 13 个离线自检，不需要 Cadence
```

## 里面有什么

```
skills/                5 组技能，每组 SKILL.md（≤120 行入口）+ references/（细节）
scripts/skill_router.py         中文症状 → 技能路由（build 生成索引，route 查询）
SKILLS_INDEX.md        5 组一览（生成物，按需读）
.skill-aliases.json    中文症状词表
memory/                “本该查却没查”的事故记录 + 渲染出的复盘
design_cases/          4 个设计用例：目标、起始尺寸、迭代轨迹、逐 corner 实测、结论
docs/adr/              3 个关键决策的记录
tests/                 13 个离线自检（结构 / 链接 / 路由 / schema / 编码）
src/                   vcli 的 Rust 源码（要改工具或重新编译时用）
resources/             运行时资源：ramic_bridge.il（桥加载器）、X11 工具、daemon 二进制
AGENTS.md              工作规则：范围、1% 规则、授权边界、交付口径
```

## 5 组技能

| 组 | 管什么 |
|---|---|
| **virtuoso** | 实时操作：画原理图、建 symbol、搭层次化 TB、浏览 cellview、数字导入、GUI 调试、license/显示/桥接 |
| **spectre** | 仿真：DC/AC/tran/noise、Maestro、结果读取、扫描、出图、Verilog-A |
| **netlist** | 网表卫生：补激励与分析、修模型路径、重生成、换 PDK、PSF 解析 |
| **optimizer** | 从指标到尺寸：指标分解、拓扑选择、gm/Id 初值、闭环搜索 |
| **search** | 查东西与修库：症状路由、索引、失误日志、技能审计、历史进化 |

**入口只放路由表与铁律，细节在 `references/`。** agent 先读入口，命中任务再读一份参考——
比把整本手册塞进上下文便宜 60%。

每份英文参考旁边都有 `<name>.zh-CN.md` 中文版（给人读）。

## 症状 → 技能

```bash
python scripts/skill_router.py route "截图截到错窗口 模态框挡住"
#   [ 18] virtuoso    skills/virtuoso/SKILL.md
```

路由是词频匹配，不是语义检索。没命中会落到 `no match`，把缺的词补进 `.skill-aliases.json` 即可。
`route` 检测到 `SKILL.md` 比索引新会自动重建。

## 设计用例：这是本库最独特的部分

skill 教“怎么做”，用例记“做过什么、结果如何、为什么”。每个用例一份 JSON：

```json
{ "targets": {...}, "corners": [...], "start_sizes": {...},
  "iterations": [{"step": 1, "change": "...", "worst": {...}, "status": "FAIL"}, ...],
  "outcome": {"status": "FAIL", "min_gain_db": 69.84, "alternate_verdict": {...}},
  "lessons": [...] }
```

| 用例 | 状态 | 拓扑 | 一句话 |
|---|---|---|---|
| `two-stage-miller-nmos-input` | PASS | 两级 Miller | 75.3–79.8 dB，7/7 corner |
| `diode-load-diffamp` | PASS | 单级二极管负载 | 加泄放电流源后由 3/7 转 7/7 |
| `two-stage-miller-pmos-input` | FAIL | 两级（PMOS 输入） | 6/7，差 0.16 dB，保留为上限样本 |
| `ota5t-single-stage` | FAIL | 五管 OTA | 热角 27.8 dB；证明调 W 无效 |

**失败用例故意保留。** 判据不达标时写 `alternate_verdict`，不改 `targets`——否则等于把“刚好通过”
伪装成设计成功，抹掉了拓扑的真实上限。

```bash
python design_cases/case_record.py list
python design_cases/case_record.py show --case ota5t-single-stage
```

## 交付口径

设计不是“画完”就算完：

- **7 个 corner**（tt/ss/ff/sf/fs × −40/27/125 ℃ × VDD ±10%）全部达标，附迭代轨迹；
- **层次化形态**：DUT 原理图 + symbol + `_tb`（负载电容在 TB，补偿在 DUT）；
- **极性闸门**：`phase(VF("/vout")) ≈ 0°`，180° 说明输入接反；
- **DC 工作点**：输出居中、器件饱和。

报告里分开写「离线已验证」与「真机已验证」——测试通过不代表电气结果等价。

## 工作规则

见 [AGENTS.md](AGENTS.md)：1% 规则（有 1% 相关就先查技能）、授权边界（删/替换 cellview 需明确授权）、
禁止事项（手改网表当交付、改判据迁就结果、自动点掉来源不明的对话框）。

决策记录见 [docs/adr/](docs/adr/)：为什么禁止手改网表、用例为什么记轨迹、单级增益天花板在哪。

## 依赖

技能里的命令来自 [deanyou/virtuoso-cli](https://github.com/deanyou/virtuoso-cli)（MIT）：`vcli-admin` 命令行、
daemon、加载进 Virtuoso 的 `ramic_bridge.il`。本仓库已包含其源码与运行资源，可自行 `cargo build --release`；
纯阅读本库不需要任何依赖。

## 来源与许可

- vcli 工具与其原始技能文档来自 [deanyou/virtuoso-cli](https://github.com/deanyou/virtuoso-cli)（MIT），版权归原作者；
- `skills/` 的 5 组结构、`schematic-gen` 的重写、`scripts/skill_router.py`、`memory/`、`design_cases/`、
  `docs/adr/`、`tests/` 由本仓库作者新增；
- 详见 [LICENSE](LICENSE) 与 [NOTICE](NOTICE)。

## 语言

叙述用中文，专业术语保留英文（netlist、spectre、AC、PM、corner、signoff）。