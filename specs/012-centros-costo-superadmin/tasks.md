# Tareas: Gestión de Centros de Costo por Organización en Superadmin (`012-centros-costo-superadmin`)

## Implementado

- [x] **T1 — Formulario `SuperadminCostCenterForm` con validación de unicidad e integridad transaccional**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`, `CA-2.3`
  - **Archivos:** `superadmin_panel/forms.py`
  - **Verificación:** Limpia espacios en `code`/`name`, valida unicidad `(organization, code__iexact)` excluyendo la instancia editada y rechaza reasignar `organization` si `transactions.exists()`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest superadmin_panel/tests.py -k "SuperadminCostCenterTests" -p no:cacheprovider`

- [x] **T2 — Vistas `@superadmin_required`, rutas y eventos `debug_event` para CRUD de centros de costo**
  - **Criterios vinculados:** `CA-1.1`, `CA-2.1`, `CA-2.2`, `CA-2.3`, `CA-3.1`, `RF-01`, `RF-02`, `RNF-01`
  - **Archivos:** `superadmin_panel/views.py`, `superadmin_panel/urls.py`
  - **Verificación:** `centros_costo` lista organizaciones con conteos anotados; `guardar_centro_costo` crea/edita y `eliminar_centro_costo` borra en `transaction.atomic()` preservando transacciones (`SET_NULL`); `GET` sobre mutaciones redirige; todo protegido con `@superadmin_required`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest superadmin_panel/tests.py -k "SuperadminCostCenterTests" -p no:cacheprovider`

- [x] **T3 — Plantilla `centros_costo.html`, integración de navegación en `superadmin_panel` y JS compartido `initOrgAccordion`**
  - **Criterios vinculados:** `CA-1.2`, `CA-1.3`, `CA-2.1`, `CA-2.3`, `CA-3.1`, `RNF-02`
  - **Archivos:** `templates/superadmin_panel/centros_costo.html`, `templates/base.html`, `templates/superadmin_panel/dashboard.html`, `templates/superadmin_panel/organizaciones.html`, `static/js/superadmin_panel/superadmin.js`, `static/css/superadmin_panel/superadmin.css`
  - **Verificación:** Expone navegación en sidebar, tarjeta en dashboard y botón por organización; agrupa por organización con búsqueda/acordeón compartido sin comentarios `{# #}` multilínea y modales de crear/editar/eliminar.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest superadmin_panel/tests.py organizations/tests.py -k "SuperadminCostCenterTests or comentarios_django" -p no:cacheprovider`

- [x] **T4 — Cobertura de pruebas automatizadas en `superadmin_panel/tests.py`**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-2.1`, `CA-2.2`, `CA-2.3`, `CA-3.1`, `RF-01`
  - **Archivos:** `superadmin_panel/tests.py`
  - **Verificación:** Pasa toda la clase `SuperadminCostCenterTests` junto al resto de la suite del repositorio.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest -p no:cacheprovider -q`

---

## Pendiente (solo documentación)

- Ninguna tarea pendiente.
