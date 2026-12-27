# Modified from InboxHero by Zamal Ali Babar (Apache License 2.0), commit 9bc875c. See CHANGES.md.
"""Writing a reply and saving it as a Gmail draft. Nothing is ever sent."""
import base64
from email.mime.text import MIMEText
from email.utils import parseaddr

from utils.llm import ModelError, ask_text
from utils.mail import body_of, header

SYSTEM = (
    "You draft email replies for {user}. Write a short, courteous reply to the message "
    "provided that answers its points. Do not invent facts, dates or promises: where the "
    "reply needs something only {user} knows or must decide, write [fill in]. "
    "Return only the text of the reply."
)


class DraftError(Exception):
    """The draft was not saved."""


def generate_reply(email, settings, ask=ask_text) -> str:
    text = (f"From: {email.sender}\nSubject: {email.subject}\nDate: {email.date}\n"
            f"Body: {body_of(email, 2000)}")
    try:
        return ask(settings.model, SYSTEM.format(user=settings.user_name), text)
    except ModelError as exc:
        raise DraftError(f"The reply could not be written: {exc}") from exc


def save_draft(gmail, email, body: str) -> str:
    """Store the reply in the same conversation and return the Gmail draft id."""
    message = MIMEText(body, "plain", "utf-8")
    message["To"] = parseaddr(header(email, "Reply-To") or email.sender)[1]
    subject = " ".join((email.subject or "").split())
    message["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
    original_id = "".join(header(email, "Message-ID").split())    # no line breaks
    if original_id:
        message["In-Reply-To"] = original_id
        message["References"] = original_id
    request = {"message": {"raw": base64.urlsafe_b64encode(message.as_bytes()).decode(),
                           "threadId": email.thread_id}}
    try:
        saved = gmail.service.users().drafts().create(userId="me", body=request).execute()
        return saved["id"]
    except Exception as exc:
        raise DraftError(f"Gmail did not save the draft: {exc}") from exc


def generate_and_save_draft(gmail, email, settings, ask=ask_text):
    reply = generate_reply(email, settings, ask)
    return reply, save_draft(gmail, email, reply)
