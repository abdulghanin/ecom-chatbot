"""
Vector Store Service
Supports FAISS (local) and Pinecone (cloud) for document storage and retrieval.
"""

import os
import json
from typing import List, Dict, Any, Optional
from pathlib import Path
from abc import ABC, abstractmethod

import numpy as np

from services.embeddings import get_embedding_service


class BaseVectorStore(ABC):
    """Abstract base class for vector stores."""

    @abstractmethod
    async def add_documents(self, documents: List[Dict[str, Any]]) -> bool:
        """Add documents to the vector store."""
        pass

    @abstractmethod
    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict] = None
    ) -> List[Dict[str, Any]]:
        """Search for similar documents."""
        pass

    @abstractmethod
    async def delete_document(self, document_id: str) -> bool:
        """Delete a document from the store."""
        pass


class FAISSVectorStore(BaseVectorStore):
    """FAISS-based local vector store."""

    def __init__(self, index_path: Optional[str] = None):
        try:
            import faiss
            self.faiss = faiss
        except ImportError:
            raise ImportError("faiss-cpu not installed. Run: pip install faiss-cpu")

        self.embedding_service = get_embedding_service()
        self.index_path = Path(index_path or os.getenv("FAISS_INDEX_PATH", "./data/faiss_index"))
        self.index_path.parent.mkdir(parents=True, exist_ok=True)

        self.documents = []
        self.index = None

        # Load existing index if available
        self._load_index()

    def _load_index(self):
        """Load existing FAISS index from disk."""
        index_file = self.index_path / "index.faiss"
        docs_file = self.index_path / "documents.json"

        if index_file.exists() and docs_file.exists():
            try:
                self.index = self.faiss.read_index(str(index_file))
                with open(docs_file, 'r', encoding='utf-8') as f:
                    self.documents = json.load(f)
                print(f"Loaded FAISS index with {len(self.documents)} documents")
            except Exception as e:
                print(f"Failed to load existing index: {e}")
                self._create_new_index()
        else:
            self._create_new_index()

    def _create_new_index(self):
        """Create a new FAISS index."""
        dim = self.embedding_service.embedding_dimension
        # Using IndexFlatIP for cosine similarity (normalized vectors)
        self.index = self.faiss.IndexFlatIP(dim)
        self.documents = []
        print(f"Created new FAISS index (dim={dim})")

    def _save_index(self):
        """Save FAISS index to disk."""
        try:
            self.faiss.write_index(self.index, str(self.index_path / "index.faiss"))
            with open(self.index_path / "documents.json", 'w', encoding='utf-8') as f:
                json.dump(self.documents, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Failed to save index: {e}")

    async def add_documents(self, documents: List[Dict[str, Any]]) -> bool:
        """Add documents with embeddings to FAISS."""
        if not documents:
            return True

        try:
            # Generate embeddings if not present
            docs_with_embeddings = self.embedding_service.embed_documents(documents)

            # Extract embeddings and normalize for cosine similarity
            embeddings = np.array([doc["embedding"] for doc in docs_with_embeddings]).astype('float32')
            norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
            norms[norms == 0] = 1  # Avoid division by zero
            embeddings = embeddings / norms

            # Add to FAISS
            self.index.add(embeddings)

            # Store documents (without embeddings to save space)
            for doc in docs_with_embeddings:
                doc_copy = {k: v for k, v in doc.items() if k != "embedding"}
                self.documents.append(doc_copy)

            # Save to disk
            self._save_index()

            return True
        except Exception as e:
            print(f"Failed to add documents: {e}")
            return False

    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict] = None
    ) -> List[Dict[str, Any]]:
        """Search FAISS index for similar documents."""
        if self.index.ntotal == 0:
            return []

        try:
            # Generate query embedding
            query_embedding = self.embedding_service.embed_query(query)
            query_embedding = query_embedding.astype('float32').reshape(1, -1)

            # Normalize
            query_embedding = query_embedding / np.linalg.norm(query_embedding)

            # Search
            distances, indices = self.index.search(query_embedding, top_k)

            # Build results
            results = []
            for idx, score in zip(indices[0], distances[0]):
                if idx != -1 and idx < len(self.documents):
                    doc = self.documents[idx].copy()
                    doc["score"] = float(score)  # Cosine similarity score
                    results.append(doc)

            return results
        except Exception as e:
            print(f"Search failed: {e}")
            return []

    async def delete_document(self, document_id: str) -> bool:
        """Delete documents by ID (FAISS doesn't support deletion, so we rebuild)."""
        # FAISS doesn't support direct deletion; would need to rebuild
        # For now, just mark as deleted in documents list
        self.documents = [
            doc for doc in self.documents
            if doc.get("document_id") != document_id
        ]
        self._save_index()
        return True


