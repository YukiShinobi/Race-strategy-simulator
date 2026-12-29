"""Compare an exact synthetic pit plan with the fastest feasible plan."""
import argparse
import json
from pathlib import Path

from scenario import optimize


def audit(config, plan):
    winner = optimize(config)[0]
    if not isinstance(plan, dict) or set(plan) != {"stops", "compounds"}:
        raise ValueError("provide stops and compounds")
    chosen, = optimize(config, history=dict(plan, through=config["laps"]))
    trace = []
    pace = pits = 0
    for actual, best in zip(chosen["ledger"], winner["ledger"], strict=True):
        pace += actual["pace_ms"] - best["pace_ms"]
        pits += actual["pit_ms"] - best["pit_ms"]
        trace.append(dict(lap=actual["lap"], pace_delta_ms=pace,
                          pit_delta_ms=pits, total_delta_ms=pace + pits))
    return dict(optimal_stops=winner["stops"], optimal_compounds=winner["compounds"],
                chosen_total_ms=chosen["total_ms"], lost_ms=pace+pits, cumulative=trace)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(json.loads(args.scenario.read_text(encoding="utf8")),
                               json.loads(args.plan.read_text(encoding="utf8"))), indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
