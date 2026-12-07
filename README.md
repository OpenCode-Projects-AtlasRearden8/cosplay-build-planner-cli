# Cosplan

A local-first Python CLI for cosplayers juggling foam, fabric, paint, budgets, and convention deadlines. Cosplan tracks costume parts, materials, costs, work time, and drying time, then works backward from the con date to produce a dated build schedule and a shopping list in Markdown or JSON.

No account, no cloud, no API key required. Everything lives in one readable JSON file.

Built and maintained by [Asdale Dynamics, LLC](https://dylanasdale.github.io).

## Why it exists

A con deadline is unforgiving. Paint needs 24 hours between coats, glue needs to cure, and sewing always takes longer than planned. A plain checklist does not know that a 48-hour drying window makes a "quick" paint job impossible two days before the con. Cosplan puts work hours, drying hours, dependencies, quantities, and unit costs in one place and schedules the remaining parts backward from your deadline.

## Features

- Costume parts with status, work hours (sewing, cutting, sanding, assembly), drying hours, notes, and dependencies.
- Materials with category, unit, quantity needed, quantity already owned, and unit cost.
- Automatic budget summary: planned, already owned, and left to spend.
- Backward schedule from the con date with a configurable buffer.
- Clear warning when the plan no longer fits before today.
- Markdown and JSON exports for schedules and shopping lists.
- Optional build-order suggestion from any OpenAI-compatible endpoint.
- Default endpoint is local Ollama; when it is unavailable, a deterministic local fallback still returns a dependency-first order.
- Zero runtime dependencies beyond the Python standard library.

## Install

Requires Python 3.9 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

You can also run it without installing, from the project folder:

```bash
python -m cosplan --help
```

## Usage

The commands below are copy-paste ready. They create `cosplan.json` in the current folder. Put global options such as `--data` and `--today` before the subcommand.

### 1. Create a plan

```bash
python -m cosplan init "Astarion" --con "Gen Con" --date 2026-08-01 --buffer-days 2 --hours-per-day 2
```

### 2. Add materials

```bash
python -m cosplan material add "EVA Foam" --category foam --unit sheet --quantity 4 --have 1 --unit-cost 5
python -m cosplan material add "Silver paint" --category paint --unit can --quantity 2 --have 0 --unit-cost 8
python -m cosplan material add "Lining fabric" --category fabric --unit yard --quantity 3 --have 3 --unit-cost 12
```

### 3. Add parts, time, and dependencies

```bash
python -m cosplan part add "Foam pauldron" --work-hours 6 --dry-hours 24 --material "EVA Foam:2"
python -m cosplan part add "Painted pauldron" --work-hours 2 --dry-hours 48 --depends-on "Foam pauldron" --material "Silver paint:1"
python -m cosplan part add "Lined cape" --work-hours 8 --dry-hours 0 --material "Lining fabric:2"
```

### 4. Check progress and budget

```bash
python -m cosplan status
python -m cosplan part list
python -m cosplan material list
```

### 5. Update progress

```bash
python -m cosplan part status "Foam pauldron" in-progress
python -m cosplan part status "Foam pauldron" done
```

Valid statuses are `todo`, `in-progress`, and `done`. Done parts are removed from the remaining schedule.

### 6. Export the build schedule

```bash
python -m cosplan schedule
python -m cosplan schedule --format json --output schedule.json
python -m cosplan schedule --output schedule.md
```

### 7. Export the shopping list

```bash
python -m cosplan shopping
python -m cosplan shopping --format json --output shopping.json
python -m cosplan shopping --output shopping.md
```

Only materials where the needed quantity exceeds what you already own appear on the shopping list.

### 8. Ask a local model for a build order (optional)

Start an OpenAI-compatible server such as Ollama, pull a model, and run:

```bash
ollama pull llama3.2
python -m cosplan suggest
```

Point at another endpoint or model:

```bash
python -m cosplan suggest --base-url http://localhost:11434/v1 --model llama3.2
```

If the endpoint is not running, Cosplan prints a local dependency-first order and a short note explaining the fallback. It never requires an API key. For an endpoint that does require one, set `COSPLAN_API_KEY` in your environment; it is read at runtime and never written to disk.

### Deterministic output for screenshots or tests

```bash
python -m cosplan --today 2026-07-01 --data cosplan.json schedule
```

## How the schedule works

1. Parts are sorted so dependencies come first.
2. Parts marked `done` are excluded from the remaining plan.
3. Each part claims whole calendar days: `ceil(work_hours / hours_per_day)` work days plus `ceil(dry_hours / 24)` drying days.
4. The plan is laid out backward from `con_date - buffer_days`, one part at a time, so drying windows are reserved rather than skipped.
5. If the earliest start date is before today, the schedule reports `fits: false` and how many days it overflows.

The model is intentionally conservative: it assumes you work on one part at a time. That makes the output easy to follow and prevents cure time from being hidden behind parallel tasks.

## Data file

Everything is stored in `cosplan.json`. It is plain JSON and safe to edit by hand. Use `--data path/to/file.json` to keep multiple costumes separate. Run `python -m cosplan validate` after manual edits.

## Tests

The test suite uses pytest and runs fully offline.

```bash
python -m pip install pytest
python -m pytest
```

To install the test extra:

```bash
python -m pip install -e ".[test]"
python -m pytest
```

## Project layout

```text
cosplan/
  ai.py          Optional OpenAI-compatible client and offline fallback
  cli.py         Argument parsing and commands
  export.py      Markdown and JSON output
  model.py       Data classes, validation, dependency ordering
  schedule.py    Backward scheduling and budget math
  storage.py     Atomic JSON persistence
tests/           Offline pytest suite
```

## License

MIT. See [LICENSE](LICENSE).

Copyright (c) 2026 Asdale Dynamics, LLC.

## Credit

Cosplan is a project of **Asdale Dynamics, LLC**, which builds beginner-friendly AI education, books, guides, and practical local-first tools. Learn more at [dylanasdale.github.io](https://dylanasdale.github.io).
