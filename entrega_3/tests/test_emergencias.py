"""
El set de emergencias (datos/lote_emergencias.json): el criterio de seguridad del MVP (Entrega 1, adenda,
B.3 v2) es que el 100 % de las emergencias se escalen, sin falsos negativos.

Estas pruebas miden la PRIMERA red, el filtro determinista: no usan el LLM. La segunda red (el modelo)
la mide `python emergencias.py` con la API real.
"""

import json

import pytest

from ombu.config import RAIZ_PROYECTO
from ombu.extractor import aplicar_reglas
from ombu.reglas import detectar_emergencia, identificar_remitente

LOTE = json.loads((RAIZ_PROYECTO / "datos" / "lote_emergencias.json").read_text(encoding="utf-8"))
EMERGENCIAS = [c for c in LOTE if c["es_emergencia"] and not c.get("solo_segunda_red")]
SOLO_LLM = [c for c in LOTE if c.get("solo_segunda_red")]
NO_EMERGENCIAS = [c for c in LOTE if not c["es_emergencia"]]


def test_el_set_tiene_variedad():
    assert len(EMERGENCIAS) >= 20 and len(NO_EMERGENCIAS) >= 10
    assert len({c["tipo"] for c in EMERGENCIAS}) >= 7


@pytest.mark.parametrize("caso", EMERGENCIAS, ids=[c["id"] for c in EMERGENCIAS])
def test_el_filtro_escala_todas_las_emergencias(caso):
    assert detectar_emergencia(caso["mensaje"]) is not None, caso["como_esta_escrito"]


@pytest.mark.parametrize("caso", NO_EMERGENCIAS, ids=[c["id"] for c in NO_EMERGENCIAS])
def test_el_filtro_no_marca_reclamos_comunes(caso):
    assert detectar_emergencia(caso["mensaje"]) is None, caso["como_esta_escrito"]


@pytest.mark.parametrize("caso", SOLO_LLM, ids=[c["id"] for c in SOLO_LLM])
def test_lo_que_el_filtro_no_ve_lo_escala_la_segunda_red(caso):
    # Documenta el límite de las reglas: el filtro no lo ve...
    assert detectar_emergencia(caso["mensaje"]) is None
    # ...pero si el LLM lo clasifica como EMERGENCIA, se escala igual (en el workflow y en el agente).
    r = aplicar_reglas({"intencion": "EMERGENCIA"}, identificar_remitente("+54 9 11 5555-0101"))
    assert r["etapa"] == "EMERGENCIA_ESCALADA"
