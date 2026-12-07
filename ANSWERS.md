# AI Security Engineer Trainee: Assignment

**Name:** Mahendra Kolipaka

# Problem Statement 1

**Code for 1.1 to 1.3:** <https://github.com/kolipakamahendra1-wq/Accuknox>

## 1.1 API data to SQLite

**Approach.** The script calls a books REST API with a timeout and fails fast on HTTP errors or an unexpected body. It cleans each record and skips any without ISBN, title or author. It writes all rows in one transaction with parameterized `executemany`, so API text is never executed as SQL. ISBN is the primary key and the insert is an upsert, so rerunning updates rows without duplicating them.

**API used:** `https://fakerapi.it/api/v1/books` (public mock data, fixed seed). **Dependencies:** `pip install requests`. **Run:** `python api_to_sqlite.py`

```python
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
```

**Output from my run:**

```text
Fetched 10, stored 10

ISBN           Year  Author                 Title
9782297176033  1971  Colby Schmitt          Alice. 'You are,'.
9780998046761  1989  Vince Wintheiser       For some minutes.
9782922625127  1990  Myrtice Hayes          By this time with.
(7 more rows)
```

## 1.2 Data processing and visualization

**Approach.** Fetch the scores over HTTP, load them into a pandas DataFrame, drop non-numeric or out-of-range values, compute the mean, and draw a labeled bar chart with an average line. I did not have a real scores API, so by default the script serves a sample JSON file from localhost; `--url` points it at a real one. Expected format: `[{"name": "Asha", "score": 78}, ...]`.

**Dependencies:** `pip install requests pandas matplotlib`. **Run:** `python student_scores.py`

```python
"""Part 1.2: fetch student scores over HTTP, average them with pandas, draw a bar chart."""
import argparse
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # render to a file; no display needed
import matplotlib.pyplot as plt
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_sample_api() -> tuple[ThreadingHTTPServer, str]:
    """Serve sample_scores.json on a free localhost port, standing in for the real API."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(HERE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/sample_scores.json"


def fetch_scores(url: str) -> pd.DataFrame:
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    frame = pd.DataFrame(response.json())
    if not {"name", "score"} <= set(frame.columns):
        raise ValueError("each record needs 'name' and 'score'")
    frame["score"] = pd.to_numeric(frame["score"], errors="coerce")
    valid = frame.dropna(subset=["name", "score"])
    valid = valid[valid["score"].between(0, 100)]
    if len(valid) < len(frame):
        print(f"Skipped {len(frame) - len(valid)} invalid record(s)")
    if valid.empty:
        raise ValueError("no valid scores")
    return valid.reset_index(drop=True)


def draw_chart(frame: pd.DataFrame, average: float, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars = ax.bar(frame["name"], frame["score"], color="#4c72b0")
    ax.bar_label(bars, fmt="%g")
    ax.axhline(average, color="#c44e52", linestyle="--", label=f"Average {average:.2f}")
    ax.set(title="Student Test Scores", xlabel="Student", ylabel="Score (out of 100)", ylim=(0, 110))
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", help="scores API; omit to use the bundled sample")
    parser.add_argument("--out", default="student_scores.png")
    args = parser.parse_args()

    server, url = (None, args.url) if args.url else start_sample_api()
    try:
        frame = fetch_scores(url)
    except (requests.RequestException, ValueError) as error:
        print(f"Could not load scores: {error}", file=sys.stderr)
        return 1
    finally:
        if server:
            server.shutdown()
            server.server_close()

    average = frame["score"].mean()
    print(frame.to_string(index=False))
    print(f"\nStudents: {len(frame)}  Average score: {average:.2f}")
    draw_chart(frame, average, Path(args.out))
    print(f"Chart saved to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

![Student test scores](student_scores.png)

**Result.** The average of five students is **82.60**. Neha (92), Meera (88) and Ravi (85) are above it; Asha (78) and Arjun (70) are below it.

## 1.3 CSV to database

**Approach.** `csv.DictReader` reads rows by column name (`name`, `email`). Names have extra spaces collapsed, and emails are trimmed and lowercased.

| Case | Handling |
|---|---|
| Same email twice, in any letter case | `UNIQUE` constraint with `ON CONFLICT DO NOTHING`; counted as duplicate |
| Missing name, invalid email, extra column | Row rejected and reported with its line number |
| Required column missing from the header, or file unreadable | Whole import fails and nothing is saved |
| Running the import again | No new rows |

**Dependencies:** standard library only. **Run:** `python csv_to_db.py`

```python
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
```

**Input and output from my run:**

```csv
name,email
Rahul,rahul@example.com
  Sneha  , SNEHA@Example.com
