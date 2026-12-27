# Stand-in for the Gmail library: invented sample mail only, no network.
from datetime import datetime, timedelta
from dateutil.tz import tzlocal
class Msg:
    def __init__(s, i, subject, sender, body, mins, headers=None):
        s.id, s.thread_id, s.subject, s.sender = f"m{i}", f"t{i}", subject, sender
        s.plain, s.snippet, s.html, s.attachments, s.headers = body, body[:100], None, [], headers or {}
        s.date = (datetime.now(tz=tzlocal()) - timedelta(minutes=mins)).isoformat()
MAIL = [
 ("Project review moved to Friday", "Dr. Meera Nair <meera.nair@example.edu>", "Please confirm whether you can present on Friday at 10 AM. Bring the updated report.", 25),
 ("Server maintenance tonight", "IT Desk <itdesk@example.edu>", "The lab server will be offline from 11 PM to 1 AM. Save your work before then.", 50),
 ("Semester fee receipt", "no-reply@accounts.example.edu", "Your fee payment for semester four has been received.", 80),
 ("Library book due tomorrow", "no-reply@library.example.edu", "The book issued to you is due tomorrow.", 120),
 ("Team lunch on Saturday?", "Rahul <rahul@example.com>", "Are you free for a team lunch on Saturday, {name}? Let me know by tonight.", 160),
 ("Guest lecture schedule", "Events Cell <events@example.edu>", "The guest lecture on language models is at 2 PM on Monday.", 200),
 ("Your job offer letter", "Careers <careers@example.org>", "We are pleased to share your offer letter. Please accept by Monday.", 240),
 ("Weekend sale on laptops", "Gadget Store <news@shop.example>", "Big savings this weekend.", 260, {"List-Unsubscribe": "<mailto:u@shop.example>"}),
]
class Gmail:
    _SCOPES = ()
    def __init__(s, *a, **k): s.service = s
    def get_messages(s, query=None): return [Msg(i, *m) for i, m in enumerate(MAIL, 1)]
    def users(s): return s
    def drafts(s): return s
    def create(s, **k): return s
    def execute(s): return {"id": "draft-1"}
