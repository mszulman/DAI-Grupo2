# Asistente de reclamos de mantenimiento para administración de consorcios

TP Integrador — Microcredencial #2: Diseño de Aplicaciones Inteligentes (Instituto de Tecnología ORT)

## Caso elegido

**Administración Ombú** (caso ficticio) administra 38 consorcios en CABA y recibe unos 250 mensajes diarios por WhatsApp. Desde la Entrega 2, el proyecto se concentra en los **reclamos por reparaciones** (~90 por día: ascensores, filtraciones, luces, puertas), que hoy se cargan a mano, con muchos duplicados y emergencias que se pierden entre reclamos comunes. El asistente **interpreta** cada mensaje con un LLM y **resuelve** con reglas y datos reales. La IA es el intérprete y la base de datos es la autoridad.

## Integrantes

- Jasan, David
- Szulman, Matias

## Entregas

| Entrega | Contenido | Estado |
|---|---|---|
| [Entrega 1](entrega_1/informe.md) | Diagnóstico y concepto de solución (con [adenda de alcance](entrega_1/informe.md#adenda--cambio-de-alcance-vigente-desde-la-entrega-2)) | Completo |
| [Entrega 2](entrega_2/informe.md) | Prompt versionado + API real + JSON validado ([resultados del lote](entrega_2/resultados_lote.md)) | Completo |
| [Entrega 3](entrega_3/informe.md) | Workflow encadenado + RAG + agente | Completa (Partes A, B y C; Hitos 1 y 2) |
| Entrega 4 | Integración, guardrails y ficha de riesgos | — |

## Devoluciones

Cómo tomamos cada punto de las devoluciones de la cátedra: [devoluciones.md](devoluciones.md).

## Demo visual

Una app local para probar el extractor, el workflow, el RAG y el agente y ver el recorrido de cada mensaje: ver [demo/README.md](demo/README.md).

```
pip install -r demo/requirements.txt
streamlit run demo/app.py
```
