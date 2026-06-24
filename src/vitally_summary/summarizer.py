from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from .dates import parse_optional_datetime
from .text import clean_text, quoted

SUMMARY_PROPERTY_KEYS = ("summary", "description", "details", "note", "notes", "comment", "body", "text")
OUTCOME_PROPERTY_KEYS = ("outcome", "result", "status", "sentiment")
INTEREST_PROPERTY_KEYS = ("interest", "interestedIn", "feature", "featureName", "product", "topic", "useCase")


def _sort_key(item: dict[str, Any]) -> datetime:
    parsed = parse_optional_datetime(
        item.get("updatedAt")
        or item.get("updated_at")
        or item.get("createdAt")
        or item.get("created_at")
        or item.get("noteDate")
        or item.get("timestamp")
        or item.get("time")
    )
    return parsed or datetime.min.replace(tzinfo=timezone.utc)


def _event_name(item: dict[str, Any]) -> str:
    return clean_text(
        item.get("event") or item.get("eventName") or item.get("name") or item.get("type") or "product activity",
        max_len=80,
    )


def _event_properties(item: dict[str, Any]) -> dict[str, Any]:
    for key in ("properties", "traits", "metadata", "meta", "data"):
        value = item.get(key)
        if isinstance(value, dict):
            return value
    return {}


def _first_property(properties: dict[str, Any], keys: tuple[str, ...], *, max_len: int = 120) -> str:
    for key in keys:
        value = properties.get(key)
        if value:
            return clean_text(value, max_len=max_len)
    return ""


def describe_vitally_event(item: dict[str, Any]) -> str:
    name = _event_name(item)
    properties = _event_properties(item)
    summary = _first_property(properties, SUMMARY_PROPERTY_KEYS, max_len=150)
    outcome = _first_property(properties, OUTCOME_PROPERTY_KEYS, max_len=70)
    interest = _first_property(properties, INTEREST_PROPERTY_KEYS, max_len=70)
    lower_name = name.lower()

    if summary:
        return summary

    if any(term in lower_name for term in ("meeting", "call", "qbr", "ebr", "sync")):
        phrase = "a meeting with the CSM"
        details = []
        if outcome:
            details.append(outcome)
        if interest:
            details.append(f"they are interested in {interest}")
        return f"{phrase}, " + " and ".join(details) if details else phrase

    if any(term in lower_name for term in ("zendesk", "ticket", "support")):
        subject = _first_property(properties, ("subject", "title", "ticketSubject"), max_len=90)
        ticket_id = properties.get("ticketId") or properties.get("ticket_id") or item.get("ticketId")
        reference = f"#{ticket_id} " if ticket_id else ""
        return f"a Zendesk update for {reference}{subject}".strip() if subject or ticket_id else f"a Zendesk update ({name})"

    if interest:
        return f"interest in {interest}"

    return f"product activity: {name}"


def describe_vitally_update(kind: str, item: dict[str, Any]) -> str:
    if kind == "notes":
        subject = quoted(item.get("subject") or item.get("note"), max_len=70)
        category = item.get("category", {}).get("name") if isinstance(item.get("category"), dict) else None
        label = "note" if not category else f"{clean_text(category, max_len=25)} note"
        return f"{label} {subject} updated".strip()

    if kind == "tasks":
        name = quoted(item.get("name") or item.get("description"), max_len=70)
        if item.get("completedAt"):
            return f"task {name} completed".strip()
        return f"task {name} updated".strip()

    if kind == "conversations":
        subject = quoted(item.get("subject") or item.get("name"), max_len=70)
        status = clean_text(item.get("status"), max_len=20)
        suffix = f" ({status})" if status else ""
        return f"conversation {subject}{suffix} updated".strip()

    if kind == "events":
        return describe_vitally_event(item)

    return f"{kind} updated"


