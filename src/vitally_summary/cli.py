from __future__ import annotations

import argparse
import sys

from .config import load_settings
from .dates import parse_datetime
from .runner import run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Update Vitally account high-level summaries.")
    parser.add_argument("--dry-run", action="store_true", help="Print summaries without updating Vitally or state.")
    parser.add_argument("--since", help="ISO timestamp to use as the start of the update window.")
    parser.add_argument("--lookback-hours", type=int, help="Override LOOKBACK_HOURS for this run.")
    parser.add_argument("--account-name", help="Only process accounts whose names contain this text.")
    parser.add_argument("--segment", help="Only process accounts in this Vitally segment.")
    parser.add_argument("--csm-id", help="Only process accounts assigned to this Vitally CSM ID.")
    parser.add_argument("--account-limit", type=int, help="Process only the first N matching accounts.")
    parser.add_argument("--mode", choices=["prepend", "replace"], help="Override SUMMARY_MODE for this run.")
    parser.add_argument(
        "--update-empty",
        action="store_true",
        help="Write a no-update summary for accounts with no recent activity.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        settings = load_settings()
        run(
            settings,
            dry_run=args.dry_run,
            since_override=parse_datetime(args.since) if args.since else None,
            lookback_hours_override=args.lookback_hours,
            account_name_filter=args.account_name,
            segment_filter=args.segment,
            csm_id_filter=args.csm_id,
            account_limit=args.account_limit,
            mode_override=args.mode,
            update_empty_override=True if args.update_empty else None,
        )
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
