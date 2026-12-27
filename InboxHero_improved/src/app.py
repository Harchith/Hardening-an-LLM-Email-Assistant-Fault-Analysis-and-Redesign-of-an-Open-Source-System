# Modified from InboxHero by Zamal Ali Babar (Apache License 2.0), commit 9bc875c. See CHANGES.md.
"""InboxHero: the web interface. Run with `streamlit run src/app.py`."""
import html
import json

import streamlit as st
from dateutil.parser import parse as parse_date

from utils import tool
from utils.attachment import summarize_attachment
from utils.config import load_settings
from utils.mail import connect, fetch_recent
from utils.triage import triage
from utils.utils import DraftError, generate_and_save_draft

HOURS = {"1 Hour": 1, "6 Hours": 6, "12 Hours": 12, "24 Hours": 24,
         "3 Days": 72, "1 Week": 168, "2 Weeks": 336}

st.set_page_config(page_title="InboxHero", page_icon="✉️", layout="wide")
settings = load_settings()
state = st.session_state
for name, start in {"secret": None, "gmail": None, "cache": {}, "board": None,
                    "found": 0, "drafts": {}, "files": {}, "chat": []}.items():
    state.setdefault(name, start)


def show(text):
    """Show text that came from mail or from the model as plain text only:
    no HTML, links, images or formatting can be injected through it."""
    safe = html.escape(str(text)).replace("$", "&#36;").replace("\r", "").replace("\n", "<br>")
    st.markdown(f"<div style='margin-bottom:0.4rem'>{safe}</div>", unsafe_allow_html=True)


def local_date(value):
    try:
        return parse_date(value).astimezone(settings.tz).strftime("%Y-%m-%d %I:%M %p")
    except (ValueError, TypeError, OverflowError):
        return value


def gmail():
    if state.gmail is None:
        state.gmail = connect(state.secret)
    return state.gmail


def draft_button(message):
    if message.id in state.drafts:
        st.success("Draft saved in Gmail")
        with st.expander("Read the draft"):
            show(state.drafts[message.id])
    elif st.button("Draft reply", key=f"draft-{message.id}"):
        try:
            with st.spinner("Writing the draft..."):
                text, _ = generate_and_save_draft(gmail(), message, settings)
        except DraftError as exc:
            st.error(str(exc))
        else:
            state.drafts[message.id] = text
            st.rerun()


def row(message, answer, can_reply=False, read_files=True):
    with st.container(border=True):
        left, middle, right, action = st.columns([4, 6, 3, 2])
        with left:
            show(message.sender)
            show(message.subject)
        with middle:
            show(answer["summary"])
            for index, attachment in enumerate((message.attachments or []) if read_files else []):
                key = (message.id, index)
                if key not in state.files:
                    state.files[key] = summarize_attachment(attachment, settings)
                show(f"Attachment {attachment.filename}: {state.files[key]}")
        with right:
            show(local_date(message.date))
            show(f"Importance {answer['importance']}/10")
        with action:
            if can_reply:
                draft_button(message)


def upload_screen():
    st.title("InboxHero ✉️")
    st.write("Upload your Gmail client secret JSON file to begin.")
    uploaded = st.file_uploader("Gmail client secret (JSON)", type=["json"])
    if st.button("Submit Credentials"):
        if not uploaded:
            st.error("Please choose your client secret file first.")
            return
        try:
            data = json.load(uploaded)
        except ValueError:
            st.error("That file is not valid JSON.")
            return
        if isinstance(data, dict) and ("installed" in data or "web" in data):
            state.secret = data
            st.rerun()
        st.error("Invalid client secret file format.")


def inbox_view(hours):
    if st.button("Fetch Emails"):
        state.board = None
        try:
            with st.spinner("Reading and sorting your mail..."):
                messages = fetch_recent(gmail(), hours)
                state.board = triage(messages, settings, state.cache)
                state.found = len(messages)
        except Exception as exc:
            st.error(f"Mail could not be fetched: {exc}")
    board = state.board
    if board is None:
        return
    st.caption(f"{state.found} messages found in the chosen period.")
    if board.failed:
        st.warning(f"{len(board.failed)} message(s) could not be assessed. They are listed at the end.")

    st.subheader("Needs a reply")
    for message, answer in board.reply:
        row(message, answer, can_reply=True)
    if not board.reply:
        st.write("Nothing is waiting for a reply.")
    st.subheader("Most important of the rest")
    for message, answer in board.important:
        row(message, answer)
    if not board.important:
        st.write("No other messages.")

    with st.expander(f"Other messages ({len(board.others)})"):
        for message, answer in board.others:
            row(message, answer, read_files=False)
    with st.expander(f"Possibly promotional ({len(board.promotional)})"):
        for message in board.promotional:
            show(f"{local_date(message.date)} | {message.sender} | {message.subject}")
    if board.failed:
        with st.expander(f"Could not be assessed ({len(board.failed)})", expanded=True):
            for message, reason in board.failed:
                show(f"{message.sender} | {message.subject} | {reason}")


def chat_view(hours):
    question = st.text_input("Ask about your recent mail")
    if st.button("Send Query") and question.strip():
        try:
            with st.spinner("Looking through your mail..."):
                reply = tool.answer(gmail(), question, hours, settings)
        except Exception as exc:
            st.error(f"The question could not be answered: {exc}")
        else:
            state.chat.append((question, reply))
    for asked, reply in state.chat:
        show(f"You: {asked}")
        show(f"InboxHero: {reply}")


if state.secret is None:
    upload_screen()
    st.stop()

view = st.sidebar.radio("View", ["Inbox", "Chat"])
hours = HOURS[st.sidebar.selectbox("Select timeframe", list(HOURS), index=3)]
st.sidebar.caption(f"Model: {settings.model}")
st.title("InboxHero ✉️")
(inbox_view if view == "Inbox" else chat_view)(hours)
