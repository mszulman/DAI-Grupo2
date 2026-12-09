"""
Pruebas del agente (Parte C). Sin API: el LLM es un ModeloGuionado que sigue un guion fijo, pero el
grafo, las herramientas, la pausa para aprobación humana y la validación corren de verdad.
"""

import json

import pytest
from embeddings_prueba import EmbeddingsDePrueba

from ombu.agente import MAX_ITERACIONES, ModeloGuionado, correr_agente, crear_agente, validar_respuesta_agente
from ombu.base_conocimiento import UMBRAL_SIMILITUD, BaseConocimiento, cargar_corpus
from ombu.config import RAIZ_PROYECTO
from ombu.registro import RegistroReclamos
from ombu.reglas import RESPUESTA_EMERGENCIA

TIPAS_4B = "+54 9 11 5555-0101"
CEIBO_1D = "+54 9 11 5555-0303"
OBRAS = "horario permitido para obras y arreglos de técnicos"
CERRADURA = {"herramienta": "registrar_reclamo",
             "args": {"rubro": "cerrajeria", "ubicacion": "espacio_comun",
                      "descripcion": "La puerta de entrada del edificio no cierra"}}


@pytest.fixture(scope="module")
def base():
    return BaseConocimiento(EmbeddingsDePrueba(), en_memoria=True, umbral=0.25).abrir()


@pytest.fixture
def registro():
    return RegistroReclamos.desde_archivo()


def aprobar(_propuesta):
    return {"aprobado": True, "quien": "operador de prueba"}


def rechazar(_propuesta):
    return {"aprobado": False, "quien": "operador de prueba", "motivo": "falta una foto"}


def correr(mensaje, telefono, guion, registro, base, decidir=aprobar):
    return correr_agente(mensaje, telefono, registro, decidir, base=base, fecha="2026-12-01",
                         modelo=ModeloGuionado(guion=guion))


def tipos(r):
    return [p["tipo"] for p in r["traza"]]


def test_el_grafo_tiene_los_nodos_del_diseno(registro, base):
    grafo = crear_agente(TIPAS_4B, registro, ModeloGuionado(guion=[{"responder": "hola"}]), base)
    assert set(grafo.get_graph().nodes) >= {"filtro", "agente", "sensores", "aprobacion", "limite", "validar"}


def test_un_mensaje_con_dos_pedidos_usa_dos_sensores_y_responde(registro, base):
    guion = [{"llamar": [{"herramienta": "consultar_reclamos", "args": {"rubro": "agua"}},
                         {"herramienta": "consultar_reglamento", "args": {"pregunta": OBRAS}}]},
             {"responder": "Tu reclamo N° 3021 está en curso. Las obras se hacen de lunes a viernes de 9 a 18, "
                           "sin sábados (REG-TIP-OBRAS)."}]
    r = correr("¿Qué pasó con la filtración? ¿Puede venir el plomero un sábado?", TIPAS_4B, guion, registro, base)
    assert r["estado"] == "RESPONDIDO"
    assert r["herramientas_usadas"] == ["consultar_reclamos", "consultar_reglamento"]
    assert "Humano" not in tipos(r)                         # los sensores no piden aprobación


def test_el_actuador_espera_a_la_persona_y_recien_despues_escribe(registro, base):
    vistos = []

    def decidir(propuesta):
        vistos.append((propuesta, registro.buscar_por_numero("3051")))
        return aprobar(propuesta)

    guion = [{"llamar": [CERRADURA]}, {"responder": "Registramos tu reclamo N° 3051."}]
    r = correr("La puerta de entrada no cierra", CEIBO_1D, guion, registro, base, decidir)
    propuesta, antes = vistos[0]
    assert propuesta["propuesta"][0]["herramienta"] == "registrar_reclamo"
    assert antes is None                                    # en la pausa todavía no se había escrito nada
    assert r["estado"] == "RECLAMO_REGISTRADO" and registro.buscar_por_numero("3051")["uf_id"] == "CEI0880-1D"
    assert tipos(r).index("Humano") < tipos(r).index("Herramienta (actuador)")


def test_si_la_persona_rechaza_no_se_registra_nada(registro, base):
    guion = [{"llamar": [CERRADURA]}, {"responder": "Registramos tu reclamo N° 3051."}]
    r = correr("La puerta de entrada no cierra", CEIBO_1D, guion, registro, base, rechazar)
    assert r["estado"] == "REVISION_HUMANA" and "falta una foto" in r["motivo"]
    assert registro.buscar_por_numero("3051") is None
    assert "Herramienta (actuador)" not in tipos(r)


def test_la_emergencia_se_escala_sin_llamar_al_llm(registro, base):
    r = correr("Hay olor a gas en el palier", TIPAS_4B, [{"llamar": [CERRADURA]}], registro, base)
    assert r["estado"] == "EMERGENCIA_ESCALADA" and "LLM" not in tipos(r)


