"""FastAPI application — main entry point for the research assistant."""

import logging
import os
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from .chat import ChatService
from .config import AppConfig, get_config
from .document_processor import DocumentProcessor
from .memory import MemoryManager
from .rate_limiter import RateLimiter

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Initialize services
config = get_config()
doc_processor = DocumentProcessor(config)
memory_manager = MemoryManager(config)
chat_service = ChatService(config, doc_processor, memory_manager)
rate_limiter = RateLimiter(requests_per_minute=config.rate_limit_rpm)

app = FastAPI(
    title="AI Research Assistant",
    description="Conversational Q&A over uploaded documents with streaming responses",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Request/Response Models ---

class ChatRequest(BaseModel):
    """Chat message request."""

    message: str = Field(..., min_length=1, max_length=5000)
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))


class ChatResponse(BaseModel):
    """Chat message response."""

    answer: str
    session_id: str
    sources: list[dict[str, str]]


class UploadResponse(BaseModel):
    """File upload response."""

    filename: str
    chunks_created: int
    session_id: str


class SessionResponse(BaseModel):
    """Session info response."""

    session_id: str
    message_count: int


# --- API Endpoints ---

@app.get("/", response_class=HTMLResponse)
async def serve_frontend() -> FileResponse:
    """Serve the frontend HTML."""
    frontend_path = Path(__file__).parent.parent / "frontend" / "index.html"
    if frontend_path.exists():
        return FileResponse(str(frontend_path))
    raise HTTPException(status_code=404, detail="Frontend not found")


@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest, req: Request) -> ChatResponse:
    """Send a chat message and get a response."""
    client_ip = req.client.host if req.client else "unknown"
    if not rate_limiter.is_allowed(client_ip):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Try again later.")

    context_docs = doc_processor.search(request.message, request.session_id, top_k=5)
    answer = chat_service.chat(request.session_id, request.message)

    sources = [
        {"source": d.get("source", ""), "chunk": d.get("chunk_index", ""), "preview": d["content"][:150]}
        for d in context_docs
    ]

    return ChatResponse(answer=answer, session_id=request.session_id, sources=sources)


@app.post("/api/chat/stream")
async def chat_stream_endpoint(request: ChatRequest, req: Request) -> EventSourceResponse:
    """Send a chat message and get a streaming response via SSE."""
    client_ip = req.client.host if req.client else "unknown"
    if not rate_limiter.is_allowed(client_ip):
        raise HTTPException(status_code=429, detail="Rate limit exceeded.")

    async def event_generator():
        async for token in chat_service.chat_stream(request.session_id, request.message):
            yield {"data": token}
        yield {"data": "[DONE]"}

    return EventSourceResponse(event_generator())


@app.post("/api/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    session_id: str = "",
) -> UploadResponse:
    """Upload a document for Q&A."""
    if not session_id:
        session_id = str(uuid.uuid4())

    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    ext = Path(file.filename).suffix.lower()
    if ext not in (".pdf", ".md", ".txt", ".markdown"):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {ext}. Use PDF, MD, or TXT.",
        )

    # Validate file size
    content = await file.read()
    max_bytes = config.max_upload_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum: {config.max_upload_size_mb} MB",
        )

    # Save and process
    upload_dir = Path(config.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = upload_dir / f"{session_id}_{file.filename}"
    file_path.write_bytes(content)

    chunks = doc_processor.process_file(file_path, session_id)

    return UploadResponse(
        filename=file.filename,
        chunks_created=chunks,
        session_id=session_id,
    )


@app.post("/api/session/new", response_model=SessionResponse)
async def new_session() -> SessionResponse:
    """Create a new chat session."""
    session_id = str(uuid.uuid4())
    return SessionResponse(session_id=session_id, message_count=0)


@app.delete("/api/session/{session_id}")
async def clear_session(session_id: str) -> dict[str, str]:
    """Clear a session's conversation history."""
    memory_manager.clear_session(session_id)
    return {"status": "cleared", "session_id": session_id}


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy", "model": config.chat_model}
