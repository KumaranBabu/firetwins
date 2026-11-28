# Contributing to FireTwins

1. Open an issue first for anything larger than a small fix.
2. Read and agree to the [CLA](CLA.md). Pull requests without it cannot be merged.
3. Code style: type hints, small functions, tests for new behaviour (`python -X utf8 -m pytest tests -q`).
4. Layering: Qt-free logic in `src/pyfds/api`, `domain`, `io`, `meshing`; widgets only in `src/pyfds/gui`.
5. Do not add dependencies with licences that conflict with GPL-3.0-or-later; check `THIRD-PARTY-NOTICES.md`.
6. Features that were free stay free; paid add-ons live in separate private packages, not in this repository.
