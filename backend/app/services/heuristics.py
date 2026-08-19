from __future__ import annotations

import math
import re
from collections import Counter


SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")
TOKEN_RE = re.compile(r"[A-Za-z0-9_']+")

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
URL_RE = re.compile(r"https?://[^\s)>\"]+", re.I)
PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}\b")
MONEY_RE = re.compile(r"(?:USD|EUR|GBP|TRY|\$|€|£)\s?\d[\d,]*(?:\.\d{2})?", re.I)
DATE_RE = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}"
    r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}"
    r"|\d{4}-\d{2}-\d{2})\b",
    re.I,
)

CLASS_RULES: list[tuple[str, list[str], float]] = [
    ("invoice", ["invoice", "amount due", "bill to", "subtotal", "vat", "tax id"], 0.0),
    ("contract", ["agreement", "hereinafter", "party", "whereas", "governing law", "indemnif"], 0.0),
    ("resume", ["curriculum", "experience", "education", "skills", "linkedin", "references"], 0.0),
    ("report", ["executive summary", "findings", "methodology", "recommendation", "analysis"], 0.0),
    ("policy", ["policy", "shall", "compliance", "procedure", "scope", "effective date"], 0.0),
    ("correspondence", ["dear", "sincerely", "regards", "subject:", "cc:"], 0.0),
    ("financial_statement", ["balance sheet", "income statement", "cash flow", "assets", "liabilities"], 0.0),
    ("legal_filing", ["plaintiff", "defendant", "court", "docket", "pursuant"], 0.0),
]


def split_sentences(text: str) -> list[str]:
    compact = re.sub(r"\s+", " ", text).strip()
    if not compact:
        return []
    parts = SENTENCE_RE.split(compact)
    return [part.strip() for part in parts if part.strip()]


def tokenize(text: str) -> list[str]:
    return [tok.lower() for tok in TOKEN_RE.findall(text)]


def chunk_text(text: str, size: int = 900, overlap: int = 150) -> list[dict]:
    words = text.split()
    if not words:
        return []
    chunks = []
    start = 0
    index = 0
    while start < len(words):
        end = min(len(words), start + size)
        piece = " ".join(words[start:end])
        chunks.append({"index": index, "text": piece, "start_word": start, "end_word": end})
        if end == len(words):
            break
        start = max(end - overlap, start + 1)
        index += 1
    return chunks


def extractive_summary(text: str, max_sentences: int = 6) -> list[str]:
    sentences = split_sentences(text)
    if not sentences:
        return []
    if len(sentences) <= max_sentences:
        return sentences
    freqs = Counter(tokenize(text))
    scored = []
    for i, sentence in enumerate(sentences):
        tokens = tokenize(sentence)
        if not tokens:
            continue
        score = sum(freqs[tok] for tok in tokens) / math.sqrt(len(tokens))
        if i < 2:
            score *= 1.25
        scored.append((score, i, sentence))
    top = sorted(scored, key=lambda item: item[0], reverse=True)[:max_sentences]
    return [sentence for _, _, sentence in sorted(top, key=lambda item: item[1])]


def unique(values: list[str], limit: int = 20) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        key = value.strip()
        if not key:
            continue
        lowered = key.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        out.append(key)
        if len(out) >= limit:
            break
    return out


def extract_entities(text: str) -> dict:
    return {
        "emails": unique(EMAIL_RE.findall(text)),
        "urls": unique(URL_RE.findall(text)),
        "phones": unique(PHONE_RE.findall(text)),
        "dates": unique(DATE_RE.findall(text)),
        "amounts": unique(MONEY_RE.findall(text)),
    }


def classify_text(text: str) -> dict:
    lowered = text.lower()
    scored = []
    for label, keywords, _ in CLASS_RULES:
        hits = [kw for kw in keywords if kw in lowered]
        score = len(hits) / max(len(keywords), 1)
        scored.append((score, label, hits))
    scored.sort(reverse=True)
    best_score, label, hits = scored[0]
    if best_score < 0.15:
        label = "general_document"
        hits = []
    alternatives = [
        {"label": name, "score": round(score, 3)}
        for score, name, _ in scored[1:4]
        if score > 0
    ]
    return {
        "label": label,
        "confidence": round(min(0.95, 0.35 + best_score), 3),
        "matched_keywords": hits,
        "alternatives": alternatives,
    }


def answer_from_chunks(question: str, chunks: list[dict], top_k: int = 5) -> dict:
    q_tokens = set(tokenize(question))
    ranked = []
    for chunk in chunks:
        tokens = tokenize(chunk["text"])
        if not tokens:
            continue
        overlap = len(q_tokens.intersection(tokens))
        tf = sum(tokens.count(tok) for tok in q_tokens)
        score = overlap * 2 + tf / math.sqrt(len(tokens))
        ranked.append((score, chunk))
    ranked.sort(key=lambda item: item[0], reverse=True)
    selected = [chunk for score, chunk in ranked[:top_k] if score > 0]
    if not selected:
        selected = chunks[: min(top_k, len(chunks))]
    evidence = [chunk["text"][:500] for chunk in selected]
    joined = " ".join(chunk["text"] for chunk in selected[:2])
    sentences = split_sentences(joined)
    answer = " ".join(sentences[:3]) if sentences else joined[:600]
    return {
        "answer": answer or "No relevant passage was found.",
        "citations": [
            {"chunk_index": chunk["index"], "excerpt": chunk["text"][:280]}
            for chunk in selected[:3]
        ],
        "confidence": 0.42 if answer else 0.1,
    }


def compare_texts(left: str, right: str, left_name: str, right_name: str) -> dict:
    import difflib

    left_tokens = set(tokenize(left))
    right_tokens = set(tokenize(right))
    shared = sorted(left_tokens.intersection(right_tokens))
    only_left = sorted(left_tokens - right_tokens)
    only_right = sorted(right_tokens - left_tokens)
    ratio = difflib.SequenceMatcher(None, left[:20000], right[:20000]).ratio()
    left_sentences = split_sentences(left)[:12]
    right_sentences = split_sentences(right)[:12]
    return {
        "similarity": round(ratio, 4),
        "summary": (
            f"Lexical similarity between {left_name} and {right_name} is {ratio:.0%}. "
            f"{len(shared)} tokens overlap; {len(only_left)} are unique to the first document "
            f"and {len(only_right)} to the second."
        ),
        "agreements": shared[:25],
        "left_only": only_left[:25],
        "right_only": only_right[:25],
        "left_highlights": left_sentences[:5],
        "right_highlights": right_sentences[:5],
        "risk_notes": [
            "Heuristic comparison only — enable an LLM for clause-level legal/financial analysis."
        ],
    }
