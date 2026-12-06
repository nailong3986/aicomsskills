# 模拟设计技能库（发布版）

用 Cadence Virtuoso / Spectre 做模拟集成电路设计与签核的技能库。整个目录可以拷走直接用，不依赖任何上级目录。

## 包里有什么

| 路径 | 内容 |
|---|---|
| `skills/` | **技能主体**：5 组（virtuoso / spectre / netlist / optimizer / search），每组 `SKILL.md` 入口 + `references/` 细节 |
| `tools/skill_router.py` | 中文症状 → 技能路由；`build` 生成索引，`route` 查询 |
| `tools/.skill-aliases.json` | 中文症状词表（可编辑，键为组名） |
| `tools/SKILLS_INDEX.md` | 5 组一览（生成物，按需读） |
| `memory/miss-log.jsonl` | “本该查却没查”的原始记录；`build` 时渲染成 `memory/RECENT-MISTAKES.md` |
| `design_cases/` | 设计用例：4 个真实设计的目标、起始尺寸、迭代轨迹、逐 corner 实测与结论 |
| `tests/` | 13 个离线 smoke test，不需要 Cadence |
| `docs/adr/` | 三个关键决策的来龙去脉 |

## 开始工作前：先查技能

技能是**文件**，不是插件 skill——`skill` 工具加载不了它们，必须按路径读。

```bash
python tools/skill_router.py route "<用中文描述现象或要做的事>"
```

命中后说明 `Using <group>/<reference> to <purpose>`，再按该参考执行。若返回 `no match`，直接读
`tools/SKILLS_INDEX.md`，并事后把缺的词补进 `tools/.skill-aliases.json`。

`route` 检测到 `SKILL.md` 比索引新会自动重建；要提交的 `SKILLS_INDEX.md` 仍需手动 `build`。

## 边界

**1% 规则。** 只要存在 1% 的相关可能，就先查技能再动手——查的成本约 30 秒；不查的代价记在
`memory/miss-log.jsonl`。“先问个澄清问题”“先探索一下目录”“先跑一条命令”也算动手。

需要**明确授权**才能做：

- 删除或替换一个已存在的 cellview；
- 覆盖用户已有的设计（`create()` 不是删除许可）；
- 对别人的共享 CIW 执行重载、purge 或重启 daemon。

始终不做：

- 把手改过的网表当交付物（探索可以，交付必须由原理图 `netlist --recreate` 生成）；
- 为了让结果通过而修改判据（`targets` 不动，写 `alternate_verdict`）；
- 自动点掉来源不明的对话框——交给用户；
- 把凭据、令牌、PDK 模型库提交进仓库。

## 交付口径

7 个 corner（tt/ss/ff/sf/fs × −40/27/125 ℃ × VDD ±10%）全部达标，附迭代轨迹；层次化形态
（DUT + symbol + `_tb`，负载电容在 TB，补偿在 DUT）；极性闸门 `phase(VF("/vout")) ≈ 0°`；
DC 工作点输出居中、器件饱和。

报告里分开写「离线已验证」与「真机已验证」。测试通过不代表电气结果等价。

## 验证这个包

```bash
python -m unittest discover -s tests -v     # 结构、链接、路由、用例 schema、编码
python tools/skill_router.py build          # 索引不漂移（CI 会比对）
```

## 依赖

技能里调用的命令来自 [virtuoso-cli](https://github.com/deanyou/virtuoso-cli)（MIT）：`vcli-admin` 命令行、
daemon、以及加载进 Virtuoso 的 `ramic_bridge.il`。没有它，涉及实时操作的部分无法执行；纯阅读本库不受影响。

## 改技能

只编辑 `skills/`。入口只放路由表与铁律（≤120 行），细节写进 `references/`；新增 reference 必须在入口里被
链接，否则测试会报孤儿。改完跑上面两条命令。

## 许可

MIT，见 `LICENSE` 与 `NOTICE`。

## 语言

叙述用中文，专业术语保留英文（netlist、spectre、AC、PM、corner、signoff）。