from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from .config import Settings
from .dates import to_utc_iso
from .state import RunState, load_state, save_state
from .summarizer import build_daily_summary, merge_summary
from .vitally import VitallyClient
from .zendesk import ZendeskClient


@dataclass
class RunResult:
    accounts_seen: int
    accounts_updated: int
    accounts_skipped: int
    since: datetime
    until: datetime


def _trait(account: dict[str, Any], path: str | None) -> Any:
    if not path:
        return None
    traits = account.get("traits") or {}
    return traits.get(path)


def _resolve_zendesk_org_id(
    account: dict[str, Any],
    zendesk: ZendeskClient,
    settings: Settings,
) -> str | None:
    direct = _trait(account, settings.zendesk_org_id_trait_path)
    if direct:
        return str(direct)

    external_id = _trait(account, settings.zendesk_org_external_id_trait_path)
    if external_id:
        organization = zendesk.search_organization(external_id=str(external_id))
        if organization and organization.get("id"):
            return str(organization["id"])

    org_name = _trait(account, settings.zendesk_org_name_trait_path)
    if org_name:
        organization = zendesk.search_organization(name=str(org_name))
        if organization and organization.get("id"):
            return str(organization["id"])

    if settings.fallback_to_account_external_id and account.get("externalId"):
        organization = zendesk.search_organization(external_id=str(account["externalId"]))
        if organization and organization.get("id"):
            return str(organization["id"])

    if settings.fallback_to_account_name and account.get("name"):
        organization = zendesk.search_organization(name=str(account["name"]))
        if organization and organization.get("id"):
            return str(organization["id"])

    return None


def _collect_vitally_updates(
    account: dict[str, Any],
    vitally: VitallyClient,
    since: datetime,
    settings: Settings,
) -> dict[str, list[dict[str, Any]]]:
    account_id = account.get("id")
    if not account_id:
        updates = {"notes": [], "tasks": [], "conversations": [], "events": []}
        if settings.include_vitally_events:
            updates["events"] = vitally.recent_account_events(
                account,
                since,
                endpoint_templates=settings.vitally_events_endpoint_templates,
                max_pages=settings.max_vitally_pages_per_account,
                max_items=settings.max_vitally_events_per_account,
            )
        return updates

    updates = {
        "notes": vitally.recent_account_resources(
            str(account_id),
            "notes",
            since,
            max_pages=settings.max_vitally_pages_per_account,
        ),
        "tasks": vitally.recent_account_resources(
            str(account_id),
            "tasks",
            since,
            max_pages=settings.max_vitally_pages_per_account,
        ),
        "conversations": vitally.recent_account_resources(
            str(account_id),
            "conversations",
            since,
            max_pages=settings.max_vitally_pages_per_account,
        ),
    }
    if settings.include_vitally_events:
        updates["events"] = vitally.recent_account_events(
            account,
            since,
            endpoint_templates=settings.vitally_events_endpoint_templates,
            max_pages=settings.max_vitally_pages_per_account,
            max_items=settings.max_vitally_events_per_account,
        )
    else:
        updates["events"] = []
    return updates


def _has_segment(account: dict[str, Any], segment_name: str) -> bool:
    target = segment_name.strip().lower()
    for segment in account.get("segments") or []:
        if isinstance(segment, dict) and str(segment.get("name", "")).strip().lower() == target:
            return True
    return False


def _filter_accounts(
    accounts: list[dict[str, Any]],
    *,
    name_contains: str | None,
    segment_name: str | None,
    csm_id: str | None,
) -> list[dict[str, Any]]:
    filtered = accounts
    if name_contains:
        needle = name_contains.lower()
        filtered = [account for account in filtered if needle in str(account.get("name", "")).lower()]
    if segment_name:
        filtered = [account for account in filtered if _has_segment(account, segment_name)]
    if csm_id:
        filtered = [account for account in filtered if str(account.get("csmId", "")) == csm_id]
    return filtered


def run(
    settings: Settings,
    *,
    dry_run: bool,
    since_override: datetime | None = None,
    lookback_hours_override: int | None = None,
    account_name_filter: str | None = None,
    segment_filter: str | None = None,
    csm_id_filter: str | None = None,
    account_limit: int | None = None,
    mode_override: str | None = None,
    update_empty_override: bool | None = None,
) -> RunResult:
    state = load_state(settings.state_file)
    now = datetime.now(timezone.utc)
    until = now - timedelta(minutes=settings.zendesk_lag_minutes)

    if since_override:
        since = since_override
    elif state.last_successful_until_utc:
        since = state.last_successful_until_utc
    else:
        since = until - timedelta(hours=lookback_hours_override or settings.lookback_hours)

    if lookback_hours_override and not since_override and state.last_successful_until_utc:
        since = until - timedelta(hours=lookback_hours_override)

    vitally = VitallyClient(settings.vitally_base_url, settings.vitally_api_key)
    zendesk = ZendeskClient(settings.zendesk_base_url, settings.zendesk_email, settings.zendesk_api_token)

    trait_path = vitally.resolve_trait_path(
        settings.vitally_summary_trait_label,
        settings.vitally_summary_trait_path,
    )
    accounts = vitally.list_accounts(settings.account_status)
    accounts = _filter_accounts(
        accounts,
        name_contains=account_name_filter or settings.account_name_contains,
        segment_name=segment_filter or settings.account_segment_name,
        csm_id=csm_id_filter or settings.account_csm_id,
    )
    if account_limit:
        accounts = accounts[:account_limit]

    zendesk_tickets = zendesk.changed_tickets_since(since)
    tickets_by_org = zendesk.group_tickets_by_org(zendesk_tickets)

    mode = mode_override or settings.summary_mode
    update_empty = settings.update_empty_summaries if update_empty_override is None else update_empty_override
    local_now = until.astimezone(ZoneInfo(settings.timezone))

    updated = 0
    skipped = 0
    for account in accounts:
        vitally_updates = _collect_vitally_updates(account, vitally, since, settings)
        zendesk_org_id = _resolve_zendesk_org_id(account, zendesk, settings)
        account_zendesk_tickets = tickets_by_org.get(zendesk_org_id or "", [])

        has_updates = any(vitally_updates.values()) or bool(account_zendesk_tickets)
        if not has_updates and not update_empty:
            skipped += 1
            continue

        summary = build_daily_summary(
            account,
            vitally_updates,
            account_zendesk_tickets,
            local_date=local_now,
            timezone=settings.timezone,
            author_initials=settings.summary_author_initials,
            max_zendesk_tickets=settings.max_zendesk_tickets_per_account,
        )
        existing_summary = _trait(account, trait_path)
        merged = merge_summary(
            str(existing_summary or ""),
            summary,
            mode=mode,
            history_lines=settings.summary_history_lines,
            max_chars=settings.summary_max_chars,
        )

        if dry_run:
            print(f"[dry-run] {account.get('name', account.get('id'))}: {summary}")
        else:
            account_id = str(account.get("id") or account.get("externalId"))
            vitally.update_account_trait(account_id, trait_path, merged)
        updated += 1

    if not dry_run:
        save_state(settings.state_file, RunState(last_successful_until_utc=until))

    print(
        f"Window {to_utc_iso(since)} to {to_utc_iso(until)}; "
        f"accounts seen={len(accounts)}, updated={updated}, skipped={skipped}"
    )
    return RunResult(
        accounts_seen=len(accounts),
        accounts_updated=updated,
        accounts_skipped=skipped,
        since=since,
        until=until,
    )
