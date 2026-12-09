# Plan Técnico (Estado Actual): Sincronización, Histórico y Consulta de Tasas de Cambio BCV (`002-tasas-cambio-bcv`)

## 1. Enfoque Técnico y Arquitectura
La funcionalidad está encapsulada en la aplicación `BCV/` siguiendo una arquitectura de capa de servicio ligera:
- **Persistencia histórica (`ExchangeRateHistory`):** Tabla relacional con clave única compuesta `(rate_date, source, currency)` y precisión decimal `DECIMAL(20, 8)`.
- **Servicio de extracción, fallback y caché (`BCV/services/bcv_scrapper.py`):** Utiliza `requests` + `certifi` y expresiones regulares de la librería estándar (`re`, `html`) para limpiar HTML y extraer tasas sin requerir `BeautifulSoup` ni `lxml`. Usa `django.core.cache` (por defecto `LocMemCache` en memoria de proceso) con dos claves independientes (`bcv_latest_rates` y `dolarapi_parallel_rates`).
- **Superficies de exposición:**
  1. API JSON de solo lectura (`GET /bcv/rates/`) consumida por el frontend al cambiar fechas/monedas en modales de transacciones y cuentas.
  2. Funciones Python internas (`get_rate_for_date`, `as_dashboard_rates`, `get_bcv_currency_rate`) consumidas directamente por `organizations/views.py` y `superadmin_panel/views.py`.
  3. Comando de administración Django (`python manage.py bcv`) con logger dedicado `cashflow.cron.bcv`.

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol en la feature |
|------|-------------------|
| `BCV/models.py` | Modelo `ExchangeRateHistory` con fuentes `bcv` y `dolarapi`, monedas `USD` y `EUR`. |
| `BCV/migrations/0001_initial.py` | Migración inicial de `ExchangeRateHistory`. |
| `BCV/services/bcv_scrapper.py` | Scraping de `bcv.org.ve`, fallback oficial y consulta paralela a `ve.dolarapi.com`, normalización numérica/fechas, caché y lectura/escritura histórica. |
| `BCV/views.py` | Vista `@require_GET` `rates_api`. |
| `BCV/urls.py` | Ruta `/bcv/rates/` (`name='bcv_rates_api'`). |
| `BCV/management/commands/bcv.py` | Comando `manage.py bcv` con opciones `--window-hours` y `--strict-window`. |
| `BCV/admin.py` | Registro de `ExchangeRateHistoryAdmin` en `/admin/`. |
| `BCV/utils.py` | Archivo vacío (0 bytes, sin uso actual). |
| `BCV/tests.py` | Tests de integración de histórico, prioridad de fuentes y uso en transacciones. |
| `organizations/views.py` | Helper `get_bcv_rate(target_date=None)` (líneas 233-257) con fallback a `1.0` y evento `bcv.tasa.error`. |
| `CashFlow/settings.py` | Handler `cron_bcv_file` (`logs/cron_bcv.log`) y logger `cashflow.cron.bcv`. |
| `scripts/run_cron_bcv.sh`, `logs/CRON.md` | Artefactos legacy del cron en Namecheap (pendientes de limpieza post-SDD según Sección 11.1 de `constitution.md`). |

---

## 3. Modelo de Datos y Contratos

### Esquema de Base de Datos (`BCV_exchangeratehistory`)
- `id`: `BigAutoField` (PK).
- `rate_date`: `DateField` ("Fecha valor").
- `source`: `CharField(max_length=20, choices=[('bcv', 'BCV'), ('dolarapi', 'DolarAPI')], default='bcv')`.
- `currency`: `CharField(max_length=3, choices=[('USD', 'Dolar'), ('EUR', 'Euro')])`.
- `rate`: `DecimalField(max_digits=20, decimal_places=8)`.
- `fetched_at`: `DateTimeField(auto_now=True)`.
- `raw_label`: `CharField(max_length=120, blank=True)`.
- Restricciones y orden: `unique_together = ('rate_date', 'source', 'currency')`, `ordering = ('-rate_date', 'currency')`.

### Contrato HTTP (`GET /bcv/rates/`)
1. **Con `?date=YYYY-MM-DD` (`&currency=USD|EUR`, default `USD`):**
   - `200 OK`: `{"ok": true, "rate": 557.9741, "currency": "USD", "date": "2026-06-02"}`
   - `404 Not Found`: `{"ok": false, "error": "No hay tasa para la fecha solicitada."}`
   - `502 Bad Gateway`: `{"ok": false, "error": "<mensaje de excepción>"}`
2. **Sin `date`:**
   - `200 OK`:
     ```json
     {
       "ok": true,
       "rates": {
         "usd_bcv": {"promedio": 557.9741, "fuente": "BCV"},
         "usd_paralelo": {"promedio": 600.0, "fuente": "paralelo"},
         "eur_bcv": {"promedio": 605.1234, "fuente": "BCV"},
         "eur_paralelo": {"promedio": 650.0, "fuente": "paralelo"},
         "rate_date": "2026-06-02",
         "source": "bcv"
       }
     }
     ```

