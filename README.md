# AccuKnox trainee assignment

**All three problem statements: [ANSWERS.md](ANSWERS.md)** (Word copy: [ANSWERS.docx](ANSWERS.docx))

## Part 1 code

| Script | What it does | Output |
|---|---|---|
| `api_to_sqlite.py` | REST API (fakerapi.it books) to SQLite | `books.db` |
| `student_scores.py` | Scores over HTTP, pandas average, bar chart | `student_scores.png` |
| `csv_to_db.py` | CSV users to SQLite with validation and unique emails | `users.db` |

## Run (Windows PowerShell, Python 3.11+)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python api_to_sqlite.py
python student_scores.py
python csv_to_db.py
python -m pytest -q
```

The books script needs internet access. The scores script serves `sample_scores.json` on localhost
unless you pass `--url`. All names and emails are made up.

![Chart](student_scores.png)
