"""The nine integration checks in a real browser, with invented mail and a stand-in model.

    pip install playwright && playwright install chromium
    python eval/browser_check.py

The app runs from a temporary copy, so nothing is written into the project.
No Gmail account or API key is used. Screenshots are kept in the folder printed at the end.
"""
import json, os, shutil, socket, subprocess, sys, tempfile, time, urllib.request
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import mockgroq

out = tempfile.mkdtemp(prefix="inboxhero-check-")
run = os.path.join(out, "run")
for part in ("src", "assets", ".streamlit"):
    if os.path.isdir(os.path.join(ROOT, part)):
        shutil.copytree(os.path.join(ROOT, part), os.path.join(run, part),
                        ignore=shutil.ignore_patterns("__pycache__"))
model = mockgroq.start()
with socket.socket() as s:
    s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
env = dict(os.environ, GROQ_API_KEY="test-key", GROQ_API_BASE=f"http://127.0.0.1:{model.server_port}",
           NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost",
           PYTHONPATH=os.path.join(HERE, "stubs"), PYTHONDONTWRITEBYTECODE="1")
app = subprocess.Popen([os.environ.get("APP_PYTHON", sys.executable), "-m", "streamlit", "run", "src/app.py",
                        "--server.headless", "true", "--server.port", str(port),
                        "--browser.gatherUsageStats", "false"],
                       cwd=run, env=env, stdout=open(f"{out}/app.log", "w"), stderr=subprocess.STDOUT)
for _ in range(120):
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=1); break
    except OSError:
        time.sleep(0.5)
open(f"{out}/bad.json", "w").write('{"hello": 1}')
open(f"{out}/good.json", "w").write('{"installed": {"client_id": "sample"}}')
results = []
def check(tid, ok, note): results.append((tid, "Pass" if ok else "Fail", note)); print(tid, results[-1][1], "|", note, flush=True)
try:
  with sync_playwright() as p:
      b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 900})
      pg.goto(f"http://localhost:{port}"); pg.get_by_text("client secret JSON file to begin").wait_for(timeout=90000)
      check("IT-01", True, "upload form shown")
      pg.locator("input[type=file]").set_input_files(f"{out}/bad.json"); time.sleep(2); pg.get_by_role("button", name="Submit Credentials").click(); time.sleep(3)
      check("IT-02", pg.get_by_text("Invalid client secret file format").count() == 1, "wrong file rejected")
      pg.reload(); pg.get_by_text("client secret JSON file to begin").wait_for(timeout=60000); time.sleep(2)
      pg.locator("input[type=file]").set_input_files(f"{out}/good.json"); time.sleep(2); pg.get_by_role("button", name="Submit Credentials").click()
      pg.get_by_role("button", name="Fetch Emails").wait_for(timeout=30000); time.sleep(2)
      check("IT-03", True, "home page opened")
      pg.get_by_test_id("stSelectbox").click(); time.sleep(1.5); n = pg.get_by_role("option").count()
      check("IT-04", n == 7, f"{n} choices"); pg.keyboard.press("Escape"); time.sleep(1)
      pg.get_by_role("button", name="Fetch Emails").click(); pg.get_by_text("Needs a reply").wait_for(timeout=60000); time.sleep(4)
      check("IT-05", pg.get_by_text("Most important of the rest").count() == 1, "reply list and important list shown")
      print("apostrophe shown correctly:", "Asks whether you're free" in pg.locator("body").inner_text())
      pg.screenshot(path=f"{out}/new_inbox.png")
      for label in ("Other messages", "Possibly promotional"):
          pg.get_by_text(label).click(); time.sleep(1.5)
      body = pg.locator("body").inner_text()
      subjects = ["Project review moved to Friday", "Server maintenance tonight", "Semester fee receipt", "Library book due tomorrow",
                  "Team lunch on Saturday?", "Guest lecture schedule", "Your job offer letter", "Weekend sale on laptops"]
      missing = [s for s in subjects if s not in body]
      check("IT-06", not missing, f"{len(subjects) - len(missing)} of {len(subjects)} messages visible")
      pg.screenshot(path=f"{out}/new_inbox_full.png", full_page=True)
      pg.get_by_role("button", name="Draft reply").first.click(); pg.get_by_text("Draft saved in Gmail").wait_for(timeout=30000); time.sleep(2)
      check("IT-07", True, "draft saved message shown")
      pg.get_by_text("Read the draft").click(); time.sleep(1.5); pg.screenshot(path=f"{out}/new_draft.png")
      pg.get_by_text("Chat", exact=True).click(); time.sleep(3)
      box = pg.get_by_label("Ask about your recent mail"); box.fill("Which mails need my confirmation?"); box.press("Enter"); time.sleep(1.5)
      pg.get_by_role("button", name="Send Query").click(); pg.get_by_text("InboxHero: The project review").wait_for(timeout=30000); time.sleep(2)
      check("IT-08", True, "question and answer added"); pg.screenshot(path=f"{out}/new_chat.png")
      attack = '<h1 style="color:red">BIG</h1> ![x](http://example.invalid/leak) [link](http://example.invalid) $x^2$'
      box.fill(attack); box.press("Enter"); time.sleep(1.5); pg.get_by_role("button", name="Send Query").click(); time.sleep(6)
      main = pg.get_by_test_id("stMain")
      plain = main.get_by_text("You: <h1", exact=False).count() >= 1
      injected = main.locator("h1:has-text('BIG')").count() + main.locator("img[src*='example.invalid']").count() + main.locator("a[href*='example.invalid']").count()
      check("IT-09", plain and injected == 0, f"typed markup shown as text: {plain}; elements created: {injected}")
      pg.screenshot(path=f"{out}/new_markup.png")
      b.close()
finally:
    app.terminate(); app.wait(timeout=20)
    json.dump(results, open(f"{out}/results.json", "w"), indent=1)
passed = sum(r[1] == "Pass" for r in results)
print(f"{passed} of 9 checks passed. Screenshots and log: {out}")
sys.exit(0 if passed == 9 else 1)
