import csv
import glob
import json
import math
import mimetypes
import os
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List
from urllib.parse import parse_qs, urlparse

from algorithms import (
    iterative_permutations,
    measure_algorithm,
    recursive_permutations,
    run_benchmark,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")

AVATAR_COLOR = "#5F7261"

_DATASET_CACHE: Dict[str, List[Dict[str, Any]]] = {}


def list_datasets() -> List[str]:
    files = glob.glob(os.path.join(BASE_DIR, "data", "FIFA*_official_data.csv"))
    names = sorted((os.path.basename(path) for path in files), reverse=True)
    return names


def clean_position(raw_position: str) -> str:
    cleaned = re.sub(r"<[^>]+>", "", raw_position or "").strip()
    return cleaned or "SUB"


def make_initials(name: str) -> str:
    parts = [part for part in re.split(r"[\s.]+", name.strip()) if part]
    if not parts:
        return "PL"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def load_players(dataset_name: str) -> List[Dict[str, Any]]:
    available = list_datasets()
    if dataset_name not in available:
        if not available:
            return []
        dataset_name = available[0]

    if dataset_name in _DATASET_CACHE:
        return _DATASET_CACHE[dataset_name]

    csv_path = os.path.join(BASE_DIR, "data", dataset_name)
    players: List[Dict[str, Any]] = []
    with open(csv_path, mode="r", encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            try:
                overall = int(float(row.get("Overall", 0) or 0))
            except ValueError:
                overall = 0
            name = (row.get("Name") or "Unknown").strip()
            players.append(
                {
                    "id": str(row.get("ID") or len(players) + 1),
                    "name": name,
                    "shortName": make_initials(name),
                    "position": clean_position(row.get("Position", "")),
                    "rating": overall,
                    "club": (row.get("Club") or "-").strip(),
                    "nationality": (row.get("Nationality") or "-").strip(),
                    "age": (row.get("Age") or "-").strip(),
                    "special": (row.get("Special") or "-").strip(),
                }
            )

    players.sort(key=lambda item: item["rating"], reverse=True)
    for player in players:
        player["color"] = AVATAR_COLOR

    _DATASET_CACHE[dataset_name] = players
    return players


class LineupHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, file_path: str) -> None:
        if not os.path.isfile(file_path):
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        mime_type, _ = mimetypes.guess_type(file_path)
        if file_path.endswith(".css"):
            mime_type = "text/css; charset=utf-8"
        elif file_path.endswith(".js"):
            mime_type = "application/javascript; charset=utf-8"
        elif file_path.endswith(".html"):
            mime_type = "text/html; charset=utf-8"
        with open(file_path, "rb") as handle:
            data = handle.read()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/":
            self._send_file(os.path.join(TEMPLATES_DIR, "index.html"))
            return

        if path.startswith("/static/"):
            rel_path = os.path.normpath(path[len("/static/"):]).lstrip("\\/")
            full_path = os.path.abspath(os.path.join(STATIC_DIR, rel_path))
            if not full_path.startswith(os.path.abspath(STATIC_DIR)):
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            self._send_file(full_path)
            return

        if path == "/api/datasets":
            datasets = list_datasets()
            self._send_json({"datasets": datasets, "default": datasets[0] if datasets else None})
            return

        if path == "/api/players":
            query = parse_qs(parsed.query)
            datasets = list_datasets()
            dataset = query.get("dataset", [datasets[0] if datasets else ""])[0]
            try:
                limit = max(8, min(50, int(query.get("limit", ["20"])[0])))
            except ValueError:
                limit = 20
            players = load_players(dataset)
            self._send_json(
                {
                    "dataset": dataset if dataset in datasets else (datasets[0] if datasets else ""),
                    "total_in_dataset": len(players),
                    "players": players[:limit],
                }
            )
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/analyze":
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length)
            data = json.loads(raw_body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._send_json({"error": "Invalid JSON payload"}, status=HTTPStatus.BAD_REQUEST)
            return

        algorithm = data.get("algorithm", "iterative")
        if algorithm not in ("iterative", "recursive"):
            self._send_json({"error": "algorithm must be 'iterative' or 'recursive'"}, status=HTTPStatus.BAD_REQUEST)
            return

        try:
            input_size = int(data.get("input_size", 6))
        except (TypeError, ValueError):
            input_size = 6
        if input_size < 5 or input_size > 8:
            self._send_json({"error": "input_size must be between 5 and 8"}, status=HTTPStatus.BAD_REQUEST)
            return

        datasets = list_datasets()
        dataset = data.get("dataset") or (datasets[0] if datasets else "")
        all_players = load_players(dataset)
        if len(all_players) < 8:
            self._send_json({"error": "Dataset has fewer than 8 players"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        # Allow optional custom player IDs, otherwise use top 8 players by Overall rating
        player_ids = data.get("player_ids")
        if isinstance(player_ids, list) and len(player_ids) >= 8:
            id_map = {p["id"]: p for p in all_players}
            pool = [id_map[str(pid)] for pid in player_ids if str(pid) in id_map]
            if len(pool) < 8:
                pool = all_players[:8]
        else:
            pool = all_players[:8]

        selected_players = pool[:input_size]
        algo_fn = iterative_permutations if algorithm == "iterative" else recursive_permutations
        chosen_result = measure_algorithm(algo_fn, selected_players, sample_limit=12)
        benchmarks = run_benchmark(pool, sizes=(5, 6, 7, 8))

        self._send_json(
            {
                "dataset": dataset,
                "algorithm": algorithm,
                "input_size": input_size,
                "possibilities": math.factorial(input_size),
                "run_time_ms": round(chosen_result["elapsed_ms"], 4),
                "selected_players": selected_players,
                "samples": chosen_result["samples"],
                "benchmarks": benchmarks,
            }
        )


class LineupServer(ThreadingHTTPServer):
    allow_reuse_address = False


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    server = LineupServer(("127.0.0.1", port), LineupHandler)
    print(f"LineupLab server running at http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()


if __name__ == "__main__":
    main()
