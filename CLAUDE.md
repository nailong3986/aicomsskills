# virtuoso-cli 工作区规则

范围：`virtuoso-cli` 仓库本身——vcli 工具源码与技能库。设计交付（原理图、仿真、报告）在工作区上一层，
规则见 `../CLAUDE.md`。本仓库不含 PDK 模型库，也不含工艺数据。

## 仓库结构

| 路径 | 内容 |
|---|---|
| `src/` | vcli 的 Rust 源码（`vcli-admin`、daemon、bridge 加载器） |
| `.claude/skills/` | **技能源**：5 组（virtuoso / spectre / netlist / optimizer / search） |
| `.agents/skills/` | 同上的镜像，供另一类客户端扫描；只做复制，不单独编辑 |
| `scripts/skill_router.py` | 中文症状 → 技能路由 |
| `SKILLS_INDEX.md`、`.skill-aliases.json`、`.skills-index.json` | 索引与别名表，由 router 生成 |
| `memory/miss-log.jsonl` | “本该查却没查”的事故记录 |
| `resources/` | 桥接与被 X11 工具共用的资源（`ramic_bridge.il`、`x11_dismiss_dialog.py` 等） |
| `archive/legacy-30/` | 合并前的 30 个独立技能，只读保留 |

## 在这里工作

技能是**仓库文件**，不是 DSH 插件 skill。`skill` 工具调用会返回 `unknown skill`；必须按路径读文件。

```bash
python scripts/skill_router.py route "<用中文描述现象或要做的事>"
```

命中后先说明 `Using <group>/<reference> to <purpose>`，再按该参考执行。若路由返回 `no match`，
直接读 `SKILLS_INDEX.md`，并在事后把缺的词补进 `.skill-aliases.json`。

规则只有一条：**动手前先查**。存在 1% 的相关可能就去查——查的成本是 30 秒，不查的成本在
`memory/miss-log.jsonl` 里有记录（例如手工点窗口、用 Pillow 画 Bode 图，而脚本一直在仓库里）。

改技能时：只编辑 `.claude/skills/`，然后复制到 `.agents/skills/`。两棵树内容必须一致；
手工同步已经漏过一次（中文版只进了一棵），现在发布仓库的 `tests/test_links.py` 会抓这类漂移。

## 边界

需要**明确授权**才能做：

- 删除或替换一个已存在的 cellview；
- 覆盖用户已有的设计（`create()` 不是删除许可）；
- 对别人的共享 CIW 执行重载、purge 或重启 daemon。

始终不做：

- 把手改过的网表当交付物（探索可以，交付必须由原理图 `netlist --recreate` 生成）；
- 为了让结果通过而修改判据（`targets` 不动，写 `alternate_verdict`）；
- 自动点掉来源不明的对话框——交给用户；
- 把凭据、令牌、PDK 模型库提交进仓库。

## 只读相关参考

按任务读一份，不要整库通读。入口文件是各组的 `SKILL.md`（≤120 行），细节在其 `references/`。

| 要做的事 | 组 | 第一个参考 |
|---|---|---|
| 环境不通：license、显示、连接、隧道 | virtuoso | `schematic-gen/environment.md`、`tunnel-connect.md` |
| 画原理图、建 symbol、搭层次化 TB | virtuoso | `schematic-gen.md` |
| 截图、窗口、对话框、点击回放 | virtuoso | `virtuoso-gui-debug.md`、`diag.md` |
| 浏览库/单元/实例/网络，导入数字或 PDK 产物 | virtuoso | `cell-explore.md`、`digital-import.md` |
| 跑 DC/AC/tran、量指标、画波形 | spectre | `sim-setup.md` → `sim-run.md` → `sim-measure.md` |
| 网表缺分析、模型路径断、换 PDK | netlist | `spectre-netlist-template.md`、`ocean-netlist-regen.md` |
| 指标不达标、定尺寸、拓扑选择 | optimizer | `spec-driven-circuit-design.md`、`circuit-optimizer.md` |
| 路由不到、技能要审计、经验要沉淀 | search | `skill-review.md`、`history-evolve.md` |

## 验证

离线（不需要 Cadence）在发布仓库根目录跑：

```bash
python -m unittest discover -s tests -v     # 结构、链接、路由、用例 schema、编码
python tools/skill_router.py build          # 索引不漂移
```

真机（需要 Virtuoso 会话）才算数：`vcli session list` 至少一条 → `schematic check` 为 `(0 0)` →
极性 `phase ≈ 0°` → 7 个 corner 全绿。

报告里分开写「离线已验证」与「真机已验证」。测试套件通过不代表电气结果等价。

## 维护

- 改完技能：`python scripts/skill_router.py build`，再同步镜像树；
- 路由没命中：把症状词补进 `.skill-aliases.json`；
- 发生「本该查却没查」：追加一行到 `memory/miss-log.jsonl`，下次 build 会在索引顶部汇总。