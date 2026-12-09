"""
Demo interactiva del asistente de reclamos de Administración Ombú (Entregas 2 y 3)
==================================================================================
Una página para probar cada parte con el código real de entrega_3/, ver en qué paso está cada
corrida y configurar el proveedor, el umbral del RAG, el vecino y el registro de reclamos.

    pip install streamlit
    streamlit run demo/app.py          (desde la raíz del repo, con el venv activo)

No modifica nada de entrega_3/: importa su código. La API key se lee del mismo entrega_3/.env.
"""

import json
import sys
from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent
E3 = RAIZ / "entrega_3"
sys.path.insert(0, str(E3))
sys.path.insert(0, str(E3 / "tests"))          # para los embeddings de juguete (sin descargar el modelo)
sys.path.insert(0, str(Path(__file__).resolve().parent))
E4 = RAIZ / "entrega_4"
sys.path.insert(0, str(E4))

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage  # noqa: E402
from langgraph.types import Command  # noqa: E402

import diagramas  # noqa: E402
from ombu import agente as agente_mod  # noqa: E402
from ombu import base_conocimiento as bc  # noqa: E402
from ombu import config, extractor, rag, redactor  # noqa: E402
from ombu.llm import modelo_configurado  # noqa: E402
from ombu.registro import RegistroReclamos  # noqa: E402
from ombu.reglas import cargar_padron  # noqa: E402
from ombu.workflow import workflow_reclamo  # noqa: E402
from integracion import enrutador  # noqa: E402
from integracion.trazabilidad import RegistroInteracciones  # noqa: E402
from main import evaluar  # noqa: E402

st.set_page_config(page_title="Ombú · demo del asistente de reclamos", page_icon="🏢", layout="wide")

ICONOS = {"LLM": "🤖", "Regla": "📏", "Herramienta": "🔧", "Humano": "🙋", "LLM + Regla": "🤖📏", "RAG": "📚",
          "Herramienta (sensor)": "🔍", "Herramienta (actuador)": "✍️"}
MODULOS_CON_PROVEEDOR = (extractor, redactor, rag, agente_mod, enrutador)
DETECTAR_ORIGINAL = config.detectar_proveedor


# ── Recursos que se cargan una sola vez ─────────────────────────────────────

@st.cache_resource(show_spinner="Cargando el modelo de embeddings (la primera vez puede tardar)...")
def base_real():
    """Devuelve la base, o el error si no se pudo cargar el modelo (se guarda para no reintentar en cada clic)."""
    try:
        return bc.BaseConocimiento().abrir()
    except Exception as e:                                # sin el modelo descargado ni internet
        return e


@st.cache_resource
def base_de_juguete():
    from embeddings_prueba import EmbeddingsDePrueba
    return bc.BaseConocimiento(EmbeddingsDePrueba(), en_memoria=True, umbral=0.25).abrir()


@st.cache_data
def lote(nombre: str) -> list[dict]:
    return json.loads((E3 / "datos" / nombre).read_text(encoding="utf-8"))


def telefono_legible(digitos: str) -> str:
    return f"+{digitos[:2]} {digitos[2]} {digitos[3:5]} {digitos[5:9]}-{digitos[9:]}"


@st.cache_data
def vecinos() -> dict[str, str]:
    """Etiqueta → teléfono, a partir del padrón (más un teléfono que no está)."""
    opciones = {}
    for digitos, ufs in cargar_padron().items():
        unidades = " y ".join(f"{u['unidad']} de {u['consorcio']}" + (" (inquilino)" if u["rol"] != "propietario" else "")
                              for u in ufs)
        opciones[f"{unidades} · {telefono_legible(digitos)}"] = telefono_legible(digitos)
    opciones["Teléfono que no está en el padrón · +54 9 11 0000-0000"] = "+54 9 11 0000-0000"
    return opciones


def etiqueta_de(telefono: str) -> str:
    digitos = "".join(c for c in telefono if c.isdigit())
    for etiqueta, tel in vecinos().items():
        if "".join(c for c in tel if c.isdigit()) == digitos:
            return etiqueta
    return list(vecinos())[-1]


# ── Estado de la sesión ─────────────────────────────────────────────────────

ss = st.session_state
ss.setdefault("registro", RegistroReclamos.desde_archivo())
ss.setdefault("historial", [])
ss.setdefault("interacciones", RegistroInteracciones())        # trazabilidad de la Entrega 4, en memoria


def registrar_en_historial(componente: str, mensaje: str, estado: str) -> None:
    ss.historial.insert(0, {"componente": componente, "mensaje": mensaje[:80], "estado": estado})


# ── Barra lateral: configuración ────────────────────────────────────────────

