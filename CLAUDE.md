# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# Pregúntale a mi CV

Chatbot RAG (Retrieval-Augmented Generation) que responde preguntas sobre el CV/portafolio profesional de David. Los usuarios suben documentos y hacen preguntas en español o inglés; el sistema recupera los fragmentos relevantes y usa Claude AI para generar respuestas contextuales.

## Stack

| Capa | Tecnología |
|---|---|
| Backend | Python 3.9, FastAPI, Uvicorn |
| LLM | Anthropic Claude (`claude-haiku-4-5-20251001`) |
| Embeddings | OpenAI `text-embedding-3-small` (1536 dims) |
| Vector DB | ChromaDB (colección `cv_documents`, cosine similarity) |
| Frontend | React 18, Vite 6, react-markdown |
| Parsers | PyPDF2, python-docx, tiktoken |

## Comandos de desarrollo

```bash
# Backend (existe un venv en backend/venv — Python 3.9)
cd backend
source venv/bin/activate
pip install -r requirements.txt
python main.py           # http://localhost:8000 (uvicorn con reload)

# Ingesta inicial del CV real (una sola vez, desde backend/)
python load_cv.py        # borra sample_cv.txt y versiones previas, ingesta documents/CV-DavidAucancela.txt

# Frontend
cd frontend && npm install
npm run dev              # http://localhost:5173
npm run build            # genera dist/
```

No hay tests ni linter configurados.

## Estructura

```
backend/
├── main.py              # FastAPI app, CORS, routers — puerto 8000
├── load_cv.py           # script de ingesta del CV real (uso único)
├── api/
│   ├── chat.py          # POST /chat/stream (SSE) y POST /chat/ — RAG + Claude
│   └── documents.py     # upload / list / delete documentos
└── rag/
    ├── chunker.py       # chunking por oraciones + extract_text_from_file (txt/pdf/docx)
    ├── embedder.py      # embeddings por lote (OpenAI), máx 100/batch
    └── vector_store.py  # operaciones ChromaDB

frontend/
├── vite.config.js       # dev en puerto 5173, proxy /chat, /documents, /health → backend:8000
└── src/
    ├── App.jsx
    └── components/
        ├── ChatWidget.jsx   # estado principal del chat — consume /chat/stream vía SSE
        ├── MessageBubble.jsx
        └── SourceChips.jsx  # fuentes con score de relevancia
```

## Flujo de datos

**Ingesta:** upload → extraer texto → chunking (400 tokens, 40 overlap) → embed (OpenAI) → guardar en ChromaDB. Re-ingestar un documento con el mismo nombre de fuente reemplaza sus chunks anteriores (`add_chunks` borra los existentes por `source`).

**Chat:** query → embed → buscar ChromaDB (threshold 0.35) → top-5 chunks → prompt Claude → respuesta + fuentes. El frontend usa el endpoint streaming; `POST /chat/` es el fallback no-streaming.

**Streaming (SSE):** `/chat/stream` emite eventos `sources` (metadata antes de los tokens), `token`, `done` y `error`.

**Historial:** últimas 6 turns de conversación se envían a Claude.

## Variables de entorno (backend/.env)

```
ANTHROPIC_API_KEY=
OPENAI_API_KEY=
CHROMA_PERSIST_DIR=./chroma_db
DOCUMENTS_DIR=./documents
CORS_ORIGINS=http://localhost:5173
```

## Endpoints API

| Método | Ruta | Descripción |
|---|---|---|
| GET | /health | Health check |
| POST | /chat/stream | Chat con RAG, streaming SSE (usado por el frontend) |
| POST | /chat/ | Chat con RAG, no-streaming (fallback) |
| POST | /documents/upload | Subir documento (TXT, PDF, DOCX) |
| GET | /documents/ | Listar documentos |
| DELETE | /documents/{source_name} | Eliminar documento (chunks + archivo) |

## Decisiones de diseño clave

- **Threshold de similitud:** 0.35 — por debajo se descartan chunks irrelevantes. ChromaDB devuelve distancia coseno; el score se calcula como `1 - distancia`.
- **Top chunks:** recupera 5, muestra 3 al usuario como fuentes (texto truncado a 200 chars)
- **Idioma:** el system prompt de Claude responde en el idioma del usuario (español o inglés) y solo con la información del contexto
- **Chunking:** token-aware para no truncar embeddings; split por oraciones primero, luego por palabras si la oración es demasiado larga. Los callers pasan 400/40 aunque el default de `chunk_text` es 500/50.
- **Constantes hardcodeadas:** modelo de Claude y threshold en `api/chat.py`; modelo de embeddings y dimensiones en `rag/embedder.py`; nombre de colección en `rag/vector_store.py`
