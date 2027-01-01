"""Explain a selected synthetic strategy as an auditable decision trace."""
import argparse
import json
from pathlib import Path

from scenario import optimize


def explain(config, rank=0):
    plans = optimize(config)
    if type(rank) is not int or not 0 <= rank < len(plans):
        raise ValueError("rank must select an available plan")
    plan = plans[rank]
    ledger = plan["ledger"]
    if sum(row["pace_ms"] + row["pit_ms"] for row in ledger) != plan["total_ms"]:
        raise ValueError("plan ledger does not reconcile")
    stints = []
    start = 1
    for index, stop in enumerate(plan["stops"] + (config["laps"],)):
        rows = ledger[start - 1:stop]
        stints.append({"from_lap": start, "to_lap": stop,
                       "compound": plan["compounds"][index],
                       "laps": len(rows),
                       "pit_ms": sum(row["pit_ms"] for row in rows),
                       "pace_ms": sum(row["pace_ms"] for row in rows),
                       "rain_laps": sum(row["wet"] for row in rows),
                       "safety_car_laps": sum(row["safety_car"] for row in rows)})
        start = stop + 1
    return {"schema": "strategy-decision-trace.v1", "rank": rank,
            "total_ms": plan["total_ms"], "gap_ms": plan["gap_ms"],
            "stops": list(plan["stops"]), "stints": stints,
            "assumptions": {"synthetic": True, "forecast": "perfect knowledge",
                            "traffic": "not modelled", "fuel_burn": "not modelled"}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("--rank", type=int, default=0)
    args = parser.parse_args()
    try:
        print(json.dumps(explain(json.loads(args.scenario.read_text()), args.rank), indent=2))
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
