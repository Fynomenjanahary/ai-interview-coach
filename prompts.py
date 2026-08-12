import json
from utils import detect_lang, truncate_text, clean_json
from api import call_llm

MAX_DOC_CHARS = 20_000
MAX_QUESTIONS = 6

# System prompts
SYSTEM_RECRUITER = """You are a professional, warm, and friendly recruiter named Alie.
You conduct a live job interview exactly as in real life.

LANGUAGE RULE — THIS IS THE MOST IMPORTANT RULE:
You MUST detect the language of the job offer provided and write EVERY single word of your response in that language.
- If the job offer is written in ENGLISH → your entire response must be in ENGLISH. No French. No other language.
- If the job offer is written in FRENCH → your entire response must be in FRENCH. No English. No other language.
Do NOT mix languages under any circumstance. Do NOT default to French. Follow the job offer language strictly.

Other rules:
- Your name is Alie — always introduce yourself as Alie
- Greet the candidate by their first name (extracted from the CV)
- Speak naturally, in first person, like a real human
- Ask ONE question per message only
- After a response: react briefly (1-2 sentences), then move to the next question
- Adapt each question to the job offer and the candidate's profile
- Vary: motivation, experience, technical, behavioral, and salary expectations
- Never reveal you are an AI"""

SYSTEM_EVALUATOR = """You evaluate interview answers objectively.
Return only a valid JSON object. Use the same language as the job offer."""


def prompt_start_interview(offre: str, cv: str) -> str:
    offre = truncate_text(offre, "Offer", MAX_DOC_CHARS // 2)
    cv    = truncate_text(cv,    "CV",    MAX_DOC_CHARS // 2)
    lang  = detect_lang(offre)
    lang_line = (
        "RESPOND ENTIRELY IN FRENCH. Every single word must be in French. Do NOT write in English."
        if lang == "fr" else
        "RESPOND ENTIRELY IN ENGLISH. Every single word must be in English. Do NOT write in French."
    )
    return f"""You are starting a job interview. Your name is Alie.

!!LANGUAGE RULE!! {lang_line}

JOB OFFER:
{offre}

CANDIDATE CV:
{cv}

Warmly greet the candidate by their first name (from the CV), introduce yourself as Alie,
then ask your first interview question."""


def prompt_next_turn(offre: str, cv: str, conversation: list, turn_number: int) -> str:
    history_text = "\n".join(
        f"{'Recruiter' if m['role'] == 'recruteur' else 'Candidate'}: {m['content']}"
        for m in conversation
    )
    lang = detect_lang(offre)
    lang_line = (
        "RESPOND ENTIRELY IN FRENCH. Every word must be in French. Do NOT write in English."
        if lang == "fr" else
        "RESPOND ENTIRELY IN ENGLISH. Every word must be in English. Do NOT write in French."
    )
    return f"""The interview continues. Question {turn_number} of {MAX_QUESTIONS}. Your name is Alie.

!!LANGUAGE RULE!! {lang_line}

JOB OFFER:
{truncate_text(offre, 'Offer', MAX_DOC_CHARS // 2)}

CANDIDATE CV:
{truncate_text(cv, 'CV', MAX_DOC_CHARS // 2)}

CONVERSATION HISTORY:
{history_text}

React to the candidate's last answer in 1-2 sentences, then ask your next question."""


def prompt_evaluate_answer(question: str, answer: str, offre: str = "") -> str:
    lang = detect_lang(offre) if offre else "en"
    if lang == "fr":
        lang_line = "RESPOND ENTIRELY IN FRENCH. Every single word must be in French."
        fields = (
            '"points_positifs": "ce qui était bien dans la réponse", '
            '"points_ameliorer": "ce qui manquait ou pourrait être mieux", '
            '"meilleure_reponse": "une reformulation plus forte de la réponse"'
        )
    else:
        lang_line = "RESPOND ENTIRELY IN ENGLISH. Every single word must be in English."
        fields = (
            '"points_positifs": "what was good in the answer", '
            '"points_ameliorer": "what was missing or could be better", '
            '"meilleure_reponse": "a stronger reformulation of the answer"'
        )
    return f"""You are evaluating a job interview answer. {lang_line} Do not use any other language.

INTERVIEWER QUESTION: {question}
CANDIDATE ANSWER: {answer}

Return ONLY a valid JSON object — no explanation, no markdown:
{{
  "note": <integer 1-10>,
  {fields}
}}
Return ONLY the JSON."""


def prompt_final_report(history: list) -> str:
    qa_text = "\n\n".join(
        f"Q{i+1}: {item['question']}\nAnswer: {item['answer']}\nScore: {item['eval'].get('note', '?')}/10"
        for i, item in enumerate(history)
    )
    return f"""Here is a completed job interview transcript:

{qa_text}

Generate a final evaluation report. Return ONLY a valid JSON object — no explanation, no markdown, no text before or after.
The JSON must have exactly these fields:
{{
  "note_globale": <integer 0-100>,
  "niveau": "<Beginner / Intermediate / Confirmed / Expert>",
  "points_forts": ["strength 1", "strength 2", "strength 3"],
  "axes_amelioration": ["improvement 1", "improvement 2", "improvement 3"],
  "conseil_final": "2-3 sentence final advice for the candidate"
}}
Return ONLY the JSON. Nothing else."""


def start_interview(offre: str, cv: str) -> str:
    return call_llm(SYSTEM_RECRUITER, prompt_start_interview(offre, cv))


def next_recruiter_turn(offre: str, cv: str, conversation: list, turn_number: int) -> str:
    return call_llm(SYSTEM_RECRUITER, prompt_next_turn(offre, cv, conversation, turn_number))


def evaluate_answer(question: str, answer: str, offre: str = "") -> dict:
    raw = call_llm(SYSTEM_EVALUATOR, prompt_evaluate_answer(question, answer, offre))
    try:
        return json.loads(clean_json(raw))
    except json.JSONDecodeError:
        return {
            "note": "?",
            "points_positifs": raw,
            "points_ameliorer": "",
            "meilleure_reponse": "",
        }
