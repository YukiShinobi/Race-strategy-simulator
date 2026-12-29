"""Optional tyre allocation checks kept separate from the optimiser."""


def validate_allocation(plan, available):
    """Ensure a proposed compound sequence respects available fresh sets."""
    if not isinstance(available, dict) or any(type(v) is not int or v < 0 for v in available.values()):
        raise ValueError("available must map compounds to non-negative set counts")
    compounds = plan.get("compounds") if isinstance(plan, dict) else None
    if not isinstance(compounds, (list, tuple)) or not compounds:
        raise ValueError("plan must contain compounds")
    used = {}
    for compound in compounds:
        used[compound] = used.get(compound, 0) + 1
    missing = {name: count - available.get(name, 0) for name, count in used.items()
               if count > available.get(name, 0)}
    return {"valid": not missing, "used": used, "missing": missing}
