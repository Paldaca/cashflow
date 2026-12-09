# Especificación: Sincronización, Histórico y Consulta de Tasas de Cambio BCV (`002-tasas-cambio-bcv`)

## 1. Resumen y Problema que Resuelve
En Venezuela las operaciones en bolívares requieren convertirse y contrastarse contra el tipo de cambio oficial diario publicado por el Banco Central de Venezuela (BCV) en dólares (`USD`) y euros (`EUR`), además de mostrarse referencialmente la cotización paralela en el resumen financiero.

Esta funcionalidad automatiza la obtención de tasas oficiales desde el portal del BCV (con respaldo automático ante caídas o problemas de conectividad hacia una fuente secundaria), conserva un histórico diario persistente en base de datos para consultar tasas de fechas pasadas al registrar o auditar movimientos, ofrece un endpoint JSON para autocompletar la tasa según la fecha elegida en formularios y provee un comando programable para sincronización periódica.

---

## 2. Usuarios y Actores
- **Usuarios operativos (`Editor` / `Viewer`):** Consumen las tasas del día en el resumen financiero y obtienen automáticamente la tasa histórica o vigente al seleccionar fecha y moneda en formularios de cuentas, transacciones y valuaciones.
- **Planificador de tareas (Cron / Scheduled Task):** Ejecuta periódicamente la sincronización de tasas del día (`manage.py bcv`).
- **Superadministrador (`is_superuser`):** Consulta, registra o corrige manualmente tasas históricas desde el panel de superadministración (documentado en detalle en `009-panel-superadmin`).

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Extraer las tasas oficiales `USD` y `EUR` junto con su `Fecha Valor` desde `bcv.org.ve`, normalizando formatos numéricos venezolanos o anglosajones a 4 decimales.
- Conmutar automáticamente a `ve.dolarapi.com` (fuente `oficial`) cuando el portal del BCV falle o no responda.
- Persistir de manera idempotente el histórico de tasas oficiales por `(fecha valor, fuente, moneda)` evitando duplicados.
- Cachear temporalmente las consultas de tasas oficiales y paralelas para no golpear servicios externos en cada carga de página.
- Exponer una API HTTP de solo lectura (`/bcv/rates/`) para consultar la tasa de una fecha/moneda específica o el resumen de tasas vigentes.
- Proveer un comando CLI de sincronización con soporte opcional de ventana horaria estricta (`09:00` y `15:00` por defecto).

### No-Objetivos
- Persistir en base de datos el histórico de tasas del mercado paralelo (las tasas paralelas solo se consultan y cachean en memoria para visualización en el dashboard).
- Interpolar o retroceder automáticamente al día hábil anterior cuando se consulta por API una fecha histórica (ej. fin de semana o feriado) sin registro propio en la tabla histórica.
- Administrar manualmente tasas desde la interfaz de organizaciones regulares (esa capacidad es exclusiva de `/superadmin/tasas-bcv/`).

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Consulta de tasa histórica o del día por fecha y moneda
Como usuario que registra una transacción o consulta tasas, quiero obtener la tasa oficial aplicable a una fecha y moneda (`USD` o `EUR`) para que los montos equivalentes se calculen con precisión.

- **CA-1.1 (Consulta por fecha existente en histórico):**
  - **Given** que existe en el histórico una tasa registrada para una fecha dada y moneda (`USD` por defecto, o `EUR`),
  - **When** se realiza `GET /bcv/rates/?date=YYYY-MM-DD&currency=USD`,
  - **Then** el sistema responde HTTP `200` con JSON `{"ok": true, "rate": <float>, "currency": "USD", "date": "YYYY-MM-DD"}` sin depender de conexión externa.
- **CA-1.2 (Prioridad de fuente oficial BCV sobre DolarAPI):**
  - **Given** que para una misma fecha y moneda existen registros tanto de la fuente `bcv` como de la fuente `dolarapi`,
  - **When** el sistema resuelve la tasa aplicable para esa fecha,
  - **Then** devuelve prioritariamente la tasa cuya fuente es `bcv`.
