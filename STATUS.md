# Status

## What was built

Cosplan is a local-first Python CLI for planning a cosplay build against a convention deadline. It stores a costume's parts and materials in one JSON file, tracks work hours (sewing, cutting, sanding, assembly), drying hours, quantities, owned stock, unit costs, an optional target budget, and dependencies, then schedules unfinished parts backward from the con date.

Included:

- `cosplan` package with CLI, data model, validation, atomic JSON storage, scheduling, Markdown/JSON export, and an optional OpenAI-compatible suggestion client.
- Commands: `init`, `config`, `part add|edit|status|list|remove`, `material add|edit|list|remove`, `status`, `schedule`, `shopping`, `suggest`, `validate`.
- Budget summary (planned, already owned, left to spend) plus an optional target budget with an under/over comparison in text and JSON.
- Editable parts and materials so real costs, stock, time estimates, notes, dependencies, and material links can be corrected without delete-and-recreate.
- Backward schedule with a configurable buffer, per-part work/drying day math, dependency ordering, and an explicit overflow warning when the plan no longer fits.
- Optional `suggest` command defaulting to a local Ollama endpoint at `http://localhost:11434/v1`; any OpenAI-compatible endpoint works. When unreachable, a deterministic dependency-first fallback is printed.
- Hardened loading for malformed JSON, invalid numbers, bad UTF-8, and unknown references, with friendly CLI errors instead of tracebacks.
- Offline pytest suite, README with copy-paste usage, command reference, sample exports, JSON shape, troubleshooting, privacy notes, MIT LICENSE with the required copyright line, and Asdale Dynamics, LLC credit.
- `idea.md` quality-gate record with a BUILD verdict.

## Review changes

The review against the original goal found the core scope present but identified four gaps that were filled:

1. **Budgets were informational only.** Added an optional target budget (`init --budget`, `config --budget`) and under/over reporting in status, shopping Markdown, and shopping JSON.
2. **Plans were hard to maintain.** Added `part edit` and `material edit` so work time, drying time, status, notes, dependencies, material links, stock, unit costs, units, and categories can be updated.
3. **Hand-edited files could traceback.** Hardened parsing for invalid numbers, malformed structures, bad UTF-8, and missing fields; all now return clear CLI errors.
4. **README was usable but thin.** Added a command reference, real sample exports, the JSON file shape, troubleshooting, privacy notes, and edit examples while keeping the Usage section copy-paste ready.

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
python -m cosplan init "Astarion" --con "Gen Con" --date 2026-08-01 --buffer-days 2 --hours-per-day 2 --budget 100
python -m cosplan material add "EVA Foam" --category foam --unit sheet --quantity 4 --have 1 --unit-cost 5
python -m cosplan part add "Foam pauldron" --work-hours 6 --dry-hours 24 --material "EVA Foam:2"
python -m cosplan part add "Painted pauldron" --work-hours 2 --dry-hours 48 --depends-on "Foam pauldron" --material "EVA Foam:1"
python -m cosplan part edit "Painted pauldron" --work-hours 3 --notes "Second coat needs 24 hours"
python -m cosplan material edit "EVA Foam" --have 2 --unit-cost 5.5
python -m cosplan --today 2026-07-01 status
python -m cosplan --today 2026-07-01 schedule
python -m cosplan shopping
python -m cosplan suggest
```

## Verification results

- `python3 -m pytest -q` -> **41 passed** offline.
- `python3 -m compileall -q cosplan` -> compile OK.
- Editable install in an isolated venv (`pip install -e . --no-build-isolation --no-deps --no-index`) succeeded; installed `cosplan --version` returned `cosplan 0.1.0`, `--help` worked, and a final installed-console smoke run produced status, schedule JSON, and shopping JSON.
- End-to-end CLI run with a two-part Astarion plan: init with budget, materials, parts, part edit, material edit, status, Markdown and JSON schedule exports, Markdown and JSON shopping exports, and `validate` all succeeded.
- Status correctly showed `$38.00 planned`, `$27.00 left to spend`, and `Target budget: $100.00 ($62.00 under)`.
- Exported schedule JSON parsed successfully (`fits: true`, deadline `2026-07-30`, 2 entries).
- Exported shopping JSON parsed successfully, including `target_budget` (`planned: 38.0`, `difference: 62.0`).
- Offline fallback verified against an unreachable endpoint (`http://127.0.0.1:1/v1`): exited 0 and printed the local dependency-first order with a note explaining the fallback.
- Corrupt JSON verified: the CLI exited with an error and printed `is not valid JSON` instead of a traceback.
- No TODO, FIXME, placeholder, secret, or key content found in the repository. No `.github/workflows` files. LICENSE copyright line is exactly `Copyright (c) 2026 Asdale Dynamics, LLC`.

## Known gaps

- The scheduler assumes one part is worked on at a time. Parallel work and shared drying space are not modeled.
- Calendar days are used directly; holidays, work schedules, and travel days are not special-cased.
- Materials are authoritative for budget and shopping. Linking materials to parts is informational and does not auto-consume stock.
- Currency formatting supports USD, EUR, and GBP symbols plus a generic code fallback; it does not convert values.
- The AI suggestion is advisory text. It does not alter the stored schedule, and output varies by model.
- No rename command for parts or materials; remove and re-add if a name must change.
- No GUI, web server, or multi-project dashboard. Use `--data` to keep separate costume files.
