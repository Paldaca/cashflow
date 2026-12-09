# Tareas: Dashboard Financiero y Exportación de Reportes (`008-dashboard-financiero-y-exportacion-reportes`)

## Implementado

- [x] **T1 — Vista `home_organizacion` con KPIs globales por moneda, pendientes, tasas con fallback y 10 recientes**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-1.4`, `CA-1.5`
  - **Archivos:** `organizations/views.py`, `organizations/urls.py`, `organizations/templatetags/intcomma.py`, `templates/organizations/home.html`
  - **Verificación:** Calcula balances/ingresos/gastos/pendientes históricos por moneda, captura fallos en `as_dashboard_rates()` con respaldo JS a `/bcv/rates/` y lista las últimas 10 transacciones.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py -k "inicio_y_configuracion" -p no:cacheprovider`

- [x] **T2 — Motor analítico `get_chart_data` y selector `view_mode` en dashboard (`ApexCharts`)**
  - **Criterios vinculados:** `CA-1.3`, `RF-02`
  - **Archivos:** `organizations/views.py`, `templates/organizations/home.html`, `templates/base.html`
  - **Verificación:** Filtra transacciones por pista (`bcv`, `real`, `eur`) mediante `filter_by_track`, genera series JSON de categorías, centros de costo, ingresos/gastos y evolución acumulada, y respeta `show_costcenter_chart`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py -k "inicio_y_configuracion" -p no:cacheprovider`

- [x] **T3 — Agregador de filtros y autorización `_get_report_data`**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`
  - **Archivos:** `organizations/views.py`
  - **Verificación:** Aplica todos los filtros web con `.distinct()`, verifica pertenencia y `ProjectUserAccess` cuando hay `project`, detecta contradicción entre `tx_filter` y `report_type`, genera `filter_label` y agrega `report_totals`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "test_get_report_data_aplica_filtros" -p no:cacheprovider`

- [x] **T4 — Exportador PDF con ReportLab (`exportar_pdf_transacciones`)**
  - **Criterios vinculados:** `CA-2.3`, `RF-01`, `RNF-01`
  - **Archivos:** `organizations/views.py`, `organizations/urls.py`
  - **Verificación:** Genera PDF horizontal en `BytesIO` con variantes de 8 columnas (`bcv`) o 6 columnas (`real`/`eur`), colores por signo/estado y fila de balance total.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py -k "exportar_pdf" -p no:cacheprovider`

- [x] **T5 — Exportador Excel `.xlsx` con openpyxl (`exportar_xlsx_transacciones`)**
  - **Criterios vinculados:** `CA-2.4`, `RF-01`, `RF-03`, `RNF-01`, `RNF-02`
  - **Archivos:** `organizations/views.py`, `organizations/urls.py`
  - **Verificación:** Genera libro Excel en `BytesIO` con `freeze_panes`, `prefetch_related('categories')`, columnas `Estado`/`Categoría`/`Saldo Acumulado` con fórmula `=SUM(...)` y fila de balance total.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py -k "exportar_xlsx" -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD1 — Registrar criterios actuales sin cobertura directa de test (`home_organizacion`, generación binaria PDF/XLSX y acceso por proyecto en `_get_report_data`)**
  - **Criterios vinculados:** `CA-1.2`, `CA-1.3`, `CA-1.4`, `CA-1.5`, `CA-2.1` (`tx_filter != report_type`), `CA-2.2`, `CA-2.3`, `CA-2.4`
  - **Verificación documental:** Mantener documentadas en `plan.md` (Sección 6 y Sección 8) las rutas de código y contratos de salida binaria sin test directo en `organizations/tests.py`.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py organizations/test_requiere_cuenta.py -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Actualizar la tabla de `Transacciones Recientes` en `templates/organizations/home.html` para mostrar `real_dollars` y `amount_eur` cuando corresponda según la cuenta de la transacción.
- Añadir guarda `if not org_id: return redirect('dashboard')` al inicio de `_get_report_data` (o en las dos vistas exportadoras) para evitar `404` cuando falte organización en sesión.
- Escapar caracteres XML (`escape()`) al construir `Paragraph` en `exportar_pdf_transacciones` para evitar errores de ReportLab ante búsquedas o nombres con `<` o `&`.
- Eliminar la plantilla huérfana `templates/organizations/reportes/transacciones_pdf.html` (y las dependencias sin uso de `requirements.txt`), y añadir tests automatizados para `home_organizacion`, `exportar_pdf_transacciones` y `exportar_xlsx_transacciones`.