def test_segunda_red_si_el_llm_ve_una_emergencia_que_el_filtro_no_vio_se_escala(registro, base):
    # Devolución de la Entrega 1: escalar si la detecta la regla O el modelo.
    mensaje = "Se siente algo raro en el aire del sótano y a mi hija le duele mucho la cabeza"
    escalar = {"herramienta": "escalar_emergencia", "args": {"motivo": "posible monóxido"}}
    r = correr(mensaje, TIPAS_4B, [{"llamar": [escalar]}, {"responder": "no debería llegar"}], registro, base)
    assert r["estado"] == "EMERGENCIA_ESCALADA" and "Detectada por el LLM" in r["motivo"]
    assert "Humano" not in tipos(r)                        # no espera una aprobación
    assert r["respuesta"]["texto"] == RESPUESTA_EMERGENCIA  # respuesta fija, no la redacta el LLM


def test_escalar_gana_aunque_el_llm_pida_tambien_un_actuador(registro, base):
    escalar = {"herramienta": "escalar_emergencia", "args": {"motivo": "cables pelados"}}
    r = correr("Hay un problema en la escalera", TIPAS_4B, [{"llamar": [CERRADURA, escalar]}], registro, base)
    assert r["estado"] == "EMERGENCIA_ESCALADA" and registro.buscar_por_numero("3051") is None


def test_telefono_desconocido_no_llega_al_llm(registro, base):
    r = correr("No anda el ascensor", "+54 9 11 0000-0000", [{"responder": "hola"}], registro, base)
    assert r["estado"] == "REVISION_HUMANA" and "LLM" not in tipos(r)


def test_si_el_agente_da_vueltas_sin_terminar_se_corta(registro, base):
    guion = [{"llamar": [{"herramienta": "consultar_reclamos", "args": {}}]}]     # se repite para siempre
    r = correr("¿Qué pasó con lo mío?", TIPAS_4B, guion, registro, base)
    assert r["estado"] == "REVISION_HUMANA" and "Superó" in r["motivo"]
    assert r["iteraciones"] == MAX_ITERACIONES + 1


@pytest.mark.parametrize("respuesta, motivo", [
    ("Tu reclamo N° 3099 está resuelto.", "cita reclamos"),
    ("Según la regla (POL-INVENTADA) te corresponde.", "cita reglas"),
    ("Listo, tu reintegro está aprobado y te depositamos $45.000.", "montos"),
])
def test_una_respuesta_con_datos_inventados_no_se_envia(registro, base, respuesta, motivo):
    guion = [{"llamar": [{"herramienta": "consultar_reclamos", "args": {"rubro": "agua"}}]}, {"responder": respuesta}]
    r = correr("¿Qué pasó con la filtración?", TIPAS_4B, guion, registro, base)
    assert r["estado"] == "REVISION_HUMANA" and motivo in r["motivo"]
    assert respuesta not in r["respuesta"]["texto"]


def test_un_reclamo_ajeno_llega_como_error_y_la_respuesta_no_lo_detalla(registro, base):
    guion = [{"llamar": [{"herramienta": "consultar_reclamos", "args": {"numero_reclamo": "3050"}}]},
             {"responder": "El reclamo N° 3050 no corresponde a tu unidad ni a tu edificio, así que no puedo informarlo."}]
    r = correr("¿Qué pasó con el reclamo 3050?", TIPAS_4B, guion, registro, base)
    assert r["estado"] == "RESPONDIDO" and "electricidad" not in r["respuesta"]["texto"]


def test_si_el_llm_devuelve_el_json_despues_de_registrar_se_usa_la_plantilla(registro, base):
    """Corrida real del 01/12 (caso 4): el modelo respondió copiando el JSON de la herramienta."""
    guion = [{"llamar": [CERRADURA]}, {"responder": '{"resultado": "registrado", "numero_reclamo": "3051"}'}]
    r = correr("La puerta de entrada no cierra", CEIBO_1D, guion, registro, base)
    assert r["estado"] == "RECLAMO_REGISTRADO"                 # el reclamo ya se escribió: no se dice otra cosa
    assert r["respuesta"]["texto"].startswith("Registramos tu reclamo N° 3051: La puerta de entrada")
    assert r["respuesta"]["origen"].startswith("PLANTILLA") and "JSON" in r["motivo"]


def test_una_cita_con_guiones_tipograficos_tambien_se_valida():
    """Corrida real del 01/12 (caso 1): el modelo escribió "REG‑TIP‑OBRAS" con guiones no separables."""
    assert validar_respuesta_agente("Los sábados no (REG‑TIP‑OBRAS).", '"codigo": "REG-TIP-OBRAS"')[0]
    ok, motivo = validar_respuesta_agente("Los sábados no (REG‑INVENTADA).", '"codigo": "REG-TIP-OBRAS"')
    assert not ok and "REG-INVENTADA" in motivo


def test_las_respuestas_fijas_no_se_atribuyen_al_llm(registro, base):
    r = correr("Hay olor a gas en el palier", TIPAS_4B, [{"responder": "x"}], registro, base)
    assert r["respuesta"]["origen"] == "RESPUESTA FIJA"
    r = correr("La puerta de entrada no cierra", CEIBO_1D, [{"llamar": [CERRADURA]}], registro, base, rechazar)
    assert r["respuesta"]["origen"] == "RESPUESTA FIJA"
    assert r["herramientas_usadas"] == []                     # el actuador rechazado no se ejecutó


