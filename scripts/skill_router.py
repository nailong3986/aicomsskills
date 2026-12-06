#!/usr/bin/env python3
"""Skill index + router for the virtuoso-cli skill library.

Why this exists: repo skills are plain files, not DSH-plugin skills, so they can
never auto-invoke. The only reliable trigger is a rule the agent reads (CLAUDE.md)
plus a cheap way to resolve "symptom -> skill". This script provides both.

Usage:
    python skill_router.py build            # regenerate index from every SKILL.md
    python skill_router.py route "截图截到错窗口"   # rank skills for a symptom
    python skill_router.py list             # print the index table
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # .../virtuoso-cli
SKILL_DIRS = [ROOT / ".claude" / "skills", ROOT / ".agents" / "skills", ROOT / "skills"]
OUT_MD = (ROOT / "tools" / "SKILLS_INDEX.md") if (ROOT / "tools").is_dir() else (ROOT / "SKILLS_INDEX.md")
OUT_JSON = ROOT / ".skills-index.json"
_alias_candidates = [ROOT / ".skill-aliases.json", ROOT / "tools" / ".skill-aliases.json"]
ALIAS_FILE = next((p for p in _alias_candidates if p.exists()), _alias_candidates[0])
MISS_LOG = ROOT / "memory" / "miss-log.jsonl"

TRIGGER_RE = re.compile(r"(TRIGGER|触发|何时使用|使用时机|适用场景|症状)", re.I)


def parse_frontmatter(text):
    meta = {}
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            lines = text[3:end].splitlines()
            i = 0
            while i < len(lines):
                raw = lines[i]
                m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", raw.strip())
                if not m:
                    i += 1
                    continue
                key, val = m.group(1), m.group(2).strip()
                if val in ("|", ">", "|-", ">-", "|+", ">+"):
                    # YAML block scalar: gather the following indented lines
                    block = []
                    i += 1
                    while i < len(lines) and (not lines[i].strip() or lines[i].startswith((" ", "\t"))):
                        block.append(lines[i].strip())
                        i += 1
                    sep = "\n" if val.startswith("|") else " "
                    val = sep.join(x for x in block if x)
                else:
                    i += 1
                meta[key] = val.strip().strip('"').strip("'")
    return meta


def collect():
    skills = {}
    for base in SKILL_DIRS:
        if not base.is_dir():
            continue
        for f in base.glob("*/SKILL.md"):
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            meta = parse_frontmatter(text)
            name = meta.get("name") or f.parent.name
            desc = meta.get("description", "")
            desc_zh = meta.get("description_zh", "")
            # trigger lines: explicit "TRIGGER on:" style, or the symptom lists
            triggers = []
            for line in text.splitlines():
                stripped = line.strip(" -")
                if TRIGGER_RE.search(stripped) and len(stripped) < 400:
                    triggers.append(stripped)
            entry = skills.get(name)
            if entry:                      # prefer the richer duplicate (.claude vs .agents)
                if len(desc) > len(entry["description"]):
                    entry.update(description=desc, description_zh=desc_zh)
            else:
                skills[name] = {
                    "name": name,
                    "description": desc,
                    "description_zh": desc_zh,
                    "triggers": triggers[:6],
                    "path": str(f.relative_to(ROOT)).replace("\\", "/"),
                    "lines": text.count("\n") + 1,
                }
    return dict(sorted(skills.items()))


def write_mistakes(misses):
    """把事故记录单独成文，避免污染索引。"""
    out = [
        "# 近期「本该查却没查」事故",
        "",
        "由 `memory/miss-log.jsonl` 生成，`skill_router.py build` 时刷新。用途：动手前扫一眼，"
        "看看同类问题以前是怎么被绕过去的。",
        "",
    ]
    for m in misses[-10:][::-1]:
        out.append(f"- {m.get('date', '?')} · **{m.get('should_have_used', '?')}** "
                   f"← {m.get('symptom', '')}")
    out += [
        "",
        "注：条目里的旧技能名（如 `virtuoso-gui-debug`、`sim-plot`）现已是 5 组技能里的 reference 文件，"
        "用 router 查询会给出新位置与新组名。",
        "",
    ]
    p = MISS_LOG.parent / "RECENT-MISTAKES.md"
    p.write_text("\n".join(out), encoding="utf-8", newline="\n")


def build():
    skills = collect()
    aliases = {}
    if ALIAS_FILE.exists():
        try:
            aliases = json.loads(ALIAS_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            aliases = {}
    for name, s in skills.items():
        s["aliases"] = aliases.get(name, [])
    OUT_JSON.write_text(json.dumps(skills, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")

    rows = ["# Skills Index (generated — do not edit by hand)", "",
            f"{len(skills)} skills. Regenerate: `python scripts/skill_router.py build`."]

    misses = load_misses()
    if misses:
        write_mistakes(misses)
        rows += ["", f"> 近期「本该查却没查」事故 {len(misses)} 条（含旧技能名对照）："
                     "见 `memory/RECENT-MISTAKES.md`。索引只做路由，事故记录不占篇幅。", ""]

    rows += ["", "| skill | 何时用（症状/触发） | 文件 |", "|---|---|---|"]
    for name, s in skills.items():
        hint = (s["description_zh"] or s["description"]).replace("|", "/")
        if len(hint) > 150:
            hint = hint[:147] + "..."
        rows.append(f"| `{name}` | {hint} | {s['path']} |")
    OUT_MD.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print(f"indexed {len(skills)} skills ({sum(1 for s in skills.values() if s['aliases'])} with aliases, "
          f"{len(misses)} logged misses) -> {OUT_MD.name}")


def load_misses():
    if not MISS_LOG.exists():
        return []
    out = []
    for line in MISS_LOG.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def tokens(q):
    out = set()
    for w in re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}", q):
        out.add(w.lower())
    for run in re.findall(r"[\u4e00-\u9fff]+", q):
        for i in range(len(run) - 1):
            out.add(run[i:i + 2])
        if len(run) == 1:
            out.add(run)
    return out


def stale():
    """索引比任何 SKILL.md 或别名表旧，就需要重建。"""
    if not OUT_JSON.exists():
        return True
    idx = OUT_JSON.stat().st_mtime
    for base in SKILL_DIRS:
        if not base.is_dir():
            continue
        for f in base.glob("*/SKILL.md"):
            try:
                if f.stat().st_mtime > idx:
                    return True
            except OSError:
                continue
    return ALIAS_FILE.exists() and ALIAS_FILE.stat().st_mtime > idx


def route(query, top=3):
    if stale():
        build()
    skills = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    qt = tokens(query)
    scored = []
    for name, s in skills.items():
        hay_name = name.lower()
        hay_desc = (s["description"] + " " + s["description_zh"]).lower()
        hay_trig = " ".join(s["triggers"]).lower()
        hay_alias = " ".join(s.get("aliases", [])).lower()
        score = 0.0
        for t in qt:
            if t in hay_alias:
                score += 6
            if t in hay_name:
                score += 5
            if t in hay_desc:
                score += 2
            if t in hay_trig:
                score += 3
        if score:
            scored.append((score, name, s))
    scored.sort(key=lambda x: (-x[0], x[1]))
    if not scored:
        print("no match — read SKILLS_INDEX.md directly")
        return []
    print(f"query: {query}")
    for score, name, s in scored[:top]:
        print(f"  [{score:4.0f}] {name:<32} {s['path']}")
        hint = (s["description_zh"] or s["description"])[:110]
        print(f"         {hint}")
    return scored[:top]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "build":
        build()
    elif cmd == "route":
        if len(sys.argv) < 3:
            sys.exit('usage: skill_router.py route "<symptom>"')
        route(" ".join(sys.argv[2:]))
    elif cmd == "list":
        if not OUT_MD.exists():
            build()
        print(OUT_MD.read_text(encoding="utf-8"))
    else:
        sys.exit(__doc__)