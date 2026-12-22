# Plan Técnico (Estado Actual): Gestión de Transacciones Multimoneda y Auditoría (`005-transacciones-y-auditoria`)

## 1. Enfoque Técnico y Arquitectura
La funcionalidad combina persistencia relacional en `organizations/models.py`, validación de negocio en `organizations/forms.py` y `organizations/amounts.py`, auditoría en `organizations/audit.py` y controladores/filtros en `organizations/views.py`:
- **Modelo de 4 pistas monetarias (`CURRENCY_FIELDS` / `CURRENCY_TRACKS`):** Una única tabla `Transaction` almacena columnas específicas para Bolívares/BCV (`amount_bs`, `amount_usd`, `bank_fee_bs`, `bank_fee_usd`, `daily_rate`), Dólares (`real_dollars`, `bank_fee_real_usd`) y Euros (`amount_eur`, `bank_fee_eur`). `TransactionForm.clean()` y `zero_foreign_currency_fields()` garantizan que solo la pista de la cuenta tenga valores distintos de cero.
- **Control de acceso centralizado (`_transacciones_accesibles`):** Unifica el acceso para edición, eliminación, detalle y adjuntos fotográficos abarcando transacciones de la organización activa más transacciones de proyectos (propios o compartidos) donde el usuario tenga `ProjectUserAccess`.
- **Auditoría con instantánea JSON (`TransactionAuditLog`):** `audit.py::log_transaction_audit()` serializa el estado completo (incluyendo categorías, centro de costo, proyecto, valuación, montos y lista de fotos) en `snapshot` (`JSONField`) en cada alta, modificación y borrado.

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol en la feature |
|------|-------------------|
| `organizations/models.py` | Modelos `Transaction` (líneas 128-167) y `TransactionAuditLog` (líneas 209-233). |
| `organizations/migrations/` | `0002_*`, `0004_*`, `0008_*`, `0010_*`–`0014_*`, `0016_transactionauditlog`, `0017_transactionauditlog_snapshot`, `0019_alter_transaction_status`, `0020_*`, `0021_*`. |
| `organizations/amounts.py` | `CURRENCY_FIELDS`, `ALL_AMOUNT_FIELDS`, `ALL_FEE_FIELDS`, `zero_foreign_currency_fields`, `apply_dual_currency_amounts`. |
| `organizations/audit.py` | `serialize_transaction_snapshot` y `log_transaction_audit`. |
| `organizations/forms.py` | `TransactionForm` (líneas 8-192) y `TransactionPhotosForm` (coordinado en `guardar_transaccion`). |
| `organizations/views.py` | `CURRENCY_TRACKS`, `balance_aggregates`, `currency_totals`, `filter_by_track`, `lista_transacciones` (401-603), `_safe_next_url`, `_transacciones_accesibles`, `guardar_transaccion`, `eliminar_transaccion`, `detalle_transaccion` (1189-1381). |
| `organizations/urls.py` | Rutas `/transacciones/`, `guardar/`, `guardar/<trans_id>/`, `eliminar/<trans_id>/`, `detalle/<trans_id>/`. |
| `templates/organizations/transacciones.html` | Vista principal con KPIs (`partials/kpi_balances.html`), gráficos colapsables (`partials/charts_grid.html` + botón `"Visualizar gráficos"`/`"Ocultar gráficos"`), barra de filtros dinámicos, tabla paginada y modal de creación/edición. |
| `templates/organizations/partials/kpi_balances.html` | Tarjetas KPI compartidas con proyectos (`balance`, `ingresos`, `gastos` y `pendiente`). |
| `templates/organizations/partials/detalle_transaccion.html` | Parcial HTML cargado por AJAX para el modal de detalle + auditoría creación/edición. |
| `static/js/organizations/transacciones.js`, `static/js/Base/base.js` | Lógica de modo de moneda por cuenta, cálculo de tasa automática vía `/bcv/rates/`, búsqueda/ordenamiento AJAX (`updateTransactionsContainer`), estado `custom` de rango de fechas. |
| `organizations/tests.py`, `organizations/test_kpi_conversion_bs.py` | Pruebas de acceso en proyectos compartidos, validación EUR/BS, centros de costo y exactitud de KPIs sin reconversión. |

