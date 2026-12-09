"""
Entrega 4: la integración punta a punta. No hay lógica de negocio nueva acá: se usan los componentes de la
Entrega 3 (que ya traen los de la Entrega 2) tal como están en entrega_3/ombu/. Este paquete solo agrega:

    enrutador.py     → decide, por cada mensaje, si va al workflow o al agente, y lo atiende
    trazabilidad.py  → registra cada interacción (consulta, respuesta, duración, versión de los prompts)
"""

import sys
from pathlib import Path

RAIZ_E4 = Path(__file__).resolve().parent.parent
RAIZ_E3 = RAIZ_E4.parent / "entrega_3"
if str(RAIZ_E3) not in sys.path:          # para importar `ombu` sin copiarlo: un solo código para las dos entregas
    sys.path.insert(0, str(RAIZ_E3))
