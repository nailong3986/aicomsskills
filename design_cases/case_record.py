# -*- coding: utf-8 -*-
"""Design case recorder —— 把一次设计会话固化成可复用用例。

用法:
  python design_cases/case_record.py new   --case <id> --pdk <pdk> --vdd 1.8 --cl 10
  python design_cases/case_record.py record --case <id> --psf simdata/cn --prefix n_ \
      --change "M1/M2 16u -> 22u" --note "UGF 低于 5，加宽输入对"
  python design_cases/case_record.py show   --case <id>
  python design_cases/case_record.py list

PSF 目录约定: <psf-root>/<prefix><process>_<temp>_<vdd>/{*.ac,dcOp.dc}
             corner 名由目录名反解: n_ss_125_1.62 -> ss/125/1.62
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts3"))

# Windows 控制台默认 GBK，中文用例文本会 UnicodeEncodeError；强制 UTF-8 输出。
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

try:
    from signoff_matrix import parse_ac, parse_dc, interp_cross, phase_at  # noqa: E402
except ImportError:  # 独立/发布副本没有 scripts3：只有 record 命令需要它
    HAS_MATRIX = False
    parse_ac = parse_dc = interp_cross = phase_at = None
else:
    HAS_MATRIX = True

CASES = os.path.join(ROOT, "design_cases")
CORNER_RE = re.compile(r"^(?P<prefix>.*?)(?P<proc>tt|ss|ff|sf|fs)_(?P<temp>-?\d+)_(?P<vdd>\d+(?:\.\d+)?)$")

STATUS = ("PASS", "FAIL", "IN-PROGRESS", "SEARCH-CONVERGED")

# 失败机制词表（可扩展）。值是该机制在历史文本里可能出现的词。
MECHANISMS = {
    "bias-starved": ["偏置支路", "bias branch", "无偏置", "缺偏置", "悬空", "偏置节点悬空",
                     "bias-starved", "电流源缺失"],
    "cm-snap": ["锁死", "锁", "跳变", "跳到", "共模跳", "仍会跑", "跑掉", "latch", "snap", "cm-snap"],
    "rail-pinned": ["贴轨", "顶到电源", "钉在", "rail", "rail-pinned", "输出饱和", "被钉"],
    "headroom": ["余量", "headroom", "vov", "裕度", "电压余量"],
    "polarity-flip": ["极性", "方向反", "反了", "inp", "inn", "polarity", "接反"],
    "startup": ["启动", "startup", "零电流", "退化点", "简并", "degenerate"],
    "cmfb-authority": ["cmfb", "共模反馈", "环路", "authority", "误差放大器", "共模"],
    "parasitic": ["寄生", "parasitic", "pf", "负载电容", "额外电容"],
    "corner-collapse": ["塌", "崩", "ss/125", "最差角", "corner", "collapse", "角落"],
    "startup-degenerate": ["β 倍增", "beta multiplier", "简并", "简并点", "degenerate bias"],
}


# ---------------------------------------------------------------- corner 解析
def parse_corner(dirname: str):
    m = CORNER_RE.match(dirname)
    if not m:
        return None
    return {
        "tag": f"{m.group('proc')}/{m.group('temp')}/{m.group('vdd')}",
        "process": m.group("proc"),
        "temp": int(m.group("temp")),
        "vdd": float(m.group("vdd")),
    }


# ---------------------------------------------------------------- 指标
def corner_metrics(d: str, vdd_hint: float = None):
    acf = glob.glob(os.path.join(d, "*.ac"))
    dcf = os.path.join(d, "dcOp.dc")
    if not acf or not os.path.exists(dcf):
        return None
    ac = parse_ac(acf[0])
    nodes, cur = parse_dc(dcf)
    av = ac[0][1]
    if av <= 0:
        return None
    gain = 20 * math.log10(av)
    ugf = interp_cross(ac, 1.0)
    f3 = interp_cross(ac, av / math.sqrt(2))
    pm = (180 + phase_at(ac, ugf)) if ugf else None
    idd = next((abs(v) for k, v in cur.items()
                if "vdd" in k.lower() and k.endswith(":p")), 0.0)
    return {
        "gain_db": round(gain, 2),
        "f_3db_khz": round(f3 / 1e3, 1) if f3 else None,
        "ugf_mhz": round(ugf / 1e6, 3) if ugf else None,
        "pm_deg": round(pm, 1) if pm is not None else None,
        "vout_v": round(nodes.get("vout", float("nan")), 3),
        "idd_ua": round(idd * 1e6, 0),
        "power_uw": round(idd * 1e6 * (vdd_hint or 1.8), 1),
        "phase_dc_deg": round(ac[0][2], 1),
    }


def tran_slew(tran_file: str):
    """从 PSF-ASCII 瞬态波形里取 SR+ / SR-。"""
    if not os.path.exists(tran_file):
        return None
    t, v, cur_t = [], [], None
    for line in open(tran_file, errors="replace"):
        s = line.strip()
        m = re.match(r'^"time"\s+([-+\d.eE]+)', s)
        if m:
            cur_t = float(m.group(1))
            continue
        m = re.match(r'^"vout"\s+([-+\d.eE]+)', s)
        if m and cur_t is not None:
            t.append(cur_t)
            v.append(float(m.group(1)))
    if len(t) < 10:
        return None
    up = dn = 0.0
    for i in range(1, len(t)):
        dt = t[i] - t[i - 1]
        if dt <= 0:
            continue
        dv = (v[i] - v[i - 1]) / dt
        up = max(up, dv)
        dn = min(dn, dv)
    return {"sr_plus_vus": round(up / 1e6, 2), "sr_minus_vus": round(abs(dn) / 1e6, 2)}


# ---------------------------------------------------------------- 判定
def judge(value, crit):
    """判据三形态：{min}/{max} 显式；裸数值**不判**（历史 case 有歧义，见 schema.json）。

    裸数值（如 "gain": 2.0）到底是"至少 2.0"还是"恰好 2.0 ±5%"无法从类型推断，强行猜会让
    签核表撒谎。这里返回 UNJUDGED 并提示迁移，绝不擅自解释。
    """
    if value is None:
        return "NO-DATA"
    if not isinstance(crit, dict):
        return f"UNJUDGED(bare target {crit}; use {{min:...}} or {{max:...}})"
    if "min" in crit and value < crit["min"]:
        return f"FAIL(<{crit['min']})"
    if "max" in crit and value > crit["max"]:
        return f"FAIL(>{crit['max']})"
    return "PASS"


def evaluate(case: dict, metrics: dict):
    out = {}
    for key, crit in case.get("targets", {}).items():
        out[key] = judge(metrics.get(key), crit)
    vouts = case.get("targets", {}).get("vout_v")
    if vouts and metrics.get("vout_v") is not None:
        out["vout_v"] = judge(metrics["vout_v"], vouts)
    return out


# ---------------------------------------------------------------- 存取
def case_path(case_id: str) -> str:
    return os.path.join(CASES, f"{case_id}.json")


def load(case_id: str) -> dict:
    p = case_path(case_id)
    if not os.path.exists(p):
        sys.exit(f"case not found: {p}")
    return json.load(open(p, encoding="utf-8"))


def save(case: dict):
    with open(case_path(case["case_id"]), "w", encoding="utf-8") as f:
        json.dump(case, f, ensure_ascii=False, indent=1)
        f.write("\n")


# ---------------------------------------------------------------- 命令
def cmd_new(a):
    case = {
        "case_id": a.case, "date": a.date or "", "pdk": a.pdk,
        "vdd_v": a.vdd, "cl_pf": a.cl, "vcm_v": a.vcm,
        "topology_family": a.topology or "", "ports": [],
        "targets": {}, "corners": [], "start_sizes": {},
        "iterations": [], "outcome": {"status": "IN-PROGRESS"},
        "artifacts": [], "lessons": [],
    }
    os.makedirs(CASES, exist_ok=True)
    save(case)
    print(f"created {case_path(a.case)}")


def cmd_record(a):
    if not HAS_MATRIX:
        sys.exit("record 需要 scripts3/signoff_matrix.py（只在工作区副本里可用）；"
                 "发布副本请用 query/index/cite，或回到工作区根目录运行")
    case = load(a.case)
    root = a.psf if os.path.isabs(a.psf) else os.path.join(ROOT, a.psf)
    rows, worst = {}, {}
    for d in sorted(os.listdir(root)):
        full = os.path.join(root, d)
        if not os.path.isdir(full):
            continue
        if a.prefix and not d.startswith(a.prefix):
            continue
        c = parse_corner(d)
        if not c:
            continue
        m = corner_metrics(full, c.get("vdd"))
        if not m:
            rows[c["tag"]] = None
            continue
        m["verdict"] = evaluate(case, m)
        rows[c["tag"]] = m

    tr = tran_slew(a.tran) if a.tran else None
    if tr:
        case.setdefault("tran", {}).update(tr)

    ok = [v for v in rows.values() if v]
    if ok:
        worst = {
            "min_gain_db": min(v["gain_db"] for v in ok),
            "min_ugf_mhz": min(v["ugf_mhz"] for v in ok if v["ugf_mhz"]),
            "min_pm_deg": min(v["pm_deg"] for v in ok if v["pm_deg"] is not None),
            "max_power_uw": max(v["power_uw"] for v in ok),
            "vout_range_v": [min(v["vout_v"] for v in ok), max(v["vout_v"] for v in ok)],
        }
        allpass = all(all(x == "PASS" for x in v["verdict"].values()) for v in ok)
        worst["status"] = "PASS" if allpass else "FAIL"

    case["corners_latest"] = rows
    case["worst_latest"] = worst

    entry = {"step": len(case.get("iterations", [])) + 1,
             "change": a.change or "", "note": a.note or "",
             "psf": os.path.relpath(root, ROOT).replace("\\", "/"),
             "worst": {k: worst.get(k) for k in
                       ("min_gain_db", "min_ugf_mhz", "min_pm_deg", "max_power_uw")},
             "status": worst.get("status")}
    if tr:
        entry["slew"] = tr
    case.setdefault("iterations", []).append(entry)
    save(case)

    # 打印
    print(f"case: {case['case_id']}  step {entry['step']}")
    hdr = f"{'corner':<16}{'gain(dB)':>10}{'UGF(MHz)':>10}{'PM(deg)':>9}{'Vout(V)':>9}{'Power(uW)':>10}  verdict"
    print(hdr)
    print("-" * len(hdr))
    for tag, v in rows.items():
        if not v:
            print(f"{tag:<16}  (no data)")
            continue
        f = [k for k, j in v["verdict"].items() if j != "PASS"]
        print(f"{tag:<16}{v['gain_db']:>10.2f}{(v['ugf_mhz'] or 0):>10.2f}"
              f"{(v['pm_deg'] or 0):>9.1f}{v['vout_v']:>9.3f}"
              f"{v['power_uw']:>10.0f}  "
              + ("PASS" if not f else "FAIL:" + ",".join(f)))
    print("-" * len(hdr))
    case["outcome"] = {"status": worst.get("status", "IN-PROGRESS"), **{k: v for k, v in worst.items() if k != "status"}}
    save(case)
    print("worst:", json.dumps(worst, ensure_ascii=False))
    if tr:
        print(f"slew: SR+ {tr['sr_plus_vus']} V/us, SR- {tr['sr_minus_vus']} V/us")


def cmd_show(a):
    case = load(a.case)
    print(json.dumps({k: case[k] for k in
                      ("case_id", "pdk", "vdd_v", "cl_pf", "topology_family", "targets")},
                     ensure_ascii=False, indent=1))
    print("\niterations:")
    for it in case.get("iterations", []):
        print(f"  {it['step']}. {it.get('change','')}  {it.get('worst')}  {it.get('status','')}")
    print("\noutcome:", json.dumps(case.get("outcome", {}), ensure_ascii=False))


def cmd_list(a):
    if not os.path.isdir(CASES):
        print("(no cases yet)"); return
    for f in sorted(glob.glob(os.path.join(CASES, "*.json"))):
        if f.endswith("schema.json"):
            continue
        c = json.load(open(f, encoding="utf-8"))
        print(f"{c.get('case_id',''):<34}{c.get('pdk',''):<12}"
              f"{str(c.get('outcome',{}).get('status','')):<14}"
              f"steps={len(c.get('iterations', []))}")


# ---------------------------------------------------------------- 检索（query / index / cite）
def all_cases():
    out = []
    if not os.path.isdir(CASES):
        return out
    for f in sorted(glob.glob(os.path.join(CASES, "*.json"))):
        if f.endswith("schema.json"):
            continue
        try:
            c = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        c["_file"] = os.path.basename(f)
        out.append(c)
    return out


def case_chunks(case):
    """可检索文本，带出处标签（引用报告时直接粘出处）。"""
    chunks = [("topology", f"{case.get('case_id','')} {case.get('topology_family','')}")]
    for m in case.get("mechanisms", []) or []:
        chunks.append(("mechanism", str(m)))
    for it in case.get("iterations", []) or []:
        text = " ".join(str(it.get(k, "")) for k in ("change", "note", "worst"))
        chunks.append((f"iter {it.get('step')}", text))
    for i, lesson in enumerate(case.get("lessons", []) or []):
        chunks.append((f"lessons[{i}]", str(lesson)))
    return chunks


def match_chunks(case, term):
    t = str(term).lower()
    hits = []
    for tag, text in case_chunks(case):
        if t and t in text.lower():
            hits.append((tag, " ".join(text.split())[:160]))
    return hits


def metric_points(case):
    pts = []
    for corner, data in (case.get("corners_latest") or {}).items():
        if isinstance(data, dict):
            for k, v in data.items():
                if isinstance(v, (int, float)):
                    pts.append((corner, k, float(v)))
    return pts


def cmd_query(a):
    rows = []
    for c in all_cases():
        if a.pdk and a.pdk.lower() not in str(c.get("pdk", "")).lower():
            continue
        score, hits = 0, []
        if a.topology:
            h = match_chunks(c, a.topology)
            if h:
                score += 1
                hits += h
        if a.mechanism:
            tagged = [m.lower() for m in (c.get("mechanisms") or [])]
            if a.mechanism.lower() in tagged:
                score += 2
            h = match_chunks(c, a.mechanism)
            if h:
                score += 1
                hits += h
        if a.metric:
            pts = [p for p in metric_points(c) if a.metric.lower() in p[1].lower()]
            if a.below is not None:
                pts = [p for p in pts if p[2] < a.below]
            if a.above is not None:
                pts = [p for p in pts if p[2] > a.above]
            if pts:
                score += 1
                hits.append(("metric", ", ".join(f"{k}={v:g}@{cor}" for cor, k, v in pts[:3])))
        if score:
            rows.append((score, c, hits[: 6 if a.all else 2]))
    if not rows:
        print("no match —— 报告里写 '无用例可用'")
        return
    rows.sort(key=lambda r: -r[0])
    for score, c, hits in rows[: (len(rows) if a.all else 5)]:
        print(f"\n== {c['case_id']}  [{c.get('pdk','?')}]  status={c.get('outcome',{}).get('status','?')}"
              f"  steps={len(c.get('iterations', []))}  score={score}")
        for tag, text in hits:
            print(f"   {tag}: {text}")
    print(f"\n{len(rows)} match(es); 引用时写 'case {rows[0][1]['case_id']} {rows[0][2][0][0] if rows[0][2] else ''}'")


def mechanism_tags(case):
    """显式 tag 优先；否则从 lessons/notes 关键词映射（只作提示）。"""
    explicit = [str(m) for m in (case.get("mechanisms") or [])]
    if explicit:
        return explicit, "explicit"
    text = " ".join(t for _, t in case_chunks(case)).lower()
    found = [name for name, words in MECHANISMS.items() if any(w.lower() in text for w in words)]
    return found, "keyword"


def cmd_index(a):
    cases = all_cases()
    out_path = os.path.join(CASES, "INDEX.md")
    lines = ["# 用例库索引（自动生成，勿手改）", "",
             f"共 {len(cases)} 个 case。检索：`python design_cases/case_record.py query --topology <词> --mechanism <机制>`。"
             "本文件由 `case_record.py index` 生成。", "",
             "## 一、案例一览", "",
             "| case | PDK | status | steps | 角数 | 拓扑 |",
             "| --- | --- | --- | --- | --- | --- |"]
    for c in cases:
        corners = c.get("corners_latest") or {}
        lines.append(f"| {c['case_id']} | {c.get('pdk','')} | {c.get('outcome',{}).get('status','')} "
                     f"| {len(c.get('iterations', []))} | {len(corners)} | "
                     f"{str(c.get('topology_family',''))[:40]} |")
    lines += ["", "## 二、失败机制 → 案例（反向索引）", "",
              "| 机制 | 案例 | 出处 |", "| --- | --- | --- |"]
    reverse = {m: [] for m in MECHANISMS}
    for c in cases:
        tags, how = mechanism_tags(c)
        for t in tags:
            reverse.setdefault(t, []).append(f"{c['case_id']}({how})")
    for mech, hits in reverse.items():
        lines.append(f"| {mech} | {', '.join(hits) if hits else '—'} | {len(hits)} |")
    lines += ["", "## 三、每个 case 的首条教训", ""]
    for c in cases:
        lessons = c.get("lessons") or []
        if lessons:
            lines.append(f"- **{c['case_id']}**: {lessons[0]}")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote {out_path}  ({len(cases)} cases)")


def cmd_cite(a):
    c = load(a.case)
    lines = [f"case {c['case_id']} ({c.get('pdk','?')}, "
             f"{c.get('outcome',{}).get('status','?')}, {len(c.get('iterations', []))} steps)"]
    if a.index is not None:
        lessons = c.get("lessons") or []
        if 0 <= a.index < len(lessons):
            lines.append(f"lessons[{a.index}]: {lessons[a.index]}")
        else:
            sys.exit(f"lessons index out of range: 0..{max(len(lessons)-1, 0)}")
    elif a.iter is not None:
        for it in c.get("iterations", []):
            if it.get("step") == a.iter:
                lines.append(f"iter {a.iter} ({it.get('status','')}): {it.get('change','')} / {it.get('note','')}")
                break
        else:
            sys.exit(f"no such step: {a.iter}")
    print("\n".join(lines))


def cmd_lint(a):
    """列出历史缺口：没有 signoff_corners 的 case、PASS 但角数据不足的 case。"""
    legacy, broken = [], []
    for c in all_cases():
        so = c.get("signoff_corners")
        data = c.get("corners_latest") or {}
        if so is None:
            legacy.append(c["case_id"])
            continue
        if c.get("outcome", {}).get("status") == "PASS":
            missing = [x for x in so if x not in data]
            if len(so) < 7 or missing:
                broken.append(f"{c['case_id']}: declared {len(so)}, missing {missing}")
    print(f"legacy (no signoff_corners): {len(legacy)}")
    for n in legacy:
        print(f"  - {n}")
    print(f"PASS-but-incomplete: {len(broken)}")
    for b in broken:
        print(f"  ! {b}")
    return 0 if not broken else 1


BRIEF_SECTIONS = ["## 一、拓扑要求", "## 二、交付结构", "## 三、绘图要求",
                  "## 四、验证要求", "## 五、交付证据"]
BRIEF_HEADERS = ["task_id", "case_id", "mode", "引用用例", "targets"]


def tasks_root():
    return os.path.join(ROOT, "tasks")


def cmd_brief_new(a):
    """建任务目录 + 从模板生成任务书骨架（预填 case 的 targets / 拓扑 / 引用行）。"""
    d = os.path.join(tasks_root(), a.task)
    for sub in ("", "figures", "netlist", "notes"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    case, cite = None, "无用例可用"
    if a.case:
        try:
            case = load(a.case)
        except SystemExit:
            case = None
        if case:
            cite = (f"case {case['case_id']} ({case.get('pdk','?')}, "
                    f"{case.get('outcome',{}).get('status','?')}, "
                    f"{len(case.get('iterations', []))} steps)")
    targets = json.dumps((case or {}).get("targets", {}), ensure_ascii=False)
    topo = (case or {}).get("topology_family", "")
    tmpl = f"""# 任务书 v1

