# NCACA OMR / Booklet Generator

Dockerized service that generates per-student OMR booklet PDFs (Pupil
Questionnaire, Teacher Questionnaire, School Questionnaire, Achievement
Test) with globally-sequential OMR sheet numbers, backed by PostgreSQL.

## What's in the database

- **omr_counters** — one row per OMR-code series (`PQG3`, `PQG7`, `PQF4`,
  `TQ`, `SQ`, `AT`) per year. Tracks the last number issued so every new
  batch — for any school, at any time — continues the sequence instead of
  restarting. This is what makes "School A gets 1-50, School B gets 51-100"
  work correctly and safely even with concurrent requests (row-locked with
  `SELECT ... FOR UPDATE`).
- **omr_generation_log** — one row per PDF actually generated: paper type,
  school code, grade, the full OMR code, booklet set number, the PDF
  filename, and `generated_at` (timestamp, auto-set by Postgres). This is
  your audit trail — "what code was generated, and when."

## Running it

```bash
docker compose up -d --build
```

This starts Postgres and the app container. The app's `main.py` waits for
the DB, creates the tables if needed, then runs whatever command you asked
for.

### Generate booklets

```bash
docker compose run --rm app python main.py generate PQ ZEC-001 3 50
docker compose run --rm app python main.py generate PQ ZEC-001 7 50
docker compose run --rm app python main.py generate PQ ZEC-001 Form4 50
docker compose run --rm app python main.py generate TQ ZEC-001 Std7 10
docker compose run --rm app python main.py generate SQ ZEC-001 - 1
docker compose run --rm app python main.py generate AT ZEC-001 8 200
```

Grade values accepted for PQ: `3`, `Std3`, `Standard3` → PQG3 template;
`7`, `Std7`, `Standard7` → PQG7 template; `4`, `F4`, `Form4` → PQF4
template. For TQ, the same grade values additionally tick the matching
"Grade Level Taught" checkbox on the sheet. SQ doesn't need a grade — pass
`-`.

Generated PDFs land in `./output/<PAPER_TYPE>/` on the host (mounted via
the compose volume).

### Check what's been generated

```bash
docker compose run --rm app python main.py history
docker compose run --rm app python main.py history PQ
docker compose run --rm app python main.py history PQ ZEC-001
```

### Using it as a library instead of the CLI

From inside the `app` container (or any Python process with `app/` on its
path and the same env vars set):

```python
from generator import function_to_get_PQs, function_to_get_TQs, function_to_get_SQs, function_to_get_ATQs

results = function_to_get_PQs("ZEC-001", "3", 50)
for r in results:
    print(r.omr_no, r.set_no, r.generated_at, r.pdf_path)
```

Each call returns a list of `GeneratedBooklet(omr_no, set_no, pdf_path, generated_at)`.

## Numbering rules

- Each printed OMR prefix (`PQG3`, `PQG7`, `PQF4`, `TQ`, `SQ`, `AT`) has its
  **own independent, globally-sequential counter** — not shared across
  grades or paper types. First-ever PQG3 booklet is `PQG3_2026_000001`
  regardless of which school or how many TQ/SQ/AT sheets were generated
  in between.
- Digit widths: PQ = 6, TQ = 5, SQ = 4, AT = 6 (AT's width is an assumption
  — confirm against your actual national rollout scale; change it in
  `config.py` → `PAPER_CONFIGS["AT"]["width"]` if needed).
- Booklet sets rotate 1→2→3→4→5→6→1→2… across consecutive students in a
  batch.

## Templates

Located in `app/templates/`. Each has pre-printed placeholders
(`{{SCHOOL_CODE}}`, `{{GRADE}}`, `{{OMR_SUFFIX}}`, `{{SET_NO}}`, and for TQ
the three `{{TQ_TICK_*}}` checkbox markers) positioned **below** their
respective fill-lines in a slightly larger, bold font. Fields not covered
by the function's parameters (Student ID, Teacher Code, School Name,
signatures) are left blank for hand-filling, since they're collected
on-site.

If you need to adjust vertical position or font size further, look for the
`\node[anchor=west,font=\footnotesize\bfseries,...]` lines in each
template — `yshift` more negative = further below the line, `xshift` shifts
horizontally from the line's start.
