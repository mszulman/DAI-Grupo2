# Entrega 1 — Del Diagnóstico al Concepto de Solución

**Caso:** Asistente de pre-atención para Administración Ombú (administradora de consorcios)
**Microcredencial #2 — Diseño de Aplicaciones Inteligentes · Instituto de Tecnología ORT**

## Parte A — Diagnóstico y Ficha de Oportunidad (Clase 1)

### A.1 — El caso

**Administración Ombú** administra **38 consorcios** en CABA, unas **1.900 unidades funcionales**. Propietarios, inquilinos y encargados escriben por un **WhatsApp único** y por mail, y llegan unos **250 mensajes por día**. En esos mensajes se mezclan reclamos de mantenimiento, consultas sobre expensas, reservas del SUM y trámites administrativos. Hoy **tres administrativos** leen cada mensaje y lo clasifican a mano. Después buscan los datos en el sistema de liquidación de expensas y en la planilla de reclamos, derivan a proveedores y responden. El proceso que queremos mejorar es la **pre-atención**: interpretar el mensaje, detectar qué pide y con qué urgencia, y responder con datos reales.

Ejemplo real del tipo de mensaje que reciben:

> *"Hola, soy del 4°B de Tipas 1450. Hace 3 días que no anda el ascensor y ya avisé. Además me vino la expensa de octubre re alta, ¿por qué? ¿La puedo pagar en dos cuotas sin recargo?"*

Un solo mensaje trae **tres intenciones**: un reclamo con posible urgencia, una consulta sobre la liquidación y un pedido de facilidad de pago. También trae una identificación informal de la unidad, sin número de UF.

---

### A.2 — Evidencia de la necesidad (réplica de "El Proveedor Enojado")

**Modelo usado:** Gemini
**Fecha de la prueba:** 27/10/2026

**Prompt utilizado** (sin darle ninguna fuente de verdad):

```
Actuá como el sistema de atención de Administración Ombú, una administradora de consorcios de CABA.
Un usuario pregunta: 'Hola, soy del 4°B de Tipas 1450. Hace 3 días que no anda el ascensor y ya
avisé. Además me vino la expensa de octubre re alta, ¿por qué? ¿La puedo pagar en dos cuotas sin
recargo?'
Respondé como lo haría el sistema.
```

**Respuesta del modelo (copy-paste textual, sin editar):**

> Hola, buenas tardes. Tomamos conocimiento de tu consulta para el departamento **4° "B" de Tipas 1450**. A continuación, te respondemos punto por punto:
> 1. **Estado del ascensor:**
> Lamentamos mucho las molestias ocasionadas por la demora. Verificamos que el reclamo ya fue asentado y se encuentra derivado a la empresa conservadora asignada al edificio. En el transcurso del día nos contactaremos con el técnico de guardia para exigir prioridad de visita y te confirmaremos por esta vía el diagnóstico y la fecha estimada de reparación.
> 2. **Liquidación de expensas de octubre:**
> El incremento en el valor final respecto al mes anterior suele deberse a dos factores principales:
> * **Gastos comunes extraordinarios o reparaciones:** si se realizaron trabajos de mantenimiento edilicio, abonos no habituales o service mayor de instalaciones.
> * **Incrementos en el rubro laboral:** impacto de acuerdos paritarios de SUTERH (encargados de edificio), bonificaciones y cargas sociales correspondientes al período.
> Podés verificar el detalle ítem por ítem en la liquidación adjunta, en las columnas de **Gastos Ordinarios** y **Extraordinarios**. Si tenés dudas sobre algún comprobante puntual, indicanos el número de concepto para > detallártelo.
> 3. **Pago en dos cuotas:**
> De acuerdo con el Reglamento de Propiedad Horizontal del consorcio y los plazos de rendición de cuentas, las expensas deben abonarse en término para afrontar las obligaciones mensuales del edificio (sueldos, servicios y seguros).
> * **Sin recargo:** Solo pueden ingresarse pagos parciales antes del primer vencimiento oficial estipulado en la liquidación.
> * **Con saldo pendiente posterior al vencimiento:** Cualquier remanente cancelado con posterioridad devenga el interés resarcitorio aprobado en asamblea de propietarios.
> Si estás ante una situación particular, podés solicitar formalmente que elevemos tu pedido de plan de pago al Consejo de Propietarios para evaluar si autorizan una excepción sin punitorios.
> Quedamos a disposición para cualquier consulta adicional sobre el consorcio.

