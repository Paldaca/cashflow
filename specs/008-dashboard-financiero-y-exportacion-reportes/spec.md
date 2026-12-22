# Especificación: Dashboard Financiero y Exportación de Reportes (`008-dashboard-financiero-y-exportacion-reportes`)

## 1. Resumen y Problema que Resuelve
Provee la vista de entrada dentro de una organización activa (`Resumen Financiero` en `/home/`) y el motor de reportería descargable en PDF y Excel (`.xlsx`) sobre transacciones filtradas.

Resuelve dos necesidades de análisis y rendición de cuentas:
1. Ofrecer en una sola pantalla el estado histórico consolidado de la organización (KPIs de balance, ingresos, gastos y pendientes por moneda), gráficos analíticos con selector de pista monetaria (`BCV`, `Dólares`, `Euros`), tasas BCV/paralelo vigentes y las últimas 10 transacciones.
2. Exportar en formatos portables (`PDF` horizontal y `XLSX` con fórmulas de saldo acumulado y estilos) exactamente la misma selección filtrada que el usuario inspecciona en `Transacciones`, `Detalle de Cuenta` o `Detalle de Proyecto`.

---

## 2. Usuarios y Actores
- **Usuario `Editor` y Usuario `Viewer`:** Ambos tienen acceso completo de lectura al Resumen Financiero (`/home/`) y pueden descargar reportes PDF/XLSX (ninguna de estas vistas muta datos).
- **Usuario en organización sin cuentas propias:** Puede acceder a `/home/` sin ser bloqueado por `@requiere_cuenta` (mostrando el bloque BCV por defecto cuando aún no hay cuentas), mientras que las exportaciones PDF/XLSX están protegidas con `@requiere_cuenta`.

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Mostrar en `/home/` los KPIs globales históricos (Balance, Ingresos, Gastos y totales `pendiente`) separados por moneda activa de la organización (`BS`, `USD`, `EUR`), activando el bloque `BS` por defecto si la organización aún no tiene cuentas.
- Renderizar hasta 4 gráficos ApexCharts (`Evolución del Balance`, `Ingresos vs Gastos`, `Gastos por Categoría` y, cuando `localStorage.show_costcenter_chart !== 'no'`, `Gastos por Centro de Costo`) compartidos entre Inicio (`/home/`), `Transacciones`, `Mis Cuentas` (`detalle_cuenta`) y `Proyectos` (`detalle_proyecto`), usando en `/home/` el selector `?view_mode=bcv|real|eur`, en `detalle_cuenta` la moneda de la cuenta y ocultando inicialmente los gráficos en `Transacciones` y `Mis Cuentas` tras un botón con persistencia (`Visualizar gráficos` / `Ocultar gráficos`).
- Mostrar las tasas oficiales (`USD` y `EUR` BCV) y paralelas vigentes con respaldo asíncrono en navegador (`/bcv/rates/`) si el render inicial falló (`"--"`).
- Exportar reportes `PDF` (ReportLab) y `XLSX` (openpyxl) adaptados al `report_type` (`bcv`, `real`, `eur`) aplicando exactamente los filtros de búsqueda, categorías, centro de costo, cuenta, proyecto, organización, estado, pista (`tx_filter`) y periodo/rango de fechas.
- Proteger las exportaciones filtradas por `project` verificando que la organización activa sea dueña o compartida **y** que el usuario tenga `ProjectUserAccess`.

### No-Objetivos
- Filtrar por rango de fechas el Resumen Financiero `/home/` (los KPIs y gráficos del dashboard calculan sobre todo el histórico de la organización).
- Mezclar monedas distintas dentro de un mismo reporte descargable o dentro de un mismo gráfico (si `tx_filter` contradice `report_type`, el reporte sale vacío).
- Enviar reportes automáticamente por correo electrónico o programarlos en segundo plano.

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Resumen Financiero de la organización (`/home/`)
Como usuario dentro de una organización activa, quiero ver los balances por moneda, gráficos, tasas del día y movimientos recientes para conocer la salud financiera actual.

- **CA-1.1 (Acceso sin organización activa vs. con organización sin cuentas):**
  - **Given** un usuario autenticado,
  - **When** accede a `/home/` sin `org_id` en sesión, o con un `org_id` válido sin cuentas creadas,
  - **Then** sin `org_id` redirige a `dashboard`; con `org_id` responde HTTP `200` (aun sin cuentas) mostrando el bloque BCV en `0` (`currency_flags(set()) -> has_bs=True`).
