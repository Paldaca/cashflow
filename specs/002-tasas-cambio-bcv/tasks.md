# Tareas: Sincronización, Histórico y Consulta de Tasas de Cambio BCV (`002-tasas-cambio-bcv`)

## Implementado

- [x] **TD1 — Documentar mecanismo vigente de sincronización BCV en Coolify**
  - **Criterios vinculados:** `CA-3.1`, `CA-3.2`
  - **Archivos:** `specs/002-tasas-cambio-bcv/spec.md`
  - **Verificación documental:** Aclarado el 2026-12-09: actualmente no hay cron diario programado en Coolify; las tasas quedan registradas bajo demanda cuando un usuario accede al sistema (el comando CLI queda disponible y la automatización diaria se corregirá luego).
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest BCV/tests.py -p no:cacheprovider`

- [x] **T1 — Modelo `ExchangeRateHistory` con unicidad por fecha, fuente y moneda**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-3.1`
  - **Archivos:** `BCV/models.py`, `BCV/migrations/0001_initial.py`, `BCV/admin.py`
  - **Verificación:** Permite almacenar tasas `USD` y `EUR` para fuentes `bcv` y `dolarapi` garantizando `unique_together = ('rate_date', 'source', 'currency')`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest BCV/tests.py -p no:cacheprovider`

- [x] **T2 — Servicio de scraping BCV, fallback a DolarAPI, caché TTL y persistencia idempotente**
  - **Criterios vinculados:** `CA-1.4`, `CA-2.1`, `CA-2.2`, `CA-3.1`
  - **Archivos:** `BCV/services/bcv_scrapper.py`
  - **Verificación:** `get_bcv_rates_cached` extrae `USD`/`EUR` y `Fecha Valor` desde `bcv.org.ve` (`timeout=30`), conmuta a `ve.dolarapi.com` (`timeout=20`) ante error, guarda con `update_or_create` y cachea por `3600` s (más `1800` s para tasas paralelas en `as_dashboard_rates`).
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest BCV/tests.py -p no:cacheprovider`

- [x] **T3 — Resolución histórica por fecha con preferencia de fuente `bcv` y helper `get_bcv_rate`**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-1.3`, `CA-1.4`
  - **Archivos:** `BCV/services/bcv_scrapper.py`, `organizations/views.py`
  - **Verificación:** `get_rate_for_date` prioriza `source='bcv'` sobre `'dolarapi'`, solo consulta en vivo si `target_date` es hoy, y `get_bcv_rate` provee fallback `1.0` registrando `bcv.tasa.error`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest BCV/tests.py -k "prefers_bcv or historic_rate" -p no:cacheprovider`

- [x] **T4 — Endpoint JSON `GET /bcv/rates/` (`rates_api`)**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.3`, `CA-2.1`
  - **Archivos:** `BCV/views.py`, `BCV/urls.py`, `CashFlow/urls.py`
  - **Verificación:** Devuelve tasa puntual cuando se envía `?date=YYYY-MM-DD&currency=...` (`404` si no existe) o el payload completo de `as_dashboard_rates()` sin `date`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest BCV/tests.py -k "test_get_rate_for_date_api_uses_history_table" -p no:cacheprovider`

- [x] **T5 — Comando `manage.py bcv` con control de ventana horaria y logging rotativo**
  - **Criterios vinculados:** `CA-3.1`, `CA-3.2`, `CA-3.3`
  - **Archivos:** `BCV/management/commands/bcv.py`, `CashFlow/settings.py`
  - **Verificación:** Soporta ejecución directa y `--strict-window` sobre `--window-hours` (default `09,15`), registrando actividad y errores en `cashflow.cron.bcv` (`logs/cron_bcv.log`).
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest BCV/tests.py -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD2 — Registrar criterios actuales sin test unitario aislado (parsers HTML/números, fallback DolarAPI, `404` en `rates_api` y CLI `manage.py bcv`)**
  - **Criterios vinculados:** `CA-1.3`, `CA-1.4`, `CA-2.1`, `CA-2.2`, `CA-3.1`, `CA-3.2`, `CA-3.3`
  - **Verificación documental:** Mantener identificadas en `plan.md` (Sección 6 y Sección 8) las rutas de código de `bcv_scrapper.py`, `BCV/views.py` y `BCV/management/commands/bcv.py` cuya verificación automatizada hoy no cuenta con mocks HTTP ni llamadas a `call_command('bcv')`.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest BCV/tests.py -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Aislar con `try/except` la llamada a `get_dolarapi_parallel_rates_cached()` dentro de `as_dashboard_rates()` para que una caída de DolarAPI no impida entregar las tasas oficiales del BCV.
- Validar `datetime.strptime(date_param, "%Y-%m-%d")` en `BCV/views.py` devolviendo HTTP `400` en lugar de `502` ante fechas malformadas.
- Evaluar proteger `/bcv/rates/` con `@login_required` o evitar `force_refresh=True` repetido cuando la `Fecha Valor` publicada por el BCV corresponde al próximo día hábil.
- Añadir pruebas unitarias con respuestas simuladas (sin red) para `scrape_bcv_rates`, `_fetch_dolarapi_rates` y `call_command('bcv', '--strict-window')`, y eliminar el archivo vacío `BCV/utils.py` junto con los artefactos de cron de Namecheap.
