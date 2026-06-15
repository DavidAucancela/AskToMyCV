import os
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional
import anthropic
import json

from rag.vector_store import query_similar

router = APIRouter(prefix="/chat", tags=["chat"])

CLAUDE_MODEL = "claude-haiku-4-5-20251001"
SIMILARITY_THRESHOLD = 0.35

SYSTEM_PROMPT = """You are an AI assistant embedded in a personal portfolio website.
Your job is to answer questions about the person's professional experience, skills, and projects based ONLY on the provided context.

Guidelines:
- Answer in the same language the user uses (Spanish or English).
- Be concise, friendly, and professional.
- If the provided context doesn't contain enough information to answer the question, say so honestly — do NOT make up information.
- Do not mention that you are "searching documents" or "retrieving context" — just answer naturally.
- When appropriate, highlight specific skills, technologies, or achievements mentioned in the context.
- Always stay focused on professional topics (experience, skills, projects, education).
"""


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: List[Message] = []


class SourceChunk(BaseModel):
    text: str
    source: str
    score: float


class ChatResponse(BaseModel):
    answer: str
    sources: List[SourceChunk]
    has_context: bool


def build_context_block(chunks: List[dict]) -> str:
    if not chunks:
        return ""
    parts = ["<context>"]
    for i, chunk in enumerate(chunks, 1):
        parts.append(f"[{i}] Source: {chunk['source']}\n{chunk['text']}")
    parts.append("</context>")
    return "\n\n".join(parts)


def get_anthropic_client() -> anthropic.Anthropic:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY environment variable not set")
    return anthropic.Anthropic(api_key=api_key)


def build_messages(request: ChatRequest, context_block: str) -> List[dict]:
    messages = []
    for msg in request.history[-6:]:
        messages.append({"role": msg.role, "content": msg.content})
    if context_block:
        user_content = f"{context_block}\n\nUser question: {request.message}"
    else:
        user_content = f"User question: {request.message}\n\n(No relevant context found in the documents.)"
    messages.append({"role": "user", "content": user_content})
    return messages


def truncate_source(chunk: dict) -> SourceChunk:
    text = chunk["text"]
    return SourceChunk(
        text=text[:200] + "..." if len(text) > 200 else text,
        source=chunk["source"],
        score=chunk["score"],
    )


@router.post("/stream")
async def chat_stream(request: ChatRequest):
    """Streaming chat endpoint using SSE. Events: sources, token, done, error."""
    chunks = query_similar(request.message, n_results=5)
    relevant_chunks = [c for c in chunks if c["score"] >= SIMILARITY_THRESHOLD]
    context_block = build_context_block(relevant_chunks)
    sources = [truncate_source(c) for c in relevant_chunks[:3]]

    messages = build_messages(request, context_block)
    client = get_anthropic_client()

    def event_stream():
        # Send sources metadata before streaming tokens
        sources_payload = {
            "sources": [s.model_dump() for s in sources],
            "has_context": bool(relevant_chunks),
        }
        yield f"event: sources\ndata: {json.dumps(sources_payload)}\n\n"

        try:
            with client.messages.stream(
                model=CLAUDE_MODEL,
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                messages=messages,
            ) as stream:
                for text in stream.text_stream:
                    yield f"event: token\ndata: {json.dumps({'text': text})}\n\n"
        except anthropic.APIError as e:
            yield f"event: error\ndata: {json.dumps({'detail': str(e)})}\n\n"
            return

        yield "event: done\ndata: {}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Non-streaming chat endpoint (fallback)."""
    chunks = query_similar(request.message, n_results=5)
    relevant_chunks = [c for c in chunks if c["score"] >= SIMILARITY_THRESHOLD]
    context_block = build_context_block(relevant_chunks)
    messages = build_messages(request, context_block)

    client = get_anthropic_client()
    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=messages,
        )
        answer = response.content[0].text
    except anthropic.APIError as e:
        raise HTTPException(status_code=502, detail=f"LLM API error: {e}")

    sources = [truncate_source(c) for c in relevant_chunks[:3]]
    return ChatResponse(answer=answer, sources=sources, has_context=bool(relevant_chunks))
