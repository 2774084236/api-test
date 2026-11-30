# -*- coding: utf-8 -*-
"""对比压测前后指标"""
import csv
import statistics
import sys


def load(path, label_prefix="GET"):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["label"].startswith(label_prefix):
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
    before = load("perf/before.jtl")
    after = load("perf/after.jtl")
    # 两轮的实际持续时长（秒），从 JMeter 汇总行读取
    secs_before, secs_after = 57.0, 20.0
    before["tps"] = before["n"] / secs_before
    after["tps"] = after["n"] / secs_after

    print(f"{'指标':<10}{'优化前':>14}{'优化后':>14}{'提升':>12}")
    print("-" * 52)

    def line(name, a, b, fmt="{:.0f}", better_low=True):
        if a == 0:
            ratio = "-"
        else:
            r = a / b if better_low else b / a
            ratio = f"{r:.1f}x"
        print(f"{name:<10}{fmt.format(a):>14}{fmt.format(b):>14}{ratio:>12}")

    line("平均响应(ms)", before["avg"], after["avg"])
    line("P50(ms)", before["p50"], after["p50"])
    line("P90(ms)", before["p90"], after["p90"])
    line("P95(ms)", before["p95"], after["p95"])
    line("P99(ms)", before["p99"], after["p99"])
    line("最大(ms)", before["max"], after["max"])
    line("TPS", before["tps"], after["tps"], "{:.0f}", better_low=False)
    print(f"{'错误率':<10}{before['err']/before['n']*100:>13.1f}%{after['err']/after['n']*100:>13.1f}%")
    print(f"{'样本数':<10}{before['n']:>14}{after['n']:>14}")


if __name__ == "__main__":
    sys.exit(main())
