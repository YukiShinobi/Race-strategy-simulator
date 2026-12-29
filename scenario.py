"""Deterministic, synthetic race scenarios. Times and costs use integer milliseconds."""
import argparse
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path


def integer(value, label, low=0, high=3_600_000):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label} must be an integer in [{low}, {high}]")
    return value


def expand(periods, last):
    """Inclusive lap ranges. Missing periods and explicitly empty lists differ for pits."""
    result = set()
    if not isinstance(periods, list):
        raise ValueError("expected a list of lap ranges")
    for pair in periods:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("expected [first, last]")
        first = integer(pair[0], "start", 1, last)
        end = integer(pair[1], "end", first, last)
        result.update(range(first, end + 1))
    return result

def audit_plan(config, plan):
    """Reconcile a returned plan's ledger and constraints before publication."""
    if not isinstance(plan, dict) or not isinstance(plan.get("ledger"), list):
        raise ValueError("plan must contain a ledger")
    expected = 0
    stops = tuple(plan.get("stops", ()))
    for row in plan["ledger"]:
        expected += row["pace_ms"] + row["pit_ms"]
        if row["cumulative_ms"] != expected:
            raise ValueError(f"ledger mismatch at lap {row['lap']}")
    if expected != plan.get("total_ms"):
        raise ValueError("total does not match ledger")
    expected_plan = next((item for item in optimize(config)
                          if tuple(item["stops"]) == stops), None)
    if expected_plan is None or expected_plan["total_ms"] != expected:
        raise ValueError("plan is not reproducible from scenario")
    return {"valid": True, "laps": len(plan["ledger"]), "total_ms": expected,
            "stops": list(stops)}


def optimize(config):
    allowed = {"laps", "compounds", "start", "pit_ms", "wet", "safety_car",
               "sc_lap_ms", "sc_pit_ms", "pit_windows"}
    if not isinstance(config, dict) or config.keys() - allowed:
        raise ValueError("check scenario keys")
    laps = integer(config.get("laps"), "laps", 1, 200)
    pit = integer(config.get("pit_ms"), "pit_ms")
    wet = expand(config.get("wet", []), laps)
    neutral = expand(config.get("safety_car", []), laps)
    sc_pit = integer(config.get("sc_pit_ms", pit), "sc_pit_ms", 0, pit)
    sc_lap = integer(config.get("sc_lap_ms", None if neutral else 1), "sc_lap_ms", 1)
    windows = (expand(config["pit_windows"], laps - 1) if "pit_windows" in config
               else set(range(1, laps)))
    compounds = config.get("compounds")
    if not isinstance(compounds, dict) or not 1 <= len(compounds) <= 8:
        raise ValueError("provide 1–8 named compounds")
    for name, tyre in compounds.items():
        if (not isinstance(name, str) or not name.strip() or not isinstance(tyre, dict)
                or tyre.keys() != {"dry_ms", "wet_ms", "wear_ms", "life"}):
            raise ValueError("each compound needs dry_ms, wet_ms, wear_ms and life")
        integer(tyre["life"], "life", 1, 200)
        integer(tyre["wear_ms"], "wear_ms")
        for key in ("dry_ms", "wet_ms"):
            integer(tyre[key], key, 1)
    start = config.get("start")
    if start is not None and (not isinstance(start, str) or start not in compounds):
        raise ValueError("unknown starting compound")

    # Prefix counts let each proposed stint be evaluated in constant time per tyre.
    wet_count, sc_count = [0], [0]
    for lap in range(1, laps + 1):
        wet_count.append(wet_count[-1] + (lap in wet and lap not in neutral))
        sc_count.append(sc_count[-1] + (lap in neutral))

    @lru_cache(maxsize=None)
    def stint(a, b):
        length = b - a
        slow = sc_count[b] - sc_count[a]
        rain = wet_count[b] - wet_count[a]
        green = length - slow
        candidates = []
        for name, tyre in compounds.items():
            if length > tyre["life"] or (a == 0 and start and start != name):
                continue
            cost = ((green - rain) * tyre["dry_ms"] + rain * tyre["wet_ms"]
                    + slow * sc_lap + tyre["wear_ms"] * green * (green - 1) // 2)
            candidates.append((cost, name))
        return min(candidates, default=None)

    def loss(lap):
        return sc_pit if lap in neutral else pit

    def plans(count):
        for stops in combinations(sorted(windows), count):
            edges = (0,) + stops + (laps,)
            parts = [stint(a, b) for a, b in zip(edges, edges[1:])]
            if None not in parts:
                total = sum(p[0] for p in parts) + sum(map(loss, stops))
                yield total, stops, tuple(p[1] for p in parts)

    ranked = [best for n in range(3) if (best := min(plans(n), default=None))]
    if not ranked:
        raise ValueError("no feasible strategy within tyre life, pit windows and two stops")
    ranked.sort(key=lambda plan: (plan[0], len(plan[1]), plan[1]))
    result = []
    for total, stops, names in ranked:
        ledger = []
        age = index = running = 0
        for lap in range(1, laps + 1):
            name = names[index]
            tyre = compounds[name]
            pace = (sc_lap if lap in neutral else
                    tyre["wet_ms" if lap in wet else "dry_ms"] + age * tyre["wear_ms"])
            charge = loss(lap) if lap in stops else 0
            running += pace + charge
            ledger.append(dict(lap=lap, compound=name, wear_age=age, wet=lap in wet,
                               safety_car=lap in neutral, pace_ms=pace, pit_ms=charge,
                               cumulative_ms=running))
            if lap in stops:
                index += 1
                age = 0
            elif lap not in neutral:
                age += 1
        result.append(dict(stops=stops, compounds=names, total_ms=total,
                           gap_ms=total - ranked[0][0], ledger=ledger))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(optimize(json.loads(args.scenario.read_text(encoding="utf8"))), indent=2))
    except (ValueError, OSError) as error:
        parser.error(str(error))
