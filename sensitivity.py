"""One-at-a-time sensitivity checks for the classic seconds model."""
from strategy import compare


def compare_cases(cases):
    """Compare named classic-model cases and report decision changes."""
    if not isinstance(cases, list) or not cases:
        raise ValueError("provide named cases")
    rows = []
    for case in cases:
        if not isinstance(case, dict) or not isinstance(case.get("name"), str):
            raise ValueError("each case needs a name")
        options = {k: v for k, v in case.items() if k != "name"}
        best = compare(**options)[0]
        rows.append({"name": case["name"], "stops": best.stops,
                     "seconds": best.seconds})
    return {"changed": len({tuple(row["stops"]) for row in rows}) > 1, "cases": rows}
