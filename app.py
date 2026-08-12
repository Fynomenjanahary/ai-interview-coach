import json
import streamlit as st

from utils import extract_text, clean_json
from api import call_llm, get_api_key
from prompts import (
    MAX_QUESTIONS,
    SYSTEM_EVALUATOR,
    prompt_final_report,
    start_interview,
    next_recruiter_turn,
    evaluate_answer,
)

# Page config
st.set_page_config(
    page_title="AI Interview Simulator",
    page_icon=":material/work:",
    layout="centered",
)

st.title(":material/work: AI Interview Simulator")
st.caption("Simulate a personalized interview based on your CV and the job offer.")

# Sidebar — API Key
with st.sidebar:
    st.subheader(":material/key: Groq API Key")
    if "api_key" not in st.session_state:
        st.session_state.api_key = get_api_key()
    st.text_input(
        "GROQ_API_KEY",
        key="api_key",
        type="password",
        placeholder="gsk_...",
        help="Get one free at console.groq.com/keys",
    )

# Session state init
for key, default in {
    "phase": "input",
    "conversation": [],
    "history": [],
    "offre_text": "",
    "cv_text": "",
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


if st.session_state.phase == "input":

    st.subheader("Step 1: Provide your documents")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Job offer**")
        offre_file = st.file_uploader("Upload (PDF or TXT)", type=["pdf", "txt"], key="offre_file")
        offre_text = st.text_area("… or paste the text here", height=200, key="offre_raw")

    with col2:
        st.markdown("**Your CV**")
        cv_file = st.file_uploader("Upload (PDF or TXT)", type=["pdf", "txt"], key="cv_file")
        cv_text = st.text_area("… or paste the text here", height=200, key="cv_raw")

    if st.button("Start the interview", type="primary", use_container_width=True):
        final_offre = extract_text(offre_file) if offre_file else offre_text.strip()
        final_cv    = extract_text(cv_file)    if cv_file    else cv_text.strip()

        if not final_offre or not final_cv:
            st.error("Please provide the job offer and the CV before continuing.")
        else:
            with st.spinner("The recruiter is getting the interview ready…"):
                try:
                    opening = start_interview(final_offre, final_cv)
                    st.session_state.offre_text  = final_offre
                    st.session_state.cv_text     = final_cv
                    st.session_state.conversation = [{"role": "recruteur", "content": opening}]
                    st.session_state.history      = []
                    st.session_state.phase        = "interview"
                    st.rerun()
                except Exception as e:
                    st.error(f"API error: {e}")


elif st.session_state.phase == "interview":

    answered = len(st.session_state.history)
    st.progress(
        answered / MAX_QUESTIONS,
        text=f"Exchange {answered + 1} of {MAX_QUESTIONS}",
    )

    for msg in st.session_state.conversation:
        role   = "assistant" if msg["role"] == "recruteur" else "user"
        avatar = ":material/person_search:" if msg["role"] == "recruteur" else ":material/account_circle:"
        with st.chat_message(role, avatar=avatar):
            st.markdown(msg["content"])

    if answered >= MAX_QUESTIONS:
        st.session_state.phase = "report"
        st.rerun()

    if user_answer := st.chat_input("Write your answer…"):
        last_recruiter = next(
            (m["content"] for m in reversed(st.session_state.conversation) if m["role"] == "recruteur"),
            "",
        )
        st.session_state.conversation.append({"role": "candidat", "content": user_answer})

        with st.spinner("The recruiter is thinking…"):
            try:
                evaluation = evaluate_answer(last_recruiter, user_answer, st.session_state.get("offre_text", ""))
                st.session_state.history.append({
                    "question": last_recruiter,
                    "answer":   user_answer,
                    "eval":     evaluation,
                })

                if len(st.session_state.history) < MAX_QUESTIONS:
                    next_msg = next_recruiter_turn(
                        st.session_state.offre_text,
                        st.session_state.cv_text,
                        st.session_state.conversation,
                        len(st.session_state.history) + 1,
                    )
                    st.session_state.conversation.append({"role": "recruteur", "content": next_msg})
                else:
                    st.session_state.phase = "report"
            except Exception as e:
                st.session_state.conversation.pop()
                st.error(f"Error: {e}")

        st.rerun()


elif st.session_state.phase == "report":

    st.subheader("Interview Final Report")

    with st.spinner("Finalizing the report…"):
        try:
            raw_report = call_llm(SYSTEM_EVALUATOR, prompt_final_report(st.session_state.history))
            report = json.loads(clean_json(raw_report))
        except Exception as e:
            st.error(f"JSON parse error: {e}")
            st.code(raw_report)
            report = None

    if report:
        note   = report.get("note_globale", 0)
        niveau = report.get("niveau", "")

        col1, col2 = st.columns([1, 2])
        with col1:
            st.metric("Global score", f"{note}/100", delta=niveau)
            st.markdown(f"## {note}/100")
        with col2:
            st.markdown(f"### Estimated level: **{niveau}**")
            st.progress(note / 100)

        st.divider()

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("### Strong points")
            for pt in report.get("points_forts", []):
                st.markdown(f"- {pt}")
        with col_b:
            st.markdown("### Improvement areas")
            for ax in report.get("axes_amelioration", []):
                st.markdown(f"- {ax}")

        st.divider()
        st.markdown("### Final advice")
        st.info(report.get("conseil_final", ""))

        with st.expander("Interview transcript"):
            for i, item in enumerate(st.session_state.history):
                ev = item["eval"]
                st.markdown(f"**Exchange {i+1} — Recruiter:**")
                st.markdown(item["question"])
                st.markdown(f"*Your answer:* {item['answer']}")
                st.markdown(f"**Score: {ev.get('note', '?')}/10**")
                if ev.get("meilleure_reponse"):
                    st.markdown(f"*Suggestion:* {ev['meilleure_reponse']}")
                st.divider()
    else:
        st.error("Error generating the report.")

    if st.button("Restart the interview", use_container_width=True):
        for key in ["phase", "conversation", "history", "offre_text", "cv_text"]:
            del st.session_state[key]
        st.rerun()
