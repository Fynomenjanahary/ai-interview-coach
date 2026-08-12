import os
import requests
import streamlit as st

GROQ_API_BASE = "https://api.groq.com/openai/v1/chat/completions"
MODEL         = "llama-3.1-8b-instant"


def get_api_key() -> str:
    if st.session_state.get("api_key"):
        return st.session_state.api_key
    try:
        key = st.secrets["GROQ_API_KEY"]
        if key:
            return key
    except Exception:
        pass
    return os.environ.get("GROQ_API_KEY", "")


def call_llm(
    system_prompt: str,
    user_message: str,
    *,
    json_mode: bool = False,
    max_tokens: int = 1024,
) -> str:
    """Send a message to Groq API and return the text response."""
    api_key = get_api_key().strip()
    if not api_key:
        raise RuntimeError(
            "Groq API key not found. Please enter it in the sidebar. "
            "Get one free at console.groq.com/keys"
        )

    payload = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "temperature": 0.7,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_message},
        ],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    resp = requests.post(
        GROQ_API_BASE,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        json=payload,
        timeout=60,
    )
    if not resp.ok:
        detail = resp.text
        try:
            detail = resp.json().get("error", {}).get("message", detail)
        except Exception:
            pass
        raise RuntimeError(f"Groq ({resp.status_code}): {detail}")

    data = resp.json()
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"Unexpected Groq response: {data}") from e
