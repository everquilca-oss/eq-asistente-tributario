"""API del EQ Asistente Tributario (FastAPI). Corre en Render: uvicorn backend.api:app"""
import threading
import time
import uuid
from datetime import datetime

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from langchain_core.messages import HumanMessage
from langsmith import Client
from pydantic import BaseModel, Field

from backend.asistente import config, rag
from backend.asistente.agente import construir_grafo, memoria
from backend.asistente.evaluadores import cita_la_fuente, es_breve

app = FastAPI(title="EQ Asistente Tributario", version=config.VERSION,
              description="Asistente tributario de Ever Quilca Contadores y Abogados. Trazas en LangSmith.")

_grafo = None
_lock = threading.Lock()
_estado_admin = {"evaluaciones": {}, "metricas": None}


def grafo():
    global _grafo
    with _lock:
        if _grafo is None:
            rag.indexar()
            _grafo = construir_grafo(checkpointer=memoria())
    return _grafo


def verificar_clave(x_api_key: str = Header(default="")):
    if config.API_KEY and x_api_key != config.API_KEY:
        raise HTTPException(status_code=401, detail="Clave de API inválida")


class Consulta(BaseModel):
    pregunta: str = Field(..., examples=["¿Cuándo vence mi declaración de noviembre 2026? Mi RUC es 20600000013."])
    conversacion_id: str | None = None
    usuario: str = "anonimo"


class Feedback(BaseModel):
    run_id: str
    clave: str = "le_sirvio"
    puntaje: int = Field(..., ge=0, le=1)
    comentario: str | None = None


@app.get("/salud")
def salud():
    return {"estado": "ok", "agente": config.AGENT_ID, "entorno": config.AGENT_ENV, "version": config.VERSION,
            "modelo": config.MODELO, "proyecto_langsmith": config.PROYECTO_LANGSMITH,
            "hora": datetime.now().isoformat(timespec="seconds")}


def _evaluar_online(run_id: str, salida: dict):
    """Evaluación online: criterios de código aplicados a cada respuesta en producción."""
    try:
        client = Client()
        for ev in (cita_la_fuente, es_breve):
            r = ev(salida, {})
            client.create_feedback(run_id, key=r["key"], score=r["score"], feedback_source_type="model")
    except Exception as e:
        print(f"[online] no se registró el feedback: {e}")


@app.post("/consulta", dependencies=[Depends(verificar_clave)])
def consulta(c: Consulta, tareas: BackgroundTasks):
    conv = c.conversacion_id or str(uuid.uuid4())
    run_id = uuid.uuid4()
    t0 = time.time()
    res = grafo().invoke(
        {"messages": [HumanMessage(c.pregunta)]},
        config={
            "configurable": {"thread_id": conv},
            "run_id": run_id,
            "run_name": "consulta-web",
            "tags": [config.AGENT_ENV, config.VERSION],
            "metadata": {"usuario": c.usuario, "conversacion_id": conv, "version": config.VERSION,
                         "entorno": config.AGENT_ENV, "modelo": config.MODELO},
        },
    )
    nuevos = res["messages"]
    # herramientas usadas en este turno (después del último mensaje del usuario)
    ultimo_h = max(i for i, m in enumerate(nuevos) if m.type == "human")
    herramientas = [tc["name"] for m in nuevos[ultimo_h:] for tc in (getattr(m, "tool_calls", None) or [])]
    final = nuevos[-1].content
    final = final if isinstance(final, str) else " ".join(p.get("text", "") for p in final if isinstance(p, dict))
    salida = {"respuesta": final, "herramientas": herramientas}
    tareas.add_task(_evaluar_online, str(run_id), salida)
    return {**salida, "run_id": str(run_id), "conversacion_id": conv, "segundos": round(time.time() - t0, 2)}


@app.post("/feedback", dependencies=[Depends(verificar_clave)])
def feedback(f: Feedback):
    Client().create_feedback(f.run_id, key=f.clave, score=f.puntaje, comment=f.comentario, feedback_source_type="api")
    return {"ok": True}


# ---- Administración: evaluación y métricas corren en la nube con las claves de Render ----

def _correr_evaluacion(version):
    from evaluacion.evaluar import correr

    _estado_admin["evaluaciones"][version] = {"estado": "corriendo", "inicio": datetime.now().isoformat(timespec="seconds")}
    try:
        _estado_admin["evaluaciones"][version] = {"estado": "terminado", **correr(version)}
    except Exception as e:
        _estado_admin["evaluaciones"][version] = {"estado": "error", "detalle": str(e)[:500]}


@app.post("/admin/evaluar", dependencies=[Depends(verificar_clave)])
def admin_evaluar(tareas: BackgroundTasks, version: str = "v1"):
    if version not in ("v1", "v2"):
        raise HTTPException(400, "version debe ser v1 o v2")
    tareas.add_task(_correr_evaluacion, version)
    return {"ok": True, "mensaje": f"Experimento {version} iniciado. Consulta GET /admin/estado en unos minutos."}


@app.get("/admin/metricas", dependencies=[Depends(verificar_clave)])
def admin_metricas(dias: int = 7):
    from metricas.tablero import calcular

    _estado_admin["metricas"] = calcular(config.AGENT_ID, config.AGENT_ENV, dias)
    return _estado_admin["metricas"]


@app.get("/admin/estado", dependencies=[Depends(verificar_clave)])
def admin_estado():
    return _estado_admin
