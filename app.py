"""Streamlit view. Chat history is for display only and never enters the prompt."""
import base64
import html

import streamlit as st

from src.config import CSV, FALLBACK, MIN_SCORE, PROVIDER, ROOT
from src.data_loader import load_records

st.set_page_config(page_title="CampusIQ · University FAQ", page_icon="🎓", layout="wide")
ASSETS = ROOT / "assets"
st.markdown(f"<style>{(ASSETS / 'styles.css').read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True)

ICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" width="40" height="40" fill="none">
<rect width="40" height="40" rx="12" fill="#155D52"/>
<path d="M5 17 20 10 35 17 20 24Z" fill="#fff8e3"/>
<path d="M11 22v5q9 7 18 0v-5l-9 4z" fill="#fff8e3"/>
<path d="M33 18v9" stroke="#ffc671" stroke-width="2"/>
<circle cx="33" cy="28" r="2" fill="#ffc671"/></svg>"""
LOGO = '<img alt="" src="data:image/svg+xml;base64,' + base64.b64encode(ICON.encode()).decode() + '">'
SUGGESTIONS = [
    ("Where is the exam schedule posted?", "calendar_month"),
    ("How early should I book a campus tour?", "account_balance"),
    ("Where can I get help writing an essay?", "edit_note"),
    ("How much do SMUSA tutors charge per hour?", "school"),
]


@st.cache_resource(show_spinner=False)
def get_bot(csv_mtime):
    from src.chatbot import Chatbot

    return Chatbot()


def reset():
    st.session_state.history = []
    st.session_state.pop("pending", None)


def submit(question):
    if question and question.strip():
        st.session_state.pending = question.strip()


def render_exchange(question, reply):
    st.html(f'<div class="user-question">{html.escape(question)}</div>')
    st.html(f'<div class="byline">{LOGO} CampusIQ</div>')
    st.html(f'<div class="reply">{html.escape(reply.text)}</div>')
    for hit in reply.sources:
        label = f"Source · FAQ {hit.record.id:03d}   /   {hit.score:.3f} similarity"
        with st.expander(label, icon=":material/menu_book:"):
            st.html(f'<div class="source"><b>{html.escape(hit.record.question)}</b>'
                    f'<p>{html.escape(hit.record.answer)}</p></div>')
            st.caption("faq_data_cleaned.csv  ·  Similarity measures relevance to your question.")
    if reply.text == FALLBACK:
        st.caption("Try a specific question about student services, classes or campus life.")
    with st.expander("How the answer was found", icon=":material/account_tree:"):
        if not reply.candidates:
            st.write("This question did not identify a public FAQ topic. Search and generation were skipped.")
            return
        st.write("MiniLM converted your question into 384 numbers. FAISS compared that vector "
                 "with the saved FAQ vectors and ranked the closest records.")
        for hit in reply.candidates:
            stage = "Sent to model" if hit.record.id in reply.context_ids else "Filtered out"
            st.html(f'<div class="rank"><b>FAQ {hit.record.id:03d}</b>'
                    f'<span>{html.escape(hit.record.question)}</span>'
                    f'<b>{hit.score:.3f}</b><small>{stage}</small></div>')
        st.caption(f"Minimum similarity {MIN_SCORE:.2f}. Candidates must also be within 0.12 "
                   "of the best match and pass a check for the requested detail.")
        if reply.sources:
            st.write("The model generated an extract. CampusIQ checked that the complete "
                     "sentences appear together in the cited FAQ.")
        elif reply.used_model:
            st.write("The model returned no verifiable answer, so CampusIQ declined to answer.")
        else:
            st.write("No records passed the checks. CampusIQ skipped the language model.")


def welcome():
    image = base64.b64encode((ASSETS / "campus.svg").read_bytes()).decode("ascii")
    st.html(f"""<section class="hero">
    <img alt="" src="data:image/svg+xml;base64,{image}">
    <div><div class="eyebrow">SAINT MARY'S UNIVERSITY</div>
    <h1>Ask CampusIQ</h1>
    <p>Find answers about your studies and campus life, straight from the university FAQ.</p></div>
    </section>""")
    st.html('<div class="suggest-title">Try a question</div>')
    with st.container(key="suggestions"):
        for row in (0, 2):
            for i, col in enumerate(st.columns(2)):
                question, icon = SUGGESTIONS[row + i]
                col.button(question, icon=f":material/{icon}:", use_container_width=True,
                           on_click=submit, args=(question,))
    st.html('<div class="footnote">Each answer includes the FAQ it came from. '
            'If a detail is missing, CampusIQ will say so.</div>')


if "history" not in st.session_state:
    reset()

mode = "Local model" if PROVIDER == "local" else "Groq cloud"
count = len(load_records())
with st.container(key="navigation"):
    left, right = st.columns([3, 1], vertical_alignment="center")
    left.html(f'<div class="brand">{LOGO}<span>CampusIQ</span>'
              f'<small><i></i>{mode} &nbsp; / &nbsp; {count} FAQs</small></div>')
    right.button("New chat", icon=":material/add:", on_click=reset, key="clear")

prompt = st.chat_input("Ask a university question...", max_chars=500)
if prompt:
    submit(prompt)
pending = st.session_state.pop("pending", None)
if not st.session_state.history and not pending:
    welcome()
else:
    st.html('<div class="thread-label">SAINT MARY’S UNIVERSITY &nbsp; / &nbsp; FAQ ASSISTANT</div>')
    for previous, reply in st.session_state.history:
        render_exchange(previous, reply)

if pending:
    placeholder = st.empty()
    placeholder.html(f'<div class="user-question">{html.escape(pending)}</div>')
    try:
        with st.spinner("Checking the FAQ and preparing an answer…"):
            bot = get_bot(CSV.stat().st_mtime_ns)
            result = bot.ask(pending)
    except Exception as error:
        st.error("The model could not complete this request. Check the model download or "
                 "provider settings and retry. This is a service error, not a missing FAQ.")
        st.caption(f"Diagnostic: {type(error).__name__}")
        if st.button("Retry", on_click=submit, args=(pending,)):
            st.rerun()
    else:
        placeholder.empty()
        st.session_state.history.append((pending, result))
        render_exchange(pending, result)
