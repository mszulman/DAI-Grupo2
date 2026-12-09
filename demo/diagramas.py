"""
Diagramas (Graphviz DOT) para la demo: el mapa de cada componente con lo que recorrió una corrida.

Colores, los mismos de los informes:
    azul = LLM · gris = regla · amarillo = herramienta · rosa = persona · rojo = punto de control
y encima de eso, el estado de la corrida:
    borde verde grueso = el paso se ejecutó · fondo blanco y gris claro = no se ejecutó
"""

COLORES = {"llm": "#dbeafe", "regla": "#f3f4f6", "tool": "#fef3c7", "humano": "#fce7f3", "control": "#fee2e2",
           "ok": "#dcfce7"}
BORDES = {"llm": "#2563eb", "regla": "#6b7280", "tool": "#d97706", "humano": "#db2777", "control": "#dc2626",
          "ok": "#16a34a"}
APAGADO = ("#fafafa", "#d1d5db", "#9ca3af")   # fondo, borde, texto de un paso que no se ejecutó


def _nodo(id_: str, etiqueta: str, tipo: str, activo: bool, actual: bool = False, forma: str = "box") -> str:
    if activo:
        fondo, borde, texto, ancho = COLORES[tipo], BORDES[tipo], "#111827", "2.5"
    else:
        fondo, borde, texto, ancho = *APAGADO, "1"
    if actual:
        borde, ancho = "#f59e0b", "4"
    return (f'"{id_}" [label="{etiqueta}", shape={forma}, style="rounded,filled", fillcolor="{fondo}", '
            f'color="{borde}", fontcolor="{texto}", penwidth={ancho}, fontname="Helvetica", fontsize=14, margin="0.15,0.08"];')


def _arista(a: str, b: str, activa: bool, etiqueta: str = "") -> str:
    estilo = 'color="#16a34a", penwidth=2.5' if activa else 'color="#d1d5db"'
    texto = f', label="{etiqueta}", fontsize=12, fontcolor="#6b7280"' if etiqueta else ""
    return f'"{a}" -> "{b}" [{estilo}{texto}];'


def _grafo(cuerpo: list[str], direccion: str = "TB") -> str:
    return ("digraph G {\n" f'  rankdir={direccion}; bgcolor="transparent"; nodesep=0.3; ranksep=0.35;\n'
            + "\n".join("  " + linea for linea in cuerpo) + "\n}")


# ── Extractor (Entrega 2) ──────────────────────────────────────────────────

ETAPAS_EXTRACTOR = [("recepcion", "1 · Recepción", "regla"), ("emergencias", "3 · Filtro de\\nemergencias", "regla"),
                    ("padron", "2 · Padrón", "regla"), ("llm", "4 · Interpretar\\n(LLM)", "llm"),
                    ("json", "5a · ¿Es JSON?", "regla"), ("contrato", "5b · Contrato\\n(Pydantic)", "regla"),
                    ("reglas", "5c · Reglas del\\nnegocio", "regla")]


def etapa_donde_paro(r: dict) -> tuple[str | None, str]:
    """(etapa donde se detuvo o None si llegó al final, cómo terminó) a partir de procesar_mensaje()."""
    if r.get("etapa") == "EMERGENCIA_ESCALADA":
        return ("emergencias" if "respuesta_cruda" not in r else "reglas"), "EMERGENCIA_ESCALADA"
    if r.get("ok"):
        return None, "LISTO"
    detalle = str(r.get("detalle", ""))
    error = r.get("error")
    if "vacío" in detalle:
        return "recepcion", "REGLA"
    if "padrón" in detalle:
        return "padron", "REGLA"
    return {"COMUNICACION": "llm", "FORMATO": "json", "CONTRATO": "contrato"}.get(error, "reglas"), error or "?"


def diagrama_extractor(r: dict | None) -> str:
    paro, final = etapa_donde_paro(r) if r else (None, "")
    ids = [e[0] for e in ETAPAS_EXTRACTOR]
    hasta = ids.index(paro) if paro else (len(ids) - 1 if r else -1)
    cuerpo = []
    for i, (id_, etiqueta, tipo) in enumerate(ETAPAS_EXTRACTOR):
        detenido = r is not None and id_ == paro
        cuerpo.append(_nodo(id_, etiqueta, "control" if detenido else tipo, i <= hasta))
    for i in range(len(ids) - 1):
        cuerpo.append(_arista(ids[i], ids[i + 1], i < hasta))
    if r:
        etiqueta = {"LISTO": "✅ extracción válida", "EMERGENCIA_ESCALADA": "🚨 EMERGENCIA"}.get(final, f"✋ {final}")
        cuerpo.append(_nodo("fin", etiqueta, "ok" if final == "LISTO" else "control", True, forma="oval"))
        cuerpo.append(_arista(ids[hasta], "fin", True))
    return _grafo(cuerpo, "LR")


