# Plan Técnico (Estado Actual): Dashboard Financiero y Exportación de Reportes (`008-dashboard-financiero-y-exportacion-reportes`)

## 1. Enfoque Técnico y Arquitectura
La funcionalidad se divide en dos flujos dentro de `organizations/views.py`:
1. **Dashboard financiero (`home_organizacion` + `get_chart_data`):**
   - Agrega todo el histórico de `Transaction` de la organización activa mediante `balance_aggregates()` y `currency_totals(..., with_count=True)`, repitiendo el cálculo sobre `status='pendiente'`.
   - Consulta `as_dashboard_rates()` dentro de un `try/except` tolerante a fallos.
   - Selecciona la pista de gráficos con `filter_by_track(base_qs, view_mode)` y construye series JSON en `get_chart_data` para ser renderizadas en cliente por `ApexCharts`.
2. **Motor de reportería (`_get_report_data` + `exportar_pdf_transacciones` + `exportar_xlsx_transacciones`):**
   - `_get_report_data(request)` centraliza los filtros GET compartidos con `lista_transacciones` y `detalle_proyecto`, construye la cadena `filter_label` y agrega totales netos por pista.
   - `exportar_pdf_transacciones` usa `reportlab.platypus` (`SimpleDocTemplate` en `landscape(letter)`, `Table`, `Paragraph`) sobre un `BytesIO`.
   - `exportar_xlsx_transacciones` usa `openpyxl` (`Workbook`, `PatternFill`, `Font`, `Border`, `freeze_panes` y fórmulas `=SUM(...)` de saldo acumulado) sobre un `BytesIO`.

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol en la feature |
|------|-------------------|
| `organizations/views.py` | `CHART_MODE_FIELDS`, `get_chart_data`, `_build_charts_context`, `DecimalEncoder`, `home_organizacion`, `lista_transacciones`, `detalle_cuenta`, `detalle_proyecto`, `_get_report_data`, `exportar_pdf_transacciones`, `exportar_xlsx_transacciones`. |
| `organizations/urls.py` | Rutas `'home/'`, `'transacciones/exportar-pdf/'`, `'transacciones/exportar-xlsx/'`. |
| `organizations/templatetags/intcomma.py` | Filtros `intcomma` (2 decimales) e `intcomma_rate` (2–4 decimales) con formato `1.234,56`. |
| `templates/organizations/home.html` | Tarjetas KPI, tasas, tabla de 10 recientes e inclusión del parcial compartido `partials/charts_grid.html` (`view_mode=bcv|real|eur`). |
| `templates/organizations/partials/charts_grid.html`, `static/js/organizations/charts_panel.js` | Parcial HTML y controlador JS compartido (`CFCharts`) que renderiza hasta 4 gráficos ApexCharts (incluyendo `Gastos por Centro de Costo` según `localStorage.show_costcenter_chart`), gestiona el botón colapsable con persistencia (`Visualizar gráficos` / `Ocultar gráficos`) y actualiza series ante recargas AJAX. |
| `templates/organizations/transacciones.html`, `templates/organizations/detalle_proyecto.html`, `templates/organizations/detalle_cuenta.html` | Enlaces de exportación PDF/XLSX con sincronización de filtros activos (`transacciones.js` y `detalle_proyecto.js`), inclusión de `report_options_modal.html` y `partials/charts_grid.html` (colapsable en `transacciones.html` y `detalle_cuenta.html`). |
| `templates/organizations/partials/report_options_modal.html`, `static/js/organizations/report_modal.js` | Modal previo de selección de columnas (`Fecha`, `Descripción`, `Montos` obligatorias; `Tasa` en BCV, `Estado` y `Centro de Costo` opcionales) y visibilidad de texto de organización y filtros aplicados en el encabezado (`include_rate`, `include_status`, `include_cost_center`, `include_organization`, `include_filters`), con persistencia en `localStorage.report_column_prefs`. |
| `templates/organizations/reportes/transacciones_pdf.html` | Plantilla HTML huérfana (sin uso actual). |
| `templates/base.html`, `static/js/Base/base.js` | Carga de `ApexCharts` CDN y función `applyCurrencyPreference()`. |
| `organizations/tests.py` | `test_get_report_data_aplica_filtros` (líneas 217-322). |
| `organizations/test_requiere_cuenta.py` | Verifica que `home_organizacion` es accesible sin cuentas y que `exportar_pdf_transacciones`/`exportar_xlsx_transacciones` están protegidas por `@requiere_cuenta`. |

---

## 3. Modelo de Datos y Contratos

### Contratos HTTP
| Método y Ruta | Nombre URL | Decoradores | Respuesta / Efecto |
|---------------|------------|-------------|--------------------|
| `GET /home/` | `home_organizacion` | `@login_required` | `302` a `dashboard` sin `org_id`; `200` con KPIs, `chart_data`, `rates` y `recent_transactions[:10]`. Acepta `?view_mode=bcv\|real\|eur`. |
| `GET /transacciones/exportar-pdf/` | `exportar_pdf_transacciones` | `@login_required`, `@requiere_cuenta` | `200` `application/pdf` (`attachment; filename="balance_general_<org>_<YYYYMMDD>.pdf"`). Acepta `include_rate`, `include_status`, `include_cost_center`, `include_organization`, `include_filters` (`1`/`0`). |
| `GET /transacciones/exportar-xlsx/` | `exportar_xlsx_transacciones` | `@login_required`, `@requiere_cuenta` | `200` `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` (`attachment; filename="balance_general_<org>_<YYYYMMDD>.xlsx"`). Acepta `include_rate`, `include_status`, `include_cost_center`, `include_organization`, `include_filters` (`1`/`0`). |

