# 近期「本该查却没查」事故

由 `memory/miss-log.jsonl` 生成，`skill_router.py build` 时刷新。用途：动手前扫一眼，看看同类问题以前是怎么被绕过去的。

- 2026-12-03 · **spectre-netlist-gotchas** ← 裸 Spectre 反复试 PSF 格式（二进制读不出才想到 -format psfascii）
- 2026-12-03 · **即时上报并恢复其余 skill** ← 发现 .claude/skills 里 12 个目录全为空，只补了自己那一个 skill 就继续干活
- 2026-12-03 · **sim-plot** ← Bode 增益相位图用 Pillow 手画坐标轴与对数刻度
- 2026-12-03 · **virtuoso-gui-debug** ← ViVA 窗口被模态框「Select Waveform Database」挡住、截图截到错窗口、连续十几次手工试错

注：条目里的旧技能名（如 `virtuoso-gui-debug`、`sim-plot`）现已是 5 组技能里的 reference 文件，用 router 查询会给出新位置与新组名。
