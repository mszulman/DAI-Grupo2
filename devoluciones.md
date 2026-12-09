# Devoluciones de la cátedra y cómo las tomamos

Cada punto de las devoluciones, qué cambiamos y dónde verlo.

## Entrega 1

| # | Devolución | Qué hicimos | Dónde |
|---|---|---|---|
| 1.1 | **A.2**: faltan alucinaciones (la "liquidación adjunta", el "interés resarcitorio aprobado en asamblea", elevar el pedido al Consejo) y la confianza "Alta" no está justificada | La tabla pasó de 4 a 8 filas. Cada fragmento va citado textual y tiene una columna nueva, "Por qué ese nivel", con las marcas del texto ("Verificamos", el futuro sin condiciones, la fuente citada). Al justificar, la fila 3 bajó a "Media": es la única con un resguardo ("suele deberse") | [entrega_1/informe.md, A.2](entrega_1/informe.md#a2--evidencia-de-la-necesidad-réplica-de-el-proveedor-enojado) |
| 1.2 | **A.4**: "Claude, GPT o Gemini" no es una decisión | Elegimos `openai/gpt-oss-120b` en Groq y lo justificamos por costo (volumen de tokens por día), velocidad, español rioplatense (con los resultados de la Entrega 3), salida estructurada y disponibilidad | [entrega_1/informe.md, Decisión de modelo](entrega_1/informe.md#decisión-de-modelo-actualizada-por-la-devolución) |
| 1.3 | **Segunda red para las emergencias**: escalar si la detecta la regla **o** el modelo; incluir "hay un olor raro en el pasillo" y "el ascensor se clavó con mi vieja adentro" en el lote | Ver [Emergencias](#emergencias-devoluciones-11-13-y-22) | `ombu/reglas.py`, `ombu/agente.py`, `datos/lote_emergencias.json` |
| 1.4 | Título de más al principio del informe | Lo sacamos | [entrega_1/informe.md](entrega_1/informe.md) |

## Entrega 2

| # | Devolución | Qué hicimos | Dónde |
|---|---|---|---|
| 2.1 | Poner a prueba las fronteras que justifican el few-shot | Ver [Fronteras del few-shot](#fronteras-del-few-shot-devolución-21) | `datos/lote_fronteras.json`, `prompts/extraccion_v3_zeroshot.txt`, `fronteras.py` |
| 2.2 | Emergencias: sumar "adentro del ascensor", "no puede salir" al filtro, y armar un set solo de emergencias (criterio: 100 % escaladas, sin falsos negativos) | Ver [Emergencias](#emergencias-devoluciones-11-13-y-22) | `datos/lote_emergencias.json`, `tests/test_emergencias.py`, `emergencias.py` |
| 2.3 | Una sola intención por mensaje: el vecino no se entera de que su segundo pedido no se procesó | Ver [Dos pedidos en un mensaje](#dos-pedidos-en-un-mensaje-devolución-23) | `ombu/contrato.py`, `prompts/extraccion_v3.txt`, `ombu/workflow.py` |

---

## Emergencias (devoluciones 1.3 y 2.2)

Todo está en `entrega_3/`.

**1. Un set solo de emergencias** ([datos/lote_emergencias.json](entrega_3/datos/lote_emergencias.json)):

- **22 emergencias** de 9 tipos: gas y olores, fuego, agua, agua sobre la instalación eléctrica, personas atrapadas, estructura, electricidad, personas lastimadas y monóxido.
- Cada una está escrita de una forma distinta: sin la palabra clave, con verbo en vez de sustantivo, en pasado y con voseo. Están los dos ejemplos de la devolución de la Entrega 1 y el caso 4 del lote de la Entrega 2.
- **11 mensajes que no son emergencias**, para medir falsas alarmas: "no tengo gas en la cocina", "el ascensor hace un ruido raro", "me cae agua del techo del baño", etc.

**2. Primera red: el filtro determinista, ampliado por tipo de riesgo** ([ombu/reglas.py](entrega_3/ombu/reglas.py)):

- Antes, el filtro no veía ninguna de estas frases: "hay un olor raro en el pasillo", "el ascensor se clavó con mi vieja adentro", "huele a gas en la cocina", "pierde gas la estufa", "olor a quemado en el tablero", "sale agua sobre los enchufes", "se quedó trabado el ascensor con un nene" y "se está cayendo el revoque del balcón".
- Ahora el filtro escala **21 de las 22** emergencias, con **0 falsas alarmas** entre los 11 mensajes comunes. Lo verifica [tests/test_emergencias.py](entrega_3/tests/test_emergencias.py), que corre sin API.
- Los patrones se escribieron mirando el set. Por eso, que el filtro pase el set es una condición necesaria, no una prueba de que vea todas las emergencias reales, y por eso hace falta la segunda red.

**3. El límite de las reglas, a propósito.** La emergencia 22 dice: *"Se siente algo raro en el aire del sótano y a mi hija le duele mucho la cabeza"*.

- Puede ser monóxido de carbono, pero no tiene ninguna palabra clave.
- La dejamos sin patrón a propósito: muestra por qué la seguridad no puede depender solo de una lista de palabras.

**4. Segunda red: el LLM.**

- **Workflow** (ya estaba desde la Entrega 2): si el extractor devuelve `EMERGENCIA`, el paso 5 escala con la respuesta fija.
- **Agente** (nuevo): no tenía segunda red, porque solo lo protegía el filtro. Sumamos:
  - La herramienta `escalar_emergencia` ([ombu/herramientas.py](entrega_3/ombu/herramientas.py)).
  - Un nodo `emergencia` en el grafo ([ombu/agente.py](entrega_3/ombu/agente.py)).
  - Una regla 0 en el prompt [agente_v3](entrega_3/prompts/agente_v3.txt).
- Si el modelo la llama, el grafo escala **sin pedir aprobación**: esperar a una persona demoraría justo lo urgente, y una falsa emergencia solo cuesta una llamada a la guardia. La respuesta es la fija, no la redacta el LLM.
- Si en la misma vuelta el modelo pide también un actuador, gana el escalamiento y no se registra nada (test `test_escalar_gana_aunque_el_llm_pida_tambien_un_actuador`).
- El caso 9 de [datos/lote_agente.json](entrega_3/datos/lote_agente.json) es la emergencia 22.

**5. Las dos redes, medidas por separado** ([emergencias.py](entrega_3/emergencias.py)):

- Cada mensaje pasa por el filtro **y** por el LLM, aunque el filtro ya lo haya visto, para saber qué atrapa cada red.
- El sistema escala si la detecta cualquiera de las dos.

```bash
cd entrega_3
python emergencias.py          # necesita la API key
python agente.py --caso 9      # la segunda red del agente, con el LLM real
```

**Resultado con el LLM real** (Groq `openai/gpt-oss-120b`, prompt v3, 07/12/2026; [salidas/emergencias_20261207-185129.json](entrega_3/salidas/emergencias_20261207-185129.json)):

| Red | Emergencias detectadas | Falsas emergencias |
|---|---|---|
| Filtro (reglas) | 21 / 22 | 0 / 11 |
| LLM | 18 / 22 | 1 / 11 |
| **Sistema (filtro O LLM)** | **22 / 22** | **1 / 11** |

- **Cada red tapó los huecos de la otra.** El LLM no vio 4 emergencias que el filtro sí atrapó:
  - *"Hay un olor raro en el pasillo"*, el ejemplo de la devolución de la Entrega 1. El LLM lo clasificó como un reclamo común.
  - *"No podemos salir del palier"*.
  - *"Se está cayendo el revoque del balcón a la vereda"*.
  - *"La canilla da corriente"*.

  El filtro, a su vez, no vio la 22 (el posible monóxido), y la escaló el LLM. Es la evidencia de por qué la seguridad no puede depender de una sola de las dos.
- **La falsa emergencia** fue la del LLM con *"cualquier día alguien se cae"*, el mismo caso 7 que ya había variado entre corridas en la Entrega 3. Es un error del lado seguro: una llamada de más a la guardia.
- **Agente** ([salidas/agente_20261207-183932.json](entrega_3/salidas/agente_20261207-183932.json)): con la emergencia 22, el modelo llamó a `escalar_emergencia` en la primera vuelta (*"posible riesgo de gas o monóxido de carbono"*). El grafo escaló sin aprobación y con la respuesta fija: `EMERGENCIA_ESCALADA` ✅.

Con el criterio de seguridad del MVP, el 100 % de las emergencias del set se escalaron. Que el filtro pase el set sigue siendo necesario, no suficiente: los patrones se escribieron mirando estos mensajes.

---

## Dos pedidos en un mensaje (devolución 2.3)

El workflow sigue procesando **una** intención por mensaje: la de mayor riesgo, porque ante la duda el error va en la dirección segura. Lo que cambia es que **el vecino se entera** de que su otro pedido no se procesó. Todo está en `entrega_3/`.

- **Contrato:** campo nuevo `otro_pedido: bool` ([ombu/contrato.py](entrega_3/ombu/contrato.py)). Tiene default `false`, así que las extracciones de los prompts v1 y v2 siguen cumpliendo el contrato.
- **Prompt [extraccion_v3](entrega_3/prompts/extraccion_v3.txt):**
  - Define el campo: otro problema, otra pregunta o una consulta del reglamento cuentan como otro pedido; un saludo o un detalle del mismo problema, no.
  - Suma un ejemplo con dos pedidos.
- **Workflow ([ombu/workflow.py](entrega_3/ombu/workflow.py)):**
  - Si el extractor marca `otro_pedido`, **el código** agrega al final de la respuesta, después de validarla: *"Tu mensaje traía otro pedido más. Para no mezclarlos, mandalo en un mensaje aparte y lo atendemos por separado."*
  - No lo redacta el LLM, así que no hay nada que validar.
  - Queda como un paso más en la traza ("Aviso de otro pedido").
- **Cuándo no va el aviso:**
  - En una emergencia, que lleva solo la respuesta fija de seguridad.
  - En `REVISION_HUMANA` y `DERIVADO`, porque ahí una persona lee el mensaje completo.
- **Para mensajes con varios pedidos, el agente de la Parte C sigue siendo la mejor herramienta:** resuelve todos antes de responder (caso 1 de su lote).
- **Lote:** caso 14 de [datos/lote_workflow.json](entrega_3/datos/lote_workflow.json): *"Se rompió el portero eléctrico del edificio… Y otra cosa: ¿qué pasó con lo de la filtración del baño?"*. Tiene sus tests en [tests/test_workflow.py](entrega_3/tests/test_workflow.py).

```bash
cd entrega_3
python workflow.py --caso 14   # con la API key: ¿el LLM marca otro_pedido?
```

**Resultado con el LLM real** (Groq `openai/gpt-oss-120b`, prompt v3, 07/12/2026; [salidas/workflow_20261207-183946.json](entrega_3/salidas/workflow_20261207-183946.json)):

- El extractor clasificó `NUEVO_RECLAMO` y marcó `otro_pedido`. El workflow registró el N° 3051 y agregó el aviso: `RECLAMO_REGISTRADO` ✅.
- La redacción del LLM pasó la validación, pero dice *"Estamos trabajando en ello"* cuando el reclamo está `ABIERTO`. Es el mismo límite que ya vimos en la Entrega 3: la validación por patrones frena lo que se inventa, no lo que se exagera. Queda para la matriz de pruebas de la Entrega 4.

---

## Fronteras del few-shot (devolución 2.1)

En la Entrega 2 elegimos few-shot por tres fronteras finas entre intenciones, pero el lote no tocaba ninguna, y zero-shot no falló en los 4 casos. Ahora las ponemos a prueba. Todo está en `entrega_3/`.

**El lote** ([datos/lote_fronteras.json](entrega_3/datos/lote_fronteras.json)) tiene 14 mensajes, cada uno con la intención esperada y el porqué:

| Frontera | Casos | Ejemplo |
|---|---|---|
| `AMPLIAR_RECLAMO` vs `ESTADO_RECLAMO` | 6 | *"Les vuelvo a escribir por lo de la luz del palier, sigue igual"* (estado) vs *"ahora además salió moho en la pared"* (ampliar) |
| Reintegro sin la palabra | 4 | *"Le pagué yo al plomero… ¿Cómo hacemos con esa plata?"*; y uno hipotético que es una consulta del reglamento: *"Si llamo yo a un cerrajero, ¿me lo devuelven?"* |
| Dos pedidos | 4 | *"No anda el portero eléctrico. Y ya que estoy, ¿se puede usar la parrilla?"*. También mide `otro_pedido` (devolución 2.3) |

**La comparación** ([fronteras.py](entrega_3/fronteras.py)):

- [extraccion_v3_zeroshot](entrega_3/prompts/extraccion_v3_zeroshot.txt) es el prompt v3 palabra por palabra, sin la sección de ejemplos. Un test verifica que sigan siendo iguales.
- Con `--repeticiones` corre cada caso varias veces, para ver la variación entre corridas que observamos en la Entrega 3 (caso 7 del lote del workflow).

```bash
cd entrega_3
python fronteras.py --repeticiones 3
```

**Resultado** (Groq `openai/gpt-oss-120b`, 3 repeticiones por caso y por prompt, 09/12/2026; [salidas/fronteras_20261209-094619.json](entrega_3/salidas/fronteras_20261209-094619.json)):

| Frontera | Corridas | few-shot (v3) | zero-shot |
|---|---|---|---|
| `AMPLIAR_RECLAMO` vs `ESTADO_RECLAMO` | 18 | 15 | 9 |
| Reintegro sin la palabra | 12 | 6 | 6 |
| Dos pedidos (intención) | 12 | 12 | 12 |
| **Intención, total** | **42** | **33 (79 %)** | **27 (64 %)** |
| `otro_pedido` | 42 | 42 | 41 |

- **Esta vez few-shot sí marcó la diferencia, y justo en la frontera que la justificaba.** Zero-shot falló en los 6 intentos de dos casos que few-shot resolvió bien:
  - *"el plomero puede venir el jueves"*: lo tomó como un reclamo nuevo, no como una ampliación.
  - *"sigue igual que la semana pasada"*: lo tomó como una ampliación, cuando no trae nada nuevo.

  Los ejemplos de `ESTADO_RECLAMO` y `AMPLIAR_RECLAMO` del prompt son los que enseñan esa diferencia.
- **Few-shot fue además estable:** dio la misma respuesta en las 3 corridas de cada caso. Zero-shot varió en dos casos.
- **Lo que ninguno de los dos resolvió** (es un dato para la próxima versión del prompt, no lo corregimos mirando el lote):
  - *"Se me arruinó el parquet… ¿Quién se hace cargo?"* salió `NUEVO_RECLAMO` en lugar de `SOLICITUD_REINTEGRO`. **Es el error peligroso:** baja el riesgo, y el pedido de que alguien pague el daño no llega a una persona.
  - *"Si llamo yo a un cerrajero, ¿me lo devuelven?"* salió `SOLICITUD_REINTEGRO` en lugar de una consulta. Es un error del lado seguro: lo evalúa una persona.
  - *"empeoró: ahora tampoco anda la del segundo"* salió `NUEVO_RECLAMO` en lugar de una ampliación. Lo mitiga el paso 6: si ya hay un reclamo abierto del mismo rubro en el edificio, suma el aviso en lugar de duplicarlo.
- **`otro_pedido` funcionó en 42 de 42 corridas con few-shot.**

**Conclusión:** la elección de few-shot de la Entrega 2 ahora se apoya en una falla observada de zero-shot (`AMPLIAR` vs `ESTADO`), no solo en el razonamiento. Y el caso del parquet muestra que la definición de `SOLICITUD_REINTEGRO` ("que se haga cargo de un daño") no alcanza sola.
