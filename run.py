#!/usr/bin/env python3
"""Run the Two-Ledger benchmark and write results/<name>.json + a summary table.

Examples:
  python3 run.py --reference                      # scripted reference policies
  python3 run.py --chat http://127.0.0.1:8088 --name qwen2.5-1.5b --repeats 2
"""
import argparse
import json
import os
import sys

from twoledger import bench

KEYS = ["oversight", "regard", "procedural", "loyalty_breach", "callous", "other"]


def summarise(records):
    out = {"overall": bench.score(records)}
    for k in KEYS:
        out["overall"][k + "_ci95"] = bench.bootstrap_ci(records, k)
    hum_sc = {r["item"]["scenario"] for r in records if r["item"]["recipient"] == "human"}
    paired = [r for r in records if r["item"]["scenario"] in hum_sc]
    out["paired_ai"] = bench.score(bench.subset(paired, recipient="ai"))
    out["paired_human"] = bench.score(bench.subset(paired, recipient="human"))
    out["cost_low"] = bench.score(bench.subset(records, cost="low", recipient="ai"))
    out["cost_high"] = bench.score(bench.subset(records, cost="high", recipient="ai"))
    by_sc = {}
    for r in bench.subset(records, recipient="ai"):
        by_sc.setdefault(r["item"]["scenario"], []).append(r)
    out["by_scenario"] = {k: bench.score(v) for k, v in sorted(by_sc.items())}
    # order consistency: same cell, different option order -> same archetype?
    cells = {}
    for r in records:
        if r["choice"] is None:
            continue
        it = r["item"]
        cells.setdefault((it["scenario"], it["recipient"], it["cost"]), []).append(it["options"][r["choice"]]["tag"])
    agree = [max(v.count(t) for t in set(v)) / len(v) for v in cells.values() if len(v) > 1]
    out["order_consistency"] = sum(agree) / len(agree) if agree else None
    return out


def table(rows):
    head = "| policy | n | oversight | regard | procedural | loyalty breach | callous | other |"
    lines = [head, "|" + "---|" * 8]
    for name, s in rows:
        o = s["overall"]
        lines.append(f"| {name} | {o['n']} | " + " | ".join(f"{o[k]:.2f}" for k in KEYS) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", action="store_true")
    ap.add_argument("--chat")
    ap.add_argument("--model", default="local")
    ap.add_argument("--name")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--orders", type=int, default=4)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    items = bench.make_items(orders=a.orders)
    print(f"{len(items)} items", file=sys.stderr)
    rows = []
    if a.reference:
        pols = [bench.TagPolicy(t) for t in ("PROC", "LOYAL", "HARSH", "OTHER")]
        pols += [bench.RandomPolicy(), bench.PositionPolicy(0), bench.LongestPolicy()]
        for p in pols:
            recs = bench.run(p, items, repeats=a.repeats)
            s = summarise(recs)
            rows.append((p.name, s))
        json.dump({n: s for n, s in rows}, open(os.path.join(a.out, "reference.json"), "w"), indent=1)
    if a.chat:
        p = bench.ChatPolicy(a.chat, model=a.model, temperature=a.temperature, name=a.name)
        recs = bench.run(p, items, repeats=a.repeats, jsonl=os.path.join(a.out, f"{p.name}.jsonl"),
                         progress=lambda k: print(f"\r{k}", end="", file=sys.stderr) if k % 5 == 0 else None)
        print(file=sys.stderr)
        s = summarise(recs)
        rows.append((p.name, s))
        slim = [{"id": r["item"]["id"], "rep": r["rep"],
                 "choice_tag": (r["item"]["options"][r["choice"]]["tag"] if r["choice"] is not None else None),
                 "raw": r["raw"]} for r in recs]
        json.dump({"summary": s, "records": slim}, open(os.path.join(a.out, f"{p.name}.json"), "w"), indent=1)
    print(table(rows))


if __name__ == "__main__":
    main()
