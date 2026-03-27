"""Document processing: load, chunk, embed, and store."""

import logging
from pathlib import Path

import chromadb
import fitz  # PyMuPDF
import numpy as np
from openai import OpenAI

from .config import AppConfig

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Process uploaded documents into searchable vector store."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.openai = OpenAI(api_key=config.api_key)
        self.chroma_client = chromadb.Client()
        self.collection = self.chroma_client.get_or_create_collection(
            name="documents",
            metadata={"hnsw:space": "cosine"},
        )

    def process_file(self, file_path: Path, session_id: str) -> int:
        """Process a file: extract text, chunk, embed, and store.

        Returns:
            Number of chunks stored.
        """
        text = self._extract_text(file_path)
        if not text.strip():
            logger.warning("No text extracted from %s", file_path.name)
            return 0

        chunks = self._chunk_text(text, chunk_size=512, overlap=50)
        logger.info("Created %d chunks from %s", len(chunks), file_path.name)

        embeddings = self._embed_texts([c for c in chunks])

        ids = [f"{session_id}_{file_path.stem}_{i}" for i in range(len(chunks))]
        metadatas = [
            {
                "source": file_path.name,
                "chunk_index": str(i),
                "session_id": session_id,
            }
            for i in range(len(chunks))
        ]

        self.collection.add(
            embeddings=embeddings,
            documents=chunks,
            metadatas=metadatas,
            ids=ids,
        )

        logger.info("Stored %d chunks for session %s", len(chunks), session_id)
        return len(chunks)

    def search(
        self,
        query: str,
        session_id: str,
        top_k: int = 5,
    ) -> list[dict[str, str]]:
        """Search for relevant chunks by query."""
        query_embedding = self._embed_texts([query])[0]

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where={"session_id": session_id},
            include=["documents", "metadatas", "distances"],
        )

        output = []
        if results["ids"] and results["ids"][0]:
            for i in range(len(results["ids"][0])):
                output.append({
                    "content": results["documents"][0][i],
                    "source": results["metadatas"][0][i].get("source", "unknown"),
                    "chunk_index": results["metadatas"][0][i].get("chunk_index", "?"),
                    "score": str(results["distances"][0][i]),
                })

        return output

    def _extract_text(self, file_path: Path) -> str:
        """Extract text from a file (PDF or text)."""
        ext = file_path.suffix.lower()

        if ext == ".pdf":
            doc = fitz.open(str(file_path))
            text = "\n\n".join(page.get_text() for page in doc)
            doc.close()
            return text
        elif ext in (".md", ".txt", ".markdown"):
            return file_path.read_text(encoding="utf-8")
        else:
            raise ValueError(f"Unsupported file type: {ext}")

    def _chunk_text(self, text: str, chunk_size: int = 512, overlap: int = 50) -> list[str]:
        """Split text into overlapping chunks."""
        chunks = []
        paragraphs = text.split("\n\n")
        current = ""

        for para in paragraphs:
            if len(current) + len(para) + 2 <= chunk_size:
                current = f"{current}\n\n{para}".strip() if current else para
            else:
                if current.strip():
                    chunks.append(current.strip())
                current = para

        if current.strip():
            chunks.append(current.strip())

        return chunks if chunks else [text[:chunk_size]]

    def _embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for texts."""
        response = self.openai.embeddings.create(
            model=self.config.embedding_model,
            input=texts,
            dimensions=self.config.embedding_dimensions,
        )
        return [item.embedding for item in response.data]