# ── Workflow (Entrega 3, Partes A y B) ─────────────────────────────────────

PASOS_WORKFLOW = [("1", "1 · Recepción", "regla"), ("3", "3 · Filtro de emergencias", "regla"),
                  ("2", "2 · Identificar en el padrón", "regla"), ("4", "4 · Interpretar (LLM)", "llm"),
                  ("5", "5 · Validar contrato y unidad", "regla"), ("—", "Enrutar por intención", "regla"),
                  ("6", "6 · Buscar: duplicado, reclamo\\no reglamento (RAG)", "tool"),
                  ("7", "7 · Registrar, sumar aviso o ampliar\\n+ prioridad por reglas", "tool"),
                  ("8", "8 · Decide una persona", "humano"), ("9", "9 · Redactar (LLM)", "llm"),
                  ("10", "10 · Validar la salida", "regla"), ("11", "11 · Enviar y registrar", "regla")]
ESTADOS_DE_CONTROL = {"REVISION_HUMANA", "EMERGENCIA_ESCALADA", "DERIVADO", "PEDIR_ACLARACION",
                      "REINTEGRO_EN_EVALUACION"}


def diagrama_workflow(traza: list[dict] | None, estado: str | None = None, hasta: int | None = None) -> str:
    """Mapa fijo del workflow; se resaltan los pasos de la traza (los primeros `hasta`, para animarlo)."""
    traza = traza or []
    vistos = traza[:hasta] if hasta is not None else traza
    recorrido = [p["paso"] for p in vistos]
    actual = recorrido[-1] if (hasta is not None and hasta < len(traza) and recorrido) else None
    cuerpo = []
    for id_, etiqueta, tipo in PASOS_WORKFLOW:
        cuerpo.append(_nodo(id_, etiqueta, tipo, id_ in recorrido, actual=id_ == actual))
    # El camino fijo (gris) y, encima, el que se recorrió (verde)
    fijos = [("1", "3"), ("3", "2"), ("2", "4"), ("4", "5"), ("5", "—"), ("—", "6"), ("6", "7"), ("7", "9"),
             ("—", "8"), ("8", "9"), ("6", "9"), ("9", "10"), ("10", "11")]
    pares = set(zip(recorrido, recorrido[1:]))
    for a, b in fijos:
        cuerpo.append(_arista(a, b, (a, b) in pares))
    for a, b in pares - set(fijos):          # saltos que no están en el camino típico (p. ej. 3 → 11)
        cuerpo.append(_arista(a, b, True))
    if estado and (hasta is None or hasta >= len(traza)):
        tipo = "control" if estado in ESTADOS_DE_CONTROL else "ok"
        cuerpo.append(_nodo("estado", estado, tipo, True, forma="oval"))
        cuerpo.append(_arista("11", "estado", True))
    return _grafo(cuerpo)


# ── Agente (Entrega 3, Parte C) ────────────────────────────────────────────

NODOS_AGENTE = [("START", "Mensaje + teléfono", "regla", "oval"), ("filtro", "filtro\\nemergencias y padrón", "regla", "box"),
                ("agente", "agente\\nel LLM decide", "llm", "box"),
                ("sensores", "sensores\\nreclamos · reglamento", "tool", "box"),
                ("aprobacion", "aprobacion (pausa)\\ndecide una persona", "humano", "hexagon"),
                ("actuador_validado", "actuador validado\\nmismas reglas que el workflow", "regla", "box"),
                ("emergencia", "emergencia\\nlo vio el LLM", "control", "box"),
                ("limite", "limite\\n> 5 vueltas", "control", "box"),
                ("validar", "validar\\nla respuesta", "regla", "box"),
                ("END", "fin", "ok", "oval")]


def nodo_de_paso(paso: dict) -> str:
    """A qué nodo del grafo corresponde una línea de la traza del agente."""
    tipo, nombre = paso["tipo"], paso["nombre"]
    if tipo == "Herramienta (sensor)":
        return "sensores"
    if tipo == "Humano":
        return "aprobacion"
    if tipo == "Herramienta (actuador)":
        return ""          # se ejecuta en el nodo anterior: aprobacion o actuador_validado
    if tipo == "LLM":
        return "agente"
    if nombre.startswith("Escalar"):
        return "emergencia"
    if nombre.startswith("Límite"):
        return "limite"
    if nombre == "Validar el actuador":
        return "actuador_validado"
    if nombre.startswith("Validar"):
        return "validar"
    return "filtro"


