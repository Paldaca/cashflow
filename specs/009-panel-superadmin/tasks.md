# Tareas: Panel de Superadministración Global (`009-panel-superadmin`)

## Implementado

- [x] **T1 — Confinamiento `SuperuserPanelMiddleware`, `@superadmin_required`, `clear_org_session` y menú lateral**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`
  - **Archivos:** `superadmin_panel/middleware.py`, `superadmin_panel/decorators.py`, `superadmin_panel/utils.py`, `superadmin_panel/context_processors.py`, `CashFlow/settings.py`, `templates/base.html`
  - **Verificación:** Redirige superusuarios fuera de rutas permitidas, limpia `org_id`/`org_name`, responde `403` a no-superusuarios y activa menú superadmin.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest superadmin_panel/tests.py -k "SuperadminPanelTests or non_superuser_forbidden" -p no:cacheprovider`

- [x] **T2 — Dashboard de métricas globales y CRUD de usuarios con autoprotección**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`
  - **Archivos:** `superadmin_panel/views.py`, `superadmin_panel/forms.py`, `superadmin_panel/urls.py`, `templates/superadmin_panel/dashboard.html`, `templates/superadmin_panel/usuarios.html`
  - **Verificación:** Renderiza conteos globales, crea/edita usuarios sincronizando `Profile.edit` y bloquea auto-eliminación o auto-desactivación del superadmin actual.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest superadmin_panel/tests.py -k "usuarios or delete_self or dashboard_and_org" -p no:cacheprovider`

- [x] **T3 — Gestión de organizaciones, accesos `OrganizationAccess` y wizard atómico de creación**
  - **Criterios vinculados:** `CA-3.1`, `CA-3.2`, `RF-02`, `RF-03`, `RNF-01`
  - **Archivos:** `superadmin_panel/views.py`, `superadmin_panel/forms.py`, `superadmin_panel/urls.py`, `organizations/amounts.py`, `templates/superadmin_panel/organizaciones.html`, `static/js/superadmin_panel/superadmin.js`
  - **Verificación:** Wizard crea organización + usuarios + cuentas (`BS`/`USD`/`EUR`) + saldos iniciales en `atomic()`, soportando respuesta JSON AJAX o redirect HTML, más edición, borrado y accesos de miembros.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest superadmin_panel/tests.py -k "wizard" -p no:cacheprovider`

- [x] **T4 — Gestión individual y por matriz de accesos a proyectos (`ProjectUserAccess`)**
  - **Criterios vinculados:** `CA-4.1`, `CA-4.2`, `CA-4.3`, `RNF-01`, `RNF-02`
  - **Archivos:** `superadmin_panel/views.py`, `superadmin_panel/forms.py`, `superadmin_panel/urls.py`, `templates/superadmin_panel/proyectos.html`, `static/js/superadmin_panel/superadmin.js`
  - **Verificación:** Lista proyectos por organización con `outside_count`, valida elegibilidad en proyectos propios/compartidos, actualiza por proyecto o matriz en `atomic()` preservando accesos externos y emite `debug_event`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest superadmin_panel/tests.py -k "SuperadminProjectAccessTests" -p no:cacheprovider`

- [x] **T5 — Gestión manual de tasas BCV (calendario, API y CRUD) y visor de auditoría de transacciones**
  - **Criterios vinculados:** `CA-5.1`, `CA-5.2`, `RF-01`
  - **Archivos:** `superadmin_panel/views.py`, `superadmin_panel/forms.py`, `superadmin_panel/urls.py`, `templates/superadmin_panel/tasas_bcv.html`, `templates/superadmin_panel/auditoria.html`, `templates/superadmin_panel/partials/auditoria_snapshot.html`, `static/js/superadmin_panel/superadmin.js`
  - **Verificación:** Expone calendario y API JSON (`400` ante entrada inválida), guarda/elimina tasas `source='bcv'`, pagina auditoría (30/pág) con filtros y carga parcial HTML del `snapshot`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest superadmin_panel/tests.py -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD1 — Registrar criterios actuales sin cobertura directa de test en `superadmin_panel` (edición de usuarios/organizaciones, `tasas_bcv` y `auditoria`)**
  - **Criterios vinculados:** `CA-2.1` (creación/edición de usuarios), `CA-2.2` (auto-edición), `CA-3.2`, `CA-5.1`, `CA-5.2`
  - **Verificación documental:** Mantener documentada en `plan.md` (Sección 6 y Sección 8) la ausencia de pruebas automatizadas sobre `guardar_usuario`, `guardar_organizacion`, `eliminar_organizacion`, `actualizar_accesos_organizacion`, `tasas_bcv*` y `auditoria*`.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest superadmin_panel/tests.py -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Eliminar el helper muerto `_resolve_account_amounts` en `superadmin_panel/views.py` (líneas 112-121).
- Alinear el filtro de usuarios elegibles en `organizaciones()` (`is_active=True` o indicador visual de inactivos) con `SuperadminOrganizationWizardForm`.
- Añadir `debug_event` en mutaciones de usuarios, organizaciones y tasas BCV, e implementar la futura feature de gestión de `CostCenter` por organización dentro de este panel (previa especificación).
- Añadir pruebas automatizadas en `superadmin_panel/tests.py` para `guardar_usuario`, `actualizar_accesos_organizacion`, `tasas_bcv_api`, `guardar_tasa_bcv` y `auditoria_transacciones`/`auditoria_snapshot`.
