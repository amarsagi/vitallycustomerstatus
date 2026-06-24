from __future__ import annotations

import unittest
from datetime import datetime, timezone

from vitally_summary.zendesk import ZendeskClient


class ZendeskTests(unittest.TestCase):
    def test_incremental_noise_filter_removes_deleted_duplicates_and_old_system_updates(self) -> None:
        client = ZendeskClient("https://example.zendesk.com", "person@example.com", "token")
        since = datetime(2026, 6, 22, tzinfo=timezone.utc)

        filtered = client._filter_incremental_ticket_noise(
            [
                {"id": 1, "status": "open", "updated_at": "2026-06-22T01:00:00Z"},
                {"id": 1, "status": "open", "updated_at": "2026-06-22T01:00:00Z"},
                {"id": 2, "status": "deleted", "updated_at": "2026-06-22T02:00:00Z"},
                {"id": 3, "status": "open", "updated_at": "2026-06-21T23:00:00Z"},
            ],
            since,
        )

        self.assertEqual([ticket["id"] for ticket in filtered], [1])


if __name__ == "__main__":
    unittest.main()
