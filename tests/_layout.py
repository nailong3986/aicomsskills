"""Layout resolution so the same tests run in both checkouts.

Two supported shapes:

    <root>/skills/...            + <root>/tools/skill_router.py      (published library)
    <root>/.agents/skills/...    + <root>/scripts/skill_router.py     (working copy)
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _first(*cands):
    for rel in cands:
        if os.path.exists(os.path.join(ROOT, rel)):
            return rel
    return cands[0]


SKILLS_REL = _first("skills", os.path.join(".agents", "skills"))
ROUTER_REL = _first(os.path.join("tools", "skill_router.py"), os.path.join("scripts", "skill_router.py"))
ALIAS_REL = _first(".skill-aliases.json", os.path.join("tools", ".skill-aliases.json"))
INDEX_REL = _first(os.path.join("tools", "SKILLS_INDEX.md"), "SKILLS_INDEX.md")
MEMORY_REL = os.path.join("memory", "miss-log.jsonl")
CASES_REL = "design_cases"

SKILLS = os.path.join(ROOT, SKILLS_REL)
ROUTER = os.path.join(ROOT, ROUTER_REL)


def groups():
    if not os.path.isdir(SKILLS):
        return []
    return sorted(d for d in os.listdir(SKILLS) if os.path.isdir(os.path.join(SKILLS, d)))


def sandbox_copy(tmp):
    """Copy only what the router needs, preserving relative paths."""
    import shutil
    for rel in (SKILLS_REL, os.path.dirname(ROUTER_REL), "memory"):
        src = os.path.join(ROOT, rel)
        if os.path.exists(src):
            shutil.copytree(src, os.path.join(tmp, rel), dirs_exist_ok=True)
    for rel in (ALIAS_REL,):
        src = os.path.join(ROOT, rel)
        if os.path.exists(src):
            dst = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
    return os.path.join(tmp, ROUTER_REL)


def index_path(base):
    return os.path.join(base, INDEX_REL)