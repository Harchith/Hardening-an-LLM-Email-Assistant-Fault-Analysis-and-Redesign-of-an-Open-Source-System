"""Requests, time and characters sent for one fetch, against a local stand-in for the model.

    python eval/measure_requests.py new src
    python eval/measure_requests.py original /path/to/original/InboxHero/src   # needs its libraries

"Characters" counts the message text and, for the revised code, the answer schema.
"""
import ast, html, json, os, re, sys, time, types
from datetime import datetime, timedelta
which, SRC = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SRC); sys.path.insert(0, os.path.join(HERE, "..", "tests"))
import mockgroq
server = mockgroq.start()
os.environ.update(GROQ_API_KEY="test-key", GROQ_API_BASE=f"http://127.0.0.1:{server.server_port}",
                  NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
def rules(body):
    system, user = body["messages"][0]["content"], body["messages"][-1]["content"]
    m = re.search(r"Item (\d+)", user); needs = bool(m) and int(m[1]) % 5 == 0
    if "response_format" in body:
        return json.dumps({"needs_reply": needs, "importance": 5, "summary": "A short message about the item."})
    if "requires a reply" in system: return "Yes" if needs else "No"
    if "Score the following" in system: return "5"
    return "A short message about the item."
mockgroq.rules = rules
from dateutil.parser import parse as parse_date
from dateutil.tz import tzlocal, gettz

class Mail:
    def __init__(s, i):
        s.id, s.thread_id, s.subject, s.sender = f"m{i}", f"t{i}", f"Item {i}", "Asha <asha@example.com>"
        s.plain = ("Please see the attached plan and tell me what you think about the dates. " * 11)[:800]
        s.snippet, s.html, s.headers, s.attachments = s.plain[:100], None, {}, []
        s.date = (datetime.now(tz=tzlocal()) - timedelta(minutes=i)).isoformat()
INBOX = []
class Gmail:
    def __init__(s, *a, **k): pass
    def get_messages(s, query=None): return list(INBOX)

if which == "original":
    import pandas as pd
    from langchain.prompts.chat import ChatPromptTemplate
    from langchain_groq import ChatGroq
    class State(dict):
        __getattr__ = dict.__getitem__; __setattr__ = dict.__setitem__
    st = types.SimpleNamespace(session_state=State(email_summaries={}), write=lambda *a, **k: None,
                               error=lambda m: print("ERROR", m))
    tree = ast.parse(open(os.path.join(SRC, "app.py")).read())
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in {"format_date", "summarize_email", "email_prioritizer"}]
    ns = dict(st=st, Gmail=Gmail, ChatGroq=ChatGroq, ChatPromptTemplate=ChatPromptTemplate, json=json, re=re, html=html,
              pd=pd, datetime=datetime, timedelta=timedelta, parse_date=parse_date, tzlocal=tzlocal, gettz=gettz,
              time=time, client_file="x.json")
    exec(compile(ast.Module(body=keep, type_ignores=[]), "app.py", "exec"), ns)
    def fetch():
        ns["email_prioritizer"](24)
else:
    from utils.config import Settings
    from utils.mail import fetch_recent
    from utils.triage import triage
    cache = {}
    def fetch():
        board = triage(fetch_recent(Gmail(), 24), Settings(workers=4), cache)
        assert not board.failed, board.failed[:1]

def schema_chars(body):
    sent = body.get("response_format")
    return len(json.dumps(sent, separators=(",", ":"))) if sent else 0

def measured():
    mockgroq.LOG.clear(); t = time.time(); fetch()
    return {"requests": len(mockgroq.LOG), "seconds": round(time.time() - t, 1),
            "chars": sum(sum(len(m["content"]) for m in body["messages"]) + schema_chars(body)
                         for body in mockgroq.LOG)}

mockgroq.DELAY[0] = 0.5
out = []
for n in (5, 10, 20, 50):
    INBOX[:] = [Mail(i) for i in range(1, n + 1)]
    if which == "original": ns["st"].session_state.email_summaries = {}
    else: cache.clear()
    first = measured(); again = measured()
    out.append({"mails": n, "first": first, "refresh": again})
    print(which, n, first, "| refresh", again, flush=True)
json.dump(out, open(f"requests_{which}.json", "w"), indent=1)
