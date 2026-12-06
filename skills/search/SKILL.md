---
name: search
description: Find the right knowledge or fix the library itself — route a symptom to the right skill with the router, read the index and aliases, mine the miss-log for recurring mistakes, audit a SKILL.md against the spec, and evolve skills from session history. Use before acting (1% rule), and when a skill is wrong, stale or missing.
---

# Search

Two jobs: **find** (symptom → right reference) and **maintain** (skills that are wrong or missing).

## 1% rule

If there is even a 1% chance a skill covers the task, look it up **before** acting. The cost of a lookup is
seconds; the cost of not looking was, in this repository, an afternoon spent fighting a GUI that a skill already
solved.

```bash
python tools/skill_router.py route "截图截到错窗口 模态框挡住"
#   [38] virtuoso   skills/virtuoso/references/virtuoso-gui-debug.md
```

Or read `tools/SKILLS_INDEX.md` directly. Chinese symptom words live in `tools/.skill-aliases.json`.

## Symptom → group

| Symptom | Group | First reference |
| --- | --- | --- |
| cellview won't open, lock, dialog deadlock | `virtuoso` | diag.md |
| screenshot / window / click replay | `virtuoso` | virtuoso-gui-debug.md |
| connection refused, empty session | `virtuoso` | tunnel-connect.md |
| license error, bridge not up | `virtuoso` | schematic-gen/environment.md |
| draw, symbol, wire, sizing | `virtuoso` | schematic-gen.md |
| run DC/AC/tran, measure, plot | `spectre` | sim-setup → sim-run → sim-measure |
| Maestro session, read results | `spectre` | maestro.md / maestro-read-results.md |
| netlist missing analyses, model path, stale | `netlist` | spectre-netlist-template.md / ocean-netlist-regen.md |
| PSF parse, SFE-xxx | `netlist` | spectre-netlist-gotchas.md |
| specs infeasible, sizing plateau | `optimizer` | spec-driven-circuit-design.md / circuit-optimizer.md |

## Maintain

| Task | Read |
| --- | --- |
| audit one SKILL.md against the spec (length, frontmatter, structure) | [skill-review.md](references/skill-review.md) |
| evolve skills from session history (failure/correction/gap signals) | [history-evolve.md](references/history-evolve.md) |

After any skill change: `python tools/skill_router.py build`. After any "should have looked it up" incident:
append one line to `memory/miss-log.jsonl` — the index prints the recurring categories on the next build.

Chinese manuals sit next to each reference as `<name>.zh-CN.md` (human-facing; agents can stay on the English file).
