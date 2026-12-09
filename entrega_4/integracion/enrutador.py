"""
El enrutador: un solo punto de entrada para cada mensaje del vecino (Entrega 4, Parte A.1).

    mensaje + teléfono
      → [Regla] filtro de emergencias y padrón      ┐
      → [LLM]   interpretar (prompt de extracción)  ├ Entrega 2 (procesar_mensaje): se interpreta UNA vez
      → [Regla] contrato y reglas                   ┘
      → [Regla] decidir_camino()  ── workflow (Entrega 3-A; con RAG si es una consulta del reglamento, 3-B)
                                  └─ agente   (Entrega 3-C)
      → respuesta fundamentada en datos reales  + registro de la interacción (trazabilidad)

La regla de enrutamiento la escribe el desarrollador, no el modelo (devolución de la Entrega 3: "definan la
regla con casos de prueba concretos"). Cada rama tiene sus casos en datos/matriz.json.

    1. Emergencia (la vio el filtro o el LLM)              → workflow: respuesta fija, sin redactar
    2. No se pudo interpretar o no pasó las reglas          → workflow: lo frena en su punto de control
       (unidad ajena, unidad ambigua, teléfono desconocido)
    3. Pedido de reintegro (consecuencia económica)        → workflow: decide una persona, aunque traiga otro
                                                             pedido (el aviso le pide mandarlo aparte)
    4. Trae más de un pedido (otro_pedido)                 → agente: resuelve todos antes de responder
    5. Un solo pedido                                       → workflow: el camino fijo y más barato

Mismo pedido, mismo control: el agente corre con la política "validar" (ver ombu/agente.py). Un reclamo
nuevo se registra sin pausa por los dos caminos cuando pasa las mismas validaciones; lo que el código no
puede validar pasa por una persona.
"""

import time
from datetime import date
from typing import Callable, Optional

from . import RAIZ_E3  # noqa: F401  (agrega entrega_3 al path)

from ombu import agente as agente_mod                                  # noqa: E402
from ombu import extractor, rag, redactor                              # noqa: E402
from ombu.base_conocimiento import BaseConocimiento                    # noqa: E402
from ombu.config import detectar_proveedor                             # noqa: E402
from ombu.llm import modelo_configurado                                # noqa: E402
from ombu.registro import RegistroReclamos                             # noqa: E402
from ombu.workflow import workflow_reclamo                             # noqa: E402

from .trazabilidad import RegistroInteracciones                        # noqa: E402

POLITICA_AGENTE = "validar"


def versiones_de_prompt() -> dict:
    """Qué versión de cada prompt está en uso: va en cada registro de trazabilidad."""
    return {"extraccion": f"extraccion_{extractor.PROMPT_VERSION}", "redaccion": redactor.PROMPT_REDACCION,
            "rag": rag.PROMPT_RAG, "agente": agente_mod.PROMPT_VERSION}


def modelo_en_uso() -> str:
    proveedor = detectar_proveedor()
    return f"{proveedor[0]} · {modelo_configurado(proveedor[0])}" if proveedor else "simulación (sin API key)"


def decidir_camino(interpretacion: dict) -> tuple[str, str]:
    """[Regla] ("workflow" | "agente", por qué). Recibe el resultado de procesar_mensaje()."""
    if interpretacion.get("etapa") == "EMERGENCIA_ESCALADA":
        return "workflow", "1 · emergencia: se escala con la respuesta fija"
    if not interpretacion.get("ok"):
        return "workflow", f"2 · no pasó la interpretación o las reglas ({interpretacion.get('error')}): punto de control"
    datos = interpretacion["extraccion"]
    if datos["intencion"] == "SOLICITUD_REINTEGRO":
        return "workflow", "3 · reintegro: consecuencia económica, decide una persona"
    if datos.get("otro_pedido"):
        return "agente", "4 · trae más de un pedido: el agente los resuelve todos"
    return "workflow", f"5 · un solo pedido ({datos['intencion']}): camino fijo"


def rechazar_por_defecto(propuesta: dict) -> dict:
    """Sin una persona conectada, un actuador que el código no pudo validar NO se ejecuta."""
    return {"aprobado": False, "quien": "sin operador", "motivo": "no se pudo validar y no hay quien lo apruebe"}


def atender(mensaje: str, telefono: str, registro: RegistroReclamos, *,
            interacciones: Optional[RegistroInteracciones] = None, simulacion: Optional[str] = None,
            guion: Optional[list] = None, decidir: Callable[[dict], dict] = rechazar_por_defecto,
            base: Optional[BaseConocimiento] = None, fecha: Optional[str] = None, caso: Optional[str] = None) -> dict:
    """
    Atiende un mensaje de punta a punta y lo registra. `simulacion` (la extracción) y `guion` (el agente)
    solo se usan sin API key. Devuelve el resultado del camino elegido + camino, motivo_ruta y duración.
    """
    fecha = fecha or date.today().isoformat()
    inicio = time.perf_counter()

    interpretacion = extractor.procesar_mensaje(mensaje, telefono, simulacion)
    camino, motivo = decidir_camino(interpretacion)
    if camino == "workflow":
        r = workflow_reclamo(mensaje, telefono, registro, simulacion, fecha=fecha, base=base,
                             interpretacion=interpretacion)
    else:
        r = agente_mod.correr_agente(mensaje, telefono, registro, decidir, guion=guion, base=base, fecha=fecha,
                                     politica=POLITICA_AGENTE)
    duracion = time.perf_counter() - inicio

    salida = {**r, "camino": camino, "motivo_ruta": motivo, "duracion_seg": round(duracion, 2),
              "interpretacion": interpretacion.get("extraccion"), "version_prompt": versiones_de_prompt()}
    if interacciones is not None:
        interacciones.anotar(consulta=mensaje, telefono=telefono, camino=camino, motivo_ruta=motivo,
                             estado=r["estado"], respuesta=r["respuesta"], duracion_seg=duracion,
                             version_prompt=salida["version_prompt"], modelo=modelo_en_uso(), caso=caso)
    return salida
