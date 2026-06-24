from __future__ import annotations

import unittest
from datetime import datetime, timezone
from typing import Any

from vitally_summary.http import ApiError
from vitally_summary.vitally import VitallyClient


class FakeVitallyClient(VitallyClient):
    def __init__(self) -> None:
        self.calls: list[str] = []

    def paged(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        max_pages: int | None = None,
        result_keys: tuple[str, ...] = ("results",),
    ):
        self.calls.append(path)
        if path.startswith("/bad"):
            raise ApiError("not found", status_code=404)
        yield {"event": "Image to Video Used", "timestamp": "2026-06-22T08:00:00Z"}


class VitallyEventTests(unittest.TestCase):
    def test_recent_account_events_falls_back_to_next_template(self) -> None:
        client = FakeVitallyClient()

        events = client.recent_account_events(
            {"id": "vitally-id", "externalId": "external-id"},
            datetime(2026, 6, 22, tzinfo=timezone.utc),
            endpoint_templates=("/bad/{account_id}", "/good/{account_external_id}"),
            max_pages=1,
            max_items=5,
        )

        self.assertEqual(client.calls, ["/bad/vitally-id", "/good/external-id"])
        self.assertEqual(events[0]["event"], "Image to Video Used")


if __name__ == "__main__":
    unittest.main()
