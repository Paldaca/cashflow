# Especificación: Gestión de Cuentas, Categorías y Centros de Costo (`004-cuentas-y-categorias`)

## 1. Resumen y Problema que Resuelve
Permite estructurar la contabilidad operativa de cada organización mediante tres catálogos base:
1. **Cuentas (`Account`):** Contenedores de movimientos denominados en una única moneda (`BS` Bolívares, `USD` Dólares o `EUR` Euros), con cálculo automático de saldo neto descontando comisiones bancarias, creación opcional de transacción de saldo inicial al abrir una cuenta nueva y una vista de detalle filtrable/paginada por cuenta.
2. **Categorías (`Category`):** Etiquetas con nombre, descripción y color hexadecimal propias de cada organización para clasificar ingresos y gastos, accesibles tanto desde el flujo clásico (`/categorias/`) como desde Configuración (`/configuracion/categorias/`).
3. **Centros de Costo (`CostCenter`):** Clasificadores con código único por organización y nombre utilizados para segmentar transacciones, reportes y gráficos (actualmente administrados únicamente desde Django Admin `/admin/`).

---

## 2. Usuarios y Actores
- **Usuario `Editor`:** Puede crear, editar y eliminar cuentas (la moneda queda bloqueada tras la creación) y categorías dentro de su organización activa, además de consultar sus saldos y detalle de movimientos.
- **Usuario `Viewer`:** Puede visualizar el listado de cuentas, su detalle filtrado y el listado de categorías (en ambas vistas), pero no dispone de botones/modales de creación, edición o eliminación y cualquier intento `POST` es rechazado en servidor.
- **Superadministrador (`is_superuser`):** No utiliza estas pantallas operativas en organizaciones; gestiona `CostCenter` mediante Django Admin (`/admin/`) y crea cuentas iniciales desde el wizard de `/superadmin/`.

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Administrar cuentas de la organización activa en cualquiera de las tres monedas (`BS`, `USD`, `EUR`) agregando su saldo neto (monto menos comisión) por pista monetaria.
- Registrar automáticamente una transacción completada de `"Saldo inicial: <nombre de cuenta>"` con auditoría cuando se crea una cuenta con `initial_balance != 0`, asignando los montos exclusivamente en las columnas que corresponden a su moneda.
- Impedir el cambio de moneda de una cuenta ya creada y rechazar saldos iniciales negativos.
- Proveer la vista de detalle de una cuenta con tarjetas KPI (saldo actual, ingresos, egresos), tabla paginada (20 por página) y filtros combinados (texto, rango/periodo de fechas, categorías múltiples, centro de costo, proyecto, estado y orden).
- Permitir la gestión CRUD completa de categorías de la organización desde `/categorias/` y `/configuracion/categorias/`, validando redirecciones seguras mediante lista blanca en `next`.

### No-Objetivos
- Almacenar datos bancarios reales (número de cuenta, banco, CBU/IBAN); una cuenta es únicamente una agrupación nominal por moneda.
- Transferencias atómicas automáticas entre dos cuentas (cada movimiento pertenece a una única cuenta).
- CRUD web de `CostCenter` dentro de `organizations/` o `superadmin_panel/` (previsto como nueva feature futura fuera del alcance actual).

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Listado, creación, edición y eliminación de Cuentas
Como usuario `Editor` de una organización, quiero abrir cuentas en Bolívares, Dólares o Euros (con saldo inicial opcional), renombrarlas y eliminarlas para organizar los movimientos de dinero.

- **CA-1.1 (Listado y cálculo de saldos en `Mis Cuentas`):**
  - **Given** una organización activa con cuentas en `BS`, `USD` y/o `EUR` que poseen transacciones y comisiones bancarias,
  - **When** un usuario autenticado abre `/cuentas/`,
  - **Then** visualiza únicamente las cuentas de esa organización con su saldo neto (`Sum(monto - comisión)`) mostrado en su pista monetaria (`balance_usd`/`balance_bs` para `BS`, `balance_real_usd` para `USD` con alternancia de preferencia UI, y `balance_eur` fijo en `€` para `EUR`), y la vista carga la tasa BCV vigente del día para el modal de nueva cuenta.
- **CA-1.2 (Creación de cuenta `BS` con saldo inicial y equivalente BCV):**
  - **Given** un usuario `Editor` con organización activa en sesión,
  - **When** envía `POST /cuentas/guardar/` con `currency='BS'`, nombre, `initial_balance > 0` y `daily_rate` (o usando la tasa BCV vigente por defecto si se omite),
  - **Then** se crea la cuenta, se genera automáticamente una transacción `completado` con descripción `"Saldo inicial: <nombre>"`, `amount_bs = initial_balance`, `amount_usd = round(initial_balance / daily_rate, 2)`, `real_dollars = 0`, `amount_eur = 0`, junto con su `TransactionAuditLog` (`created`), y redirige a `lista_cuentas` con mensaje de éxito.
