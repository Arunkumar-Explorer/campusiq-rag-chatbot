"""Relevance checks, answer generation and verification against cited records."""
import re
from dataclasses import dataclass

from .config import FALLBACK, MIN_SCORE
from .llm import create_generator, sentences
from .retriever import Hit, Search


@dataclass(frozen=True)
class Reply:
    text: str
    sources: tuple[Hit, ...] = ()
    used_model: bool = False


def evidence_matches(question: str, text: str) -> bool:
    """Generic safeguards for missing details that still match the overall topic."""
    q = question.casefold()
    if re.search(r"\b(price|cost|fee|fees|charge|how much|rate)\b", q):
        if not re.search(r"\$|free|no (?:charge|cost|fee)|\b(?:costs?|fee|charges?|rate|dollars?)\b", text, re.I):
            return False
    if re.search(r"\b(phone number|telephone number)\b", q) and not re.search(r"\d{3}[- ]?\d{4}", text):
        return False
    if re.search(r"\b(e-?mail address)\b", q) and "@" not in text:
        return False
    if re.search(r"\b(how many|how long|what year|exact amount)\b", q) and not re.search(
            r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|week|month|year|hour)s?\b", text, re.I):
        return False
    return True


def supported_excerpt(answer: str, original: str) -> bool:
    """Match only whole sentences. A substring could remove a negation."""
    parts = sentences(original)
    return any(" ".join(parts[i:i+n]) == answer
               for i in range(len(parts)) for n in range(1, len(parts) - i + 1))


class Chatbot:
    def __init__(self, search=None, generator=None):
        self.search = search or Search()
        self.generator = generator or create_generator()

    def ask(self, question: str) -> Reply:
        question = " ".join(question.split())
        if not question or len(question) > 500:
            return Reply(FALLBACK)
        hits = self.search.find(question)
        if not hits or hits[0].score < MIN_SCORE:
            return Reply(FALLBACK)
        relevant = [h for h in hits if h.score >= max(MIN_SCORE, hits[0].score - 0.12)
                    and evidence_matches(question, h.record.answer)]
        if not relevant:
            return Reply(FALLBACK)
        answer = self.generator.generate(question, relevant)
        if answer != FALLBACK and evidence_matches(question, answer):
            for hit in relevant:
                if supported_excerpt(answer, hit.record.answer):
                    return Reply(answer, (hit,), True)
        return Reply(FALLBACK, used_model=True)
