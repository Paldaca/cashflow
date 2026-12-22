# Tareas: Proyectos, Valuaciones y Enlaces Públicos Compartidos (`007-proyectos-valuaciones-y-enlaces-publicos`)

## Implementado

- [x] **TD1 — Resolver aclaración sobre permisos de `Viewer` en enlaces públicos (`compartir_proyecto`, `eliminar_enlace_compartido`)**
  - **Criterios vinculados:** `CA-4.1`, `CA-4.2`
  - **Archivos:** `specs/007-proyectos-valuaciones-y-enlaces-publicos/spec.md`
  - **Verificación documental:** Aclarado el 2026-12-09: la generación y eliminación de enlaces compartidos deberá restringirse únicamente a `Editor` en un cambio futuro (por ahora la spec refleja el comportamiento actual sin `@viewer_restricted`).
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "TransactionAccessTest" -p no:cacheprovider`

- [x] **T1 — Modelos `Project`, `ProjectOrganizationAccess`, `ProjectUserAccess`, `Valuation` y `ProjectShareLink`**
  - **Criterios vinculados:** `CA-1.1`, `CA-3.1`, `CA-4.1`, `RF-01`
  - **Archivos:** `organizations/models.py`, `organizations/migrations/`, `organizations/admin.py`
  - **Verificación:** Persiste proyectos, compartición multi-org/usuario con restricciones únicas, valuaciones y tokens únicos de enlace público.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "TransactionAccessTest" -p no:cacheprovider`

- [x] **T2 — Listado y CRUD de proyectos (`lista_proyectos`, `guardar_proyecto`, `eliminar_proyecto`)**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-1.3`
  - **Archivos:** `organizations/views.py`, `organizations/forms.py`, `organizations/urls.py`, `templates/organizations/proyectos.html`, `static/js/organizations/proyectos.js`
  - **Verificación:** Filtra proyectos por org + `ProjectUserAccess`, anota balances totales por pista con subconsultas, crea `ProjectUserAccess` al creador y restringe edición/borrado a `Editor` de la org propietaria.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py -k "proyecto" -p no:cacheprovider`

- [x] **T3 — Detalle consolidado de proyecto (`detalle_proyecto`) multi-organización con KPIs y gráficos**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`
  - **Archivos:** `organizations/views.py`, `templates/organizations/detalle_proyecto.html`, `templates/organizations/partials/charts_grid.html`, `static/js/organizations/charts_panel.js`, `static/js/organizations/detalle_proyecto.js`
  - **Verificación:** Exige pertenencia/compartición + `ProjectUserAccess` (`404` si falta), consolida transacciones de todas las orgs con acceso, renderiza filtros, KPIs, gráficos ApexCharts (incluyendo `Gastos por Centro de Costo` cuando está habilitado y actualización AJAX) y selector multi-org en modal de transacción.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_kpi_conversion_bs.py organizations/tests.py -k "kpi_de_proyecto or graficos" -p no:cacheprovider`

- [x] **T4 — CRUD y cálculo de avance de valuaciones (`guardar_valuacion`, `eliminar_valuacion`, `ValuationForm`)**
  - **Criterios vinculados:** `CA-3.1`, `CA-3.2`
  - **Archivos:** `organizations/views.py`, `organizations/forms.py`, `organizations/urls.py`, `templates/organizations/detalle_proyecto.html`
  - **Verificación:** Calcula conversión dual con `daily_rate > 0`, valida acceso al proyecto en creación/edición/eliminación, restringe mutaciones a `Editor` y anota `covered_usd`/`covered_bs` y `progress` (`<= 100%`).
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "valuation_visibility" -p no:cacheprovider`

- [x] **T5 — Generación, listado, revocación y vista pública de enlaces compartidos protegidos por contraseña individual y rol `Editor`**
  - **Criterios vinculados:** `CA-4.1`, `CA-4.2`, `CA-4.3`, `RF-01`, `RF-02`, `RF-03`
  - **Archivos:** `organizations/models.py`, `organizations/migrations/0024_projectsharelink_password_hash.py`, `organizations/views.py`, `organizations/urls.py`, `templates/organizations/detalle_proyecto.html`, `templates/organizations/proyecto_publico_acceso.html`, `templates/organizations/proyecto_publico.html`, `templates/organizations/enlace_publico_invalido.html`, `static/js/organizations/proyecto_publico.js`
  - **Verificación:** Solo `Editor` ve el botón/modal y puede invocar `compartir_proyecto`/`listar_enlaces_compartidos`/`eliminar_enlace_compartido` (`@viewer_restricted`); cada enlace exige contraseña definida al crearlo (`password_hash` con `make_password`); `proyecto_publico` exige contraseña en `proyecto_publico_acceso.html` (`403` si falla, PRG + `unlocked_share_links` en sesión si acierta) y responde `404` si la firma falla, el enlace fue revocado o carece de `password_hash`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_project_share.py organizations/test_requiere_cuenta.py -p no:cacheprovider`

- [x] **T6 — Endurecimiento de secretos de configuración y script de superusuario por variables de entorno**
  - **Criterios vinculados:** `CA-4.1`, `RF-03` (trazabilidad `constitution.md` `R7.1`)
  - **Archivos:** `CashFlow/settings.py`, `CashFlow/db.py`, `create_superuser.py`, `Dockerfile`, `organizations/test_project_share.py`
  - **Verificación:** `resolve_secret_key` exige `SECRET_KEY` válida (no vacía ni `django-insecure-*`) cuando `DJANGO_ENV=production` (`Dockerfile` usa clave efímera exclusiva en `collectstatic`); `CashFlow/db.py` elimina `'RAG'`/`'12345'`; `create_superuser.py` lee `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL` y `DJANGO_SUPERUSER_PASSWORD`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_project_share.py -k "secret or db or superuser" -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD2 — Registrar criterios actuales sin cobertura directa de tests (CRUD de proyectos y valuaciones)**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-1.3`, `CA-2.2`, `CA-3.1`
  - **Verificación documental:** Mantener documentadas en `plan.md` (Sección 6 y Sección 8) las rutas de CRUD de `Project` y `Valuation` aún sin tests HTTP dedicados.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py organizations/test_kpi_conversion_bs.py organizations/test_requiere_cuenta.py organizations/test_project_share.py -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Añadir `total_balance_eur` en `templates/organizations/proyectos.html`, opciones `report_type=eur` en `detalle_proyecto.html` y renderizado de `amount_eur` en `proyecto_publico.html`.
- Extraer la lógica compartida de filtrado y cálculo de valuaciones entre `detalle_proyecto` y `proyecto_publico` a un helper común, y reutilizar `apply_dual_currency_amounts` en `ValuationForm.clean()`.
- Añadir tests automatizados para creación/edición/eliminación de proyectos y valuaciones.
