import os
import sys
from datetime import datetime, timedelta

import pytest
from dateutil.tz import tzlocal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

from utils.config import Settings  # noqa: E402


class Mail:
    _next = 0

    def __init__(self, subject, sender="Asha <asha@example.com>", body="Please see the note.",
                 age_h=1, attachments=None, headers=None):
        Mail._next += 1
        self.id, self.thread_id = f"m{Mail._next}", f"t{Mail._next}"
        self.subject, self.sender, self.plain, self.snippet, self.html = subject, sender, body, body[:100], None
        self.date = (datetime.now(tz=tzlocal()) - timedelta(hours=age_h)).isoformat()
        self.attachments, self.headers = attachments or [], headers or {}


class FakeGmail:
    def __init__(self, mails=(), fail_draft=False):
        self.mails, self.fail_draft, self.created, self.sent = list(mails), fail_draft, [], []
        self.service = self

    def get_messages(self, query=None):
        return list(self.mails)

    def users(self):
        return self

    drafts = users

    def create(self, userId, body):
        self.created.append(body)
        return self

    def execute(self):
        if self.fail_draft:
            raise RuntimeError("HTTP 403")
        return {"id": "d1"}


class Att:
    def __init__(self, filename, content):
        self.filename, self._content, self.data = filename, content, None

    def download(self):
        self.data = self._content


@pytest.fixture
def settings():
    return Settings(workers=2)
