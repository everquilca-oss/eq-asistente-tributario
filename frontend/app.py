"""Chat web del EQ Asistente Tributario (Streamlit Community Cloud)."""
import uuid

import requests
import streamlit as st

BACKEND = st.secrets.get("BACKEND_URL", "http://localhost:8000").rstrip("/")
API_KEY = st.secrets.get("API_KEY", "")
HEADERS = {"X-API-Key": API_KEY}

st.set_page_config(page_title="EQ Asistente Tributario", page_icon="📊")
st.title("📊 EQ Asistente Tributario")
st.caption("Ever Quilca Contadores y Abogados · Pisco, Ica · Respuestas generales: las consultas de su caso las revisa un contador.")

if "conv" not in st.session_state:
    st.session_state.conv = str(uuid.uuid4())
    st.session_state.mensajes = []

with st.sidebar:
    usuario = st.text_input("Su nombre o empresa", value="cliente-demo")
    st.markdown("**Pruebe con:**\n- ¿Cuál es la tasa del IGV?\n- ¿Cuándo vence mi declaración de noviembre 2026? Mi RUC es 20600000013.\n- ¿Qué régimen tiene el RUC 20600000021?\n- Me llegó una esquela de SUNAT, ¿qué hago?")
    if st.button("Nueva conversación"):
        st.session_state.conv = str(uuid.uuid4())
        st.session_state.mensajes = []
        st.rerun()
    st.caption("RUC de demostración: los datos de clientes son ficticios.")


def votar(run_id, puntaje):
    try:
        requests.post(f"{BACKEND}/feedback", json={"run_id": run_id, "clave": "le_sirvio", "puntaje": puntaje},
                      headers=HEADERS, timeout=20)
        st.toast("¡Gracias por su opinión!")
    except Exception:
        st.toast("No se pudo registrar su opinión.")


for i, m in enumerate(st.session_state.mensajes):
    with st.chat_message(m["rol"]):
        st.markdown(m["texto"])
        if m.get("run_id"):
            c1, c2, _ = st.columns([1, 1, 8])
            c1.button("👍", key=f"si{i}", on_click=votar, args=(m["run_id"], 1))
            c2.button("👎", key=f"no{i}", on_click=votar, args=(m["run_id"], 0))

if pregunta := st.chat_input("Escriba su consulta tributaria"):
    st.session_state.mensajes.append({"rol": "user", "texto": pregunta})
    with st.chat_message("user"):
        st.markdown(pregunta)
    with st.chat_message("assistant"):
        with st.spinner("Consultando... (la primera respuesta puede tardar si el servidor estaba dormido)"):
            try:
                r = requests.post(f"{BACKEND}/consulta", headers=HEADERS, timeout=180,
                                  json={"pregunta": pregunta, "conversacion_id": st.session_state.conv, "usuario": usuario})
                r.raise_for_status()
                datos = r.json()
                texto, run_id = datos["respuesta"], datos["run_id"]
            except Exception as e:
                texto, run_id = f"Lo sentimos, el asistente no está disponible ahora ({e}). Escríbanos al WhatsApp 959 423 885.", None
        st.markdown(texto)
    st.session_state.mensajes.append({"rol": "assistant", "texto": texto, "run_id": run_id})
    st.rerun()
