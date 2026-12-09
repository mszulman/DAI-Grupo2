"""
Reglas de negocio deterministas: si entra X, siempre sale Y.
Por eso las ejecuta Python y NO el LLM.

Del user journey de la Entrega 1 (adenda, B.2 v2):
    - Paso 2: identificar al remitente por su teléfono en el padrón.            (Entrega 2)
    - Paso 3: filtro de emergencias por palabras clave (corre ANTES del LLM).   (Entrega 2, ampliado)
    - Paso 5: verificar que la unidad mencionada pertenezca al remitente.       (Entrega 2)
    - Paso 7: calcular la prioridad de un reclamo nuevo.                        (Entrega 3)
La búsqueda de duplicados (paso 6) y el registro (paso 7) están en registro.py.
"""

import json
import re
import unicodedata
from typing import Optional

from .config import RAIZ_PROYECTO

# Respuesta fija ante una emergencia: NO la redacta el LLM (Matriz B.4).
RESPUESTA_EMERGENCIA = (
    "Recibimos tu aviso como EMERGENCIA y ya lo derivamos a la guardia de "
    "Administración Ombú. Si hay riesgo para las personas, llamá al 911 "
    "(Bomberos: 100). Ante olor a gas: no prendas luces ni artefactos eléctricos, "
    "abrí ventanas y salí del lugar."
)

# Frases (no palabras sueltas): "gas" solo aparece también en reclamos comunes
# ("no tengo gas en la cocina"), que no son emergencias. El texto llega sin tildes y en minúsculas.
#
# Devolución de la Entrega 1 y de la Entrega 2: una lista de palabras clave no ve "hay un olor raro en el
# pasillo" ni "el ascensor se clavó con mi vieja adentro". Ampliamos los patrones por TIPO de riesgo y los
# probamos con un set solo de emergencias escritas de muchas formas (datos/lote_emergencias.json, test en
# tests/test_emergencias.py). Ante la duda, el patrón es amplio: una falsa emergencia cuesta una llamada a
# la guardia; una emergencia perdida puede costar una vida.
PATRONES_EMERGENCIA = [
    # Gas y olores: un olor que el vecino no sabe explicar se trata como gas hasta que se demuestre lo contrario
    r"olor a gas", r"huele a gas", r"(perdida|escape|fuga) de gas", r"pierde gas",
    r"olor (muy )?(raro|extrano|fuerte|a quemado)", r"huele (muy )?(raro|a quemado)",
    # Fuego y humo
    r"incendio", r"\bhumo\b", r"\bfuego\b", r"chispa", r"cortocircuito",
    # Agua: inundación, o agua sobre la instalación eléctrica
    r"inundaci", r"se (esta )?inunda",
    r"\bagua\b.{0,40}\b(enchufe|tablero|cable|tomacorriente|toma corriente|medidor)",
    r"\b(enchufe|tablero|cable|tomacorriente|medidor)\w*.{0,40}\bagua\b",
    # Personas atrapadas
    r"\b(atrapad|encerrad)[oa]s?\b", r"quedo (alguien )?(atrapad|encerrad)",
    r"(adentro|dentro) del ascensor", r"ascensor.{0,50}\b(adentro|dentro)\b",
    r"ascensor.{0,40}\bcon (alguien|gente|una persona|personas|un nene|una nena|un chico|una chica|chicos|"
    r"un bebe|mi |nosotros|un vecino|una vecina|una senora|un senor)",
    r"no (puede|pueden|puedo|podemos) salir",
    # Estructura: algo que se cae o se desprende (no "me cae agua del techo", que es una filtración)
    r"derrumb", r"(se cayo|se cae|se esta cayendo|se desprende|se desprendio|se vino abajo|cayo un pedazo|caen pedazos)"
    r" .{0,30}(techo|cielorraso|balcon|pared|revoque|mamposteria|cornisa|pedazo|baranda)",
    # Electricidad peligrosa
    r"cables? pelad", r"(da|dio|me dio|me da|tira|patea) (la )?(corriente|patada)", r"electrocut",
    # Personas lastimadas
    r"\b(herid|lastimad|desmayad|inconsciente)",
]

