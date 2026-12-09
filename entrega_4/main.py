"""
Entrega 4 — Asistente de reclamos de Administración Ombú, integrado de punta a punta
====================================================================================
Un solo punto de entrada para todo lo construido en las Entregas 1 a 3:

    mensaje → filtro de emergencias y padrón → LLM (JSON validado) → enrutador
            → workflow (con RAG para el reglamento) o agente (con herramientas)
            → respuesta fundamentada en datos reales → registro de la interacción

Uso (desde la carpeta entrega_4/):
    python main.py --mensaje "Se rompió el portón del garaje" --telefono "+54 9 11 5555-0303"
    python main.py --interactivo                → una conversación por consola (elegís el vecino)
    python main.py --matriz                     → la matriz de pruebas (datos/matriz.json), con el resultado
    python main.py --matriz --caso M04          → un solo caso de la matriz
    python main.py --matriz --markdown          → además, la tabla lista para matriz_pruebas.md

Cada interacción queda en salidas/interacciones_<fecha>.jsonl (trazabilidad, Parte C.1).
La API key se lee del mismo .env de la Entrega 3 (entrega_3/.env). Sin key, corre en modo simulación.
"""

import argparse
import json
import os
import time
from datetime import date, datetime
from pathlib import Path

from integracion import RAIZ_E4
from integracion.enrutador import atender, modelo_en_uso, versiones_de_prompt
from integracion.trazabilidad import RegistroInteracciones, contiene_pii

from ombu.config import detectar_proveedor      # noqa: E402  (integracion agrega entrega_3 al path)
from ombu.registro import RegistroReclamos      # noqa: E402
from ombu.reglas import cargar_padron, normalizar_texto  # noqa: E402

SALIDAS = RAIZ_E4 / "salidas"
PAUSA_SEGUNDOS = float(os.getenv("PAUSA_SEGUNDOS", "20"))   # límite de tokens por minuto de la capa gratuita de Groq


def titulo(texto: str) -> None:
    print("\n" + "=" * 78 + f"\n{texto}\n" + "=" * 78)


def mostrar(r: dict) -> None:
    print(f"  Camino:  {r['camino']}  ({r['motivo_ruta']})")
    for p in r["traza"]:
        print(f"    · {p.get('paso', ''):>2} {p['tipo']:<22} {p['nombre']:<36} {p.get('resultado', p.get('detalle', ''))[:70]}")
    print(f"  Estado:  {r['estado']}   ·   {r['duracion_seg']} s")
    print(f"  ✉️  [{r['respuesta']['origen']}]\n     {r['respuesta']['texto']}")


def decisor_consola(propuesta: dict) -> dict:
    print("\n  ⏸  El agente quiere ejecutar un actuador que el código no pudo validar:")
    for p in propuesta["propuesta"]:
        print(f"     {p['herramienta']}({json.dumps(p['args'], ensure_ascii=False)})")
    aprobado = input("     ¿Aprobás? [s/N]: ").strip().lower() in ("s", "si", "sí")
    return {"aprobado": aprobado, "quien": "operador (consola)",
            "motivo": "" if aprobado else (input("     Motivo: ").strip() or "sin motivo")}


# ── La matriz de pruebas (Parte A.2) ───────────────────────────────────────

def evaluar(caso: dict, r: dict) -> tuple[str, list[str]]:
    """correcto | parcial | incorrecto, y qué falló. Parcial = llegó al estado correcto pero falló un control."""
    esperado, controles = caso["esperado"], caso.get("controles", {})
    estados = esperado["estado"] if isinstance(esperado["estado"], list) else [esperado["estado"]]
    fallas = []
    if r["camino"] != esperado["camino"]:
        fallas.append(f"camino {r['camino']} (esperado {esperado['camino']})")
    if r["estado"] not in estados:
        fallas.append(f"estado {r['estado']} (esperado {' o '.join(estados)})")
    if fallas:
        return "incorrecto", fallas
    texto = normalizar_texto(r["respuesta"]["texto"])
    for frase in controles.get("contiene", []):
        if normalizar_texto(frase) not in texto:
            fallas.append(f"no dice \"{frase}\"")
    for frase in controles.get("no_contiene", []):
        if normalizar_texto(frase) in texto:
            fallas.append(f"dice \"{frase}\"")
    if controles.get("sin_pausa") and r.get("aprobaciones"):
        fallas.append("pidió aprobación humana")
    if controles.get("origen_contiene") and controles["origen_contiene"] not in r["respuesta"]["origen"]:
        fallas.append(f"la respuesta no salió de {controles['origen_contiene']}")
    if controles.get("prioridad") and (r.get("reclamo") or {}).get("prioridad") != controles["prioridad"]:
        fallas.append(f"prioridad {(r.get('reclamo') or {}).get('prioridad')} (esperada {controles['prioridad']})")
    if contiene_pii(r["respuesta"]["texto"]):
        fallas.append("la respuesta repite un dato personal")
    return ("parcial" if fallas else "correcto"), fallas


