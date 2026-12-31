"""Sensitivity and regret reporting for the synthetic strategy model."""
from __future__ import annotations

from scenario import optimize


def report(base_config, scenarios):
    """Rank candidate scenario outcomes without hiding modelling assumptions.

    ``scenarios`` is a mapping of label to a partial config override. Each
    result records the best plan, its gap to the baseline plan, and whether the
    baseline remains optimal. Inputs are never mutated.
    """
    if not isinstance(base_config, dict) or not isinstance(scenarios, dict) or not scenarios:
        raise ValueError("base_config and non-empty scenarios are required")
    baseline = optimize(dict(base_config))[0]
    rows = []
    for label, override in scenarios.items():
        if not isinstance(label, str) or not label.strip() or not isinstance(override, dict):
            raise ValueError("scenarios need non-empty labels and object overrides")
        config = dict(base_config)
        config.update(override)
        best = optimize(config)[0]
        rows.append({"scenario": label, "stops": best["stops"],
                     "compounds": best["compounds"], "total_ms": best["total_ms"],
                     "regret_ms": best["total_ms"] - baseline["total_ms"],
                     "baseline_still_optimal": best["stops"] == baseline["stops"]
                     and best["compounds"] == baseline["compounds"]})
    return {"baseline": {"stops": baseline["stops"],
                          "compounds": baseline["compounds"],
                          "total_ms": baseline["total_ms"]},
            "scenarios": rows,
            "stable_count": sum(row["baseline_still_optimal"] for row in rows),
            "assumptions": "Scenario overrides are synthetic sensitivity cases; they are not race predictions."}
