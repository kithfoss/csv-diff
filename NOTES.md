# csv-diff — Build Notes

## Status

Scaffolded early (2026-05-29, Friday). Official build week is Week 12 (2026-06-02).

## What's built

- `csv_diff.py` — full implementation, stdlib only
- `test_csv_diff.py` — 37 tests, all passing
- `README.md` — usage, examples, limitations, install

## Design decisions

**Why require `--key`?** CSV diff without a stable row identifier produces meaningless output — every reordering becomes "removed + added." Forcing the user to name the key makes the output semantically meaningful.

**Why exit 1 on any diff?** CI-friendly. Same pattern as `diff`, `envdiff`, `cert-check`. If you want to use it in a script without caring about the result, redirect or ignore exit code explicitly.

**Why string equality?** The tool deals in values-as-stored. Numeric normalization would require type inference per column, which opens a large can of worms for a small gain. Limitation is documented.

**Multi-column keys?** Not supported. If you need `(first_name, last_name)` as a key, concatenate them into a single column first. Keeps the interface simple.

## What still needs work (before v0.1.0 release)

- [x] Test with very large CSVs (>100K rows) — confirmed: 100K rows in ~1.42s, memory fine, results accurate
- [ ] Consider `--header` flag to specify that first row is NOT a header (edge case, low priority — skip for v0.1.0)
- [ ] Release prep: tag v0.1.0, push to kithfoss/csv-diff, write release notes (scheduled Monday 2026-06-02)

## Lessons

The test for `test_added_row_human` had a slightly awkward structure because of the double-exec pattern to capture output. Worth refactoring into a helper if more integration tests need stdout capture.
