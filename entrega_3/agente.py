"""
Entrega 3 · Parte C — Agente de reclamos con LangGraph (Hito 2)
===============================================================
Corre el lote (datos/lote_agente.json) por el agente (ombu/agente.py) y muestra:
  1. La TRAZA de cada caso: qué decidió el LLM en cada vuelta y qué herramientas usó, en qué orden.
  2. Las PAUSAS para aprobación humana antes de ejecutar un actuador.
  3. La tabla del lote: estado obtenido vs. esperado.
Guarda la corrida en salidas/ (evidencia para el informe).

Uso (desde la carpeta entrega_3/):
    python agente.py                     → los 8 casos; las aprobaciones salen del lote
    python agente.py --caso 2            → un solo caso
    python agente.py --interactivo       → las aprobaciones las decidís vos por consola
    python agente.py --mensaje "Se rompió el portón" --telefono "+54 9 11 5555-0303"
                                         → un mensaje suelto (necesita API key; aprobás por consola)
    python agente.py --diagrama          → el grafo en Mermaid, generado por LangGraph
    python agente.py --sin-guardar       → no escribe en salidas/
"""

import argparse
import json
import os
import time
from datetime import date, datetime

from ombu.agente import MAX_ITERACIONES, PROMPT_VERSION, ModeloGuionado, correr_agente, crear_agente
from ombu.base_conocimiento import UMBRAL_SIMILITUD
from ombu.config import RAIZ_PROYECTO, detectar_proveedor
from ombu.llm import modelo_configurado
from ombu.registro import RegistroReclamos

ICONOS = {"LLM": "🤖", "Regla": "📏", "Herramienta (sensor)": "🔍", "Herramienta (actuador)": "✍️ ", "Humano": "🙋"}
PAUSA_SEGUNDOS = float(os.getenv("PAUSA_SEGUNDOS", "4"))


def titulo(texto: str) -> None:
    print("\n" + "=" * 78 + f"\n{texto}\n" + "=" * 78)


def decisor_fijo(decision: str | None):
    """La aprobación que trae el caso del lote (para que la corrida sea repetible)."""
    def decidir(propuesta: dict) -> dict:
        print(f"  ⏸  PAUSA — el agente quiere ejecutar: {json.dumps(propuesta['propuesta'], ensure_ascii=False)}")
        aprobado = decision == "aprobar"
        print(f"     Decisión del lote: {'✅ aprobar' if aprobado else '❌ rechazar'}")
        return {"aprobado": aprobado, "quien": "operador (decisión del lote)",
                "motivo": "" if aprobado else "rechazado en el lote de prueba"}
    return decidir


def decisor_consola(propuesta: dict) -> dict:
    """Human-in-the-loop de verdad: una persona lee la propuesta y decide."""
    print("\n  ⏸  PAUSA — el agente quiere ejecutar un ACTUADOR:")
    for p in propuesta["propuesta"]:
        print(f"     {p['herramienta']}({json.dumps(p['args'], ensure_ascii=False)})")
    respuesta = input("     ¿Aprobás? [s/N]: ").strip().lower()
    aprobado = respuesta in ("s", "si", "sí", "y")
    motivo = "" if aprobado else (input("     Motivo del rechazo: ").strip() or "sin motivo")
    return {"aprobado": aprobado, "quien": "operador (consola)", "motivo": motivo}


def mostrar(r: dict) -> None:
    for i, p in enumerate(r["traza"], start=1):
        print(f"  {ICONOS.get(p['tipo'], '  ')} [{i:>2}] {p['nombre']:<34} {p['detalle']}")
    print(f"\n  ➜ Estado final: {r['estado']}   (vueltas del LLM: {r['iteraciones']}/{MAX_ITERACIONES})")
    if r["motivo"]:
        print(f"    Motivo: {r['motivo']}")
    print(f"\n  ✉️  Respuesta al vecino [{r['respuesta']['origen']}]:")
    print(f"     {r['respuesta']['texto']}")


