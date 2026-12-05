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


# ------------------------------------------------------- 内置 PSF-ASCII 解析
def parse_ac(path):
    """返回 [(freq, mag, phase_deg), ...]，按频率升序。"""
    lines = open(path, errors="replace").read().splitlines()
    vi = next(i for i, l in enumerate(lines) if l.strip() == "VALUE")
    data, f = [], None
    for l in lines[vi + 1:]:
        s = l.strip()
        m = re.match(r'^"freq"\s+([-+\d.eE]+)', s)
        if m:
            f = float(m.group(1))
            continue
        m = re.match(r'^"([^"]+)"\s+\(([-+\d.eE]+)\s+([-+\d.eE]+)\)', s)
        if m and m.group(1) in ("vout", "out"):
            re_, im_ = float(m.group(2)), float(m.group(3))
            data.append((f, math.hypot(re_, im_), math.degrees(math.atan2(im_, re_))))
    data.sort(key=lambda x: x[0])
    return data


def parse_dc(path):
    nodes, currents = {}, {}
    for l in open(path, errors="replace"):
        s = l.strip()
        m = re.match(r'^"([^"]+)"\s+"V"\s+([-+\d.eE]+)', s)
        if m:
            nodes.setdefault(m.group(1), float(m.group(2)))
        m = re.match(r'^"([^"]+)"\s+"I"\s+([-+\d.eE]+)', s)
        if m:
            currents.setdefault(m.group(1), float(m.group(2)))
    return nodes, currents


def interp_cross(data, target):
    for i in range(len(data) - 1):
        m0, m1 = data[i][1], data[i + 1][1]
        if m0 >= target > m1 > 0:
            x0, x1 = math.log10(data[i][0]), math.log10(data[i + 1][0])
            y0, y1 = math.log10(m0), math.log10(m1)
            return 10 ** (x0 + (math.log10(target) - y0) * (x1 - x0) / (y1 - y0))
    return None


def phase_at(data, fq):
    for i in range(len(data) - 1):
        if data[i][0] <= fq <= data[i + 1][0]:
            t = (math.log10(fq) - math.log10(data[i][0])) / (
                math.log10(data[i + 1][0]) - math.log10(data[i][0]))
            return data[i][2] + t * (data[i + 1][2] - data[i][2])
    return data[-1][2]


CASES = os.path.join(ROOT, "design_cases")
CORNER_RE = re.compile(r"^(?P<prefix>.*?)(?P<proc>tt|ss|ff|sf|fs)_(?P<temp>-?\d+)_(?P<vdd>\d+(?:\.\d+)?)$")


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
        "vout_v": round(nodes.get("out", nodes.get("out", nodes.get("vout", float("nan")))), 3),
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
    if value is None:
        return "NO-DATA"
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

    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()

