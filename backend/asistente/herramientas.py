"""Las cuatro herramientas del EQ Asistente Tributario (diseñadas en el A1 del Módulo 2)."""
import json
import sqlite3
from datetime import date, datetime

from langchain_core.tools import tool

from . import config, rag

# Cronograma SUNAT 2026: período -> (mes y año de vencimiento, días por grupo de dígito)
# Grupos: 0, 1, 2-3, 4-5, 6-7, 8-9, buenos contribuyentes/UESP
CRONOGRAMA_2026 = {
    1: ((2026, 2), [16, 17, 18, 19, 20, 23, 24]),
    2: ((2026, 3), [16, 17, 18, 19, 20, 23, 24]),
    3: ((2026, 4), [17, 20, 21, 22, 23, 24, 27]),
    4: ((2026, 5), [18, 19, 20, 21, 22, 25, 26]),
    5: ((2026, 6), [15, 16, 17, 18, 19, 22, 23]),
    6: ((2026, 7), [15, 16, 17, 20, 21, 22, 24]),
    7: ((2026, 8), [18, 19, 20, 21, 24, 25, 26]),
    8: ((2026, 9), [15, 16, 17, 18, 21, 22, 23]),
    9: ((2026, 10), [16, 19, 20, 21, 22, 23, 26]),
    10: ((2026, 11), [16, 17, 18, 19, 20, 23, 24]),
    11: ((2026, 12), [17, 18, 21, 22, 23, 24, 28]),
    12: ((2027, 1), [18, 19, 20, 21, 22, 25, 26]),
}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre", "diciembre"]


def ruc_valido(ruc: str) -> bool:
    """Valida longitud, prefijo y dígito verificador (módulo 11) del RUC."""
    if not (ruc.isdigit() and len(ruc) == 11 and ruc[:2] in {"10", "15", "16", "17", "20"}):
        return False
    pesos = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
    resto = 11 - sum(int(d) * p for d, p in zip(ruc[:10], pesos)) % 11
    verificador = {10: 0, 11: 1}.get(resto, resto)
    return verificador == int(ruc[10])


def _grupo(digito: int) -> int:
    return {0: 0, 1: 1, 2: 2, 3: 2, 4: 3, 5: 3, 6: 4, 7: 4, 8: 5, 9: 5}[digito]


def _padron():
    return json.loads((config.DATOS / "clientes_demo.json").read_text("utf-8"))


@tool
def buscar_normativa(consulta: str) -> str:
    """Busca en los documentos de la firma (cronograma SUNAT 2026, regímenes tributarios, crédito fiscal del IGV
    y procedimientos de la firma). Úsala para cualquier pregunta sobre normas, tasas, requisitos o procedimientos.
    Devuelve fragmentos con el nombre del documento entre corchetes."""
    resultados = rag.buscar(consulta, k=3)
    return "\n\n".join(f"[{r['archivo']}] (relevancia {r['puntaje']})\n{r['texto']}" for r in resultados)


@tool
def consultar_ruc(ruc: str) -> str:
    """Consulta el padrón de clientes de la firma: razón social, estado, condición de domicilio y régimen de un RUC.
    Recibe un RUC de 11 dígitos."""
    ruc = ruc.strip()
    if not ruc_valido(ruc):
        return json.dumps({"error": f"El RUC {ruc} no es válido (debe tener 11 dígitos y un dígito verificador correcto)."}, ensure_ascii=False)
    dato = _padron().get(ruc)
    if not dato:
        return json.dumps({"error": f"El RUC {ruc} no figura en el padrón de clientes de la firma."}, ensure_ascii=False)
    return json.dumps({"ruc": ruc, **dato, "fuente": "padrón de demostración de la firma"}, ensure_ascii=False)


@tool
def calcular_vencimiento(ruc: str, periodo: str) -> str:
    """Calcula la fecha de vencimiento de la declaración mensual (PDT 621 / PLAME) según el cronograma SUNAT 2026.
    ruc: RUC de 11 dígitos. periodo: mes declarado en formato AAAA-MM (por ejemplo 2026-11 para noviembre 2026)."""
    ruc = ruc.strip()
    if not ruc_valido(ruc):
        return json.dumps({"error": f"El RUC {ruc} no es válido."}, ensure_ascii=False)
    try:
        anio, mes = (int(x) for x in periodo.strip().split("-"))
    except ValueError:
        return json.dumps({"error": "El período debe tener el formato AAAA-MM."}, ensure_ascii=False)
    if anio != 2026 or mes not in CRONOGRAMA_2026:
        return json.dumps({"error": "Solo tengo el cronograma de los períodos de enero a diciembre de 2026."}, ensure_ascii=False)
    (va, vm), dias = CRONOGRAMA_2026[mes]
    buen = _padron().get(ruc, {}).get("buen_contribuyente", False)
    dia = dias[6] if buen else dias[_grupo(int(ruc[-1]))]
    venc = date(va, vm, dia)
    hoy = datetime.now().date()
    return json.dumps({
        "ruc": ruc,
        "periodo": f"{MESES[mes - 1]} {anio}",
        "ultimo_digito": ruc[-1],
        "vencimiento": venc.isoformat(),
        "vencimiento_texto": f"{dia} de {MESES[vm - 1]} de {va}",
        "dias_restantes": (venc - hoy).days,
        "fuente": "cronograma-obligaciones-mensuales-2026.md",
    }, ensure_ascii=False)


@tool
def derivar_a_contador(resumen: str, ruc: str = "", urgencia: str = "normal") -> str:
    """Registra una consulta para que la atienda un contador de la firma (humano en el circuito).
    Úsala cuando la pregunta requiera revisar el caso del cliente (multas notificadas, fiscalizaciones,
    cambio de régimen, fraccionamientos, devoluciones) o cuando no encuentres la respuesta en los documentos.
    urgencia: normal o alta."""
    con = sqlite3.connect(config.DB_PATH)
    con.execute("CREATE TABLE IF NOT EXISTS derivaciones (id INTEGER PRIMARY KEY, fecha TEXT, ruc TEXT, urgencia TEXT, resumen TEXT, estado TEXT)")
    cur = con.execute(
        "INSERT INTO derivaciones (fecha, ruc, urgencia, resumen, estado) VALUES (?,?,?,?, 'pendiente de revisión')",
        (datetime.now().isoformat(timespec="seconds"), ruc, urgencia, resumen),
    )
    con.commit()
    ticket = f"EQ-{cur.lastrowid:05d}"
    return json.dumps({"ticket": ticket, "estado": "pendiente de revisión", "plazo": "un día hábil",
                       "contacto": "WhatsApp 959 423 885"}, ensure_ascii=False)


HERRAMIENTAS = [buscar_normativa, consultar_ruc, calcular_vencimiento, derivar_a_contador]