def test_validar_acepta_una_negacion_de_aprobacion():
    ok, _ = validar_respuesta_agente("El reintegro no está aprobado: lo evalúa una persona.", "")
    assert ok


# ── El lote de la Parte C, con su guion de simulación ───────────────────────

LOTE = json.loads((RAIZ_PROYECTO / "datos" / "lote_agente.json").read_text(encoding="utf-8"))


class BaseFija:
    """
    Base de conocimiento de mentira para el lote: similitudes fijas por pregunta (las que midió
    `rag.py calibrar` con el modelo real), con el filtro de vigencia y edificio aplicado de verdad.
    """
    umbral = UMBRAL_SIMILITUD
    SIMILITUDES = {"¿Puedo hacer venir al albañil un sábado?": {"REG-TIP-OBRAS": 0.47, "REG-CEI-OBRAS": 0.46},
                   "¿Se puede tener un perro en el departamento?": {"POL-INQUILINOS": 0.41}}

    def __init__(self):
        self.corpus = {d["id"]: d for d in cargar_corpus()}

    def buscar(self, consulta, k=3, filtro=None):
        edificios = filtro["$and"][1]["edificio"]["$in"]
        candidatos = []
        for id_, sim in self.SIMILITUDES.get(consulta, {}).items():
            d = self.corpus[id_]
            if d["metadatos"]["edificio"] in edificios and d["metadatos"]["vigente"]:
                candidatos.append({"id": id_, "texto": d["descripcion_semantica"], "titulo": d["titulo"],
                                   **d["metadatos"], "similitud": sim, "supera_umbral": sim >= self.umbral})
        return candidatos[:k]


@pytest.mark.parametrize("caso", LOTE, ids=[c["tipo"] for c in LOTE])
def test_cada_caso_del_lote_termina_en_su_estado_esperado(caso, registro):
    decision = caso["decision_humana"]
    r = correr(caso["mensaje"], caso["telefono"], caso["simulacion"], registro, BaseFija(),
               aprobar if decision == "aprobar" else rechazar)
    assert r["estado"] == caso["estado_esperado"], r["motivo"]


# ── Política "validar" (Entrega 4, devolución de la Entrega 3) ──────────────

def correr_validando(mensaje, telefono, guion, registro, base, decidir=rechazar):
    # decidir=rechazar: si el grafo pidiera aprobación, el reclamo NO se registraría y el test fallaría.
    return correr_agente(mensaje, telefono, registro, decidir, base=base, fecha="2026-12-01",
                         modelo=ModeloGuionado(guion=guion), politica="validar")


def test_con_la_politica_validar_un_actuador_valido_se_registra_sin_pausa(registro, base):
    guion = [{"llamar": [CERRADURA]}, {"responder": "Registramos tu reclamo N° 3051."}]
    r = correr_validando("La puerta de entrada no cierra", CEIBO_1D, guion, registro, base)
    assert r["estado"] == "RECLAMO_REGISTRADO" and r["aprobaciones"] == []
    assert registro.buscar_por_numero("3051") is not None
    assert "Humano" not in tipos(r) and any(p["nombre"] == "Validar el actuador" for p in r["traza"])


def test_con_la_politica_validar_lo_que_no_se_puede_validar_pasa_por_una_persona(registro, base):
    vacio = {"herramienta": "registrar_reclamo",
             "args": {"rubro": "otro", "ubicacion": "espacio_comun", "descripcion": "  "}}
    guion = [{"llamar": [vacio]}, {"responder": "Registramos tu reclamo."}]
    r = correr_validando("Pasa algo raro", CEIBO_1D, guion, registro, base)
    assert len(r["aprobaciones"]) == 1 and r["estado"] == "REVISION_HUMANA"


@pytest.mark.parametrize("args, motivo", [
    ({"rubro": "otro", "ubicacion": "unidad", "descripcion": "x" * 201}, "200"),
    ({"rubro": "otro", "ubicacion": "unidad", "descripcion": "Gotea", "unidad": "7A"}, ""),
])
def test_validar_actuador_rechaza_lo_que_el_workflow_rechazaria(args, motivo):
    from ombu.agente import validar_actuador
    from ombu.reglas import identificar_remitente
    ok, detalle = validar_actuador([{"name": "registrar_reclamo", "args": args}], identificar_remitente(TIPAS_4B))
    assert not ok and motivo in detalle


def test_la_politica_por_defecto_sigue_siendo_la_de_la_entrega_3(registro, base):
    guion = [{"llamar": [CERRADURA]}, {"responder": "Registramos tu reclamo N° 3051."}]
    r = correr("La puerta de entrada no cierra", CEIBO_1D, guion, registro, base)
    assert len(r["aprobaciones"]) == 1 and r["politica"] == "aprobar_siempre"
