"""
Las herramientas del agente (Parte C): lo único que el agente puede HACER.

    consultar_reclamos    SENSOR    lee el registro de reclamos              riesgo bajo  → autonomía
    consultar_reglamento  SENSOR    busca en el reglamento (el RAG de la B)  riesgo bajo  → autonomía
    registrar_reclamo     ACTUADOR  escribe en el registro de reclamos       riesgo medio → aprobación humana
    escalar_emergencia    ESCALAR   deriva a la guardia (segunda red)        sin aprobación: escalar es la
                                                                             dirección segura

Por qué escalar_emergencia no pide aprobación: el filtro de palabras clave corre antes del LLM, pero no
puede ver todas las formas de escribir una emergencia (devolución de la Entrega 1). Si el modelo detecta
una que el filtro no vio, el grafo escala igual (la regla O el modelo). Esperar a que una persona apruebe
demoraría justo lo urgente, y una falsa emergencia solo cuesta una llamada a la guardia.

El LLM no ve este código: solo ve el NOMBRE, el DOCSTRING y los PARÁMETROS de cada herramienta, y con
eso decide cuál usar. Por eso los docstrings dicen cuándo usarla y cuándo no.

Lo que el LLM NO puede elegir: quién es el vecino. Las herramientas se crean para UN vecino (el del
teléfono, según el padrón) y solo operan sobre sus unidades y su edificio. Si el mensaje dice "soy del
7°A" y el 7°A no es suyo, la herramienta lo rechaza aunque el modelo se lo pida.
"""

import json
import re
from typing import Literal, Optional

from langchain_core.tools import tool

from .base_conocimiento import BaseConocimiento, base_por_defecto, filtro_para
from .rag import SIN_INFORMACION
from .registro import RegistroReclamos
from .reglas import calcular_prioridad, edificios_del_vecino, resolver_unidad

SENSORES = {"consultar_reclamos", "consultar_reglamento"}
ACTUADORES = {"registrar_reclamo"}
ESCALAMIENTO = {"escalar_emergencia"}

# Lo que el vecino puede ver de un reclamo. Las notas internas NO (pueden nombrar a otras unidades).
CAMPOS_VISIBLES = ("numero", "consorcio", "rubro", "ubicacion", "descripcion", "prioridad", "estado", "fecha_alta")


def _visible(reclamo: dict) -> dict:
    return {campo: reclamo[campo] for campo in CAMPOS_VISIBLES}


def _json(datos) -> str:
    return json.dumps(datos, ensure_ascii=False)


