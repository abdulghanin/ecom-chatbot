"""
Script to ingest products.txt into the vector store.
Run this once to load the e-commerce catalog.
"""

import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from services.vector_store import VectorStoreService
from services.document_processor import DocumentProcessor


async def ingest_products():
    """Ingest products.txt into the vector store."""
    print("Ingesting products...")

    # Initialize services
    vector_store = VectorStoreService()
    processor = DocumentProcessor(chunk_size=800, chunk_overlap=100)

    # Path to products file
    products_path = Path(__file__).parent.parent / "data" / "documents" / "products.txt"

    if not products_path.exists():
        print(f"Products file not found: {products_path}")
        return

    print(f"Reading: {products_path}")

    # Process the file
    chunks = await processor.process_file(str(products_path), "products_catalog")

    if not chunks:
        print("No chunks created from products file")
        return

    print(f"Created {len(chunks)} chunks")

    # Add to vector store
    success = await vector_store.add_documents(chunks)

    if success:
        print(f"Successfully ingested {len(chunks)} product chunks!")
        stats = vector_store.get_stats()
        print(f"Vector store stats: {stats}")
    else:
        print("Failed to ingest products")


if __name__ == "__main__":
    asyncio.run(ingest_products())
