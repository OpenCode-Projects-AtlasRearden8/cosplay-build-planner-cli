# Status

## What was built

Cosplan is a local-first Python CLI for planning a cosplay build against a convention deadline. It stores a costume's parts and materials in one JSON file, tracks work hours, drying hours, quantities, owned stock, unit costs, and dependencies, then schedules the unfinished parts backward from the con date.

Included:

- `cosplan` package with CLI, data model, validation, atomic JSON storage, scheduling, Markdown/JSON export, and an optional OpenAI-compatible suggestion client.
- Commands: `init`, `config`, `part add|status|list|remove`, `material add|list|remove`, `status`, `schedule`, `shopping`, `suggest`, `validate`.
- Budget summary (planned, already owned, left to spend) and a shopping list that omits fully owned materials.
- Backward schedule with a configurable buffer, per-part work/drying day math, dependency ordering, and an explicit overflow warning when the plan no longer fits.
- Optional `suggest` command defaulting to a local Ollama endpoint at `http://localhost:11434/v1`; any OpenAI-compatible endpoint works. When unreachable, a deterministic dependency-first fallback is printed.
- Offline pytest suite, README with copy-paste usage, MIT LICENSE with the required copyright line, and Asdale Dynamics, LLC credit.
- `idea.md` quality-gate record with a BUILD verdict.

## How to run

From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m cosplan --help
```

Without installing:

```bash
python -m cosplan --help
```

Quick smoke run:

```bash
python -m cosplan init "Astarion" --con "Gen Con" --date 2026-08-01 --buffer-days 2 --hours-per-day 2
python -m cosplan material add "EVA Foam" --category foam --unit sheet --quantity 4 --have 1 --unit-cost 5
python -m cosplan part add "Foam pauldron" --work-hours 6 --dry-hours 24 --material "EVA Foam:2"
python -m cosplan --today 2026-07-01 status
python -m cosplan --today 2026-07-01 schedule
python -m cosplan shopping
python -m cosplan suggest
```

## Verification results

- `python3 -m pytest -q` -> **34 passed** offline.
- `python3 -m compileall -q cosplan` -> compile OK.
- End-to-end CLI run with a three-part Astarion plan: init, three materials, three parts with a dependency, status, Markdown and JSON schedule exports, Markdown and JSON shopping exports, and `validate` all succeeded.
- Exported schedule JSON parsed successfully (`fits: true`, deadline `2026-07-30`, 3 entries).
- Exported shopping JSON parsed successfully (`planned: 72.0`, `owned: 41.0`, `remaining: 31.0`).
- Offline fallback verified against an unreachable endpoint (`http://127.0.0.1:1/v1`): exited 0 and printed the local dependency-first order with a note explaining the fallback.
- No TODO, FIXME, placeholder, or secret content found in the repository.

## Known gaps

- The scheduler assumes one part is worked on at a time. Parallel work and shared drying space are not modeled.
- Calendar days are used directly; holidays, work schedules, and travel days are not special-cased.
- Materials are authoritative for budget and shopping. Linking materials to parts is informational and does not auto-consume stock.
- Currency formatting supports USD, EUR, and GBP symbols plus a generic code fallback; it does not convert values.
- The AI suggestion is advisory text. It does not alter the stored schedule, and output varies by model.
- No GUI, web server, or multi-project dashboard. Use `--data` to keep separate costume files.
