# Hermes Standup

Monitors Fireflies standup channels and sends email notifications when new meetings arrive.

## Setup

```bash
cp .env.example .env
# Fill in API keys and SMTP credentials
pip install -r requirements.txt
python main.py
```

## Environment Variables

- `FIREFLIES_API_KEY` — Fireflies API key
- `SMTP_HOST` / `SMTP_PORT` — Mail server (defaults to Gmail)
- `SMTP_USER` / `SMTP_PASSWORD` — SMTP credentials (use Gmail app password)
- `EMAIL_FROM` — Sender address
- `EMAIL_TO` — Comma-separated recipient list
- `POLL_INTERVAL_MINUTES` — How often to check (default 5)

## How It Works

Polls Fireflies for transcripts from today. A meeting is considered a "standup" if it belongs to a channel with "standup" in the name or has "standup" in the meeting title. New standup meetings trigger an email to the configured recipients. Seen meeting IDs are persisted to `.seen_meetings` to avoid duplicates.