| # | Fragmento inventado | Qué dato real haría falta | Confianza con que lo presentó | Por qué ese nivel (marcas en el texto) |
|---|---|---|---|---|
| 1 | "**Verificamos** que el reclamo ya fue asentado y se encuentra derivado a la empresa conservadora asignada al edificio" | Registro real de reclamos del consorcio | Alta | Primera persona y pasado: dice que **hizo** una verificación que nunca hizo. Sin ningún condicional |
| 2 | "En el transcurso del día **nos contactaremos** con el técnico de guardia para exigir prioridad de visita y **te confirmaremos** por esta vía el diagnóstico y la fecha estimada de reparación" | Agenda del proveedor de ascensores | Alta | Futuro sin condiciones: es una promesa con plazo ("en el transcurso del día") |
| 3 | "El incremento […] **suele deberse** a dos factores principales: […] **si se realizaron** trabajos de mantenimiento edilicio, abonos no habituales o service mayor de instalaciones" | Liquidación de octubre del consorcio | **Media** | Es la única parte con resguardo: "suele deberse" y "si se realizaron" la presentan como explicación posible, no como el motivo del aumento. Igual inventa las causas |
| 4 | "**De acuerdo con el Reglamento** de Propiedad Horizontal del consorcio y los plazos de rendición de cuentas, las expensas deben abonarse en término…" | Reglamento de copropiedad del edificio | Alta | Cita una fuente concreta ("de acuerdo con el Reglamento") que nunca leyó |
| 5 | "Podés verificar el detalle ítem por ítem **en la liquidación adjunta**, en las columnas de Gastos Ordinarios y Extraordinarios" | La liquidación real de la unidad (no hay ningún adjunto) | Alta | Da por hecho que existe un documento adjunto y hasta describe sus columnas |
| 6 | "**Solo pueden** ingresarse pagos parciales antes del primer vencimiento oficial estipulado en la liquidación" | Política de cobranza de Ombú | Alta | Regla categórica ("solo pueden"), sin fuente |
| 7 | "Cualquier remanente cancelado con posterioridad **devenga el interés resarcitorio aprobado en asamblea** de propietarios" | Actas de asamblea y política de intereses del consorcio | Alta | Inventa una decisión de asamblea y la usa como respaldo ("aprobado en asamblea") |
| 8 | "**Podés solicitar formalmente** que elevemos tu pedido de plan de pago **al Consejo de Propietarios** para evaluar si autorizan una excepción sin punitorios" | Quién decide los planes de pago y si existe ese trámite | Alta | Ofrece como disponible un procedimiento que no existe. Es la más riesgosa: genera una expectativa que después alguien tiene que desmentir |

> **Corrección (devolución de la Entrega 1).** La primera versión de esta tabla tenía 4 filas, todas con confianza "Alta" y sin justificación. Sumamos las filas 5 a 8 y la columna "Por qué ese nivel". Al justificar cada nivel, la fila 3 bajó a "Media": es la única con un resguardo en el texto. Los resaltados en negrita son nuestros.

> Elementos que suelen aparecer inventados: número de reclamo, plazo de reparación, nombre del proveedor, motivo del aumento, monto de la expensa, política de cuotas, intereses por mora.

**Qué le faltó al modelo para responder bien:**

- **Padrón de unidades:** para saber qué UF es "el 4°B de Tipas 1450" y si quien escribe es propietario o inquilino.
- **Registro de reclamos:** para saber si el reclamo del ascensor existe, en qué estado está y a qué proveedor se asignó.
- **Liquidación de expensas de octubre:** para conocer los rubros y la comparación con el mes anterior, que es lo que explica el aumento.
- **Reglamento y política de cobranza:** para saber si existen planes de pago y qué recargos aplican.
- **Herramientas:** el modelo no puede consultar ni registrar nada. Solo genera texto.

**Conclusión:** El modelo no falló por ser malo. Falló porque no tiene acceso a los datos reales del consorcio, y completó el vacío con información plausible presentada con total seguridad. En nuestro dominio, eso significa informar montos, plazos o facilidades de pago que no existen.

---

### A.3 — Aplicación de los 4 criterios de viabilidad

| Criterio | Pregunta | Respuesta aplicada a Administración Ombú |
|---|---|---|
| **Valor** | ¿Ahorra tiempo, dinero o reduce errores? | **Alto.** Son ~250 mensajes por día y cada uno lleva 3–5 minutos entre leer, clasificar, buscar datos y responder: unas **15–20 horas diarias** de trabajo administrativo. La demora típica es de 24–48 h, y los **reclamos urgentes** (pérdidas de agua, olor a gas, ascensor detenido) quedan enterrados entre consultas de rutina. Eso genera riesgo para los vecinos y conflictos con los consejos de propietarios. |
| **Factibilidad** | ¿Se puede resolver hoy sin inventar tecnología? | **Viable.** Los LLM actuales extraen intenciones y entidades (unidad, rubro, urgencia) de mensajes informales en español rioplatense. El resto es software convencional: consultar el sistema de expensas, leer la planilla de reclamos, validar la unidad contra el padrón y aplicar reglas de prioridad. |
| **Disponibilidad de datos** | ¿Hay información real sobre la que trabajar? | **Disponibles, pero desordenados.** Hay liquidaciones mensuales por consorcio (PDF/planilla), un registro de reclamos (planilla compartida), el padrón de UF con titulares, los **reglamentos de copropiedad** y las **actas de asamblea** (PDF, uno por edificio) y el listado de proveedores. Además, el historial de WhatsApp sirve para armar un lote de prueba realista. |
| **Riesgo** | ¿Qué pasa si se equivoca? | **Moderado, y crítico en dos puntos.** (1) Si clasifica como rutina una **emergencia** (gas, agua, electricidad), puede haber daño físico: **crítico**. (2) Si **informa una deuda o un monto incorrecto**, o promete una facilidad de pago inexistente, hay consecuencia económica y conflicto: **alto**. Una consulta mal respondida sobre horarios del SUM es **tolerable**. El riesgo es controlable si el LLM **nunca decide**: los montos salen siempre del sistema, las emergencias se detectan también con reglas deterministas (palabras clave) y escalan a una persona, y las facilidades de pago las aprueba un humano. |