- **CA-1.2 (KPIs globales históricos y pendientes por moneda):**
  - **Given** una organización con cuentas en una o más monedas (`BS`, `USD`, `EUR`) y transacciones completadas, parciales o pendientes,
  - **When** el usuario abre `/home/`,
  - **Then** las tarjetas `VISTA GLOBAL`, `Ingresos` y `Gastos` muestran las filas únicamente de las monedas en que la organización tiene cuentas (sumando comisiones al gasto y descontándolas del balance), más el desglose `Pendiente:` cuando existan movimientos con `status='pendiente'`.
- **CA-1.3 (Selector de moneda de gráficos, preferencia de centro de costo y reutilización en secciones operativas):**
  - **Given** transacciones en múltiples pistas monetarias en la organización o en una cuenta/proyecto específico,
  - **When** el usuario abre `/home/` (cambiando `?view_mode=bcv|real|eur`, donde `Dólares` y `Euros` solo se ofrecen si `has_usd`/`has_eur`), o consulta `Transacciones` (`/transacciones/`), `Mis Cuentas` (`/cuentas/detalle/<acc_id>/`) o `Proyectos` (`/proyectos/detalle/<proj_id>/`),
  - **Then** `get_chart_data` calcula la evolución diaria acumulada, totales ingresos/gastos, distribución por categoría y porcentajes por centro de costo; en todas las 4 secciones el gráfico `Gastos por Centro de Costo` se incluye cuando `localStorage.show_costcenter_chart !== 'no'` (ocultándose en caso contrario y ajustando la rejilla a 3 columnas); y en `Transacciones` y `Mis Cuentas` (`detalle_cuenta`) la sección de gráficos permanece inicialmente oculta bajo un botón junto a los botones de reportes que alterna `"Visualizar gráficos"` y `"Ocultar gráficos"` con persistencia en `localStorage` por usuario y sección, actualizándose dinámicamente ante filtros AJAX.
- **CA-1.4 (Tasas de cambio vigentes con degradación elegante y refresco JS):**
  - **Given** la tarjeta `Tasas de Cambio` en `/home/`,
  - **When** `as_dashboard_rates()` responde correctamente, o lanza excepción por indisponibilidad externa,
  - **Then** en caso exitoso muestra `USD BCV`, `USD Paralelo`, `EUR BCV` y `EUR Paralelo`; si falla, la vista responde `200` igualmente con `"--"` y el script cliente consulta `/bcv/rates/` para poblar `USD BCV` y `EUR BCV` si están disponibles.
- **CA-1.5 (Listado de transacciones recientes):**
  - **Given** transacciones registradas en la organización activa,
  - **When** se renderiza `/home/`,
  - **Then** se listan hasta las 10 transacciones más recientes ordenadas por `-date, -id`.

### HU-2: Filtrado unificado y exportación de reportes PDF y Excel
Como usuario autorizado de una organización desbloqueada, quiero exportar en PDF o Excel las transacciones filtradas en la moneda seleccionada para compartir o archivar balances.

- **CA-2.1 (Aplicación de filtros y etiqueta en `_get_report_data`):**
  - **Given** parámetros GET equivalentes a los filtros web (`report_type`, `tx_filter`, `category`, `cost_center`, `account`, `project`, `organization`, `status`, `search`, `filter_type`, `date_from`, `date_to`),
  - **When** se solicitan `/transacciones/exportar-pdf/` o `/transacciones/exportar-xlsx/`,
  - **Then** el queryset filtra por las condiciones enviadas aplicando `.distinct()` ante búsqueda o categorías M2M, prioriza `date_from`/`date_to` sobre `filter_type`, ordena ascendentemente por `date, id`, calcula `report_totals` netos (`monto - comisión`) y construye `filter_label` reflejando con precisión todos y únicamente los filtros activos aplicados (`Proyecto`, `Organización` solo dentro de proyecto, `Cuenta`, `Tipo`, `Categorías`, `Centro de Costo`, `Estado`, `Búsqueda` y `Rango`/`Desde`/`Hasta` o `Período`), devolviendo `"Todas"` si no hay filtros y cero filas si `tx_filter` (`bcv`/`real`/`eur`) contradice `report_type`.
