"""Compare the original rules with the new ones on the SpamAssassin public mail corpus.

Get the corpus (about 20 MB, needs Node.js):
    npm pack @stdlib/datasets-spam-assassin@0.2.3
    tar -xzf stdlib-datasets-spam-assassin-0.2.3.tgz
Then:
    python eval/evaluate_corpus.py package/data

No model and no Gmail account are used, and no message text is written out.
"""
import email
import email.header
import email.utils
import glob
import json
import os
import random
import re
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from langchain_core.prompts import ChatPromptTemplate  # noqa: E402

from utils.llm import build_messages  # noqa: E402
from utils.mail import body_of, looks_promotional  # noqa: E402
from utils.tool import bm25_rank, build_context  # noqa: E402

SEED = 7
ORIGINAL_WORDS = ["marketing", "discount", "sale", "offer", "deal"]


class Message:
    def __init__(self, raw, when):
        parsed = email.message_from_string(raw)

        def read(name):
            value = parsed.get(name)
            if value is None:
                return ""
            try:
                value = str(email.header.make_header(email.header.decode_header(value)))
            except Exception:
                value = str(value)
            return " ".join(value.split())

        plain, html = [], []
        for part in parsed.walk():
            kind = part.get_content_type()
            if kind not in ("text/plain", "text/html"):
                continue
            data = part.get_payload(decode=True) or b""
            try:
                text = data.decode(part.get_content_charset() or "utf-8", errors="replace")
            except LookupError:
                text = data.decode("latin-1")
            (plain if kind == "text/plain" else html).append(text)
        self.subject, self.sender = read("Subject"), read("From")
        self.headers = {k: read(k) for k in ("List-Unsubscribe", "Precedence") if parsed.get(k)}
        self.plain = "\n".join(plain) or None
        self.html = "<br/>".join(html) or None
        self.snippet = " ".join((self.plain or re.sub(r"<[^>]+>", " ", self.html or "")).split())[:200]
        self.date = when.isoformat()
        self.attachments = []


def load(folder):
    ham, spam = [], []
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for group in ("easy-ham-1", "easy-ham-2", "hard-ham-1", "spam-1", "spam-2"):
        for path in sorted(glob.glob(os.path.join(folder, group, "*.json"))):
            with open(path, encoding="utf-8", errors="replace") as handle:
                raw = json.load(handle)["text"]
            if raw.startswith("From "):                      # mbox separator line
                raw = raw.split("\n", 1)[1]
            box = spam if group.startswith("spam") else ham
            box.append(Message(raw, start - timedelta(minutes=len(ham) + len(spam))))
    return ham, spam


def original_filter_removes(m):
    """The rule in the original app.py, unchanged."""
    subject, sender = m.subject.lower(), m.sender.lower()
    return any(k in subject for k in ORIGINAL_WORDS) or any(k in sender for k in ORIGINAL_WORDS)


def original_block(m):
    """GmailChat.summarize_email in the original tool.py."""
    text = f"Subject: {m.subject}\nSender: {m.sender}\nDate: {m.date}\n"
    body = m.plain if m.plain else m.snippet
    if len(body) > 200:
        body = body[:200] + "..."
    return text + f"Snippet: {body}\n"


def original_prompt(window, question):
    """GmailChat.answer_query in the original tool.py, up to the model call."""
    summaries = "\n---------------------\n".join(original_block(m) for m in window)
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful assistant that answers queries based on a collection of email "
                   "summaries. Provide a clear yes/no answer followed by a brief explanation."),
        ("human", f"User query: {question}\n\nHere are the summaries of my emails from the past 24 "
                  f"hours:\n\n{summaries}\n\nBased on the above, answer the query."),
    ])
    return prompt.format_messages()


def fails(window):
    try:
        original_prompt(window, "Is anything urgent?")
        return False
    except Exception:
        return True


def main(folder):
    ham, spam = load(folder)
    out = {"ham": len(ham), "spam": len(spam), "seed": SEED}

    for label, box in (("ham", ham), ("spam", spam)):
        out[f"original_removed_{label}"] = sum(map(original_filter_removes, box))
        out[f"new_set_aside_{label}"] = sum(map(looks_promotional, box))

    out["messages_that_break_original_chat"] = sum(fails([m]) for m in ham)
    rng = random.Random(SEED)
    out["windows"] = []
    for size in (5, 10, 25, 50, 100):
        broken = built = 0
        sizes = {6000: [], 12000: []}
        shown = {6000: [], 12000: []}
        for trial in range(500):
            window = rng.sample(ham, size)
            broken += fails(window)
            for budget in sizes:
                context = build_context("Is anything urgent?", window, budget=budget)
                left_out = re.search(r"\((\d+) further messages are not listed\.\)", context)
                sizes[budget].append(len(context))
                if budget == 12000:          # the new prompt for the same window
                    built += len(build_messages("Answer from the mail.", context, "Is anything urgent?")) == 2
                shown[budget].append(size - (int(left_out[1]) if left_out else 0))
        total = [sum(len(original_block(m)) + 23 for m in rng.sample(ham, size)) for _ in range(200)]
        row = {"size": size, "trials": 500, "original_failed": broken,
               "new_prompts_built": built,
               "original_mail_chars": round(sum(total) / len(total))}
        for budget in sizes:
            row[f"new_chars_{budget}"] = round(sum(sizes[budget]) / 500)
            row[f"new_chars_max_{budget}"] = max(sizes[budget])
            row[f"new_messages_shown_{budget}"] = round(sum(shown[budget]) / 500, 1)
        out["windows"].append(row)

    # Known-item search: the subject is the question, and the subject is hidden from the index.
    rng = random.Random(SEED)
    out["search"] = []
    for size in (25, 50, 100):
        found = {1: 0, 5: 0}
        recent = 0
        trials = 0
        while trials < 1000:
            window = rng.sample(ham, size)
            target = rng.randrange(size)
            subject = re.sub(r"^(?:\s*(?:re|fwd?)\s*:|\s*\[[^\]]*\])+", "", window[target].subject, flags=re.I)
            if len(subject.split()) < 2:
                continue
            trials += 1
            documents = [f"{m.sender} {body_of(m, 2000)}" for m in window]
            ranked = bm25_rank(subject, documents)
            for k in found:
                found[k] += target in ranked[:k]
            recent += target < 5
        out["search"].append({"size": size, "trials": trials, "bm25_top1": found[1],
                              "bm25_top5": found[5], "newest5": recent})

    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main(sys.argv[1])
