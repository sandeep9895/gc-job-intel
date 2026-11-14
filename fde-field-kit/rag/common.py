"""Shared settings for the recruiter help-desk RAG."""
import pg8000.dbapi
from google import genai

PROJECT = "gc-job-intel"
LOCATION = "us-central1"      # embeddings
GEN_LOCATION = "global"       # Gemini generation models are served from the global endpoint
EMBED_MODEL = "text-embedding-005"
DIMENSIONS = 768


def client(location=LOCATION):
    return genai.Client(vertexai=True, project=PROJECT, location=location)


def to_vector(values):
    """pgvector accepts a text literal like [0.1,0.2,...]."""
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"


def connect():
    """Local pgvector container. pg8000 is pure Python, so no native DLLs are loaded."""
    return pg8000.dbapi.connect(
        user="postgres", password="local", host="127.0.0.1", port=5432, database="postgres"
    )