- **CA-2.2 (Autorización de exportación filtrada por proyecto):**
  - **Given** un parámetro `?project=<proj_id>` en la solicitud de exportación,
  - **When** la organización activa es dueña o compartida **y** el usuario tiene `ProjectUserAccess`,
  - **Then** exporta las transacciones del proyecto (permitiendo además acotar por `?organization=`); si carece de acceso, `_get_report_data` retorna queryset vacío con etiqueta `"Sin Acceso"`.
- **CA-2.3 (Generación de PDF con ReportLab y columnas configurables):**
  - **Given** una solicitud a `GET /transacciones/exportar-pdf/` (con parámetros opcionales `include_rate`, `include_status`, `include_organization`, `include_filters` por defecto `1`, e `include_cost_center` por defecto `0`),
  - **When** `report_type` es `bcv` (hasta 7 columnas: obligatorias `Fecha`, `Descripción`, `Monto (BS)`, `Monto (USD)`, y opcionales `Tasa` según `include_rate`, `Centro de Costo` según `include_cost_center` y `Estado` según `include_status`) o `real`/`eur` (hasta 5 columnas: obligatorias `Fecha`, `Descripción`, `Monto (Dólares)`/`Monto (Euros)`, y opcionales `Centro de Costo` según `include_cost_center` y `Estado` según `include_status`), sin columnas `Referencia` ni `Notas`,
  - **Then** responde `Content-Type: application/pdf` con adjunto `balance_general_<org>_YYYYMMDD.pdf` en carta horizontal, omitiendo el renglón `"Organización:"` si `include_organization=0` y el renglón `"Filtro aplicado:"` si `include_filters=0`, aplicando colores verde/rojo por signo, color por estado (si está visible), formato `código - nombre` (o `---`) en `Centro de Costo` con escape XML seguro en textos dinámicos y fila final `"BALANCE TOTAL:"` alineada a las columnas presentes (cuando hay transacciones).
- **CA-2.4 (Generación de Excel `.xlsx` con openpyxl y columnas configurables):**
  - **Given** una solicitud a `GET /transacciones/exportar-xlsx/` (con parámetros opcionales `include_rate`, `include_status`, `include_organization`, `include_filters` por defecto `1`, e `include_cost_center` por defecto `0`),
  - **When** `report_type` es `bcv` (hasta 9 columnas: `Fecha`, `Descripción`, `Monto (BS)`, opcional `Tasa`, `Monto (USD)`, opcional `Estado`, opcional `Centro de Costo`, `Categoría`, `Saldo Acumulado`) o `real`/`eur` (hasta 7 columnas: `Fecha`, `Descripción`, `Monto (Dólares)`/`Monto (Euros)`, opcional `Estado`, opcional `Centro de Costo`, `Categoría`, `Saldo Acumulado`), sin columnas `Referencia` ni `Notas`,
  - **Then** responde `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` con adjunto `balance_general_<org>_YYYYMMDD.xlsx`, encabezado estilizado, omitiendo la fila `"Organización:"` si `include_organization=0` y la fila `"Filtro aplicado:"` si `include_filters=0`, filas inmovilizadas (`freeze_panes`), `Centro de Costo` (`código - nombre` o `---`) cuando `include_cost_center=1`, `Categoría` (CSV), `Saldo Acumulado` con fórmula Excel `=SUM(...)` apuntando a la letra dinámica de la columna de monto, y fila final `"BALANCE TOTAL:"` (cuando hay transacciones).
