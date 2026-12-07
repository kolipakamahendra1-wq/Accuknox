"""Part 1.1: fetch books from a REST API, store them in SQLite, display them."""
import argparse
import sqlite3
import sys
from contextlib import closing

import requests

API_URL = "https://fakerapi.it/api/v1/books?_quantity=10&_seed=42"

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    isbn             TEXT PRIMARY KEY,
    title            TEXT NOT NULL,
    author           TEXT NOT NULL,
    publication_year INTEGER
)
"""


def fetch_books(url: str, timeout: float = 10.0) -> list[dict]:
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    data = response.json().get("data")
    if not isinstance(data, list):
        raise ValueError("unexpected response: 'data' is not a list")
    return data


def to_row(book: dict) -> tuple | None:
    """Return a clean row, or None if a required field is missing."""
    isbn, title, author = (str(book.get(k) or "").strip() for k in ("isbn", "title", "author"))
    if not (isbn and title and author):
        return None
    year = str(book.get("published") or "")[:4]
    return isbn, title, author, int(year) if year.isdecimal() else None


def store_books(conn: sqlite3.Connection, books: list[dict]) -> int:
    """Insert or update books; rerunning never creates duplicates. Returns rows written."""
    rows = [row for book in books if (row := to_row(book))]
    with conn:  # one transaction: commit on success, roll back on error
        conn.execute(SCHEMA)
        conn.executemany(
            """INSERT INTO books (isbn, title, author, publication_year) VALUES (?, ?, ?, ?)
               ON CONFLICT(isbn) DO UPDATE SET title = excluded.title,
                   author = excluded.author, publication_year = excluded.publication_year""",
            rows,
        )
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=API_URL)
    parser.add_argument("--db", default="books.db")
    args = parser.parse_args()

    try:
        books = fetch_books(args.url)
    except (requests.RequestException, ValueError) as error:
        print(f"Could not fetch books: {error}", file=sys.stderr)
        return 1

    with closing(sqlite3.connect(args.db)) as conn:
        written = store_books(conn, books)
        print(f"Fetched {len(books)}, stored {written}\n")
        print(f"{'ISBN':<14} {'Year':<5} {'Author':<22} Title")
        for isbn, year, author, title in conn.execute(
            "SELECT isbn, publication_year, author, title FROM books ORDER BY publication_year, title"
        ):
            print(f"{isbn:<14} {year or '-':<5} {author:<22} {title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
