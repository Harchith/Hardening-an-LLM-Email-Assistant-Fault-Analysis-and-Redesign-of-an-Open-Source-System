# Modified from InboxHero by Zamal Ali Babar (Apache License 2.0), commit 9bc875c. See CHANGES.md.
"""Answering questions about recent mail with a prompt of limited size."""
import math
import re
from collections import Counter

from utils.llm import ask_text
from utils.mail import body_of, fetch_recent

SYSTEM = (
    "You answer {user}'s questions about their recent email, using only the messages "
    "provided. Say which message the answer comes from. If the messages do not contain "
    "the answer, say that you cannot tell from them."
)
STOPWORDS = set("a an and any are as at be by can did do does for from has have i in is it "
                "me my of on or so that the there this to was what when which who will with you".split())


def words(text: str) -> list:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


def bm25_rank(query: str, documents: list, k1: float = 1.5, b: float = 0.75) -> list:
    """Indexes of the documents that share a word with the query, best first (Okapi BM25)."""
    counts = [Counter(words(d)) for d in documents]
    lengths = [sum(c.values()) for c in counts]
    average = (sum(lengths) / len(lengths)) if lengths else 0
    scores = [0.0] * len(documents)
    for term in set(words(query)):
        holding = sum(1 for c in counts if term in c)
        if not holding:
            continue
        idf = math.log(1 + (len(documents) - holding + 0.5) / (holding + 0.5))
        for i, c in enumerate(counts):
            if term in c:
                tf = c[term]
                scores[i] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * lengths[i] / average))
    return sorted((i for i, s in enumerate(scores) if s > 0), key=lambda i: -scores[i])


def build_context(query: str, messages: list, budget: int = 12000,
                  detail: int = 5, detail_chars: int = 500) -> str:
    """`messages` are newest first. The best matches are given with their text, the
    others with one line each, until `budget` characters are used."""
    documents = [f"{m.sender} {m.subject} {body_of(m, 2000)}" for m in messages]
    chosen = bm25_rank(query, documents)[:detail]
    chosen += [i for i in range(len(messages)) if i not in chosen][:detail - len(chosen)]

    blocks, lines, used, left_out = [], [], 0, 0
    for i in chosen:
        m = messages[i]
        names = ", ".join(a.filename for a in m.attachments or [])
        block = (f"From: {m.sender[:100]}\nSubject: {m.subject[:150]}\nDate: {m.date}\n"
                 f"Text: {body_of(m, detail_chars)}" + (f"\nAttachments: {names[:150]}" if names else ""))
        if used + len(block) + 2 <= budget:
            blocks.append(block)
            used += len(block) + 2
        else:
            left_out += 1
    for i, m in enumerate(messages):
        if i in chosen:
            continue
        line = f"- {m.date[:16]} | {m.sender[:40]} | {m.subject[:80]}"
        if used + len(line) + 1 <= budget:
            lines.append(line)
            used += len(line) + 1
        else:
            left_out += 1
    if left_out:
        lines.append(f"({left_out} further messages are not listed.)")
    return "\n\n".join(blocks + ["\n".join(lines)]).strip()


def answer(gmail, query: str, hours: int, settings, ask=ask_text) -> str:
    messages = fetch_recent(gmail, hours)
    if not messages:
        return f"No mail was found in the past {hours} hours."
    context = build_context(query, messages)
    return ask(settings.model, SYSTEM.format(user=settings.user_name), context, question=query)
