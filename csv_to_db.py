"""Part 1.3: load user records from a CSV file into SQLite."""
import argparse
import csv
import re
import sqlite3
import sys
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
)
"""
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def clean(row: dict) -> tuple[str, str]:
    """Normalize one CSV row; raise ValueError with the reason if it is unusable."""
    if None in row:
        raise ValueError("too many columns")
    name = " ".join((row.get("name") or "").split())
    email = (row.get("email") or "").strip().lower()
    if not name:
        raise ValueError("missing name")
    if not EMAIL.fullmatch(email):
        raise ValueError("invalid email")
    return name, email


def load_csv(conn: sqlite3.Connection, path: str) -> dict:
    report = {"inserted": 0, "duplicates": 0, "rejected": []}
    # utf-8-sig drops the byte-order mark that Excel adds
    with open(path, newline="", encoding="utf-8-sig") as handle, conn:
        reader = csv.DictReader(handle)
        missing = {"name", "email"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV is missing column(s): {', '.join(sorted(missing))}")
        conn.execute(SCHEMA)
        for row in reader:
            try:
                values = clean(row)
            except ValueError as error:
                report["rejected"].append((reader.line_num, str(error)))
                continue
            cursor = conn.execute(
                "INSERT INTO users (name, email) VALUES (?, ?) ON CONFLICT(email) DO NOTHING", values
            )
            report["inserted" if cursor.rowcount else "duplicates"] += 1
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default="users.csv")
    parser.add_argument("--db", default="users.db")
    args = parser.parse_args()

    with closing(sqlite3.connect(args.db)) as conn:
        try:
            report = load_csv(conn, args.csv)
        except (OSError, ValueError, csv.Error) as error:
            print(f"Import failed, nothing was saved: {error}", file=sys.stderr)
            return 1
        print(f"Inserted: {report['inserted']}  Duplicates skipped: {report['duplicates']}  "
              f"Rejected: {len(report['rejected'])}")
        for line, reason in report["rejected"]:
            print(f"  line {line}: {reason}")
        print()
        for row in conn.execute("SELECT id, name, email FROM users ORDER BY id"):
            print(row)
    return 0


if __name__ == "__main__":
    sys.exit(main())
