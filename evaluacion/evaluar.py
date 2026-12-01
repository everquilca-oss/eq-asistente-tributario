"""Experimento offline en LangSmith: corre el agente sobre el dataset y aplica los criterios.

Uso local:   python -m evaluacion.evaluar v1     (o v2)
En la nube:  POST /admin/evaluar?version=v1  (corre en Render con las claves guardadas allí)
"""
import os
import sys
import time
import uuid

from langchain_core.messages import HumanMessage
from langsmith import Client, evaluate

from backend.asistente import config
from backend.asistente.agente import construir_grafo, crear_modelo
from backend.asistente.evaluadores import EVALUADORES_CODIGO, correccion_juez
from evaluacion.dataset import crear_o_actualizar

PAUSA_S = float(os.getenv("EVAL_PAUSA_S", "12"))


def objetivo_para(version: str):
    grafo = construir_grafo(version=version)

    def objetivo(inputs: dict) -> dict:
        # El plan gratuito permite 15 solicitudes por minuto: se espaciaron los ejemplos y se reintenta ante un 429
        time.sleep(PAUSA_S)
        for intento in range(3):
            try:
                res = grafo.invoke({"messages": [HumanMessage(inputs["pregunta"])]},
                                   config={"configurable": {"thread_id": str(uuid.uuid4())}})
                break
            except Exception as e:
                if "429" not in str(e) or intento == 2:
                    raise
                time.sleep(30)
        herramientas = [tc["name"] for m in res["messages"] for tc in (getattr(m, "tool_calls", None) or [])]
        final = res["messages"][-1].content
        final = final if isinstance(final, str) else " ".join(p.get("text", "") for p in final if isinstance(p, dict))
        return {"respuesta": final, "herramientas": herramientas}

    return objetivo


def correr(version: str = "v1") -> dict:
    client = Client()
    dataset = crear_o_actualizar(client)
    juez = crear_modelo(config.MODELO_RESPALDO)
    resultados = evaluate(
        objetivo_para(version),
        data=dataset,
        evaluators=EVALUADORES_CODIGO + [correccion_juez(juez)],
        experiment_prefix=f"eq-asistente-{version}",
        metadata={"version": version, "modelo": config.MODELO},
        max_concurrency=1,
        client=client,
    )
    # Promedio por criterio
    sumas, cuentas = {}, {}
    for fila in resultados:
        for r in fila["evaluation_results"]["results"]:
            if r.score is not None:
                sumas[r.key] = sumas.get(r.key, 0) + r.score
                cuentas[r.key] = cuentas.get(r.key, 0) + 1
    promedios = {k: round(100 * sumas[k] / cuentas[k], 1) for k in sumas}
    return {"version": version, "experimento": resultados.experiment_name, "promedios_pct": promedios}


if __name__ == "__main__":
    print(correr(sys.argv[1] if len(sys.argv) > 1 else "v1"))
