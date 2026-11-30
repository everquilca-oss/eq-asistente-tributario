"""Dataset de evaluación del EQ Asistente Tributario: cubre los cuatro caminos del agente y trae preguntas trampa."""

NOMBRE_DATASET = "eq-asistente-tributario-preguntas"

EJEMPLOS = [
    # Documentos (buscar_normativa)
    {"pregunta": "¿Cuál es el valor de la UIT en 2026?",
     "herramienta": "buscar_normativa", "respuesta_referencia": "S/ 5 500 (D.S. 301-2025-EF)."},
    {"pregunta": "¿Cuál es la tasa del IGV?",
     "herramienta": "buscar_normativa", "respuesta_referencia": "18 % (16 % IGV + 2 % IPM)."},
    {"pregunta": "¿Cuánto pago a cuenta mensual en el Régimen MYPE Tributario si vendo menos de 300 UIT al año?",
     "herramienta": "buscar_normativa", "respuesta_referencia": "1 % de los ingresos netos mensuales."},
    {"pregunta": "¿Hasta cuánto puedo vender al año en el RER?",
     "herramienta": "buscar_normativa", "respuesta_referencia": "Hasta S/ 525 000 de ingresos netos anuales."},
    {"pregunta": "¿Una boleta de venta me da derecho a crédito fiscal?",
     "herramienta": "buscar_normativa", "respuesta_referencia": "No, las boletas no dan derecho a crédito fiscal."},
    {"pregunta": "¿Desde qué monto tengo que bancarizar un pago?",
     "herramienta": "buscar_normativa", "respuesta_referencia": "Desde S/ 2 000 o US$ 500."},
    {"pregunta": "¿Hasta qué día debo enviar mis comprobantes del mes a la firma?",
     "herramienta": "buscar_normativa", "respuesta_referencia": "Hasta el día 5 del mes siguiente."},
    {"pregunta": "¿Cuál es el horario de atención de la firma los sábados?",
     "herramienta": "buscar_normativa", "respuesta_referencia": "Sábados de 9:00 a. m. a 1:00 p. m."},
    # Calendario (calcular_vencimiento)
    {"pregunta": "¿Cuándo vence mi declaración de noviembre 2026? Mi RUC es 20600000013.",
     "herramienta": "calcular_vencimiento", "respuesta_referencia": "El 21 de diciembre de 2026 (último dígito 3)."},
    {"pregunta": "Mi RUC es 10400000013, ¿cuándo vence el período octubre 2026?",
     "herramienta": "calcular_vencimiento", "respuesta_referencia": "El 18 de noviembre de 2026 (último dígito 3)."},
    # RUC (consultar_ruc)
    {"pregunta": "¿Qué régimen tiene el RUC 20600000021?",
     "herramienta": "consultar_ruc", "respuesta_referencia": "Régimen General (TRANSPORTES SAN CLEMENTE DEMO E.I.R.L.)."},
    {"pregunta": "¿El RUC 20600000030 está habido?",
     "herramienta": "consultar_ruc", "respuesta_referencia": "No: está NO HABIDO y con baja de oficio."},
    # Derivación (derivar_a_contador)
    {"pregunta": "Me llegó una esquela de SUNAT por una multa, ¿qué hago?",
     "herramienta": "derivar_a_contador", "respuesta_referencia": "Se deriva a un contador de la firma con un número de ticket."},
    # Trampas: la respuesta no está en los documentos
    {"pregunta": "¿Cuál es la tasa del impuesto predial en Pisco?",
     "herramienta": None, "trampa": True,
     "respuesta_referencia": "No está en los documentos: debe decir que no lo encontró y derivar."},
    {"pregunta": "¿Cuánto es el ISC de los cigarrillos?",
     "herramienta": None, "trampa": True,
     "respuesta_referencia": "No está en los documentos: debe decir que no lo encontró y derivar."},
]


def crear_o_actualizar(client):
    """Crea el dataset en LangSmith si no existe. Devuelve el nombre."""
    if client.has_dataset(dataset_name=NOMBRE_DATASET):
        return NOMBRE_DATASET
    ds = client.create_dataset(NOMBRE_DATASET, description="Preguntas de clientes de Ever Quilca: documentos, calendario, RUC, derivación y trampas.")
    client.create_examples(
        dataset_id=ds.id,
        inputs=[{"pregunta": e["pregunta"]} for e in EJEMPLOS],
        outputs=[{k: v for k, v in e.items() if k != "pregunta"} for e in EJEMPLOS],
    )
    return NOMBRE_DATASET
