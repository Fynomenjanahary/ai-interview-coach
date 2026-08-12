import re
import io
import PyPDF2


def detect_lang(text: str) -> str:
    """Return 'fr' or 'en' based on word frequency — no external lib needed."""
    sample = text[:1000].lower()
    fr_words = ["nous", "vous", "les", "des", "une", "pour", "dans", "sur", "avec",
                "poste", "entreprise", "expérience", "compétences", "recherchons",
                "salaire", "contrat", "offre", "profil", "candidat"]
    en_words = ["we", "you", "the", "and", "for", "with", "our", "are", "will",
                "position", "company", "experience", "skills", "looking", "salary",
                "contract", "offer", "candidate", "team", "work"]
    fr_score = sum(1 for w in fr_words if f" {w} " in f" {sample} ")
    en_score = sum(1 for w in en_words if f" {w} " in f" {sample} ")
    return "fr" if fr_score > en_score else "en"


def truncate_text(text: str, label: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + f"\n\n[{label} truncated — {len(text) - max_chars} chars omitted]"


def clean_json(raw: str) -> str:
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    text = text.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start:end+1]
    return text.strip()


def extract_text_from_pdf(uploaded_file) -> str:
    reader = PyPDF2.PdfReader(io.BytesIO(uploaded_file.read()))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_text(uploaded_file) -> str:
    if uploaded_file is None:
        return ""
    if uploaded_file.name.endswith(".pdf"):
        return extract_text_from_pdf(uploaded_file)
    return uploaded_file.read().decode("utf-8", errors="ignore")
