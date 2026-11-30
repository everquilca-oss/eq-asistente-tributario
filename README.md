# EQ Asistente Tributario

Agente de IA de **Ever Quilca Contadores y Abogados** (Pisco, Ica) que atiende las consultas tributarias frecuentes de los clientes de la firma: vencimientos SUNAT, regímenes, crédito fiscal, datos de un RUC y procedimientos de la firma. Lo que necesita revisar un contador lo deriva con un ticket (humano en el circuito).

Proyecto del Assignment A1 del Módulo 3 de la Certificación Internacional en AI Agent Building (Continental Florida University).

## Arquitectura
Usuario → **Streamlit** (`frontend/app.py`) → **FastAPI** en Render (`backend/api.py`) → **agente LangGraph** (`backend/asistente/agente.py`) → **Gemini** + 4 herramientas → trazas, feedback y experimentos en **LangSmith**.

| Pieza | Archivo |
|---|---|
| Instrucciones v1 y v2 | `backend/asistente/instrucciones.py` |
| Herramientas: `buscar_normativa`, `consultar_ruc`, `calcular_vencimiento`, `derivar_a_contador` | `backend/asistente/herramientas.py` |
| Base vectorial (RAG) en SQLite | `backend/asistente/rag.py` + `documentos/*.md` |
| Memoria por conversación | `SqliteSaver` (thread_id = conversación) |
| Evaluadores offline y online | `backend/asistente/evaluadores.py` |
| Dataset y experimento | `evaluacion/dataset.py`, `evaluacion/evaluar.py` |
| Métricas de producción | `metricas/tablero.py` |

## Variables de entorno
Ver `.env.example`. Nunca subir el `.env`.

## Correr en local
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # completar claves
uvicorn backend.api:app --reload          # API en http://localhost:8000/docs
streamlit run frontend/app.py             # chat
langgraph dev                             # Agent Server local (opcional)
python -m evaluacion.evaluar v1           # experimento en LangSmith
```

## Despliegue
- **Render**: Blueprint con `render.yaml` (build `pip install -r requirements.txt`, start `uvicorn backend.api:app --host 0.0.0.0 --port $PORT`, health check `/salud`).
- **Streamlit Community Cloud**: archivo `frontend/app.py`, secretos `BACKEND_URL` y `API_KEY`.

## Endpoints
`GET /salud` · `POST /consulta` · `POST /feedback` · `POST /admin/evaluar?version=v1|v2` · `GET /admin/estado` · `GET /admin/metricas?dias=7` (todos salvo `/salud` piden la cabecera `X-API-Key`).

Los datos de clientes del padrón son ficticios (demostración).
