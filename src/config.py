"""Project paths and model configuration. Only Groq needs credentials."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

CSV = ROOT / "data" / "faq_data_cleaned.csv"
INDEX = ROOT / "vector_store"
EMBEDDER = "sentence-transformers/all-MiniLM-L6-v2"
LOCAL_MODEL = "Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF"
MODEL_FILE = "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
PROVIDER = os.getenv("CAMPUSIQ_PROVIDER", "local").strip().lower()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
FALLBACK = "I could not find this information in the provided dataset."
TOP_K = 3
MIN_SCORE = 0.46
