# virtuoso-cli 仓库补充规则

工作区通则见 [../AGENTS.md](../AGENTS.md)——范围、1% 规则、授权边界、验证口径都在那里。本文件只写这个仓库特有的部分，不重复通则。

## 结构

| 路径 | 内容 |
|---|---|
| `src/` | vcli 的 Rust 源码（`vcli-admin`、daemon、bridge 加载器） |
| `.agents/skills/` | **技能源**：5 组（virtuoso / spectre / netlist / optimizer / search），入口 `SKILL.md` + `references/` |
| `scripts/skill_router.py` | 中文症状 → 技能路由 |
| `SKILLS_INDEX.md` | 5 组一览 + 高频失误汇总（生成物，**按需读**，不要默认加载） |
| `.skill-aliases.json`、`.skills-index.json` | 别名表与机器索引（生成物） |
| `memory/miss-log.jsonl` | “本该查却没查”的原始记录；`build` 时渲染成 `memory/RECENT-MISTAKES.md`（索引里只留一行指针） |
| `resources/` | 桥接与 X11 工具共用的资源（`ramic_bridge.il`、`x11_dismiss_dialog.py`） |

## 改技能的规则

只编辑 `.agents/skills/`，然后同步到 `_publish/virtuoso-skills/skills/`。手工同步漏过一次（中文版只进了一棵），
发布仓库的 `tests/test_links.py` 会抓这类漂移。

入口只放路由表与铁律（≤120 行），细节写进 `references/`；新增 reference 必须在入口里被链接，否则算孤儿。

改完跑：

```bash
python scripts/skill_router.py build          # 提交前手动跑一次，索引要入库
cd ../_publish/virtuoso-skills && python -m unittest discover -s tests
```

`route` 会在检测到 `SKILL.md` 比索引新时自动重建；但入库的 `SKILLS_INDEX.md` 仍要手动 `build`，CI 会比对它是否过期。
路由没命中：把症状词补进 `.skill-aliases.json`。发生“本该查却没查”：往 `memory/miss-log.jsonl` 加一行。