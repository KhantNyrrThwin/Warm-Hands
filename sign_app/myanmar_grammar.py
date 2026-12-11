"""Local Myanmar sentence rules for recognized sign sequences."""
import re
from collections.abc import Sequence

from msl77_signs import SIGN_BY_ID

WORDS = {
    "i": "ကျွန်ုပ်", "sick": "နေမကောင်းပါ", "headache": "ခေါင်းကိုက်ပါ",
    "help": "ကူညီပါ", "please": "ကျေးဇူးပြု၍", "medicine": "ဆေး",
    "mingalarbar": "မင်္ဂလာပါ", "hello": "မင်္ဂလာပါ",
}


def gloss_key(label):
    text = str(label).strip()
    match = re.search(r"\(([^)]+)\)\s*$", text)
    return (match.group(1) if match else text).strip().lower().replace(" ", "_")


CLINIC_SYMPTOMS = {
    "headache": "ခေါင်းကိုက်ပါသည်။",
    "stomach_ache": "အစာအိမ်နာပါသည်။",
    "toothache": "သွားကိုက်ပါသည်။",
    "cough": "ချောင်းဆိုးပါသည်။",
    "sick": "နေမကောင်းပါ။",
}

CLINIC_CLAUSES = {
    ("fever",): "အဖျားရှိပါသည်။",
    ("fever", "have"): "အဖျားရှိပါသည်။",
    ("fever", "dont_have"): "အဖျားမရှိပါ။",
    ("medicine", "allergic"): "ဆေးမတည့်ပါ။",
    ("medicine", "drink", "finished"): "ဆေးသောက်ပြီးပါသည်။",
    ("medicine", "how", "drink"): "ဆေး ဘယ်လိုသောက်ရမလဲ။",
    ("how", "drink"): "ဘယ်လိုသောက်ရမလဲ။",
}


def myanmar_word(sign_id: str) -> str:
    """Return the recognized gloss for the camera hint or an unformatted clause."""
    if sign_id == "sick":  # Legacy model label.
        return "နေမကောင်း"
    sign = SIGN_BY_ID.get(sign_id)
    return re.sub(r"\s*\(.*?\)\s*", "", sign["my"]).strip() if sign else ""


def _clinic_clause(keys: list[str]) -> str:
    body = tuple(keys)
    if keys[0] == "i":
        body = body[1:]
    elif keys[-1] == "i":
        body = body[:-1]
    if body and all(key in CLINIC_SYMPTOMS for key in body):
        sentence = " ".join(CLINIC_SYMPTOMS[key] for key in dict.fromkeys(body))
    else:
        sentence = CLINIC_CLAUSES.get(body)
    if sentence is not None:
        return f"ကျွန်တော် {sentence}" if len(body) != len(keys) else sentence
    words = list(filter(None, map(myanmar_word, keys)))
    if words and words[-1] == "တွေ့":
        words[-1] = "တွေ့မည်"
    return " ".join(words)


def compose_clinic_sentence(labels: Sequence[str]) -> str:
    """Realize supported clinic phrases and retain the gloss order for other combinations."""
    clauses = []
    pending = []
    for label in labels:
        key = gloss_key(label)
        if key in {"hello", "mingalarbar"}:
            if pending:
                clauses.append(_clinic_clause(pending))
                pending.clear()
            clauses.append("မင်္ဂလာပါ။")
        else:
            pending.append(key)
    if pending:
        clauses.append(_clinic_clause(pending))
    return " ".join(filter(None, clauses))


def correct_myanmar(labels):
    """Translate known labels, order subject first, and add Myanmar particles.

    These are deterministic rules for the small sign vocabulary, not a
    general-purpose grammar model. Unknown English labels are never echoed.
    """
    keys = []
    for label in labels:
        key = gloss_key(label)
        if key in WORDS and (not keys or keys[-1] != key):
            keys.append(key)
    if not keys:
        return ""
    # Apply subject and politeness to each clause between greetings.
    clauses = []
    pending = []

    def finish():
        if not pending:
            return
        subject = "ကျွန်ုပ်" if "i" in pending else ""
        polite = "ကျေးဇူးပြု၍ " if "please" in pending else ""
        predicates = [key for key in pending if key not in {"i", "please"}]
        if not predicates:
            clauses.append(subject + polite.rstrip())
        else:
            # A medicine request needs a request verb in natural Myanmar.
            parts = ["ဆေးပေးပါ" if key == "medicine" else WORDS[key] for key in predicates]
            if subject and predicates[0] in {"help", "medicine"}:
                subject += "ကို"
            clauses.append(polite + subject + "။ ".join(parts))
        pending.clear()

    for key in keys:
        if key in {"hello", "mingalarbar"}:
            finish()
            clauses.append(WORDS[key])
        else:
            pending.append(key)
    finish()
    return "။ ".join(clauses)
