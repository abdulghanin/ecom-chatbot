"""
RAG Pipeline Service
Orchestrates the retrieval and generation process.
"""

import os
from typing import Dict, Any, Optional, List

from services.llm_provider import LLMProvider
from services.vector_store import VectorStoreService


class RAGPipeline:
    """
    Retrieval-Augmented Generation Pipeline.

    Flow:
    1. Retrieve relevant documents from vector store
    2. Build context from retrieved documents
    3. Generate response using LLM with context
    """

    def __init__(self, vector_store: VectorStoreService):
        """
        Initialize RAG pipeline.

        Args:
            vector_store: Vector store service instance
        """
        self.vector_store = vector_store
        self.llm = LLMProvider()

        # Chat history storage (in-memory, per session)
        self.chat_histories: Dict[str, List[Dict]] = {}
        self.max_history = 10  # Keep last 10 exchanges

    def _get_history(self, session_id: str) -> str:
        """Get formatted chat history for a session."""
        if session_id not in self.chat_histories:
            return ""

        history = self.chat_histories[session_id]
        formatted = []
        for msg in history:
            role = "User" if msg["role"] == "user" else "Assistant"
            formatted.append(f"{role}: {msg['content']}")

        return "\n".join(formatted)

    def _add_to_history(self, session_id: str, role: str, content: str):
        """Add message to chat history."""
        if session_id not in self.chat_histories:
            self.chat_histories[session_id] = []

        self.chat_histories[session_id].append({
            "role": role,
            "content": content
        })

        # Trim history if too long
        if len(self.chat_histories[session_id]) > self.max_history * 2:
            self.chat_histories[session_id] = self.chat_histories[session_id][-self.max_history * 2:]

    def _build_context(self, documents: List[Dict[str, Any]]) -> str:
        """
        Build context string from retrieved documents.

        Args:
            documents: Retrieved documents with content

        Returns:
            Formatted context string
        """
        if not documents:
            return "No relevant documents found."

        context_parts = []
        for i, doc in enumerate(documents, 1):
            source = doc.get("source", "Unknown")
            content = doc.get("content", "").strip()

            if content:
                context_parts.append(f"[{i}] Source: {source}\n{content}")

        return "\n\n---\n\n".join(context_parts)

    async def generate_response(
        self,
        query: str,
        session_id: str,
        top_k: int = 5
    ) -> Dict[str, Any]:
        """
        Generate a response using RAG.

        Args:
            query: User query
            session_id: Session ID for chat history
            top_k: Number of documents to retrieve

        Returns:
            Dict with response, sources, and metadata
        """
        # Step 1: Retrieve relevant documents
        try:
            documents = await self.vector_store.search(query, top_k=top_k)
        except Exception as e:
            print(f"⚠️ Retrieval failed: {e}")
            documents = []

        # Step 2: Build context
        context = self._build_context(documents)

        # Step 3: Add history context if available
        history = self._get_history(session_id)
        if history:
            full_context = f"Previous conversation:\n{history}\n\n---\n\n{context}"
        else:
            full_context = context

        # Step 4: Generate response
        try:
            result = await self.llm.generate(
                prompt=query,
                context=full_context
            )

            # Update history
            self._add_to_history(session_id, "user", query)
            self._add_to_history(session_id, "assistant", result["response"])

            # Build sources for response
            sources = [
                {
                    "content": doc.get("content", "")[:200] + "..." if len(doc.get("content", "")) > 200 else doc.get("content", ""),
                    "source": doc.get("source", "Unknown"),
                    "score": round(doc.get("score", 0), 4)
                }
                for doc in documents[:3]  # Top 3 sources
            ]

            return {
                "response": result["response"],
                "sources": sources,
                "session_id": session_id,
                "tokens_used": result.get("tokens_used"),
                "provider_used": result.get("provider_used"),
                "documents_retrieved": len(documents)
            }

        except Exception as e:
            return {
                "response": f"I apologize, but I encountered an error: {str(e)}",
                "sources": [],
                "session_id": session_id,
                "error": str(e)
            }

    async def generate_stream(
        self,
        query: str,
        session_id: str,
        top_k: int = 5
    ):
        """
        Generate a streaming response using RAG.

        Yields response chunks as they're generated.
        """
        # Retrieve documents
        try:
            documents = await self.vector_store.search(query, top_k=top_k)
        except Exception as e:
            print(f"⚠️ Retrieval failed: {e}")
            documents = []

        context = self._build_context(documents)

        # Yield sources first
        sources = [
            {
                "source": doc.get("source", "Unknown"),
                "score": round(doc.get("score", 0), 4)
            }
            for doc in documents[:3]
        ]
        yield f"DATA:sources|{sources}\n"

        # Generate streaming response
        full_response = []
        async for chunk in self.llm.generate_stream(query, context):
            full_response.append(chunk)
            yield f"DATA:chunk|{chunk}\n"

        # Store in history
        self._add_to_history(session_id, "user", query)
        self._add_to_history(session_id, "assistant", "".join(full_response))

        yield "DATA:end|\n"

    def clear_history(self, session_id: str):
        """Clear chat history for a session."""
        if session_id in self.chat_histories:
            del self.chat_histories[session_id]

    def get_stats(self) -> Dict[str, Any]:
        """Get pipeline statistics."""
        return {
            "active_sessions": len(self.chat_histories),
            "available_llm_providers": self.llm.get_available_providers(),
            "current_llm_provider": self.llm.current_provider_name
        }