### Contrato CLI (`python manage.py bcv`)
- Argumentos:
  - `--window-hours`: cadena CSV de horas 0–23 (default `"09,15"`).
  - `--strict-window`: flag booleano que omite ejecución fuera de `--window-hours`.

### Logs y Eventos
- Logger `cashflow.cron.bcv` → `logs/cron_bcv.log` (inicio, omisión por ventana, éxito con duración en segundos o traza de excepción).
- Evento estructurado `bcv.tasa.error` vía `debug_event` desde `organizations/views.py::get_bcv_rate`.

---

## 4. Dependencias Internas y Externas
- **Internas:**
  - `CashFlow.settings` (zona horaria `America/Caracas` crucial para `timezone.localdate()` y `--strict-window`, y configuración de `LOGGING`).
  - Consumida por `organizations` (creación de cuentas, transacciones, valuaciones, dashboard) y `superadmin_panel` (wizard de organizaciones y gestión manual de tasas BCV).
  - Excluida de redirección al shell en `paldaca_embed` (`/bcv/` en `DEFAULT_EXCLUDED_PREFIXES`).
- **Externas:**
  - `requests==2.34.2`, `urllib3==2.7.0`, `certifi==2026.5.20`.
  - Servicios remotos: `https://www.bcv.org.ve/` y `https://ve.dolarapi.com/v1/{dolares,euros}`.

---

## 5. Decisiones Clave Inferidas
1. **Scraping con regex sobre texto limpio en lugar de selectores DOM rígidos:** El portal del BCV ha sufrido cambios menores de estructura HTML e incidencias de certificados SSL; limpiar etiquetas y buscar patrones textuales (`Fecha Valor:`, `\bUSD\b`, `\bEUR\b`) más la válvula `BCV_SSL_VERIFY` y el fallback a DolarAPI reducen roturas operativas.
2. **Separación entre precisión de tasa (`4`/`8` decimales) y precisión de montos (`2` decimales):** El BCV publica tasas con múltiples decimales (`0.0001` en el parser y `decimal_places=8` en BD), evitando errores de redondeo acumulados al convertir importes grandes en bolívares.
3. **Bandera `--strict-window` dentro del propio comando Django:** Permite protección adicional frente a ejecuciones duplicadas o disparos en zona horaria distinta a la esperada.

---

## 6. Riesgos y Deuda Técnica (Informativo)
- `LocMemCache` por defecto en Django implica que cada uno de los 3 workers de Gunicorn mantiene su propia caché en memoria independiente.
- En días no hábiles donde la `Fecha Valor` del BCV es futura, `get_rate_for_date(timezone.localdate())` no encuentra coincidencia exacta para hoy en BD y ejecuta `force_refresh=True` en cada invocación.
- `as_dashboard_rates()` no aísla fallos de `get_dolarapi_parallel_rates_cached()`.
- Cobertura de tests concentrada en lectura de `ExchangeRateHistory` e integración con `Transaction`; faltan tests unitarios con mocks HTTP para `_decimal_from_ve_number`, `_parse_bcv_value_date`, `scrape_with_fallback` y `manage.py bcv`.

---

## 7. Cumplimiento de `constitution.md`

| Regla | Estado | Detalle |
|-------|--------|---------|
| `R2.6` (Zona horaria `America/Caracas`) | Cumple | Usa `timezone.localtime()` y `timezone.localdate()` en scraping y comando cron. |
| `R3.2` (Separación por app `BCV/`) | Cumple | Modelos, servicio, endpoint y comando encapsulados en `BCV/`. |
| `R6.3`, `R6.4` (Log rotativo `cron_bcv.log` y contrato JSON) | Cumple parcial | `rates_api` sigue `{'ok': True/False, ...}`, aunque devuelve `502` ante `date` malformado en vez de `400`. |
| `R8.2`, `R8.3`, `R8.4` (Timeouts 30s/20s, fallback DolarAPI, caché TTL e idempotencia) | Cumple | Implementa exactamente los timeouts, fallback `scrape_with_fallback`, TTL 3600s/1800s y `update_or_create`. |
| `R9.1` (Preferencia por librería estándar) | Cumple | Limpieza HTML y extracción con `re` y `html` estándar sin librerías adicionales de scraping. |
| Desviación declarada (`Sección 11.1`) | Declarada | `scripts/run_cron_bcv.sh` y `logs/CRON.md` conservan rutas legacy de Namecheap pendientes de limpieza post-SDD. |

---

## 8. Estrategia de Tests Existente
- **`BCV/tests.py` (`BCVHistoryAndTransactionsIntegrationTests`, 3 tests):**
  1. `test_get_rate_for_date_api_uses_history_table`: verifica `GET /bcv/rates/?date=...&currency=USD` leyendo desde `ExchangeRateHistory`.
  2. `test_organizations_get_bcv_rate_prefers_bcv_over_dolarapi`: verifica prioridad de `source='bcv'` frente a `source='dolarapi'` para la misma fecha.
  3. `test_transaction_can_use_historic_rate_for_selected_date`: verifica cálculo exacto en `Transaction` empleando la tasa histórica devuelta por `get_bcv_rate`.
