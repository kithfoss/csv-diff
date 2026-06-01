#!/usr/bin/env python3
"""
csv-diff: Compare two CSV files by key column.

Shows rows added, removed, or modified between old.csv and new.csv.
Exits 1 if any differences are found.
"""

import argparse
import csv
import json
import sys


def load_csv(path):
    try:
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            fieldnames = reader.fieldnames or []
        return rows, fieldnames
    except FileNotFoundError:
        print(f"Error: file not found: {path}", file=sys.stderr)
        sys.exit(2)
    except Exception as e:
        print(f"Error reading {path}: {e}", file=sys.stderr)
        sys.exit(2)


def index_rows(rows, key_col, path):
    indexed = {}
    for i, row in enumerate(rows):
        if key_col not in row:
            print(
                f"Error: key column '{key_col}' not found in {path}",
                file=sys.stderr,
            )
            sys.exit(2)
        key_val = row[key_col]
        if key_val in indexed:
            print(
                f"Warning: duplicate key '{key_val}' in {path} — using last occurrence",
                file=sys.stderr,
            )
        indexed[key_val] = row
    return indexed


def diff_rows(old_idx, new_idx, ignore_cols, key_col):
    added = []
    removed = []
    modified = []

    old_keys = set(old_idx)
    new_keys = set(new_idx)

    for key in sorted(new_keys - old_keys):
        added.append({"key": key, "row": new_idx[key]})

    for key in sorted(old_keys - new_keys):
        removed.append({"key": key, "row": old_idx[key]})

    for key in sorted(old_keys & new_keys):
        old_row = old_idx[key]
        new_row = new_idx[key]
        changes = {}
        all_cols = set(old_row) | set(new_row)
        for col in sorted(all_cols):
            if col == key_col or col in ignore_cols:
                continue
            old_val = old_row.get(col, "")
            new_val = new_row.get(col, "")
            if old_val != new_val:
                changes[col] = {"old": old_val, "new": new_val}
        if changes:
            modified.append({"key": key, "changes": changes})

    return added, removed, modified


def format_human(added, removed, modified, key_col):
    lines = []

    if added:
        lines.append(f"Added ({len(added)} row{'s' if len(added) != 1 else ''}):")
        for item in added:
            row_str = ", ".join(f"{k}={v}" for k, v in item["row"].items())
            lines.append(f"  + [{key_col}={item['key']}]  {row_str}")
        lines.append("")

    if removed:
        lines.append(f"Removed ({len(removed)} row{'s' if len(removed) != 1 else ''}):")
        for item in removed:
            row_str = ", ".join(f"{k}={v}" for k, v in item["row"].items())
            lines.append(f"  - [{key_col}={item['key']}]  {row_str}")
        lines.append("")

    if modified:
        lines.append(f"Modified ({len(modified)} row{'s' if len(modified) != 1 else ''}):")
        for item in modified:
            lines.append(f"  ~ [{key_col}={item['key']}]")
            for col, vals in item["changes"].items():
                lines.append(f"      {col}: {vals['old']!r} → {vals['new']!r}")
        lines.append("")

    if not (added or removed or modified):
        lines.append("No differences.")

    return "\n".join(lines).rstrip()


def main():
    parser = argparse.ArgumentParser(
        description="Compare two CSV files by key column.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  csv-diff old.csv new.csv --key id
  csv-diff before.csv after.csv --key email --ignore updated_at
  csv-diff old.csv new.csv --key id --json
""",
    )
    parser.add_argument("old", metavar="OLD", help="original CSV file")
    parser.add_argument("new", metavar="NEW", help="updated CSV file")
    parser.add_argument(
        "--key", required=True, metavar="COLUMN", help="column to identify rows by"
    )
    parser.add_argument(
        "--ignore",
        metavar="COLUMN",
        action="append",
        default=[],
        help="column to ignore when comparing (can repeat)",
    )
    parser.add_argument(
        "--json", action="store_true", help="output as JSON instead of human-readable"
    )

    args = parser.parse_args()

    old_rows, _ = load_csv(args.old)
    new_rows, _ = load_csv(args.new)

    ignore_cols = set(args.ignore)

    old_idx = index_rows(old_rows, args.key, args.old)
    new_idx = index_rows(new_rows, args.key, args.new)

    added, removed, modified = diff_rows(old_idx, new_idx, ignore_cols, args.key)

    has_diff = bool(added or removed or modified)

    if args.json:
        result = {
            "added": added,
            "removed": removed,
            "modified": modified,
            "summary": {
                "added": len(added),
                "removed": len(removed),
                "modified": len(modified),
                "has_diff": has_diff,
            },
        }
        print(json.dumps(result, indent=2))
    else:
        print(format_human(added, removed, modified, args.key))

    sys.exit(1 if has_diff else 0)


if __name__ == "__main__":
    main()