### Estructura de `chart_data` (`get_chart_data`)
- `cat_labels`, `cat_series`, `cat_colors`: gastos (`< 0`) agrupados por categoría (etiqueta `"Sin categoría"` y color `#000000` si no tiene).
- `cc_labels`, `cc_percentages`: gastos con `cost_center__isnull=False` expresados en porcentaje sobre el total de gastos con centro de costo.
- `total_income`, `total_expense`: ingresos (`> 0`) y `abs(egresos) + comisiones`.
- `evo_labels` (`YYYY-MM-DD`), `evo_series`: saldo acumulado cronológico diario (`Sum(amount - fee)`).

---

## 4. Dependencias Internas y Externas
- **Internas:** `002` (`as_dashboard_rates`, `/bcv/rates/`), `003` (`session['org_id']`, `@requiere_cuenta`, `localStorage.show_costcenter_chart` / `currency_pref`), `004` (`Account`, `Category`, `CostCenter`), `005` (`Transaction`, `balance_aggregates`, `currency_totals`, `filter_by_track`), `007` (`Project`, `ProjectOrganizationAccess`, `ProjectUserAccess`, reutilización de `get_chart_data` y botones de exportación).
- **Externas:** `reportlab==4.5.1`, `openpyxl==3.1.5` y `ApexCharts` vía CDN (`https://cdn.jsdelivr.net/npm/apexcharts`).

---

## 5. Decisiones Clave Inferidas
1. **Selector de moneda por gráfico (`view_mode`) pero KPIs simultáneos:** Los gráficos de líneas/barras/torta no tienen sentido sumando Bs., USD y EUR en una misma serie sin tasa única, por lo que `home_organizacion` aísla una pista por pestaña mientras las tarjetas KPI muestran cada moneda en su propia fila.
2. **Migración a `ReportLab` en memoria en reemplazo de HTML-to-PDF:** Evita dependencias del sistema operativo en Docker (`wkhtmltopdf`/`weasyprint`/Cairo), quedando `templates/organizations/reportes/transacciones_pdf.html` y librerías como `html5lib`/`cssselect2` en `requirements.txt` como vestigio de la implementación anterior.
3. **Uso de fórmulas `=SUM(...)` en Excel para `Saldo Acumulado`:** Permite que al editar o auditar celdas en Excel el saldo corrido se recalcule dinámicamente dentro de la hoja.

---

## 6. Riesgos y Deuda Técnica (Informativo)
- `home.html` no renderiza `real_dollars` ni `amount_eur` en la tabla de `Transacciones Recientes`.
- `_get_report_data` no tiene guarda `if not org_id: return redirect('dashboard')` antes de `get_object_or_404(Organization, id=org_id)` (si un usuario autenticado sin `org_id` llamara a las vistas de exportación, `@requiere_cuenta` deja pasar cuando `not org_id` y `get_object_or_404` devolvería `404`).
- `exportar_pdf_transacciones` escapa `org.name`, `filter_label` y `trans.description` con `xml.sax.saxutils.escape` antes de construir `Paragraph` en ReportLab.
- Faltan tests automatizados que ejecuten `home_organizacion` con distintos `view_mode` y que verifiquen el rechazo de acceso en `?project=` sobre los exportadores.

---

## 7. Cumplimiento de `constitution.md`

| Regla | Estado | Detalle |
|-------|--------|---------|
| `R1.2`, `R2.5`, `R2.6` (4 pistas, ReportLab/openpyxl, formato numérico) | Cumple | Separa las 4 pistas en `get_chart_data` y exportadores; usa ReportLab, openpyxl e `intcomma`. |
| `R3.3`, `R3.4` (Sesión y `@requiere_cuenta`) | Cumple parcial | `home_organizacion` redirige sin `org_id` y no lleva `@requiere_cuenta`; los exportadores llevan `@requiere_cuenta`, pero `_get_report_data` asume `org_id` presente sin redirigir a `dashboard`. |
| `R4.1`–`R4.4` (Convenciones, sin `{# #}` multilínea) | Cumple | Cumplido en vistas, filtros y plantillas. |
| `R5.3` (Tests en español y permisos) | Cumple parcial | Existe `test_get_report_data_aplica_filtros` y tests de bloqueo en `test_requiere_cuenta.py`; faltan tests directos de `home_organizacion`, PDF y XLSX. |
| `R9.2` (Librerías justificadas con versión fijada) | Cumple | `reportlab==4.5.1` y `openpyxl==3.1.5` fijadas en `requirements.txt` (remanentes previos anotados en Sección 11.3 de `constitution.md`). |

---

## 8. Estrategia de Tests Existente
- **`organizations/tests.py::test_get_report_data_aplica_filtros`:** Usa `RequestFactory` para verificar `_get_report_data` sin filtros, por categoría, por búsqueda, por rango `date_from`/`date_to`, por `cost_center` (validando `filter_label`) y por código de centro de costo en `search`.
- **`organizations/test_requiere_cuenta.py`:** Verifica que `home_organizacion` responde `200` sin cuentas y que `exportar_pdf_transacciones` y `exportar_xlsx_transacciones` redirigen a `lista_cuentas` cuando la organización no tiene cuentas.