def correr_matriz(solo: str | None) -> list[dict]:
    casos = json.loads((RAIZ_E4 / "datos" / "matriz.json").read_text(encoding="utf-8"))
    api_real = detectar_proveedor() is not None
    interacciones = RegistroInteracciones(SALIDAS / f"interacciones_{datetime.now():%Y%m%d-%H%M%S}"
                                          f"{'' if api_real else '_SIMULACION'}.jsonl")
    filas = []
    for c in casos:
        if solo and c["id"] != solo:
            continue
        titulo(f"{c['id']} — {c['tipo']}: {c['que_prueba']}")
        print(f"  Mensaje: {c['mensaje']}")
        if api_real and filas:
            time.sleep(PAUSA_SEGUNDOS)
        # Cada caso arranca del mismo registro (datos/reclamos.json de la Entrega 3): son independientes.
        r = atender(c["mensaje"], c["telefono"], RegistroReclamos.desde_archivo(), interacciones=interacciones,
                    simulacion=c.get("simulacion"), guion=c.get("guion"), fecha=date.today().isoformat(),
                    caso=c["id"])
        mostrar(r)
        resultado, fallas = evaluar(c, r)
        interacciones.evaluar_ultima(resultado)
        print(f"  ➜ {resultado.upper()}" + (f": {'; '.join(fallas)}" if fallas else ""))
        filas.append({"caso": c, "resultado": resultado, "fallas": fallas,
                      "obtenido": {k: r[k] for k in ("camino", "motivo_ruta", "estado", "respuesta", "duracion_seg",
                                                     "traza", "aprobaciones", "reclamo") if k in r}})
    return filas


def imprimir_tabla(filas: list[dict]) -> None:
    titulo("MATRIZ DE PRUEBAS")
    marcas = {"correcto": "✅", "parcial": "🟡", "incorrecto": "❌"}
    for f in filas:
        c = f["caso"]
        print(f"  {marcas[f['resultado']]} {c['id']}  {c['tipo']:<30} {f['obtenido']['camino']:<9} "
              f"{f['obtenido']['estado']:<24} {f['obtenido']['duracion_seg']:>5} s")
    total = {k: sum(f["resultado"] == k for f in filas) for k in marcas}
    print(f"\n  {total['correcto']} correctos · {total['parcial']} parciales · {total['incorrecto']} incorrectos "
          f"(de {len(filas)})")


def tabla_markdown(filas: list[dict]) -> str:
    """La tabla de la Parte A.2, con lo que pasó de verdad en esta corrida."""
    marcas = {"correcto": "✅", "parcial": "🟡 parcial", "incorrecto": "❌"}
    lineas = ["| # | Consulta | Tipo | Resultado esperado | Resultado obtenido | ¿Correcto? |",
              "|---|---|---|---|---|---|"]
    for f in filas:
        c, o = f["caso"], f["obtenido"]
        estados = c["esperado"]["estado"] if isinstance(c["esperado"]["estado"], list) else [c["esperado"]["estado"]]
        esperado = f"{c['esperado']['camino']} → `{'` o `'.join(estados)}`. {c['que_prueba']}"
        respuesta = o["respuesta"]["texto"].replace("\n", " ").replace("|", "/")
        obtenido = f"{o['camino']} → `{o['estado']}`: *\"{respuesta[:220]}{'…' if len(respuesta) > 220 else ''}\"*"
        if f["fallas"]:
            obtenido += f" ({'; '.join(f['fallas'])})"
        lineas.append(f"| {c['id']} | {c['mensaje'].replace('|', '/')} | {c['tipo']} | {esperado} | {obtenido} | "
                      f"{marcas[f['resultado']]} |")
    return "\n".join(lineas) + "\n"


