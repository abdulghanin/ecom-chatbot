"""
Document Processor Service
Handles loading, parsing, and chunking documents from various sources.
"""

import os
import re
from pathlib import Path
from typing import List, Dict, Any
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup


class DocumentProcessor:
    """
    Process documents from files, URLs, and raw text.
    Supports PDF, TXT, DOCX, Markdown, and HTML.
    """

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        """
        Initialize document processor.

        Args:
            chunk_size: Size of each text chunk (tokens/characters)
            chunk_overlap: Overlap between chunks
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(self, text: str, source: str = "unknown") -> List[Dict[str, Any]]:
        """
        Split text into overlapping chunks.

        Args:
            text: Full text content
            source: Source identifier

        Returns:
            List of chunk dictionaries
        """
        # Clean text
        text = self._clean_text(text)

        if len(text) <= self.chunk_size:
            return [{
                "content": text,
                "source": source,
                "chunk_index": 0,
                "char_count": len(text)
            }]

        chunks = []
        start = 0
        chunk_index = 0

        while start < len(text):
            # Find chunk boundary
            end = start + self.chunk_size

            if end >= len(text):
                # Last chunk
                chunk_text = text[start:]
            else:
                # Try to break at sentence or word boundary
                chunk_text = text[start:end]

                # Look for sentence ending
                sentence_end = self._find_sentence_end(chunk_text)
                if sentence_end > len(chunk_text) * 0.7:  # If found in latter part
                    end = start + sentence_end
                    chunk_text = text[start:end]
                else:
                    # Try word boundary
                    word_boundary = chunk_text.rfind(" ", int(len(chunk_text) * 0.8))
                    if word_boundary > 0:
                        end = start + word_boundary
                        chunk_text = text[start:end]

            chunks.append({
                "content": chunk_text.strip(),
                "source": source,
                "chunk_index": chunk_index,
                "char_count": len(chunk_text)
            })

            # Move start with overlap
            start = end - self.chunk_overlap
            chunk_index += 1

        # Add document IDs
        for i, chunk in enumerate(chunks):
            chunk["document_id"] = f"{source}_{i}"

        return chunks

    def _clean_text(self, text: str) -> str:
        """Clean and normalize text."""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove control characters
        text = re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f]', '', text)
        return text.strip()

    def _find_sentence_end(self, text: str) -> int:
        """Find the end of the last complete sentence."""
        # Look for sentence endings followed by space or end
        endings = ['. ', '! ', '? ', '.)', '."', '.)']
        last_end = -1

        for ending in endings:
            pos = text.rfind(ending)
            if pos > last_end:
                last_end = pos + len(ending.rstrip())

        return last_end

    async def process_file(self, file_path: str, document_id: str) -> List[Dict[str, Any]]:
        """
        Process a file and return chunks.

        Args:
            file_path: Path to the file
            document_id: Unique document identifier

        Returns:
            List of document chunks
        """
        path = Path(file_path)
        ext = path.suffix.lower()

        # Extract text based on file type
        if ext == '.pdf':
            text = self._read_pdf(file_path)
        elif ext == '.docx':
            text = self._read_docx(file_path)
        elif ext in ['.txt', '.md', '.markdown']:
            text = self._read_text(file_path)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

        if not text or not text.strip():
            return []

        return self.chunk_text(text, source=str(path.name))

    def _read_pdf(self, file_path: str) -> str:
        """Extract text from PDF."""
        try:
            from pypdf import PdfReader

            reader = PdfReader(file_path)
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
            return text
        except Exception as e:
            print(f"Error reading PDF: {e}")
            return ""

    def _read_docx(self, file_path: str) -> str:
        """Extract text from DOCX."""
        try:
            from docx import Document

            doc = Document(file_path)
            text = "\n".join([para.text for para in doc.paragraphs])
            return text
        except Exception as e:
            print(f"Error reading DOCX: {e}")
            return ""

    def _read_text(self, file_path: str) -> str:
        """Read text file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            # Try with different encoding
            with open(file_path, 'r', encoding='latin-1') as f:
                return f.read()
        except Exception as e:
            print(f"Error reading text file: {e}")
            return ""

    async def process_url(self, url: str, document_id: str) -> List[Dict[str, Any]]:
        """
        Scrape and process a URL.

        Args:
            url: URL to scrape
            document_id: Unique document identifier

        Returns:
            List of document chunks
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=30.0)
                response.raise_for_status()

                # Parse HTML
                soup = BeautifulSoup(response.text, 'html.parser')

                # Remove script and style elements
                for script in soup(["script", "style", "nav", "footer", "header"]):
                    script.decompose()

                # Extract text
                text = soup.get_text(separator='\n', strip=True)

                # Clean up
                lines = [line.strip() for line in text.split('\n') if line.strip()]
                text = '\n'.join(lines)

                if not text:
                    return []

                return self.chunk_text(text, source=url)

        except Exception as e:
            print(f"Error processing URL {url}: {e}")
            return []

    def process_text(self, text: str, document_id: str) -> List[Dict[str, Any]]:
        """
        Process raw text.

        Args:
            text: Raw text content
            document_id: Unique document identifier

        Returns:
            List of document chunks
        """
        if not text or not text.strip():
            return []

        chunks = self.chunk_text(text, source=f"text_{document_id}")

        # Update document IDs
        for i, chunk in enumerate(chunks):
            chunk["document_id"] = document_id

        return chunks