- **CA-2.5 (Modal previo de personalización, persistencia y visibilidad de opciones por moneda):**
  - **Given** los menús de exportación a PDF o Excel en `Transacciones`, `Detalle de Proyecto` y `Detalle de Cuenta`,
  - **When** existen cuentas (o transacciones de proyecto) en bolívares (`has_bs`), dólares (`has_usd`) y/o euros (`has_eur`), y el usuario hace clic en una opción de reporte disponible (`bcv`, `real` o `eur`),
  - **Then** en `Transacciones` y `Detalle de Proyecto` únicamente se muestran las opciones de reporte cuyas monedas están presentes (`has_bs`, `has_usd`, `has_eur`), y al abrir el modal (`reportOptionsModal`) inicializa las casillas opcionales con la última selección confirmada en `localStorage.report_column_prefs` (por defecto `Tasa`, `Estado`, `Organización` en el encabezado y `Filtros aplicados` marcados, y `Centro de Costo` desmarcado; conservando `Fecha`, `Descripción` y `Montos` marcados sin opción a deseleccionar, y `Tasa` visible solo para `bcv`); al confirmar con **Generar Reporte**, persiste la selección en `localStorage.report_column_prefs` y abre el reporte con `include_rate`, `include_status`, `include_cost_center`, `include_organization` e `include_filters`.

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** El nombre de archivo de ambos reportes sigue el patrón `balance_general_<org.name>_<YYYYMMDD>.<pdf|xlsx>` y tanto la fecha del archivo como el encabezado `"Generado el: DD/MM/YYYY HH:MM"` se calculan en hora local (`America/Caracas`, vía `timezone.localtime()`).
- **RF-02:** En `get_chart_data`, el cálculo de `evo_series` acumula diariamente `Sum(amount - fee)` ordenado cronológicamente por `date` y redondeado a 2 decimales.
- **RF-03:** En `exportar_xlsx_transacciones`, las fechas se escriben como objetos `date` nativos con formato `DD/MM/YYYY` y las columnas numéricas conservan formatos `#,##0.00` (`#,##0.0000` para tasa).

### Requisitos No Funcionales
- **RNF-01 (Generación en memoria):** Ambos exportadores construyen el documento en un `BytesIO()` en memoria sin escribir archivos temporales en disco.
- **RNF-02 (Estabilidad de datos M2M):** `_get_report_data` aplica `.distinct()` en búsquedas textuales y filtros de categorías, y `exportar_xlsx_transacciones` usa `prefetch_related('categories')` para evitar N+1 al serializar categorías por fila.

---

## 6. Casos Límite
- **Exportación sin transacciones coincidentes:** Tanto el PDF como el XLSX se generan correctamente con encabezados y metadatos de filtro, omitiendo la fila `"BALANCE TOTAL:"`.
- **Reporte solicitado por `project` con `report_type=bcv` pero con filtro web `tx_filter=real`:** La guarda `if tx_filter in ('bcv', 'real', 'eur') and tx_filter != report_type` vacía el queryset para ser coherente con la vista filtrada.
- **Organización nueva sin cuentas accediendo a `/home/`:** `organization_currencies(org_id)` devuelve `set()`, y `currency_flags` activa `has_bs=True` mostrando `0,00` en el bloque BCV para no dejar vacías las tarjetas KPI.

---

## 7. Observaciones sobre Comportamientos Actuales
1. **Tabla `"Transacciones Recientes"` en `home.html` omite `USD` reales y `EUR`:** En `templates/organizations/home.html` (líneas 296-305), cada fila de `recent_transactions` renderiza únicamente `tx.amount_usd` y `tx.amount_bs`, mostrando `$0,00 (0,00 Bs.)` para transacciones registradas en cuentas en Dólares (`real_dollars`) o Euros (`amount_eur`).
2. **Pie de tarjeta de tasas en `home.html` hardcodeado a `bcv.org.ve`:** La línea `"Fuente: bcv.org.ve"` en `home.html` (línea 268) es estática, aunque las tasas paralelas vengan de `ve.dolarapi.com` o el scraping oficial haya hecho fallback a `dolarapi`. Además, el fallback JS `updateRatesFrontend()` solo actualiza `val-usd-bcv` y `val-eur-bcv` (no las tasas paralelas).
3. **Plantilla huérfana `templates/organizations/reportes/transacciones_pdf.html`:** Existe en el repositorio sin ninguna referencia en vistas ni tests (remanente previo a la migración a ReportLab).
4. **Cálculo redundante en `home_organizacion`:** `home_organizacion` ejecuta consultas agregadas por separado para `totals`, `pending_totals`, `totals_all`, `totals_pending` y `recent_transactions` sobre el mismo queryset base.
5. **Validación de parámetro `date_from`/`date_to` sin control de formato:** En `_get_report_data`, valores no fecha en `date_from`/`date_to` distintos de `'None'` podrían propagar `ValidationError` del ORM de Django.
6. **Validación mínima de textos dinámicos en ReportLab:** `exportar_pdf_transacciones` escapa con `xml.sax.saxutils.escape` los campos dinámicos (`org.name`, `filter_label` y `trans.description`) al construir `Paragraph`, manteniendo únicamente pendiente un saneamiento equivalente en otras vistas heredadas si las hubiera.

---

## 8. Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna (el comportamiento actual del dashboard y de ambos exportadores está completamente verificado en código y tests).
