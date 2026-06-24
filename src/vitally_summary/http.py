from __future__ import annotations

import time
from typing import Any
from urllib.parse import urljoin

import requests


class ApiError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class ApiClient:
    def __init__(
        self,
        base_url: str,
        auth: requests.auth.AuthBase | tuple[str, str] | None,
        *,
        timeout: int = 30,
        max_retries: int = 4,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.auth = auth
        self.session.headers.update({"Accept": "application/json", "Content-Type": "application/json"})

    def get(self, path_or_url: str, params: dict[str, Any] | None = None) -> dict[str, Any] | list[Any]:
        return self.request("GET", path_or_url, params=params)

    def put(self, path_or_url: str, payload: dict[str, Any]) -> dict[str, Any] | list[Any]:
        return self.request("PUT", path_or_url, json=payload)

    def request(self, method: str, path_or_url: str, **kwargs: Any) -> dict[str, Any] | list[Any]:
        url = path_or_url if path_or_url.startswith("http") else urljoin(f"{self.base_url}/", path_or_url.lstrip("/"))

        for attempt in range(self.max_retries + 1):
            response = self.session.request(method, url, timeout=self.timeout, **kwargs)
            if response.status_code == 429 and attempt < self.max_retries:
                retry_after = response.headers.get("Retry-After") or response.headers.get("RateLimit-Reset")
                wait_seconds = int(retry_after) if retry_after and retry_after.isdigit() else 2**attempt
                time.sleep(max(wait_seconds, 1))
                continue
            if 500 <= response.status_code < 600 and attempt < self.max_retries:
                time.sleep(2**attempt)
                continue
            if not response.ok:
                raise ApiError(
                    f"{method} {url} failed: {response.status_code} {response.text[:500]}",
                    status_code=response.status_code,
                )
            if not response.content:
                return {}
            return response.json()

        raise ApiError(f"{method} {url} failed after retries")
