from __future__ import annotations

import unittest

from vitally_summary.runner import _filter_accounts


class RunnerFilterTests(unittest.TestCase):
    def test_filter_accounts_by_segment_name_and_csm(self) -> None:
        accounts = [
            {"name": "ClassPass", "csmId": "sagi", "segments": [{"name": "Prime"}]},
            {"name": "Bombas", "csmId": "other", "segments": [{"name": "Prime"}]},
            {"name": "CNN", "csmId": "sagi", "segments": [{"name": "Enterprise"}]},
        ]

        filtered = _filter_accounts(accounts, name_contains=None, segment_name="Prime", csm_id="sagi")

        self.assertEqual([account["name"] for account in filtered], ["ClassPass"])


if __name__ == "__main__":
    unittest.main()
