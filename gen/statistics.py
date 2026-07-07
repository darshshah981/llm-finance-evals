"""Descriptive reliability statistics for eval runs."""
from __future__ import annotations

from collections import Counter, defaultdict
from math import sqrt
from typing import Any


def wilson_interval(passed: int, total: int, z: float = 1.96) -> dict[str, float | int]:
    """Wilson score interval for a binomial pass rate."""
    if total <= 0:
        return {"passed": passed, "total": total, "rate": 0.0, "low": 0.0, "high": 0.0}
    phat = passed / total
    denom = 1 + z * z / total
    centre = (phat + z * z / (2 * total)) / denom
    margin = z * sqrt((phat * (1 - phat) + z * z / (4 * total)) / total) / denom
    return {
        "passed": passed,
        "total": total,
        "rate": phat,
        "low": max(0.0, centre - margin),
        "high": min(1.0, centre + margin),
    }


def summarize_reliability(results: list[Any], providers: list[str]) -> dict[str, Any]:
    by_provider = {p: {"pass": 0, "n": 0, "score_sum": 0.0, "latency_sum": 0.0} for p in providers}
    by_family = defaultdict(lambda: {p: {"pass": 0, "n": 0} for p in providers})
    by_provider_family = defaultdict(lambda: {"pass": 0, "n": 0})
    failure_mix = {p: Counter() for p in providers}
    attempts_by_case = defaultdict(lambda: {p: [] for p in providers})

    for r in results:
        case_key = (r.family, r.difficulty, r.seed)
        for p in providers:
            grade = r.grades.get(p, {})
            if not grade:
                continue
            passed = bool(grade.get("passed", False))
            by_provider[p]["n"] += 1
            by_provider[p]["pass"] += int(passed)
            by_provider[p]["score_sum"] += float(grade.get("score", 0.0))
            by_provider[p]["latency_sum"] += float(r.latencies.get(p, 0.0))
            by_family[r.family][p]["n"] += 1
            by_family[r.family][p]["pass"] += int(passed)
            pf = by_provider_family[(p, r.family)]
            pf["n"] += 1
            pf["pass"] += int(passed)
            failure = (r.failures.get(p) or {}).get("code", "unclassified")
            failure_mix[p][failure] += 1
            attempts_by_case[case_key][p].append(passed)

    provider_stats = {}
    for p, vals in by_provider.items():
        ci = wilson_interval(vals["pass"], vals["n"])
        provider_stats[p] = {
            **ci,
            "avg_score": vals["score_sum"] / vals["n"] if vals["n"] else 0.0,
            "avg_latency_ms": vals["latency_sum"] / vals["n"] if vals["n"] else 0.0,
            "failure_mix": dict(failure_mix[p]),
        }

    family_stats = {}
    for family, provider_map in by_family.items():
        family_stats[family] = {p: wilson_interval(v["pass"], v["n"]) for p, v in provider_map.items()}

    flake_cases = []
    for case_key, provider_attempts in attempts_by_case.items():
        for p, outcomes in provider_attempts.items():
            if len(outcomes) > 1 and any(outcomes) and not all(outcomes):
                flake_cases.append({
                    "family": case_key[0],
                    "difficulty": case_key[1],
                    "seed": case_key[2],
                    "provider": p,
                    "attempts": len(outcomes),
                    "passes": sum(outcomes),
                })

    return {
        "provider_stats": provider_stats,
        "family_stats": family_stats,
        "flake_cases": flake_cases,
        "notes": [
            "Confidence intervals are descriptive Wilson intervals over this run only.",
            "Repeated attempts reveal instability only when --attempts is greater than 1.",
            "Failure mix counts the first classified reason per provider result.",
        ],
    }


def reliability_markdown(stats: dict[str, Any]) -> list[str]:
    lines = [
        "## Reliability",
        "",
        "| Provider | Pass Rate | 95% CI | Avg Score | Avg Latency | Top Failure |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for provider, row in stats["provider_stats"].items():
        failures = {k: v for k, v in row["failure_mix"].items() if k != "passed"}
        top_failure = "-"
        if failures:
            code, count = max(failures.items(), key=lambda kv: kv[1])
            top_failure = f"{code} ({count})"
        lines.append(
            f"| {provider} | {row['rate']:.0%} | {row['low']:.0%}-{row['high']:.0%} | "
            f"{row['avg_score']:.2f} | {row['avg_latency_ms']:.0f}ms | {top_failure} |"
        )
    if stats["flake_cases"]:
        lines.extend(["", "Flaky cases observed:"])
        for case in stats["flake_cases"][:10]:
            lines.append(
                f"- {case['provider']} on {case['family']} {case['difficulty']} seed {case['seed']}: "
                f"{case['passes']}/{case['attempts']} attempts passed"
            )
    lines.append("")
    return lines
