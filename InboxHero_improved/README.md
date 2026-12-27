# InboxHero, improved version

An email triage assistant for Gmail: it finds messages that need a reply, ranks the
rest, summarises them, drafts replies and answers questions about recent mail.

Based on [InboxHero](https://github.com/zamalali/InboxHero) by Zamal Ali Babar
(Apache License 2.0). See `CHANGES.md` for what is different.

## Run it

1. Install Python 3.11, 3.12 or 3.13, then in this folder:
   `python -m venv venv`, activate it, and `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and put your own Groq API key in it.
3. In Google Cloud, enable the Gmail API and download an OAuth client secret
   (type "Desktop app"). Add yourself as a test user.
4. `streamlit run src/app.py`, upload the client secret and approve access.

The consent window opens on the computer that runs the app, so run it locally.
On a free Groq account, set `INBOXHERO_WORKERS=1` to stay within the rate limits.

## Test it

No Gmail account or key is needed, except for the last command.

    pip install -r requirements-dev.txt
    pytest tests                                   # unit and request tests
    python eval/browser_check.py                   # nine checks in a real browser (see the file)
    python eval/measure_requests.py new src        # requests, time and characters per fetch
    python eval/evaluate_corpus.py package/data    # public mail corpus (download steps in the file)
    python eval/evaluate_model.py                  # model accuracy; needs your Groq key

## Limits

* The tests use stand-ins for Gmail and Groq. Check it on a test mailbox before relying on it.
* A message can still try to mislead the model. The boundary and the checks limit this; they do not prevent it.
* For very large periods the chat lists only as many messages as fit its size limit.
