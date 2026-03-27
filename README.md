# AI-Powered Research Assistant

![Python](https://img.shields.io/badge/python-3.11+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

A full-stack web application for conversational Q&A over uploaded documents — with streaming responses, conversation memory, source citations, and one-command Docker deployment.

## Architecture Overview

```mermaid
flowchart TB
    subgraph Frontend
        UI[HTML/JS Chat UI]
    end

    subgraph Backend["FastAPI Backend"]
        API[API Router + Rate Limiter]
        CHAT[Chat Service]
        MEM[Memory Manager<br/>Sliding Window + Summary]
        DOC[Document Processor<br/>Chunk + Embed]
    end

    subgraph Storage
        CHROMA[(ChromaDB)]
        FILES[(File Uploads)]
    end

    subgraph External
        OAI[OpenAI API]
    end

    UI -->|HTTP / SSE| API
    API --> CHAT
    CHAT --> MEM
    CHAT --> DOC
    DOC --> CHROMA & FILES
    CHAT & DOC --> OAI
```

## Concept Explanation

This project demonstrates **end-to-end AI application architecture** — connecting a clean frontend to a FastAPI backend that orchestrates document processing, vector search, conversation memory, and LLM generation into a seamless user experience.

The application supports **Server-Sent Events (SSE)** for token-by-token streaming, giving users instant feedback as the model generates responses. Conversation history is managed with a **sliding window + summarization** approach that keeps context relevant without exceeding token limits.

Document uploads go through a complete RAG pipeline: text extraction (PDF + Markdown), chunking, embedding via OpenAI, and storage in ChromaDB. Questions are answered with source citations pointing back to the original documents.

## Prerequisites

- **Python** 3.11+
- **OpenAI API key** (required)
- **Docker** + Docker Compose (optional, for containerized deployment)

## Setup Guide

```bash
git clone <repo-url> && cd ai-powered-research-assistant

python -m venv .venv && source .venv/bin/activate

make setup

cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# Run tests
make test

# Start the server
make run
# Open http://localhost:8000
```

### Docker Deployment

```bash
cp .env.example .env  # Configure API key
docker compose up --build
# Open http://localhost:8000
```

## Usage Examples

### Example 1: Web Interface

1. Open `http://localhost:8000`
2. Click "Upload Document" and select a PDF or Markdown file
3. Ask questions in the chat input
4. Responses stream in real-time with source citations

### Example 2: API Usage

```bash
# Health check
curl http://localhost:8000/api/health

# Create session
curl -X POST http://localhost:8000/api/session/new

# Upload document
curl -X POST http://localhost:8000/api/upload \
  -F "file=@document.pdf" \
  -F "session_id=your-session-id"

# Chat
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is this about?", "session_id": "your-session-id"}'
```

### Example 3: Streaming via SSE

```python
import httpx

with httpx.Client(base_url="http://localhost:8000") as client:
    with client.stream("POST", "/api/chat/stream",
        json={"message": "Summarize the document", "session_id": "..."},
    ) as resp:
        for line in resp.iter_lines():
            if line.startswith("data: "):
                print(line[6:], end="", flush=True)
```

## API Sequence Diagram

```mermaid
sequenceDiagram
    participant U as Browser
    participant F as FastAPI
    participant D as Doc Processor
    participant C as Chat Service
    participant M as Memory
    participant V as ChromaDB
    participant O as OpenAI

    U->>F: POST /api/upload
    F->>D: process_file()
    D->>O: embed chunks
    D->>V: store vectors
    F-->>U: {chunks_created: N}

    U->>F: POST /api/chat/stream
    F->>C: chat_stream()
    C->>V: search(query)
    V-->>C: relevant chunks
    C->>M: get_context()
    C->>O: stream completion
    loop Tokens
        O-->>C: token
        C-->>F: yield
        F-->>U: SSE event
    end
```

## Code Walkthrough

### FastAPI App (`src/app.py`)

Key endpoints:
- `POST /api/upload` — Upload and process documents
- `POST /api/chat` — Non-streaming chat
- `POST /api/chat/stream` — SSE streaming chat
- `POST /api/session/new` — Create new session
- `GET /api/health` — Health check

### Streaming via SSE (`src/chat.py`)

```python
async def chat_stream(self, session_id, message) -> AsyncGenerator[str, None]:
    # Build context from documents + history
    stream = self.openai.chat.completions.create(..., stream=True)
    for chunk in stream:
        if chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content
```

### Memory Management (`src/memory.py`)

```python
# Sliding window: keeps last N messages
# When threshold exceeded: summarizes older messages
memory = ConversationMemory(max_messages=20, summary_threshold=10)
memory.add_message("user", "What is RAG?")
context = memory.get_messages_for_context()
# Returns: [summary (if any)] + [last 20 messages]
```

### Rate Limiting (`src/rate_limiter.py`)

```python
limiter = RateLimiter(requests_per_minute=30)
if not limiter.is_allowed(client_ip):
    raise HTTPException(status_code=429)
```

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | Required for chat and embeddings |
| `OPENAI_CHAT_MODEL` | `gpt-4o-mini` | Chat model |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model |
| `HOST` | `0.0.0.0` | Server host |
| `PORT` | `8000` | Server port |
| `RATE_LIMIT_RPM` | `30` | Max requests per minute per client |
| `MAX_UPLOAD_SIZE_MB` | `10` | Max file upload size |
| `MAX_HISTORY_MESSAGES` | `20` | Sliding window size |
| `SUMMARY_THRESHOLD` | `10` | Messages before summarization |

## Deployment Topology

```mermaid
flowchart LR
    subgraph Docker
        UV[Uvicorn :8000] --> FA[FastAPI]
        FA --> SRC[Backend]
        FA --> FE[Frontend]
    end
    BROWSER[Browser] -->|:8000| UV
    FA -->|HTTPS| OAI[OpenAI API]
```

## Limitations & Next Steps

**Limitations:**
- In-memory ChromaDB (no persistence across restarts without Docker volume)
- Single-worker Uvicorn (not production-scale)
- No authentication or user management
- Rate limiter is in-memory (resets on restart)
- No WebSocket support (SSE only)

**Next Steps:**
- Add user authentication (JWT or OAuth)
- Switch to persistent ChromaDB or PostgreSQL + pgvector
- Add WebSocket support alongside SSE
- Implement document management (list, delete uploaded files)
- Add multi-model support (Claude, local models)
- Deploy with Gunicorn + multiple workers
- Add observability (OpenTelemetry, structured logging)

## References

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Server-Sent Events (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events)
- [ChromaDB Documentation](https://docs.trychroma.com/)
- [OpenAI Streaming Guide](https://platform.openai.com/docs/api-reference/streaming)
- [RAG Pipeline Architecture](https://arxiv.org/abs/2005.11401)