---

## 3. Modelo de Datos y Contratos

### Esquema de Base de Datos
1. **`organizations_transaction`:**
   - Relaciones: `organization` (FK CASCADE), `account` (FK CASCADE), `categories` (M2M `Category`), `cost_center` (FK `SET_NULL`, nullable), `project` (FK `SET_NULL`, nullable), `valuation` (FK `SET_NULL`, nullable).
   - Atributos: `date`, `reference_number` (`max_length=100`, nullable), `description`, `notes` (nullable), `status` (`'completado'`|`'pendiente'`|`'parcial'`, default `'completado'`).
   - Columnas monetarias (`DECIMAL(20, 2)` salvo `daily_rate` `DECIMAL(20, 4)`): `amount_bs`, `amount_usd`, `daily_rate`, `bank_fee_bs` (default `0`), `bank_fee_usd` (default `0`), `real_dollars` (nullable), `bank_fee_real_usd` (default `0`), `amount_eur` (nullable), `bank_fee_eur` (default `0`).
2. **`organizations_transactionauditlog`:**
   - `transaction` (FK `SET_NULL`, nullable), `organization` (FK CASCADE), `transaction_description` (`CharField(255)`), `action` (`'created'`|`'updated'`|`'deleted'`), `user` (FK `SET_NULL`, nullable), `timestamp` (`auto_now_add=True`), `snapshot` (`JSONField`, nullable). Ordering: `['-timestamp']`.

### Contratos HTTP
| Método y Ruta | Nombre URL | Decoradores | Respuesta / Efecto |
|---------------|------------|-------------|--------------------|
| `GET /transacciones/` | `lista_transacciones` | `@login_required`, `@requiere_cuenta` | `200` HTML (compatible con fetch AJAX en `base.js` que extrae `#transactions-container` y `#kpi-container`). |
| `POST /transacciones/guardar/` (`/<int:trans_id>/`) | `crear_transaccion`, `editar_transaccion` | `@login_required`, `@viewer_restricted`, `@requiere_cuenta` | Valida proyecto (si aplica), `TransactionForm` y `TransactionPhotosForm`; guarda en `atomic()` + auditoría; `302` a `_safe_next_url(request, 'lista_transacciones')`. |
| `POST /transacciones/eliminar/<int:trans_id>/` | `eliminar_transaccion` | `@login_required`, `@viewer_restricted`, `@requiere_cuenta` | Registra `ACTION_DELETED` en auditoría, elimina `Transaction` y `302` a `next` (GET) validado o `lista_transacciones`. |
| `GET /transacciones/detalle/<int:trans_id>/` | `detalle_transaccion` | `@login_required`, `@requiere_cuenta` | `200` parcial HTML `detalle_transaccion.html` (`404` si no es accesible). |

### Eventos de Logging (`debug_event` → `cashflow.transactions`)
- `transaccion.guardar.intento` (`DEBUG`)
- `transaccion.guardar.acceso_denegado` (`WARNING` → escala a `cashflow.errors`)
- `transaccion.guardar.error`, `transaccion.fotos.error` (`ERROR` → escala a `cashflow.errors`)
- `transaccion.guardada` (`DEBUG`, incluye `fotos_agregadas` y `fotos_eliminadas`)

---

## 4. Dependencias Internas y Externas
- **Internas:** `001` (`@viewer_restricted`), `002` (`get_bcv_rate` y consumo JS de `/bcv/rates/`), `003` (`@requiere_cuenta`, `session['org_id']`), `004` (`Account`, `Category`, `CostCenter`), `006` (`TransactionPhotosForm`, `crear_fotos`, `eliminar_fotos`), `007` (`Project`, `Valuation`, `ProjectOrganizationAccess`, `ProjectUserAccess`).
- **Externas:** Ninguna adicional a Django.

---

