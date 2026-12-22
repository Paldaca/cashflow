# Especificación: Gestión de Transacciones Multimoneda y Auditoría (`005-transacciones-y-auditoria`)

## 1. Resumen y Problema que Resuelve
Es el motor transaccional de CashFlow. Permite registrar, consultar, filtrar, editar, inspeccionar en detalle y eliminar movimientos financieros (ingresos, gastos, comisiones bancarias y estados `completado`/`pendiente`/`parcial`) asociados a cuentas en Bolívares (`BS`), Dólares (`USD`) o Euros (`EUR`), manteniendo trazabilidad completa de quién creó, modificó o eliminó cada movimiento mediante un registro histórico inmutable (`TransactionAuditLog`) con instantánea JSON.

Resuelve además el manejo dual cambiario en cuentas `BS` (donde se captura un monto en `Bs.` o `USD-BCV` y se deriva automáticamente su contraparte con la tasa del día `daily_rate`), el aislamiento estricto entre pistas monetarias (`bs`, `usd`, `real_usd`, `eur`) y la colaboración sobre transacciones de proyectos compartidos entre organizaciones.

---

## 2. Usuarios y Actores
- **Usuario `Editor`:** Puede listar, filtrar, inspeccionar, crear, editar y eliminar transacciones propias de la organización activa, así como transacciones de proyectos (propios o compartidos) a los que tenga acceso individual (`ProjectUserAccess`).
- **Usuario `Viewer`:** Puede consultar y filtrar el listado, KPIs y detalle de transacciones, pero no puede crear, editar ni eliminar movimientos.
- **Superadministrador (`is_superuser`):** Consulta el histórico de auditoría generado por esta feature desde `/superadmin/auditoria/` (documentado en `009-panel-superadmin`).

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Proveer listado paginado (20 registros por página) de transacciones de la organización activa con filtros combinados en tiempo real (búsqueda textual, categorías múltiples, centro de costo, proyecto, cuenta, pista monetaria `all`/`bcv`/`real`/`eur`, estado, periodo/rango de fechas y orden ascendente/descendente).
- Calcular KPIs agregados sobre el conjunto filtrado completo (Balance, Ingresos, Gastos y saldo pendiente en todas las monedas activas de la organización), sumando las comisiones bancarias al gasto y manteniendo las sumas reales históricas en `amount_bs` sin reconvertir a tasa actual.
- Validar estrictamente que cada transacción use únicamente las columnas de monto/comisión propias de la moneda de su cuenta, poniendo a cero las columnas extranjeras.
- Permitir operar (editar, inspeccionar y eliminar) sobre transacciones pertenecientes a otra organización cuando correspondan a un proyecto compartido con la organización activa y accesible al usuario actual.
- Registrar atómicamente (`transaction.atomic()`) cada creación, edición y eliminación en `TransactionAuditLog` con una instantánea JSON completa (`snapshot`), mostrando autor y fecha de creación y última edición en el detalle de la transacción.

### No-Objetivos
- Gestión binaria de comprobantes fotográficos adjuntos (documentada en la sub-feature `006-fotos-adjuntas-transacciones`).
- Exportación a PDF y Excel (documentada en `008-dashboard-financiero-y-exportacion-reportes`).
- Edición del historial de auditoría `TransactionAuditLog` (es solo de apéndice/lectura).

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Listado, filtrado y KPIs de transacciones
Como usuario autenticado de una organización con cuentas o proyectos compartidos accesibles, quiero consultar y filtrar las transacciones con sus totales consolidados para analizar el flujo de caja.

- **CA-1.1 (Aislamiento y paginación del listado):**
  - **Given** una organización activa desbloqueada (`@requiere_cuenta`),
  - **When** el usuario accede a `/transacciones/`,
  - **Then** visualiza las transacciones de esa organización paginadas de 20 en 20, ordenadas por `-date, -id` por defecto (o ascendente con `sort=asc`), junto con las banderas de moneda correspondientes a las cuentas de la organización.
- **CA-1.2 (Filtros combinados, búsqueda M2M sin duplicados y orden):**
  - **Given** transacciones en la organización con categorías, centros de costo, proyectos, cuentas y estados variados,
  - **When** el usuario filtra por `search`, `category` (múltiple o CSV), `cost_center`, `project`, `account`, `tx_filter` (`all`/`bcv`/`real`/`eur`), `status`, `filter_type` (`day`/`week`/`15days`/`month`/`quarter`/`6months`/`year`/`all`/`custom`) o `date_from`/`date_to` (los cuales prevalecen sobre `filter_type`),
  - **Then** el queryset aplica `.distinct()` ante relaciones M2M (`categories`) evitando filas repetidas y actualiza la tabla paginada, las tarjetas KPI y los gráficos ApexCharts (incluyendo `Gastos por Centro de Costo` si `localStorage.show_costcenter_chart !== 'no'`, ocultos inicialmente bajo el botón `"Visualizar gráficos"`/`"Ocultar gráficos"` junto a los botones de reportes con persistencia por usuario).
