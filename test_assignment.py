"""Offline tests: no network apart from a localhost sample server."""
import sqlite3

import pytest

import api_to_sqlite as books
import csv_to_db
import student_scores as scores

BOOK = {"isbn": "111", "title": "T", "author": "A", "published": "2001-05-06"}


@pytest.fixture
def conn():
    connection = sqlite3.connect(":memory:")
    yield connection
    connection.close()


def test_books_rerun_does_not_duplicate(conn):
    books.store_books(conn, [BOOK])
    books.store_books(conn, [{**BOOK, "title": "T2"}])
    assert conn.execute("SELECT title, publication_year FROM books").fetchall() == [("T2", 2001)]


def test_books_incomplete_record_is_skipped(conn):
    assert books.store_books(conn, [BOOK, {"title": "no isbn"}]) == 1


def test_books_sql_text_is_stored_as_data(conn):
    books.store_books(conn, [{**BOOK, "title": "x'); DROP TABLE books;--"}])
    assert conn.execute("SELECT COUNT(*) FROM books").fetchone() == (1,)


def test_scores_average():
    server, url = scores.start_sample_api()
    try:
        assert scores.fetch_scores(url)["score"].mean() == pytest.approx(82.6)
    finally:
        server.shutdown()
        server.server_close()


def test_csv_counts(conn):
    report = csv_to_db.load_csv(conn, "users.csv")
    assert (report["inserted"], report["duplicates"], len(report["rejected"])) == (3, 1, 3)
    assert csv_to_db.load_csv(conn, "users.csv")["inserted"] == 0


def test_csv_wrong_header(conn, tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("username,mail\na,b\n", encoding="utf-8")
    with pytest.raises(ValueError):
        csv_to_db.load_csv(conn, str(bad))
