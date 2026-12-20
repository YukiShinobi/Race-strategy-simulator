# Race strategy simulator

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

The discount models only the pit cost. This learning model omits traffic, compound rules, weather, fuel burn and uncertainty. The example uses synthetic assumptions, with no team affiliation. Developed with AI assistance from the [original reference model](https://github.com/YukiShinobi/Yukishinobi/pull/1).
