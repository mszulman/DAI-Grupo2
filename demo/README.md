# Demo visual — Administración Ombú

Una app local con [Streamlit](https://streamlit.io) para **probar cada parte del sistema** de las Entregas 2 y 3
y **ver qué está pasando**, incluido el sistema integrado de la Entrega 4: en qué paso del workflow va un mensaje, qué recuperó el RAG, qué herramientas eligió
el agente y dónde se pausó para la aprobación humana.

No agrega lógica nueva: llama a los mismos módulos de `entrega_3/ombu/` que usan los runners y los tests.

## Cómo correrla (Windows)

Desde la **raíz del repo**, con el venv activado:

```powershell
pip install -r demo/requirements.txt
streamlit run demo/app.py
```

Se abre sola en el navegador (`http://localhost:8501`). Para cortarla: `Ctrl+C` en la terminal.

## Qué hay en cada pestaña

| Pestaña | Qué se prueba | Qué se ve |
|---|---|---|
| 🏠 Inicio | — | Diagrama del sistema completo e historial de lo que probaste en la sesión |
| ⭐ Integrado (E4) | `atender()` de la Entrega 4: el enrutador elige workflow o agente | El camino elegido y la regla que lo decidió, el mapa del componente que atendió, la evaluación contra la matriz de pruebas y la tabla de trazabilidad de la sesión |
| 1 · Extractor | `procesar_mensaje` (Entrega 2) | El pipeline recepción → emergencias → padrón → LLM → JSON → Pydantic → reglas, marcando **dónde se detuvo** y con qué tipo de error |
| 2 · Workflow | `workflow_reclamo` (Entrega 3, A y B) | El mapa de los 11 pasos con el recorrido en verde, una **animación automática** paso a paso (con pausa configurable, repetir y saltar al final), el estado final contra el esperado, la respuesta al vecino y la traza |
| 3 · RAG | `buscar` y `responder_consulta` (Entrega 3, B) | Similitud de cada fragmento contra el **umbral** (gráfico), efecto del filtro por edificio y vigencia, y la respuesta **con y sin grounding** lado a lado |
| 4 · Agente | El grafo de LangGraph (Entrega 3, C) | El grafo con el recorrido, la **pausa antes del actuador** con botones Aprobar / Rechazar, la conversación mensaje por mensaje y la traza |
| 📋 Registro y padrón | — | Los reclamos en memoria (🆕 los creados en la sesión) y el padrón de vecinos |
| 📁 Corridas guardadas | — | Las corridas reales de `entrega_3/salidas/` con su tabla, diagramas y traza |

Cada pestaña tiene un selector **"Cargar un caso del lote"** con los casos de `datos/lote_workflow.json` y
`datos/lote_agente.json`, o se puede escribir un mensaje propio.

## La barra lateral (configuración)

- **Proveedor**: se detecta del `entrega_3/.env`, el mismo que usan los runners (hoy Groq). La key **no** se
  muestra ni se guarda en ningún lado.
- **Forzar modo simulación**: no llama a la API aunque haya key. El extractor usa el JSON que escribas en la
  pestaña; el agente sigue el guion del caso del lote (por eso en simulación solo corren los casos del lote
  con el mensaje sin tocar). Lo que se ve en simulación **no es evidencia** para los informes.
- **Prompt de extracción**: v2 (con `CONSULTA_REGLAMENTO`) o v1, para comparar.
- **Embeddings**: los reales (`jina-embeddings-v2-base-es`, necesitan el modelo descargado; la primera vez
  tarda) o los de juguete de los tests (sin descargar nada). Si los reales no cargan, la app avisa y usa los
  de juguete.
- **Umbral de similitud**: se puede mover para ver qué preguntas pasan o quedan afuera (el calibrado es 0.43).
- **Registro de reclamos**: es uno solo para toda la sesión, así que un reclamo registrado en el Workflow
  aparece como duplicado en el Agente. El botón lo vuelve al estado de `datos/reclamos.json`, que **nunca se
  modifica**.

## Archivos

- `app.py` — la app (pestañas, configuración y estado de la sesión).
- `diagramas.py` — arma los diagramas en Graphviz (DOT) a partir de la traza de cada corrida.
- `requirements.txt` — lo de la Entrega 3 más Streamlit.