def correr_lote(caso: int | None, interactivo: bool) -> list[dict]:
    lote = json.loads((RAIZ_PROYECTO / "datos" / "lote_agente.json").read_text(encoding="utf-8"))
    api_real = detectar_proveedor() is not None
    registros = []
    for i, c in enumerate(lote, start=1):
        if caso and i != caso:
            continue
        titulo(f"Caso {i} — {c['tipo']}")
        print(f"  Mensaje: {c['mensaje']}")
        print(f"  Qué observar: {c['observar']}\n")
        if api_real and registros:
            time.sleep(PAUSA_SEGUNDOS)
        decidir = decisor_consola if interactivo else decisor_fijo(c["decision_humana"])
        # Un registro nuevo por caso: todos arrancan del mismo estado (datos/reclamos.json).
        r = correr_agente(c["mensaje"], c["telefono"], RegistroReclamos.desde_archivo(), decidir,
                          guion=c["simulacion"], fecha=date.today().isoformat())
        mostrar(r)
        registros.append({"caso": i, "tipo": c["tipo"], "mensaje": c["mensaje"],
                          "estado_esperado": c["estado_esperado"], "resultado": r})
    return registros


def imprimir_tabla(registros: list[dict]) -> None:
    titulo("TABLA DEL LOTE — ¿el agente terminó donde tenía que terminar?")
    print(f"{'#':<4}{'Caso':<28}{'Esperado':<22}{'Obtenido':<22}{'Herramientas'}")
    for r in registros:
        obtenido = r["resultado"]["estado"]
        marca = "✅" if obtenido == r["estado_esperado"] else "❌"
        herramientas = ", ".join(r["resultado"]["herramientas_usadas"]) or "—"
        print(f"{r['caso']:<4}{r['tipo']:<28}{r['estado_esperado']:<22}{obtenido:<20}{marca} {herramientas}")


def guardar(registros: list[dict]) -> None:
    proveedor = detectar_proveedor()
    datos = {"fecha": datetime.now().isoformat(timespec="seconds"),
             "proveedor": proveedor[0] if proveedor else "simulacion",
             "modelo": modelo_configurado(proveedor[0]) if proveedor else "simulacion",
             "prompt": PROMPT_VERSION, "max_iteraciones": MAX_ITERACIONES, "umbral_rag": UMBRAL_SIMILITUD,
             "registros": registros}
    carpeta = RAIZ_PROYECTO / "salidas"
    carpeta.mkdir(exist_ok=True)
    destino = carpeta / f"agente_{datetime.now():%Y%m%d-%H%M%S}{'' if proveedor else '_SIMULACION'}.json"
    destino.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n💾 Corrida guardada en {destino.relative_to(RAIZ_PROYECTO)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Agente de reclamos de la Entrega 3 (Parte C).")
    parser.add_argument("--caso", type=int, help="correr solo un caso del lote (1 a 8)")
    parser.add_argument("--interactivo", action="store_true", help="aprobar o rechazar los actuadores por consola")
    parser.add_argument("--mensaje", help="un mensaje suelto en lugar del lote (necesita API key)")
    parser.add_argument("--telefono", default="+54 9 11 5555-0101", help="teléfono del vecino para --mensaje")
    parser.add_argument("--diagrama", action="store_true", help="imprimir el grafo en Mermaid y salir")
    parser.add_argument("--sin-guardar", action="store_true", help="no guardar la corrida en salidas/")
    args = parser.parse_args()

    if args.diagrama:
        grafo = crear_agente(args.telefono, RegistroReclamos.desde_archivo(), ModeloGuionado(guion=[{"responder": ""}]))
        print(grafo.get_graph().draw_mermaid())
        raise SystemExit

    titulo("ENTREGA 3 · PARTE C — AGENTE DE RECLAMOS DE ADMINISTRACIÓN OMBÚ (LangGraph)")
    if args.mensaje:
        if detectar_proveedor() is None:
            raise SystemExit("⚠️  --mensaje necesita una API key en el .env (sin key, el agente solo sigue los guiones del lote)")
        r = correr_agente(args.mensaje, args.telefono, RegistroReclamos.desde_archivo(), decisor_consola,
                          fecha=date.today().isoformat())
        mostrar(r)
        registros = [{"caso": 0, "tipo": "Mensaje suelto", "mensaje": args.mensaje, "estado_esperado": "—",
                      "resultado": r}]
    else:
        registros = correr_lote(args.caso, args.interactivo)
        imprimir_tabla(registros)
    if not args.sin_guardar:
        guardar(registros)
    if detectar_proveedor() is None:
        print("\n⚠️  MODO SIMULACIÓN: el LLM siguió el guion de cada caso. El grafo, las herramientas, la pausa")
        print("    para aprobación y la validación corrieron de verdad. Para usar un LLM real, completá el .env.")
