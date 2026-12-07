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
