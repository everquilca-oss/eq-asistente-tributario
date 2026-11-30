"""Métricas de producción leídas de LangSmith: uso, latencia, errores, tokens, costo y calidad."""
from datetime import datetime, timedelta, timezone

from langsmith import Client

# Precio de referencia por millón de tokens (USD) del modelo Flash-Lite (referencial).
# En el plan gratuito de Google AI Studio el costo real es 0; se informa como referencia.
PRECIO_ENTRADA = 0.30
PRECIO_SALIDA = 2.50


def _pct(valores, p):
    if not valores:
        return None
    v = sorted(valores)
    return round(v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))], 2)


def proyecto_del_entorno(client: Client, agente: str, entorno: str) -> str:
    """El entorno de un agente en LangSmith guarda sus trazas en un proyecto (tracer session)."""
    ag = client.agents.retrieve(agente)
    for env in ag.environments:
        if env.environment.lower() == entorno.lower():
            return env.tracer_session_name
    raise ValueError(f"El agente {agente} no tiene el entorno {entorno} en LangSmith todavía.")


def calcular(agente: str, entorno: str = "production", dias: int = 7) -> dict:
    client = Client()
    proyecto = proyecto_del_entorno(client, agente, entorno)
    desde = datetime.now(timezone.utc) - timedelta(days=dias)
    runs = list(client.list_runs(project_name=proyecto, is_root=True, start_time=desde))
    latencias = [(r.end_time - r.start_time).total_seconds() for r in runs if r.end_time]
    errores = [r for r in runs if r.error]
    t_in = sum((r.prompt_tokens or 0) for r in runs)
    t_out = sum((r.completion_tokens or 0) for r in runs)
    costo = t_in / 1e6 * PRECIO_ENTRADA + t_out / 1e6 * PRECIO_SALIDA
    fb = {}
    for clave in ("le_sirvio", "cita_la_fuente", "es_breve"):
        notas = [f.score for f in client.list_feedback(run_ids=[r.id for r in runs], feedback_key=[clave]) if f.score is not None] if runs else []
        fb[clave] = {"promedio_pct": round(100 * sum(notas) / len(notas), 1) if notas else None, "n": len(notas)}
    n = len(runs)
    return {
        "agente": agente, "entorno": entorno, "proyecto": proyecto,
        "periodo": f"{desde.date()} a {datetime.now(timezone.utc).date()}",
        "consultas": n,
        "latencia_p50_s": _pct(latencias, 50),
        "latencia_p95_s": _pct(latencias, 95),
        "ejecuciones_con_error": len(errores),
        "tasa_error_pct": round(100 * len(errores) / n, 1) if n else None,
        "errores_ejemplo": [str(r.error)[:160] for r in errores[:3]],
        "tokens_entrada": t_in,
        "tokens_salida": t_out,
        "tokens_promedio_por_consulta": round((t_in + t_out) / n) if n else None,
        "costo_referencial_usd": round(costo, 4),
        "costo_referencial_por_1000_consultas_usd": round(1000 * costo / n, 2) if n else None,
        "calidad": fb,
    }