def describe_zendesk_ticket(ticket: dict[str, Any]) -> str:
    ticket_id = ticket.get("id")
    subject = quoted(ticket.get("subject") or ticket.get("raw_subject") or ticket.get("description"), max_len=74)
    status = clean_text(ticket.get("status"), max_len=20)
    priority = clean_text(ticket.get("priority"), max_len=20)
    state = "/".join(part for part in [status, priority] if part)
    state_text = f" now {state}" if state else ""
    if ticket_id:
        return f"#{ticket_id} {subject}{state_text}".strip()
    return f"{subject}{state_text}".strip()


def _ordinal_day(day: int) -> str:
    if 11 <= day % 100 <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{day}{suffix}"


def _format_summary_date(value: datetime, timezone: str) -> str:
    local_value = value.astimezone(ZoneInfo(timezone))
    return f"{local_value:%B} {_ordinal_day(local_value.day)}, {local_value:%Y}"


def _format_author_initials(value: str) -> str:
    stripped = value.strip().strip("[]")
    return stripped or "SA"


def _event_sentence(fragments: list[str]) -> str:
    if len(fragments) == 1:
        fragment = fragments[0]
        lower_fragment = fragment.lower()
        if lower_fragment.startswith("the customer "):
            return fragment[0].upper() + fragment[1:]
        if lower_fragment.startswith("customer "):
            return "The " + fragment
    return "The customer had " + "; ".join(fragments)


def build_daily_summary(
    account: dict[str, Any],
    vitally_updates: dict[str, list[dict[str, Any]]],
    zendesk_tickets: list[dict[str, Any]],
    *,
    local_date: datetime,
    timezone: str,
    max_zendesk_tickets: int,
    author_initials: str = "SA",
    empty_summary: str = "No material Vitally or Zendesk updates in the last day",
) -> str:
    prefix = f"{_format_summary_date(local_date, timezone)} - [{_format_author_initials(author_initials)}] - "

    event_fragments: list[tuple[datetime, str]] = []
    for item in vitally_updates.get("events", []):
        event_fragments.append((_sort_key(item), describe_vitally_event(item)))
    event_fragments.sort(key=lambda row: row[0], reverse=True)

    vitally_fragments: list[tuple[datetime, str]] = []
    for kind, items in vitally_updates.items():
        if kind == "events":
            continue
        for item in items:
            vitally_fragments.append((_sort_key(item), describe_vitally_update(kind, item)))
    vitally_fragments.sort(key=lambda row: row[0], reverse=True)

    zendesk_sorted = sorted(zendesk_tickets, key=_sort_key, reverse=True)[:max_zendesk_tickets]
    zendesk_fragments = [describe_zendesk_ticket(ticket) for ticket in zendesk_sorted]

    sentences: list[str] = []
    if event_fragments:
        fragments = [fragment for _, fragment in event_fragments[:2] if fragment]
        if fragments:
            sentences.append(_event_sentence(fragments))

    if zendesk_fragments and len(sentences) < 2:
        count = len(zendesk_tickets)
        noun = "ticket update" if count == 1 else "ticket updates"
        examples = "; ".join(zendesk_fragments[:2])
        sentences.append(f"Zendesk had {count} {noun}, including {examples}")

    if vitally_fragments and len(sentences) < 2:
        fragments = [fragment for _, fragment in vitally_fragments[:3] if fragment]
        if fragments:
            sentences.append("Vitally also had " + "; ".join(fragments))

    if not sentences:
        sentences = [empty_summary]

    return prefix + ". ".join(sentences[:2]).strip() + "."


def merge_summary(
    existing: str | None,
    new_summary: str,
    *,
    mode: str,
    history_lines: int,
    max_chars: int,
) -> str:
    if mode == "replace":
        return new_summary[:max_chars].rstrip()

    existing_lines = [line.strip() for line in (existing or "").splitlines() if line.strip()]
    lines = [new_summary]
    for line in existing_lines:
        if line != new_summary:
            lines.append(line)
        if len(lines) >= history_lines:
            break

    merged = "\n".join(lines)
    if len(merged) <= max_chars:
        return merged
    return merged[:max_chars].rstrip()
