"""Tests for conversation memory management."""

from src.memory import ChatMessage, ConversationMemory


class TestConversationMemory:
    """Tests for conversation memory."""

    def test_add_message(self) -> None:
        memory = ConversationMemory()
        memory.add_message("user", "Hello")
        assert len(memory.messages) == 1
        assert memory.messages[0].role == "user"

    def test_sliding_window(self) -> None:
        memory = ConversationMemory(max_messages=5)
        for i in range(10):
            memory.add_message("user", f"Message {i}")
        context = memory.get_messages_for_context()
        # Should return last 5 messages
        assert len(context) == 5

    def test_summary_included(self) -> None:
        memory = ConversationMemory(max_messages=5)
        memory.summary = "Previous discussion about AI."
        memory.add_message("user", "New question")
        context = memory.get_messages_for_context()
        assert context[0]["role"] == "system"
        assert "Previous discussion" in context[0]["content"]

    def test_needs_summarization(self) -> None:
        memory = ConversationMemory(summary_threshold=3)
        for i in range(4):
            memory.add_message("user", f"Message {i}")
        assert memory.needs_summarization() is True

    def test_no_summarization_needed(self) -> None:
        memory = ConversationMemory(summary_threshold=10)
        memory.add_message("user", "Hello")
        assert memory.needs_summarization() is False

    def test_clear(self) -> None:
        memory = ConversationMemory()
        memory.add_message("user", "Hello")
        memory.summary = "Previous talk."
        memory.clear()
        assert len(memory.messages) == 0
        assert memory.summary == ""
