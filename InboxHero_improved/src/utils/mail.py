"""Reading mail from Gmail and simple rule-based checks on it."""
import html
import json
import re
import tempfile
from datetime import datetime, timedelta
from email.utils import parseaddr
from pathlib import Path

from dateutil.parser import parse as parse_date
from dateutil.tz import tzlocal
from simplegmail import Gmail

MARKETING_WORD = re.compile(r"\b(?:marketing|discount|sale|offer|deal)s?\b", re.IGNORECASE)
BULK_SENDERS = {"marketing", "promo", "promotions", "offers", "deals", "newsletter"}
NO_REPLY = re.compile(r"(?:do[-_.]?not[-_.]?|no[-_.]?)reply", re.IGNORECASE)


class ReadAndDraftGmail(Gmail):
    """Asks Google only for what the app does: read mail and write drafts."""
    _SCOPES = (
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/gmail.compose",
    )


def connect(client_secret: dict) -> Gmail:
    """Run Google's consent flow. No secret or token is left on disk afterwards."""
    with tempfile.TemporaryDirectory() as folder:
        secret = Path(folder) / "client_secret.json"
        secret.write_text(json.dumps(client_secret), encoding="utf-8")
        return ReadAndDraftGmail(client_secret_file=str(secret),
                                 creds_file=str(Path(folder) / "token.json"))


def header(message, name: str) -> str:
    for key, value in (getattr(message, "headers", None) or {}).items():
        if key.lower() == name.lower():
            return str(value)
    return ""


def body_of(message, limit: int) -> str:
    text = message.plain
    if not text and getattr(message, "html", None):
        text = html.unescape(re.sub(r"<[^>]+>", " ", message.html))
    text = " ".join((text or message.snippet or "").split())
    return text if len(text) <= limit else text[:limit] + "..."


def is_no_reply(sender: str) -> bool:
    return bool(NO_REPLY.search(parseaddr(sender or "")[1] or sender or ""))


def looks_promotional(message) -> bool:
    """Probably bulk marketing. Used to group messages, never to delete them.

    A marketing word alone is not enough: the message must also carry a header
    that bulk mailers add, or come from a mailbox such as offers@ or promo@.
    """
    local_part = parseaddr(message.sender or "")[1].lower().split("@")[0]
    if local_part in BULK_SENDERS:
        return True
    bulk = (bool(header(message, "List-Unsubscribe"))
            or header(message, "Precedence").strip().lower() in {"bulk", "junk"})
    return bulk and bool(MARKETING_WORD.search(message.subject or ""))


def fetch_recent(gmail, hours: int) -> list:
    """Inbox mail from the last `hours` hours, newest first, without Gmail's promotions."""
    threshold = datetime.now(tz=tzlocal()) - timedelta(hours=hours)
    query = f"in:inbox -category:promotions after:{threshold:%Y/%m/%d}"
    recent = []
    for message in gmail.get_messages(query=query):
        try:
            when = parse_date(message.date)
        except (ValueError, TypeError, OverflowError):
            recent.append((datetime.min.replace(tzinfo=tzlocal()), message))  # keep it
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=tzlocal())
        if when >= threshold:
            recent.append((when, message))
    recent.sort(key=lambda pair: pair[0], reverse=True)
    return [message for _, message in recent]