class PineconeVectorStore(BaseVectorStore):
    """Pinecone cloud vector store."""

    def __init__(self):
        try:
            import pinecone
            self.pinecone = pinecone
        except ImportError:
            raise ImportError("pinecone-client not installed. Run: pip install pinecone-client")

        self.embedding_service = get_embedding_service()
        self.api_key = os.getenv("PINECONE_API_KEY")
        self.environment = os.getenv("PINECONE_ENVIRONMENT", "us-west1-gcp")
        self.index_name = os.getenv("PINECONE_INDEX_NAME", "rag-chatbot")

        if not self.api_key:
            raise ValueError("PINECONE_API_KEY not set")

        # Initialize Pinecone
        pinecone.init(api_key=self.api_key, environment=self.environment)

        # Create index if it doesn't exist
        if self.index_name not in pinecone.list_indexes():
            pinecone.create_index(
                name=self.index_name,
                dimension=self.embedding_service.embedding_dimension,
                metric="cosine"
            )

        self.index = pinecone.Index(self.index_name)
        print(f"Connected to Pinecone index: {self.index_name}")

    async def add_documents(self, documents: List[Dict[str, Any]]) -> bool:
        """Add documents to Pinecone."""
        if not documents:
            return True

        try:
            # Generate embeddings
            docs_with_embeddings = self.embedding_service.embed_documents(documents)

            # Prepare vectors for Pinecone
            vectors = []
            for doc in docs_with_embeddings:
                vector_id = f"{doc['document_id']}_{doc.get('chunk_index', 0)}"
                vectors.append((
                    vector_id,
                    doc["embedding"],
                    {k: v for k, v in doc.items() if k != "embedding"}
                ))

            # Upsert in batches
            batch_size = 100
            for i in range(0, len(vectors), batch_size):
                batch = vectors[i:i + batch_size]
                self.index.upsert(vectors=batch)

            return True
        except Exception as e:
            print(f"Failed to add documents to Pinecone: {e}")
            return False

    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict] = None
    ) -> List[Dict[str, Any]]:
        """Search Pinecone index."""
        try:
            # Generate query embedding
            query_embedding = self.embedding_service.embed_query(query).tolist()

            # Search
            results = self.index.query(
                vector=query_embedding,
                top_k=top_k,
                filter=filters,
                include_metadata=True
            )

            # Build response
            documents = []
            for match in results.matches:
                doc = match.metadata
                doc["score"] = match.score
                documents.append(doc)

            return documents
        except Exception as e:
            print(f"Pinecone search failed: {e}")
            return []

    async def delete_document(self, document_id: str) -> bool:
        """Delete documents from Pinecone."""
        try:
            # Delete all vectors with matching document_id prefix
            # This requires knowing all chunk IDs
            # For simplicity, delete by prefix pattern
            self.index.delete(ids=[f"{document_id}_*"])
            return True
        except Exception as e:
            print(f"Failed to delete from Pinecone: {e}")
            return False


class VectorStoreService:
    """Unified vector store service with automatic backend selection."""

    def __init__(self, backend: Optional[str] = None):
        """
        Initialize vector store service.

        Args:
            backend: 'faiss', 'pinecone', or None for auto
        """
        store_type = backend or os.getenv("VECTOR_STORE_TYPE", "faiss").lower()

        if store_type == "pinecone":
            self.store = PineconeVectorStore()
        else:
            self.store = FAISSVectorStore()

        self.store_type = store_type

    async def add_documents(self, documents: List[Dict[str, Any]]) -> bool:
        """Add documents to the store."""
        return await self.store.add_documents(documents)

    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict] = None
    ) -> List[Dict[str, Any]]:
        """Search the store."""
        return await self.store.search(query, top_k, filters)

    async def delete_document(self, document_id: str) -> bool:
        """Delete a document."""
        return await self.store.delete_document(document_id)

    def get_stats(self) -> Dict[str, Any]:
        """Get store statistics."""
        if self.store_type == "faiss":
            return {
                "type": "faiss",
                "total_documents": len(self.store.documents),
                "index_size": self.store.index.ntotal
            }
        else:
            stats = self.store.index.describe_index_stats()
            return {
                "type": "pinecone",
                "total_vectors": stats.total_vector_count,
                "dimension": stats.dimension
            }
