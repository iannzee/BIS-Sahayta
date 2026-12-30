"""
POST /chat — main conversational interface with session memory.
Integrates: intent classifier → RAG → LLM → session history.
Frontend-attachable friendly: supports both {message} and {query} payloads,
and returns both {reply, sources} and {answer, citations} schema formats.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Optional, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field, model_validator

from app.services.intent_classifier import classify_intent
from app.services.rag_service import RAGService
from app.core.config import settings
from app.services.llm_service import LLMService, get_llm_router
from app.services.session_db import (
    create_session,
    get_session,
    delete_session,
    add_message,
    get_history,
    get_history_as_pairs,
    update_session_context,
    list_sessions,
    get_first_user_message,
)
from app.services.translation import translate_text, BhashiniUnavailableError
from app.services.cache_service import get_cache, make_cache_key
from app.services.bis_catalog import (
    BISCatalogueError,
    CATALOGUE_URL,
    search_bis_standards,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["chat"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    message: Optional[str] = Field(None, min_length=1, max_length=4000)
    query: Optional[str] = Field(None, min_length=1, max_length=4000, description="Alias for message")
    session_id: Optional[str] = Field(None, description="Existing session ID. Omit to start a new session.")
    lang: str = Field("en", description="Language code (e.g. 'en', 'hi')")
    use_rag: bool = Field(True, description="Whether to retrieve context from the document store.")
    n_results: Optional[int] = Field(5, description="Number of RAG results")
    style: Optional[Literal["simple", "short", "technical"]] = Field("simple", description="Response style mode")
    document_id: Optional[str] = Field(None, description="Optional uploaded document ID to focus analysis/RAG on")
    model: Optional[Literal["auto", "gemini", "qwen-3b", "qwen-7b"]] = Field(
        "auto", description="LLM model to use. 'auto' tries Gemini first then falls back to Qwen 3B/7B."
    )

    @model_validator(mode="before")
    @classmethod
    def resolve_message_query(cls, data: dict):
        if isinstance(data, dict):
            msg = data.get("message") or data.get("query")
            if not msg:
                raise ValueError("Either 'message' or 'query' must be provided.")
            data["message"] = msg
            data["query"] = msg
        return data


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    answer: str  # Frontend alias for reply
    intent: str
    rag_used: bool
    relevance: Optional[float] = Field(None, description="Top RAG cosine similarity score (0.0 to 1.0) or null")
    sources: list[dict] = []
    citations: list[dict] = []  # Frontend alias for sources
    translation_unavailable: bool = False
    response_lang: str = "en"
    model_used: str = "gemini"
    fallback_used: bool = False
    fallback_reason: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def populate_aliases(cls, data: dict):
        if isinstance(data, dict):
            if "reply" in data and "answer" not in data:
                data["answer"] = data["reply"]
            elif "answer" in data and "reply" not in data:
                data["reply"] = data["answer"]

            if "sources" in data and "citations" not in data:
                data["citations"] = data["sources"]
            elif "citations" in data and "sources" not in data:
                data["sources"] = data["citations"]

            if "confidence" in data and "relevance" not in data:
                data["relevance"] = data["confidence"]
        return data


def _demo_registry_answer(query: str) -> tuple[Optional[str], list[dict], list[str]]:
    """Answer known demo-registry queries without pretending to search unavailable RAG content."""
    normalized = query.lower()
    data_path = Path(__file__).resolve().parent.parent / "data" / "mock_qco.json"

    try:
        entries = json.loads(data_path.read_text(encoding="utf-8"))
    except Exception:
        entries = []

    if (
        "what is bis" in normalized
        or "bureau of indian standards" in normalized
        or "about bis" in normalized
        or "who is bis" in normalized
    ):
        text = (
            "The Bureau of Indian Standards (BIS) is India's National Standards Body. "
            "It develops Indian Standards and operates conformity assessment and product "
            "certification systems, including the ISI Mark.\n\n"
            "For exact and current legal requirements, verify the relevant BIS portal or "
            "Quality Control Order."
        )
        source = [{
            "title": "BIS - Bureau of Indian Standards",
            "document_id": "BIS-OFFICIAL",
            "clause": "Official organisation information",
            "url": "https://www.bis.gov.in/",
            "snippet": "National standards body of India",
            "score": 1.0,
        }]
        return text, source, ["[BIS Official portal](https://www.bis.gov.in/)"]

    matches = []
    for entry in entries:
        category = str(entry.get("category", "")).lower()
        sub_category = str(entry.get("sub_category", "")).lower()
        title = str(entry.get("title", "")).lower()
        standard_id = str(entry.get("standard_id", "")).lower()
        terms = [category, sub_category, title, standard_id]
        if any(term and term in normalized for term in terms):
            matches.append(entry)

    if not matches:
        keyword_matches = []
        keyword_map = {
            "toy": "Toys",
            "toys": "Toys",
            "shoe": "Footwear",
            "footwear": "Footwear",
            "steel": "Steel Products",
            "stainless": "Steel Products",
            "solar": "Solar PV",
            "photovoltaic": "Solar PV",
            "pv module": "Solar PV",
        }
        for keyword, category in keyword_map.items():
            if re.search(rf"\b{re.escape(keyword)}\b", normalized):
                keyword_matches.extend(entry for entry in entries if entry.get("category") == category)
        matches = list({entry["qco_id"]: entry for entry in keyword_matches}.values())

    if not matches:
        return None, [], []

    entry = matches[0]
    citation = entry.get("citation", {})
    tests = entry.get("required_tests", [])
    documents = entry.get("required_documents", [])
    labs = entry.get("recommended_labs", [])

    answer = [
        f"**Potentially applicable:** {entry.get('standard_id')} - {entry.get('title')}",
        f"This is a demo-registry match, not a final legal determination.",
        "",
        f"**Why:** The registered category is {entry.get('category')} / {entry.get('sub_category')}.",
        "",
        "**Registered requirements:**",
    ]
    answer.extend(f"- {item if isinstance(item, str) else item.get('name')}" for item in tests)
    answer.extend(f"- {item}" for item in documents)
    if labs:
        answer.extend(["", "**Registered testing laboratories:**"])
        answer.extend(f"- {lab}" for lab in labs)
    answer.extend([
        "",
        f"**Source:** {citation.get('title', entry.get('title'))}",
        f"**Reference:** {citation.get('clause', 'Registered QCO record')}",
        "Confirm current applicability and effective dates on the official BIS or issuing authority portal.",
    ])

    sources = [{
        "title": citation.get("title", entry.get("title")),
        "document_id": citation.get("document_id", entry["qco_id"]),
        "clause": citation.get("clause"),
        "url": citation.get("url"),
        "snippet": entry.get("title", ""),
        "score": 1.0,
    }]
    return "\n".join(answer), sources, [entry.get("standard_id", entry["qco_id"])]


def _automotive_search_term(query: str) -> Optional[str]:
    normalized = query.lower()
    if not re.search(
        r"\b(car|cars|automotive|motor vehicle|motor vehicles|vehicle|vehicles|"
        r"tyre|tyres|tire|tires|brake|brakes|seat belt|seat belts|"
        r"electric vehicle|electric vehicles|battery|batteries|automobile|automobiles)\b",
        normalized,
    ):
        return None

    if re.search(r"\b(tyre|tyres|tire|tires)\b", normalized):
        return "passenger car"
    if re.search(r"\b(brake|brakes)\b", normalized):
        return "automotive brakes"
    if re.search(r"\b(seat belt|seat belts)\b", normalized):
        return "road vehicle seat belts"
    if re.search(r"\b(electric vehicle|electric vehicles|ev battery)\b", normalized):
        return "electric vehicle"
    if re.search(r"\b(battery|batteries)\b", normalized):
        return "motor vehicle batteries"
    if re.search(r"\b(passenger car|cars|car|automobile|automobiles)\b", normalized):
        return "passenger car"
    return "automotive"


def _catalogue_answer(
    search_text: str, records: list[dict], query: Optional[str] = None
) -> tuple[str, list[dict]]:
    def clean_title(value: str) -> str:
        return (
            value.replace("\ufffd", " ")
            .replace("â€”", "—")
            .replace("â€“", "–")
            .replace("â€™", "'")
            .replace("â€œ", '"')
            .replace("â€\x9d", '"')
        )

    source_url = CATALOGUE_URL
    if not records:
        return (
            f"I searched the official BIS catalogue for **{search_text}**, but it returned "
            "no non-withdrawn matching records. This does not prove that no standard or "
            "regulatory requirement applies. Check the catalogue directly for current results.",
            [{
                "title": "BIS Know Your Standards",
                "document_id": "BIS-STANDARDS-CATALOGUE",
                "clause": "",
                "url": source_url,
                "snippet": f"Official BIS catalogue search for {search_text}",
                "score": 1.0,
            }],
        )

    query_text = (query or search_text).lower()
    component_terms = {
        "tyre": ("tyre", "tire"),
        "brake": ("brake",),
        "seat belt": ("seat belt", "seatbelt"),
        "battery": ("battery", "batteries"),
    }
    focus_terms = next(
        (terms for component, terms in component_terms.items() if component in query_text),
        (),
    )
    focused_records = [
        record for record in records
        if any(term in str(record["standardName"]).lower() for term in focus_terms)
    ] if focus_terms else []
    records_to_rank = focused_records or records
    query_terms = set(re.findall(r"[a-z0-9]+", query_text))
    relevant = sorted(
        records_to_rank,
        key=lambda record: (
            len(query_terms & set(re.findall(
                r"[a-z0-9]+", clean_title(str(record["standardName"])).lower()
            ))),
            bool(record.get("validUpto")),
        ),
        reverse=True,
    )[:6]

    lines = [
        f"**Yes—I can help with BIS-related automotive questions.**",
        f"I searched the official BIS catalogue for **{search_text}**. Here are matching standards:",
        "",
    ]
    sources = []
    for record in relevant:
        number = str(record["standardNumber"])
        title = " ".join(clean_title(str(record["standardName"])).split())
        validity = record.get("validUpto")
        lines.append(f"- **{number}** — {title}")
        if validity:
            lines.append(f"  - Catalogue validity/review date shown: {validity}.")
        encoded_id = record.get("standardEncId")
        detail_url = (
            f"https://standards.bis.gov.in/website/standard-details?"
            f"{urlencode({'encryptedId': encoded_id, 'standardNumber': number})}"
            if encoded_id else source_url
        )
        sources.append({
            "title": f"{number} — {title}",
            "document_id": number,
            "clause": "",
            "url": detail_url,
            "snippet": title,
            "score": 1.0,
        })

    lines.extend([
        "",
        "These are catalogue listings, not the full standard text or a decision that a "
        "standard/QCO applies to a particular vehicle. Applicability depends on the "
        "vehicle or component and current regulations; verify status in the official "
        "catalogue. Ask about a specific part (for example tyres, brakes, or batteries) "
        "for a narrower search.",
    ])
    return "\n".join(lines), sources


# ---------------------------------------------------------------------------
# Sessions sub-router
# ---------------------------------------------------------------------------

sessions_router = APIRouter(prefix="/sessions", tags=["sessions"])


class SessionCreateRequest(BaseModel):
    context: Optional[dict] = None


@sessions_router.post("", status_code=201)
def create_new_session(body: SessionCreateRequest = None):
    payload = body or SessionCreateRequest()
    session = create_session(context=payload.context)
    return session


@sessions_router.get("")
def get_all_sessions(limit: int = 50):
    """List recent chat sessions (newest first: id, preview, updated_at)."""
    sessions = list_sessions(limit=limit)
    res = []
    for s in sessions:
        sid = s["session_id"]
        first_msg = get_first_user_message(sid)
        preview = first_msg if first_msg else "New Chat"
        res.append({
            "id": sid,
            "session_id": sid,
            "preview": preview,
            "updated_at": s["updated_at"],
            "created_at": s["created_at"],
        })
    return res


@sessions_router.get("/{session_id}")
def get_session_info(session_id: str):
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found.")
    return session


@sessions_router.get("/{session_id}/messages")
def get_session_messages(session_id: str):
    """Retrieve full message history for a session (used by frontend web chat UIs)."""
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found.")
    return get_history(session_id, limit=100)


@sessions_router.delete("/{session_id}")
def delete_existing_session(session_id: str):
    """Delete session and clear history."""
    success = delete_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found.")
    return {"status": "success", "message": f"Session '{session_id}' deleted."}


# ---------------------------------------------------------------------------
# Source-grounded extractive synthesis (no external LLM)
# ---------------------------------------------------------------------------

_EXTRACTIVE_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "does", "for",
    "from", "how", "in", "is", "it", "of", "on", "or", "that", "the", "to",
    "what", "when", "where", "which", "with", "क", "का", "की", "के", "को",
    "और", "क्या", "है", "में",
}


def _extractive_answer(query: str, rag_chunks: list[dict]) -> str:
    query_terms = {
        term.strip().lower()
        for term in re.findall(r"[A-Za-z0-9]+|[\u0900-\u097F]+", query)
        if len(term.strip()) > 2 and term.strip().lower() not in _EXTRACTIVE_STOP_WORDS
    }

    ranked_sentences = []
    seen = set()

    for chunk_index, chunk in enumerate(rag_chunks[:8], start=1):
        text = str(chunk.get("text", "")).replace("\x00", " ")
        metadata = chunk.get("metadata", {}) or {}
        source_number = chunk_index
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
            clean = " ".join(sentence.split())
            if "à" in clean or "Â" in clean or "ÿ" in clean:
                continue
            if len(clean) < 45 or len(clean) > 700:
                continue
            fingerprint = clean.lower()[:160]
            if fingerprint in seen:
                continue
            seen.add(fingerprint)

            words = set(re.findall(r"[A-Za-z0-9]+|[\u0900-\u097F]+", clean.lower()))
            overlap = len(query_terms.intersection(words))
            score = overlap * 3.0 + float(chunk.get("score") or 0.0)
            if "bis" in clean.lower():
                score += 0.5

            title = metadata.get("title") or metadata.get("filename") or "BIS document"
            ranked_sentences.append((score, clean, source_number, title))

    ranked_sentences.sort(key=lambda item: item[0], reverse=True)
    selected = ranked_sentences[:6]

    if not selected:
        return (
            "I found indexed documents, but I could not extract a clear passage for this query. "
            "Please verify the answer in the listed source documents."
        )

    lines = ["**Answer from indexed public documents:**", ""]
    for _, sentence, source_number, _title in selected:
        lines.append(f"- {sentence} [{source_number}]")

    lines.extend([
        "",
        "**Limitation:** This is extractive synthesis from indexed passages, not a complete "
        "legal determination. Applicability must be confirmed against the current official source.",
    ])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Chat endpoint
# ---------------------------------------------------------------------------

@router.post("", response_model=ChatResponse)
async def chat(body: ChatRequest):
    # 1. Resolve or create session
    session_id = body.session_id
    if session_id:
        session = get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found.")
    else:
        session = create_session()
        session_id = session["session_id"]

    prompt_text = body.message or body.query or ""

    # 2. Translate to English if needed
    message_en = prompt_text
    translation_unavailable = False
    if body.lang and body.lang != "en":
        try:
            message_en = await translate_text(prompt_text, source_lang=body.lang, target_lang="en")
        except BhashiniUnavailableError:
            translation_unavailable = True

    # 3. Classify intent
    intent = classify_intent(message_en)

    demo_reply, demo_sources, demo_context = _demo_registry_answer(message_en)
    catalogue_reply = None
    catalogue_sources: list[dict] = []
    catalogue_search_text = _automotive_search_term(message_en)
    if catalogue_search_text and not demo_reply and not body.document_id:
        try:
            catalogue_records = await search_bis_standards(catalogue_search_text)
            catalogue_reply, catalogue_sources = _catalogue_answer(
                catalogue_search_text, catalogue_records, query=message_en
            )
        except BISCatalogueError:
            logger.warning("BIS standards catalogue search failed.", exc_info=True)
            catalogue_reply = (
                "I couldn't reach the live BIS standards catalogue, and the automotive "
                "documents indexed here are not enough to answer that reliably. Please "
                f"try the official catalogue: {CATALOGUE_URL}"
            )
            catalogue_sources = [{
                "title": "BIS Know Your Standards",
                "document_id": "BIS-STANDARDS-CATALOGUE",
                "clause": "",
                "url": CATALOGUE_URL,
                "snippet": "Official BIS standards catalogue",
                "score": 1.0,
            }]

    # 4. Retrieve RAG context & uploaded document context
    rag_chunks: list[dict] = []
    rag_texts: list[str] = []
    rag_used = False
    confidence: Optional[float] = None

    # Handle attached document text if document_id is provided
    if body.document_id:
        from app.routers.documents import _load_meta_db
        db = _load_meta_db()
        doc_meta = db.get(body.document_id)
        if doc_meta:
            text_path = Path(doc_meta.get("text_path", ""))
            doc_text = ""
            if text_path.exists():
                doc_text = text_path.read_text(encoding="utf-8")
            elif doc_meta.get("extracted_text_preview"):
                doc_text = doc_meta["extracted_text_preview"]

            if doc_text:
                fname = doc_meta.get("filename", "Uploaded Document")
                rag_texts.append(f"[Uploaded Document: {fname} (ID: {body.document_id})]:\n{doc_text[:3000]}")
                rag_used = True
                formatted_doc_source = {
                    "title": f"Attached Document: {fname}",
                    "document_id": body.document_id,
                    "clause": "Full Text",
                    "url": "",
                    "snippet": doc_text[:300],
                    "score": 1.0,
                }

    if body.use_rag and not catalogue_reply and RAGService.is_available():
        top_k = body.n_results or 5
        vector_chunks = RAGService.retrieve_with_metadata(message_en, k=top_k)
        vector_chunks = [_c for _c in vector_chunks if float(_c.get("score") or 0) >= settings.RAG_MIN_SCORE]
        # Deduplicate by text content (remove near-identical chunks)
        seen_texts: set = set()
        deduped_chunks = []
        for _c in vector_chunks:
            _text_key = _c.get("text", "")[:100]
            if _text_key not in seen_texts:
                seen_texts.add(_text_key)
                deduped_chunks.append(_c)
        rag_chunks = deduped_chunks
        # Build readable RAG context for the LLM prompt
        for c in rag_chunks:
            meta = c.get("metadata") or {}
            std_id = meta.get("standard_id") or meta.get("is_number") or meta.get("title") or "BIS document"
            page = meta.get("page_number") or meta.get("page") or "?"
            idx = len(rag_texts) + 1
            rag_texts.append(f"[{idx}] {std_id}, page {page}: {c['text']}")
        rag_used = bool(rag_texts)
        if rag_chunks:
            top_score = rag_chunks[0].get("score")
            if top_score is not None:
                confidence = round(float(top_score), 4)

    # Consistent sources schema (title, document_id, clause, url, snippet)
    formatted_sources = []
    if demo_sources:
        formatted_sources.extend(demo_sources)
        rag_used = True
        confidence = 1.0
        rag_texts.extend(demo_context)
    if catalogue_sources:
        formatted_sources.extend(catalogue_sources)
        rag_used = True
        rag_texts.append(catalogue_reply or "")
    if 'formatted_doc_source' in locals() and formatted_doc_source:
        formatted_sources.append(formatted_doc_source)

    for chunk in rag_chunks:
        meta = chunk.get("metadata", {})
        title = (
            meta.get("title")
            or meta.get("standard_id")
            or meta.get("is_number")
            or meta.get("document_id")
            or "BIS Standard"
        )
        doc_id = (
            meta.get("document_id")
            or meta.get("standard_id")
            or meta.get("is_number")
            or "IS-STD"
        )
        clause = str(meta.get("clause") or meta.get("page_number") or meta.get("page") or "")
        url = meta.get("url") or ""
        snippet = chunk.get("text", "")[:300]
        score = chunk.get("score")

        formatted_sources.append({
            "title": title,
            "document_id": doc_id,
            "clause": clause,
            "url": url,
            "snippet": snippet,
            "score": score,
        })

    # 5. Load conversation history
    history = get_history_as_pairs(session_id, n_turns=6)
    session_context_str = ""
    if session and session.get("context"):
        ctx = session["context"]
        parts = [f"{k}: {v}" for k, v in ctx.items() if v]
        session_context_str = "; ".join(parts)

    # 6. Check response cache
    reply_en = None
    cached_meta: Optional[dict] = None
    catalogue_failed = False
    _rag_fp = hashlib.sha1("".join(rag_texts).encode("utf-8")).hexdigest()[:12]
    cache_key = make_cache_key(f"{message_en}_{body.style}_{_rag_fp}_{body.model}", intent.value, prefix="chat")
    if not history and not session_context_str:
        cached = get_cache().get(cache_key)
        if isinstance(cached, dict) and cached.get("reply"):
            logger.debug(f"Chat cache HIT: {cache_key}")
            reply_en = cached["reply"]
            cached_meta = cached
        elif isinstance(cached, str) and cached:
            logger.debug(f"Chat cache HIT (legacy string): {cache_key}")
            reply_en = cached

    # 7. LLM completion via router (supports Gemini → Qwen 3B → Qwen 7B fallback)
    model_used = "mock"
    fallback_used = False
    fallback_reason: Optional[str] = None

    if reply_en is None:
        if demo_reply:
            reply_en = demo_reply
            model_used = "demo-registry"
        elif catalogue_reply:
            reply_en = catalogue_reply
            model_used = "bis-live-catalogue"
            catalogue_failed = catalogue_reply.startswith("I couldn't reach the live BIS standards catalogue")
        elif not rag_texts:
            reply_en = (
                "I cannot verify this requirement from the BIS documents currently available "
                "to this assistant. I will not guess a standard, fee, deadline, test, or "
                "certification requirement. Please use the BIS official portal or submit "
                "the official document/source for this question."
            )
            model_used = "safe-refusal"
        else:
            prompt = LLMService.build_chat_prompt(
                question=message_en,
                context_chunks=rag_texts,
                history=history,
                session_context=session_context_str,
                style=body.style or "simple",
            )
            router_result = await get_llm_router().generate(
                prompt,
                model=body.model or "auto",
                max_tokens=1024,
            )
            reply_en = router_result["text"]
            model_used = router_result["model_used"]
            fallback_used = router_result["fallback_used"]
            fallback_reason = router_result["fallback_reason"]

        if not history and not session_context_str and not catalogue_failed:
            get_cache().set(
                cache_key,
                {
                    "reply": reply_en,
                    "model_used": model_used,
                    "fallback_used": fallback_used,
                    "fallback_reason": fallback_reason,
                },
                ttl=300,
            )
    else:
        if cached_meta:
            model_used = cached_meta.get("model_used") or "cached"
            fallback_used = bool(cached_meta.get("fallback_used", False))
            fallback_reason = cached_meta.get("fallback_reason")
        else:
            model_used = "cached"

    # 8. Translate reply back if needed
    reply_final = reply_en
    response_lang = "en"
    if body.lang and body.lang != "en" and not translation_unavailable:
        try:
            reply_final = await translate_text(reply_en, source_lang="en", target_lang=body.lang)
            response_lang = body.lang
        except BhashiniUnavailableError:
            translation_unavailable = True

    # 9. Persist conversation turn
    add_message(session_id, "user", prompt_text)
    add_message(session_id, "assistant", reply_final, metadata={"sources": formatted_sources, "confidence": confidence})

    # 10. Update session context
    ctx = (session.get("context") or {}) if session else {}
    ctx["last_intent"] = intent.value
    update_session_context(session_id, ctx)

    return ChatResponse(
        session_id=session_id,
        reply=reply_final,
        answer=reply_final,
        intent=intent.value,
        rag_used=rag_used,
        relevance=confidence,
        sources=formatted_sources,
        citations=formatted_sources,
        translation_unavailable=translation_unavailable,
        response_lang=response_lang,
        model_used=model_used,
        fallback_used=fallback_used,
        fallback_reason=fallback_reason,
    )
