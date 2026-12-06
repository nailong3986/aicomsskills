# Skills Index (generated — do not edit by hand)

5 skills. Regenerate: `python scripts/skill_router.py build`.

## 最近「本该查却没查」的事故（先看这段）

- 2026-12-03 · **spectre-netlist-gotchas** ← 裸 Spectre 反复试 PSF 格式（二进制读不出才想到 -format psfascii）
- 2026-12-03 · **即时上报并恢复其余 skill** ← 发现 .claude/skills 里 12 个目录全为空，只补了自己那一个 skill 就继续干活
- 2026-12-03 · **sim-plot** ← Bode 增益相位图用 Pillow 手画坐标轴与对数刻度
- 2026-12-03 · **virtuoso-gui-debug** ← ViVA 窗口被模态框「Select Waveform Database」挡住、截图截到错窗口、连续十几次手工试错

这几条就是本索引存在的理由：症状先路由，再动手。

注：上面出现的旧技能名（如 virtuoso-gui-debug、sim-plot）现已是 5 组技能里的 reference 文件；用 router 查询会给出新位置与新组名。


| skill | 何时用（症状/触发） | 文件 |
|---|---|---|
| `netlist` | Generate, regenerate, clean, patch and parse Spectre netlists — add stimuli and analyses to a bare subcircuit, fix ADE model-path breakage, recover... | .agents/skills/netlist/SKILL.md |
| `optimizer` | Decide and size analog circuits from specs — decompose system requirements into block/transistor targets, pick a topology, set initial W/L from gm/... | .agents/skills/optimizer/SKILL.md |
| `search` | Find the right knowledge or fix the library itself — route a symptom to the right skill with the router, read the index and aliases, mine the miss-... | .agents/skills/search/SKILL.md |
| `spectre` | Run and read Cadence Spectre simulations — DC, AC, transient, noise, PSS/pnoise — standalone from a netlist or through Maestro/ADE, and turn PSF ou... | .agents/skills/spectre/SKILL.md |
| `virtuoso` | Operate Cadence Virtuoso through vcli — draw and edit schematics, symbols, hierarchical testbenches; browse cellviews; import digital/PDK products;... | .agents/skills/virtuoso/SKILL.md |
