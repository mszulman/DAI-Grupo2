"""Las pruebas de la Entrega 4 nunca llaman a una API, aunque haya una key en entrega_3/.env."""

import sys
from pathlib import Path

import pytest

RAIZ_E4 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ_E4))
sys.path.insert(0, str(RAIZ_E4.parent / "entrega_3" / "tests"))   # embeddings de prueba de la Entrega 3

import integracion  # noqa: E402,F401  (agrega entrega_3 al path)
from ombu import agente, extractor, rag, redactor  # noqa: E402

from integracion import enrutador  # noqa: E402


@pytest.fixture(autouse=True)
def sin_api(monkeypatch):
    for modulo in (extractor, redactor, rag, agente, enrutador):
        monkeypatch.setattr(modulo, "detectar_proveedor", lambda: None)
