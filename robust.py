"""Seed-free scenario stress tests for communicating model uncertainty."""
from scenario import optimize


def stress(config, variants):
    """Run explicit alternative forecasts and summarise winner stability.

    Variants are complete config overrides. They are modelling assumptions, not
    probability estimates; the caller must label them (for example dry, damp,
    and safety-car). Results remain deterministic and auditable.
    """
    if not isinstance(variants, list) or not variants:
        raise ValueError("provide at least one named variant")
    results = []
    for variant in variants:
        if not isinstance(variant, dict) or not isinstance(variant.get("name"), str):
            raise ValueError("each variant needs a name")
        override = {k: v for k, v in variant.items() if k != "name"}
        outcome = optimize(config | override)[0]
        results.append({"name": variant["name"], "stops": outcome["stops"],
                        "compounds": outcome["compounds"], "total_ms": outcome["total_ms"]})
    winners = {(tuple(row["stops"]), tuple(row["compounds"])) for row in results}
    return {"variant_count": len(results), "stable": len(winners) == 1,
            "min_ms": min(row["total_ms"] for row in results),
            "max_ms": max(row["total_ms"] for row in results), "results": results}
