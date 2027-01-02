# Red-flag restart accounting

This independent feature replays an existing deterministic strategy ledger when a red flag ends after a chosen lap. It is intentionally an accounting tool, not a race-control prediction model.

## Contract

- Completed laps and the selected strategy are preserved.
- The first lap after the stoppage is marked red_flag_restart=true and its tyre age is reset.
- restart_compound records a synthetic restart choice; it does not silently recalculate pace.
- restart_loss_ms is a clearly labelled synthetic assumption charged exactly once.
- compare_restart_options ranks named assumptions deterministically and leaves the input unchanged.

## Reproduce

    python -m unittest discover -s tests -p 'test_red_flag.py' -v

The fixture is synthetic and uses integer milliseconds. It does not represent real F1 timing, FIA rules, tyre allocation, or steward decisions. Any production use must supply permitted data and a rule-set appropriate to the event.
