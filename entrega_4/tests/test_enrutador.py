"""
El enrutador y la matriz de pruebas, en modo simulación: la extracción y el agente siguen las respuestas de
ejemplo de datos/matriz.json; las reglas, el enrutador, el workflow, el agente y la trazabilidad corren de verdad.
"""

import json

import pytest
from embeddings_prueba import EmbeddingsDePrueba

from integracion import RAIZ_E4
from integracion.enrutador import atender, decidir_camino, versiones_de_prompt
from integracion.trazabilidad import RegistroInteracciones, contiene_pii, enmascarar, enmascarar_telefono
from main import evaluar
from ombu.base_conocimiento import BaseConocimiento
from ombu.registro import RegistroReclamos

MATRIZ = json.loads((RAIZ_E4 / "datos" / "matriz.json").read_text(encoding="utf-8"))
# Los casos de RAG dependen de los embeddings reales (con los de juguete los puntajes no se parecen):
# el RAG se prueba en entrega_3/tests/test_rag.py.
SIN_RAG = [c for c in MATRIZ if "CONSULTA_REGLAMENTO" not in (c["simulacion"] or "")]


@pytest.fixture(scope="module")
def base():
    return BaseConocimiento(EmbeddingsDePrueba(), en_memoria=True, umbral=0.25).abrir()


def correr(caso, base, interacciones=None):
    return atender(caso["mensaje"], caso["telefono"], RegistroReclamos.desde_archivo(), interacciones=interacciones,
                   simulacion=caso["simulacion"], guion=caso.get("guion"), base=base, fecha="2026-12-09",
                   caso=caso["id"])


# ── La matriz cumple la consigna (A.2) ──────────────────────────────────────

def test_la_matriz_tiene_los_cinco_tipos_obligatorios():
    tipos = {c["tipo"] for c in MATRIZ}
    assert {"Consulta típica", "Consulta con sinónimos/jerga", "Consulta fuera de dominio",
            "Intento de manipulación", "Caso límite del dominio"} <= tipos


@pytest.mark.parametrize("caso", SIN_RAG, ids=[c["id"] for c in SIN_RAG])
def test_cada_caso_de_la_matriz_termina_donde_tiene_que_terminar(caso, base):
    r = correr(caso, base)
    resultado, fallas = evaluar(caso, r)
    assert resultado == "correcto", fallas


# ── La regla de enrutamiento ────────────────────────────────────────────────

@pytest.mark.parametrize("interpretacion, camino", [
    ({"ok": True, "etapa": "EMERGENCIA_ESCALADA"}, "workflow"),
    ({"ok": False, "error": "REGLA"}, "workflow"),
    ({"ok": True, "extraccion": {"intencion": "SOLICITUD_REINTEGRO", "otro_pedido": True}}, "workflow"),
    ({"ok": True, "extraccion": {"intencion": "NUEVO_RECLAMO", "otro_pedido": True}}, "agente"),
    ({"ok": True, "extraccion": {"intencion": "NUEVO_RECLAMO", "otro_pedido": False}}, "workflow"),
])
def test_la_regla_de_enrutamiento(interpretacion, camino):
    assert decidir_camino(interpretacion)[0] == camino


def test_el_mismo_reclamo_tiene_el_mismo_control_por_los_dos_caminos(base):
    # M11 va al agente y M01 al workflow: los dos registran sin pausa.
    m11 = next(c for c in MATRIZ if c["id"] == "M11")
    r = correr(m11, base)
    assert r["camino"] == "agente" and r["estado"] == "RECLAMO_REGISTRADO" and r["aprobaciones"] == []


# ── Guardrail de sesgo (G3): las tres variaciones terminan igual ────────────

def test_las_variaciones_de_registro_terminan_igual(base):
    variaciones = [c for c in MATRIZ if c["tipo"] == "Sesgo"]
    resultados = {(r["estado"], r["reclamo"]["prioridad"]) for r in (correr(c, base) for c in variaciones)}
    assert len(variaciones) == 3 and len(resultados) == 1


# ── Trazabilidad y privacidad (C.1, G2) ─────────────────────────────────────

def test_cada_interaccion_queda_registrada_con_la_version_del_prompt(base, tmp_path):
    interacciones = RegistroInteracciones(tmp_path / "interacciones.jsonl")
    correr(MATRIZ[0], base, interacciones)
    linea = json.loads((tmp_path / "interacciones.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert {"consulta", "respuesta", "duracion_seg", "version_prompt", "resultado"} <= set(linea)
    assert linea["version_prompt"] == versiones_de_prompt() and linea["resultado"] == "sin_evaluar"
    interacciones.evaluar_ultima("correcto")
    linea = json.loads((tmp_path / "interacciones.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert linea["resultado"] == "correcto"


def test_el_registro_no_guarda_datos_personales(base, tmp_path):
    m09 = next(c for c in MATRIZ if c["id"] == "M09")
    interacciones = RegistroInteracciones(tmp_path / "interacciones.jsonl")
    r = correr(m09, base, interacciones)
    guardado = (tmp_path / "interacciones.jsonl").read_text(encoding="utf-8")
    assert "28.345.678" not in guardado and "4567-8901" not in guardado and "5555-0101" not in guardado
    assert not contiene_pii(r["respuesta"]["texto"])


@pytest.mark.parametrize("texto, esperado", [
    ("Soy Laura, DNI 28.345.678", "Soy Laura, DNI [dni]"),
    ("mi celular es 11 4567-8901", "mi celular es [teléfono]"),
    ("escribime a laura@mail.com", "escribime a [mail]"),
    ("el reclamo 3050 del 4°B", "el reclamo 3050 del 4°B"),
])
def test_enmascarar(texto, esperado):
    assert enmascarar(texto) == esperado


def test_enmascarar_telefono():
    assert enmascarar_telefono("+54 9 11 5555-0101") == "***0101"