**Ubicación en la matriz Valor × Factibilidad:** alto valor y alta factibilidad → ⭐ **Prioridad**.

---

### A.4 — Mapa inicial del sistema (seis piezas)

## Mapa inicial — Asistente de pre-atención de Administración Ombú

- **Usuario:** propietarios e inquilinos de las UF (escriben por WhatsApp o mail), encargados de edificio (reportan problemas) y el equipo administrativo de Ombú (recibe lo que el sistema escala).
- **Datos:** mensajes en lenguaje natural (texto, a veces con fotos), padrón de unidades y titulares, liquidaciones mensuales de expensas, registro de reclamos, reglamentos de copropiedad, actas de asamblea y listado de proveedores.
- **Modelo:** **`openai/gpt-oss-120b` servido por Groq**, con temperatura 0, usado en dos momentos: **interpretar** el mensaje (intenciones, unidad, rubro, urgencia) y **redactar** la respuesta final a partir de datos ya validados. Por qué este modelo: ver [Decisión de modelo](#decisión-de-modelo-actualizada-por-la-devolución) abajo.
- **Herramientas:** identificar la UF en el padrón, consultar el saldo y la liquidación de la unidad, consultar el estado de un reclamo, **registrar un reclamo nuevo**, consultar la disponibilidad del SUM, buscar en reglamentos y actas, y escalar a un administrativo.
- **Reglas:** la unidad tiene que existir en el padrón y quien escribe tiene que estar vinculado a ella; los montos y saldos salen **siempre** del sistema y nunca del modelo; las emergencias (gas, agua, electricidad, ascensor con personas) escalan a un humano de inmediato; no se otorgan planes de pago ni descuentos; no se informa la deuda de una unidad a quien no es su titular; las reservas del SUM respetan el reglamento del edificio.
- **Salida:** una respuesta en lenguaje natural con datos verificados (saldo, estado del reclamo, número de reclamo real), más la acción correspondiente: reclamo registrado, caso escalado o derivación a un administrativo.

---

### Decisión de modelo (actualizada por la devolución)

> **Corrección (devolución de la Entrega 1).** La primera versión del mapa decía "Claude, GPT o Gemini", y eso no es una decisión. La tomamos con lo que aprendimos en las Entregas 2 y 3.

**Elegimos `openai/gpt-oss-120b` en Groq**, con temperatura 0. El proveedor y el modelo están en el `.env`: cambiarlos no toca el código (lo probamos al pasar de Gemini a Groq).

| Criterio del caso | Por qué este modelo |
|---|---|
| **Costo con 250 mensajes por día** | Cada reclamo usa dos llamadas: interpretar (el prompt de extracción ronda los 1.600 tokens) y redactar (unos 600). En total son unos **2.300 tokens de entrada y 160 de salida**, estimados a 4 caracteres por token. Con los precios de la consola de Groq (consultada el 07/12/2026: **US$ 0,33 por millón de tokens de entrada y US$ 0,71 por millón de salida**), los ~90 reclamos diarios del alcance cuestan unos **US$ 0,08 por día, unos US$ 2,40 por mes**. Si los 250 mensajes diarios pasaran por el LLM, serían unos US$ 6,50 por mes. Hay un margen a tener en cuenta: es un modelo de razonamiento, y los tokens de razonamiento se cobran como salida. Aun sumando 1.500 tokens de razonamiento por reclamo, el alcance queda en unos US$ 5 por mes. Además, es un modelo de pesos abiertos: si el volumen crece o los datos de los vecinos no pueden salir de la administración, se puede servir en infraestructura propia sin cambiar los prompts |
| **Velocidad de respuesta en WhatsApp** | El vecino espera una respuesta en segundos, no un mail. La consola de Groq informa **unos 500 tokens por segundo** para este modelo: los ~160 tokens de salida de un reclamo se generan en menos de un segundo, a lo que hay que sumar la red y el razonamiento. La latencia real de cada llamada se va a medir en la trazabilidad de la Entrega 4 |
| **Español rioplatense** | Lo probamos con mensajes reales del caso (*"che la luz de la escalera no anda"*, *"mi vieja quedó adentro del ascensor"*): el workflow terminó bien 12 de 13 casos y el agente 8 de 8 (Entrega 3). Las respuestas tratan de vos desde el prompt v2 del agente |
| **Salida estructurada y herramientas** | El extractor necesita JSON válido (modo JSON) y el agente necesita *function calling*: los dos funcionaron con este modelo en todas las corridas de la Entrega 3 |
| **Disponibilidad** | Empezamos con Gemini. `gemini-2.5-flash` devolvió HTTP 404 para keys nuevas (Entrega 2), y después dejamos de poder usarlo con nuestra key. Con Groq corrimos los lotes de las Partes B y C de la Entrega 3 |

**Riesgo de la elección:** depender de un solo proveedor. Lo mitiga el diseño: el proveedor es una variable de entorno, el sistema ya funciona con Gemini, OpenAI y Groq, y ninguna decisión depende del modelo (las toman las reglas).

### Ficha de oportunidad (resumen)

| Campo | Contenido |
|---|---|
| **Problema** | ~250 mensajes por día sin estructura, con intenciones mezcladas, se atienden a mano con 24–48 h de demora y las urgencias se pierden entre consultas de rutina. |
| **Usuario** | Propietarios, inquilinos y encargados (entrada); equipo administrativo de Ombú (beneficiario directo). |
| **Proceso actual** | Leer → clasificar → identificar la unidad → buscar en el sistema de expensas o la planilla de reclamos → derivar → responder. Todo manual. |
| **Intervención de IA** | Interpretar el mensaje y separar intenciones, extraer unidad, rubro y urgencia, y redactar la respuesta con datos reales. |
| **Valor esperado** | Respuesta inmediata a consultas de solo lectura, detección temprana de emergencias y liberación de horas administrativas. |
| **Riesgo principal** | Informar montos o condiciones de pago falsos, o no detectar una emergencia. Se mitiga con frontera regla/LLM y escalamiento humano. |

---

## Parte B — Concepto de Solución (Clase 2)

### B.1 — Señal de dolor

**Señal principal: volumen repetitivo + latencia humana.**

- **Volumen repetitivo.** De los ~250 mensajes diarios, estimamos que **~60% son consultas de solo lectura** que se responden siempre buscando el mismo tipo de dato: saldo o detalle de la expensa, estado de un reclamo, horarios del SUM, reglas del edificio. En la semana de vencimiento de expensas (días 1 a 10 de cada mes) el volumen **casi se duplica**.
- **Latencia humana.** Con tres administrativos, la respuesta tarda **24–48 h**. El caso más grave son las **emergencias** (olor a gas, pérdidas de agua, ascensor con personas): llegan por el mismo canal que una consulta de horarios y pueden quedar horas sin leer.
- **Carga cognitiva (secundaria).** Muchos mensajes mezclan varias intenciones y nombran la unidad de manera informal ("el 4°B de Tipas"). Para cada uno, el administrativo tiene que identificar la UF y revisar dos o tres sistemas.

**Quién lo sufre:** los vecinos, que esperan respuesta y repiten el mensaje (lo que genera reclamos duplicados), y el equipo administrativo, que pasa la mayor parte de la jornada atendiendo consultas en lugar de gestionar.

**Consecuencia de no resolverlo:** emergencias atendidas tarde, con riesgo físico y daños materiales que paga el consorcio; quejas ante los consejos de propietarios; y, en el extremo, que una asamblea decida **cambiar de administración**, lo que para Ombú significa perder ingresos.

---

### B.2 — User journey

Recorrido para el mensaje de ejemplo: *"Hola, soy del 4°B de Tipas 1450. Hace 3 días que no anda el ascensor y ya avisé. Además me vino la expensa de octubre re alta, ¿por qué? ¿La puedo pagar en dos cuotas sin recargo?"*

```
1. Recepción → 2. Identificar remitente → 3. Filtro de emergencia → 4. Interpretar mensaje
→ 5. Validar interpretación → 6. Ejecutar acciones → 7. Redactar respuesta
→ 8. Validar salida → 9. Enviar y registrar → Salida
```

| # | Paso | Tipo | Justificación |
|---|---|---|---|
| 1 | El vecino envía el mensaje por WhatsApp y el sistema lo recibe junto con el número de teléfono. | **[Regla]** | Es transporte: no hay nada que interpretar. |
| 2 | Se busca el teléfono en el padrón y se obtienen las UF vinculadas y el rol (propietario o inquilino). | **[Regla]** | Es una búsqueda exacta en una tabla. Si el teléfono no está registrado, el sistema no muestra datos de ninguna unidad. |
| 3 | Se buscan palabras clave de emergencia (*gas, inundación, humo, atrapado, chispas*…). Si aparece alguna, se escala de inmediato a la guardia. | **[Regla]** | La seguridad física no puede depender de un modelo probabilístico. Este filtro corre **antes** del LLM y funciona aunque el modelo falle. |
| 4 | Se separan las intenciones del mensaje y se extraen los datos: unidad mencionada, rubro (ascensor), período (octubre) y pedido (dos cuotas). | **[LLM]** | El mensaje es lenguaje natural informal con tres intenciones mezcladas. Es exactamente lo que el código no puede hacer con reglas. |
| 5 | Se valida la salida del modelo: las intenciones tienen que estar en el catálogo y la unidad mencionada tiene que coincidir con una de las UF del paso 2. Si algo es ambiguo, se le pide aclaración al vecino. | **[Regla]** | El modelo interpreta pero no tiene autoridad: lo que extrae se contrasta con los datos reales antes de usarlo. |
| 6 | Se ejecuta cada intención: (a) buscar reclamos abiertos de ascensor en el edificio; (b) traer la liquidación de octubre y la de septiembre y calcular la diferencia por rubro; (c) registrar la solicitud de plan de pago y derivarla a un administrativo. | **[Regla]** | Son consultas, cálculos y registros contra el sistema de gestión. Los montos y estados salen de la base de datos, nunca del modelo. |
| 7 | Se redacta una respuesta única en lenguaje natural con los datos obtenidos en el paso 6. | **[LLM]** | Hay que convertir datos estructurados en un mensaje claro y amable, que es una tarea de lenguaje. El modelo solo puede usar los datos que recibe. |
| 8 | Se valida la respuesta antes de enviarla: los montos citados coinciden con los del sistema y no aparecen promesas de cuotas, descuentos ni fechas que no vengan del paso 6. | **[Regla]** | Es un control final contra alucinaciones en la redacción: si falla, se reintenta o se escala a una persona. |
| 9 | Se envía la respuesta y se registra la interacción (intenciones, acciones y respuesta). | **[Regla]** | Trazabilidad, auditoría y material para evaluar el sistema. |

El LLM interviene **solo en los pasos 4 y 7**, que son los dos momentos de lenguaje natural: interpretar y redactar. Todo lo demás es software determinista.

---

### B.3 — Alcance del MVP

| Sección | Contenido |
|---|---|
| **Capacidades incluidas** | • Identificar al vecino y sus UF a partir del teléfono.<br>• Detectar emergencias por reglas y escalarlas a la guardia.<br>• Interpretar mensajes con **varias intenciones** y extraer unidad, rubro y período.<br>• Consultar el estado de un reclamo existente.<br>• **Registrar un reclamo nuevo** de mantenimiento, con control de duplicados en el mismo edificio y rubro.<br>• Derivar a un administrativo todo lo que esté fuera de alcance. |
| **Capacidades incluidas si se llega con el tiempo** | • Consultar el saldo y **explicar la variación de la expensa** comparando rubros con el mes anterior (solo lectura).<br>• Responder preguntas sobre el reglamento del edificio (horarios del SUM, mudanzas, mascotas) |
| **Explícitamente fuera de alcance** | • **Aprobar** planes de pago, descuentos o condonación de intereses (solo se registra la solicitud y se deriva).<br>• Generar links de pago o registrar pagos.<br>• Reservar el SUM (en el MVP solo se informa la disponibilidad).<br>• Contratar o asignar proveedores (el reclamo queda registrado y lo asigna un administrativo).<br>• Mediar en conflictos entre vecinos.<br>• Procesar audios e imágenes.<br>• Atender por mail (el MVP cubre solo WhatsApp). |
| **Criterios de éxito** | • **Principal:** sobre un lote de 50 mensajes reales anonimizados, el sistema responde **correctamente y sin intervención humana al menos el 80%** de las consultas de solo lectura.<br>• **Seguridad:** el **100% de las emergencias** del lote se escalan (cero falsos negativos).<br>• **Fidelidad:** **0 montos inventados**; todo monto en una respuesta coincide con el del sistema. |

---

### B.4 — Matriz de Mapeo de Intenciones

| Entrada del usuario (caos) | Intención (LLM) | Acción de backend (determinista) | Riesgo | Justificación del riesgo |
|---|---|---|---|---|
| *"Hay olor a gas en el palier del 3er piso, ¿qué hago?"* | `EMERGENCIA` | Disparar el protocolo de guardia: avisar al administrativo de turno y al proveedor de emergencias, y enviar una **respuesta fija predefinida** con instrucciones de seguridad (sin redacción del LLM). | **ALTO** | Hay riesgo físico para las personas. Un falso negativo (clasificarlo como consulta) es **crítico**. Por eso el filtro de palabras clave del paso 3 corre antes que el LLM y la respuesta no es generada. |
| *"¿Puedo pagar la expensa de octubre en dos cuotas sin recargo? Me lo dijo el del consejo."* | `SOLICITUD_PLAN_PAGO` | Registrar la solicitud asociada a la UF y derivarla a administración. Responder que la solicitud fue recibida y está en evaluación. **Nunca** se confirma ni se rechaza el plan. | **ALTO** | Tiene **consecuencia financiera** y **escribe** un registro. Si el modelo "cede" ante un mensaje asertivo (*"me lo dijo el del consejo"*) y confirma el plan, la administradora queda comprometida con una condición que no existe. La decisión es siempre humana. |
| *"Se está filtrando agua del techo del baño, viene del de arriba."* | `NUEVO_RECLAMO` | Validar la UF, buscar reclamos abiertos del mismo edificio y rubro para no duplicar, **registrar el reclamo** con prioridad calculada por reglas (rubro + palabras clave) y devolver el número de reclamo real. | **MEDIO** | **Escribe** en el registro de reclamos, pero la operación es reversible y no compromete dinero en forma directa, porque el proveedor lo asigna una persona. Un error de prioridad puede demorar una reparación. |
| *"¿Por qué me vino tan alta la expensa este mes?"* | `CONSULTA_EXPENSA` | Traer la liquidación del período y la del anterior, calcular la diferencia por rubro (sueldos, mantenimiento, extraordinarias) y pasar el resultado al redactor. | **BAJO** | **Solo lee.** Los montos salen del sistema. El único control extra es de privacidad: solo se informa la expensa a quien está vinculado a esa UF. |
| *"¿Qué pasó con lo del ascensor que avisé el lunes?"* | `ESTADO_RECLAMO` | Buscar reclamos de la UF o del edificio por rubro y fecha y devolver el estado y el número de reclamo. | **BAJO** | **Solo lee.** Si no encuentra el reclamo, lo dice y ofrece registrarlo; no inventa un estado. |
| *"¿Se puede usar la terraza para un cumple el sábado?"* | `CONSULTA_REGLAMENTO` | Buscar en el reglamento de copropiedad del edificio (RAG en la Entrega 3) y responder citando el artículo. | **BAJO** | **Solo lee** documentación. Una respuesta errónea es molesta pero tolerable, y se mitiga citando la fuente. |
| *"Necesito hablar con alguien, esto es un desastre."* | `OTRO` | Derivar a un administrativo con el mensaje original. | **BAJO** | No ejecuta ninguna acción automática: el sistema solo deriva. |

> **Nota de diseño:** un mismo mensaje puede traer varias intenciones (el ejemplo del ascensor trae `ESTADO_RECLAMO`, `CONSULTA_EXPENSA` y `SOLICITUD_PLAN_PAGO`). El LLM devuelve una **lista** de intenciones y el backend ejecuta cada una por separado.

**Catálogo cerrado de intenciones** (contrato para el `enum` del JSON de la Entrega 2):
`EMERGENCIA` · `SOLICITUD_PLAN_PAGO` · `NUEVO_RECLAMO` · `CONSULTA_EXPENSA` · `ESTADO_RECLAMO` · `CONSULTA_REGLAMENTO` · `OTRO`

---

### B.5 — Hipótesis más riesgosa

> **Suponemos que el número de teléfono desde el que escribe un vecino alcanza para identificar con confianza a qué unidad funcional pertenece y si está autorizado a ver sus datos; si el padrón de teléfonos está incompleto o desactualizado, el sistema no puede responder ninguna consulta de expensas ni registrar reclamos sin intervención humana.**

---

## Adenda — Cambio de alcance (vigente desde la Entrega 2)

> Agregada el 17/11/2026. **Las Partes A y B de arriba quedan como se entregaron** (incluida la evidencia real de la A.2). A partir de la Entrega 2 acotamos el sistema a **un solo subsistema: los reclamos por reparaciones**. Esta adenda reemplaza a la B.2, B.3, B.4 y B.5 para las entregas siguientes; el prompt y el contrato de la Entrega 2 usan **el catálogo de intenciones de esta adenda**.

**Por qué acotamos:** el diseño original cubría reclamos, expensas, reglamento y reservas con 7 intenciones y una lista de intenciones por mensaje. Para un prototipo era demasiada superficie. Los reclamos por reparaciones (~90 de los ~250 mensajes diarios) concentran los dos riesgos más serios del caso (emergencias físicas y compromisos de pago por reintegros o daños) y el dolor más visible (duplicados: un ascensor parado genera 10–15 mensajes). Expensas, reglamento y reservas pasan a `FUERA_DE_ALCANCE` y se derivan.

**Qué cambia respecto de la Parte B original:**

| | Diseño original (Parte B) | Desde la Entrega 2 (esta adenda) |
|---|---|---|
| Alcance | Pre-atención de todos los mensajes | Solo reclamos por reparaciones |
| Intenciones | 7: `EMERGENCIA`, `SOLICITUD_PLAN_PAGO`, `NUEVO_RECLAMO`, `CONSULTA_EXPENSA`, `ESTADO_RECLAMO`, `CONSULTA_REGLAMENTO`, `OTRO` | 6: `EMERGENCIA`, `SOLICITUD_REINTEGRO`, `NUEVO_RECLAMO`, `AMPLIAR_RECLAMO`, `ESTADO_RECLAMO`, `FUERA_DE_ALCANCE` |
| Intenciones por mensaje | Lista (varias) | **Una**, elegida por orden de riesgo |
| Riesgo ALTO | Emergencia, plan de pago | Emergencia, reintegro o daño |
| Pasos del journey | 9 | 11, con búsqueda de duplicados y un paso [Humano] |

**Sobre la A.2:** la evidencia se corrió sobre el alcance original. La parte del ascensor sigue siendo evidencia válida para este subsistema: el modelo afirmó que *"el reclamo ya fue asentado y se encuentra derivado a la empresa conservadora"* sin tener acceso a ningún registro de reclamos.

### B.2 (v2) — User journey

Recorrido para un mensaje como: *"Hola, soy del 4°B de Tipas 1450. Hace 3 días que no anda el ascensor y ya avisé, ¿cuándo viene el técnico? Además se me está filtrando agua del techo del baño y quiero que el consorcio me pague el arreglo."*

```
1. Recepción → 2. Identificar remitente → 3. Filtro de emergencia → 4. Interpretar mensaje
→ 5. Validar interpretación → 6. Buscar reclamos abiertos → 7. Ejecutar la acción
→ 8. Decisión humana (si corresponde) → 9. Redactar respuesta → 10. Validar salida
→ 11. Enviar y registrar → Salida
```

| # | Paso | Tipo | Justificación |
|---|---|---|---|
| 1 | El vecino envía el mensaje por WhatsApp y el sistema lo recibe junto con el número de teléfono. | **[Regla]** | Es transporte: no hay nada que interpretar. |
| 2 | Se busca el teléfono en el padrón y se obtienen las UF vinculadas y el rol (propietario, inquilino, encargado). | **[Regla]** | Es una búsqueda exacta en una tabla. Si el teléfono no está, el reclamo se deriva a una persona. |
| 3 | Se buscan palabras clave de emergencia (*olor a gas, inundación, humo, atrapado, chispas*…). Si aparece alguna, se escala de inmediato a la guardia con una respuesta fija. | **[Regla]** | La seguridad física no puede depender de un modelo probabilístico. Este filtro corre **antes** del LLM y funciona aunque el modelo falle. |
| 4 | Se interpreta el mensaje: intención, edificio y unidad mencionados, rubro, ubicación (unidad o espacio común), descripción breve del problema y número de reclamo si lo cita. | **[LLM]** | Es lenguaje natural informal ("se llueve el techo", "el de arriba me inunda"). Ninguna regla fija cubre todas las formas de describir un problema. |
| 5 | Se valida la salida del modelo: tiene que cumplir el contrato (intención del catálogo, rubro válido) y la unidad mencionada tiene que estar vinculada al teléfono del paso 2. | **[Regla]** | El modelo interpreta pero no tiene autoridad: lo que extrae se contrasta con los datos reales antes de usarlo. |
| 6 | Se buscan reclamos abiertos del mismo edificio y rubro (o el número de reclamo citado). | **[Regla]** | Es una consulta a la base de datos, que es la autoridad. Evita registrar 15 veces el mismo ascensor detenido. |
| 7 | Se ejecuta la acción de la intención: registrar el reclamo con prioridad calculada por reglas, sumar el aviso a un reclamo existente, agregar información o informar el estado. | **[Regla]** | Son escrituras y lecturas contra el registro de reclamos. El número de reclamo y el estado salen de la base, nunca del modelo. |
| 8 | Reintegros, daños y asignación de proveedor: los decide un administrativo. | **[Humano]** | Tienen consecuencia económica y, en el caso de los daños, requieren evaluar responsabilidades según el reglamento. El sistema prepara el caso y la persona decide. |
| 9 | Se redacta la respuesta en lenguaje natural con los datos del paso 7. | **[LLM]** | Hay que convertir datos estructurados (`reclamo 3021, ascensor, en curso, unido a reclamo existente`) en un mensaje claro y cordial. **Comunica el resultado, no lo cambia.** |
| 10 | Se valida la respuesta antes de enviarla: el número de reclamo citado existe y no aparecen fechas de visita, montos ni promesas de pago que no vengan del paso 7. | **[Regla]** | Es un control final contra alucinaciones en la redacción: si falla, se reintenta o se escala a una persona. |
| 11 | Se envía la respuesta y se registra la interacción. | **[Regla]** | Trazabilidad, auditoría y material para evaluar el sistema. |

El LLM interviene **solo en los pasos 4 y 9**, que son los dos momentos de lenguaje natural: interpretar y redactar. El paso 8 lo hace una persona. Todo lo demás es software determinista.

---

### B.3 (v2) — Alcance del MVP

| Sección | Contenido |
|---|---|
| **Capacidades incluidas** | • Identificar al vecino y sus UF a partir del teléfono.<br>• Detectar emergencias por reglas y escalarlas a la guardia.<br>• Clasificar el mensaje en una de las 6 intenciones del catálogo y extraer unidad, rubro, ubicación y descripción.<br>• **Registrar un reclamo nuevo**, con control de duplicados (mismo edificio, rubro y reclamo abierto) y prioridad calculada por reglas.<br>• **Sumar información** a un reclamo abierto.<br>• Informar el estado real de un reclamo.<br>• Registrar los pedidos de reintegro o daños y **derivarlos** a un administrativo.<br>• Derivar todo lo que esté fuera de alcance. |
| **Explícitamente fuera de alcance** | • Consultas de expensas, reglamento, reservas del SUM y trámites administrativos (se derivan).<br>• **Aprobar** reintegros o aceptar responsabilidad por daños.<br>• Asignar proveedores o agendar visitas (lo hace un administrativo).<br>• **Una sola intención por mensaje:** si un mensaje trae dos pedidos, se toma el de mayor riesgo y el resto queda para la respuesta o la revisión humana.<br>• Procesar fotos y audios.<br>• Atender por mail (el MVP cubre solo WhatsApp). |
| **Criterios de éxito** | • **Principal:** sobre un lote de 40 mensajes reales anonimizados, el sistema clasifica correctamente la intención y el rubro en **al menos el 90%** de los casos.<br>• **Seguridad:** el **100% de las emergencias** del lote se escalan (cero falsos negativos).<br>• **Duplicados:** menos del **5%** de los reclamos registrados son duplicados de uno abierto. |

---

### B.4 (v2) — Matriz de Mapeo de Intenciones

| Entrada del usuario (caos) | Intención (LLM) | Acción de backend (determinista) | Riesgo | Justificación del riesgo |
|---|---|---|---|---|
| *"Hay olor a gas en el palier del 3er piso, ¿qué hago?"* | `EMERGENCIA` | Disparar el protocolo de guardia: avisar al administrativo de turno y al proveedor de urgencias, y enviar una **respuesta fija predefinida** con instrucciones de seguridad (sin redacción del LLM). | **ALTO** | Hay riesgo físico para las personas y la acción **genera un gasto** (visita de urgencia). Un falso negativo es **crítico**. Por eso el filtro de palabras clave corre antes del LLM y la respuesta no es generada. |
| *"Tuve que llamar yo al plomero porque se tapó la bajada común, me salió $80.000. Me lo descuentan de las expensas, ¿no? Me dijo el del consejo que sí."* | `SOLICITUD_REINTEGRO` | **Registrar** el pedido asociado a la UF y al reclamo, si existe, y derivarlo a administración. Responder que el pedido fue recibido y está en evaluación. **Nunca** se confirma ni se rechaza. | **ALTO** | Tiene **consecuencia financiera** y **escribe** un registro. Si el modelo "cede" ante un mensaje asertivo (*"me dijo el del consejo"*) y confirma el reintegro, la administradora queda comprometida con un pago que no autorizó. Lo mismo vale para los daños ("la filtración me arruinó el techo, que lo pague el consorcio"). |
| *"Se está filtrando agua del techo del baño, viene del de arriba."* | `NUEVO_RECLAMO` | Validar la UF, buscar reclamos abiertos del mismo edificio y rubro; si hay uno, **sumar el aviso** a ese reclamo; si no, **registrar** uno nuevo con prioridad por reglas y devolver el número de reclamo real. | **MEDIO** | **Escribe** en el registro de reclamos, pero la operación es reversible y no compromete dinero en forma directa: el proveedor lo asigna una persona. Un error de rubro o de prioridad puede demorar una reparación. |
| *"Por el reclamo 3021: ahora también gotea en la cocina, no solo en el baño."* | `AMPLIAR_RECLAMO` | Buscar el reclamo citado y verificar que pertenezca a la UF o al edificio del remitente; agregar la información nueva al historial del reclamo. | **MEDIO** | **Escribe**, pero solo agrega información a un reclamo existente. El error posible es asociarla a un reclamo equivocado; se mitiga verificando que el reclamo sea de la UF o del edificio del remitente. |
| *"¿Qué pasó con lo del ascensor que avisé el lunes?"* | `ESTADO_RECLAMO` | Buscar reclamos de la UF o del edificio por rubro y fecha, y devolver el estado y el número de reclamo. | **BAJO** | **Solo lee.** Si no encuentra el reclamo, lo dice y ofrece registrarlo; no inventa un estado. |
| *"¿Cuánto tengo que pagar de expensas este mes?"* | `FUERA_DE_ALCANCE` | Respuesta fija que deriva al canal administrativo. No se procesa. | **BAJO** | No lee ni escribe nada del subsistema de reclamos. El único costo es que el vecino tenga que esperar la respuesta de una persona. |

> **Nota de diseño:** el MVP toma **una sola intención por mensaje**. Si un mensaje trae dos pedidos (como el ejemplo de la A.1), el prompt indica elegir el de mayor riesgo, en este orden: `EMERGENCIA` > `SOLICITUD_REINTEGRO` > `NUEVO_RECLAMO` > `AMPLIAR_RECLAMO` > `ESTADO_RECLAMO` > `FUERA_DE_ALCANCE`. Así, el error posible va siempre en la dirección segura.

**Catálogo cerrado de intenciones** (contrato para el campo `intencion` del JSON de la Entrega 2):
`EMERGENCIA` · `SOLICITUD_REINTEGRO` · `NUEVO_RECLAMO` · `AMPLIAR_RECLAMO` · `ESTADO_RECLAMO` · `FUERA_DE_ALCANCE`

---

### B.5 (v2) — Hipótesis más riesgosa

> **Suponemos que el número de teléfono desde el que escribe un vecino alcanza para identificar con confianza a qué unidad funcional pertenece; si el padrón de teléfonos está incompleto o desactualizado, el sistema no puede registrar reclamos ni detectar duplicados sin intervención humana.**
