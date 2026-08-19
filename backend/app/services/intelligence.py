from __future__ import annotations

import json
import time
from typing import Any, Literal

from app.config import get_settings
from app.services import heuristics, llm

Engine = Literal["llm", "heuristic"]


def _truncate(text: str, limit: int = 14000) -> str:
    if len(text) <= limit:
        return text
    head = text[: limit - 2000]
    tail = text[-1800:]
    return head + "\n\n[...document truncated...]\n\n" + tail


def _envelope(operation: str, engine: Engine, result: dict[str, Any], started: float) -> dict[str, Any]:
    settings = get_settings()
    return {
        "operation": operation,
        "engine": engine,
        "model": settings.openai_model if engine == "llm" else "heuristic-v1",
        "latency_ms": int((time.perf_counter() - started) * 1000),
        "result": result,
    }


async def summarize(text: str, style: str = "brief", max_points: int = 8) -> dict[str, Any]:
    started = time.perf_counter()
    if await llm.llm_available():
        prompt = f"""Summarize the document in style="{style}".
Return JSON with keys:
- title: string
- summary: string
- bullets: array of up to {max_points} strings
- topics: array of strings
Document:
{_truncate(text)}
"""
        data = await llm.complete_json(prompt)
        return _envelope("summarize", "llm", data, started)

    bullets = heuristics.extractive_summary(text, max_sentences=max_points)
    result = {
        "title": bullets[0][:120] if bullets else "Untitled document",
        "summary": " ".join(bullets[:3]),
        "bullets": bullets,
        "topics": [],
    }
    return _envelope("summarize", "heuristic", result, started)


async def extract_key_information(text: str) -> dict[str, Any]:
    started = time.perf_counter()
    heuristic_entities = heuristics.extract_entities(text)
    if await llm.llm_available():
        prompt = f"""Extract key information from the document.
Return JSON with keys:
- title, document_type, parties, people, organizations, locations
- dates, amounts, identifiers, obligations, key_facts
Each list value should be a string. identifiers can include invoice numbers, contract IDs, etc.
Document:
{_truncate(text)}
Known regex entities: {json.dumps(heuristic_entities)}
"""
        data = await llm.complete_json(prompt)
        data["regex_entities"] = heuristic_entities
        return _envelope("extract", "llm", data, started)

    facts = heuristics.extractive_summary(text, max_sentences=6)
    result = {
        "title": facts[0][:120] if facts else "Untitled document",
        "document_type": heuristics.classify_text(text)["label"],
        "parties": [],
        "people": [],
        "organizations": [],
        "locations": [],
        "dates": heuristic_entities["dates"],
        "amounts": heuristic_entities["amounts"],
        "identifiers": heuristic_entities["emails"] + heuristic_entities["phones"],
        "obligations": [],
        "key_facts": facts,
        "regex_entities": heuristic_entities,
    }
    return _envelope("extract", "heuristic", result, started)


async def classify(text: str) -> dict[str, Any]:
    started = time.perf_counter()
    fallback = heuristics.classify_text(text)
    if await llm.llm_available():
        prompt = f"""Classify this document.
Return JSON:
- label: one of invoice, contract, resume, report, policy, correspondence, financial_statement, legal_filing, academic, other
- confidence: number 0-1
- rationale: string
- tags: array of strings
Heuristic hint: {json.dumps(fallback)}
Document:
{_truncate(text, 10000)}
"""
        data = await llm.complete_json(prompt)
        return _envelope("classify", "llm", data, started)
    return _envelope("classify", "heuristic", fallback, started)


async def ask(text: str, question: str, top_k: int = 5) -> dict[str, Any]:
    started = time.perf_counter()
    chunks = heuristics.chunk_text(text)
    retrieved = heuristics.answer_from_chunks(question, chunks, top_k=top_k)
    if await llm.llm_available():
        context = "\n\n".join(
            f"[chunk {item['chunk_index']}]\n{item['excerpt']}" for item in retrieved["citations"]
        )
        prompt = f"""Answer the question using only the cited chunks.
If the answer is not present, say you cannot find it.
Return JSON:
- answer: string
- confidence: number 0-1
- citations: array of {{chunk_index: number, excerpt: string}}
Question: {question}
Chunks:
{context}
"""
        data = await llm.complete_json(prompt)
        if "citations" not in data:
            data["citations"] = retrieved["citations"]
        return _envelope("ask", "llm", data, started)
    return _envelope("ask", "heuristic", retrieved, started)


async def structured(text: str, instruction: str, schema: dict[str, Any]) -> dict[str, Any]:
    started = time.perf_counter()
    if await llm.llm_available():
        prompt = f"""Extract structured data from the document.
Instruction: {instruction}
Return a JSON object that conforms to this schema:
{json.dumps(schema)}
Document:
{_truncate(text)}
"""
        data = await llm.complete_json(prompt)
        return _envelope("structured", "llm", {"schema": schema, "values": data}, started)

    entities = heuristics.extract_entities(text)
    classification = heuristics.classify_text(text)
    values = {
        "title": heuristics.split_sentences(text)[0][:120] if text.strip() else "",
        "document_type": classification["label"],
        "parties": [],
        "dates": entities["dates"],
        "amounts": entities["amounts"],
        "key_facts": heuristics.extractive_summary(text, 6),
        "regex_entities": entities,
    }
    return _envelope("structured", "heuristic", {"schema": schema, "values": values}, started)


async def compare(left_text: str, right_text: str, left_name: str, right_name: str, focus: str) -> dict[str, Any]:
    started = time.perf_counter()
    fallback = heuristics.compare_texts(left_text, right_text, left_name, right_name)
    if await llm.llm_available():
        prompt = f"""Compare two documents.
Focus: {focus}
Return JSON:
- similarity: number 0-1
- summary: string
- agreements: array of strings
- contradictions: array of strings
- unique_to_left: array of strings
- unique_to_right: array of strings
- risk_notes: array of strings
Left document ({left_name}):
{_truncate(left_text, 7000)}
Right document ({right_name}):
{_truncate(right_text, 7000)}
"""
        data = await llm.complete_json(prompt)
        data["lexical_similarity"] = fallback["similarity"]
        return _envelope("compare", "llm", data, started)
    return _envelope("compare", "heuristic", fallback, started)
