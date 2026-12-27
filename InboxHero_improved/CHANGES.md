# Changes from the original InboxHero (commit 9bc875c)

| Area | Original | This version |
|---|---|---|
| Model | `mixtral-8x7b-32768`, fixed in four files (withdrawn by Groq) | `INBOXHERO_MODEL`, default `openai/gpt-oss-20b` |
| Model requests | Separate reply, score and summary requests, one at a time, 1 s pause | One structured request per message, four at a time |
| Model answers | Free text parsed with string matching | Strict JSON schema, checked, asked again once, then shown as "could not be assessed" |
| Repeat fetch | Judged again; summaries cached by list position | Cached by Gmail message id |
| Marketing filter | Any of five words anywhere removes the message | Needs a bulk-mail header or sender too; listed, not removed |
| Chat | All mail in the prompt; crashed on `{}` in mail; fixed 24 hours | Best matches in detail, size limit, chosen time period |
| Mail in prompts | Mixed with instructions | Separate, inside a random boundary |
| Display | Mail and typed text rendered as HTML | Shown as plain text |
| Drafts | Failure still shown as success; new conversation | Failure shown; saved in the same conversation; readable in the app |
| Attachments | Saved under the sender's file name; DOCX not readable | Temporary file; DOCX, PDF, PPTX, XLSX readable; 5 MB limit |
| Google access | Modify mail and settings; token in a shared file | Read and draft only; nothing kept on disk |
| Personal details | Author's name in prompts, German time zone | Settings in `.env` |
| Install | Fails on Python 3.11 to 3.13 (tested December 2026) | Installs and starts on 3.11, 3.12 and 3.13 |