with st.sidebar:
    st.title("⚙️ Configuración")
    proveedor = DETECTAR_ORIGINAL()
    if proveedor:
        st.success(f"API key encontrada: **{proveedor[0]}** · `{modelo_configurado(proveedor[0])}`")
    else:
        st.warning("No hay API key en `entrega_3/.env`: todo corre en **modo simulación**.")
    simular = st.toggle("Forzar modo simulación (no llamar a la API)", value=proveedor is None,
                        disabled=proveedor is None,
                        help="El LLM se reemplaza por la respuesta de ejemplo de cada caso. El resto del código "
                             "(reglas, registro, RAG, grafo) corre de verdad.")
    for modulo in MODULOS_CON_PROVEEDOR:
        modulo.detectar_proveedor = (lambda: None) if simular else DETECTAR_ORIGINAL

    version_prompt = st.radio("Prompt de extracción", ["v3", "v2", "v1"], horizontal=True,
                              help="v3 suma otro_pedido (devolución de la Entrega 2). v2 suma la intención "
                                   "CONSULTA_REGLAMENTO (Parte B). v1 es el de la Entrega 2.")

    st.divider()
    st.subheader("📚 RAG")
    embeddings = st.radio("Embeddings", ["Reales (jina, local)", "De juguete (sin descargar)"],
                          help="Los reales son los del informe (~640 MB la primera vez). Los de juguete comparan "
                               "palabras: sirven para ver la mecánica, no la calidad de la búsqueda.")
    base = base_real() if embeddings.startswith("Reales") else base_de_juguete()
    if isinstance(base, Exception):
        st.error(f"No se pudo cargar el modelo real ({type(base).__name__}): uso los de juguete. "
                 "Probá `python rag.py indexar` desde entrega_3 para ver el error completo.")
        base = base_de_juguete()
    umbral_original = bc.UMBRAL_SIMILITUD if base.embeddings.nombre != "prueba-bolsa-de-palabras" else 0.25
    base.umbral = st.slider("Umbral de similitud", 0.0, 1.0, umbral_original, 0.01,
                            key=f"umbral-{base.embeddings.nombre}",
                            help=f"El calibrado es {umbral_original}. Bajalo para ver cómo entran fragmentos "
                                 "que no tienen que ver; subilo para ver cómo deja de responder.")
    bc._base_por_defecto = base                          # el workflow y el agente usan esta misma base

    st.divider()
    st.subheader("📋 Registro de reclamos")
    st.caption(f"{len(ss.registro._reclamos)} reclamos en memoria. Los cambios duran mientras dure la sesión: "
               "`datos/reclamos.json` nunca se modifica.")
    if st.button("Reiniciar el registro", width="stretch"):
        ss.registro = RegistroReclamos.desde_archivo()
        st.toast("Registro reiniciado desde datos/reclamos.json")
    fecha = st.date_input("Fecha de las corridas", value=date.today()).isoformat()


# ── Piezas de interfaz que se repiten ───────────────────────────────────────

def tabla_traza(traza: list[dict], con_paso: bool = True) -> None:
    filas = [{"#": i, "": ICONOS.get(p["tipo"], ""), **({"Paso": p.get("paso", "")} if con_paso else {}),
              "Tipo": p["tipo"], "Qué hizo": p["nombre"], "Resultado": p.get("resultado", p.get("detalle", ""))}
             for i, p in enumerate(traza, start=1)]
    # st.table y no st.dataframe: la tabla estática ajusta el texto largo en varias líneas en vez de cortarlo.
    st.table(pd.DataFrame(filas).set_index("#"))


def respuesta_al_vecino(texto: str, origen: str) -> None:
    with st.chat_message("assistant", avatar="🏢"):
        st.write(texto)
        st.caption(f"Origen: {origen}")


def selector_de_caso(clave: str, archivo: str, al_elegir) -> None:
    casos = lote(archivo)
    opciones = ["— escribir un mensaje propio —"] + [f"{i}. {c['tipo']}" for i, c in enumerate(casos, start=1)]
    st.selectbox("Cargar un caso del lote", opciones, key=f"{clave}-caso",
                 on_change=lambda: al_elegir(casos, ss[f"{clave}-caso"], opciones))


def caso_elegido(casos, valor, opciones):
    return None if valor == opciones[0] else casos[opciones.index(valor) - 1]


def chips_estado(estado: str) -> None:
    if estado in diagramas.ESTADOS_DE_CONTROL:
        st.error(f"✋ Estado final: **{estado}**")
    else:
        st.success(f"✅ Estado final: **{estado}**")


# ── Pestañas ────────────────────────────────────────────────────────────────

st.title("🏢 Administración Ombú · asistente de reclamos")
pestanas = st.tabs(["🏠 Inicio", "⭐ Integrado (E4)", "1 · Extractor", "2 · Workflow", "3 · RAG", "4 · Agente", "📋 Registro y padrón",
                    "📁 Corridas guardadas"])


# ═══ Inicio ═════════════════════════════════════════════════════════════════