- **CA-1.3 (KPIs por moneda, sumas históricas y saldo pendiente):**
  - **Given** transacciones en `BS` registradas a distintas tasas `daily_rate` y/o transacciones en `USD`/`EUR` o en estado `pendiente`,
  - **When** se renderizan los KPIs en `/transacciones/`,
  - **Then** `balance_<pista>` suma `monto - comisión`, `expense_<pista>` suma `abs(egresos) + comisiones`, las cifras en `Bs.` muestran la suma exacta de `amount_bs` (no una reconversión del total en dólares a la tasa actual), las líneas secundarias de conversión en Bs. se muestran solo en la pista BCV, y si existen transacciones `pendiente` (bajo los mismos filtros previos al filtro de estado) se muestran sus importes pendientes (`has_pending=True`).

### HU-2: Creación y edición con reglas estrictas multimoneda
Como usuario `Editor`, quiero registrar y modificar transacciones respetando la moneda de cada cuenta para evitar registros contables cruzados.

- **CA-2.1 (Cuentas en `BS` — conversión dual y tasa positiva):**
  - **Given** una cuenta denominada en `BS` y un formulario con `daily_rate > 0`,
  - **When** el usuario envía monto (o comisión) solo en Bolívares o solo en Dólares BCV,
  - **Then** el sistema calcula automáticamente la contraparte faltante (`amount_bs = round(amount_usd * daily_rate, 2)` o `amount_usd = round(amount_bs / daily_rate, 2)`), fuerza `real_dollars=0`, `bank_fee_real_usd=0`, `amount_eur=0`, `bank_fee_eur=0`, y rechaza si `daily_rate <= 0` o si se envían valores distintos de cero en `real_dollars` o `amount_eur`.
- **CA-2.2 (Cuentas en `USD` y `EUR` — aislamiento de pista y rescate desde `amount_usd`):**
  - **Given** una cuenta denominada en `USD` o `EUR`,
  - **When** el usuario envía el monto en `real_dollars` (o `amount_eur` para `EUR`), o por error en `amount_usd` estando vacío el campo propio,
  - **Then** si el campo propio viene vacío y `amount_usd != 0` el sistema rescata el valor al campo propio (`real_dollars` o `amount_eur`); rechaza el formulario si el monto propio resulta `0`, y pone a `0` todas las columnas de las demás monedas (`zero_foreign_currency_fields`).
- **CA-2.3 (Guardado atómico, retorno seguro `next` y bloqueo `Viewer`):**
  - **Given** un usuario `Editor` (o `Viewer`),
  - **When** envía `POST /transacciones/guardar/` (o `/transacciones/guardar/<trans_id>/`),
  - **Then** si es `Viewer` es bloqueado por `@viewer_restricted`; si es `Editor` y los formularios de transacción y fotos son válidos, todo se persiste dentro de `transaction.atomic()` emitiendo evento `transaccion.guardada` y redirigiendo a `next` solo si pertenece al mismo host (o a `lista_transacciones`).

### HU-3: Alcance compartido entre organizaciones, detalle y eliminación
Como miembro de una organización con acceso a un proyecto compartido, quiero ver el detalle, editar o eliminar sus transacciones desde mi sesión, dejando rastro de auditoría.

- **CA-3.1 (Edición, detalle y eliminación en proyectos compartidos):**
  - **Given** una transacción perteneciente a una organización `B` asociada a un proyecto `P` compartido con la organización `A` (`ProjectOrganizationAccess`) donde el usuario tiene `ProjectUserAccess`,
  - **When** el usuario operando en sesión de `A` solicita `detalle_transaccion`, `editar_transaccion` o `eliminar_transaccion`,
  - **Then** `_transacciones_accesibles` autoriza la operación (mientras que si intenta guardar asociando un `project` al que su org/usuario no tiene acceso, se deniega con evento `transaccion.guardar.acceso_denegado` y mensaje de error).
- **CA-3.2 (Detalle de transacción con bitácora de creación y última edición):**
  - **Given** una transacción accesible con registros de auditoría,
  - **When** el usuario consulta `GET /transacciones/detalle/<trans_id>/`,
  - **Then** recibe el parcial HTML con monto/comisión en su moneda, tasa del día (si aplica), categorías, estado, proyecto, notas, galería de fotos, usuario/fecha de creación (`created_log`) y de última edición (`last_updated_log`).