- **CA-1.3 (Creación de cuenta `USD` o `EUR` con saldo inicial aislado):**
  - **Given** un usuario `Editor` que crea una cuenta `USD` o `EUR` con `initial_balance > 0`,
  - **When** procesa `POST /cuentas/guardar/`,
  - **Then** si la cuenta es `USD`, la transacción de saldo inicial guarda `real_dollars = initial_balance` y deja `amount_bs = 0`, `amount_usd = 0`, `amount_eur = 0`; si es `EUR`, guarda `amount_eur = initial_balance` y deja `amount_bs = 0`, `amount_usd = 0`, `real_dollars = 0` (sin convertir a Bs. ni USD-BCV).
- **CA-1.4 (Validación de saldo inicial negativo y moneda bloqueada al editar):**
  - **Given** un envío con `initial_balance < 0` al crear, o una edición sobre una cuenta existente (`/cuentas/guardar/<acc_id>/`),
  - **When** se procesa el formulario,
  - **Then** un saldo negativo produce error de validación sin guardar la cuenta, y al editar una cuenta existente el campo `currency` está deshabilitado (`disabled=True`) preservando la moneda original de la cuenta y sin generar nueva transacción de saldo inicial.
- **CA-1.5 (Eliminación de cuenta con aislamiento organizacional y restricción `Viewer`):**
  - **Given** un usuario `Editor` (o `Viewer`),
  - **When** solicita editar/eliminar una cuenta ajena a la organización en sesión, o un usuario `Viewer` intenta crear/editar/eliminar una cuenta,
  - **Then** la cuenta ajena responde HTTP `404`, el usuario `Viewer` es bloqueado por `@viewer_restricted` sin mutar datos, y un `Editor` sobre una cuenta propia en `POST` la elimina (en cascada con sus transacciones) redirigiendo a `lista_cuentas`.

### HU-2: Consulta de Detalle y Movimientos de una Cuenta
Como usuario de la organización, quiero inspeccionar el detalle de una cuenta específica para ver sus ingresos, egresos, saldo neto y filtrar sus transacciones.

- **CA-2.1 (KPIs, filtros y paginación en `detalle_cuenta`):**
  - **Given** una cuenta perteneciente a la organización activa,
  - **When** el usuario accede a `/cuentas/detalle/<acc_id>/` con filtros opcionales (`search`, `filter_type`, `date_from`, `date_to`, `category`, `cost_center`, `project`, `status`, `sort`),
  - **Then** visualiza los KPIs recalculados sobre el conjunto filtrado (saldo, ingresos y egresos con comisiones sumadas al gasto, activando únicamente las banderas de moneda de esa cuenta), los gráficos ApexCharts en la moneda de la cuenta (incluyendo `Gastos por Centro de Costo` si `localStorage.show_costcenter_chart !== 'no'`, ocultos inicialmente bajo el botón `"Visualizar gráficos"` / `"Ocultar gráficos"` junto a los botones de reportes con persistencia por usuario), las transacciones ordenadas (`-date, -id` por defecto o ascendente con `sort=asc`) paginadas de 20 en 20, y enlaces para exportar la misma selección filtrada a PDF/XLSX.
- **CA-2.2 (Aislamiento en `detalle_cuenta`):**
  - **Given** un `acc_id` que pertenece a otra organización distinta a la activa en sesión,
  - **When** un usuario intenta acceder a `/cuentas/detalle/<acc_id>/`,
  - **Then** el sistema responde HTTP `404`.

### HU-3: Gestión de Categorías de la Organización
Como usuario `Editor`, quiero crear, editar (nombre, descripción y color) y eliminar categorías desde la pantalla de Categorías o desde Configuración.

- **CA-3.1 (Listado aislado por organización en `/categorias/` y `/configuracion/categorias/`):**
  - **Given** una organización activa con categorías creadas y otras organizaciones con sus propias categorías,
  - **When** el usuario accede a `/categorias/` o `/configuracion/categorias/`,
  - **Then** visualiza exclusivamente las categorías de la organización en sesión ordenadas alfabéticamente por nombre, incluyendo swatch visual del color hexadecimal; en `/configuracion/categorias/` cuenta además con selector nativo `type="color"`, campo hex y 16 presets de color.
- **CA-3.2 (Creación, edición y eliminación con retorno seguro vía `next`):**
  - **Given** un usuario `Editor` que crea, edita o elimina una categoría propia enviando opcionalmente `next`,
  - **When** realiza el `POST` a `/categorias/guardar/`, `/categorias/guardar/<cat_id>/` o `/categorias/eliminar/<cat_id>/`,
  - **Then** persiste o elimina el registro dentro de la organización activa, muestra mensaje flash y redirige a `next` solo si está en la lista blanca (`lista_categorias`, `configuracion`, `configuracion_categorias`); cualquier otro valor (como una URL externa) redirige por defecto a `lista_categorias`.
