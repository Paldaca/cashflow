# Plan Técnico (Estado Actual): Gestión de Cuentas, Categorías y Centros de Costo (`004-cuentas-y-categorias`)

## 1. Enfoque Técnico y Arquitectura
Las entidades `Account`, `Category` y `CostCenter` pertenecen al núcleo `organizations/`:
- **Cuentas (`Account`):** El modelo almacena únicamente `organization`, `currency` (`BS`/`USD`/`EUR`), `name` y `created_at` (los antiguos campos bancarios fueron eliminados en la migración `0022_remove_account_account_number_and_more`). El saldo actual no es una columna persistida sino una agregación en tiempo de consulta mediante `balance_aggregates('transactions__')`. Al crear una cuenta con saldo inicial, `guardar_cuenta` delega en `organizations/amounts.py::create_initial_balance_transaction`, que crea un registro `Transaction` normal y registra su entrada inicial de auditoría.
- **Categorías (`Category`):** Modelo simple ligado por `ForeignKey` a `Organization`, con dos superficies de presentación (`/categorias/` clásico en tarjetas y `/configuracion/categorias/` en lista con selector enriquecido de colores) que comparten los mismos endpoints POST (`guardar_categoria` y `eliminar_categoria`) y la función de retorno seguro `categoria_redirect`.
- **Centros de Costo (`CostCenter`):** Modelo con `code` único por organización (`unique_together = ('organization', 'code')`), expuesto únicamente en `organizations/admin.py` y consumido como filtro/relación en `TransactionForm`, `detalle_cuenta`, `lista_transacciones`, dashboard y reportes.

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol en la feature |
|------|-------------------|
| `organizations/models.py` | Modelos `Account` (líneas 28-50), `Category` (líneas 52-63) y `CostCenter` (líneas 115-126). |
| `organizations/migrations/` | `0002_*`, `0003_account_name`, `0009_account_bank_fields`, `0014_costcenter_*`, `0022_remove_account_account_number_and_more` (entre otras de PKs). |
| `organizations/amounts.py` | `CURRENCY_FIELDS`, `apply_dual_currency_amounts`, `opening_balance_transaction_amounts`, `create_initial_balance_transaction`. |
| `organizations/forms.py` | `CategoryForm` (líneas 238-246) y `AccountForm` (líneas 248-290; deshabilita `currency` al editar y valida `initial_balance >= 0`). |
| `organizations/views.py` | `balance_aggregates`, `currency_totals`, `currency_flags`, `configuracion_categorias` (352), `CATEGORY_RETURN_VIEWS`, `categoria_redirect`, `lista_categorias`, `guardar_categoria`, `eliminar_categoria`, `lista_cuentas`, `guardar_cuenta`, `eliminar_cuenta`, `detalle_cuenta` (145-232, 1462-1813). |
| `organizations/urls.py` | Rutas de `/configuracion/categorias/`, `/categorias/...` y `/cuentas/...`. |
| `organizations/admin.py` | Registro de `AccountAdmin`, `CategoryAdmin` y `CostCenterAdmin`. |
| `templates/organizations/cuentas.html` | Listado de cuentas y modales de creación/edición/eliminación. |
| `templates/organizations/detalle_cuenta.html` | KPIs, gráficos colapsables en la moneda de la cuenta (`partials/charts_grid.html` + botón `"Visualizar gráficos"`/`"Ocultar gráficos"`), filtros y tabla paginada de movimientos de la cuenta. |
| `templates/organizations/categorias.html` | Vista clásica de categorías en tarjetas. |
| `templates/organizations/configuracion_categorias.html` | Vista moderna de categorías dentro de Configuración con presets hexadecimales. |
| `static/js/organizations/cuentas.js` | Manejo de modales, bloqueo de moneda en edición y visibilidad condicional de `daily_rate` solo para `BS`. |
| `static/js/organizations/categorias.js` | Manejo de modales en `/categorias/`. |
| `static/js/organizations/configuracion-categorias.js` | Sincronización de input nativo `color`, campo hexadecimal y 16 presets en `/configuracion/categorias/`. |
| `static/css/organizations/cuentas.css`, `categorias.css`, `configuracion_categorias.css` | Hojas de estilo de las vistas. |
| `organizations/test_categorias_configuracion.py` | Suite dedicada de 8 tests para categorías y configuración. |
| `organizations/tests.py` | Pruebas de `opening_balance_transaction_amounts`, creación de cuenta `BS`, saldo inicial `EUR` y agregaciones mixtas. |

