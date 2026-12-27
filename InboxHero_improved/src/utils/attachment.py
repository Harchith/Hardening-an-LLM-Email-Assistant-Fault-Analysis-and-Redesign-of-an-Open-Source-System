# Modified from InboxHero by Zamal Ali Babar (Apache License 2.0), commit 9bc875c. See CHANGES.md.
"""Turning an attachment into a short summary without trusting its file name."""
import os
import tempfile

from markitdown import MarkItDown

from utils.llm import ModelError, ask_text

SUPPORTED = {".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md", ".csv", ".html", ".json"}
MAX_BYTES = 5 * 1024 * 1024
SYSTEM = "Summarise the attached document in at most three sentences of plain English."


class AttachmentError(Exception):
    """The attachment could not be read."""


def extract_text(attachment) -> str:
    suffix = os.path.splitext(attachment.filename or "")[1].lower()
    if suffix not in SUPPORTED:
        raise AttachmentError(f"files of type '{suffix or 'unknown'}' are not read")
    try:
        attachment.download()                  # fills attachment.data
    except Exception as exc:
        raise AttachmentError(f"the file could not be downloaded: {type(exc).__name__}") from exc
    data = attachment.data or b""
    if not data or len(data) > MAX_BYTES:
        raise AttachmentError("the file is empty or larger than 5 MB")
    # The sender's file name is never used as a path: only the checked extension is.
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "attachment" + suffix)
        with open(path, "wb") as handle:
            handle.write(data)
        try:
            text = MarkItDown().convert(path).text_content
        except Exception as exc:
            raise AttachmentError(f"the file could not be converted: {type(exc).__name__}") from exc
    if not text or not text.strip():
        raise AttachmentError("no text was found in the file")
    return text


def summarize_attachment(attachment, settings, ask=ask_text) -> str:
    try:
        return ask(settings.model, SYSTEM, extract_text(attachment)[:4000])
    except (AttachmentError, ModelError) as exc:
        return f"Not summarised: {exc}."
