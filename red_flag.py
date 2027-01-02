"""Red-flag restart accounting for deterministic strategy ledgers.

This module deliberately replays an already selected plan. It does not pretend to
predict steward decisions or re-optimise tyre performance after a stoppage.
Inputs and outputs are plain dictionaries so the feature can be used beside the
existing scenario optimiser without changing its interface.
"""
from __future__ import annotations
from copy import deepcopy
from typing import Any, Iterable

_REQUIRED = {"lap", "compound", "wear_age", "pace_ms", "pit_ms"}

def _checked_ledger(ledger: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = [deepcopy(row) for row in ledger]
    if not rows:
        raise ValueError("ledger must contain at least one lap")
    previous = 0
    for row in rows:
        if not isinstance(row, dict) or not _REQUIRED.issubset(row):
            raise ValueError("each ledger row needs lap, compound, wear_age, pace_ms and pit_ms")
        lap = row["lap"]
        if type(lap) is not int or lap != previous + 1:
            raise ValueError("ledger laps must be consecutive integers starting at 1")
        previous = lap
        if type(row["wear_age"]) is not int or row["wear_age"] < 0:
            raise ValueError("wear_age must be a non-negative integer")
        for key in ("pace_ms", "pit_ms"):
            if type(row[key]) is not int or row[key] < 0:
                raise ValueError(f"{key} must be a non-negative integer")
    return rows

def replay_red_flag(ledger: Iterable[dict[str, Any]], red_flag_lap: int, *,
                    restart_loss_ms: int = 0,
                    restart_compound: str | None = None) -> list[dict[str, Any]]:
    """Replay a plan after a red flag at the end of red_flag_lap."""
    rows = _checked_ledger(ledger)
    last_lap = rows[-1]["lap"]
    if type(red_flag_lap) is not int or not 1 <= red_flag_lap < last_lap:
        raise ValueError("red_flag_lap must be before the final ledger lap")
    if type(restart_loss_ms) is not int or restart_loss_ms < 0:
        raise ValueError("restart_loss_ms must be a non-negative integer")
    if restart_compound is not None and (
        not isinstance(restart_compound, str) or not restart_compound.strip()
    ):
        raise ValueError("restart_compound must be a non-empty string")

    running = 0
    result = []
    for row in rows:
        lap = row["lap"]
        is_restart = lap == red_flag_lap + 1
        if lap > red_flag_lap:
            row["wear_age"] = 0 if is_restart else row["wear_age"]
            if is_restart and restart_compound is not None:
                row["compound"] = restart_compound
        row["red_flag_restart"] = is_restart
        row["restart_loss_ms"] = restart_loss_ms if is_restart else 0
        running += row["pace_ms"] + row["pit_ms"] + row["restart_loss_ms"]
        row["cumulative_ms"] = running
        result.append(row)
    return result

def restart_summary(ledger: Iterable[dict[str, Any]], red_flag_lap: int, *,
                    restart_loss_ms: int = 0,
                    restart_compound: str | None = None) -> dict[str, Any]:
    """Return a compact, auditable summary of one restart assumption."""
    rows = replay_red_flag(ledger, red_flag_lap,
                           restart_loss_ms=restart_loss_ms,
                           restart_compound=restart_compound)
    restart_row = rows[red_flag_lap]
    return {
        "red_flag_lap": red_flag_lap,
        "restart_lap": red_flag_lap + 1,
        "completed_laps": red_flag_lap,
        "remaining_laps": len(rows) - red_flag_lap,
        "restart_compound": restart_row["compound"],
        "total_ms": rows[-1]["cumulative_ms"],
        "added_restart_loss_ms": restart_loss_ms,
        "assumptions": [
            "completed laps and the chosen strategy are not re-optimised",
            "tyre age resets at the first lap after the red flag",
            "restart loss is a synthetic explicit input in milliseconds",
        ],
    }

def compare_restart_options(ledger: Iterable[dict[str, Any]], red_flag_lap: int,
                            options: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rank named restart assumptions without mutating the input ledger."""
    options = list(options)
    if not options:
        raise ValueError("provide at least one restart option")
    summaries = []
    for option in options:
        if not isinstance(option, dict):
            raise ValueError("each restart option must be an object")
        unknown = set(option) - {"name", "restart_loss_ms", "restart_compound"}
        if unknown or not isinstance(option.get("name"), str) or not option["name"].strip():
            raise ValueError("options need a unique non-empty name and known fields")
        summary = restart_summary(
            ledger, red_flag_lap,
            restart_loss_ms=option.get("restart_loss_ms", 0),
            restart_compound=option.get("restart_compound"),
        )
        summary["name"] = option["name"]
        summaries.append(summary)
    if len({item["name"] for item in summaries}) != len(summaries):
        raise ValueError("restart option names must be unique")
    return sorted(summaries, key=lambda item: (item["total_ms"], item["name"]))