- **CA-3.3 (Auditoría automática en creación, edición y eliminación):**
  - **Given** una operación válida de creación, edición o eliminación de transacción,
  - **When** se ejecuta `guardar_transaccion` o `POST /transacciones/eliminar/<trans_id>/`,
  - **Then** se crea un registro `TransactionAuditLog` con `action` (`created`, `updated` o `deleted`), `user`, `organization` de la transacción, `transaction_description` (máx. 255 chars) y `snapshot` JSON completo (en eliminación, el log se crea antes de borrar la fila, quedando `transaction=NULL` vía `SET_NULL` tras `delete()`).

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** `TransactionForm` en contexto de organización restringe los selectores `account`, `categories` y `cost_center` a la organización activa, y `project`/`valuation` a los proyectos propios o compartidos con ella; en contexto de proyecto restringe `organization` a las organizaciones dueña/compartidas del proyecto.
- **RF-02:** El campo `bank_fee_eur` no es obligatorio en formularios HTML y se normaliza a `0` si llega vacío (`clean_bank_fee_eur`).
- **RF-03:** El campo `status` soporta `'completado'` (default), `'pendiente'` y `'parcial'`.

### Requisitos No Funcionales
- **RNF-01 (Atomicidad):** `guardar_transaccion` ejecuta guardado de transacción, borrado/alta de fotos, validación del tope de fotos y creación de `TransactionAuditLog` dentro de `db_transaction.atomic()`.
- **RNF-02 (Trazabilidad):** Los intentos, guardados exitosos, errores de validación (`transaccion.guardar.error`) y denegaciones de acceso a proyectos se registran vía `debug_event` en `logs/transactions.log` (y `application_errors.log` / `server_errors.log` si son `WARNING`+).

---

## 6. Casos Límite
- **Transacción con `amount_usd=0` o `real_dollars=0` en `detalle_transaccion.html`:** La plantilla decide qué moneda mostrar evaluando `{% if transaction.real_dollars %}` → `{% elif transaction.amount_eur %}` → `{% else %}` (BCV); si en algún registro anómalo ambos campos propios fueran `0`, caería al bloque BCV.
- **Filtro `tx_filter='bcv'`:** Se determina por exclusión (`(real_dollars == 0 o NULL) & (amount_eur == 0 o NULL)`), no por moneda de la cuenta.
- **Parámetro `next` en `eliminar_transaccion` vs. `guardar_transaccion`:** `guardar_transaccion` lee `next` de `request.POST`, mientras que `eliminar_transaccion` lo lee de `request.GET` (`_safe_next_url` vs. validación inline con `url_has_allowed_host_and_scheme`).
- **Transacciones de proyectos compartidos en `/transacciones/`:** `lista_transacciones` filtra `Transaction.objects.filter(organization=org)`, por lo que en la tabla general de la organización `A` **no** aparecen las transacciones registradas bajo la organización `B` aunque el proyecto esté compartido con `A` (esas transacciones se listan en `detalle_proyecto` y sí son editables/eliminables vía `_transacciones_accesibles`).

---

## 7. Observaciones sobre Comportamientos Actuales
1. **Asimetría entre `lista_transacciones` y `_transacciones_accesibles`:** `lista_transacciones` muestra únicamente `Transaction.objects.filter(organization=org)` y el selector de proyectos solo lista `Project.objects.filter(organization=org)`, aunque `_transacciones_accesibles` sí permite acceder/editar/eliminar transacciones de otras organizaciones en proyectos compartidos (desde `detalle_proyecto`).
2. **Estado `'Cancelado'` huérfano en plantilla:** `templates/organizations/partials/detalle_transaccion.html` (línea 127) contempla un `{% else %}` mostrando badge `"Cancelado"`, pero `Transaction.STATUS_CHOICES` solo define `'completado'`, `'pendiente'` y `'parcial'`.
3. **`eliminar_transaccion` sin `transaction.atomic()` ni `debug_event`:** A diferencia de `guardar_transaccion`, `eliminar_transaccion` registra el `TransactionAuditLog` y luego ejecuta `transaction.delete()` fuera de un bloque `atomic()` explícito y sin emitir `debug_event("transaccion.eliminada", ...)`.
4. **Comprobación redundante en `TransactionForm.clean`:** `organizations/forms.py` líneas 123-130 evalúa `if daily_rate <= 0:` y justo después `if daily_rate < 0:` (rama inalcanzable porque `< 0` ya entró en `<= 0`).
5. **Creación de `TransactionAuditLog` en `eliminar_transaccion` no captura `organization` de sesión sino `transaction.organization`:** Correcto para integridad cuando la transacción pertenece a otra org en un proyecto compartido, aunque la instantánea incluye `photos` antes de que `transaction.delete()` las elimine en cascada.

---

## 8. Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna (el comportamiento actual de visibilidad en tabla general vs. detalle de proyecto compartido está claramente reflejado en código y tests).
