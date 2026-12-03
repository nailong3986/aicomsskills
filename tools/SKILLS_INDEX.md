# Skills Index (generated — do not edit by hand)

30 skills. Regenerate: `python scripts/skill_router.py build`.

## 最近「本该查却没查」的事故（先看这段）

- 2026-12-03 · **spectre-netlist-gotchas** ← 裸 Spectre 反复试 PSF 格式（二进制读不出才想到 -format psfascii）
- 2026-12-03 · **即时上报并恢复其余 skill** ← 发现 .claude/skills 里 12 个目录全为空，只补了自己那一个 skill 就继续干活
- 2026-12-03 · **sim-plot** ← Bode 增益相位图用 Pillow 手画坐标轴与对数刻度
- 2026-12-03 · **virtuoso-gui-debug** ← ViVA 窗口被模态框「Select Waveform Database」挡住、截图截到错窗口、连续十几次手工试错

这几条就是本索引存在的理由：症状先路由，再动手。


| skill | 何时用（症状/触发） | 文件 |
|---|---|---|
| `amp-copilot` | Amplifier design copilot — topology selection, sizing via gm/Id lookup tables, PVT corner validation, and process-portable design. Use when designi... | .claude/skills/amp-copilot/SKILL.md |
| `analog-artist-symbol` | 按真实接口、网表与拓扑绘制紧凑可读的模拟电路功能 SVG symbol，并回迁为
Cadence Virtuoso 原生 symbol。用于 symbol 生成、审阅、改造和 SVG→OA 转换。 | .claude/skills/analog-artist-symbol/SKILL.md |
| `cell-explore` | Explore Virtuoso cellviews - list libraries, cells, instances, nets, layers, and hierarchy. Use when browsing a design, understanding circuit topol... | .claude/skills/cell-explore/SKILL.md |
| `circuit-optimizer` | Bayesian optimization for circuit auto-tuning — closed-loop optimizer where Codex acts as the BO engine. Sweeps gm/Id + L parameters, runs Spectre,... | .claude/skills/circuit-optimizer/SKILL.md |
| `diag` | Read-only diagnostics for stuck Virtuoso state via `vcli diag ...`.
Use when: (1) a cellview won't open and you suspect `.cdslck` lock conflicts,
(... | .claude/skills/diag/SKILL.md |
| `digital-import` | Import P&R (Genus + Innovus) products into Virtuoso: GDS layout, Verilog
schematic/symbol, power labels, and label restyling. Four-step pipeline dr... | .claude/skills/digital-import/SKILL.md |
| `gm-over-id` | gm/Id methodology for analog IC design — transistor sizing via lookup table approach. Use when designing amplifiers, current mirrors, OTAs, or any ... | .claude/skills/gm-over-id/SKILL.md |
| `history-evolve` | Evolve skills from vcli session history. Use when:
(1) user says "根據歷史進化技能" / "evolve skills from history" / "覆盤技能",
(2) after a debugging session ... | .claude/skills/history-evolve/SKILL.md |
| `maestro` | Maestro (ADE Assembler) session management and simulation. Use when: running simulations via Maestro, configuring tests/analyses/outputs, updating ... | .claude/skills/maestro/SKILL.md |
| `maestro-read-results` | Read Maestro/ADE simulation output values directly from PSF binary files — no Virtuoso GUI
or bridge required. Parses maestro.sdb + active.state XM... | .claude/skills/maestro-read-results/SKILL.md |
| `ocean-netlist-regen` | Fix Ocean SKILL simulation failures after schematic edits. Use when:
(1) run() returns nil in <1s with no spectre.out, (2) createNetlist() returns ... | .claude/skills/ocean-netlist-regen/SKILL.md |
| `porting-skill` | Port circuit simulation setups from one PDK or process technology to another.
Use this skill whenever migrating Maestro/ADE sessions, Ocean setup s... | .claude/skills/porting-skill/SKILL.md |
| `pstack-vcli` | Evidence-driven investigation, design, bug fixing, refactoring, and review of the virtuoso-cli repository, adapted from pstack. Use for vcli engine... | .claude/skills/pstack-vcli/SKILL.md |
| `schematic-gen` | Generate Cadence Virtuoso schematics (opamps, differential pairs, bias) via vcli — compact layout, real wires, hierarchical testbench (DUT + symbol... | .claude/skills/schematic-gen/SKILL.md |
| `sim-measure` | Extract waveform measurements from Virtuoso simulation results. Use when measuring voltage, current, gm, gm/Id, bandwidth, settling time, or any si... | .claude/skills/sim-measure/SKILL.md |
| `sim-plot` | Visualize Virtuoso simulation results as matplotlib charts. Use after:
(1) sim sweep — line plot of measurements vs swept variable,
(2) sim corner ... | .claude/skills/sim-plot/SKILL.md |
| `sim-run` | Run circuit simulation (DC, tran, AC) on Virtuoso. Use when executing Spectre simulation, running analysis, or checking simulation results. | .claude/skills/sim-run/SKILL.md |
| `sim-setup` | Set up Virtuoso simulation with Ocean SKILL. Use when configuring simulator, design target, model files, or design variables before running simulat... | .claude/skills/sim-setup/SKILL.md |
| `sim-sweep` | Run parameter sweeps and PVT corner simulations on Virtuoso. Use when sweeping design variables, running corner analysis, or characterizing circuit... | .claude/skills/sim-sweep/SKILL.md |
| `skill-exec` | Execute SKILL code on Virtuoso. Use when running SKILL expressions, querying cellview data, listing libraries/cells, or interacting with Virtuoso p... | .claude/skills/skill-exec/SKILL.md |
| `skill-review` | Audit a Codex skill file against the official skills specification. Use when the user asks to review, audit, or check a skill for spec compliance, ... | .claude/skills/skill-review/SKILL.md |
| `skill-shell-gotchas` | Critical SKILL language gotchas when integrating with shell/IPC in Cadence Virtuoso.
Use when: (1) ipcBeginProcess exits with state=127 (command no... | .claude/skills/skill-shell-gotchas/SKILL.md |
| `spec-driven-circuit-design` | Spec-driven analog circuit design — decompose system specs into block/transistor-level requirements, validate feasibility via simulation, and itera... | .claude/skills/spec-driven-circuit-design/SKILL.md |
| `spectre-netlist-gotchas` | Critical Spectre netlist-mode gotchas for standalone simulation (no Virtuoso ADE).
Use when: (1) writing Spectre testbench .scs files with `simulat... | .claude/skills/spectre-netlist-gotchas/SKILL.md |
| `spectre-netlist-template` | Add stimulus and analysis templates to a Spectre netlist that has no excitation.
Use when: (1) Ocean/ADE-generated netlist has no testbench wrapper... | .claude/skills/spectre-netlist-template/SKILL.md |
| `tunnel-connect` | Connect to Virtuoso via SSH tunnel or local bridge. Use when setting up Virtuoso connection, starting the bridge, or troubleshooting connectivity i... | .claude/skills/tunnel-connect/SKILL.md |
| `verify-virtuoso-cli` | Behavior verification for vcli, the Rust CLI bridge that drives Cadence Virtuoso over SKILL, X11 and Spectre. Use for /verify-virtuoso-cli, 'prove ... | .claude/skills/verify-virtuoso-cli/SKILL.md |
| `veriloga` | Design, write, and debug Verilog-A behavioral models for Cadence Virtuoso/Spectre simulation. Use when creating Verilog-A modules (voltage sources,... | .claude/skills/veriloga/SKILL.md |
| `virastack-auto-allow` | 在运行中的 Cadence Virtuoso 会话里自动批准 ViraStack（Claude Code UI）的权限提示：模板匹配 "1 Allow / 2 Don't Allow" 弹窗并通过 vcli window action-x11 点击 Allow。 | .claude/skills/virastack-auto-allow/SKILL.md |
| `virtuoso-gui-debug` | 基于严格 JSON DSL 的可回放 Cadence Virtuoso GUI 调试技能，支持 fake / live (vcli) / local (xdotool) 三种执行器，用于 GUI 自动化回放、vcli 窗口操作与本地 X11 自动化。 | .claude/skills/virtuoso-gui-debug/SKILL.md |