---

## 3. Modelo de Datos y Contratos

### Esquema de Base de Datos
1. **`organizations_account`:** `id`, `organization_id` (FK `Organization`, CASCADE), `currency` (`BS`|`USD`|`EUR`, default `'BS'`), `name` (`CharField(255)`), `created_at` (`DateTimeField(auto_now_add=True)`).
2. **`organizations_category`:** `id`, `organization_id` (FK `Organization`, CASCADE), `name` (`CharField(100)`), `description` (`TextField`, nullable), `color` (`CharField(7)`, default `'#000000'`).
3. **`organizations_costcenter`:** `id`, `organization_id` (FK `Organization`, CASCADE), `code` (`CharField(50)`), `name` (`CharField(255)`), `unique_together = ('organization', 'code')`.

### Contratos HTTP
| Método y Ruta | Nombre URL | Decoradores | Respuesta / Efecto |
|---------------|------------|-------------|--------------------|
| `GET /cuentas/` | `lista_cuentas` | `@login_required` | `200` con cuentas anotadas con `balance_*`, `AccountForm` y `bcv_rate`. |
| `POST /cuentas/guardar/` (`/<int:acc_id>/`) | `crear_cuenta`, `editar_cuenta` | `@login_required`, `@viewer_restricted` | Crea/edita cuenta; al crear con `initial_balance != 0` genera transacción inicial + auditoría; `302` a `lista_cuentas`. |
| `POST /cuentas/eliminar/<int:acc_id>/` | `eliminar_cuenta` | `@login_required`, `@viewer_restricted` | Elimina cuenta propia (`404` si ajena) y `302` a `lista_cuentas`. |
| `GET /cuentas/detalle/<int:acc_id>/` | `detalle_cuenta` | `@login_required` | `200` con cuenta filtrada por `org`, totales KPI y `page_obj` (20/página). |
| `GET /categorias/` | `lista_categorias` | `@login_required` | `200` con categorías de la org y `CategoryForm`. |
| `GET /configuracion/categorias/` | `configuracion_categorias` | `@login_required` | `200` con categorías de la org y `CategoryForm`. |
| `POST /categorias/guardar/` (`/<int:cat_id>/`) | `crear_categoria`, `editar_categoria` | `@login_required`, `@viewer_restricted` | Guarda categoría en la org activa y redirige vía `categoria_redirect`. |
| `POST /categorias/eliminar/<int:cat_id>/` | `eliminar_categoria` | `@login_required`, `@viewer_restricted` | Elimina categoría propia y redirige vía `categoria_redirect`. |

### Eventos de Logging (`debug_event`)
- `cuenta.guardar.intento`, `cuenta.saldo_inicial_transaccion_creada`, `cuenta.guardada`, `cuenta.guardar.error`.

---

## 4. Dependencias Internas y Externas
- **Internas:**
  - `001-autenticacion-y-perfiles` (`@viewer_restricted`, `user_is_viewer`).
  - `002-tasas-cambio-bcv` (`get_bcv_rate()`).
  - `003-organizaciones-y-alcance-sesion` (`request.session['org_id']`, desbloqueo de `@requiere_cuenta` al crear la primera cuenta).
  - `005-transacciones-y-auditoria` (`Transaction`, `TransactionForm`, `log_transaction_audit`).
- **Externas:** Ninguna fuera de Django.

---