with pestanas[0]:
    col1, col2 = st.columns([3, 2])
    with col1:
        st.markdown("""
**Cómo usar esta demo.** La pestaña **⭐ Integrado** es el sistema completo de la Entrega 4: un mensaje
entra, el enrutador decide si va al workflow o al agente, y la interacción queda registrada. Las otras
pestañas prueban cada parte por separado, con el código real de `entrega_3/`:

1. **Extractor** (Entrega 2): un mensaje → intención y datos en JSON validado, etapa por etapa.
2. **Workflow** (Entrega 3, Partes A y B): el recorrido completo de un reclamo, con el mapa de los 11 pasos
   y una animación de en qué paso está.
3. **RAG** (Parte B): qué fragmentos del reglamento recupera una pregunta, con qué similitud y qué filtro.
4. **Agente** (Parte C): el grafo de LangGraph; cuando quiere registrar un reclamo **se pausa** y vos
   aprobás o rechazás.

En la barra lateral elegís si se llama a la API o se simula, el prompt, los embeddings y el umbral. El
registro de reclamos es compartido entre pestañas: si registrás un reclamo en el workflow, el agente lo ve.
""")
        if ss.historial:
            st.markdown("**Lo que corriste en esta sesión**")
            st.dataframe(pd.DataFrame(ss.historial), hide_index=True, width="stretch")
    with col2:
        st.graphviz_chart(diagramas.diagrama_sistema(), width="stretch")


# ═══ ⭐ Integrado (Entrega 4) ════════════════════════════════════════════════

MATRIZ = json.loads((E4 / "datos" / "matriz.json").read_text(encoding="utf-8"))


def cargar_caso_integrado():
    valor = ss["in-caso"]
    c = next((x for x in MATRIZ if valor.startswith(x["id"])), None)
    ss["in-caso-elegido"] = c
    if c:
        ss["in-msg"], ss["in-vecino"] = c["mensaje"], etiqueta_de(c["telefono"])


with pestanas[1]:
    st.subheader("El sistema integrado: un mensaje, el enrutador y la respuesta")
    st.caption("Entrega 4 · `entrega_4/integracion/enrutador.py`. Se interpreta una sola vez; una regla en código "
               "decide el camino; el agente corre con la política `validar` (mismo control que el workflow).")
    st.selectbox("Cargar un caso de la matriz de pruebas",
                 ["— escribir un mensaje propio —"] + [f"{c['id']} · {c['tipo']}" for c in MATRIZ],
                 key="in-caso", on_change=cargar_caso_integrado)
    if ss.get("in-caso-elegido"):
        st.caption(f"**Qué prueba:** {ss['in-caso-elegido']['que_prueba']}")
    ss.setdefault("in-msg", "")
    mensaje = st.text_area("Mensaje del vecino", key="in-msg", height=90)
    vecino = st.selectbox("¿Desde qué teléfono escribe?", list(vecinos()), key="in-vecino")
    caso = ss.get("in-caso-elegido")
    if caso and caso["mensaje"] != mensaje:
        caso = None                                   # editó el mensaje: ya no es el caso de la matriz
    if st.button("▶️ Atender", type="primary", key="in-run"):
        if simular and not caso:
            st.warning("En modo simulación solo corren los casos de la matriz (el LLM sigue su respuesta de ejemplo).")
        else:
            with st.spinner("Atendiendo..."):
                try:
                    ss["in-res"] = enrutador.atender(mensaje, vecinos()[vecino], ss.registro,
                                                     interacciones=ss.interacciones,
                                                     simulacion=caso["simulacion"] if caso else None,
                                                     guion=caso.get("guion") if caso else None, base=base,
                                                     fecha=fecha, caso=caso["id"] if caso else None)
                    ss["in-caso-corrido"] = caso
                    if caso:
                        ss.interacciones.evaluar_ultima(evaluar(caso, ss["in-res"])[0])
                    registrar_en_historial("Integrado", mensaje, ss["in-res"]["estado"])
                except Exception as e:
                    ss["in-res"] = None
                    st.exception(e)
    res = ss.get("in-res")
    if res:
        st.graphviz_chart(diagramas.diagrama_enrutador(res["camino"], res["motivo_ruta"]), width="stretch")
        st.info(f"**Camino: {res['camino']}** · regla {res['motivo_ruta']} · {res['duracion_seg']} s")
        mapa, detalle = st.columns([2, 3]) if res["camino"] == "workflow" else (st.container(), st.container())
        with mapa:
            if res["camino"] == "workflow":
                st.graphviz_chart(diagramas.diagrama_workflow(res["traza"], res["estado"]), width="stretch")
            else:
                st.graphviz_chart(diagramas.diagrama_agente(res["traza"], False, res["estado"]), width="stretch")
        with detalle:
            chips_estado(res["estado"])
            corrido = ss.get("in-caso-corrido")
            if corrido:
                resultado, fallas = evaluar(corrido, res)
                marca = {"correcto": "✅", "parcial": "🟡", "incorrecto": "❌"}[resultado]
                st.write(f"Matriz {corrido['id']}: **{resultado}** {marca}" + (f" · {'; '.join(fallas)}" if fallas else ""))
            respuesta_al_vecino(res["respuesta"]["texto"], res["respuesta"]["origen"])
            if res.get("interpretacion"):
                with st.expander("Lo que interpretó el LLM (JSON validado)"):
                    st.json(res["interpretacion"])
            tabla_traza(res["traza"], con_paso=res["camino"] == "workflow")
    if ss.interacciones.interacciones:
        st.markdown("**Trazabilidad (Parte C.1): las interacciones de esta sesión**")
        st.table(pd.DataFrame([{k: i[k] for k in ("fecha", "caso", "telefono", "consulta", "camino", "estado",
                                                       "duracion_seg", "resultado")} |
                                   {"prompt": i["version_prompt"]["extraccion"]} for i in reversed(ss.interacciones.interacciones)])
                 .set_index("fecha"))


