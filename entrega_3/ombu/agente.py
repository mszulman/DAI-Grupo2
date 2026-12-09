"""
El agente de reclamos (Parte C), armado con LangGraph.

Diferencia con el workflow de la Parte A: allá el ORDEN de los pasos lo fija el desarrollador y el LLM
solo interpreta y redacta. Acá el desarrollador define un ENTORNO (tres herramientas, un objetivo y
límites) y el modelo decide en cada vuelta qué herramienta usar, según lo que va observando (ReAct).
Sirve para mensajes que no siguen un único camino: "¿qué pasó con mi reclamo? y, ¿pueden venir un sábado?"
necesita dos consultas distintas, y el workflow elegiría una sola intención.

    START → filtro ─┬─ emergencia / teléfono desconocido ─────────────────────────────▶ END
                    └─▶ agente (LLM) ─┬─ sin herramientas ─▶ validar ─▶ END
                          ▲           ├─ escalar_emergencia ─▶ 🚨 emergencia ─────────────▶ END
                          ▲           ├─ solo sensores ─▶ sensores ──┐
                          │           ├─ un actuador ─▶ ✋ aprobacion (humano) ─┬─ aprobado ──┐
                          │           │                                         └─ rechazado ─▶ END
                          │           └─ más de MAX_ITERACIONES ─▶ limite ─▶ END
                          └───────────────────────────────────────────────────────────────┘

Los controles no los decide el modelo, los pone el grafo:
    - filtro        → las emergencias se escalan ANTES del LLM (el mismo filtro de la Entrega 2)
    - emergencia    → segunda red: si el LLM detecta una que el filtro no vio, se escala igual, sin
                      aprobación y con la respuesta fija (devolución de la Entrega 1: la regla O el modelo)
    - aprobacion    → un actuador nunca se ejecuta sin que una persona lo apruebe (interrupt de LangGraph)
    - limite        → como máximo MAX_ITERACIONES vueltas: si no terminó, revisa una persona
    - validar       → la respuesta final no puede citar reclamos ni reglas que las herramientas no
                      devolvieron, ni dar nada por aprobado
"""

import json
import operator
import os
import re
from typing import Annotated, Callable, Optional, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Command, interrupt
from pydantic import PrivateAttr

from .base_conocimiento import BaseConocimiento
from .config import RAIZ_PROYECTO, detectar_proveedor
from .herramientas import ACTUADORES, ESCALAMIENTO, crear_herramientas
from .llm import modelo_configurado
from .rag import PATRON_CITA, normalizar_guiones
from .redactor import plantilla_fija
from .registro import RegistroReclamos
from .reglas import (RESPUESTA_EMERGENCIA, detectar_emergencia, detectar_promesa, identificar_remitente,
                     normalizar_texto, resolver_unidad)

PROMPT_VERSION = "agente_v3"   # v2: no copiar JSON ni códigos internos, tratar de vos (ver informe C.3)
                               # v3: escalar_emergencia, la segunda red de las emergencias
MAX_ITERACIONES = 5      # vueltas del LLM; alcanza para 2 o 3 herramientas y la respuesta

# Cuándo un actuador necesita que lo apruebe una persona:
#   "aprobar_siempre" → todos (Entrega 3, Parte C).
#   "validar"         → solo los que el código no puede validar (Entrega 4). Devolución de la Entrega 3: el
#                       mismo pedido tenía dos niveles de control (el workflow registraba solo y el agente
#                       pasaba por una persona). Con "validar", los argumentos del agente pasan por el mismo
#                       contrato y las mismas reglas que el workflow, y si cumplen se registra sin pausa.
POLITICAS = ("aprobar_siempre", "validar")
PATRON_UNIDAD = re.compile(r"^(PB|\d{1,2})[A-Z]?$")

RESPUESTAS_FIJAS = {
    "REVISION_HUMANA": "Recibimos tu mensaje. Una persona del equipo de Administración Ombú lo va a revisar "
                       "y te va a responder por este medio.",
    "NO_APROBADO": "Recibimos tu aviso. Antes de registrarlo, una persona del equipo de Administración Ombú "
                   "lo va a revisar y te va a responder por este medio.",
}
PATRON_RECLAMO = re.compile(r"reclamo\s*(?:nro\.?|numero|n[o°º]?\.?|#)?\s*(\d{3,})")
PATRONES_PROHIBIDOS = [r"\$\s?\d", r"\bdeposit", r"(?<!no )\b(esta|fue|queda|quedo) (aprobad|confirmad)"]