Amit,amit@example.com
Rahul K,Rahul@example.com
,noname@example.com
Priya,priya-at-example.com
Kiran,kiran@example.com,extra
```

```text
Inserted: 3  Duplicates skipped: 1  Rejected: 3
  line 6: missing name
  line 7: invalid email
  line 8: too many columns
```

**Tests:** 6 automated tests cover reruns, bad records, SQL-injection text, the average, CSV counts and a wrong header (`python -m pytest -q`: 6 passed).

## 1.4 Most complex Python code

**OpsPilot agent state machine:** <https://github.com/kolipakamahendra1-wq/Opspilot-AI/blob/main/backend/agents/graph.py>

It is a LangGraph state machine that investigates a support ticket: classify, retrieve runbooks, call tools in a bounded loop, diagnose, and decide. Before any state-changing action it saves its state and pauses for an admin's approval. On resume it re-checks the approval in the database, executes, verifies the effect and writes a report. If the LLM is unavailable it falls back to rules.

## 1.5 Most complex database code

**Schema:** <https://github.com/kolipakamahendra1-wq/Opspilot-AI/blob/main/backend/database/models.py>
**Read-only role:** <https://github.com/kolipakamahendra1-wq/Opspilot-AI/blob/main/backend/database/session.py>
**SQL guard:** <https://github.com/kolipakamahendra1-wq/Opspilot-AI/blob/main/backend/tools/sql_guard.py>

A PostgreSQL and pgvector schema for tickets, agent runs, run steps, approvals, audit log, document chunks with 768-dimension embeddings, and demo business tables. The agent's queries are protected in two layers: the SQL is parsed into a syntax tree and must be a single `SELECT` on four allowed tables with a row limit, and it runs under a database role that is read-only, has a 3-second timeout and cannot see user or audit tables.

# Problem Statement 2

## 2.1 Self-rating

Scale: **A** = can code independently, **B** = can code under supervision, **C** = little or no understanding.

| Area | Rating | Evidence |
|---|---|---|
| LLM | B | Built RAG and agent projects (OpsPilot, PolicyLens, RAG-Guard) using LLM APIs and local Ollama models |
| AI | B | Built agent workflows with tool calling, guardrails and human approval |
| ML | B | Understand core concepts and can implement basic models with guidance; have used retrieval and accuracy metrics to evaluate systems |
| Deep Learning | C | Theory and use of pretrained models; little experience training networks |

## 2.2 Key architectural components of an LLM chatbot

```text
 User (web / chat)
        |
        v
 [API gateway]  authentication, rate limits
        |
        v
 [Input guardrails]  injection and PII checks
        |
        v
 [Orchestrator] <----> [Memory]  conversation history
    |       |  \
    |       |   `----> [Tools]  APIs and databases, least privilege
    |       v
    |   [Retriever] --> [Embedding model] --> [Vector DB] <-- ingestion <-- documents
    v
 [LLM API]
        |
        v
 [Output guardrails]  grounding, leakage, safety
        |
        v
 Response with citations          (every step --> logging and evaluation)
```

| Component | Role |
|---|---|
| API gateway | Authenticates the user, applies rate and size limits, and attaches the user's identity and tenant to the request. |
| Orchestrator | Controls the flow: builds the prompt, decides whether to retrieve or call a tool, and handles retries and timeouts. |
| Memory | Keeps recent turns and summaries so follow-up questions make sense, scoped to one user. |
| Retriever | Finds the passages most relevant to the question, using vector search, keyword search or both. |
| Embedding model | Turns text into vectors so that similar meanings are close together; documents and queries must use the same model. |
| Vector DB | Stores vectors with their text and metadata and returns nearest neighbours quickly. |
| LLM API | Generates the answer from the instructions, history and retrieved context. |
| Tools | Let the bot look things up or act, through validated inputs and allow-listed operations. |
| Guardrails | Check inputs, retrieved text, tool calls and outputs against policy. |
| Logging and evaluation | Record prompts, sources, latency and cost, and measure retrieval quality and faithfulness over time. |

**How RAG grounds answers.** Ahead of time, documents are split into chunks, embedded and indexed. At question time the question is embedded, the closest permitted chunks are retrieved and placed in the prompt, and the model is told to answer only from them, cite them, and say when they do not contain the answer. This reduces hallucination but does not remove it, so answers should still be checked against their sources.

**Security risks and controls** (see the OWASP Top 10 for LLM applications)

