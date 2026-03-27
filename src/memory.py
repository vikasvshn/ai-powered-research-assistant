"""Conversation memory management with sliding window and summarization."""

import logging
from dataclasses import dataclass, field

from openai import OpenAI

from .config import AppConfig

logger = logging.getLogger(__name__)


@dataclass
class ChatMessage:
    """A single chat message."""

    role: str  # "user", "assistant", "system"
    content: str


@dataclass
class ConversationMemory:
    """Manages conversation history with sliding window and summarization."""

    messages: list[ChatMessage] = field(default_factory=list)
    summary: str = ""
    max_messages: int = 20
    summary_threshold: int = 10

    def add_message(self, role: str, content: str) -> None:
        """Add a message to the conversation history."""
        self.messages.append(ChatMessage(role=role, content=content))

    def get_messages_for_context(self) -> list[dict[str, str]]:
        """Get messages formatted for the LLM context.

        If the conversation exceeds the threshold, includes the summary
        followed by recent messages within the sliding window.
        """
        formatted = []

        if self.summary:
            formatted.append({
                "role": "system",
                "content": f"Summary of earlier conversation:\n{self.summary}",
            })

        window = self.messages[-self.max_messages:]
        for msg in window:
            formatted.append({"role": msg.role, "content": msg.content})

        return formatted

    def needs_summarization(self) -> bool:
        """Check if the conversation should be summarized."""
        return len(self.messages) > self.summary_threshold and not self.summary

    def clear(self) -> None:
        """Clear conversation history."""
        self.messages.clear()
        self.summary = ""


class MemoryManager:
    """Manages conversation memories across sessions."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.openai = OpenAI(api_key=config.api_key)
        self._sessions: dict[str, ConversationMemory] = {}

    def get_memory(self, session_id: str) -> ConversationMemory:
        """Get or create a conversation memory for a session."""
        if session_id not in self._sessions:
            self._sessions[session_id] = ConversationMemory(
                max_messages=self.config.max_history_messages,
                summary_threshold=self.config.summary_threshold,
            )
        return self._sessions[session_id]

    def add_message(self, session_id: str, role: str, content: str) -> None:
        """Add a message to a session's memory."""
        memory = self.get_memory(session_id)
        memory.add_message(role, content)

        if memory.needs_summarization():
            self._summarize(session_id)

    def get_context(self, session_id: str) -> list[dict[str, str]]:
        """Get the conversation context for a session."""
        memory = self.get_memory(session_id)
        return memory.get_messages_for_context()

    def clear_session(self, session_id: str) -> None:
        """Clear a session's conversation history."""
        if session_id in self._sessions:
            self._sessions[session_id].clear()

    def _summarize(self, session_id: str) -> None:
        """Summarize older messages to compress context."""
        memory = self.get_memory(session_id)
        older = memory.messages[:-memory.max_messages]

        if not older:
            return

        conversation_text = "\n".join(
            f"{msg.role}: {msg.content}" for msg in older
        )

        response = self.openai.chat.completions.create(
            model=self.config.chat_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Summarize the following conversation in 2-3 sentences, "
                        "preserving key facts and context."
                    ),
                },
                {"role": "user", "content": conversation_text},
            ],
            temperature=0.0,
            max_tokens=200,
        )

        memory.summary = response.choices[0].message.content or ""
        memory.messages = memory.messages[-memory.max_messages:]
        logger.info("Summarized conversation for session %s", session_id)
