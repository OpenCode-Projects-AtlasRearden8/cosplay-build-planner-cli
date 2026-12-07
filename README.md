# Cosplan

A local-first Python CLI for cosplayers juggling foam, fabric, paint, budgets, and convention deadlines. Cosplan tracks costume parts, materials, costs, work time, drying time, and an optional target budget, then works backward from the con date to produce a dated build schedule and a shopping list in Markdown or JSON.

No account, no cloud, no API key required. Everything lives in one readable JSON file.

Built and maintained by [Asdale Dynamics, LLC](https://dylanasdale.github.io).

## Why it exists

A con deadline is unforgiving. Paint needs 24 hours between coats, glue needs to cure, and sewing always takes longer than planned. A plain checklist does not know that a 48-hour drying window makes a "quick" paint job impossible two days before the con. Cosplan puts work hours, drying hours, dependencies, quantities, and unit costs in one place and schedules the remaining parts backward from your deadline.

## Features

- Costume parts with status, work hours (sewing, cutting, sanding, assembly), drying hours, notes, and dependencies.
- Materials with category, unit, quantity needed, quantity already owned, and unit cost.
- Automatic budget summary: planned, already owned, and left to spend.
- Optional target budget with an under/over comparison.
- Edit parts and materials after real costs, stock, or time estimates change.
- Backward schedule from the con date with a configurable buffer.
- Clear warning when the plan no longer fits before today.
- Markdown and JSON exports for schedules and shopping lists.
- Optional build-order suggestion from any OpenAI-compatible endpoint.
- Default endpoint is local Ollama; when it is unavailable, a deterministic local fallback still returns a dependency-first order.
- Friendly errors for malformed or hand-edited project files.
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
python -m cosplan init "Astarion" --con "Gen Con" --date 2026-08-01 --buffer-days 2 --hours-per-day 2 --budget 100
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

### 5. Update progress and real-world details

```bash
python -m cosplan part status "Foam pauldron" in-progress
python -m cosplan part status "Foam pauldron" done
python -m cosplan part edit "Painted pauldron" --work-hours 3 --notes "Second coat needs 24 hours"
python -m cosplan material edit "EVA Foam" --have 2 --unit-cost 5.5
```

Valid statuses are `todo`, `in-progress`, and `done`. Done parts are removed from the remaining schedule.

`part edit` replaces only the fields you pass. Use `--depends-on` or `--material` to replace all links, and `--no-dependencies` or `--no-materials` to clear them. `material edit` is the fastest way to record a purchase or a price change without deleting and re-adding the material.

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

## Command reference

| Command | What it does |
| --- | --- |
| `init NAME` | Create a new plan and JSON file. |
| `config` | Change the project name, con, date, buffer, pace, currency, or target budget. |
| `part add` | Add a part with work hours, drying hours, status, dependencies, and material links. |
| `part edit` | Update any part field, replace dependencies or material links, or clear them. |
| `part status` | Set a part to `todo`, `in-progress`, or `done`. |
| `part list` / `part remove` | Review or delete parts. |
| `material add` | Add a material with category, unit, needed quantity, owned quantity, and unit cost. |
| `material edit` | Update stock, cost, unit, or category after a purchase or price change. |
| `material list` / `material remove` | Review or delete materials. |
| `status` | Show the countdown, progress, budget, schedule window, and part table. |
| `schedule` | Export the build schedule as Markdown or JSON. |
| `shopping` | Export the shopping list as Markdown or JSON. |
| `suggest` | Ask an OpenAI-compatible endpoint for a build order, with offline fallback. |
| `validate` | Check the project file after hand edits. |

## Sample exports

A schedule export looks like this:

```text
# Build schedule: Astarion

**Convention:** Gen Con
**Countdown:** 31 day(s) until the convention.
**Con date:** 2026-08-01
**Build deadline:** 2026-07-30 (2 buffer day(s))
**Assumed pace:** 2 hour(s) per build day

| Part | Status | Start | Finish | Work | Dry | Depends on |
| --- | --- | --- | --- | ---: | ---: | --- |
| Foam pauldron | todo | 2026-07-20 | 2026-07-23 | 6h (3d) | 24h (1d) | - |
| Lined cape | todo | 2026-07-24 | 2026-07-27 | 8h (4d) | 0h (0d) | - |
| Painted pauldron | todo | 2026-07-28 | 2026-07-30 | 2h (1d) | 48h (2d) | Foam pauldron |

**Remaining work:** 16 hour(s); **drying time:** 72 hour(s).
```

A shopping export with a target budget looks like this:

```text
# Shopping list: Astarion

**Planned budget:** $72.00
**Target budget:** $100.00 ($28.00 under)
**Already owned:** $41.00
**Left to spend:** $31.00

| Material | Category | Need | Have | Buy | Unit cost | Line cost |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| EVA Foam | foam | 4 sheet | 1 | 3 sheet | $5.00 | $15.00 |
| Silver paint | paint | 2 can | 0 | 2 can | $8.00 | $16.00 |

**To buy:** 2 material(s).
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

The file has a small, stable shape:

```json
{
  "schema_version": 1,
  "name": "Astarion",
  "con_name": "Gen Con",
  "con_date": "2026-08-01",
  "buffer_days": 2,
  "hours_per_day": 2.0,
  "currency": "USD",
  "budget": 100.0,
  "parts": [
    {
      "slug": "foam-pauldron",
      "name": "Foam pauldron",
      "work_hours": 6.0,
      "dry_hours": 24.0,
      "status": "todo",
      "depends_on": [],
      "materials": [{"material": "eva-foam", "quantity": 2.0}],
      "notes": ""
    }
  ],
  "materials": [
    {
      "slug": "eva-foam",
      "name": "EVA Foam",
      "category": "foam",
      "unit": "sheet",
      "quantity": 4.0,
      "have": 1.0,
      "unit_cost": 5.0
    }
  ]
}
```

`budget` is optional; `0` means no target. Material slugs are derived from names, and part `depends_on` and material links use those slugs.

## Troubleshooting

**The schedule says it does not fit.**
Reduce scope, add build days by raising `--hours-per-day`, lower the buffer with `config --buffer-days`, recruit help, or choose a later convention. The overflow number tells you how many days the current plan starts before today.

**`suggest` printed a local fallback.**
That is expected when no model server is running. Start Ollama and pull a model, or point `--base-url` at another OpenAI-compatible endpoint. The rest of Cosplan works without a model.

**A purchase changed the shopping list.**
Record what you bought with `material edit "EVA Foam" --have 3`. The list and budget totals update on the next run.

**I hand-edited the JSON and now it fails.**
Run `python -m cosplan validate` to see the first problem. The CLI also reports malformed JSON, invalid numbers, and unknown references without a traceback. Keep a copy of the file before large manual edits.

**A date looks off.**
Use `--today YYYY-MM-DD` before the subcommand to pin the countdown and schedule to a fixed reference date.

**Why one part at a time?**
The scheduler is deliberately conservative. Serializing parts makes drying windows visible and avoids pretending you can paint, sew, and glue simultaneously. If you truly work in parallel, use a larger `hours_per_day` or split the work into smaller parts.

## Privacy

Cosplan makes no network calls unless you run `suggest`. It writes only the project JSON and any export path you choose. There is no telemetry, no account, and no bundled key. If you use an authenticated endpoint, provide the key through the `COSPLAN_API_KEY` environment variable at runtime rather than putting it in a file.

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
