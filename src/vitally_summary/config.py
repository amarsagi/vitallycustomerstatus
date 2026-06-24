from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


TRUE_VALUES = {"1", "true", "yes", "y", "on"}
DEFAULT_EVENT_ENDPOINT_TEMPLATES = (
    "/resources/accounts/{account_id}/events",
    "/resources/accounts/{account_external_id}/events",
    "/resources/events?accountId={account_id}",
    "/resources/events?accountExternalId={account_external_id}",
)


def _env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value is None or value == "":
        return default
    return value


def _required(name: str) -> str:
    value = _env(name)
    if not value:
        raise ValueError(f"Missing required environment variable: {name}")
    return value


def _int_env(name: str, default: int) -> int:
    value = _env(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {value!r}") from exc


def _bool_env(name: str, default: bool) -> bool:
    value = _env(name)
    if value is None:
        return default
    return value.strip().lower() in TRUE_VALUES


def _csv_env(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    value = _env(name)
    if value is None:
        return default
    return tuple(part.strip() for part in value.split(",") if part.strip())


@dataclass(frozen=True)
class Settings:
    vitally_subdomain: str
    vitally_api_key: str
    vitally_region: str
    vitally_summary_trait_label: str
    vitally_summary_trait_path: str | None
    zendesk_subdomain: str
    zendesk_email: str
    zendesk_api_token: str
    zendesk_org_id_trait_path: str | None
    zendesk_org_external_id_trait_path: str | None
    zendesk_org_name_trait_path: str | None
    account_status: str
    account_segment_name: str | None
    account_csm_id: str | None
    account_name_contains: str | None
    include_vitally_events: bool
    vitally_events_endpoint_templates: tuple[str, ...]
    lookback_hours: int
    timezone: str
    summary_mode: str
    summary_author_initials: str
    summary_history_lines: int
    summary_max_chars: int
    update_empty_summaries: bool
    state_file: Path
    max_vitally_pages_per_account: int
    max_vitally_events_per_account: int
    max_zendesk_tickets_per_account: int
    zendesk_lag_minutes: int
    fallback_to_account_external_id: bool
    fallback_to_account_name: bool

    @property
    def vitally_base_url(self) -> str:
        if self.vitally_region.lower() == "eu":
            return "https://rest.vitally-eu.io"
        return f"https://{self.vitally_subdomain}.rest.vitally.io"

    @property
    def zendesk_base_url(self) -> str:
        return f"https://{self.zendesk_subdomain}.zendesk.com"


def load_settings(env_path: str | Path | None = ".env") -> Settings:
    if env_path:
        load_dotenv(env_path)
    else:
        load_dotenv()

    mode = (_env("SUMMARY_MODE", "prepend") or "prepend").lower()
    if mode not in {"prepend", "replace"}:
        raise ValueError("SUMMARY_MODE must be either 'prepend' or 'replace'")

    region = (_env("VITALLY_REGION", "us") or "us").lower()
    if region not in {"us", "eu"}:
        raise ValueError("VITALLY_REGION must be either 'us' or 'eu'")

    return Settings(
        vitally_subdomain=_required("VITALLY_SUBDOMAIN"),
        vitally_api_key=_required("VITALLY_API_KEY"),
        vitally_region=region,
        vitally_summary_trait_label=_env("VITALLY_SUMMARY_TRAIT_LABEL", "High Level Summary")
        or "High Level Summary",
        vitally_summary_trait_path=_env("VITALLY_SUMMARY_TRAIT_PATH"),
        zendesk_subdomain=_required("ZENDESK_SUBDOMAIN"),
        zendesk_email=_required("ZENDESK_EMAIL"),
        zendesk_api_token=_required("ZENDESK_API_TOKEN"),
        zendesk_org_id_trait_path=_env("ZENDESK_ORG_ID_TRAIT_PATH"),
        zendesk_org_external_id_trait_path=_env("ZENDESK_ORG_EXTERNAL_ID_TRAIT_PATH"),
        zendesk_org_name_trait_path=_env("ZENDESK_ORG_NAME_TRAIT_PATH"),
        account_status=_env("ACCOUNT_STATUS", "active") or "active",
        account_segment_name=_env("ACCOUNT_SEGMENT_NAME"),
        account_csm_id=_env("ACCOUNT_CSM_ID"),
        account_name_contains=_env("ACCOUNT_NAME_CONTAINS"),
        include_vitally_events=_bool_env("INCLUDE_VITALLY_EVENTS", True),
        vitally_events_endpoint_templates=_csv_env("VITALLY_EVENTS_ENDPOINT_TEMPLATES", DEFAULT_EVENT_ENDPOINT_TEMPLATES),
        lookback_hours=_int_env("LOOKBACK_HOURS", 30),
        timezone=_env("TIMEZONE", "Asia/Jerusalem") or "Asia/Jerusalem",
        summary_mode=mode,
        summary_author_initials=_env("SUMMARY_AUTHOR_INITIALS", "SA") or "SA",
        summary_history_lines=_int_env("SUMMARY_HISTORY_LINES", 8),
        summary_max_chars=_int_env("SUMMARY_MAX_CHARS", 1200),
        update_empty_summaries=_bool_env("UPDATE_EMPTY_SUMMARIES", False),
        state_file=Path(_env("STATE_FILE", ".summary-state.json") or ".summary-state.json"),
        max_vitally_pages_per_account=_int_env("MAX_VITALLY_PAGES_PER_ACCOUNT", 2),
        max_vitally_events_per_account=_int_env("MAX_VITALLY_EVENTS_PER_ACCOUNT", 5),
        max_zendesk_tickets_per_account=_int_env("MAX_ZENDESK_TICKETS_PER_ACCOUNT", 4),
        zendesk_lag_minutes=_int_env("ZENDESK_LAG_MINUTES", 2),
        fallback_to_account_external_id=_bool_env("ZENDESK_FALLBACK_TO_ACCOUNT_EXTERNAL_ID", True),
        fallback_to_account_name=_bool_env("ZENDESK_FALLBACK_TO_ACCOUNT_NAME", True),
    )
