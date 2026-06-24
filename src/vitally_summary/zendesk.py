from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any

from requests.auth import HTTPBasicAuth

from .dates import parse_optional_datetime
from .http import ApiClient


class ZendeskClient:
    def __init__(self, base_url: str, email: str, token: str) -> None:
        self.http = ApiClient(base_url, HTTPBasicAuth(f"{email}/token", token))
        self._organization_cache: dict[tuple[str, str], dict[str, Any] | None] = {}

    def changed_tickets_since(self, since: datetime) -> list[dict[str, Any]]:
        start_time = int(since.timestamp())
        tickets: list[dict[str, Any]] = []
        next_url: str | None = None

        while True:
            if next_url:
                data = self.http.get(next_url)
            else:
                data = self.http.get(
                    "/api/v2/incremental/tickets",
                    params={
                        "start_time": start_time,
                        "exclude_deleted": "true",
                        "support_type_scope": "all",
                    },
                )

            if not isinstance(data, dict):
                raise TypeError("Unexpected Zendesk incremental tickets response")
            tickets.extend(data.get("tickets", []))
            if data.get("end_of_stream", True):
                break
            next_url = data.get("next_page")
            if not next_url:
                break

        return self._filter_incremental_ticket_noise(tickets, since)

    def _filter_incremental_ticket_noise(
        self,
        tickets: list[dict[str, Any]],
        since: datetime,
    ) -> list[dict[str, Any]]:
        filtered: list[dict[str, Any]] = []
        seen: set[tuple[Any, Any]] = set()

        for ticket in tickets:
            if ticket.get("status") == "deleted":
                continue

            updated_at = parse_optional_datetime(ticket.get("updated_at"))
            if updated_at and updated_at < since:
                continue

            key = (ticket.get("id"), ticket.get("updated_at") or ticket.get("generated_timestamp"))
            if key in seen:
                continue
            seen.add(key)
            filtered.append(ticket)

        return filtered

    def group_tickets_by_org(self, tickets: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for ticket in tickets:
            org_id = ticket.get("organization_id")
            if org_id is not None:
                grouped[str(org_id)].append(ticket)
        return dict(grouped)

    def search_organization(self, *, external_id: str | None = None, name: str | None = None) -> dict[str, Any] | None:
        if bool(external_id) == bool(name):
            raise ValueError("Provide exactly one of external_id or name")

        key = ("external_id", external_id) if external_id else ("name", name or "")
        if key in self._organization_cache:
            return self._organization_cache[key]

        params = {"external_id": external_id} if external_id else {"name": name}
        data = self.http.get("/api/v2/organizations/search", params=params)
        if not isinstance(data, dict):
            raise TypeError("Unexpected Zendesk organization search response")
        organizations = data.get("organizations", [])
        result = organizations[0] if organizations else None
        self._organization_cache[key] = result
        return result
