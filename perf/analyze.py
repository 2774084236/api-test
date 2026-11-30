# -*- coding: utf-8 -*-
"""对比三轮压测：基线 / 加索引后 / 加索引+N+1 优化后"""
import csv
import statistics

STAGES = [
    ("基线（无索引）", "perf/before.jtl", 57.0),
    ("加联合索引", "perf/after.jtl", 20.0),
    ("索引 + 消除 N+1", "perf/after_n1.jtl", 12.0),
]


def load(path):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["label"].startswith("GET"):
                rows.append((int(r["elapsed"]), r["success"] == "true"))
    lat = sorted(x[0] for x in rows)
    n = len(lat)
    p = lambda q: lat[min(n - 1, int(n * q))]
    return {
        "n": n,
        "err": sum(1 for _, ok in rows if not ok),
        "avg": statistics.mean(lat),
        "p50": p(0.50),
        "p90": p(0.90),
        "p95": p(0.95),
        "p99": p(0.99),
        "max": max(lat),
    }


def main():
    data = []
    for name, path, secs in STAGES:
        d = load(path)
        d["tps"] = d["n"] / secs
        data.append((name, d))

    cols = [name for name, _ in data]
    width = 18

    header = f"{'指标':<12}" + "".join(f"{c:>{width}}" for c in cols)
    print(header)
    print("-" * len(header.encode("utf-8")) if False else "-" * (12 + width * len(cols)))

    def line(label, key, fmt="{:.0f}", unit=""):
        cells = "".join(f"{fmt.format(d[key]):>{width - len(unit)}}{unit}" for _, d in data)
        print(f"{label:<12}{cells}")

    line("平均响应", "avg", unit="ms")
    line("P50", "p50", unit="ms")
    line("P90", "p90", unit="ms")
    line("P95", "p95", unit="ms")
    line("P99", "p99", unit="ms")
    line("最大", "max", unit="ms")
    line("TPS", "tps", "{:.0f}")
    print(f"{'错误率':<12}" + "".join(f"{d['err']/d['n']*100:>{width}.1f}%" for _, d in data))

    base = data[0][1]
    final = data[-1][1]
    print()
    print(f"总提升：P95 {base['p95']}ms -> {final['p95']}ms（{base['p95']/final['p95']:.1f}x），"
          f"TPS {base['tps']:.0f} -> {final['tps']:.0f}（{final['tps']/base['tps']:.1f}x）")


if __name__ == "__main__":
    main()
