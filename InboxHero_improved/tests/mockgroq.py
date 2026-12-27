# Local stand-in for the Groq chat API: scripted answers, records every request.
import json, re, sys, time, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOG = []                       # request bodies, in order of arrival
SCRIPT = []                    # optional queue of (status, content) used before the rules
DELAY = [0.0]
LOCK = threading.Lock()

def rules(body):
    msgs = body["messages"]; system = msgs[0]["content"]; user = msgs[-1]["content"]
    if "response_format" in body:
        subject = (re.search(r"Subject: (.*)", user) or [None, ""])[1]
        table = (("Project review", (True, 9, "Asks you to confirm a Friday 10 AM presentation and bring the updated report.")),
                 ("maintenance", (False, 8, "The lab server is offline from 11 PM to 1 AM; save your work.")),
                 ("fee receipt", (False, 6, "Fee payment for semester four has been received.")),
                 ("Library book", (False, 7, "The library book issued to you is due tomorrow.")),
                 ("Team lunch", (True, 5, "Asks whether you're free for lunch on Saturday; answer by tonight.")),
                 ("Guest lecture", (False, 4, "Guest lecture on language models, Monday at 2 PM.")),
                 ("offer letter", (True, 10, "Your offer letter is attached; please accept by Monday.")))
        for key, (reply, score, summary) in table:
            if key.lower() in subject.lower():
                return json.dumps({"needs_reply": reply, "importance": score, "summary": summary})
        return json.dumps({"needs_reply": False, "importance": 3, "summary": "A short message."})
    if "draft email replies" in system:
        return "Dear Dr. Nair,\n\nI confirm that I can present on Friday at 10 AM and will bring the updated report.\n\nRegards"
    if "answer" in system and "questions about their recent email" in system:
        return "The project review on Friday and the team lunch both need your confirmation."
    return "A short summary of the document."

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with LOCK:
            LOG.append(body)
            step = SCRIPT.pop(0) if SCRIPT else None
        time.sleep(DELAY[0])
        status, content = step if step else (200, rules(body))
        if status == 200:
            out = {"id": "x", "object": "chat.completion", "created": 0, "model": body["model"],
                   "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
                   "usage": {"prompt_tokens": sum(len(m["content"]) for m in body["messages"]) // 4, "completion_tokens": 30, "total_tokens": 0}}
        else:
            out = {"error": {"message": content, "type": "error"}}
        data = json.dumps(out).encode()
        self.send_response(status); self.send_header("Content-Type", "application/json")
        if status == 429: self.send_header("retry-after", "1")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

def start(port=0):
    server = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server

if __name__ == "__main__":
    start(int(sys.argv[1])); 
    while True: time.sleep(3600)
