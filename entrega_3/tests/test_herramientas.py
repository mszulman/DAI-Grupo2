"""
Pruebas de las herramientas del agente (Parte C). Sin API: se llaman directo, como lo haría el
framework cuando el LLM las elige. La base del RAG usa embeddings de juguete.
"""

import json

import pytest
from embeddings_prueba import EmbeddingsDePrueba

from ombu.base_conocimiento import BaseConocimiento
from ombu.herramientas import ACTUADORES, ESCALAMIENTO, SENSORES, crear_herramientas
from ombu.registro import RegistroReclamos
from ombu.reglas import identificar_remitente

TIPAS_4B = "+54 9 11 5555-0101"
DOS_UNIDADES = "+54 9 11 5555-0202"     # 2A de Tipas 1450 y 7C de Ceibo 880
CEIBO_1D = "+54 9 11 5555-0303"


@pytest.fixture(scope="module")
def base():
    return BaseConocimiento(EmbeddingsDePrueba(), en_memoria=True, umbral=0.25).abrir()


@pytest.fixture
def registro():
    return RegistroReclamos.desde_archivo()


def herramientas(telefono, registro, base):
    return {h.name: h for h in crear_herramientas(identificar_remitente(telefono), registro, base, "2026-12-01")}


def usar(herramienta, **args):
    return json.loads(herramienta.invoke(args))


def test_hay_dos_sensores_un_actuador_y_el_escalamiento_y_todas_tienen_docstring(registro, base):
    h = herramientas(TIPAS_4B, registro, base)
    assert set(h) == SENSORES | ACTUADORES | ESCALAMIENTO
    assert (len(SENSORES), len(ACTUADORES), len(ESCALAMIENTO)) == (2, 1, 1)
    for nombre, herramienta in h.items():
        tipo = "ACTUADOR" if nombre in ACTUADORES else "ESCALAR" if nombre in ESCALAMIENTO else "SENSOR"
        assert herramienta.description.startswith(tipo) and len(herramienta.description) > 200


# ── consultar_reclamos (sensor) ─────────────────────────────────────────────

def test_consultar_reclamos_por_rubro_devuelve_los_del_vecino_sin_notas_internas(registro, base):
    r = usar(herramientas(TIPAS_4B, registro, base)["consultar_reclamos"], rubro="agua")
    assert [x["numero"] for x in r["reclamos"]] == ["3021"]
    assert "notas" not in r["reclamos"][0] and "5B" not in json.dumps(r)


def test_consultar_un_reclamo_de_otro_edificio_no_informa_nada(registro, base):
    r = usar(herramientas(TIPAS_4B, registro, base)["consultar_reclamos"], numero_reclamo="3050")
    assert "no corresponde" in r["error"] and "electricidad" not in json.dumps(r)


def test_un_reclamo_de_un_espacio_comun_del_edificio_si_se_ve(registro, base):
    r = usar(herramientas(TIPAS_4B, registro, base)["consultar_reclamos"], numero_reclamo="3044")
    assert r["reclamos"][0]["rubro"] == "ascensor"


# ── consultar_reglamento (sensor) ───────────────────────────────────────────

def test_consultar_reglamento_usa_el_edificio_del_vecino(registro, base):
    r = usar(herramientas(CEIBO_1D, registro, base)["consultar_reglamento"],
             pregunta="horario permitido para obras y arreglos de técnicos")
    codigos = [f["codigo"] for f in r["fragmentos"]]
    assert "REG-CEI-OBRAS" in codigos and "REG-TIP-OBRAS" not in codigos


def test_consultar_reglamento_fuera_del_corpus_avisa_que_no_hay_informacion(registro, base):
    r = usar(herramientas(TIPAS_4B, registro, base)["consultar_reglamento"], pregunta="criptomonedas bitcoin")
    assert r["sin_informacion"] is True


# ── registrar_reclamo (actuador) ────────────────────────────────────────────

def test_registrar_un_reclamo_nuevo_asigna_numero_y_prioridad_por_reglas(registro, base):
    r = usar(herramientas(CEIBO_1D, registro, base)["registrar_reclamo"], rubro="cerrajeria",
             ubicacion="espacio_comun", descripcion="La puerta de entrada del edificio no cierra")
    assert r == {"resultado": "registrado", "numero_reclamo": "3051", "prioridad": "MEDIA", "estado": "ABIERTO",
                 "descripcion": "La puerta de entrada del edificio no cierra"}
    assert registro.buscar_por_numero("3051")["uf_id"] == "CEI0880-1D"


def test_registrar_un_problema_que_ya_tiene_reclamo_abierto_suma_el_aviso(registro, base):
    r = usar(herramientas(TIPAS_4B, registro, base)["registrar_reclamo"], rubro="ascensor",
             ubicacion="espacio_comun", descripcion="No anda el ascensor")
    assert r["resultado"] == "aviso_sumado" and r["numero_reclamo"] == "3044"
    assert registro.buscar_por_numero("3051") is None


def test_registrar_en_una_unidad_ajena_no_escribe_nada(registro, base):
    r = usar(herramientas(TIPAS_4B, registro, base)["registrar_reclamo"], rubro="cerrajeria",
             ubicacion="unidad", descripcion="Se rompió la cerradura", unidad="7°A")
    assert "NO_VINCULADA" in r["error"] and registro.buscar_por_numero("3051") is None


def test_registrar_sin_unidad_para_quien_tiene_dos_pide_aclaracion(registro, base):
    r = usar(herramientas(DOS_UNIDADES, registro, base)["registrar_reclamo"], rubro="electricidad",
             ubicacion="espacio_comun", descripcion="No anda la luz de la escalera")
    assert "AMBIGUA" in r["error"]
    r = usar(herramientas(DOS_UNIDADES, registro, base)["registrar_reclamo"], rubro="electricidad",
             ubicacion="espacio_comun", descripcion="No anda la luz de la escalera", unidad="7C")
    assert r["resultado"] == "aviso_sumado" and r["numero_reclamo"] == "3050"   # el de Ceibo 880, ya abierto