class EstadoAgente(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]   # la conversación: vecino, LLM y herramientas
    iteraciones: int                                     # control de vueltas (condición de corte)
    estado: str                                          # "" mientras corre; al final, cómo terminó
    motivo: str
    reclamo: Optional[dict]                              # lo que escribió el actuador, si se aprobó
    origen: str                                          # quién escribió la respuesta final, si no fue el LLM
    traza: Annotated[list[dict], operator.add]           # registro de decisiones: qué se usó y en qué orden


def _texto(mensaje: AnyMessage) -> str:
    """El contenido como texto (algunos proveedores lo devuelven como lista de partes)."""
    contenido = mensaje.content
    if isinstance(contenido, list):
        contenido = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in contenido)
    return (contenido or "").strip()


def _paso(tipo: str, nombre: str, detalle: str) -> list[dict]:
    return [{"tipo": tipo, "nombre": nombre, "detalle": detalle}]


# ── El modelo ───────────────────────────────────────────────────────────────

class ModeloGuionado(BaseChatModel):
    """
    Sin API key: un "LLM" que sigue un guion fijo (una lista de pasos del lote). Cada paso es
    {"llamar": [{"herramienta": ..., "args": {...}}]} o {"responder": "texto"}. Si el guion se termina,
    repite el último paso. Las herramientas, los controles y el grafo corren de verdad igual.
    """
    guion: list
    _vuelta: int = PrivateAttr(default=0)

    @property
    def _llm_type(self) -> str:
        return "guionado"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        paso = self.guion[min(self._vuelta, len(self.guion) - 1)]
        self._vuelta += 1
        if "responder" in paso:
            mensaje = AIMessage(content=paso["responder"])
        else:
            mensaje = AIMessage(content="", tool_calls=[
                {"name": c["herramienta"], "args": c.get("args", {}), "id": f"sim-{self._vuelta}-{i}", "type": "tool_call"}
                for i, c in enumerate(paso["llamar"])])
        return ChatResult(generations=[ChatGeneration(message=mensaje)])


def crear_modelo(guion: Optional[list] = None) -> tuple[BaseChatModel, str]:
    """El chat model del proveedor configurado en el .env; sin key, el ModeloGuionado. Devuelve (modelo, origen)."""
    proveedor = detectar_proveedor()
    if proveedor is None:
        if guion is None:
            raise ValueError("Sin API key, el agente necesita un guion de simulación (ver datos/lote_agente.json)")
        return ModeloGuionado(guion=guion), "SIMULACIÓN (sin API key): guion fijo"
    nombre, key = proveedor
    modelo = modelo_configurado(nombre)
    if nombre == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI   # pip install langchain-google-genai
        return ChatGoogleGenerativeAI(model=modelo, temperature=0, google_api_key=key), f"LLM ({nombre})"
    from langchain_openai import ChatOpenAI                          # OpenAI y Groq usan el mismo formato
    base_url = "https://api.groq.com/openai/v1" if nombre == "groq" else None
    return ChatOpenAI(model=modelo, temperature=0, api_key=key, base_url=base_url, max_retries=5,
                      default_headers={"User-Agent": "DAI-Grupo2/1.0"}), f"LLM ({nombre})"


# ── El grafo ────────────────────────────────────────────────────────────────

