> **Portfolio review — 28 December 2026:** Review #2 adds tyre inventory, virtual safety car, locked completed stops and weather-risk comparison. In its synthetic example a 30 ms mean advantage carries 21.4 s of downside. Use that trade-off to explain why the first pit call should be compared for both expected and worst-case outcomes. Implementation review: [#2](https://github.com/YukiShinobi/Race-strategy-simulator/pull/2). GitHub Actions passed for the reviewed heads at the time of this documentation update. Review changes are not part of the default branch until integrated.

# Race strategy simulator

[**Try the pit strategy demo ↗**](https://yuki-motorsport-lab.vercel.app/#strategy) · [Scenario guide](#try-a-changing-race) · [Example JSON](synthetic-rain.json) · [Tests](tests/)

Turn rain and the safety car on or off to compare four precomputed runs of the 12-lap model. The best stop moves from lap 6 in the dry to lap 5 with rain, then to lap 4 when a safety car covers laps 4 and 5.

![Optimal synthetic tyre stints in dry, wet and safety-car conditions](preview.svg)

## Classic 52-lap comparison

**When is a cheaper pit stop worth taking early?** The default race lasts 52 laps. With a 90 s base lap, 0.08 s of extra time per lap of tyre age and 21 s lost in the pits, this model favours one stop after lap 26. Cut the pit loss to 11 s for just lap 20 and the optimum moves forward six laps.

| Modelled race | Best single stop | Total | Best two stops | Gap to winner |
| --- | --- | ---: | --- | ---: |
| Standard pit cost | 26 | 4,753.00 s | 17, 34 | +3.00 s |
| Reduced cost after lap 20 | 20 | 4,745.88 s | 20, 36 | +0.52 s |

## Reproduce the result

Python 3.10+, standard library only.

```sh
python strategy.py
python strategy.py --neutral-lap 20
python strategy.py --laps 45 --wear 0.12 --loss 18 --json
python -m unittest discover -s tests -v
```

## Method

The CLI checks every feasible zero-, one- and two-stop plan for 1 to 200 laps. Tyre age resets after a pit stop. A stint of length n accumulates 0 + 1 + … + (n − 1) tyre laps. Multiplying n(n − 1)/2 by the wear rate avoids simulating every lap of every schedule. Tests compare that shortcut against a separate lap-by-lap calculation. Ties favour fewer stops, then the earliest stop sequence.

Stopping on lap 20 instead of 26 incurs 36 extra tyre laps. At 0.08 s each this costs 2.88 s. Saving 10 s in the pits more than covers the penalty, leaving a net gain of **7.12 s**. Try changing the discounted loss to 19 s. The advantage disappears.

The discount models only the pit cost. The classic model omits traffic, compound rules, weather, fuel burn and uncertainty. The example uses synthetic assumptions, with no team affiliation. Developed with AI assistance from the [original reference model](https://github.com/YukiShinobi/Yukishinobi/pull/1).

## Try a changing race

Run `python scenario.py synthetic-rain.json`. The first JSON result is the winner. The example locks in soft tyres at the start and predicts rain on laps 6–12. Under the two safety-car laps the optimum is to change to intermediates after lap 4, with a total of 1,198,150 ms. In a copy of the file, set `"safety_car": []`. The best stop shifts to lap 5. During neutralisation stopping after 4 or 5 costs the same, so the earlier stop wins the tie.

All inputs are synthetic modelling choices. Times are whole milliseconds. This separate scenario CLI leaves the classic command and its seconds-based API unchanged.

- Set `laps` (1–200) and `pit_ms`. Each of up to eight compounds has fresh dry and wet times, a linear wear increment per green lap and a maximum stint length `life` in **all** laps. Omit `start` to optimise the first tyre too. Each stop fits a fresh set. Supply is unlimited by default.
- Use inclusive [first, last] pairs in `wet` and `safety_car`. During a safety car, a fixed `sc_lap_ms` replaces all pace and wear effects, tyre wear age pauses and `sc_pit_ms` replaces pit loss (defaults to normal). All other laps use the current weather's pace plus age times wear.
- `pit_windows` lists allowed end-of-lap stops. Omit for any lap before the finish, or use [] to close the lane. Overlapping ranges merge. Impossible schedules are excluded. If none survive the CLI exits with an error.
- The search checks zero, one and two stops. The optimiser considers whole compound sequences when inventory or variety limits apply. Ties prefer fewer stops, earlier stops, then alphabetical compound names. Read each plan's ledger to reconcile pace, pit charges, tyre resets and cumulative time.

Each scenario assumes known conditions and omits traffic and automatic rules enforcement. Compare several possible forecasts below. These figures are for learning only.

## What if the driver misses the pit call?

Run `python scenario.py synthetic-rain.json --first-stops`. Each row fixes the first stop, then selects the fastest feasible continuation, including a second stop if useful. A null first stop means staying out all race. Infeasible calls are omitted. Gaps compare each choice with the overall winner.

| First stop after lap | Gap | Reason |
| --- | ---: | --- |
| 4 or 5 | 0 s | Either stop gets the safety-car discount before rain |
| 3 | +11.0 s | Full pit cost |
| 6 | +21.4 s | Full pit cost plus one wet lap on worn softs |

Try these optional fields in a local copy. They describe hypothetical constraints and do not reproduce sporting regulations.

| Field | Meaning |
| --- | --- |
| Top-level `start_age` | Prior laps on the named starting set (0–199, default 0). Counts towards wear and life. A positive age requires `start`. |
| Each compound's `sets` | Available sets including the starting set, 0–3. Three covers every possible stint. Zero removes that compound from consideration. |
| Top-level `min_compounds` | Require 1–3 distinct names during the race, default 1. Applies in all weather, including neutralised stints. |
| Each compound's `warmup_ms` | Extra time on the first green lap of each fresh set, default 0. A used start skips this penalty. The ledger includes this amount in `pace_ms`. |

Set `"sets": 1` on soft and `"min_compounds": 2` at the top level. Remove rain and the safety car to see how a limited supply changes dry running. Run without the flag for the full lap ledger.

## Decide before the rain arrives

Run `python forecast.py synthetic-rain.json synthetic-forecasts.json`. The three invented forecasts give dry running a deliberately high weight of 120 out of 122. A stop after lap 6 beats lap 5 by about 30 ms on average. But in the worst case lap 6 loses **21.4 s** to the best call for that forecast. Lap 5 never loses more than **0.3 s**.

The expected choice minimises weighted total time. The minimax choice minimises the largest loss to a forecaster with perfect knowledge. Ties use the other criterion, then staying out or stopping earlier. Both assume a fixed starting compound and a commitment to the first stop lap only. Assume the forecast resolves at pit entry, before picking the new tyre and any second stop. This optimistic assumption matters. Read each call's outcomes to see where the follow-up plans differ.

Supply 1–12 named forecasts with positive integer weights up to 10,000. Each can replace the base race's `wet`, `safety_car` and `vsc` ranges. Empty lists clear a condition. These weights illustrate decisions and have no predictive basis.

## Review a call or replan mid-race

- Save `{"stops":[6],"compounds":["soft","inter"]}` as plan.json. Run `python audit.py synthetic-rain.json plan.json`. The cumulative differences compare this exact plan with the optimum. Of the 21.4 s lost, 11 s came from the pit charge and 10.4 s from track pace.
- Save `{"through":5,"stops":[4],"compounds":["soft","hard"]}` as history.json. Run `python scenario.py synthetic-rain.json --history history.json`. The search must honour every decision through the end of lap 5, including laps without stops. It recommends intermediates after lap 6. Include the starting compound and one fitted set per stop. Past stops must be inside the supplied windows. The ledger recalculates the whole race under the given conditions, so keep the past weather unchanged.

Two optional modelling assumptions work with all three tools.

- Use `"vsc":[[2,3]], "vsc_lap_ms":105000, "vsc_pit_ms":15000` for a virtual safety car. Like the full safety car it pauses wear and warm-up but consumes tyre life. Give each type its own fixed pace and optional pit charge. Their ranges must be disjoint.
- Add `"cliff_age":5, "cliff_ms":1400` to a tyre to add a fixed 1.4 s penalty on each green lap starting with at least five laps of wear. The penalty stacks with linear wear and resets on a fresh set.