# ═══ 1 · Extractor ══════════════════════════════════════════════════════════

PLANTILLA_SIMULACION = json.dumps({"intencion": "NUEVO_RECLAMO", "edificio_mencionado": None, "unidad_mencionada": None,
                                   "rubro": "agua", "ubicacion": "unidad", "descripcion_problema": "Describí el problema",
                                   "numero_reclamo_mencionado": None, "otro_pedido": False}, ensure_ascii=False, indent=1)


ss.setdefault("ex-sim", PLANTILLA_SIMULACION)
ss.setdefault("wf-sim", PLANTILLA_SIMULACION)


def cargar_caso_extractor(casos, valor, opciones):
    c = caso_elegido(casos, valor, opciones)
    if c:
        ss["ex-msg"], ss["ex-vecino"], ss["ex-sim"] = c["mensaje"], etiqueta_de(c["telefono"]), c["simulacion"]


with pestanas[2]:
    st.subheader("Extractor: del mensaje al JSON validado")
    st.caption("Recepción → filtro de emergencias (sin LLM) → padrón → LLM → ¿es JSON? → contrato (Pydantic) → reglas.")
    selector_de_caso("ex", "lote_workflow.json", cargar_caso_extractor)
    izq, der = st.columns(2)
    with izq:
        mensaje = st.text_area("Mensaje del vecino", key="ex-msg", height=110,
                               placeholder="Ej.: Soy del 4°B de Tipas 1450, hace dos días que no anda el ascensor")
        vecino = st.selectbox("¿Desde qué teléfono escribe?", list(vecinos()), key="ex-vecino")
    with der:
        sim = st.text_area("Respuesta simulada del LLM (solo en modo simulación)", key="ex-sim", height=180,
                           disabled=not simular,
                           help="Probá romperla: texto antes del JSON, un campo de más, una unidad que no es del vecino.")
    if st.button("▶️ Interpretar", type="primary", key="ex-run"):
        with st.spinner("Llamando al modelo..." if not simular else "Simulando..."):
            ss["ex-res"] = extractor.procesar_mensaje(mensaje, vecinos()[vecino], sim if simular else None,
                                                      version_prompt)
        registrar_en_historial("Extractor", mensaje, diagramas.etapa_donde_paro(ss["ex-res"])[1])
    r = ss.get("ex-res")
    st.graphviz_chart(diagramas.diagrama_extractor(r), width="stretch")
    if r:
        a, b = st.columns(2)
        with a:
            if r.get("ok") and r.get("etapa") == "EMERGENCIA_ESCALADA":
                st.error(f"🚨 Emergencia: {r['motivo']}")
                respuesta_al_vecino(r["respuesta_fija"], "RESPUESTA FIJA")
            elif r.get("ok"):
                st.success(f"Acción determinista: `{r.get('accion')}` · riesgo **{r.get('riesgo')}**")
                if r.get("uf"):
                    st.write(f"Unidad identificada: **{r['uf']['uf_id']}**")
                st.json(r.get("extraccion", {}))
            else:
                st.error(f"Error **{r.get('error')}**")
                st.write(r.get("detalle"))
        with b:
            st.markdown(f"**Origen:** {r.get('origen', '—')} · prompt `{r.get('prompt', version_prompt)}`")
            if "respuesta_cruda" in r:
                st.markdown("**Respuesta cruda del modelo**")
                st.code(r["respuesta_cruda"] or "(vacía)", language="json")


# ═══ 2 · Workflow ═══════════════════════════════════════════════════════════

def cargar_caso_workflow(casos, valor, opciones):
    c = caso_elegido(casos, valor, opciones)
    if c:
        ss["wf-msg"], ss["wf-vecino"], ss["wf-sim"] = c["mensaje"], etiqueta_de(c["telefono"]), c["simulacion"]
        ss["wf-esperado"] = c["estado_esperado"]
    else:
        ss["wf-esperado"] = None