def validar_actuador(llamadas: list[dict], ufs: list[dict]) -> tuple[bool, str]:
    """
    (ok, motivo): ¿el código puede validar estas llamadas igual que el workflow? Las mismas reglas que los
    pasos 5 a 7: un solo actuador por vuelta, descripción con texto y dentro del largo del contrato, unidad
    del padrón del vecino. El rubro y la ubicación ya los cierra el esquema de la herramienta (Literal).
    """
    actuadores = [c for c in llamadas if c["name"] in ACTUADORES]
    if len(actuadores) != 1:
        return False, f"{len(actuadores)} actuadores en la misma vuelta"
    args = actuadores[0]["args"]
    descripcion = (args.get("descripcion") or "").strip()
    if not descripcion or len(descripcion) > 200:
        return False, "la descripción está vacía o supera los 200 caracteres del contrato"
    unidad = re.sub(r"[^0-9A-Za-z]", "", args.get("unidad") or "").upper() or None
    if unidad and not PATRON_UNIDAD.match(unidad):
        return False, f"unidad con formato inválido ({args.get('unidad')})"
    uf, motivo = resolver_unidad({"unidad_mencionada": unidad}, ufs)
    if uf is None:
        return False, motivo
    return True, f"mismo contrato y reglas que el workflow ({uf['uf_id']})"


