# Vitally High-Level Summary Automation

This project updates the Vitally account custom trait named `High Level Summary` with a very short daily account update. It uses Vitally Events as the primary account activity source, adds Zendesk ticket changes, and writes a 1 to 2 sentence summary back to each account.

## What It Uses

- Vitally REST API:
  - Lists accounts.
  - Finds the account custom trait path from the visible label.
  - Pulls recent account events as the main summary source.
  - Falls back to notes, tasks, and conversations when events are sparse.
  - Updates account traits with `PUT /resources/accounts/:id`.
- Zendesk API:
  - Uses incremental ticket export to pull tickets changed since the last run.
  - Resolves Zendesk organizations from Vitally traits, account external IDs, or account names.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
cp .env.example .env
```

Edit `.env` and add your real Vitally and Zendesk credentials.

The best Zendesk mapping is a Vitally account trait that stores the Zendesk organization ID:

```bash
ZENDESK_ORG_ID_TRAIT_PATH=vitally.custom.zendeskOrgId
```

If you do not have that, the script can fall back to matching Zendesk organization `external_id` with the Vitally account `externalId`, then exact organization name with the Vitally account name.

Vitally event reads are enabled by default and are used first when building the summary. Because Vitally's public docs currently document product events mainly as Analytics `track` records and do not list a single stable read endpoint in the REST overview, event reads use configurable endpoint templates:

```bash
INCLUDE_VITALLY_EVENTS=true
VITALLY_EVENTS_ENDPOINT_TEMPLATES=/resources/accounts/{account_id}/events,/resources/events?accountId={account_id}
MAX_VITALLY_EVENTS_PER_ACCOUNT=5
```

The script tries each template and continues if one is not supported by the workspace/API version.

When event properties include fields like `summary`, `outcome`, `interest`, `feature`, `subject`, or `ticketId`, the summary renderer uses them to produce a cleaner human sentence.

To scope the automation to a subset of accounts, set one or more filters:

```bash
ACCOUNT_SEGMENT_NAME=Prime
ACCOUNT_CSM_ID=vitally-user-id
ACCOUNT_NAME_CONTAINS=ClassPass
```

## Dry Run

```bash
vitally-summary --dry-run
```

Dry run prints the summaries it would write and does not update Vitally or the state file.

## Run

```bash
vitally-summary
```

By default, the script prepends a dated summary line to the existing trait and keeps the latest 8 lines. The format is:

```text
June 22nd, 2026 - [SA] - The customer had a meeting with the CSM yesterday, it went well and they are interested in image to video.
```

To change the initials, set:

```bash
SUMMARY_AUTHOR_INITIALS=SA
```

To replace the trait with only the newest summary, set:

```bash
SUMMARY_MODE=replace
```

## Scheduling

Example cron entry for 8:00 AM Israel time:

```cron
0 8 * * * cd /Users/sagiamar/Documents/Cloudinary/vitallyhighlevelsummary && /bin/zsh -lc 'source .venv/bin/activate && vitally-summary >> summary.log 2>&1'
```

## Useful Options

```bash
vitally-summary --dry-run --account-name ClassPass
vitally-summary --dry-run --segment Prime
vitally-summary --since 2026-06-21T00:00:00+03:00
vitally-summary --lookback-hours 48
vitally-summary --mode replace
vitally-summary --update-empty
```

## Notes

- Keep `.env` out of git. It is ignored by this repo.
- The first run uses `LOOKBACK_HOURS`; later runs use `.summary-state.json` so successful runs do not reprocess the same window.
- Zendesk incremental exports exclude the most recent minute, so the script leaves a small safety delay before marking a run complete.
