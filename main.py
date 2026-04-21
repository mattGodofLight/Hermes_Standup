import os
import json
import time
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timezone

import requests
import schedule
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("hermes_standup")

FIREFLIES_API = "https://api.fireflies.ai/graphql"
FIREFLIES_API_KEY = os.environ["FIREFLIES_API_KEY"]

SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ["SMTP_USER"]
SMTP_PASSWORD = os.environ["SMTP_PASSWORD"]
EMAIL_FROM = os.environ.get("EMAIL_FROM", SMTP_USER)
EMAIL_TO = [e.strip() for e in os.environ.get("EMAIL_TO", "matt@thecosine.com,david@thecosine.com").split(",")]

POLL_INTERVAL = int(os.environ.get("POLL_INTERVAL_MINUTES", "5"))
SEEN_FILE = os.path.join(os.path.dirname(__file__), ".seen_meetings")

STANDUP_CHANNEL_IDS = set()


def fireflies_query(query: str, variables: dict | None = None) -> dict:
    resp = requests.post(
        FIREFLIES_API,
        json={"query": query, "variables": variables or {}},
        headers={
            "Authorization": f"Bearer {FIREFLIES_API_KEY}",
            "Content-Type": "application/json",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def load_standup_channels() -> set[str]:
    query = """
    query {
        channels {
            id
            name
        }
    }
    """
    data = fireflies_query(query)
    channels = data.get("data", {}).get("channels", [])
    standup_ids = set()
    for ch in channels:
        if "standup" in ch["name"].lower():
            standup_ids.add(ch["id"])
            log.info("Monitoring channel: %s (%s)", ch["name"], ch["id"])
    return standup_ids


def get_recent_transcripts(from_date: str) -> list[dict]:
    query = """
    query($fromDate: DateTime) {
        transcripts(fromDate: $fromDate) {
            id
            title
            date
            channel_id
        }
    }
    """
    data = fireflies_query(query, {"fromDate": from_date})
    return data.get("data", {}).get("transcripts", []) or []


def load_seen() -> set[str]:
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE) as f:
            return set(json.load(f))
    return set()


def save_seen(seen: set[str]):
    with open(SEEN_FILE, "w") as f:
        json.dump(list(seen), f)


def send_email(subject: str, body: str):
    msg = MIMEMultipart()
    msg["From"] = EMAIL_FROM
    msg["To"] = ", ".join(EMAIL_TO)
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASSWORD)
        server.sendmail(EMAIL_FROM, EMAIL_TO, msg.as_string())

    log.info("Email sent to %s", EMAIL_TO)


def check_for_new_standups():
    log.info("Checking for new standup meetings...")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    transcripts = get_recent_transcripts(today)
    seen = load_seen()
    new_count = 0

    for t in transcripts:
        if t["id"] in seen:
            continue

        is_standup = False

        if t.get("channel_id") and t["channel_id"] in STANDUP_CHANNEL_IDS:
            is_standup = True

        if "standup" in (t.get("title") or "").lower():
            is_standup = True

        if is_standup:
            log.info("New standup meeting detected: %s", t["title"])
            send_email(
                subject="YOU ARE GENIUSES",
                body="YOU ARE GENIUSES",
            )
            new_count += 1

        seen.add(t["id"])

    save_seen(seen)

    if new_count == 0:
        log.info("No new standup meetings found.")
    else:
        log.info("Notified for %d new standup meeting(s).", new_count)


def main():
    global STANDUP_CHANNEL_IDS

    log.info("Hermes Standup Monitor starting...")
    STANDUP_CHANNEL_IDS = load_standup_channels()
    log.info("Loaded %d standup channel(s).", len(STANDUP_CHANNEL_IDS))

    check_for_new_standups()

    schedule.every(POLL_INTERVAL).minutes.do(check_for_new_standups)
    log.info("Polling every %d minute(s). Press Ctrl+C to stop.", POLL_INTERVAL)

    while True:
        schedule.run_pending()
        time.sleep(1)


if __name__ == "__main__":
    main()