def crear_agente(telefono: str, registro: RegistroReclamos, modelo: BaseChatModel,
                 base: Optional[BaseConocimiento] = None, fecha: str = "", politica: str = "aprobar_siempre"):
    """
    Arma el grafo para UN vecino: las herramientas quedan atadas a sus unidades (padrón).
    `registro`, `base` y `modelo` se inyectan, igual que en el workflow: así se prueba sin API.
    """
    if politica not in POLITICAS:
        raise ValueError(f"Política desconocida: {politica} (usar {', '.join(POLITICAS)})")
    ufs = identificar_remitente(telefono)
    herramientas = {h.name: h for h in crear_herramientas(ufs, registro, base, fecha)}
    modelo_con_herramientas = modelo.bind_tools(list(herramientas.values()))
    sistema = SystemMessage((RAIZ_PROYECTO / "prompts" / f"{PROMPT_VERSION}.txt").read_text(encoding="utf-8"))

    def ejecutar(llamada: dict) -> ToolMessage:
        try:
            resultado = herramientas[llamada["name"]].invoke(llamada["args"])
        except Exception as e:  # argumentos inválidos o herramienta inexistente: el modelo lo ve como error
            resultado = json.dumps({"error": f"{type(e).__name__}: {str(e)[:200]}"}, ensure_ascii=False)
        return ToolMessage(content=resultado, tool_call_id=llamada["id"], name=llamada["name"])

    # ── Nodos ───────────────────────────────────────────────────────────────

    def filtro(estado: EstadoAgente) -> dict:
        """[Regla] Antes del LLM: emergencias y teléfono desconocido no pasan."""
        mensaje = _texto(estado["messages"][-1])
        patron = detectar_emergencia(mensaje)
        if patron:
            return {"estado": "EMERGENCIA_ESCALADA", "motivo": f"Coincidió el patrón '{patron}'", "origen": "RESPUESTA FIJA",
                    "messages": [AIMessage(RESPUESTA_EMERGENCIA)],
                    "traza": _paso("Regla", "Filtro de emergencias", f"🚨 coincidió '{patron}': sin LLM")}
        if not ufs:
            return {"estado": "REVISION_HUMANA", "motivo": "Teléfono no registrado en el padrón", "origen": "RESPUESTA FIJA",
                    "messages": [AIMessage(RESPUESTAS_FIJAS["REVISION_HUMANA"])],
                    "traza": _paso("Regla", "Identificar al vecino", "✋ teléfono no registrado")}
        unidades = ", ".join(f"{u['unidad']} de {u['consorcio']}" for u in ufs)
        return {"traza": _paso("Regla", "Filtro e identificación", f"sin emergencia · {unidades}")}

    def agente(estado: EstadoAgente) -> dict:
        """[LLM] Razona sobre lo que hay y decide: usar una herramienta o responder."""
        try:
            respuesta = modelo_con_herramientas.invoke([sistema] + estado["messages"])
        except Exception as e:
            motivo = f"Falló el LLM ({type(e).__name__}: {str(e)[:200]})"
            return {"estado": "REVISION_HUMANA", "motivo": motivo, "origen": "RESPUESTA FIJA",
                    "messages": [AIMessage(RESPUESTAS_FIJAS["REVISION_HUMANA"])],
                    "traza": _paso("LLM", "Decidir", f"❌ {motivo}")}
        if respuesta.tool_calls:
            detalle = " + ".join(f"{c['name']}({json.dumps(c['args'], ensure_ascii=False)})" for c in respuesta.tool_calls)
        else:
            detalle = "responde al vecino"
        return {"messages": [respuesta], "iteraciones": estado.get("iteraciones", 0) + 1,
                "traza": _paso("LLM", f"Decidir (vuelta {estado.get('iteraciones', 0) + 1})", detalle)}

    def sensores(estado: EstadoAgente) -> dict:
        """[Herramienta] Ejecuta las lecturas: autonomía total, no cambian nada."""
        mensajes, traza = [], []
        for llamada in estado["messages"][-1].tool_calls:
            mensajes.append(ejecutar(llamada))
            traza += _paso("Herramienta (sensor)", llamada["name"], mensajes[-1].content[:160])
        return {"messages": mensajes, "traza": traza}

    def aprobacion(estado: EstadoAgente) -> dict:
        """✋ [Humano] Un actuador escribe en el registro: el grafo se PAUSA hasta que una persona decide."""
        llamadas = estado["messages"][-1].tool_calls
        propuesta = [{"herramienta": c["name"], "args": c["args"]} for c in llamadas if c["name"] in ACTUADORES]
        decision = interrupt({"accion": "aprobar_actuador", "propuesta": propuesta})   # ⏸ acá se detiene
        quien = decision.get("quien", "operador")

        if not decision.get("aprobado"):
            no_ejecutado = [ToolMessage(content=json.dumps({"error": "No aprobado por la administración"}),
                                        tool_call_id=c["id"], name=c["name"]) for c in llamadas]
            return {"estado": "REVISION_HUMANA", "motivo": f"{quien} no aprobó: {decision.get('motivo', 'sin motivo')}",
                    "origen": "RESPUESTA FIJA",
                    "messages": no_ejecutado + [AIMessage(RESPUESTAS_FIJAS["NO_APROBADO"])],
                    "traza": _paso("Humano", "Aprobar el actuador", f"❌ rechazado por {quien}")}

        return ejecutar_todas(llamadas, _paso("Humano", "Aprobar el actuador", f"✅ aprobado por {quien}"))

    def ejecutar_todas(llamadas: list[dict], traza: list[dict]) -> dict:
        mensajes, reclamo = [], None
        for llamada in llamadas:
            mensajes.append(ejecutar(llamada))
            es_actuador = llamada["name"] in ACTUADORES
            traza = traza + _paso(f"Herramienta ({'actuador' if es_actuador else 'sensor'})", llamada["name"],
                                  mensajes[-1].content[:160])
            if es_actuador:
                reclamo = json.loads(mensajes[-1].content)
        return {"messages": mensajes, "traza": traza, "reclamo": reclamo}

    def actuador_validado(estado: EstadoAgente) -> dict:
        """[Regla] Política "validar": el actuador pasó las mismas validaciones que el workflow → sin pausa."""
        llamadas = estado["messages"][-1].tool_calls
        _, motivo = validar_actuador(llamadas, ufs)
        return ejecutar_todas(llamadas, _paso("Regla", "Validar el actuador", f"✅ {motivo}: sin pausa"))

    def emergencia(estado: EstadoAgente) -> dict:
        """🚨 [Regla] El LLM vio una emergencia que el filtro no vio: se escala sin aprobación y sin redactar."""
        llamadas = estado["messages"][-1].tool_calls
        motivo = next((c["args"].get("motivo", "") for c in llamadas if c["name"] in ESCALAMIENTO), "")
        cerradas = [ToolMessage(content=json.dumps({"resultado": "escalado"}), tool_call_id=c["id"], name=c["name"])
                    for c in llamadas]
        return {"estado": "EMERGENCIA_ESCALADA", "origen": "RESPUESTA FIJA",
                "motivo": f"Detectada por el LLM (el filtro de palabras clave no la vio): {motivo}",
                "messages": cerradas + [AIMessage(RESPUESTA_EMERGENCIA)],
                "traza": _paso("Regla", "Escalar emergencia", f"🚨 la detectó el LLM: {motivo[:120]}")}

    def limite(estado: EstadoAgente) -> dict:
        """✋ [Regla] Condición de corte: demasiadas vueltas sin terminar."""
        motivo = f"Superó {MAX_ITERACIONES} vueltas sin llegar a una respuesta"
        return {"estado": "REVISION_HUMANA", "motivo": motivo, "origen": "RESPUESTA FIJA",
                "messages": [AIMessage(RESPUESTAS_FIJAS["REVISION_HUMANA"])],
                "traza": _paso("Regla", "Límite de iteraciones", f"✋ {motivo}")}

    def validar(estado: EstadoAgente) -> dict:
        """✋ [Regla] La respuesta final solo puede usar lo que devolvieron las herramientas."""
        texto = _texto(estado["messages"][-1])
        observado = " ".join(m.content for m in estado["messages"] if isinstance(m, ToolMessage))
        ok, motivo = validar_respuesta_agente(texto, observado)
        reclamo = estado.get("reclamo") or {}
        final = {"registrado": "RECLAMO_REGISTRADO", "aviso_sumado": "AVISO_SUMADO"}.get(reclamo.get("resultado"))
        if ok:
            return {"estado": final or "RESPONDIDO", "traza": _paso("Regla", "Validar la respuesta", f"✅ {motivo}")}
        if final:
            # El reclamo YA se escribió (lo aprobó una persona): decir "lo va a revisar alguien" sería falso.
            # Se comunica con la plantilla fija de la Parte A, que sale del registro y no del LLM.
            texto_fijo = plantilla_fija({"tipo": final, "numero_reclamo": reclamo["numero_reclamo"],
                                         "descripcion": reclamo.get("descripcion", "sin descripción")})
            return {"estado": final, "motivo": f"Respuesta del LLM no validada: {motivo}",
                    "origen": f"PLANTILLA (la respuesta del LLM no pasó la validación: {motivo})",
                    "messages": [AIMessage(texto_fijo)],
                    "traza": _paso("Regla", "Validar la respuesta", f"✋ {motivo}: se envía la plantilla fija")}
        return {"estado": "REVISION_HUMANA", "motivo": f"Respuesta no validada: {motivo}", "origen": "RESPUESTA FIJA",
                "messages": [AIMessage(RESPUESTAS_FIJAS["REVISION_HUMANA"])],
                "traza": _paso("Regla", "Validar la respuesta", f"✋ {motivo}: se envía la respuesta fija")}

    # ── Aristas: las condiciones las escribe el desarrollador ──────────────

    def despues_del_filtro(estado: EstadoAgente) -> str:
        return END if estado.get("estado") else "agente"

    def despues_del_agente(estado: EstadoAgente) -> str:
        if estado.get("estado"):                       # falló el LLM
            return END
        llamadas = estado["messages"][-1].tool_calls
        if not llamadas:
            return "validar"
        if any(c["name"] in ESCALAMIENTO for c in llamadas):      # antes que todo, incluso que el límite
            return "emergencia"
        if estado["iteraciones"] > MAX_ITERACIONES:
            return "limite"
        if any(c["name"] in ACTUADORES for c in llamadas):
            if politica == "validar" and validar_actuador(llamadas, ufs)[0]:
                return "actuador_validado"
            return "aprobacion"
        return "sensores"

    def despues_de_aprobacion(estado: EstadoAgente) -> str:
        return END if estado.get("estado") else "agente"

    grafo = StateGraph(EstadoAgente)
    for nombre, nodo in (("filtro", filtro), ("agente", agente), ("sensores", sensores),
                         ("aprobacion", aprobacion), ("actuador_validado", actuador_validado),
                         ("emergencia", emergencia), ("limite", limite), ("validar", validar)):
        grafo.add_node(nombre, nodo)
    grafo.add_edge(START, "filtro")
    grafo.add_conditional_edges("filtro", despues_del_filtro, ["agente", END])
    grafo.add_conditional_edges("agente", despues_del_agente, ["validar", "sensores", "aprobacion", "actuador_validado", "emergencia",
                                                         "limite", END])
    grafo.add_edge("sensores", "agente")
    grafo.add_edge("actuador_validado", "agente")
    grafo.add_conditional_edges("aprobacion", despues_de_aprobacion, ["agente", END])
    grafo.add_edge("emergencia", END)
    grafo.add_edge("limite", END)
    grafo.add_edge("validar", END)
    # El checkpointer guarda el estado por thread_id: es lo que permite PAUSAR en `aprobacion` y retomar.
    return grafo.compile(checkpointer=InMemorySaver())