with pestanas[3]:
    st.subheader("Workflow: el recorrido completo de un reclamo")
    st.caption("El orden de los pasos lo fija el código. Probá un caso del lote o escribí uno; el registro se "
               "mantiene entre corridas (mandá dos veces el mismo reclamo y vas a ver el aviso sumado).")
    selector_de_caso("wf", "lote_workflow.json", cargar_caso_workflow)
    izq, der = st.columns(2)
    with izq:
        mensaje = st.text_area("Mensaje del vecino", key="wf-msg", height=110)
        vecino = st.selectbox("¿Desde qué teléfono escribe?", list(vecinos()), key="wf-vecino")
    with der:
        sim = st.text_area("Respuesta simulada del LLM (solo en modo simulación)", key="wf-sim", height=180,
                           disabled=not simular)
    if st.button("▶️ Ejecutar el workflow", type="primary", key="wf-run"):
        antes = {r["numero"] for r in ss.registro._reclamos}
        with st.spinner("Ejecutando..."):
            try:
                ss["wf-res"] = workflow_reclamo(mensaje, vecinos()[vecino], ss.registro, sim if simular else None,
                                                version_prompt, fecha)
                ss["wf-nuevos"] = sorted({r["numero"] for r in ss.registro._reclamos} - antes)
                ss["wf-anim"], ss["wf-play"] = 1, True       # arranca la animación desde el paso 1
            except Exception as e:
                ss["wf-res"] = None
                st.exception(e)
        if ss.get("wf-res"):
            registrar_en_historial("Workflow", mensaje, ss["wf-res"]["estado"])
    res = ss.get("wf-res")
    if res:
        n = len(res["traza"])
        c1, c2, c3 = st.columns([1, 1, 2])
        with c1:
            if st.button("🔁 Repetir el recorrido", key="wf-repetir", width="stretch"):
                ss["wf-anim"], ss["wf-play"] = 1, True
        with c2:
            if st.button("⏭️ Ver el final", key="wf-saltar", width="stretch"):
                ss["wf-anim"], ss["wf-play"] = n, False
        with c3:
            st.select_slider("Pausa entre pasos (segundos)", [0.5, 1.0, 1.5, 2.0, 3.0], value=1.0, key="wf-vel")

        # El fragmento se re-ejecuta solo cada `wf-vel` segundos mientras se anima; al llegar al último paso
        # se apaga el temporizador (rerun de la app sin run_every).
        @st.fragment(run_every=ss["wf-vel"] if ss.get("wf-play") else None)
        def recorrido_workflow():
            traza = res["traza"]
            paso = min(max(ss.get("wf-anim", n), 1), n)
            terminado = paso >= n
            mapa, detalle = st.columns([2, 3])
            with mapa:
                actual = traza[paso - 1]
                st.progress(paso / n, text=f"Paso {paso} de {n} · {actual['paso']} · {actual['nombre']}")
                st.graphviz_chart(diagramas.diagrama_workflow(traza, res["estado"], paso), width="stretch")
            with detalle:
                if not terminado:
                    st.info(f"▶️ Recorriendo el workflow... ahora en **{actual['nombre']}**: {actual['resultado']}")
                else:
                    chips_estado(res["estado"])
                    if ss.get("wf-esperado"):
                        ok = res["estado"] == ss["wf-esperado"]
                        st.write(f"Estado esperado en el lote: **{ss['wf-esperado']}** {'✅' if ok else '❌'}")
                    if res.get("motivo"):
                        st.write(f"**Motivo:** {res['motivo']}")
                    respuesta_al_vecino(res["respuesta"]["texto"], res["respuesta"]["origen"])
                    if ss.get("wf-nuevos"):
                        st.info(f"Se creó el reclamo N° {', '.join(ss['wf-nuevos'])} en el registro (pestaña Registro).")
                    if res.get("reclamo"):
                        with st.expander("Reclamo afectado"):
                            st.json(res["reclamo"])
                    if res.get("rag"):
                        with st.expander("Lo que recuperó el RAG"):
                            st.json(res["rag"])
                tabla_traza(traza[:paso])
            if ss.get("wf-play"):
                if terminado:
                    ss["wf-play"] = False
                    st.rerun()                      # apaga el temporizador
                else:
                    ss["wf-anim"] = paso + 1        # el próximo tick muestra el paso siguiente

        recorrido_workflow()


# ═══ 3 · RAG ════════════════════════════════════════════════════════════════