## 5. Decisiones Clave Inferidas
1. **Reutilización de endpoints de categorías mediante `next` validado por lista blanca:** Al incorporar la pantalla dedicada de categorías dentro de Configuración (`configuracion_categorias`), se reutilizaron `guardar_categoria` y `eliminar_categoria` evitando duplicar vistas POST, controlando la redirección con `CATEGORY_RETURN_VIEWS`.
2. **Inmutabilidad de moneda en cuentas existentes (`currency.disabled = True`):** Cambiar la moneda de una cuenta que ya tiene transacciones corrompería las pistas contables (`amount_bs`/`amount_usd` vs. `real_dollars` vs. `amount_eur`). Deshabilitar el campo en `AccountForm` y ocultarlo/rehabilitarlo en `cuentas.js` previene mutaciones inconsistentes.
3. **Saldo inicial como una `Transaction` estándar en lugar de columna `opening_balance`:** Permite que todos los balances, filtros por fecha, KPIs y exportaciones calculen sus totales sobre una única tabla (`Transaction`) manteniendo trazabilidad en auditoría.

---

## 6. Riesgos y Deuda Técnica (Informativo)
- `cuentas.html` línea 53 muestra `balance_bs` (siempre `0`) para cuentas `USD` cuando `localStorage.currency_pref === 'BS'`.
- `guardar_cuenta` no envuelve `account.save()` + `create_initial_balance_transaction()` en `transaction.atomic()`.
- `guardar_categoria`, `eliminar_categoria` y `eliminar_cuenta` no emiten eventos `debug_event`, a diferencia de `guardar_cuenta`.
- Faltan tests automatizados dedicados para edición/eliminación de cuentas, validación de `initial_balance < 0`, bloqueo de cambio de moneda al editar y filtros de `detalle_cuenta`.

---

## 7. Cumplimiento de `constitution.md`

| Regla | Estado | Detalle |
|-------|--------|---------|
| `R1.2` (Pistas monetarias aisladas) | Cumple | `create_initial_balance_transaction` y `balance_aggregates` respetan las 4 pistas sin mezclarlas (con la desviación menor de visualización en `cuentas.html` línea 53). |
| `R3.3` (Alcance por sesión) | Cumple | Todas las vistas leen `session['org_id']` sin `org_id` en URL y usan `get_object_or_404(..., organization=org)`. |
| `R4.1`–`R4.4` (Convenciones, widgets `cf-*`, sin `{# #}` multilínea) | Cumple | Cumplido en modelos, formularios, vistas y plantillas. |
| `R5.1`–`R5.3` (Tests en español y permisos) | Cumple parcial | `test_categorias_configuracion.py` y `tests.py` cubren creación y permisos `Viewer`; faltan tests de edición/eliminación de cuentas y `detalle_cuenta`. |
| `R6.1` (Logging estructurado) | Cumple parcial | `guardar_cuenta` emite `cuenta.*` con `debug_event`; `eliminar_cuenta` y categorías no emiten eventos. |
| `R7.2`–`R7.4` (CSRF, `@viewer_restricted`, open-redirect, alcance) | Cumple | `CATEGORY_RETURN_VIEWS` evita open redirect en categorías; `@viewer_restricted` protege todas las mutaciones. |
| `R8.6` (Atomicidad en escrituras compuestas) | Desviación menor | `guardar_cuenta` crea `Account` y `Transaction` + `TransactionAuditLog` fuera de `transaction.atomic()`. |

---

## 8. Estrategia de Tests Existente
- **`organizations/test_categorias_configuracion.py` (8 tests):** Portada de configuración, estilos `.cf-option`, listado aislado de categorías con color, exigencia de `org_id`, flujo CRUD completo con `next='configuracion_categorias'`, retorno por defecto a `lista_categorias`, bloqueo de `next` malicioso y solo lectura para `Viewer`.
- **`organizations/tests.py`:** `test_saldo_inicial_cuenta_bs_calcula_usd`, `test_saldo_inicial_cuenta_usd_calcula_bs`, `test_crear_cuenta_bs_registra_equivalente_usd`, `test_saldo_inicial_cuenta_eur_solo_mueve_euros`, `test_balances_por_moneda_en_organizacion_mixta` y `test_transaction_form_cost_center`.
- **`organizations/test_requiere_cuenta.py`:** Verifica que `/cuentas/` es accesible sin cuentas y permite crear cuentas en cualquiera de las 3 monedas desbloqueando el resto del sistema.
