"""Deterministic, synthetic race scenarios. Times and costs use integer milliseconds."""
import argparse
from functools import lru_cache
from itertools import combinations, product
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


def optimize(config, *, first_stops=False, history=None):
    allowed = {"laps", "compounds", "start", "pit_ms", "wet", "safety_car",
               "sc_lap_ms", "sc_pit_ms", "vsc", "vsc_lap_ms", "vsc_pit_ms", "pit_windows", "start_age", "min_compounds"}
    if not isinstance(config, dict) or config.keys() - allowed:
        raise ValueError("check scenario keys")
    laps = integer(config.get("laps"), "laps", 1, 200)
    pit = integer(config.get("pit_ms"), "pit_ms")
    wet = expand(config.get("wet", []), laps)
    neutral = expand(config.get("safety_car", []), laps)
    sc_pit = integer(config.get("sc_pit_ms", pit), "sc_pit_ms", 0, pit)
    sc_lap = integer(config.get("sc_lap_ms", None if neutral else 1), "sc_lap_ms", 1)
    virtual = expand(config.get("vsc", []), laps)
    if virtual & neutral:
        raise ValueError("safety car and VSC laps must be disjoint")
    vsc_pit = integer(config.get("vsc_pit_ms", pit), "vsc_pit_ms", 0, pit)
    vsc_lap = integer(config.get("vsc_lap_ms", None if virtual else 1), "vsc_lap_ms", 1)
    windows = (expand(config["pit_windows"], laps - 1) if "pit_windows" in config
               else set(range(1, laps)))
    compounds = config.get("compounds")
    if not isinstance(compounds, dict) or not 1 <= len(compounds) <= 8:
        raise ValueError("provide 1–8 named compounds")
    required = {"dry_ms", "wet_ms", "wear_ms", "life"}
    for name, tyre in compounds.items():
        if (not isinstance(name, str) or not name.strip() or not isinstance(tyre, dict)
                or not required <= tyre.keys() or tyre.keys() - required - {"sets", "warmup_ms", "cliff_age", "cliff_ms"}):
            raise ValueError("each compound needs dry_ms, wet_ms, wear_ms and life")
        integer(tyre["life"], "life", 1, 200)
        integer(tyre.get("sets", 3), "sets", 0, 3)
        integer(tyre.get("warmup_ms", 0), "warmup_ms")
        if "cliff_age" in tyre or "cliff_ms" in tyre:
            integer(tyre.get("cliff_age"), "cliff_age", 1, 199)
            integer(tyre.get("cliff_ms"), "cliff_ms")
        integer(tyre["wear_ms"], "wear_ms")
        for key in ("dry_ms", "wet_ms"):
            integer(tyre[key], key, 1)
    start = config.get("start")
    if start is not None and (not isinstance(start, str) or start not in compounds):
        raise ValueError("unknown starting compound")

    start_age = integer(config.get("start_age", 0), "start_age", 0, 199)
    if start_age and start is None:
        raise ValueError("start_age needs a starting compound")
    minimum = integer(config.get("min_compounds", 1), "min_compounds", 1, 3)
    stock = {name: tyre.get("sets", 3) for name, tyre in compounds.items()}

    through, fixed, fitted = 0, (), ()
    if history is not None:
        if not isinstance(history, dict) or set(history) != {"through", "stops", "compounds"}:
            raise ValueError("history needs through, stops and compounds")
        through = integer(history["through"], "through", 1, laps)
        if not all(isinstance(history[k], list) for k in ("stops", "compounds")):
            raise ValueError("stops and compounds must be lists")
        fixed, fitted = tuple(history["stops"]), tuple(history["compounds"])
        if (len(fixed) > 2 or len(fitted) != len(fixed) + 1
                or any(type(x) is not int or x not in windows or x > through for x in fixed)
                or fixed != tuple(sorted(set(fixed)))
                or any(not isinstance(x, str) or x not in compounds for x in fitted)):
            raise ValueError("invalid pit history")
        windows = set(fixed) | {lap for lap in windows if lap > through}

    # Prefix counts let each proposed stint be evaluated in constant time per tyre.
    wet_count, sc_count, vsc_count = [0], [0], [0]
    for lap in range(1, laps + 1):
        wet_count.append(wet_count[-1] + (lap in wet and lap not in neutral and lap not in virtual))
        vsc_count.append(vsc_count[-1] + (lap in virtual))
        sc_count.append(sc_count[-1] + (lap in neutral))

    @lru_cache(maxsize=None)
    def stint(a, b):
        length = b - a
        slow = sc_count[b] - sc_count[a]
        rain = wet_count[b] - wet_count[a]
        vslow = vsc_count[b] - vsc_count[a]
        green = length - slow - vslow
        prior = start_age if a == 0 else 0
        candidates = {}
        for name, tyre in compounds.items():
            if length + prior > tyre["life"] or (a == 0 and start and start != name):
                continue
            cost = ((green - rain) * tyre["dry_ms"] + rain * tyre["wet_ms"]
                    + slow * sc_lap + vslow * vsc_lap
                    + tyre["wear_ms"] * (green * prior + green * (green - 1) // 2))
            if "cliff_age" in tyre:
                cost += max(0, green - max(0, tyre["cliff_age"] - prior)) * tyre["cliff_ms"]
            if green and not prior:
                cost += tyre.get("warmup_ms", 0)
            candidates[name] = cost
        return candidates

    def loss(lap):
        return sc_pit if lap in neutral else vsc_pit if lap in virtual else pit

    def plans(count):
        if count + 1 < minimum or count < len(fixed):
            return
        # Stock and variety couple stints. Precompute legal compound orders once
        # per stop count and keep the independent fast path for unlimited sets.
        orders = None
        if fitted or minimum > 1 or min(stock.values()) < count + 1:
            orders = [names for names in product(compounds, repeat=count + 1)
                      if names[:len(fitted)] == fitted and (not start or names[0] == start)
                      and len(set(names)) >= minimum
                      and all(names.count(n) <= stock[n] for n in set(names))]
            if not orders:
                return
        for stops in combinations(sorted(windows), count):
            if stops[:len(fixed)] != fixed:
                continue
            edges = (0,) + stops + (laps,)
            parts = [stint(a, b) for a, b in zip(edges, edges[1:])]
            if not all(parts):
                continue
            if orders is None:
                names = tuple(min(part, key=lambda n: (part[n], n)) for part in parts)
                cost = sum(part[n] for part, n in zip(parts, names))
            else:
                best = None
                for order in orders:
                    cost = 0
                    for part, name in zip(parts, order):
                        if name not in part:
                            break
                        cost += part[name]
                    else:
                        if best is None or (cost, order) < best:
                            best = cost, order
                if best is None:
                    continue
                cost, names = best
            yield cost + sum(map(loss, stops)), stops, names

    def rank(plan):
        return plan[0], len(plan[1]), plan[1], plan[2]

    winners = {}
    for count in range(3):
        for plan in plans(count):
            key = (plan[1][0] if count else None) if first_stops else count
            if key not in winners or rank(plan) < rank(winners[key]):
                winners[key] = plan
    ranked = sorted(winners.values(), key=rank)
    if not ranked:
        raise ValueError("no feasible strategy within tyre constraints, pit windows and two stops")
    if first_stops:
        return [dict(first_stop=stops[0] if stops else None, stops=stops, compounds=names,
                     total_ms=total, gap_ms=total - ranked[0][0])
                for total, stops, names in ranked]
    result = []
    for total, stops, names in ranked:
        ledger = []
        index = running = 0
        age = start_age
        for lap in range(1, laps + 1):
            name = names[index]
            tyre = compounds[name]
            warmup = tyre.get("warmup_ms", 0) if lap not in neutral and lap not in virtual and age == 0 else 0
            cliff = tyre.get("cliff_ms", 0) if age >= tyre.get("cliff_age", 200) else 0
            pace = (sc_lap if lap in neutral else vsc_lap if lap in virtual else
                    tyre["wet_ms" if lap in wet else "dry_ms"] + age * tyre["wear_ms"] + warmup + cliff)
            charge = loss(lap) if lap in stops else 0
            running += pace + charge
            ledger.append(dict(lap=lap, compound=name, wear_age=age, wet=lap in wet,
                               safety_car=lap in neutral, vsc=lap in virtual, pace_ms=pace,
                               cliff_ms=0 if lap in neutral or lap in virtual else cliff, warmup_ms=warmup, pit_ms=charge,
                               cumulative_ms=running))
            if lap in stops:
                index += 1
                age = 0
            elif lap not in neutral and lap not in virtual:
                age += 1
        result.append(dict(stops=stops, compounds=names, total_ms=total,
                           gap_ms=total - ranked[0][0], ledger=ledger))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("--first-stops", action="store_true",
                        help="rank the best continuation for each feasible first stop")
    parser.add_argument("--history", type=Path, help="lock calls through a completed lap")
    args = parser.parse_args()
    try:
        print(json.dumps(optimize(json.loads(args.scenario.read_text(encoding="utf8")),
                                  first_stops=args.first_stops,
                                  history=json.loads(args.history.read_text(encoding="utf8"))
                                  if args.history else None), indent=2))
    except (ValueError, OSError) as error:
        parser.error(str(error))
