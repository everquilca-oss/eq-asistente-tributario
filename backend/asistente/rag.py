"""Base vectorial mínima en SQLite: fragmentos de los documentos de la firma con sus embeddings.

Si no hay embeddings disponibles (sin clave o cuota agotada), usa búsqueda por palabras
para que el agente siga respondiendo: es una baranda de confiabilidad.
"""
import json
import math
import re
import sqlite3
import unicodedata

from . import config

_TABLA = "fragmentos"


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _fragmentar(texto: str, archivo: str):
    """Corta cada documento por secciones (##) y guarda el título del documento en cada fragmento."""
    titulo = texto.splitlines()[0].lstrip("# ").strip()
    partes = re.split(r"\n(?=## )", texto)
    for p in partes:
        p = p.strip()
        if len(p) > 40:
            yield {"archivo": archivo, "texto": f"{titulo}\n{p}" if not p.startswith("# ") else p}


def _embeddings():
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    return GoogleGenerativeAIEmbeddings(model=config.MODELO_EMBEDDINGS, google_api_key=config.GOOGLE_API_KEY)


def _con():
    con = sqlite3.connect(config.DB_PATH)
    con.execute(f"CREATE TABLE IF NOT EXISTS {_TABLA} (id INTEGER PRIMARY KEY, archivo TEXT, texto TEXT, vector TEXT)")
    return con


def indexar(forzar: bool = False) -> int:
    """Carga los .md de documentos/ en la base vectorial. Devuelve el número de fragmentos."""
    con = _con()
    n = con.execute(f"SELECT COUNT(*) FROM {_TABLA}").fetchone()[0]
    if n and not forzar:
        return n
    con.execute(f"DELETE FROM {_TABLA}")
    frags = [f for doc in sorted(config.DOCUMENTOS.glob("*.md")) for f in _fragmentar(doc.read_text("utf-8"), doc.name)]
    vectores = [None] * len(frags)
    if config.GOOGLE_API_KEY:
        try:
            vectores = _embeddings().embed_documents([f["texto"] for f in frags])
        except Exception as e:  # sin cuota: queda la búsqueda por palabras
            print(f"[rag] embeddings no disponibles: {e}")
    for f, v in zip(frags, vectores):
        con.execute(f"INSERT INTO {_TABLA} (archivo, texto, vector) VALUES (?,?,?)", (f["archivo"], f["texto"], json.dumps(v) if v else None))
    con.commit()
    return len(frags)


def _coseno(a, b):
    num = sum(x * y for x, y in zip(a, b))
    den = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return num / den if den else 0.0


def _palabras(consulta, texto):
    """Respaldo sin embeddings: coincidencia de raíces (6 letras), con más peso a las palabras largas."""
    q = set(w[:6] for w in re.findall(r"\w{4,}", _norm(consulta)))
    t = _norm(texto)
    total = sum(len(w) for w in q) or 1
    return sum(len(w) * min(t.count(w), 3) for w in q if w in t) / (3 * total)


def buscar(consulta: str, k: int = 3):
    indexar()
    filas = _con().execute(f"SELECT archivo, texto, vector FROM {_TABLA}").fetchall()
    qv = None
    if config.GOOGLE_API_KEY and any(f[2] for f in filas):
        try:
            qv = _embeddings().embed_query(consulta)
        except Exception as e:
            print(f"[rag] consulta sin embeddings: {e}")
    puntuados = []
    for archivo, texto, vector in filas:
        s = _coseno(qv, json.loads(vector)) if (qv and vector) else _palabras(consulta, texto)
        puntuados.append((s, archivo, texto))
    puntuados.sort(reverse=True)
    return [{"archivo": a, "texto": t, "puntaje": round(s, 3)} for s, a, t in puntuados[:k]]
