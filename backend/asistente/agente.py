"""Grafo LangGraph del EQ Asistente Tributario: modelo + herramientas + memoria por conversación."""
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

from langchain_core.messages import SystemMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from . import config
from .herramientas import HERRAMIENTAS
from .instrucciones import INSTRUCCIONES


def crear_modelo(nombre: str | None = None):
    from langchain_google_genai import ChatGoogleGenerativeAI

    principal = ChatGoogleGenerativeAI(model=nombre or config.MODELO, google_api_key=config.GOOGLE_API_KEY,
                                       temperature=0, max_retries=2)
    if nombre:
        return principal
    # Baranda: si el modelo principal falla (503, cuota), responde el modelo de respaldo
    respaldo = ChatGoogleGenerativeAI(model=config.MODELO_RESPALDO, google_api_key=config.GOOGLE_API_KEY,
                                      temperature=0, max_retries=1)
    return principal.bind_tools(HERRAMIENTAS).with_fallbacks([respaldo.bind_tools(HERRAMIENTAS)])


def construir_grafo(version: str | None = None, modelo=None, checkpointer=None):
    version = version or config.VERSION
    llm = modelo if modelo is not None else crear_modelo()

    def agente(state: MessagesState):
        hoy = datetime.now(ZoneInfo("America/Lima")).strftime("%d/%m/%Y")
        sistema = SystemMessage(INSTRUCCIONES[version].format(hoy=hoy))
        return {"messages": [llm.invoke([sistema] + state["messages"])]}

    g = StateGraph(MessagesState)
    g.add_node("agente", agente)
    g.add_node("herramientas", ToolNode(HERRAMIENTAS))
    g.add_edge(START, "agente")
    g.add_conditional_edges("agente", tools_condition, {"tools": "herramientas", END: END})
    g.add_edge("herramientas", "agente")
    return g.compile(checkpointer=checkpointer, name=f"eq-asistente-tributario-{version}")


def memoria():
    """Memoria por conversación en SQLite (thread_id = id de la conversación)."""
    return SqliteSaver(sqlite3.connect(config.DB_PATH, check_same_thread=False))


# Grafo sin memoria para `langgraph dev` (el Agent Server pone su propia persistencia)
graph = None
try:
    if config.GOOGLE_API_KEY:
        graph = construir_grafo()
except Exception as e:  # pragma: no cover
    print(f"[agente] no se pudo construir el grafo para langgraph dev: {e}")
