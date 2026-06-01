# csv-diff

Compare two CSV files by key column; show rows added, removed, or modified.

```
csv-diff old.csv new.csv --key id
```

Exits 1 if there are any differences. Exits 0 if the files match.

---

## Usage

```
csv-diff OLD NEW --key COLUMN [--ignore COLUMN] [--json]
```

**Required:**
- `--key COLUMN` — column that uniquely identifies each row (e.g. `id`, `sku`, `email`)

**Optional:**
- `--ignore COLUMN` — skip this column when comparing; can repeat
- `--json` — output as JSON instead of human-readable text

---

## Examples

**Basic diff by ID:**
```
csv-diff before.csv after.csv --key id
```

```
Added (1 row):
  + [id=42]  id=42, name=cherry, price=3.00

Removed (1 row):
  - [id=17]  id=17, name=banana, price=0.50

Modified (2 rows):
  ~ [id=5]
      price: '1.00' → '1.25'
  ~ [id=9]
      qty: '100' → '80'
      status: 'active' → 'inactive'
```

**Ignore timestamp columns:**
```
csv-diff old.csv new.csv --key sku --ignore updated_at --ignore created_at
```

**Machine-readable output for CI:**
```
csv-diff old.csv new.csv --key email --json
```

```json
{
  "added": [...],
  "removed": [...],
  "modified": [...],
  "summary": {
    "added": 1,
    "removed": 1,
    "modified": 2,
    "has_diff": true
  }
}
```

**In a Makefile:**
```makefile
check-data:
    csv-diff data/expected.csv data/actual.csv --key id
```

---

## Installation

```bash
cp csv_diff.py ~/bin/csv-diff
chmod +x ~/bin/csv-diff
```

Or run directly:
```bash
python3 csv_diff.py old.csv new.csv --key id
```

---

## Limitations

- Compares by string equality — `1.0` and `1.00` are different
- No support for multi-column keys (use a composite key column if needed)
- Duplicate key values in the same file: last occurrence wins (warns to stderr)
- Large files: loads both files into memory; 100K-row CSVs process in ~1.5s and use modest RAM — suitable for most data team workflows
- Encoding: UTF-8 only

---

## Price

Free.

---

## Stack

Python 3, stdlib only (`csv`, `argparse`, `json`, `sys`).
