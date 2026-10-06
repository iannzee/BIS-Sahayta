import os
from pathlib import Path
from pydantic import ConfigDict
from pydantic_settings import BaseSettings

# Absolute path to backend directory (where config.py lives under app/core)
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent

class Settings(BaseSettings):
    model_config = ConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

    PROJECT_NAME: str = "BIS Compliance Assistant"
    API_V1_STR: str = ""
    VERSION: str = "3.0.0"
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Auth
    API_KEY: str = "demo-key-123"

    # Bhashini translation
    BHASHINI_USER_ID: str = ""
    BHASHINI_API_KEY: str = ""
    BHASHINI_PIPELINE_ID: str = "64392f96daac500b55c543cd"
    BHASHINI_PIPELINE_URL: str = (
        "https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline"
    )

    # LLM providers
    LLM_PROVIDER: str = "mock"  # gemini | ollama | mock
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3"

    # Multi-model LLM routing (Gemini + Qwen 3B + Qwen 7B)
    # PERFORMANCE NOTE: BASE_URL defaults are intentionally blank.
    # A non-empty URL with an unreachable server causes a full 30s timeout on every request.
    # Leave blank (or unset) to immediately mark a model as unavailable without any network wait.
    LLM_DEFAULT_MODEL: str = "gemini"              # auto | gemini | qwen-3b | qwen-7b
    LLM_FALLBACK_ORDER: str = "qwen-3b,qwen-7b"   # comma-separated fallback chain
    LLM_REQUEST_TIMEOUT_SECONDS: int = 30          # local model HTTP timeout (seconds)
    LLM_LOCAL_MAX_CONCURRENCY: int = 2             # GPU semaphore (local models only)
    LLM_COOLDOWN_SECONDS: int = 60                 # skip Gemini after 429 for N seconds

    # Qwen 3B — via OpenAI-compatible endpoint (Ollama or llama.cpp)
    # Example with Ollama: ollama pull qwen2.5:3b && ollama serve
    QWEN3B_BASE_URL: str = ""                  # blank = unavailable (no timeout hit)
    QWEN3B_MODEL_NAME: str = "qwen2.5:3b"
    QWEN3B_API_KEY: str = ""

    # Qwen 7B — via OpenAI-compatible endpoint
    # Example with Ollama: ollama pull qwen2.5:7b && ollama serve
    QWEN7B_BASE_URL: str = ""                  # blank = unavailable (no timeout hit)
    QWEN7B_MODEL_NAME: str = "qwen2.5:7b"
    QWEN7B_API_KEY: str = ""

    # Legacy Gemma4 vars (kept for backward env-file compatibility — deprecated, not used by router)
    GEMMA4_BASE_URL: str = ""
    GEMMA4_MODEL_NAME: str = "gemma3:4b"
    GEMMA4_API_KEY: str = ""

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    CACHE_TTL_SECONDS: int = 300

    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # OCR
    OCR_PROVIDER: str = "mock"  # tesseract | paddleocr | mock
    TESSERACT_CMD: str = "tesseract"

    # Document storage
    UPLOAD_DIR: str = str(BACKEND_DIR / "uploads")
    MAX_UPLOAD_SIZE_MB: int = 20
    ALLOWED_MIME_TYPES: list[str] = [
        "application/pdf",
        "image/jpeg",
        "image/png",
        "image/tiff",
        "image/webp",
    ]

    # Vector store (FAISS) — default to backend/storage/vectorstore relative to config.py
    VECTORSTORE_PATH: str = str(BACKEND_DIR / "storage" / "vectorstore")
    EMBEDDING_MODEL: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    RAG_TOP_K: int = 5
    RAG_MIN_SCORE: float = 0.30

    # Chat session DB
    SESSION_DB_PATH: str = str(BACKEND_DIR / "sessions.db")


settings = Settings()