def crear_herramientas(ufs: list[dict], registro: RegistroReclamos, base: Optional[BaseConocimiento] = None,
                       fecha: str = "") -> list:
    """Las cuatro herramientas, atadas a las unidades del vecino (`ufs`, del padrón)."""

    @tool
    def consultar_reclamos(numero_reclamo: Optional[str] = None,
                           rubro: Optional[Literal["ascensor", "agua", "gas", "electricidad",
                                                   "cerrajeria", "estructura", "otro"]] = None) -> str:
        """SENSOR (solo lee). Consulta el estado de los reclamos de mantenimiento del vecino.

        Usala cuando el vecino pregunta qué pasó con un reclamo, en qué estado está o si ya avisó algo.
        - Si cita un número de reclamo, pasalo en `numero_reclamo` (solo los dígitos: "3021").
        - Si no lo cita, podés filtrar por `rubro` (por ejemplo "agua" para una filtración) o no pasar nada.
        Devuelve los reclamos de sus unidades y de los espacios comunes de su edificio, del más nuevo al
        más viejo. No sirve para registrar un reclamo nuevo.
        """
        if numero_reclamo:
            reclamo = registro.buscar_por_numero(numero_reclamo.strip().lstrip("#"))
            if reclamo is None:
                return _json({"error": f"No existe el reclamo N° {numero_reclamo}."})
            if not any(registro.puede_ver(reclamo, uf) for uf in ufs):
                # Privacidad: no se confirma ni un dato de un reclamo de otra unidad u otro edificio.
                return _json({"error": f"El reclamo N° {numero_reclamo} no corresponde a las unidades ni al "
                                       "edificio del vecino. No se puede informar."})
            return _json({"reclamos": [_visible(reclamo)]})
        vistos, reclamos = set(), []
        for uf in ufs:
            for r in registro.reclamos_visibles(uf, rubro):
                if r["numero"] not in vistos:
                    vistos.add(r["numero"])
                    reclamos.append(_visible(r))
        return _json({"reclamos": reclamos} if reclamos else {"reclamos": [], "mensaje": "No hay reclamos."})

    @tool
    def consultar_reglamento(pregunta: str) -> str:
        """SENSOR (solo lee). Busca en el reglamento del edificio y en las políticas de reclamos de Ombú.

        Usala para preguntas sobre reglas: quién paga un arreglo, cuánto tardan en atender según la
        prioridad, en qué horario se pueden hacer obras, qué puede reclamar un inquilino, cuándo se
        analiza un reintegro. Pasá la pregunta del vecino con tus palabras en `pregunta`.
        Devuelve los fragmentos que aplican al edificio del vecino, cada uno con su código para citarlo,
        o un aviso de que no hay información oficial sobre el tema.
        """
        b = base or base_por_defecto()
        edificios = edificios_del_vecino({}, ufs)
        usados = [c for c in b.buscar(pregunta, filtro=filtro_para(edificios)) if c["supera_umbral"]]
        if not usados:
            return _json({"sin_informacion": True, "mensaje": SIN_INFORMACION})
        return _json({"fragmentos": [{"codigo": c["codigo"], "titulo": c["titulo"], "texto": c["texto"]}
                                     for c in usados]})

    @tool
    def registrar_reclamo(rubro: Literal["ascensor", "agua", "gas", "electricidad", "cerrajeria", "estructura", "otro"],
                          ubicacion: Literal["unidad", "espacio_comun"],
                          descripcion: str,
                          unidad: Optional[str] = None) -> str:
        """ACTUADOR (escribe en el registro). Registra un reclamo de mantenimiento NUEVO.

        Usala solo cuando el vecino avisa de un problema concreto que hay que reparar. Antes de registrar,
        una persona de la administración tiene que aprobarlo: el sistema se pausa solo, vos no lo pidas.
        - `rubro`: "agua" incluye filtraciones, humedad y cañerías; "estructura", paredes, techos y balcones.
        - `ubicacion`: "unidad" si es dentro de un departamento; "espacio_comun" si es en pasillos, palier,
          hall, terraza, ascensor, cocheras o instalaciones del edificio.
        - `descripcion`: el problema en 15 palabras o menos.
        - `unidad`: piso y letra ("4B", "PBA") solo si el vecino la dice; si tiene varias unidades y no la
          dice, la herramienta pide que la aclare.
        Si ya hay un reclamo abierto por lo mismo, no crea otro: suma el aviso del vecino a ese reclamo.
        El número de reclamo y la prioridad los asigna el sistema.
        """
        if unidad:
            unidad = re.sub(r"[^0-9A-Za-z]", "", unidad).upper()       # "4°B" → "4B"
        uf, motivo = resolver_unidad({"unidad_mencionada": unidad}, ufs)
        if uf is None:
            return _json({"error": motivo})
        duplicado = registro.buscar_duplicado(uf, rubro, ubicacion)
        if duplicado:
            r = registro.sumar_aviso(duplicado["numero"], uf)
            return _json({"resultado": "aviso_sumado", "numero_reclamo": r["numero"], "estado": r["estado"],
                          "descripcion": r["descripcion"]})
        prioridad, _ = calcular_prioridad(rubro, ubicacion, descripcion)
        r = registro.registrar(uf, rubro, ubicacion, descripcion[:200], prioridad, fecha)
        return _json({"resultado": "registrado", "numero_reclamo": r["numero"], "prioridad": r["prioridad"],
                      "estado": r["estado"], "descripcion": r["descripcion"]})

    @tool
    def escalar_emergencia(motivo: str) -> str:
        """ESCALAR (deriva a la guardia). Usala si el mensaje describe un riesgo ACTUAL para personas o para
        el edificio, aunque no use palabras como "gas" o "emergencia": un olor que no se sabe qué es, humo,
        agua sobre la instalación eléctrica, alguien atrapado o lastimado, algo que se está cayendo, o
        síntomas como dolor de cabeza o mareos en un lugar cerrado (puede ser monóxido de carbono).
        - `motivo`: en una frase, qué riesgo ves.
        Ante la duda, escalá. Si la usás, no uses ninguna otra herramienta: el sistema responde solo.
        No la uses para problemas sin riesgo actual ("no anda el ascensor", "no tengo gas en la cocina").
        """
        return _json({"resultado": "escalado", "motivo": motivo})

    return [consultar_reclamos, consultar_reglamento, registrar_reclamo, escalar_emergencia]
