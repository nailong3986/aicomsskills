# virtuoso-cli —— 一个自包含的模拟设计技能包

用 Cadence Virtuoso / Spectre 做模拟集成电路设计与签核：原理图、层次化 testbench、PVT corner 签核，
并把每次设计的因果链记成用例。

## 包里有什么

| 路径 | 内容 |
|---|---|
| `skills/` | **技能主体**：5 组（virtuoso / spectre / netlist / optimizer / search），每组 `SKILL.md` 入口 + `references/` 细节 |
| `scripts/skill_router.py` | 中文症状 → 技能路由；`build` 生成索引，`route` 查询 |
| `.skill-aliases.json` | 中文症状词表（可编辑，键为组名） |
| `SKILLS_INDEX.md` | 5 组一览（生成物，按需读） |
| `.skills-index.json` | router 的机器索引（生成物） |
| `memory/miss-log.jsonl` | “本该查却没查”的原始记录；`build` 时渲染成 `memory/RECENT-MISTAKES.md` |
| `tests/` | 13 个离线 smoke test，不需要 Cadence |
| `src/` | vcli 的 Rust 源码（要改工具或重新编译时才需要） |
| `resources/` | 运行时资源：`ramic_bridge.il`（桥加载器）、`x11_dismiss_dialog.py`、daemon 二进制 |

## 开始工作前：先查技能

技能是**仓库文件**，不是 DSH 插件 skill——`skill` 工具加载不了它们，必须按路径读。

```bash
python scripts/skill_router.py route "<用中文描述现象或要做的事>"
```

命中后说明 `Using <group>/<reference> to <purpose>`，再按该参考执行。若返回 `no match`，直接读
`SKILLS_INDEX.md`，并事后把缺的词补进 `.skill-aliases.json`。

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
python -m unittest discover -s tests -v     # 结构、链接、路由、schema、编码
python scripts/skill_router.py build        # 索引不漂移
```

真机（需要 Virtuoso 会话）才算数：`vcli session list` 至少一条 → `schematic check` 为 `(0 0)` →
极性 `phase ≈ 0°` → 7 个 corner 全绿。

## 改技能

只编辑 `skills/`。入口只放路由表与铁律（≤120 行），细节写进 `references/`；新增 reference 必须在
入口里被链接，否则测试会报孤儿。改完跑上面两条命令。

## 语言

叙述用中文，专业术语保留英文（netlist、spectre、AC、PM、corner、signoff）。