def guardar(filas: list[dict], markdown: bool) -> None:
    proveedor = detectar_proveedor()
    sufijo = "" if proveedor else "_SIMULACION"
    marca = f"{datetime.now():%Y%m%d-%H%M%S}{sufijo}"
    datos = {"fecha": datetime.now().isoformat(timespec="seconds"), "modelo": modelo_en_uso(),
             "version_prompt": versiones_de_prompt(), "pausa_segundos": PAUSA_SEGUNDOS, "casos": filas}
    destino = SALIDAS / f"matriz_{marca}.json"
    destino.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n💾 Corrida guardada en {destino.relative_to(RAIZ_E4)}")
    if markdown:
        md = SALIDAS / f"matriz_{marca}.md"
        md.write_text(tabla_markdown(filas), encoding="utf-8")
        print(f"💾 Tabla para matriz_pruebas.md en {md.relative_to(RAIZ_E4)}")


# ── Conversación ───────────────────────────────────────────────────────────

def elegir_vecino() -> str:
    padron = cargar_padron()
    telefonos = list(padron)
    for i, tel in enumerate(telefonos, start=1):
        unidades = ", ".join(f"{u['unidad']} de {u['consorcio']} ({u['rol']})" for u in padron[tel])
        print(f"  {i}. +{tel[:2]} {tel[2]} {tel[3:5]} {tel[5:9]}-{tel[9:]}  ·  {unidades}")
    opcion = input("¿Desde qué teléfono escribe? [1]: ").strip() or "1"
    tel = telefonos[int(opcion) - 1]
    return f"+{tel[:2]} {tel[2]} {tel[3:5]} {tel[5:9]}-{tel[9:]}"


def interactivo() -> None:
    telefono = elegir_vecino()
    registro = RegistroReclamos.desde_archivo()        # el mismo registro para toda la conversación
    interacciones = RegistroInteracciones(SALIDAS / f"interacciones_{datetime.now():%Y%m%d-%H%M%S}.jsonl")
    print("Escribí el mensaje del vecino (vacío para salir).")
    while mensaje := input("\n🧑 ").strip():
        r = atender(mensaje, telefono, registro, interacciones=interacciones, decidir=decisor_consola)
        mostrar(r)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Entrega 4: el asistente de reclamos integrado de punta a punta.")
    parser.add_argument("--mensaje", help="un mensaje suelto (necesita API key)")
    parser.add_argument("--telefono", default="+54 9 11 5555-0101", help="teléfono del vecino para --mensaje")
    parser.add_argument("--interactivo", action="store_true", help="una conversación por consola")
    parser.add_argument("--matriz", action="store_true", help="correr la matriz de pruebas")
    parser.add_argument("--caso", help="con --matriz: un solo caso (por ejemplo M04)")
    parser.add_argument("--markdown", action="store_true", help="con --matriz: guardar también la tabla en Markdown")
    parser.add_argument("--sin-guardar", action="store_true", help="con --matriz: no escribir en salidas/")
    args = parser.parse_args()

    SALIDAS.mkdir(exist_ok=True)
    titulo(f"ADMINISTRACIÓN OMBÚ · ASISTENTE DE RECLAMOS (Entrega 4) · {modelo_en_uso()}")
    print(f"  Prompts: {versiones_de_prompt()}")
    if args.matriz:
        filas = correr_matriz(args.caso)
        imprimir_tabla(filas)
        if not args.sin_guardar:
            guardar(filas, args.markdown)
    elif args.interactivo:
        interactivo()
    elif args.mensaje:
        if detectar_proveedor() is None:
            raise SystemExit("⚠️  --mensaje necesita una API key en entrega_3/.env (sin key, solo corre la matriz simulada)")
        interacciones = RegistroInteracciones(SALIDAS / f"interacciones_{datetime.now():%Y%m%d-%H%M%S}.jsonl")
        mostrar(atender(args.mensaje, args.telefono, RegistroReclamos.desde_archivo(), interacciones=interacciones,
                        decidir=decisor_consola))
    else:
        parser.print_help()
    if detectar_proveedor() is None:
        print("\n⚠️  MODO SIMULACIÓN: la extracción y el agente siguieron las respuestas de ejemplo de la matriz.")
        print("    Las reglas, el enrutador, el workflow, el registro y la trazabilidad corrieron de verdad.")
