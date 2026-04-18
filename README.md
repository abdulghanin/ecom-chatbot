# AI Chatbot with RAG (Production-Ready)

A full-stack, production-ready AI chatbot system using advanced LLMs and Retrieval-Augmented Generation (RAG), without relying on OpenAI APIs. The system is scalable, fast, and deployable for real-world business use.

## Features

- **Intelligent RAG Pipeline**: Retrieves relevant documents and generates accurate answers
- **Multi-LLM Support**: Groq (primary), Ollama (local fallback), Gemini (optional)
- **Flexible Embeddings**: HuggingFace sentence-transformers
- **Vector Database**: FAISS (local) or Pinecone (cloud)
- **Modern UI**: Next.js 15 with Tailwind CSS
- **Document Ingestion**: PDF, TXT, DOCX, Markdown, URLs
- **Production Ready**: Docker, CI/CD, AWS EC2, Vercel

## Architecture

```
User Query → Frontend (Next.js) → Backend (FastAPI)
                                      ↓
                          Vector Store Search (FAISS/Pinecone)
                                      ↓
                          LLM Generation (Groq/Ollama/Gemini)
                                      ↓
                              Response
```

## Tech Stack

### Backend
- **Python** with FastAPI
- **LangChain** for RAG pipeline
- **LLM Providers**: Groq, Ollama, Gemini
- **Embeddings**: HuggingFace (all-MiniLM-L6-v2)
- **Vector DB**: FAISS (local) / Pinecone (cloud)

### Frontend
- **Next.js 15** with App Router
- **React** 18 with TypeScript
- **Tailwind CSS** for styling
- **React Markdown** for message rendering

### DevOps
- **Docker** for containerization
- **GitHub Actions** for CI/CD
- **AWS EC2** for backend hosting
- **Vercel** for frontend hosting

## Quick Start

### Prerequisites
- Python 3.9+
- Node.js 18+
- Docker (optional)
- Groq API key (or Ollama for local)

### 1. Clone and Setup

```bash
git clone <repository-url>
cd rag-chatbot
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Copy environment file
cp .env.example .env

# Edit .env with your API keys
# Required: GROQ_API_KEY
```

### 3. Frontend Setup

```bash
cd frontend
npm install

# Create .env.local
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local
```

### 4. Run Development Servers

```bash
# Terminal 1 - Backend
cd backend
uvicorn main:app --reload

# Terminal 2 - Frontend
cd frontend
npm run dev
```

Visit `http://localhost:3000` to use the chatbot.

## Environment Variables

### Backend (.env)

```env
# Required
GROQ_API_KEY=your_groq_api_key

# LLM Configuration
MODEL=llama-3.3-70b-versatile
TEMPERATURE=0.7
MAX_TOKENS=4096

# Vector Store (faiss or pinecone)
VECTOR_STORE_TYPE=faiss
FAISS_INDEX_PATH=./data/faiss_index

# Optional: Pinecone
PINECONE_API_KEY=
PINECONE_ENVIRONMENT=us-west1-gcp
PINECONE_INDEX_NAME=rag-chatbot

# Optional: Google Gemini
GOOGLE_API_KEY=

# Optional: Ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama2

# API Settings
API_HOST=0.0.0.0
API_PORT=8000
```

### Frontend (.env.local)

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/chat` | POST | Send chat message |
| `/api/v1/ingest` | POST | Upload documents |
| `/health` | GET | Health check |

### Chat Request

```json
{
  "message": "What is the refund policy?",
  "session_id": "optional-session-id",
  "stream": false
}
```

### Chat Response

```json
{
  "response": "Based on the documentation...",
  "sources": [
    {
      "source": "refund_policy.pdf",
      "score": 0.92,
      "content": "..."
    }
  ],
  "session_id": "session-id",
  "tokens_used": 245
}
```

## Docker Deployment

### Build and Run

```bash
# Build and start all services
docker-compose up --build

# Or run in background
docker-compose up -d
```

### Backend Only

```bash
cd backend
docker build -t rag-chatbot-backend -f ../docker/Dockerfile ..
docker run -p 8000:8000 --env-file .env rag-chatbot-backend
```

## Production Deployment

### AWS EC2 (Backend)

1. Launch EC2 instance (Ubuntu 22.04, t2.medium+)
2. Install Docker and Docker Compose
3. Clone repository
4. Create `.env` with production values
5. Run `docker-compose -f docker/docker-compose.yml up -d`

### Vercel (Frontend)

1. Connect GitHub repo to Vercel
2. Set environment variable: `NEXT_PUBLIC_API_URL=https://your-api-domain.com`
3. Deploy

### CI/CD (GitHub Actions)

The included workflow automatically:
- Deploys frontend to Vercel on push to main
- Deploys backend to AWS EC2 via SSH

Required secrets:
- `VERCEL_TOKEN`
- `AWS_HOST`
- `AWS_USERNAME`
- `AWS_SSH_KEY`

## Document Ingestion

### Via API

```bash
# Upload file
curl -X POST -F "file=@document.pdf" http://localhost:8000/api/v1/ingest

# Scrape URL
curl -X POST -F "url=https://example.com" http://localhost:8000/api/v1/ingest

# Raw text
curl -X POST -F "text=Your text here" http://localhost:8000/api/v1/ingest
```

### Supported Formats
- PDF (.pdf)
- Text (.txt, .md)
- Word (.docx)
- URLs (web scraping)
- Raw text

## LLM Provider Priority

The system automatically falls through providers:

1. **Groq** (primary) - Fast, production-grade API
2. **Gemini** (optional) - Google AI alternative
3. **Ollama** (local fallback) - Self-hosted models

## Monitoring

- Health check: `GET /health`
- Vector store stats: Check logs on startup
- API logs: `docker logs rag-chatbot-backend`

## Troubleshooting

### "No LLM providers available"
- Check `GROQ_API_KEY` is set
- Or ensure Ollama is running locally

### "Vector store not initialized"
- Check FAISS directory permissions
- Or verify Pinecone credentials

### Frontend can't connect to backend
- Verify `NEXT_PUBLIC_API_URL` is correct
- Check CORS settings in backend
- Ensure backend is running

## Development

### Backend Tests
```bash
cd backend
pytest
```

### Frontend Tests
```bash
cd frontend
npm test
```

## Security Considerations

- Store API keys in environment variables, never in code
- Use HTTPS in production
- Validate all user inputs
- CORS is configured but review for your use case
- Implement rate limiting for production

## License

MIT

## Contributing

1. Fork the repository
2. Create a feature branch
3. Submit a pull request

## Support

For issues and questions, please use GitHub Issues.