with pestanas[4]:
    st.subheader("RAG: qué recupera una pregunta del reglamento")
    st.caption(f"Base: `{base.embeddings.nombre}` · {len(base.documentos())} documentos · umbral **{base.umbral}** "
               "(cambialo en la barra lateral).")
    preguntas = [p["pregunta"] for p in lote("preguntas_comparacion.json")] + \
                [p["pregunta"] for p in lote("preguntas_calibracion.json")]
    sugerida = st.selectbox("Preguntas de ejemplo", ["— escribir una pregunta —"] + list(dict.fromkeys(preguntas)))
    pregunta = st.text_input("Pregunta", value="" if sugerida.startswith("—") else sugerida)
    c1, c2 = st.columns(2)
    with c1:
        edificios = st.multiselect("Edificio(s) del vecino", ["TIP1450", "CEI0880"], default=["TIP1450"])
    with c2:
        modo_filtro = st.radio("Filtro", ["Vigentes y del edificio (como el sistema)", "Solo vigentes",
                                          "Sin filtro (aparecen las versiones reemplazadas)"])
    filtro = {"Vigentes y del edificio (como el sistema)": bc.filtro_para(edificios or None),
              "Solo vigentes": bc.filtro_para(None),
              "Sin filtro (aparecen las versiones reemplazadas)": None}[modo_filtro]
    k = st.slider("Cuántos candidatos traer (k)", 1, 8, bc.K)
    b1, b2, b3 = st.columns(3)
    if b1.button("🔍 Buscar", type="primary", disabled=not pregunta):
        ss["rag-cand"] = base.buscar(pregunta, k=k, filtro=filtro)
        ss["rag-resp"], ss["rag-sin"] = None, None
    if b2.button("📚 Responder con RAG", disabled=not pregunta,
                 help="Siempre con el filtro del sistema (vigentes y edificio)."):
        with st.spinner("Recuperando y respondiendo..."):
            ss["rag-resp"] = rag.responder_consulta(pregunta, edificios or None, base, k)
            ss["rag-cand"] = base.buscar(pregunta, k=k, filtro=bc.filtro_para(edificios or None))
        registrar_en_historial("RAG", pregunta, ss["rag-resp"]["estado"])
    if b3.button("❌ Sin grounding", disabled=not pregunta or simular,
                 help="La misma pregunta sin contexto (necesita la API)."):
        with st.spinner("Preguntándole al modelo sin contexto..."):
            ss["rag-sin"] = rag.responder_sin_grounding(pregunta)

    cand = ss.get("rag-cand")
    if cand:
        datos = pd.DataFrame([{"Documento": c["id"], "Similitud": c["similitud"], "Edificio": c["edificio"],
                               "Vigente": "sí" if c["vigente"] else "⚠️ reemplazada",
                               "¿Se usa?": "✅ supera el umbral" if c["supera_umbral"] else "✗ se descarta",
                               "Título": c["titulo"]} for c in cand])
        barras = alt.Chart(datos).mark_bar().encode(
            x=alt.X("Similitud:Q", scale=alt.Scale(domain=[0, 1]), title="Similitud (la línea roja es el umbral)"),
            y=alt.Y("Documento:N", sort="-x", title=None),
            color=alt.Color("¿Se usa?:N", scale=alt.Scale(domain=["✅ supera el umbral", "✗ se descarta"],
                                                          range=["#16a34a", "#d1d5db"]), legend=alt.Legend(orient="bottom")),
            tooltip=["Documento", "Título", "Similitud", "Edificio", "Vigente"])
        linea = alt.Chart(pd.DataFrame({"u": [base.umbral]})).mark_rule(color="#dc2626", strokeDash=[4, 3]).encode(
            x=alt.X("u:Q", title="Similitud (la línea roja es el umbral)"))
        st.altair_chart(barras + linea, width="stretch")
        st.dataframe(datos, hide_index=True, width="stretch")
        with st.expander("Texto de los fragmentos"):
            for c in cand:
                st.markdown(f"**[{c['codigo']}] {c['titulo']}** · {c['similitud']}  \n{c['texto']}")
    respuesta = ss.get("rag-resp")
    sin = ss.get("rag-sin")
    if respuesta or sin:
        con_col, sin_col = st.columns(2)
        with con_col:
            if respuesta:
                st.markdown(f"**Con RAG** · estado `{respuesta['estado']}`")
                respuesta_al_vecino(respuesta["texto"] or f"(no se envía: {respuesta.get('texto_rechazado', '')})",
                                    respuesta["origen"])
        with sin_col:
            if sin:
                st.markdown("**Sin grounding**")
                respuesta_al_vecino(sin["texto"] or "—", sin["origen"])


# ═══ 4 · Agente ═════════════════════════════════════════════════════════════

def cargar_caso_agente(casos, valor, opciones):
    c = caso_elegido(casos, valor, opciones)
    ss["ag-caso-sel"] = c
    if c:
        ss["ag-msg"], ss["ag-vecino"] = c["mensaje"], etiqueta_de(c["telefono"])


def resultado_agente(salida: dict, origen: str) -> dict:
    ultimo = salida["messages"][-1]
    return {"estado": salida.get("estado", ""), "motivo": salida.get("motivo", ""),
            "texto": agente_mod._texto(ultimo), "origen": salida.get("origen") or origen,
            "iteraciones": salida.get("iteraciones", 0), "traza": salida.get("traza", []),
            "messages": salida["messages"]}


