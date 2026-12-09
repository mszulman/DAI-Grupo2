"""
Trazabilidad mínima (Parte C.1): un registro por interacción, en memoria y en un archivo JSON Lines
(una línea por interacción, fácil de leer y de abrir en una planilla).

Guardrail de privacidad (Parte B, Guardrail 2): el registro NO guarda datos personales en claro. El
teléfono queda con los últimos 4 dígitos, y los DNI, teléfonos y mails que el vecino escriba en el mensaje
se enmascaran antes de guardarlo. La respuesta al vecino tampoco los repite (ver la matriz, caso M08).
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

PATRONES_PII = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[mail]"),
    (re.compile(r"\b\d{1,2}\.\d{3}\.\d{3}\b|\b\d{7,8}\b"), "[dni]"),                         # 28.345.678 · 28345678
    (re.compile(r"(\+?\d[\d\s-]{8,}\d)"), "[teléfono]"),                                   # +54 9 11 4567-8901
]
RESULTADOS = ("correcto", "parcial", "incorrecto", "sin_evaluar")


def enmascarar(texto: str) -> str:
    for patron, reemplazo in PATRONES_PII:
        texto = patron.sub(reemplazo, texto)
    return texto


def enmascarar_telefono(telefono: str) -> str:
    digitos = re.sub(r"\D", "", telefono)
    return f"***{digitos[-4:]}" if len(digitos) >= 4 else "***"


def contiene_pii(texto: str) -> bool:
    return any(patron.search(texto) for patron, _ in PATRONES_PII)


class RegistroInteracciones:
    """Lista en memoria + (opcional) un archivo .jsonl donde se agrega una línea por interacción."""

    def __init__(self, archivo: Optional[Path] = None):
        self.archivo = Path(archivo) if archivo else None
        self.interacciones: list[dict] = []
        if self.archivo:
            self.archivo.parent.mkdir(parents=True, exist_ok=True)

    def anotar(self, *, consulta: str, telefono: str, camino: str, motivo_ruta: str, estado: str,
               respuesta: dict, duracion_seg: float, version_prompt: dict, modelo: str,
               resultado: str = "sin_evaluar", caso: Optional[str] = None) -> dict:
        if resultado not in RESULTADOS:
            raise ValueError(f"resultado tiene que ser uno de {RESULTADOS}")
        registro = {
            "fecha": datetime.now().isoformat(timespec="seconds"),
            "caso": caso,
            "consulta": enmascarar(consulta),
            "telefono": enmascarar_telefono(telefono),
            "camino": camino,
            "motivo_ruta": motivo_ruta,
            "estado": estado,
            "respuesta": respuesta.get("texto", ""),
            "origen_respuesta": respuesta.get("origen", ""),
            "duracion_seg": round(duracion_seg, 2),
            "version_prompt": version_prompt,
            "modelo": modelo,
            "resultado": resultado,
        }
        self.interacciones.append(registro)
        if self.archivo:
            with self.archivo.open("a", encoding="utf-8") as f:
                f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        return registro

    def evaluar_ultima(self, resultado: str) -> None:
        """La matriz de pruebas evalúa después de atender: reescribe la última línea con el resultado."""
        if resultado not in RESULTADOS:
            raise ValueError(f"resultado tiene que ser uno de {RESULTADOS}")
        self.interacciones[-1]["resultado"] = resultado
        if self.archivo:
            lineas = self.archivo.read_text(encoding="utf-8").splitlines()
            lineas[-1] = json.dumps(self.interacciones[-1], ensure_ascii=False)
            self.archivo.write_text("\n".join(lineas) + "\n", encoding="utf-8")