## 5. Decisiones Clave Inferidas
1. **Cálculo de `pending_qs_base` antes de aplicar `status_filter`:** Permite que al filtrar o visualizar el tablero general, el indicador de saldo pendiente siga mostrando cuánto queda por completar sobre el resto de criterios seleccionados.
2. **Evaluación conjunta de `TransactionForm` y `TransactionPhotosForm` antes del bloque `atomic()`:** Evita guardar una transacción sin sus comprobantes si una foto falla la validación, o procesar imágenes innecesariamente si el formulario principal tiene errores.
3. **Uso de `SET_NULL` + `snapshot` JSON en `TransactionAuditLog`:** Al eliminar una transacción (o si se elimina la cuenta/organización conservando logs mientras exista la organización), el historial conserva descripción, autor, fecha e instantánea de montos aun cuando `transaction_id` pase a `NULL`.

---

## 6. Riesgos y Deuda Técnica (Informativo)
- `guardar_transaccion` lee `next` vía `POST` (`_safe_next_url`) pero `eliminar_transaccion` lo lee vía `GET` duplicando la lógica de `url_has_allowed_host_and_scheme`.
- `eliminar_transaccion` no usa `transaction.atomic()` ni emite `debug_event`.
- Condición inalcanzable `if daily_rate < 0:` después de `if daily_rate <= 0:` en `TransactionForm.clean()`.
- Si `guardar_transaccion` falla, hace `redirect(redirect_to)` perdiendo los datos digitados y los archivos seleccionados (comportamiento conocido, mitigado con el aviso `"Las fotos seleccionadas deben volver a adjuntarse."`).
- Faltan tests directos para los filtros de `lista_transacciones`, cálculo de `pending_*`, rescate automático de `amount_usd` en cuentas `USD`/`EUR`, validación `daily_rate <= 0` y creación de `TransactionAuditLog` en crear/editar/eliminar.

---

## 7. Cumplimiento de `constitution.md`

| Regla | Estado | Detalle |
|-------|--------|---------|
| `R1.2` (4 pistas monetarias aisladas) | Cumple | `CURRENCY_FIELDS`, `CURRENCY_TRACKS` y `TransactionForm.clean` mantienen las 4 pistas separadas. |
| `R3.3`, `R3.4` (Sesión y `@requiere_cuenta`) | Cumple | Todas las vistas operativas verifican `session['org_id']` y están decoradas con `@requiere_cuenta`. |
| `R4.1`–`R4.4` (Convenciones, `cf-input`, plantillas) | Cumple | Modelos en inglés, interfaz/mensajes en español, sin comentarios `{# #}` multilínea. |
| `R6.1`, `R6.6` (Logging `debug_event` y auditoría `TransactionAuditLog`) | Cumple parcial | `guardar_transaccion` cumple plenamente; `eliminar_transaccion` audita en BD pero omite `debug_event`. |
| `R7.2`–`R7.4` (CSRF, `@viewer_restricted`, open redirect, alcance) | Cumple | `_safe_next_url`, `@viewer_restricted` y `_transacciones_accesibles` protegen todas las rutas. |
| `R8.6` (Atomicidad) | Cumple parcial | `guardar_transaccion` usa `db_transaction.atomic()`; `eliminar_transaccion` no lo usa explícitamente. |

---

## 8. Estrategia de Tests Existente
- **`organizations/tests.py::TransactionAccessTest`:** Verifica edición, detalle y eliminación de transacciones en proyectos compartidos entre organizaciones.
- **`organizations/tests.py`:** `test_transaction_form_cost_center`, `test_transaction_form_rechaza_bolivares_en_cuenta_eur`, `test_transaction_form_rechaza_euros_en_cuenta_bs`, `test_transaction_form_acepta_euros_en_cuenta_eur`, `test_balances_por_moneda_en_organizacion_mixta`.
- **`organizations/test_kpi_conversion_bs.py` (5 tests):** Verifica que los KPIs muestren conversión a `Bs.` solo en BCV, que el monto en `Bs.` sume `amount_bs` histórico sin reconvertir y que Dólares/Euros no lleven conversión secundaria.
- **`organizations/test_requiere_cuenta.py`:** Verifica el bloqueo de `lista_transacciones` y `crear_transaccion` cuando la organización no tiene cuentas.
