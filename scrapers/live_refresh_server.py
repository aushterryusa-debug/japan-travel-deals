"""Local background HTTP daemon on 127.0.0.1:8765 for on-demand live flight refresh from the WebApp."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import subprocess
import sys
import threading
from typing import Any

from scrapers.config import DATA_DIR, PROJECT_ROOT, load_json
from scrapers.daily_refresh import fmt_hkt, resolve_python_cli

logger = logging.getLogger(__name__)

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
DAEMON_LOG_PATH = DATA_DIR / "live_refresh_server.log"


def _read_disk_timestamps() -> dict[str, Any]:
    flt_data = load_json(DATA_DIR / "flights_deals.json") if (DATA_DIR / "flights_deals.json").is_file() else {}
    htl_data = load_json(DATA_DIR / "hotels_deals.json") if (DATA_DIR / "hotels_deals.json").is_file() else {}
    matched = load_json(DATA_DIR / "matched_packages.json") if (DATA_DIR / "matched_packages.json").is_file() else {}
    flt_ts = str(flt_data.get("scrape_timestamp") or "")
    htl_ts = str(htl_data.get("scrape_timestamp") or "")
    gen_ts = str(matched.get("generated_at") or flt_ts)
    return {
        "last_refresh_utc": gen_ts,
        "last_refresh_hkt": fmt_hkt(gen_ts),
        "flights_scraped_at_utc": flt_ts,
        "flights_scraped_at_hkt": fmt_hkt(flt_ts),
        "hotels_scraped_at_hkt": fmt_hkt(htl_ts),
        "flights_count": int(flt_data.get("deals_count") or len(flt_data.get("deals", []))),
    }


class RefreshCoordinator:
    """Thread-safe mutex coordinator guarding single-flight execution of daily_refresh --fast-hourly."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._started_at_utc: str | None = None
        self._last_exit_code: int | None = None
        self._last_error: str | None = None

    def snapshot(self) -> dict[str, Any]:
        disk = _read_disk_timestamps()
        with self._lock:
            return {
                "ok": True,
                "running": self._running,
                "started_at_utc": self._started_at_utc,
                "last_exit_code": self._last_exit_code,
                "last_error": self._last_error,
                **disk,
            }

    def trigger(self, skip_deploy: bool = False) -> dict[str, Any]:
        with self._lock:
            joined = self._running
            if not self._running:
                self._running = True
                self._started_at_utc = datetime.now(timezone.utc).isoformat()
                self._last_error = None
                threading.Thread(target=self._run_worker, args=(skip_deploy,), daemon=True).start()
        return {**self.snapshot(), "joined_active": joined}

    def _run_worker(self, skip_deploy: bool) -> None:
        cmd = [resolve_python_cli(), "-m", "scrapers.daily_refresh", "--fast-hourly", "--no-open", "--headless"]
        if skip_deploy:
            cmd.append("--no-deploy")
        kwargs: dict[str, Any] = {"cwd": str(PROJECT_ROOT), "check": False}
        if sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            kwargs["stdin"] = subprocess.DEVNULL
        exit_code, err_msg = 1, None
        try:
            DAEMON_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with DAEMON_LOG_PATH.open("a", encoding="utf-8") as log_fp:
                exit_code = subprocess.run(cmd, stdout=log_fp, stderr=subprocess.STDOUT, **kwargs).returncode
            if exit_code != 0:
                err_msg = f"daily_refresh exited with code {exit_code}"
        except OSError as exc:
            err_msg = str(exc)
            logger.error("Background refresh process error: %s", exc)
        with self._lock:
            self._running = False
            self._last_exit_code = exit_code
            self._last_error = err_msg


COORDINATOR = RefreshCoordinator()


class LiveRefreshHandler(BaseHTTPRequestHandler):
    """JSON HTTP handler with CORS and Private Network Access headers."""

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Cache-Control", "no-store")

    def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if self.path.split("?", 1)[0] in ("/api/status", "/health"):
            self._send_json(200, COORDINATOR.snapshot())
            return
        self._send_json(404, {"ok": False, "error": "Not found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path.split("?", 1)[0] != "/api/refresh":
            self._send_json(404, {"ok": False, "error": "Not found"})
            return
        length = int(self.headers.get("Content-Length") or "0")
        raw_body = self.rfile.read(min(length, 4096)) if length > 0 else b""
        skip_deploy = False
        if raw_body:
            try:
                parsed = json.loads(raw_body.decode("utf-8"))
                skip_deploy = bool(isinstance(parsed, dict) and parsed.get("no_deploy"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                logger.warning("Ignoring malformed JSON body on /api/refresh: %s", exc)
        self._send_json(202, COORDINATOR.trigger(skip_deploy=skip_deploy))

    def log_message(self, fmt: str, *args: Any) -> None:
        logger.info("%s - %s", self.address_string(), fmt % args)


def main() -> None:
    """Start silent local refresh daemon on http://127.0.0.1:8765."""
    parser = argparse.ArgumentParser(description="Run local on-demand flight refresh HTTP server.")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Bind address (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Bind port (default: 8765).")
    args = parser.parse_args()
    DAEMON_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=str(DAEMON_LOG_PATH), encoding="utf-8", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    server = ThreadingHTTPServer((args.host, args.port), LiveRefreshHandler)
    logger.info("LiveRefreshServer listening on http://%s:%d", args.host, args.port)
    server.serve_forever()


if __name__ == "__main__":
    main()