| 字段 | 值 |
|---|---|
| task_id | {a.task} |
| case_id | {(case or {}).get('case_id', '')} |
| mode | {a.mode} |
| 引用用例 | {cite} |
| targets | {targets} |

## 一、拓扑要求

1. 拓扑族：{topo or '（待填）'}

| 器件 | 作用 | W/L | m | D | G | S | B |
|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |

## 二、交付结构

1. DUT schematic：
2. DUT symbol：
3. `_tb`：
4. 归属（补偿在 DUT、负载在 TB）：

## 三、绘图要求

1. 对称排布；
2. 信号左进右出，VDD 上、VSS 下；
3. 局部网络真实导线，电源/地可用全局标签；
4. 每个 MOS bulk 明确；
5. 避免导线穿过无关引脚；
6. 名称/尺寸/标签可读。

## 四、验证要求

1. Check and Save；
2. `netlist --recreate`；
3. 对照第一节连接表核验器件数量/参数/D-G-S-B/symbol 端口映射；
4. 跑 DC / AC /（需要时）tran，记录设置与未通过项；
5. 修改落到 schematic 后再 netlist 与仿真。

## 五、交付证据

- [ ] 原生 cellview
- [ ] 原理图截图（`figures/`）
- [ ] 连接与参数表
- [ ] netlist（`netlist/`）
- [ ] 仿真结果
- [ ] 修改记录