- **CA-3.3 (Modo solo lectura para `Viewer` en categorías):**
  - **Given** un usuario con rol `Viewer`,
  - **When** visita `/categorias/` o `/configuracion/categorias/` o intenta enviar `POST` a las rutas de guardado/eliminación,
  - **Then** las vistas no renderizan botones ni modales de creación/edición/eliminación (en `/configuracion/categorias/` se omite `#cat-new-btn` y `#catModal`) y cualquier `POST` directo es bloqueado por `@viewer_restricted`.

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** La búsqueda de texto en `detalle_cuenta` que cruza relaciones Many-to-Many (`categories__name`) debe aplicar `.distinct()` para evitar filas duplicadas y conteos inflados en los totales.
- **RF-02:** Al crear una cuenta con `initial_balance = 0` o vacío, no debe crearse ninguna transacción de saldo inicial.
- **RF-03:** El campo `CostCenter.code` debe ser único dentro de cada organización (`unique_together = ('organization', 'code')`).

### Requisitos No Funcionales
- **RNF-01 (Seguridad de redirecciones):** La redirección tras mutar categorías valida `next` por coincidencia exacta contra la tupla `CATEGORY_RETURN_VIEWS` (sin aceptar rutas arbitrarias).
- **RNF-02 (Rendimiento de listado):** `lista_cuentas` calcula los balances de todas las cuentas en una única consulta SQL anotada (`balance_aggregates('transactions__')`) y `detalle_cuenta` pagina de 20 en 20 registros.

---

## 6. Casos Límite
- **Creación de cuenta con `initial_balance` cuando falla la consulta BCV externa:** `guardar_cuenta` llama a `get_bcv_rate()`, que ante fallo retorna `1.0`; la cuenta y la transacción de saldo inicial se crean igualmente usando tasa `1`.
- **Organización sin categorías o sin cuentas:** Ambas pantallas renderizan estados vacíos dedicados (`cf-empty-state` / `cat-empty`).
- **Cuenta en `USD` visualizada cuando el usuario tiene preferencia `'BS'` en `localStorage`:** `cuentas.html` renderiza un bloque `currency-bs-content` para cuentas `USD` leyendo `acc.balance_bs`, el cual es `0` porque las cuentas `USD` no almacenan `amount_bs`. *(Observación detallada abajo).*
- **Categorías con múltiples valores separados por coma en filtro de `detalle_cuenta`:** El parser de `?category=` acepta tanto múltiples parámetros (`getlist`) como valores separados por coma, descartando `'None'` y `'null'`.

---

## 7. Observaciones sobre Comportamientos Actuales
1. **Inconsistencia menor en `cuentas.html` para cuentas `USD` en modo `'BS'`:** En `templates/organizations/cuentas.html` (línea 53), para cuentas `USD` se renderiza `<div class="... currency-bs-content">{{ acc.balance_bs|default:0|intcomma }} Bs.</div>`, mostrando `0,00 Bs.` cuando el usuario tiene seleccionada preferencia de moneda `'BS'` en `localStorage`, porque las transacciones de cuentas `USD` dejan `amount_bs=0`. En `detalle_cuenta.html` (líneas 57-59), en cambio, la cuenta `USD` muestra correctamente `balance_real_usd $` en ambas vistas.
2. **`opening_balance_transaction_amounts` vs. `create_initial_balance_transaction`:** En `organizations/amounts.py`, la función `opening_balance_transaction_amounts` sí calcula `amount_bs` para `CURRENCY_USD`, pero `create_initial_balance_transaction` (líneas 78-85) solo invoca `opening_balance_transaction_amounts` para cuentas `BS` (para `USD` asigna únicamente `real_dollars` y deja `amount_bs=0` y `amount_usd=0`).
3. **Diferencia en renderizado de modales para `Viewer` entre `/categorias/` y `/configuracion/categorias/`:** En `configuracion_categorias.html` el bloque completo de modales (`#catModal`, `#catDeleteModal`) está envuelto en `{% if not user_is_viewer %}`, mientras que `categorias.html` y `cuentas.html` sí renderizan el HTML del modal en el DOM ocultando solo los botones disparadores y el botón `submit`.
4. **Centros de Costo (`CostCenter`) sin UI en vistas de organización y sin filtro de proyectos compartidos en `detalle_cuenta`:** La administración de `CostCenter` corresponde a `/superadmin/centros-costo/` (`012-centros-costo-superadmin`) y `/admin/`, y en `detalle_cuenta` el selector de proyectos solo lista `Project.objects.filter(organization=org)` (no incluye proyectos compartidos por otras organizaciones).
5. **Ausencia de `@requiere_cuenta` en `/categorias/` y `/configuracion/categorias/`:** Ambas vistas permiten operar aunque la organización no tenga cuentas creadas aún (solo requieren `org_id` en sesión).
6. **Eliminación de cuentas (`Account`) en cascada sin auditoría por transacción:** `Account.delete()` borra en cascada todas sus `Transaction` sin crear entradas `TransactionAuditLog(action='deleted')` por cada movimiento eliminado (aunque `post_delete` en `TransactionPhoto` sí limpia sus archivos adjuntos).

---

## 8. Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna adicional (la administración de `CostCenter` en `superadmin_panel` está especificada en `012-centros-costo-superadmin`).
