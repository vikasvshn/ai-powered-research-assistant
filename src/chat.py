"""Chat service with streaming response support."""

import logging
from collections.abc import AsyncGenerator

from openai import OpenAI

from .config import AppConfig
from .document_processor import DocumentProcessor
from .memory import MemoryManager

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a research assistant that helps users understand their uploaded documents.

Rules:
1. Answer questions based on the document context provided.
2. If the context doesn't contain relevant information, say so honestly.
3. Cite sources using [Source: filename, chunk N] format.
4. Be concise, accurate, and helpful.
5. If the user hasn't uploaded any documents yet, let them know they can upload files."""


class ChatService:
    """Chat service with RAG retrieval and streaming responses."""

    def __init__(
        self,
        config: AppConfig,
        doc_processor: DocumentProcessor,
        memory_manager: MemoryManager,
    ) -> None:
        self.config = config
        self.openai = OpenAI(api_key=config.api_key)
        self.doc_processor = doc_processor
        self.memory = memory_manager

    def chat(self, session_id: str, user_message: str) -> str:
        """Process a chat message and return the full response."""
        self.memory.add_message(session_id, "user", user_message)

        context_docs = self.doc_processor.search(user_message, session_id, top_k=5)
        messages = self._build_messages(session_id, context_docs)

        response = self.openai.chat.completions.create(
            model=self.config.chat_model,
            messages=messages,
            temperature=0.1,
        )

        answer = response.choices[0].message.content or ""
        self.memory.add_message(session_id, "assistant", answer)

        return answer

    async def chat_stream(
        self, session_id: str, user_message: str
    ) -> AsyncGenerator[str, None]:
        """Process a chat message and yield streaming response tokens."""
        self.memory.add_message(session_id, "user", user_message)

        context_docs = self.doc_processor.search(user_message, session_id, top_k=5)
        messages = self._build_messages(session_id, context_docs)

        stream = self.openai.chat.completions.create(
            model=self.config.chat_model,
            messages=messages,
            temperature=0.1,
            stream=True,
        )

        full_response = ""
        for chunk in stream:
            delta = chunk.choices[0].delta
            if delta.content:
                full_response += delta.content
                yield delta.content

        self.memory.add_message(session_id, "assistant", full_response)

    def _build_messages(
        self,
        session_id: str,
        context_docs: list[dict[str, str]],
    ) -> list[dict[str, str]]:
        """Build the full message list for the LLM."""
        messages: list[dict[str, str]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
        ]

        # Add conversation history
        history = self.memory.get_context(session_id)
        messages.extend(history)

        # Inject retrieved context into the last user message
        if context_docs and messages:
            context_text = self._format_context(context_docs)
            # Find the last user message and augment it
            for i in range(len(messages) - 1, -1, -1):
                if messages[i]["role"] == "user":
                    messages[i]["content"] = (
                        f"Context from uploaded documents:\n{context_text}\n\n"
                        f"Question: {messages[i]['content']}"
                    )
                    break

        return messages

    @staticmethod
    def _format_context(docs: list[dict[str, str]]) -> str:
        """Format retrieved documents into context text."""
        parts = []
        for i, doc in enumerate(docs):
            source = doc.get("source", "unknown")
            chunk = doc.get("chunk_index", "?")
            parts.append(f"[Source {i+1}: {source}, chunk {chunk}]\n{doc['content']}")
        return "\n\n".join(parts)