def diagrama_agente(traza: list[dict] | None, pausado: bool = False, estado: str | None = None) -> str:
    traza = traza or []
    recorrido = ["START"]
    for p in traza:
        recorrido.append(nodo_de_paso(p) or recorrido[-1])
    compacto = [n for i, n in enumerate(recorrido) if i == 0 or n != recorrido[i - 1]]
    if estado:
        compacto.append("END")
    if pausado:
        compacto.append("aprobacion")
    vistos = set(compacto)
    pares = set(zip(compacto, compacto[1:]))
    cuerpo = []
    for id_, etiqueta, tipo, forma in NODOS_AGENTE:
        if id_ == "END" and estado:
            etiqueta = estado
            tipo = "control" if estado in ESTADOS_DE_CONTROL else "ok"
        cuerpo.append(_nodo(id_, etiqueta, tipo, id_ in vistos, actual=pausado and id_ == "aprobacion", forma=forma))
    aristas = [("START", "filtro", ""), ("filtro", "agente", ""), ("filtro", "END", "emergencia"),
               ("agente", "sensores", "solo sensores"), ("sensores", "agente", ""),
               ("agente", "aprobacion", "un actuador"), ("aprobacion", "agente", "aprobado"),
               ("agente", "actuador_validado", "actuador válido (E4)"), ("actuador_validado", "agente", ""),
               ("aprobacion", "END", "rechazado"), ("agente", "emergencia", "escalar"), ("emergencia", "END", ""),
               ("agente", "limite", ""), ("limite", "END", ""),
               ("agente", "validar", "responde"), ("validar", "END", "")]
    for a, b, etiqueta in aristas:
        cuerpo.append(_arista(a, b, (a, b) in pares, etiqueta))
    cuerpo.append('{ rank=same; "sensores"; "aprobacion"; "actuador_validado"; }')
    cuerpo.append('{ rank=same; "emergencia"; "limite"; "validar"; }')
    return _grafo(cuerpo)


# ── El enrutador (Entrega 4) ───────────────────────────────────────────────

def diagrama_enrutador(camino: str | None, motivo: str = "") -> str:
    """Mensaje → interpretar una vez → regla de enrutamiento → workflow o agente, con el camino elegido en verde."""
    cuerpo = [_nodo("msg", "Mensaje + teléfono", "regla", True, forma="oval"),
              _nodo("e2", "Filtro, padrón y\\nLLM → JSON validado (E2)", "llm", True),
              _nodo("ruta", "Enrutador (E4)\\n" + (motivo.split(":")[0] if motivo else "regla en código"), "regla", True),
              _nodo("wf", "Workflow (E3-A)\\n+ RAG (E3-B)", "regla", camino == "workflow"),
              _nodo("ag", "Agente (E3-C)", "llm", camino == "agente"),
              _nodo("resp", "Respuesta + registro", "ok", camino is not None, forma="oval"),
              _arista("msg", "e2", True), _arista("e2", "ruta", True),
              _arista("ruta", "wf", camino == "workflow", "un pedido · reintegro\\nemergencia · error"),
              _arista("ruta", "ag", camino == "agente", "más de un pedido"),
              _arista("wf", "resp", camino == "workflow"), _arista("ag", "resp", camino == "agente")]
    return _grafo(cuerpo, "LR")


# ── El sistema completo (página de inicio) ─────────────────────────────────

def diagrama_sistema() -> str:
    cuerpo = [
        _nodo("msg", "Mensaje del vecino\\n+ teléfono", "regla", True, forma="oval"),
        _nodo("e2", "Entrega 2 · Extractor\\nfiltro de emergencias · padrón ·\\nLLM → JSON → Pydantic → reglas", "llm", True),
        _nodo("wf", "Entrega 3 A · Workflow\\n11 pasos con puntos de control", "regla", True),
        _nodo("reg", "Registro de reclamos\\n(sensores y actuadores)", "tool", True),
        _nodo("rag", "Entrega 3 B · RAG\\nChromaDB + embeddings · filtro por\\nedificio y vigencia · umbral", "tool", True),
        _nodo("red", "Redactor (LLM)\\n+ validación de la salida", "llm", True),
        _nodo("ag", "Entrega 3 C · Agente (LangGraph)\\n2 sensores + 1 actuador con aprobación\\n+ escalar emergencias", "llm", True),
        _nodo("hum", "Persona de la administración\\n(reintegros, revisión, aprobar actuador)", "humano", True),
        _nodo("resp", "Respuesta al vecino", "ok", True, forma="oval"),
        _arista("msg", "e2", True), _arista("e2", "wf", True, "una intención"),
        _arista("wf", "reg", True), _arista("wf", "rag", True, "CONSULTA_REGLAMENTO"),
        _arista("wf", "red", True), _arista("wf", "hum", True), _arista("red", "resp", True),
        _arista("msg", "ag", True, "mensajes con\\nvarios pedidos"), _arista("ag", "reg", True),
        _arista("ag", "rag", True), _arista("ag", "hum", True), _arista("ag", "resp", True),
    ]
    return _grafo(cuerpo)
