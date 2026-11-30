"""Configuración del agente leída de variables de entorno (.env en local, panel de Render en la nube)."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except ImportError:  # python-dotenv es opcional
    pass

BASE = Path(__file__).resolve().parent
DOCUMENTOS = BASE / "documentos"
DATOS = BASE / "datos"
DB_PATH = Path(os.getenv("DB_PATH", BASE.parents[1] / "memoria.db"))

# Modelo
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
MODELO = os.getenv("MODELO", "gemini-3.5-flash-lite")
MODELO_RESPALDO = os.getenv("MODELO_RESPALDO", "gemini-3.1-flash-lite")
MODELO_EMBEDDINGS = os.getenv("MODELO_EMBEDDINGS", "models/gemini-embedding-001")

# Versión del agente (v1 = instrucciones originales, v2 = optimizadas)
VERSION = os.getenv("AGENTE_VERSION", "v2")

# LangSmith: LANGSMITH_AGENT_ID + LANGSMITH_AGENT_ENVIRONMENT direccionan las trazas al agente y su entorno.
# No se define LANGSMITH_PROJECT: si se definen ambos, el SDK no traza (conflicto de destino).
AGENT_ID = os.getenv("LANGSMITH_AGENT_ID", "eq-asistente-tributario")
AGENT_ENV = os.getenv("LANGSMITH_AGENT_ENVIRONMENT", "local")
os.environ.setdefault("LANGSMITH_AGENT_ID", AGENT_ID)
os.environ.setdefault("LANGSMITH_AGENT_ENVIRONMENT", AGENT_ENV)
os.environ.pop("LANGSMITH_PROJECT", None)
PROYECTO_LANGSMITH = f"{AGENT_ID} · {AGENT_ENV}"

# Seguridad de la API
API_KEY = os.getenv("API_KEY", "")
