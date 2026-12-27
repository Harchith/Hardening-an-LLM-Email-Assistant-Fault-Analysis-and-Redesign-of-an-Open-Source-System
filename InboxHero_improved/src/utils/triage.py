"""Judge each message once: does it need a reply, how important is it, what does it say."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from utils.llm import ModelError, ask_json
from utils.mail import body_of, is_no_reply, looks_promotional

SCHEMA = {
    "type": "object",
    "properties": {
        "needs_reply": {"type": "boolean"},
        "importance": {"type": "integer"},
        "summary": {"type": "string"},
    },
    "required": ["needs_reply", "importance", "summary"],
    "additionalProperties": False,
}

SYSTEM = (
    "You help {user} sort email. For the single message provided give: "
    "needs_reply - true only if the sender expects an answer from {user}; "
    "importance - a whole number from 1 (can be ignored) to 10 (must act today); "
    "summary - at most two short sentences in English."
)


def validate(data: dict) -> dict:
    needs_reply, score, summary = data["needs_reply"], data["importance"], data["summary"]
    if not isinstance(needs_reply, bool):
        raise ValueError("needs_reply is not true or false")
    if type(score) is not int or not 1 <= score <= 10:
        raise ValueError("importance is not a whole number from 1 to 10")
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("summary is empty")
    return {"needs_reply": needs_reply, "importance": score,
            "summary": " ".join(summary.split())[:400]}


@dataclass
class Board:
    """What the home screen shows. Every fetched message is in exactly one list
    or counted in `others`."""
    reply: list = field(default_factory=list)        # (message, answer)
    important: list = field(default_factory=list)    # (message, answer)
    others: list = field(default_factory=list)       # (message, answer)
    promotional: list = field(default_factory=list)  # message
    failed: list = field(default_factory=list)       # (message, reason)


def judge(message, settings, ask=ask_json) -> dict:
    names = ", ".join(a.filename for a in message.attachments or [])
    text = (f"From: {message.sender}\nSubject: {message.subject}\nDate: {message.date}\n"
            f"Attachments: {names or 'none'}\nBody: {body_of(message, settings.body_chars)}")
    answer = ask(settings.model, SYSTEM.format(user=settings.user_name), text, SCHEMA, validate)
    if is_no_reply(message.sender):
        answer["needs_reply"] = False
    return answer


def triage(messages, settings, cache: dict, ask=ask_json, top_n: int = 5) -> Board:
    """`cache` maps a Gmail message id to its answer, so a message is judged once."""
    board = Board()
    candidates = []
    for message in messages:
        (board.promotional if looks_promotional(message) else candidates).append(message)

    def attempt(message):
        try:
            return message.id, judge(message, settings, ask), None
        except ModelError as exc:
            return message.id, None, str(exc)

    new = [m for m in candidates if m.id not in cache]
    errors = {}
    with ThreadPoolExecutor(max_workers=settings.workers) as pool:
        for message_id, answer, error in pool.map(attempt, new):
            if error:
                errors[message_id] = error
            else:
                cache[message_id] = answer

    rest = []
    for message in candidates:
        if message.id in errors:
            board.failed.append((message, errors[message.id]))
        elif cache[message.id]["needs_reply"]:
            board.reply.append((message, cache[message.id]))
        else:
            rest.append((message, cache[message.id]))
    board.reply.sort(key=lambda pair: -pair[1]["importance"])
    rest.sort(key=lambda pair: -pair[1]["importance"])
    board.important, board.others = rest[:top_n], rest[top_n:]
    return board
