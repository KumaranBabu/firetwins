# Changelog

## Unreleased

Fixes from the December 2026 code review (finding ids in the regression tests `tests/unit/test_review_fixes_2026_12.py`):

- FDS writer: embedded quotes are doubled; `READ_BINARY`, `VALUE(1)`/`VALUE(2)` of `&ISOF` and an odd `GVEC` now round-trip.
- Tenability: visibility uses the FDS soot extinction coefficient (8.7 m2/g); FED, layer-height and HRR-curve edge cases corrected.
- Engineering: spill-plume, filling-time, sprinkler RTI and critical-velocity corrections.
- HVAC network solver: node-pressure Newton solution with mass conservation at every node.
- Runner: watchdog for silent runs, cancel/timeout status, one run at a time; shell quoting in cluster scripts.
- Security: the overlay-patch system (`.pyfdspatch`) was removed; add-ons in the add-ons folder run only after you approve them.
- Project files are saved atomically.
- Performance: the 3D view redraws only the objects that changed, the project tree rebuilds only when a row changes, and a burst of commands in one event-loop turn is coalesced into a few refreshes.