def normalizar_texto(texto: str) -> str:
    """Minúsculas y sin tildes, para comparar de forma robusta."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return sin_tildes.lower()


# ── Paso 3 — Filtro de emergencias ──────────────────────────────────────────

def detectar_emergencia(mensaje: str) -> Optional[str]:
    """Devuelve el patrón que coincidió, o None. Regla binaria: si coincide, siempre escala."""
    texto = normalizar_texto(mensaje)
    for patron in PATRONES_EMERGENCIA:
        if re.search(patron, texto):
            return patron
    return None


# ── Paso 2 — Identificación del remitente ───────────────────────────────────

def cargar_padron() -> dict:
    """Padrón ficticio: teléfono → unidades vinculadas. En producción sale del sistema de gestión."""
    return json.loads((RAIZ_PROYECTO / "datos" / "padron.json").read_text(encoding="utf-8"))


def identificar_remitente(telefono: str, padron: Optional[dict] = None) -> list[dict]:
    """Búsqueda exacta en el padrón por los dígitos del teléfono. Si no está, lista vacía."""
    padron = cargar_padron() if padron is None else padron
    return padron.get(re.sub(r"\D", "", telefono or ""), [])


# ── Paso 5 — La unidad mencionada tiene que ser del remitente ───────────────

def resolver_unidad(extraccion: dict, ufs_vinculadas: list[dict]) -> tuple[Optional[dict], str]:
    """
    Decide sobre qué UF se opera. Solo se registran reclamos de unidades vinculadas
    al teléfono del remitente. Devuelve (uf, motivo); uf es None si no se puede resolver.
    """
    candidatas = ufs_vinculadas

    edificio = extraccion.get("edificio_mencionado")
    if edificio:
        edif = normalizar_texto(edificio)
        coinciden = [u for u in candidatas if edif in normalizar_texto(u["consorcio"])
                     or normalizar_texto(u["consorcio"]) in edif]
        if not coinciden:
            return None, f"NO_VINCULADA: el edificio '{edificio}' no corresponde a este teléfono"
        candidatas = coinciden

    unidad = extraccion.get("unidad_mencionada")
    if unidad:
        candidatas = [u for u in candidatas if u["unidad"] == unidad]
        if not candidatas:
            return None, f"NO_VINCULADA: la unidad {unidad} no está vinculada a este teléfono"

    if len(candidatas) == 1:
        return candidatas[0], "Unidad identificada"
    opciones = ", ".join(f"{u['unidad']} de {u['consorcio']}" for u in candidatas)
    return None, f"AMBIGUA: el teléfono tiene varias unidades ({opciones}); hay que pedir aclaración"


def edificios_del_vecino(extraccion: dict, ufs_vinculadas: list[dict]) -> list[str]:
    """
    Para el filtro del RAG (Parte B): de qué edificios se puede leer el reglamento.
    Salen del PADRÓN, no del mensaje: si el vecino nombra uno de sus edificios, se usa ese; si nombra
    otro o no nombra ninguno, se usan todos los suyos. El reglamento de otro consorcio nunca entra.
    """
    propios = {u["uf_id"].split("-")[0]: u["consorcio"] for u in ufs_vinculadas}
    edificio = extraccion.get("edificio_mencionado")
    if edificio:
        edif = normalizar_texto(edificio)
        nombrados = [codigo for codigo, nombre in propios.items()
                     if edif in normalizar_texto(nombre) or normalizar_texto(nombre) in edif]
        if nombrados:
            return nombrados
    return list(propios)


# ── Paso 7 — Prioridad de un reclamo nuevo ──────────────────────────────────
# La prioridad la calcula el CÓDIGO, nunca el LLM (Matriz B.4 v2): el modelo solo extrae
# rubro, ubicación y descripción, y esta regla decide.

RUBROS_CRITICOS = {"gas", "ascensor"}
FRASES_SIN_SERVICIO = [r"sin agua", r"no (hay|tenemos|tengo) agua", r"sin luz", r"no (hay|tenemos|tengo) luz"]


def calcular_prioridad(rubro: str, ubicacion: Optional[str], descripcion: Optional[str]) -> tuple[str, str]:
    """
    Devuelve (prioridad, motivo). Regla binaria: si entra X, siempre sale Y.
        ALTA  → gas o ascensor, o un edificio/unidad sin un servicio básico
        MEDIA → cualquier problema en un espacio común, o agua, electricidad o estructura
        BAJA  → el resto (cerrajería u otros dentro de una unidad)
    """
    texto = normalizar_texto(descripcion or "")
    if rubro in RUBROS_CRITICOS:
        return "ALTA", f"rubro {rubro}"
    if any(re.search(p, texto) for p in FRASES_SIN_SERVICIO):
        return "ALTA", "sin un servicio básico"
    if ubicacion == "espacio_comun":
        return "MEDIA", "afecta un espacio común"
    if rubro in {"agua", "electricidad", "estructura"}:
        return "MEDIA", f"rubro {rubro}"
    return "BAJA", "problema acotado a la unidad"


# ── Paso 10 — Validar la respuesta redactada por el LLM ─────────────────────
# La redacción es probabilística: antes de mandarla, el código controla que no haya
# inventado nada de lo que el sistema no le dio (el control final contra alucinaciones).

PATRONES_PROHIBIDOS = [
    (r"\$\s?\d", "menciona un monto"),
    (r"\b\d{1,2}/\d{1,2}\b", "menciona una fecha"),
    (r"\b(lunes|martes|miercoles|jueves|viernes|sabado|domingo)\b", "menciona un día de visita"),
    (r"(?<!no )\b(esta|fue|queda|quedo) (aprobad|confirmad)", "da por aprobado o confirmado algo"),
    (r"\bdeposit", "menciona un depósito"),
]
LARGO_MAXIMO = 900

# Devolución de la Entrega 3: la validación por patrones frenaba lo que se INVENTA (números, montos,
# fechas), pero no lo que se EXAGERA. Estas frases aparecieron en corridas reales con Groq y prometen algo
# que el sistema no respalda: "lo evalúa y lo aprueba por escrito", "está abierto y en curso", "se pondrá
# en contacto", "estamos trabajando en ello" (con el reclamo ABIERTO). Las usan el paso 10 del workflow,
# la validación del RAG y la del agente.
PROMESAS = [
    ("en_curso", r"\ben curso\b|\btrabajando en\b|\b(ya )?(estamos|estan) (trabajando|viendo|arreglando)",
     "dice que ya se está trabajando en el reclamo"),
    ("contacto", r"\b(se|nos) (va|van|vamos) a (poner|contactar|comunicar)\b|\b(se pondra|nos pondremos|se van a poner)"
                 r" en contacto\b|\bte (vamos a|van a|va a) (llamar|contactar)\b|\bte (llamamos|contactamos|llamaremos|"
                 r"contactaremos)\b", "promete un contacto que nadie agendó"),
    ("aprobacion", r"(?<!no )(?<!no lo )(?<!no la )\b(lo |la )?(aprueba|aprobara|aprobaremos|autoriza|autorizara)\b",
     "anticipa una aprobación que decide una persona"),
]


def detectar_promesa(texto: str, estado_real: Optional[str] = None) -> Optional[str]:
    """
    El motivo si el texto promete algo que el sistema no respalda, o None.
    "En curso" solo se puede decir si el registro dice EN_CURSO (estado_real).
    """
    plano = normalizar_texto(texto)
    for clave, patron, motivo in PROMESAS:
        if clave == "en_curso" and estado_real == "EN_CURSO":
            continue
        if re.search(patron, plano):
            return motivo
    return None


def validar_salida(texto: str, resultado: dict) -> tuple[bool, str]:
    """
    Devuelve (ok, motivo). Reglas:
      - si el resultado tiene número de reclamo, el texto lo menciona;
      - todo número de reclamo que aparezca en el texto es el del resultado;
      - no hay montos, fechas, días de visita, aprobaciones ni depósitos;
      - no promete nada que el registro no respalde (PROMESAS: "en curso", "te contactamos", "lo aprueba");
      - no es más largo de lo razonable para un WhatsApp.
    """
    plano = normalizar_texto(texto)
    numero = resultado.get("numero_reclamo")
    if numero and numero not in texto:
        return False, f"no menciona el reclamo N° {numero}"
    citados = set(re.findall(r"reclamo\s*(?:nro\.?|numero|n[o°º]?\.?|#)?\s*(\d{3,})", plano))
    if citados - {numero}:
        return False, f"menciona otro número de reclamo ({', '.join(sorted(citados - {numero}))})"
    for patron, motivo in PATRONES_PROHIBIDOS:
        if re.search(patron, plano):
            return False, motivo
    promesa = detectar_promesa(texto, resultado.get("estado_reclamo"))
    if promesa:
        return False, promesa
    if len(texto) > LARGO_MAXIMO:
        return False, "es demasiado larga"
    return True, "OK"
