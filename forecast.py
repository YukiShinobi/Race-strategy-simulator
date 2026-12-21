"""Rank first stop decisions before a synthetic weather or neutralisation forecast is known."""
import argparse
import json
from pathlib import Path

from scenario import integer, optimize


def compare(config, forecasts):
    if not isinstance(config, dict) or not config.get("start"):
        raise ValueError("lock the starting tyre before comparing forecasts")
    if not isinstance(forecasts, dict) or not 1 <= len(forecasts) <= 12:
        raise ValueError("provide 1–12 named forecasts")
    outcomes = {}
    weights = {}
    for name, changes in forecasts.items():
        if (not isinstance(changes, dict) or not name.strip()
                or changes.keys() - {"weight", "wet", "safety_car", "vsc"}):
            raise ValueError("each forecast may override only wet, safety_car and vsc")
        weights[name] = integer(changes.get("weight"), "weight", 1, 10000)
        case = config | {k: v for k, v in changes.items() if k != "weight"}
        outcomes[name] = {p["first_stop"]: p for p in optimize(case, first_stops=True)}
    # The weather affects cost only. Be explicit about common feasible calls.
    common = set.intersection(*(set(options) for options in outcomes.values()))
    if not common:
        raise ValueError("no common first stop")
    ranked = []
    for lap in common:
        choices = {n: options[lap] for n, options in outcomes.items()}
        weighted = sum(weights[n] * p["total_ms"] for n, p in choices.items())
        worst = max(p["gap_ms"] for p in choices.values())
        ranked.append(dict(first_stop=lap, expected_ms=weighted / sum(weights.values()),
                           worst_regret_ms=worst, outcomes=choices))
    ranked.sort(key=lambda r: (r["expected_ms"], r["worst_regret_ms"], r["first_stop"] or 0))
    cautious = min(ranked, key=lambda r: r["worst_regret_ms"])
    return dict(weights=weights, expected_first_stop=ranked[0]["first_stop"],
                minimax_first_stop=cautious["first_stop"], calls=ranked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("forecasts", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(compare(json.loads(args.scenario.read_text(encoding="utf8")),
                                 json.loads(args.forecasts.read_text(encoding="utf8"))), indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
