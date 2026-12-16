"""Thin client for the Upstox IPO API.

Handles: Bearer auth (token from environment, never hardcoded or logged),
throttling, and retry with exponential backoff on 429 / 5xx errors.
"""
import os
import time

import requests

from src.utils.logger import get_logger

log = get_logger("api_client")


class UpstoxAuthError(RuntimeError):
    """Token missing, invalid or expired."""


class UpstoxClient:
    def __init__(self, base_url="https://api.upstox.com", token=None,
                 min_interval=0.2, max_retries=5, timeout=30):
        self.base_url = base_url.rstrip("/")
        self.token = token or os.getenv("UPSTOX_ACCESS_TOKEN")
        if not self.token:
            raise UpstoxAuthError(
                "UPSTOX_ACCESS_TOKEN not found. Put it in your .env file "
                "(see .env.example) and try again."
            )
        self.min_interval = min_interval  # seconds between calls (0.2 = max 5 req/sec, far below the limit)
        self.max_retries = max_retries
        self.timeout = timeout
        self._last_call = 0.0
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json",
            "Authorization": f"Bearer {self.token}",
        })

    def _throttle(self):
        wait = self.min_interval - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.monotonic()

    def get(self, path, params=None):
        url = f"{self.base_url}{path}"
        for attempt in range(1, self.max_retries + 1):
            self._throttle()
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                log.warning("Network error on %s (attempt %d/%d): %s", path, attempt, self.max_retries, exc)
                time.sleep(2 ** attempt)
                continue

            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in (401, 403):
                raise UpstoxAuthError(
                    f"HTTP {resp.status_code}: token is invalid or expired. "
                    "Generate a new access token and update .env."
                )
            if resp.status_code == 429 or resp.status_code >= 500:
                sleep_for = 2 ** attempt
                log.warning("HTTP %d on %s, retrying in %ds (attempt %d/%d)",
                            resp.status_code, path, sleep_for, attempt, self.max_retries)
                time.sleep(sleep_for)
                continue
            # other 4xx: our request is wrong, retrying will not help
            raise RuntimeError(f"HTTP {resp.status_code} on {path}: {resp.text[:300]}")

        raise RuntimeError(f"Giving up on {path} after {self.max_retries} attempts")

    # ---- endpoints -------------------------------------------------
    def list_ipos(self, status, issue_type=None, page_number=1, records=30):
        params = {"status": status, "page_number": page_number, "records": records}
        if issue_type:
            params["issue_type"] = issue_type
        return self.get("/v2/ipos", params)

    def ipo_details(self, ipo_id):
        return self.get(f"/v2/ipos/{ipo_id}")
