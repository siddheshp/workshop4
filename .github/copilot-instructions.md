# Copilot instructions

## Project shape

This is a Python 3.12, FastAPI, SQLite claims and billing service. Read
`docs/domain-primer.md` before changing billing behavior and consult the relevant
ADRs in `docs/adr/` when legacy behavior looks unusual.

- `medclaim/api.py` is the HTTP boundary. Routes translate domain results into
  Pydantic response models and delegate to billing modules.
- Billing and claims behavior is split across `medclaim/billing/` and
  `medclaim/claims/`. Most of these are era-1 procedural modules that issue SQL
  directly through `medclaim.db.connect()`.
- `medclaim/repo/` is a partially adopted era-2 data-access layer; it is not the
  only path to SQLite. Do not assume all reads and writes go through a repository.
- `medclaim/models.py` holds shared dataclasses. Use integer cents for all
  monetary values; convert only for user-facing formats.
- `medclaim/db.py` owns the schema and the process-global active database path.
  `MEDCLAIM_DB` selects the initial path; tests and seed code can change it with
  `set_active_db()`.
- `seed/data/*.json` is the source for deterministic database fixtures, built
  by `seed/build_seed.py`.

## New code: era 3

Follow the current style in `medclaim/api.py` and `medclaim/db.py`: type hints,
docstrings, explicit domain/value types, and Pydantic models at HTTP boundaries.
Keep routes thin and delegate business logic to the relevant service/module.
Do not modernize neighboring era-1/era-2 code as incidental cleanup; change
legacy code only when required by the task, with focused tests.

## Domain invariants and legacy behavior

- Claim amounts, adjustments, remittances, statement totals, and balances are
  integer cents.
- Claims are not hard-deleted. Statement and history queries must retain the
  `is_deleted IS NOT 1` semantics: both `0` and legacy `NULL` claims are active;
  only `1` is hidden. New void operations must use `medclaim.claims.void_claim`,
  which sets the flag and writes `void_log`. `void_claim_legacy` only records an
  audit row and does not hide the claim.
- Contract rates apply by claim service date. `resolve_contract()` is the
  statement-facing lookup, but currently delegates to `current_contract()` and
  ignores its date argument. When changing contract resolution, preserve the
  single statement entry point and cover a renewal/date-boundary case; see
  ADR-003 and T-101.
- `render_statement_legacy()` has a remaining caller whose exact fixed-width
  output is consumed downstream. Do not change or add callers to it; route new
  statement work through `build_statement()` (ADR-004).
- Patient names and MRNs are sensitive and must not be added to logs.

## Build, test, and lint

- Install development dependencies: `python -m pip install -e ".[dev]"`
- Seed the database: `make seed` (or `python seed/build_seed.py [db-path]`).
- Run the suite: `pytest` or `make test`.
- Run one test: `pytest tests/test_claims.py::test_submit_creates_active_claim`.
  Tests use a fresh seeded SQLite database under pytest's temporary directory.
- Lint: `ruff check .` or `make lint`. Ruff intentionally excludes inherited
  era-1/era-2 modules; do not broaden lint cleanup beyond the task.
- Serve the API: `make run` (Uvicorn at `http://localhost:8000`).

`make test` and `make run` depend on `make seed`; unless `DB` is overridden,
that rebuilds/replaces the root `medclaim.db` before running. Run `pytest`
directly to use the isolated test databases without rebuilding that file.