- **CA-1.3 (Fecha pasada sin tasa registrada):**
  - **Given** una fecha distinta a hoy para la cual no existe registro en el histórico en la moneda solicitada,
  - **When** se consulta `GET /bcv/rates/?date=YYYY-MM-DD&currency=USD`,
  - **Then** el sistema no realiza scraping externo y responde HTTP `404` con `{"ok": false, "error": "No hay tasa para la fecha solicitada."}`.
- **CA-1.4 (Fecha actual sin registro previo en histórico):**
  - **Given** que aún no hay tasa almacenada para la fecha local de hoy,
  - **When** se solicita la tasa para la fecha de hoy,
  - **Then** el sistema fuerza la obtención en vivo de tasas vigentes, almacena el resultado y devuelve la tasa de la moneda solicitada.

### HU-2: Consulta consolidada de tasas vigentes para el tablero
Como usuario que abre el resumen financiero, quiero visualizar las tasas oficiales BCV (`USD` y `EUR`) junto con las referencias paralelas vigentes.

- **CA-2.1 (Resumen de tasas sin parámetro `date`):**
  - **Given** que las fuentes externas (o sus cachés vigentes) responden correctamente,
  - **When** se realiza `GET /bcv/rates/` sin parámetro `date`,
  - **Then** el sistema responde HTTP `200` con `{"ok": true, "rates": {"usd_bcv": ..., "usd_paralelo": ..., "eur_bcv": ..., "eur_paralelo": ..., "rate_date": ..., "source": ...}}`.
- **CA-2.2 (Conmutación automática a fuente secundaria ante fallo del BCV):**
  - **Given** que `bcv.org.ve` no está disponible, supera su tiempo de espera o su HTML no contiene tasas extraíbles,
  - **When** el servicio refresca las tasas oficiales,
  - **Then** consulta automáticamente `ve.dolarapi.com` (`fuente == "oficial"`), persiste las tasas bajo `source="dolarapi"` con la fecha local del día y las entrega al consumidor.

### HU-3: Sincronización programada por línea de comandos
Como operador de infraestructura, quiero ejecutar un comando de sincronización automática que respete ventanas horarias y registre su resultado en un log dedicado.

- **CA-3.1 (Sincronización inmediata por CLI):**
  - **Given** conectividad con la fuente primaria o de respaldo,
  - **When** se ejecuta `python manage.py bcv`,
  - **Then** fuerza el refresco de tasas ignorando caché previa, actualiza o crea de forma idempotente los registros `USD` y `EUR` en el histórico y escribe el resumen con duración en `logs/cron_bcv.log` y salida estándar.
- **CA-3.2 (Omisión fuera de ventana horaria con `--strict-window`):**
  - **Given** que la hora local actual no pertenece al conjunto `--window-hours` (por defecto `09,15`),
  - **When** se ejecuta `python manage.py bcv --strict-window`,
  - **Then** el comando omite la llamada externa, registra un aviso de ejecución saltada y finaliza con código `0`.
- **CA-3.3 (Validación de argumentos y errores de sincronización en CLI):**
  - **Given** un valor inválido en `--window-hours` (fuera de `0..23` o vacío) o un fallo simultáneo de BCV y DolarAPI,
  - **When** se ejecuta `python manage.py bcv`,
  - **Then** registra la traza en `cashflow.cron.bcv` y aborta con `CommandError` (código de salida distinto de cero).

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** El parser numérico debe aceptar indistintamente separadores decimales y de miles en formato venezolano (`1.234,5678`, `557,9741`) e inglés (`1,234.5678`, `557.9741`), cuantizando a 4 decimales (`0.0001`).
- **RF-02:** El parser de fecha del BCV debe interpretar meses en español (incluyendo `"septiembre"` y `"setiembre"`, con o sin tildes) tras `"Fecha Valor:"` y caer a la fecha local actual si el formato cambia o no aparece.
- **RF-03:** El endpoint `/bcv/rates/` solo debe aceptar peticiones `GET` (rechazando otros verbos HTTP con `405`).
- **RF-04:** Cuando el módulo de organizaciones consulta `get_bcv_rate()` y no hay tasa disponible ni conectividad, debe registrar `bcv.tasa.error` y retornar `1.0` como valor de contingencia para no romper el renderizado de formularios.

