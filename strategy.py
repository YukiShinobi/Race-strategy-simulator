"""Educational linear tyre degradation, not an F1 prediction engine."""
from dataclasses import dataclass, asdict
from itertools import combinations
import json
import argparse
import math

def race_time(laps, stops=(), base_lap_s=90.0, degradation_s=0.1, pit_loss_s=20.0):
    if type(laps) is not int or laps < 1:
        raise ValueError("laps must be a positive integer")
    for name, value in (("base_lap_s", base_lap_s), ("degradation_s", degradation_s), ("pit_loss_s", pit_loss_s)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError(name + " must be finite and non-negative")
    if base_lap_s == 0:
        raise ValueError("base lap must be positive")
    stops = tuple(stops)
    if any(type(lap) is not int or not 1 <= lap < laps for lap in stops):
        raise ValueError("pit stops must be after a lap and before the final lap")
    if len(set(stops)) != len(stops):
        raise ValueError("duplicate pit stops")
    age, total = 0, 0.0
    for lap in range(1, laps + 1):
        total += base_lap_s + age * degradation_s
        age += 1
        if lap in stops:
            total += pit_loss_s
            age = 0
    return total


@dataclass(frozen=True)
class Plan:
    stops: tuple[int, ...]
    seconds: float
    gap: float = 0.0


def compare(laps=52, base=90.0, wear=0.08, loss=21.0, neutral_lap=None,
            reduced_loss=11.0):
    """Return the fastest plan for each stop count, ranked by race time."""
    if type(laps) is not int or not 1 <= laps <= 200:
        raise ValueError("choose a race length between 1 and 200 laps")
    if neutral_lap is not None and (type(neutral_lap) is not int or not 1 <= neutral_lap < laps):
        raise ValueError("the discounted stop must happen before the finish")
    # Reuse the reference model's validation. Both costs are specified in seconds.
    race_time(1, (), base, wear, loss)
    race_time(1, (), base, wear, reduced_loss)
    if neutral_lap is not None and reduced_loss > loss:
        raise ValueError("discounted pit cost cannot exceed normal pit cost")

    def estimate(stops):
        # Stint lengths 1..n contribute tyre ages 0..n-1.
        boundaries = (0,) + stops + (laps,)
        ages = sum((b - a) * (b - a - 1) // 2 for a, b in zip(boundaries, boundaries[1:]))
        pit = sum(reduced_loss if lap == neutral_lap else loss for lap in stops)
        result = base * laps + wear * ages + pit
        if not math.isfinite(result):
            raise ValueError("race time exceeds numeric range")
        return Plan(stops, result)

    def rank(plan):
        return plan.seconds, len(plan.stops), plan.stops

    best = []
    for count in range(min(laps, 3)):
        schedules = combinations(range(1, laps), count)
        best.append(min(map(estimate, schedules), key=rank))
    best.sort(key=rank)
    return [Plan(p.stops, p.seconds, p.seconds - best[0].seconds) for p in best]


def main():
    parser = argparse.ArgumentParser(description="Compare synthetic zero-, one- and two-stop races.")
    parser.add_argument("--laps", type=int, default=52)
    parser.add_argument("--base", type=float, default=90.0, help="fresh tyre lap time (s)")
    parser.add_argument("--wear", type=float, default=0.08, help="seconds lost per tyre lap")
    parser.add_argument("--loss", type=float, default=21.0, help="pit loss (s)")
    parser.add_argument("--neutral-lap", type=int, help="single lap after which pit loss is reduced")
    parser.add_argument("--reduced-loss", type=float, default=11.0)
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = vars(parser.parse_args())
    as_json = args.pop("json")
    try:
        plans = compare(**args)
    except ValueError as exc:
        parser.error(str(exc))
    if as_json:
        print(json.dumps([asdict(plan) for plan in plans], indent=2))
        return
    print("Pit after lap     Total (s)    Gap (s)")
    for plan in plans:
        label = ", ".join(map(str, plan.stops)) or "No stop"
        print(f"{label:16}  {plan.seconds:9.3f}  {plan.gap:+9.3f}")


if __name__ == "__main__":
    main()
