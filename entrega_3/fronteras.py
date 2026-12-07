"""
Fronteras entre intenciones — ¿el few-shot marca la diferencia?
===============================================================
Devolución de la Entrega 2: elegimos few-shot por las fronteras finas entre intenciones
(AMPLIAR_RECLAMO vs ESTADO_RECLAMO, reintegros escritos sin la palabra, mensajes con dos pedidos),
pero el lote de la Entrega 2 no tocaba ninguna. Este runner las pone a prueba con
datos/lote_fronteras.json y compara dos prompts que son el mismo palabra por palabra salvo los ejemplos:

    v3           → few-shot (el que usa el sistema)
    v3_zeroshot  → el mismo, sin la sección de ejemplos

Si zero-shot tampoco falla, es un dato: el prompt podría ser más corto (y más barato por mensaje).

Uso (desde la carpeta entrega_3/; necesita API key):
    python fronteras.py                 → los 14 casos con los dos prompts
    python fronteras.py --repeticiones 3 → cada caso 3 veces por prompt, para ver la variación
    python fronteras.py --sin-guardar
"""

import argparse
import json
import os
import time
from collections import Counter
from datetime import datetime

from ombu.config import RAIZ_PROYECTO, detectar_proveedor
from ombu.extractor import armar_mensaje_usuario, cargar_prompt, validar_respuesta
from ombu.llm import describir_error_http, llamar_con_reintentos, modelo_configurado

PROMPTS = ("v3", "v3_zeroshot")
PAUSA_SEGUNDOS = float(os.getenv("PAUSA_SEGUNDOS", "2"))


def extraer(mensaje: str, version: str, proveedor: tuple[str, str]) -> dict:
    nombre, key = proveedor
    try:
        texto = llamar_con_reintentos(cargar_prompt(version), armar_mensaje_usuario(mensaje), nombre, key)
    except Exception as e:                                   # noqa: BLE001 — se informa en la tabla
        detalle = describir_error_http(e) if hasattr(e, "code") else f"{type(e).__name__}: {e}"
        return {"intencion": "ERROR", "otro_pedido": None, "detalle": detalle[:120]}
    r = validar_respuesta(texto)
    if not r["ok"]:
        return {"intencion": f"ERROR_{r['error']}", "otro_pedido": None, "detalle": str(r["detalle"])[:120]}
    return {"intencion": r["extraccion"]["intencion"], "otro_pedido": r["extraccion"]["otro_pedido"]}


def correr(proveedor: tuple[str, str], repeticiones: int) -> list[dict]:
    lote = json.loads((RAIZ_PROYECTO / "datos" / "lote_fronteras.json").read_text(encoding="utf-8"))
    filas, primera = [], True
    for c in lote:
        fila = {**c, "resultados": {}}
        for version in PROMPTS:
            corridas = []
            for _ in range(repeticiones):
                if not primera:
                    time.sleep(PAUSA_SEGUNDOS)
                primera = False
                corridas.append(extraer(c["mensaje"], version, proveedor))
            fila["resultados"][version] = {
                "corridas": corridas,
                "intencion_ok": sum(x["intencion"] == c["intencion_esperada"] for x in corridas),
                "otro_pedido_ok": sum(x["otro_pedido"] == c["otro_pedido_esperado"] for x in corridas),
            }
        filas.append(fila)
    return filas


def imprimir(filas: list[dict], repeticiones: int) -> dict:
    print(f"{'ID':<5}{'Frontera':<26}{'Esperado':<22}" + "".join(f"{v:<26}" for v in PROMPTS))
    for f in filas:
        celdas = ""
        for v in PROMPTS:
            r = f["resultados"][v]
            intenciones = Counter(x["intencion"] for x in r["corridas"]).most_common()
            texto = " / ".join(f"{i}×{n}" if repeticiones > 1 else i for i, n in intenciones)
            marca = "✅" if r["intencion_ok"] == repeticiones and r["otro_pedido_ok"] == repeticiones else "❌"
            celdas += f"{marca} {texto[:23]:<24}"
        esperado = f["intencion_esperada"] + (" +1" if f["otro_pedido_esperado"] else "")
        print(f"{f['id']:<5}{f['frontera'][:25]:<26}{esperado:<22}{celdas}")
    total = len(filas) * repeticiones
    metricas = {v: {"intencion": sum(f["resultados"][v]["intencion_ok"] for f in filas),
                    "otro_pedido": sum(f["resultados"][v]["otro_pedido_ok"] for f in filas),
                    "total": total} for v in PROMPTS}
    print("\n" + "=" * 78)
    for v, m in metricas.items():
        print(f"{v:<12} intención {m['intencion']}/{total} · otro_pedido {m['otro_pedido']}/{total}")
    print("(+1 = el mensaje trae otro pedido: se espera otro_pedido = true)")
    return metricas


def avisar_errores(cantidad: int) -> None:
    if cantidad:
        print(f"\n⚠️  {cantidad} llamada(s) terminaron en ERROR (límite de uso o servidor saturado). Esta corrida")
        print("    no sirve como evidencia: subí PAUSA_SEGUNDOS (por ejemplo, $env:PAUSA_SEGUNDOS=20) y volvé a correrla.")


def guardar(filas: list[dict], metricas: dict, proveedor: tuple[str, str], repeticiones: int) -> None:
    datos = {"fecha": datetime.now().isoformat(timespec="seconds"), "proveedor": proveedor[0],
             "modelo": modelo_configurado(proveedor[0]), "prompts": list(PROMPTS),
             "repeticiones": repeticiones, "metricas": metricas, "casos": filas}
    carpeta = RAIZ_PROYECTO / "salidas"
    carpeta.mkdir(exist_ok=True)
    destino = carpeta / f"fronteras_{datetime.now():%Y%m%d-%H%M%S}.json"
    destino.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n💾 Corrida guardada en {destino.relative_to(RAIZ_PROYECTO)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fronteras entre intenciones: few-shot vs. zero-shot.")
    parser.add_argument("--repeticiones", type=int, default=1, help="corridas por caso y por prompt")
    parser.add_argument("--sin-guardar", action="store_true", help="no guardar la corrida en salidas/")
    args = parser.parse_args()
    proveedor = detectar_proveedor()
    if proveedor is None:
        raise SystemExit("⚠️  fronteras.py necesita una API key en el .env: comparar prompts en simulación no mide nada.")
    filas = correr(proveedor, args.repeticiones)
    metricas = imprimir(filas, args.repeticiones)
    avisar_errores(sum(x["intencion"].startswith("ERROR") for f in filas for r in f["resultados"].values()
                       for x in r["corridas"]))
    if not args.sin_guardar:
        guardar(filas, metricas, proveedor, args.repeticiones)
