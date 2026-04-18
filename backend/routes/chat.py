"""
Chat API routes for the RAG Chatbot.
Handles chat messages, document ingestion, and health checks.
"""

import os
import uuid
from typing import List, Optional
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks, Request
from pydantic import BaseModel, Field

from services.rag_pipeline import RAGPipeline
from services.llm_provider import LLMProvider
from services.vector_store import VectorStoreService
from services.embeddings import EmbeddingService

router = APIRouter()


class ChatRequest(BaseModel):
    """Chat request model."""
    message: str = Field(..., min_length=1, max_length=4000, description="User message")
    session_id: Optional[str] = Field(default=None, description="Session ID for chat history")
    stream: bool = Field(default=False, description="Enable streaming response")


class ChatResponse(BaseModel):
    """Chat response model."""
    response: str
    sources: Optional[List[dict]] = None
    session_id: str
    tokens_used: Optional[int] = None


class IngestResponse(BaseModel):
    """Document ingestion response model."""
    success: bool
    document_id: str
    chunks_processed: int
    message: str


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: Request, chat_request: ChatRequest):
    """
    Process a chat message with RAG.

    - Retrieves relevant context from vector store
    - Generates response using configured LLM
    - Maintains conversation history
    """
    try:
        # Get vector store from app state
        vector_store = request.app.state.vector_store
        if vector_store is None:
            raise HTTPException(status_code=503, detail="Vector store not initialized")

        # Generate session ID if not provided
        session_id = chat_request.session_id or str(uuid.uuid4())

        # Initialize RAG pipeline
        rag = RAGPipeline(vector_store)

        # Generate response
        result = await rag.generate_response(
            query=chat_request.message,
            session_id=session_id
        )

        return ChatResponse(
            response=result["response"],
            sources=result.get("sources", []),
            session_id=session_id,
            tokens_used=result.get("tokens_used")
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat processing failed: {str(e)}")


@router.post("/ingest", response_model=IngestResponse)
async def ingest_document(
    request: Request,
    background_tasks: BackgroundTasks,
    file: Optional[UploadFile] = File(None),
    url: Optional[str] = Form(None),
    text: Optional[str] = Form(None)
):
    """
    Ingest a document into the vector store.

    Supports:
    - File upload (PDF, TXT, DOCX)
    - URL scraping
    - Raw text input
    """
    try:
        # Get vector store from app state
        vector_store = request.app.state.vector_store
        if vector_store is None:
            raise HTTPException(status_code=503, detail="Vector store not initialized")

        # Validate input
        if not any([file, url, text]):
            raise HTTPException(status_code=400, detail="Provide file, url, or text")

        document_id = str(uuid.uuid4())
        chunks_processed = 0

        # Process file upload
        if file:
            allowed_extensions = {'.pdf', '.txt', '.docx', '.md'}
            file_ext = Path(file.filename).suffix.lower()

            if file_ext not in allowed_extensions:
                raise HTTPException(
                    status_code=400,
                    detail=f"Unsupported file type: {file_ext}"
                )

            # Save uploaded file
            upload_dir = Path(os.getenv("UPLOAD_DIR", "./data/uploads"))
            upload_dir.mkdir(parents=True, exist_ok=True)

            file_path = upload_dir / f"{document_id}{file_ext}"

            with open(file_path, "wb") as f:
                content = await file.read()
                f.write(content)

            # Process in background
            background_tasks.add_task(
                process_file_task,
                str(file_path),
                document_id,
                vector_store
            )

            return IngestResponse(
                success=True,
                document_id=document_id,
                chunks_processed=0,
                message="File upload accepted, processing in background"
            )

        # Process URL
        elif url:
            background_tasks.add_task(
                process_url_task,
                url,
                document_id,
                vector_store
            )

            return IngestResponse(
                success=True,
                document_id=document_id,
                chunks_processed=0,
                message="URL accepted, processing in background"
            )

        # Process raw text
        elif text:
            chunks_processed = await process_text(text, document_id, vector_store)

            return IngestResponse(
                success=True,
                document_id=document_id,
                chunks_processed=chunks_processed,
                message=f"Text processed successfully: {chunks_processed} chunks created"
            )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")


@router.get("/sessions/{session_id}/history")
async def get_chat_history(session_id: str):
    """Get chat history for a specific session."""
    # TODO: Implement chat history persistence
    return {
        "session_id": session_id,
        "messages": []
    }


@router.delete("/sessions/{session_id}")
async def clear_session(session_id: str):
    """Clear chat history for a specific session."""
    # TODO: Implement session cleanup
    return {"message": "Session cleared", "session_id": session_id}


# Background task functions
async def process_file_task(file_path: str, document_id: str, vector_store: VectorStoreService):
    """Process uploaded file in background."""
    try:
        from services.document_processor import DocumentProcessor

        processor = DocumentProcessor()
        chunks = await processor.process_file(file_path, document_id)

        if chunks:
            await vector_store.add_documents(chunks)

        print(f"✅ Processed file {document_id}: {len(chunks)} chunks")
    except Exception as e:
        print(f"❌ Failed to process file {document_id}: {e}")


async def process_url_task(url: str, document_id: str, vector_store: VectorStoreService):
    """Process URL in background."""
    try:
        from services.document_processor import DocumentProcessor

        processor = DocumentProcessor()
        chunks = await processor.process_url(url, document_id)

        if chunks:
            await vector_store.add_documents(chunks)

        print(f"✅ Processed URL {document_id}: {len(chunks)} chunks")
    except Exception as e:
        print(f"❌ Failed to process URL {document_id}: {e}")


async def process_text(text: str, document_id: str, vector_store: VectorStoreService) -> int:
    """Process raw text."""
    from services.document_processor import DocumentProcessor

    processor = DocumentProcessor()
    chunks = processor.process_text(text, document_id)

    if chunks:
        await vector_store.add_documents(chunks)

    return len(chunks)
