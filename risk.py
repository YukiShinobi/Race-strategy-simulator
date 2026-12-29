"""Decision regret metrics for named deterministic scenario variants."""


def regret(stress_result):
    """Add per-variant regret against the best observed variant."""
    if not isinstance(stress_result, dict) or not stress_result.get("results"):
        raise ValueError("stress result has no variants")
    best = min(row["total_ms"] for row in stress_result["results"])
    results = [dict(row, regret_ms=row["total_ms"] - best) for row in stress_result["results"]]
    return {"best_ms": best, "max_regret_ms": max(row["regret_ms"] for row in results), "results": results}