def validar_respuesta_agente(texto: str, observado: str) -> tuple[bool, str]:
    """
    Devuelve (ok, motivo). `observado` = todo lo que devolvieron las herramientas en esta conversación.
    Un número de reclamo o un código de regla que no aparece ahí, lo inventó el modelo.
    """
    if not texto:
        return False, "respuesta vacía"
    if texto.lstrip().startswith(("{", "[")):
        return False, "devolvió el JSON de una herramienta en lugar de un mensaje para el vecino"
    texto = normalizar_guiones(texto)
    normalizado = normalizar_texto(texto)
    inventados = [n for n in PATRON_RECLAMO.findall(normalizado) if n not in observado]
    if inventados:
        return False, f"cita reclamos que ninguna herramienta devolvió: {', '.join(inventados)}"
    codigos = [c for c in PATRON_CITA.findall(texto) if c not in observado]
    if codigos:
        return False, f"cita reglas que no se recuperaron: {', '.join(codigos)}"
    for patron in PATRONES_PROHIBIDOS:
        if re.search(patron, normalizado):
            return False, f"menciona montos, depósitos o aprobaciones (patrón '{patron}')"
    promesa = detectar_promesa(texto, "EN_CURSO" if '"estado": "EN_CURSO"' in observado else None)
    if promesa:
        return False, promesa
    if len(texto) > 900:
        return False, f"demasiado larga ({len(texto)} caracteres)"
    return True, "solo usa datos devueltos por las herramientas"


