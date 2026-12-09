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
  - **Archivos:** `organizations/views.py`, `templates/organizations/detalle_proyecto.html`, `static/js/organizations/detalle_proyecto.js`
  - **Verificación:** Exige pertenencia/compartición + `ProjectUserAccess` (`404` si falta), consolida transacciones de todas las orgs con acceso, renderiza filtros, KPIs, 3 gráficos ApexCharts y selector multi-org en modal de transacción.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_kpi_conversion_bs.py -k "kpi_de_proyecto" -p no:cacheprovider`

- [x] **T4 — CRUD y cálculo de avance de valuaciones (`guardar_valuacion`, `eliminar_valuacion`, `ValuationForm`)**
  - **Criterios vinculados:** `CA-3.1`, `CA-3.2`
  - **Archivos:** `organizations/views.py`, `organizations/forms.py`, `organizations/urls.py`, `templates/organizations/detalle_proyecto.html`
  - **Verificación:** Calcula conversión dual con `daily_rate > 0`, valida acceso al proyecto en creación/edición/eliminación, restringe mutaciones a `Editor` y anota `covered_usd`/`covered_bs` y `progress` (`<= 100%`).
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "valuation_visibility" -p no:cacheprovider`

- [x] **T5 — Generación, listado, revocación y vista pública de enlaces compartidos**
  - **Criterios vinculados:** `CA-4.1`, `CA-4.2`, `CA-4.3`, `RF-02`, `RF-03`
  - **Archivos:** `organizations/views.py`, `organizations/urls.py`, `templates/organizations/proyecto_publico.html`, `templates/organizations/enlace_publico_invalido.html`, `static/js/organizations/proyecto_publico.js`, `CashFlow/settings.py`
  - **Verificación:** Firma token con `PROJECT_SHARE_SALT`, valida `PROJECT_SHARE_PASSWORD`, registra `ProjectShareLink`, permite listar y revocar enlaces de proyectos del usuario, y sirve `/proyectos/compartido/<token>/` en modo solo lectura (`404` si firma inválida o revocado).
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py -k "listar_enlaces_compartidos" -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD2 — Registrar criterios actuales sin cobertura directa de tests (CRUD de proyectos/valuaciones y flujo completo de `proyecto_publico`)**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-1.3`, `CA-2.2`, `CA-3.1`, `CA-4.1`, `CA-4.2`, `CA-4.3`
  - **Verificación documental:** Mantener documentadas en `plan.md` (Sección 6 y Sección 8) las rutas de código aún sin tests HTTP dedicados.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py organizations/test_kpi_conversion_bs.py organizations/test_requiere_cuenta.py -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Mover `PROJECT_SHARE_PASSWORD` de literal en `organizations/views.py` a variable de entorno en `CashFlow/settings.py`.
- Añadir `total_balance_eur` en `templates/organizations/proyectos.html`, opciones `report_type=eur` en `detalle_proyecto.html` y renderizado de `amount_eur` en `proyecto_publico.html`.
- Extraer la lógica compartida de filtrado y cálculo de valuaciones entre `detalle_proyecto` y `proyecto_publico` a un helper común, y reutilizar `apply_dual_currency_amounts` en `ValuationForm.clean()`.
- Añadir tests automatizados para creación/edición/eliminación de proyectos y valuaciones, generación/revocación de enlaces y acceso público válido vs. revocado/alterado.
