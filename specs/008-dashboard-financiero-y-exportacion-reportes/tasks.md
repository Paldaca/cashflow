# Tareas: Dashboard Financiero y Exportación de Reportes (`008-dashboard-financiero-y-exportacion-reportes`)

## Implementado

- [x] **T1 — Vista `home_organizacion` con KPIs globales por moneda, pendientes, tasas con fallback y 10 recientes**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-1.4`, `CA-1.5`
  - **Archivos:** `organizations/views.py`, `organizations/urls.py`, `organizations/templatetags/intcomma.py`, `templates/organizations/home.html`
  - **Verificación:** Calcula balances/ingresos/gastos/pendientes históricos por moneda, captura fallos en `as_dashboard_rates()` con respaldo JS a `/bcv/rates/` y lista las últimas 10 transacciones.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py -k "inicio_y_configuracion" -p no:cacheprovider`

- [x] **T2 — Motor analítico `get_chart_data`, parcial compartido de gráficos y soporte en Inicio, Transacciones, Mis Cuentas y Proyectos**
  - **Criterios vinculados:** `CA-1.3`, `RF-02`
  - **Archivos:** `organizations/views.py`, `templates/organizations/partials/charts_grid.html`, `static/js/organizations/charts_panel.js`, `templates/organizations/home.html`, `templates/organizations/transacciones.html`, `templates/organizations/detalle_cuenta.html`, `templates/organizations/detalle_proyecto.html`, `templates/organizations/configuracion.html`, `static/js/organizations/transacciones.js`, `static/js/organizations/detalle_proyecto.js`, `templates/base.html`
  - **Verificación:** Calcula `chart_data` por pista en Inicio, Transacciones, Detalle de Cuenta (moneda de la cuenta) y Detalle de Proyecto; incluye `Gastos por Centro de Costo` en las 4 secciones cuando `show_costcenter_chart !== 'no'`; oculta inicialmente los gráficos en Transacciones y Detalle de Cuenta bajo el botón `"Visualizar gráficos"`/`"Ocultar gráficos"` con persistencia por usuario en `localStorage` y refresco AJAX.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py organizations/test_requiere_cuenta.py -k "graficos or inicio_y_configuracion" -p no:cacheprovider`

- [x] **T3 — Agregador de filtros y autorización `_get_report_data`**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`
  - **Archivos:** `organizations/views.py`, `templates/organizations/detalle_cuenta.html`, `templates/organizations/transacciones.html`, `static/js/organizations/transacciones.js`, `static/js/organizations/detalle_proyecto.js`
  - **Verificación:** Aplica todos los filtros web con `.distinct()`, verifica pertenencia y `ProjectUserAccess` cuando hay `project`, detecta contradicción entre `tx_filter` y `report_type`, genera `filter_label` preciso para todos los filtros aplicados (`Proyecto`, `Organización` bajo proyecto, `Cuenta`, `Tipo`, `Categorías`, `Centro de Costo`, `Estado`, `Búsqueda` y fechas/periodo) y agrega `report_totals`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "test_get_report_data_aplica_filtros" -p no:cacheprovider`

- [x] **T4 — Exportador PDF con ReportLab (`exportar_pdf_transacciones`)**
  - **Criterios vinculados:** `CA-2.3`, `RF-01`, `RNF-01`
  - **Archivos:** `organizations/views.py`, `organizations/urls.py`
  - **Verificación:** Genera PDF horizontal en `BytesIO` con variantes `bcv` (hasta 7 columnas) o `real`/`eur` (hasta 5 columnas) sin `Referencia` ni `Notas`, respetando `include_rate`, `include_status`, `include_cost_center`, `include_organization` e `include_filters`, encabezado `"Generado el:"` en hora local (`America/Caracas`), escape XML en `Paragraph`, colores por signo/estado y fila de balance total.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py organizations/tests.py -k "exportar_pdf or exportar_reportes" -p no:cacheprovider`

- [x] **T5 — Exportador Excel `.xlsx` con openpyxl (`exportar_xlsx_transacciones`)**
  - **Criterios vinculados:** `CA-2.4`, `RF-01`, `RF-03`, `RNF-01`, `RNF-02`
  - **Archivos:** `organizations/views.py`, `organizations/urls.py`
  - **Verificación:** Genera libro Excel en `BytesIO` con `freeze_panes`, `prefetch_related('categories')`, encabezado `"Generado el:"` en hora local (`America/Caracas`), variantes `bcv` (hasta 9 columnas) o `real`/`eur` (hasta 7 columnas) sin `Referencia` ni `Notas`, respetando `include_rate`, `include_status`, `include_cost_center`, `include_organization` e `include_filters`, `Saldo Acumulado` con fórmula `=SUM(...)` dinámica y fila de balance total.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py organizations/tests.py -k "exportar_xlsx or exportar_reportes" -p no:cacheprovider`

- [x] **T6 — Modal de personalización de columnas y filtros aplicados para reportes**
  - **Criterios vinculados:** `CA-2.5`
  - **Archivos:** `templates/organizations/partials/report_options_modal.html`, `static/js/organizations/report_modal.js`, `templates/organizations/transacciones.html`, `templates/organizations/detalle_proyecto.html`, `templates/organizations/detalle_cuenta.html`
  - **Verificación:** Intercepta el clic en los botones/enlaces de descarga PDF y Excel, limita las opciones visibles de `Transacciones` y `Detalle de Proyecto` según `has_bs`/`has_usd`/`has_eur`, muestra `Fecha`, `Descripción` y `Montos` marcados sin opción a deseleccionar, permite activar/desactivar `Tasa` (solo en `bcv`), `Estado`, `Centro de Costo` y las opciones de encabezado (`Organización:` y `Filtro aplicado:`), persiste las preferencias confirmadas en `localStorage.report_column_prefs` para futuros reportes y abre el reporte en pestaña nueva con los parámetros elegidos.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "test_exportar_reportes_columnas_y_filtros_opcionales or test_reportes_visibles_segun_monedas_de_cuentas" -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD1 — Registrar criterios actuales sin cobertura directa de test (`home_organizacion` y rechazo de acceso por `?project=` en `_get_report_data`)**
  - **Criterios vinculados:** `CA-1.2`, `CA-1.3`, `CA-1.4`, `CA-1.5`, `CA-2.1` (`tx_filter != report_type`), `CA-2.2`
  - **Verificación documental:** Mantener documentadas en `plan.md` (Sección 6 y Sección 8) las rutas de código sin test directo en `organizations/tests.py`.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py organizations/test_requiere_cuenta.py -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Actualizar la tabla de `Transacciones Recientes` en `templates/organizations/home.html` para mostrar `real_dollars` y `amount_eur` cuando corresponda según la cuenta de la transacción.
- Añadir guarda `if not org_id: return redirect('dashboard')` al inicio de `_get_report_data` (o en las dos vistas exportadoras) para evitar `404` cuando falte organización en sesión.
- Escapar caracteres XML (`escape()`) al construir `Paragraph` en otras vistas si aplica, y añadir tests automatizados para `home_organizacion` y rechazo de `?project=` sin acceso.
- Eliminar la plantilla huérfana `templates/organizations/reportes/transacciones_pdf.html` (y las dependencias sin uso de `requirements.txt`), y añadir tests automatizados para `home_organizacion`, `exportar_pdf_transacciones` y `exportar_xlsx_transacciones`.