### Requisitos No Funcionales
- **RNF-01 (Timeouts HTTP):** `30` segundos para `bcv.org.ve` y `20` segundos por petición para `ve.dolarapi.com`.
- **RNF-02 (Caché):** TTL de `3600` segundos (1 hora) para tasas oficiales (`bcv_latest_rates`) y `1800` segundos (30 minutos) para tasas paralelas (`dolarapi_parallel_rates`).
- **RNF-03 (Verificación TLS):** `scrape_bcv_rates` verifica certificados SSL usando el bundle `certifi` por defecto, permitiendo desactivar la verificación únicamente si `BCV_SSL_VERIFY` se define explícitamente en `0`, `false` o `no`.
- **RNF-04 (Idempotencia):** Múltiples sincronizaciones para la misma `(rate_date, source, currency)` actualizan la fila existente sin duplicar registros.

---

## 6. Casos Límite
- **Fines de semana y días bancarios con `Fecha Valor` adelantada:** El viernes por la tarde o durante el fin de semana, `bcv.org.ve` publica como `Fecha Valor` el siguiente día hábil (ej. lunes). `_store_rates` guarda la fila con `rate_date = lunes`; si el usuario consulta hoy (sábado/domingo), `get_rate_for_date(hoy)` no halla fila para hoy en BD, dispara `get_bcv_rates_cached(force_refresh=True)` en cada llamada y devuelve la tasa recién descargada en memoria.
- **Parámetro `date` con formato inválido en `/bcv/rates/`:** Si se envía `?date=texto-invalido`, `datetime.strptime` lanza `ValueError`, que es capturado por el `except Exception` general devolviendo HTTP `502` (en lugar de `400`).
- **Caída exclusiva de `ve.dolarapi.com` estando operativo `bcv.org.ve`:** En `GET /bcv/rates/` sin parámetro `date` (y en `home_organizacion`), `as_dashboard_rates()` invoca `get_dolarapi_parallel_rates_cached()` sin `try/except`; si DolarAPI falla, toda la llamada `as_dashboard_rates()` lanza excepción (`502` en la API; en `home_organizacion` se captura dejando el bloque de tasas vacío).
- **Moneda no existente enviada en `?currency=XYZ`:** Devuelve `404` (`"No hay tasa para la fecha solicitada."`).

---

## 7. Observaciones sobre Comportamientos Actuales
1. **Endpoint `/bcv/rates/` público sin `@login_required`:** Cualquier cliente sin sesión puede invocar `/bcv/rates/`; si pide la fecha actual y no existe fila con `rate_date == hoy` (por ejemplo en fin de semana cuando el BCV publica fecha valor del lunes), cada petición dispara `get_bcv_rates_cached(force_refresh=True)` realizando scraping externo en vivo.
2. **Acoplamiento de tasas paralelas en `as_dashboard_rates()`:** Un fallo en la consulta de tasas paralelas a `ve.dolarapi.com` hace fallar `as_dashboard_rates()` completo aunque las tasas oficiales del BCV ya estén en caché.
3. **Código `502` ante error de validación del cliente en `date`:** Errores de formato en `request.GET['date']` devuelven `502 Bad Gateway` en vez de `400 Bad Request`.
4. **Archivo vacío `BCV/utils.py`:** Existe en el repositorio con 0 bytes y sin referencias.
5. **Scripts de cron heredados de Namecheap:** `scripts/run_cron_bcv.sh` y `logs/CRON.md` contienen rutas del antiguo hosting Namecheap (`/home/ssapmcco/...`), mientras que `Dockerfile` y `docker-compose.yml` no declaran un servicio o tarea cron para Coolify.
6. **Sincronización bajo demanda en lugar de cron diario activo:** Actualmente en producción (Coolify) no está programada la ejecución diaria automática de `manage.py bcv`; las tasas BCV se descargan y persisten en `ExchangeRateHistory` bajo demanda cuando un usuario accede al sistema (vía `get_bcv_rates_cached` / `get_rate_for_date`), quedando la programación periódica diferida para una corrección futura.

---

## 8. Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna (aclarado por el usuario el 2026-12-09: actualmente no se programa ejecución diaria en Coolify; las tasas se graban al acceder un usuario y se corregirá luego).
