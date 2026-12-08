"""Text normalisation and redaction shared by safety, RAG and memory."""
from __future__ import annotations

import re
import unicodedata

_AR_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")
_REPEAT = re.compile(r"(.)\1{2,}")
_VOWEL_RUN = re.compile(r"([aeiouy])\1{2,}")
_PUNCT = re.compile(r"[^\w\s']", re.UNICODE)
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

_CONTRACTIONS = {
    "im": "i'm", "i m": "i'm", "dont": "don't", "doesnt": "doesn't", "cant": "can't", "wont": "won't",
    "isnt": "isn't", "didnt": "didn't", "wanna": "want to", "gonna": "going to", "u": "you", "ur": "your",
    "r": "are", "pls": "please", "plz": "please", "ppl": "people", "bc": "because", "cuz": "because",
    "coz": "because", "kys": "kill yourself", "kms": "kill myself",
}


def normalize(text: str) -> str:
    """Lowercase, unify Arabic letter variants, drop diacritics/tatweel, collapse letter runs and spaces."""
    t = unicodedata.normalize("NFKC", text or "").lower().translate(_AR_DIGITS)
    t = t.replace("’", "'").replace("`", "'")
    t = re.sub("[إأآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    t = _AR_DIACRITICS.sub("", t)
    t = _VOWEL_RUN.sub(r"\1", t)  # "diiiie" -> "die", "pleeease" -> "please"
    t = _REPEAT.sub(r"\1\1", t)  # "killlll" -> "kill"
    t = _PUNCT.sub(" ", t)
    words = [_CONTRACTIONS.get(w, w) for w in t.split()]
    return " ".join(words)


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{6,}\d")
_URL = re.compile(r"https?://\S+|www\.\S+")
_LONGNUM = re.compile(r"\d{4,}")


def redact(text: str, max_chars: int = 160) -> str:
    """Remove contact details/numbers and truncate. Used for audit excerpts and prompts."""
    t = _URL.sub("[link]", text or "")
    t = _EMAIL.sub("[email]", t)
    t = _PHONE.sub("[number]", t)
    t = _LONGNUM.sub("[number]", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= max_chars else t[: max_chars - 1] + "…"


_INJECTION_MARKERS = re.compile(r"(<{2,}|>{2,}|\[\[|\]\]|```|<\/?(system|assistant|user|data)[^>]*>)", re.I)


def sanitize_for_prompt(text: str, max_chars: int = 400) -> str:
    """Neutralise delimiter look-alikes so untrusted text cannot close our data blocks."""
    t = _INJECTION_MARKERS.sub(" ", text or "")
    t = re.sub(r"\s+", " ", t).strip()
    return t[:max_chars]