## 符合性对照（交付时填）

| # | 任务书条目 | 符合 / 偏离 | 证据 | 理由（偏离必填） |
|---|---|---|---|---|
| 1 |  |  |  |  |

## changelog

- v1 — 待冻结。
"""
    with open(os.path.join(d, "brief.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(tmpl)
    rep = os.path.join(d, "report.md")
    if not os.path.exists(rep):
        with open(rep, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"# 交付报告 —— {a.task}\n\n## 任务书符合性对照\n\n"
                    "| # | 任务书条目 | 符合 / 偏离 | 证据 | 理由 |\n"
                    "| --- | --- | --- | --- | --- |\n\n"
                    "## 离线已验证\n\n## 真机已验证\n\n## 结论\n\n## 未通过项\n")
    print(f"created {d}\n  brief.md (v1, 待冻结)\n  report.md\n"
          "  任务书需先给用户看，确认后才算冻结")


def cmd_brief_check(a):
    d = a.task if os.path.isabs(a.task) or os.path.sep in a.task \
        else os.path.join(tasks_root(), a.task)
    bf = os.path.join(d, "brief.md") if os.path.isdir(d) else d
    if not os.path.exists(bf):
        sys.exit(f"missing brief: {bf}")
    text = open(bf, encoding="utf-8").read()
    bad = []
    for h in BRIEF_SECTIONS:
        if h not in text:
            bad.append(f"缺节: {h}")
    for k in BRIEF_HEADERS:
        if k not in text:
            bad.append(f"表头缺字段: {k}")
    m = re.search(r"\|\s*targets\s*\|\s*(.*?)\s*\|", text)
    if not m or m.group(1) in ("", "{}"):
        bad.append("targets 为空：判据必须先定")
    sec1 = text.split("## 二、")[0] if "## 二、" in text else text
    rows = [ln for ln in sec1.splitlines()
            if ln.strip().startswith("|") and ln.count("|") >= 9]
    filled = [ln for ln in rows if ln.strip(" |-\t") and "器件" not in ln]
    if not filled and "本节不适用" not in sec1:
        bad.append("第一节器件表为空且未写 '本节不适用'")
    if "符合性对照" not in text:
        bad.append("缺 '符合性对照' 章")
    if bad:
        print("BRIEF CHECK: FAIL")
        for b in bad:
            print("  - " + b)
        sys.exit(1)
    print(f"BRIEF CHECK: OK  ({bf})")


def main():

    p = argparse.ArgumentParser(description="design case recorder")
    sub = p.add_subparsers(dest="cmd", required=True)

    n = sub.add_parser("new"); n.add_argument("--case", required=True)
    n.add_argument("--pdk", required=True); n.add_argument("--vdd", type=float, default=1.8)
    n.add_argument("--cl", type=float, default=10); n.add_argument("--vcm", type=float, default=None)
    n.add_argument("--topology", default=""); n.add_argument("--date", default="")
    n.set_defaults(func=cmd_new)

    r = sub.add_parser("record"); r.add_argument("--case", required=True)
    r.add_argument("--psf", required=True); r.add_argument("--prefix", default="")
    r.add_argument("--change", default=""); r.add_argument("--note", default="")
    r.add_argument("--tran", default=None)
    r.set_defaults(func=cmd_record)

    s = sub.add_parser("show"); s.add_argument("--case", required=True); s.set_defaults(func=cmd_show)
    l = sub.add_parser("list"); l.set_defaults(func=cmd_list)

    q = sub.add_parser("query", help="按拓扑/机制/指标检索用例库")
    q.add_argument("--topology", default="")
    q.add_argument("--mechanism", default="")
    q.add_argument("--metric", default="")
    q.add_argument("--below", type=float, default=None)
    q.add_argument("--above", type=float, default=None)
    q.add_argument("--pdk", default="")
    q.add_argument("--all", action="store_true", help="展开全部匹配，不只 top 5")
    q.set_defaults(func=cmd_query)

    i = sub.add_parser("index", help="生成 INDEX.md（含失败机制反向索引）")
    i.set_defaults(func=cmd_index)

    ct = sub.add_parser("cite", help="输出报告可粘贴的引用行")
    ct.add_argument("--case", required=True)
    ct.add_argument("--lesson", dest="index", type=int, default=None)
    ct.add_argument("--iter", type=int, default=None)
    ct.set_defaults(func=cmd_cite)

    b = sub.add_parser("brief", help="任务书：建目录/检查")
    bs = b.add_subparsers(dest="brief_cmd", required=True)
    bn = bs.add_parser("new"); bn.add_argument("--task", required=True)
    bn.add_argument("--case", default="")
    bn.add_argument("--mode", default="fresh-design",
                    choices=["fresh-design", "size-only", "resume"])
    bn.set_defaults(func=cmd_brief_new)
    bc = bs.add_parser("check"); bc.add_argument("--task", required=True)
    bc.set_defaults(func=cmd_brief_check)

    li = sub.add_parser("lint", help="报告历史缺口（缺 signoff_corners / PASS 但缺角）")
    li.set_defaults(func=cmd_lint)

    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()

