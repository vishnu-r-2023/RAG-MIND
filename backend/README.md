# AI Document Search & RAG Chatbot Backend

Production-oriented FastAPI backend for document ingestion, semantic search, and RAG chat over private files.

## Features
- JWT authentication
- PDF, DOCX, and TXT upload support
- Text extraction, cleanup, and chunking
- Sentence-transformers embeddings
- ChromaDB vector storage and similarity search
- RAG chat with source citations
- Conversation history persistence
- SSE streaming endpoint
- Structured logging
- SQLite for development, PostgreSQL-ready configuration

## Quick Start
1. Create and activate a Python 3.13 environment.
2. Install dependencies:
   ```bash
   py -m pip install -r requirements.txt
   ```
3. Copy environment variables if needed and run the app:
   ```bash
   py -m uvicorn app.main:app --reload
   ```

## API
- `POST /auth/register`
- `POST /auth/login`
- `POST /upload`
- `POST /search`
- `POST /chat`
- `POST /chat/stream`
- `GET /history`
- `DELETE /history/{id}`

## Testing
Run:
```bash
py -m pytest --cov=app --cov-report=term-missing
```
