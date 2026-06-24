from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from requests.auth import HTTPBasicAuth

from .dates import parse_optional_datetime
from .http import ApiClient, ApiError


class VitallyClient:
    def __init__(self, base_url: str, api_key: str) -> None:
        self.http = ApiClient(base_url, HTTPBasicAuth(api_key, ""))

    def paged(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        max_pages: int | None = None,
        result_keys: tuple[str, ...] = ("results",),
    ) -> Iterable[dict[str, Any]]:
        cursor: str | None = None
        page_count = 0
        base_params = dict(params or {})
        while True:
            request_params = dict(base_params)
            if cursor:
                request_params["from"] = cursor
            data = self.http.get(path, params=request_params)
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        yield item
                break
            if not isinstance(data, dict):
                raise TypeError(f"Expected paginated object from Vitally {path}, got {type(data).__name__}")
            items = self._extract_items(data, result_keys)
            for item in items:
                if isinstance(item, dict):
                    yield item
            cursor = data.get("next")
            page_count += 1
            if not cursor or (max_pages is not None and page_count >= max_pages):
                break

    @staticmethod
    def _extract_items(data: dict[str, Any], result_keys: tuple[str, ...]) -> list[Any]:
        for key in result_keys:
            value = data.get(key)
            if isinstance(value, list):
                return value
        return []

    def list_accounts(self, status: str) -> list[dict[str, Any]]:
        return list(self.paged("/resources/accounts", {"limit": 100, "status": status}))

    def list_custom_fields(self, model: str) -> list[dict[str, Any]]:
        data = self.http.get("/resources/customFields", params={"model": model})
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and "results" in data:
            return list(data["results"])
        raise TypeError("Unexpected Vitally customFields response")

    def resolve_trait_path(self, label: str, explicit_path: str | None) -> str:
        if explicit_path:
            return explicit_path

        fields = self.list_custom_fields("accounts")
        label_normalized = label.strip().lower()
        for field in fields:
            if str(field.get("label", "")).strip().lower() == label_normalized:
                path = field.get("path")
                if path:
                    return str(path)

        available = ", ".join(sorted(str(field.get("label", "")) for field in fields if field.get("label")))
        raise ValueError(f"Could not find Vitally account custom trait label {label!r}. Available labels: {available}")

    def recent_account_resources(
        self,
        account_id: str,
        resource: str,
        since: datetime,
        *,
        max_pages: int,
    ) -> list[dict[str, Any]]:
        if resource not in {"notes", "tasks", "conversations"}:
            raise ValueError(f"Unsupported Vitally resource: {resource}")

        path = f"/resources/accounts/{account_id}/{resource}"
        params = {"limit": 25}
        if resource in {"notes", "tasks"}:
            params["archived"] = "false"

        recent: list[dict[str, Any]] = []
        for item in self.paged(path, params, max_pages=max_pages):
            item_time = parse_optional_datetime(item.get("updatedAt") or item.get("createdAt"))
            if item_time and item_time >= since:
                recent.append(item)

        return recent

    def recent_account_events(
        self,
        account: dict[str, Any],
        since: datetime,
        *,
        endpoint_templates: tuple[str, ...],
        max_pages: int,
        max_items: int,
    ) -> list[dict[str, Any]]:
        placeholders = {
            "account_id": str(account.get("id") or ""),
            "account_external_id": str(account.get("externalId") or ""),
            "organization_id": str(account.get("organizationId") or ""),
        }
        skip_statuses = {400, 404, 405}

        for template in endpoint_templates:
            if self._template_has_missing_placeholder(template, placeholders):
                continue
            path = template.format(**placeholders)
            try:
                events = []
                for item in self.paged(
                    path,
                    {"limit": 100},
                    max_pages=max_pages,
                    result_keys=("results", "events", "data", "items"),
                ):
                    item_time = parse_optional_datetime(
                        item.get("timestamp")
                        or item.get("time")
                        or item.get("createdAt")
                        or item.get("created_at")
                        or item.get("updatedAt")
                        or item.get("updated_at")
                    )
                    if item_time and item_time >= since:
                        events.append(item)
                    if len(events) >= max_items:
                        return events
                return events
            except ApiError as exc:
                if exc.status_code in skip_statuses:
                    continue
                raise

        return []

    @staticmethod
    def _template_has_missing_placeholder(template: str, placeholders: dict[str, str]) -> bool:
        return any(f"{{{name}}}" in template and not value for name, value in placeholders.items())

    def get_conversation(self, conversation_id: str) -> dict[str, Any]:
        data = self.http.get(f"/resources/conversations/{conversation_id}")
        if not isinstance(data, dict):
            raise TypeError("Unexpected Vitally conversation response")
        return data

    def update_account_trait(self, account_id: str, trait_path: str, value: str) -> None:
        self.http.put(f"/resources/accounts/{account_id}", {"traits": {trait_path: value}})
