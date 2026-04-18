"""
Embeddings Service
Uses HuggingFace sentence-transformers for document and query embeddings.
"""

import os
from typing import List, Dict, Any
import numpy as np

from sentence_transformers import SentenceTransformer


class EmbeddingService:
    """
    Service for generating text embeddings using HuggingFace models.
    Uses all-MiniLM-L6-v2 by default (fast, good quality, reasonable size).
    """

    def __init__(self, model_name: str = None):
        """
        Initialize the embedding service.

        Args:
            model_name: HuggingFace model name. Defaults to sentence-transformers/all-MiniLM-L6-v2
        """
        self.model_name = model_name or os.getenv(
            "EMBEDDING_MODEL",
            "sentence-transformers/all-MiniLM-L6-v2"
        )

        print(f"Loading embedding model: {self.model_name}")

        try:
            self.model = SentenceTransformer(self.model_name)
            self.dimension = self.model.get_sentence_embedding_dimension()
            print(f"Embedding model loaded (dim={self.dimension})")
        except Exception as e:
            raise RuntimeError(f"Failed to load embedding model: {e}")

    def embed_text(self, text: str) -> np.ndarray:
        """
        Generate embedding for a single text.

        Args:
            text: Input text

        Returns:
            numpy array of embeddings
        """
        return self.model.encode(text, show_progress_bar=False)

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        """
        Generate embeddings for multiple texts (batched for efficiency).

        Args:
            texts: List of input texts

        Returns:
            numpy array of shape (len(texts), embedding_dim)
        """
        if not texts:
            return np.array([])

        return self.model.encode(
            texts,
            show_progress_bar=len(texts) > 10,
            batch_size=32,
            convert_to_numpy=True
        )

    def embed_documents(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generate embeddings for document chunks.

        Args:
            documents: List of document dicts with 'content' key

        Returns:
            Documents with 'embedding' key added
        """
        if not documents:
            return documents

        # Extract texts
        texts = [doc["content"] for doc in documents]

        # Generate embeddings
        embeddings = self.embed_texts(texts)

        # Add embeddings to documents
        for i, doc in enumerate(documents):
            doc["embedding"] = embeddings[i].tolist()

        return documents

    def embed_query(self, query: str) -> np.ndarray:
        """
        Generate embedding for a search query.

        Args:
            query: Search query string

        Returns:
            numpy array of embeddings
        """
        return self.embed_text(query)

    def compute_similarity(
        self,
        query_embedding: np.ndarray,
        document_embeddings: np.ndarray
    ) -> np.ndarray:
        """
        Compute cosine similarity between query and documents.

        Args:
            query_embedding: Query embedding vector
            document_embeddings: Document embedding vectors

        Returns:
            Similarity scores
        """
        # Normalize vectors
        query_norm = query_embedding / np.linalg.norm(query_embedding)
        doc_norm = document_embeddings / np.linalg.norm(
            document_embeddings,
            axis=1,
            keepdims=True
        )

        # Compute cosine similarity
        similarities = np.dot(doc_norm, query_norm)
        return similarities

    @property
    def embedding_dimension(self) -> int:
        """Get the embedding dimension."""
        return self.dimension


# Singleton instance
_embedding_service = None


def get_embedding_service() -> EmbeddingService:
    """Get or create singleton embedding service."""
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service
