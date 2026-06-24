from __future__ import annotations

import unittest
from datetime import datetime, timezone

from vitally_summary.summarizer import build_daily_summary, merge_summary


class SummaryTests(unittest.TestCase):
    def test_build_summary_stays_to_two_sentences(self) -> None:
        account = {"name": "ClassPass"}
        vitally_updates = {
            "notes": [{"subject": "Sent intro email.", "updatedAt": "2026-06-21T09:00:00Z"}],
            "tasks": [],
            "conversations": [],
            "events": [{"event": "Image to Video Used", "timestamp": "2026-06-21T11:00:00Z"}],
        }
        tickets = [
            {
                "id": 123,
                "subject": "API issue. Please help!",
                "status": "open",
                "priority": "high",
                "updated_at": "2026-06-21T10:00:00Z",
            }
        ]

        summary = build_daily_summary(
            account,
            vitally_updates,
            tickets,
            local_date=datetime(2026, 6, 22, tzinfo=timezone.utc),
            timezone="Asia/Jerusalem",
            max_zendesk_tickets=4,
        )

        self.assertEqual(summary.count("."), 2)
        self.assertTrue(summary.startswith("June 22nd, 2026 - [SA] - "))
        self.assertIn("Image to Video Used", summary)
        self.assertIn("#123", summary)

    def test_build_summary_uses_event_properties_for_human_sentence(self) -> None:
        summary = build_daily_summary(
            {"name": "ClassPass"},
            {
                "events": [
                    {
                        "event": "CSM Meeting Completed",
                        "timestamp": "2026-06-22T08:00:00Z",
                        "properties": {
                            "outcome": "it went well",
                            "interest": "image to video",
                        },
                    }
                ],
                "notes": [],
                "tasks": [],
                "conversations": [],
            },
            [],
            local_date=datetime(2026, 6, 22, tzinfo=timezone.utc),
            timezone="Asia/Jerusalem",
            max_zendesk_tickets=4,
        )

        self.assertIn("The customer had a meeting with the CSM, it went well and they are interested in image to video", summary)

    def test_build_summary_uses_fallback_vitally_activity_when_no_events_or_zendesk(self) -> None:
        summary = build_daily_summary(
            {"name": "ClassPass"},
            {
                "notes": [{"subject": "Sent intro email.", "updatedAt": "2026-06-21T09:00:00Z"}],
                "tasks": [],
                "conversations": [],
                "events": [],
            },
            [],
            local_date=datetime(2026, 6, 22, tzinfo=timezone.utc),
            timezone="Asia/Jerusalem",
            max_zendesk_tickets=4,
        )

        self.assertIn("Sent intro email", summary)

    def test_build_summary_accepts_custom_author_initials(self) -> None:
        summary = build_daily_summary(
            {"name": "ClassPass"},
            {"notes": [], "tasks": [], "conversations": [], "events": []},
            [],
            local_date=datetime(2026, 6, 23, tzinfo=timezone.utc),
            timezone="Asia/Jerusalem",
            author_initials="[AG]",
            max_zendesk_tickets=4,
        )

        self.assertTrue(summary.startswith("June 23rd, 2026 - [AG] - "))

    def test_merge_summary_prepends_and_limits_history(self) -> None:
        merged = merge_summary(
            "Old line 1\nOld line 2\nOld line 3",
            "New line",
            mode="prepend",
            history_lines=2,
            max_chars=1000,
        )

        self.assertEqual(merged, "New line\nOld line 1")

    def test_merge_summary_replace(self) -> None:
        self.assertEqual(
            merge_summary("Old", "New", mode="replace", history_lines=5, max_chars=1000),
            "New",
        )


if __name__ == "__main__":
    unittest.main()
