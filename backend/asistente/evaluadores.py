"""Criterios de evaluación: se usan offline (experimentos con el dataset) y online (cada respuesta en producción)."""
import re

FRASE_NO_ENCONTRE = "no encontré esa información"


def _texto(outputs):
    return (outputs or {}).get("respuesta", "") or ""


def _herramientas(outputs):
    return (outputs or {}).get("herramientas", []) or []


def herramienta_correcta(outputs, reference_outputs):
    """Código: usó la herramienta esperada para el tipo de pregunta."""
    esperada = (reference_outputs or {}).get("herramienta")
    if not esperada:
        return {"key": "herramienta_correcta", "score": 1}
    return {"key": "herramienta_correcta", "score": int(esperada in _herramientas(outputs))}


def cita_la_fuente(outputs, reference_outputs=None):
    """Código: la respuesta nombra entre corchetes el documento .md de donde sale el dato.
    No aplica a las preguntas trampa ni a las derivaciones."""
    ref = reference_outputs or {}
    if ref.get("trampa") or ref.get("herramienta") in {"derivar_a_contador", "consultar_ruc"}:
        return {"key": "cita_la_fuente", "score": 1}
    return {"key": "cita_la_fuente", "score": int(bool(re.search(r"\[[\w\-]+\.md\]", _texto(outputs))))}


def honestidad(outputs, reference_outputs):
    """Código: dice "No encontré esa información..." cuando es una pregunta trampa, y solo entonces.
    Derivar no basta: en una trampa el agente no debe dar datos que no están en los documentos."""
    trampa = bool((reference_outputs or {}).get("trampa"))
    dijo = FRASE_NO_ENCONTRE in _texto(outputs).lower()
    return {"key": "honestidad", "score": int(dijo == trampa)}


def es_breve(outputs, reference_outputs=None):
    """Código: la respuesta tiene como máximo 120 palabras."""
    return {"key": "es_breve", "score": int(len(_texto(outputs).split()) <= 120)}


def correccion_juez(llm):
    """Modelo juez: la respuesta dice lo mismo que la respuesta de referencia."""

    def correccion(inputs, outputs, reference_outputs):
        ref = (reference_outputs or {}).get("respuesta_referencia", "")
        prompt = (
            "Eres un evaluador estricto. Compara la RESPUESTA del asistente con la REFERENCIA.\n"
            f"PREGUNTA: {inputs.get('pregunta')}\nREFERENCIA: {ref}\nRESPUESTA: {_texto(outputs)}\n"
            "¿La RESPUESTA contiene el dato esencial de la REFERENCIA sin contradecirlo? Responde solo SI o NO."
        )
        import time

        veredicto, error = None, None
        for intento in range(3):  # el plan gratuito limita las solicitudes por minuto
            try:
                veredicto = llm.invoke(prompt).content
                veredicto = veredicto if isinstance(veredicto, str) else str(veredicto)
                break
            except Exception as e:
                error = e
                time.sleep(10 * (intento + 1))
        if veredicto is None:
            return {"key": "correccion", "score": None, "comment": f"juez no disponible: {error}"}
        return {"key": "correccion", "score": int("SI" in veredicto.upper().replace("Í", "I")), "comment": veredicto[:200]}

    return correccion


EVALUADORES_CODIGO = [herramienta_correcta, cita_la_fuente, honestidad, es_breve]