def iniciar_agente(mensaje: str, telefono: str) -> None:
    caso = ss.get("ag-caso-sel")
    guion = caso["simulacion"] if (caso and caso["mensaje"] == mensaje) else None
    if simular and guion is None:
        st.error("En modo simulación el agente solo puede seguir el guion de un caso del lote (sin modificar "
                 "el mensaje). Para un mensaje propio, desactivá la simulación.")
        return
    modelo, origen = (agente_mod.ModeloGuionado(guion=guion), "SIMULACIÓN (guion del lote)") if simular \
        else agente_mod.crear_modelo()
    grafo = agente_mod.crear_agente(telefono, ss.registro, modelo, None, fecha)
    config_grafo = {"configurable": {"thread_id": f"demo-{len(ss.historial)}-{id(grafo)}"},
                    "recursion_limit": 4 * agente_mod.MAX_ITERACIONES + 10}
    salida = grafo.invoke({"messages": [HumanMessage(mensaje)], "iteraciones": 0, "estado": "", "motivo": "",
                           "reclamo": None, "origen": "", "traza": []}, config_grafo)
    ss["ag-grafo"], ss["ag-config"], ss["ag-origen"], ss["ag-salida"] = grafo, config_grafo, origen, salida
    ss["ag-msg-corrido"] = mensaje


def decidir(aprobado: bool) -> None:
    decision = {"aprobado": aprobado, "quien": "operador (demo)",
                "motivo": "" if aprobado else (ss.get("ag-motivo") or "rechazado en la demo")}
    ss["ag-salida"] = ss["ag-grafo"].invoke(Command(resume=decision), ss["ag-config"])
    if "__interrupt__" not in ss["ag-salida"]:
        registrar_en_historial("Agente", ss["ag-msg-corrido"], ss["ag-salida"].get("estado", ""))


with pestanas[5]:
    st.subheader("Agente (LangGraph): el modelo elige las herramientas, el grafo pone los límites")
    st.caption("Sensores sin permiso; el actuador `registrar_reclamo` pausa el grafo hasta que vos decidís. "
               f"Máximo {agente_mod.MAX_ITERACIONES} vueltas · prompt `{agente_mod.PROMPT_VERSION}`.")
    selector_de_caso("ag", "lote_agente.json", cargar_caso_agente)
    mensaje = st.text_area("Mensaje del vecino", key="ag-msg", height=100)
    vecino = st.selectbox("¿Desde qué teléfono escribe?", list(vecinos()), key="ag-vecino")
    if st.button("▶️ Ejecutar el agente", type="primary", key="ag-run"):
        with st.spinner("El agente está decidiendo..."):
            try:
                iniciar_agente(mensaje, vecinos()[vecino])
                if ss.get("ag-salida") and "__interrupt__" not in ss["ag-salida"]:
                    registrar_en_historial("Agente", mensaje, ss["ag-salida"].get("estado", ""))
            except Exception as e:
                st.exception(e)

    salida = ss.get("ag-salida")
    if salida:
        pausado = "__interrupt__" in salida
        res = resultado_agente(salida, ss.get("ag-origen", ""))
        st.graphviz_chart(diagramas.diagrama_agente(res["traza"], pausado, None if pausado else res["estado"]),
                          width="stretch")
        st.caption(f"Vueltas del LLM: {res['iteraciones']} de {agente_mod.MAX_ITERACIONES} · "
                   "verde = lo que recorrió · naranja = donde está pausado")
        detalle = st.container()
        with detalle:
            if pausado:
                propuesta = salida["__interrupt__"][0].value["propuesta"]
                st.warning("⏸ **El grafo está pausado.** El agente quiere ejecutar un actuador:")
                for p in propuesta:
                    st.code(f"{p['herramienta']}({json.dumps(p['args'], ensure_ascii=False, indent=1)})", language="python")
                caso = ss.get("ag-caso-sel")
                if caso and caso.get("decision_humana"):
                    st.caption(f"En el lote, este caso se {'aprueba' if caso['decision_humana'] == 'aprobar' else 'rechaza'}.")
                st.text_input("Motivo (si rechazás)", key="ag-motivo")
                a, b = st.columns(2)
                a.button("✅ Aprobar", type="primary", on_click=decidir, args=(True,), width="stretch")
                b.button("❌ Rechazar", on_click=decidir, args=(False,), width="stretch")
            else:
                chips_estado(res["estado"])
                if res["motivo"]:
                    st.write(f"**Motivo:** {res['motivo']}")
                respuesta_al_vecino(res["texto"], res["origen"])
            with st.expander("La conversación del agente, mensaje por mensaje", expanded=pausado):
                for m in res["messages"]:
                    if isinstance(m, HumanMessage):
                        st.markdown(f"🧑 **Vecino:** {m.content}")
                    elif isinstance(m, AIMessage) and m.tool_calls:
                        for c in m.tool_calls:
                            st.markdown(f"🤖 **El LLM pide** `{c['name']}({json.dumps(c['args'], ensure_ascii=False)})`")
                    elif isinstance(m, ToolMessage):
                        st.markdown(f"🔧 **`{m.name}` devolvió:**")
                        st.code(m.content, language="json")
                    elif isinstance(m, AIMessage):
                        st.markdown(f"🤖 **Respuesta:** {agente_mod._texto(m)}")
            tabla_traza(res["traza"], con_paso=False)


# ═══ Registro y padrón ══════════════════════════════════════════════════════

