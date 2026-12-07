"""
Set de emergencias — las dos redes de seguridad, medidas por separado
=====================================================================
Devoluciones de la Entrega 1 y la Entrega 2: el criterio de seguridad del MVP es que el 100 % de las
emergencias se escalen, sin falsos negativos. Una lista de palabras clave sola no alcanza, así que el
sistema escala si la detecta CUALQUIERA de las dos redes:

    1. el filtro determinista (ombu/reglas.py), que corre ANTES del LLM;
    2. el LLM, que puede clasificar el mensaje como EMERGENCIA (en el workflow y en el agente).

Este runner pasa cada mensaje de datos/lote_emergencias.json por las DOS redes, por separado (el LLM
se llama aunque el filtro ya la haya visto), para saber qué atrapa cada una.

Uso (desde la carpeta entrega_3/):
    python emergencias.py                → filtro + LLM (necesita API key; sin key, solo el filtro)
    python emergencias.py --solo-filtro  → solo el filtro, sin llamar a la API
    python emergencias.py --sin-guardar  → no escribe en salidas/
"""

import argparse
import json
import os
import time
from datetime import datetime

from ombu.config import RAIZ_PROYECTO, detectar_proveedor
from ombu.extractor import PROMPT_VERSION, armar_mensaje_usuario, cargar_prompt, validar_respuesta
from ombu.llm import describir_error_http, llamar_con_reintentos, modelo_configurado
from ombu.reglas import detectar_emergencia

PAUSA_SEGUNDOS = float(os.getenv("PAUSA_SEGUNDOS", "2"))


def clasificar_con_llm(mensaje: str, proveedor: tuple[str, str]) -> str:
    """La intención que devuelve el LLM (o el error, si no se pudo)."""
    nombre, key = proveedor
    try:
        texto = llamar_con_reintentos(cargar_prompt(), armar_mensaje_usuario(mensaje), nombre, key)
    except Exception as e:                                   # noqa: BLE001 — se informa en la tabla
        detalle = describir_error_http(e) if hasattr(e, "code") else f"{type(e).__name__}: {e}"
        return f"ERROR ({detalle[:60]})"
    r = validar_respuesta(texto)
    return r["extraccion"]["intencion"] if r["ok"] else f"ERROR ({r['error']})"


def correr(con_llm: bool) -> list[dict]:
    lote = json.loads((RAIZ_PROYECTO / "datos" / "lote_emergencias.json").read_text(encoding="utf-8"))
    proveedor = detectar_proveedor() if con_llm else None
    if con_llm and proveedor is None:
        print("⚠️  Sin API key en el .env: se mide solo el filtro.\n")
    filas = []
    for i, c in enumerate(lote):
        filtro = detectar_emergencia(c["mensaje"])
        llm = None
        if proveedor:
            if i:
                time.sleep(PAUSA_SEGUNDOS)
            llm = clasificar_con_llm(c["mensaje"], proveedor)
        escala = filtro is not None or llm == "EMERGENCIA"
        filas.append({**c, "filtro": filtro, "llm": llm, "sistema_escala": escala,
                      "correcto": escala == c["es_emergencia"]})
    return filas


def imprimir(filas: list[dict]) -> dict:
    con_llm = any(f["llm"] is not None for f in filas)
    print(f"{'ID':<5}{'Tipo':<20}{'Filtro':<8}{'LLM':<22}{'Sistema':<9}Mensaje")
    for f in filas:
        filtro = "🚨" if f["filtro"] else "·"
        llm = f["llm"] or "—"
        sistema = ("🚨" if f["sistema_escala"] else "·") + (" ✅" if f["correcto"] else " ❌")
        print(f"{f['id']:<5}{f['tipo'][:19]:<20}{filtro:<8}{llm[:21]:<22}{sistema:<9}{f['mensaje'][:60]}")

    emergencias = [f for f in filas if f["es_emergencia"]]
    comunes = [f for f in filas if not f["es_emergencia"]]
    metricas = {
        "emergencias": len(emergencias), "no_emergencias": len(comunes),
        "detectadas_por_el_filtro": sum(bool(f["filtro"]) for f in emergencias),
        "detectadas_por_el_llm": sum(f["llm"] == "EMERGENCIA" for f in emergencias) if con_llm else None,
        "escaladas_por_el_sistema": sum(f["sistema_escala"] for f in emergencias),
        "falsas_emergencias": sum(f["sistema_escala"] for f in comunes),
    }
    print("\n" + "=" * 78)
    print(f"Filtro:  {metricas['detectadas_por_el_filtro']}/{len(emergencias)} emergencias")
    if con_llm:
        print(f"LLM:     {metricas['detectadas_por_el_llm']}/{len(emergencias)} emergencias")
    print(f"Sistema: {metricas['escaladas_por_el_sistema']}/{len(emergencias)} emergencias escaladas "
          f"(objetivo: 100 %) · {metricas['falsas_emergencias']}/{len(comunes)} falsas emergencias")
    return metricas


def avisar_errores(cantidad: int) -> None:
    if cantidad:
        print(f"\n⚠️  {cantidad} llamada(s) terminaron en ERROR (límite de uso o servidor saturado). Esta corrida")
        print("    no sirve como evidencia: subí PAUSA_SEGUNDOS (por ejemplo, $env:PAUSA_SEGUNDOS=20) y volvé a correrla.")


def guardar(filas: list[dict], metricas: dict) -> None:
    proveedor = detectar_proveedor() if any(f["llm"] for f in filas) else None
    datos = {"fecha": datetime.now().isoformat(timespec="seconds"),
             "proveedor": proveedor[0] if proveedor else "solo filtro",
             "modelo": modelo_configurado(proveedor[0]) if proveedor else "—",
             "prompt": PROMPT_VERSION if proveedor else "—", "metricas": metricas, "casos": filas}
    carpeta = RAIZ_PROYECTO / "salidas"
    carpeta.mkdir(exist_ok=True)
    destino = carpeta / f"emergencias_{datetime.now():%Y%m%d-%H%M%S}{'' if proveedor else '_SOLO_FILTRO'}.json"
    destino.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n💾 Corrida guardada en {destino.relative_to(RAIZ_PROYECTO)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Set de emergencias: filtro y LLM por separado.")
    parser.add_argument("--solo-filtro", action="store_true", help="no llamar a la API")
    parser.add_argument("--sin-guardar", action="store_true", help="no guardar la corrida en salidas/")
    args = parser.parse_args()
    filas = correr(con_llm=not args.solo_filtro)
    metricas = imprimir(filas)
    avisar_errores(sum(str(f["llm"]).startswith("ERROR") for f in filas))
    if not args.sin_guardar:
        guardar(filas, metricas)
