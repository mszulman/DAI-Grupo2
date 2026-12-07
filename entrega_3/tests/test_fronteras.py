"""
El lote de fronteras y la comparación few-shot vs. zero-shot (devolución de la Entrega 2).
Sin API: el LLM se reemplaza por uno falso que siempre responde lo esperado.
"""

import json
from collections import Counter

import fronteras
from ombu.config import RAIZ_PROYECTO
from ombu.extractor import cargar_prompt

LOTE = json.loads((RAIZ_PROYECTO / "datos" / "lote_fronteras.json").read_text(encoding="utf-8"))


def test_zero_shot_es_el_mismo_prompt_sin_los_ejemplos():
    few, zero = cargar_prompt("v3"), cargar_prompt("v3_zeroshot")
    assert few.startswith(zero.rstrip()) and "Ejemplos:" in few and "Ejemplos:" not in zero


def test_el_lote_cubre_las_tres_fronteras():
    fronteras_del_lote = Counter(c["frontera"] for c in LOTE)
    assert set(fronteras_del_lote) == {"AMPLIAR vs ESTADO", "Reintegro sin la palabra", "Dos pedidos"}
    assert min(fronteras_del_lote.values()) >= 4


def test_el_runner_cuenta_aciertos(monkeypatch):
    esperado = {c["mensaje"]: c for c in LOTE}

    def llm_falso(system, usuario, proveedor, key):
        mensaje = usuario.split("<mensaje>\n")[1].split("\n</mensaje>")[0]
        c = esperado[mensaje]
        return json.dumps({"intencion": c["intencion_esperada"], "otro_pedido": c["otro_pedido_esperado"]})

    monkeypatch.setattr(fronteras, "llamar_con_reintentos", llm_falso)
    monkeypatch.setattr(fronteras, "PAUSA_SEGUNDOS", 0)
    filas = fronteras.correr(("falso", "sin-key"), repeticiones=2)
    for v in fronteras.PROMPTS:
        assert sum(f["resultados"][v]["intencion_ok"] for f in filas) == 2 * len(LOTE)