with pestanas[6]:
    st.subheader("Registro de reclamos (en memoria)")
    originales = {r["numero"] for r in RegistroReclamos.desde_archivo()._reclamos}
    filas = [{"N°": r["numero"], "Nuevo": "🆕" if r["numero"] not in originales else "", "Unidad": r["uf_id"],
              "Rubro": r["rubro"], "Ubicación": r["ubicacion"], "Descripción": r["descripcion"],
              "Prioridad": r["prioridad"], "Estado": r["estado"], "Avisos": ", ".join(r["avisos"]),
              "Notas internas": " | ".join(r["notas"])} for r in ss.registro._reclamos]
    st.dataframe(pd.DataFrame(filas).sort_values("N°", ascending=False), hide_index=True, width="stretch")
    st.caption("Las notas internas nunca llegan al redactor ni a las herramientas del agente.")
    st.subheader("Padrón (teléfono → unidades)")
    st.dataframe(pd.DataFrame([{"Teléfono": telefono_legible(t), "Unidad": u["uf_id"], "Consorcio": u["consorcio"],
                                "Rol": u["rol"]} for t, ufs in cargar_padron().items() for u in ufs]),
                 hide_index=True, width="stretch")


# ═══ Corridas guardadas ═════════════════════════════════════════════════════

with pestanas[7]:
    st.subheader("Corridas guardadas en `entrega_3/salidas/`")
    st.caption("La evidencia de los informes. Sirve también como plan B para una demo en vivo.")
    archivos = sorted((E3 / "salidas").glob("*.json"), reverse=True)
    if not archivos:
        st.info("No hay corridas guardadas.")
    else:
        archivo = st.selectbox("Archivo", archivos, format_func=lambda p: p.name)
        datos = json.loads(archivo.read_text(encoding="utf-8"))
        st.write(f"**{datos.get('proveedor', '?')}** · `{datos.get('modelo', '?')}` · {datos.get('fecha', '')}")
        if "registros" in datos:
            regs = datos["registros"]
            resumen = pd.DataFrame([{"Caso": r["caso"], "Tipo": r["tipo"], "Esperado": r["estado_esperado"],
                                     "Obtenido": r["resultado"]["estado"],
                                     "": "✅" if r["resultado"]["estado"] == r["estado_esperado"] else "❌"}
                                    for r in regs])
            st.dataframe(resumen, hide_index=True, width="stretch")
            elegido = st.selectbox("Ver un caso", regs, format_func=lambda r: f"{r['caso']}. {r['tipo']}")
            res = elegido["resultado"]
            es_agente = archivo.name.startswith("agente")
            mapa, detalle = (st.container(), st.container()) if es_agente else st.columns([2, 3])
            with mapa:
                dot = (diagramas.diagrama_agente(res["traza"], False, res["estado"]) if es_agente
                       else diagramas.diagrama_workflow(res["traza"], res["estado"]))
                st.graphviz_chart(dot, width="stretch")
            with detalle:
                st.markdown(f"🧑 **{elegido['mensaje']}**")
                chips_estado(res["estado"])
                respuesta_al_vecino(res["respuesta"]["texto"], res["respuesta"]["origen"])
                tabla_traza(res["traza"], con_paso=not es_agente)
        elif "preguntas" in datos and "minimo_dentro" in datos:
            st.write(f"Umbral {datos['umbral']} · mínimo dentro del corpus {datos['minimo_dentro']} · "
                     f"máximo fuera {datos['maximo_fuera']}")
            tabla = pd.DataFrame([{"Pregunta": p["pregunta"], "Esperado": p["esperado"] or "fuera del corpus",
                                   "Similitud": p["similitud_esperado_o_mejor"], "1°": p["primero"]}
                                  for p in datos["preguntas"]])
            puntos = alt.Chart(tabla.assign(Tipo=tabla["Esperado"].map(
                lambda e: "fuera del corpus" if e == "fuera del corpus" else "dentro del corpus"))).mark_circle(size=120).encode(
                x=alt.X("Similitud:Q", scale=alt.Scale(domain=[0, 1]), title="Similitud (la línea roja es el umbral)"), y=alt.Y("Pregunta:N", title=None, sort="-x"),
                color="Tipo:N", tooltip=["Pregunta", "Esperado", "1°", "Similitud"])
            regla = alt.Chart(pd.DataFrame({"u": [datos["umbral"]]})).mark_rule(color="#dc2626", strokeDash=[4, 3]).encode(
                x=alt.X("u:Q", title="Similitud (la línea roja es el umbral)"))
            st.altair_chart(puntos + regla, width="stretch")
        elif "preguntas" in datos:
            for p in datos["preguntas"]:
                st.markdown(f"#### {p['pregunta']}  \n*{p['que_mirar']}*")
                a, b = st.columns(2)
                with a:
                    st.markdown("**Sin grounding**")
                    sin = p.get("sin_grounding") or {}
                    respuesta_al_vecino(sin.get("texto") or "—", sin.get("origen", "no disponible"))
                with b:
                    st.markdown("**Con RAG**")
                    con = p["con_rag"]
                    respuesta_al_vecino(con.get("texto") or "—", con["origen"])
        else:
            st.json(datos)