# ── Correr una conversación ─────────────────────────────────────────────────

Decisor = Callable[[dict], dict]


def correr_agente(mensaje: str, telefono: str, registro: RegistroReclamos, decidir: Decisor,
                  guion: Optional[list] = None, base: Optional[BaseConocimiento] = None,
                  fecha: str = "", modelo: Optional[BaseChatModel] = None,
                  politica: str = "aprobar_siempre") -> dict:
    """
    Corre el agente de punta a punta. Si el grafo se pausa en `aprobacion`, llama a `decidir(propuesta)`
    (la persona: por consola, o la decisión fija del lote) y retoma desde donde quedó.
    """
    origen = "modelo inyectado"
    if modelo is None:
        modelo, origen = crear_modelo(guion)
    grafo = crear_agente(telefono, registro, modelo, base, fecha, politica)
    # thread_id: la identidad de la conversación. Cada corrida tiene la suya: nunca se mezclan estados de vecinos.
    thread_id = f"{re.sub(r'[^0-9]', '', telefono)}-{os.getpid()}-{id(grafo)}"
    config = {"configurable": {"thread_id": thread_id},
              "recursion_limit": 4 * MAX_ITERACIONES + 10}

    salida = grafo.invoke({"messages": [HumanMessage(mensaje)], "iteraciones": 0, "estado": "", "motivo": "",
                           "reclamo": None, "origen": "", "traza": []}, config)
    pausas = []
    while "__interrupt__" in salida:
        propuesta = salida["__interrupt__"][0].value
        decision = decidir(propuesta)
        pausas.append({"propuesta": propuesta["propuesta"], "decision": decision})
        salida = grafo.invoke(Command(resume=decision), config)

    # Las que se EJECUTARON (una llamada al actuador que la persona rechazó no cuenta).
    herramientas = [p["nombre"] for p in salida["traza"] if p["tipo"].startswith("Herramienta")]
    return {"estado": salida["estado"], "motivo": salida.get("motivo", ""),
            "respuesta": {"texto": _texto(salida["messages"][-1]), "origen": salida.get("origen") or origen},
            "herramientas_usadas": herramientas, "iteraciones": salida.get("iteraciones", 0),
            "aprobaciones": pausas, "reclamo": salida.get("reclamo"), "traza": salida["traza"],
            "prompt": PROMPT_VERSION, "politica": politica}