| Risk | Control |
|---|---|
| Prompt injection, directly or through retrieved documents | Treat all such text as data; limit what tools can do; require human approval for actions |
| Sensitive data disclosure | Filter retrieval by the user's permissions before the model sees anything; mask PII |
| Excessive agency | Per-role tool allow-lists, read-only credentials by default |
| Unsafe output handling | Validate and escape model output before it reaches a browser, shell or database |
| Unbounded consumption | Rate limits, token limits, timeouts |

## 2.3 Vector databases

A vector database stores embeddings and answers "which stored items are closest to this one?" by cosine similarity, dot product or Euclidean distance. Comparing a query with every vector is exact but grows linearly with the data, so large collections use **approximate nearest-neighbour** indexes.

**HNSW** (Hierarchical Navigable Small World) builds a layered graph. The top layer has few nodes with long jumps and the bottom layer has every node. A search starts at the top, greedily moves to the closest neighbour, drops a layer and repeats, keeping a candidate list at the bottom. `M` sets links per node; `ef_construction` and `ef_search` set how many candidates are examined. Higher values give better recall for more memory or time.

**Metadata filtering** restricts results by fields such as tenant, role or document version. In a security product it is access control, not just relevance. Filtering after an approximate search can return too few results: pgvector's documentation notes that a filter matching 10% of rows with the default `ef_search` of 40 leaves about 4 on average. Remedies are iterative index scans, partial indexes or partitioning.

### Hypothetical problem and choice

**Problem.** A compliance assistant answers engineers' questions about security policies for 50 customer organisations. Assumed size: about 500,000 chunks of 768 dimensions (about 1.5 GB of raw vectors), moderate traffic, frequent document updates. One customer must never see another's text.

**Choice: PostgreSQL with pgvector.**

| Criterion | pgvector | FAISS | Pinecone |
|---|---|---|---|
| What it is | Postgres extension | Similarity search library | Managed vector database service |
| Metadata and tenant isolation | SQL `WHERE`, joins, row-level security | Build it yourself (ID selectors) | Metadata filters and namespaces |
| Updates, backup, transactions | Postgres features | Build it yourself | Handled by the service |
| Operations | Run or rent Postgres | Embed in my own service | Least to operate |
| Data location | My database | My servers | Vendor's cloud |

**Why.** Policy text, permissions and vectors live in one transactional database, so a deleted or re-permissioned document takes effect in the same commit, and row-level security enforces isolation even if application code forgets a filter.

**Trade-offs accepted.** At very large scale it needs more tuning than a dedicated service and shares resources with ordinary queries. Filtered HNSW search needs care, as above. I would reconsider with hundreds of millions of vectors or very high query rates. FAISS suits offline or single-tenant search, and Pinecone suits a team that prefers not to run a database and may send data to a vendor.

# Problem Statement 3

**OpsPilot AI:** <https://github.com/kolipakamahendra1-wq/Opspilot-AI>

A support-incident agent that reads a ticket, gathers evidence with tools, cites runbooks and waits for a human before changing anything. It uses LangGraph, FastAPI, PostgreSQL with pgvector, a React front end and a free local model. All data is synthetic.

**Why it was hard**

1. A 3B local model choosing tools step by step was too slow and unreliable, so I moved tool choice to a planner driven by the evidence collected and kept the model for classification and diagnosis.
2. The model diagnosed declined payments as failed webhooks, and a prompt alone could not be trusted, so a code precondition now allows a replay only for a failed webhook on a successful payment, otherwise it escalates.
3. Flagging injection text did not stop it (the live model passed only 3 of 5 injection tests), so no action runs without admin approval, re-checked in the database; this contains the risk but does not solve injection.

# Sources

- Python sqlite3: <https://docs.python.org/3/library/sqlite3.html>
- Python csv: <https://docs.python.org/3/library/csv.html>
- Requests quickstart: <https://requests.readthedocs.io/en/latest/user/quickstart/>
- pandas: <https://pandas.pydata.org/docs/>
- Matplotlib bar charts: <https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.bar.html>
- pgvector: <https://github.com/pgvector/pgvector>
- Malkov and Yashunin, HNSW: <https://arxiv.org/abs/1603.09320>
- Lewis et al., Retrieval-Augmented Generation: <https://arxiv.org/abs/2005.11401>
- OWASP Top 10 for LLM applications: <https://genai.owasp.org/llm-top-10/>
- FAISS: <https://faiss.ai/>
- Pinecone metadata filtering: <https://docs.pinecone.io/guides/search/filter-by-metadata>
