# Progreso de Migración Documental a Spec-Driven Development (SDD)

> **Restricción activa:** Migración exclusivamente documental. Prohibido modificar, borrar, mover o renombrar código de producción, tests, configuración, dependencias, scripts, migraciones, CI/CD o assets. Solo se crean archivos Markdown nuevos en `.specify/` y `specs/`.

## Estado Global por Fases

| Fase | Descripción | Estado | Entregable principal |
|------|-------------|--------|----------------------|
| Fase 1 | Análisis del proyecto e inventario de features | Completada | `specs/_progress.md` + resumen de arquitectura |
| Fase 2 | Constitución técnica del proyecto | Completada | `.specify/memory/constitution.md` |
| Fase 3 | Especificaciones por feature (por lotes 1–4) | Completada | `specs/NNN-nombre-feature/{spec,plan,tasks}.md` |
| Fase 4 | Verificación de consistencia global | Completada | Informe de auditoría SDD (`CRITICAL`..`LOW`) |

---

## Inventario de Features Identificadas

| ID | Carpeta (`specs/`) | Tamaño | Lote | Dependencias | Estado |
|----|--------------------|--------|------|--------------|--------|
| 001 | `001-autenticacion-y-perfiles` | M | Lote 1 | Ninguna | revisada |
| 002 | `002-tasas-cambio-bcv` | M | Lote 1 | Ninguna | revisada |
| 003 | `003-organizaciones-y-alcance-sesion` | S | Lote 1 | `001` | revisada |
| 004 | `004-cuentas-y-categorias` | M | Lote 2 | `001`, `002`, `003` | revisada |
| 005 | `005-transacciones-y-auditoria` | L | Lote 2 | `002`, `003`, `004` | revisada |
| 006 | `006-fotos-adjuntas-transacciones` | M | Lote 2 | `005` | revisada |
| 007 | `007-proyectos-valuaciones-y-enlaces-publicos` | L | Lote 3 | `003`, `004`, `005` | revisada |
| 008 | `008-dashboard-financiero-y-exportacion-reportes` | M | Lote 3 | `002`, `004`, `005`, `007` | revisada |
| 009 | `009-panel-superadmin` | L | Lote 4 | `001`, `002`, `003`, `004`, `005`, `007` | revisada |
| 010 | `010-integracion-portal-embed` | S | Lote 4 | `001`, `003` | revisada |
| 011 | `011-notificaciones-actualizaciones` | S | Nueva feature SDD | `001`, `009`, `010` | implementada y verificada |
| 012 | `012-centros-costo-superadmin` | M | Nueva feature SDD | `001`, `004`, `005`, `009` | implementada y verificada |

---

## Planificación de Lotes (Fase 3 — Completada)

- **Lote 1 — Núcleo transversal y contexto organizacional (Revisado):** `001`, `002`, `003`
- **Lote 2 — Estructura financiera y motor transaccional (Revisado):** `004`, `005`, `006`
- **Lote 3 — Gestión de proyectos, analítica y reportería (Revisado):** `007`, `008`
- **Lote 4 — Gobierno global e integración con ecosistema Paldaca (Revisado):** `009`, `010`

---

## Decisiones Tomadas y Registro de Sesión

1. **2026-12-09 (Fases 1 y 2):** Análisis inicial, suite verificada (`118 passed`), aprobación de `.specify/memory/constitution.md`, confirmación de Coolify como despliegue vigente (limpieza legacy Namecheap pospuesta a post-SDD) y `CostCenter` en `superadmin_panel` como nueva feature futura.
2. **2026-12-09 (Fase 3 — Lotes 1 a 4):** Documentadas las 10 features (`001`..`010`) y cerrados todos los `[NEEDS CLARIFICATION]` (`001` registro vía superadmin, `002` BCV bajo demanda hasta futura programación diaria, `003` futura centralización de alta de organizaciones en superadmin, `007` futura restricción de enlaces compartidos solo a `Editor`).
3. **2026-12-09 (Fase 4 — Verificación de consistencia):**
   - Verificada trazabilidad bidireccional 100 % entre los `103` criterios de aceptación (`CA-*`) y las `66` tareas (`T*`/`TD*`) en `001`..`010`.
   - Verificada consistencia de todos los `plan.md` respecto a `.specify/memory/constitution.md` (desviaciones existentes declaradas explícitamente).
   - Verificado que ningún criterio de aceptación describe comportamiento deseado futuro en lugar del comportamiento actual.
   - Verificados `git status -uall` y `git diff`: cero modificaciones fuera de `.specify/` y `specs/`.

4. **2026-12-09 (Feature `011-notificaciones-actualizaciones` — Diseño SDD e Implementación):**
   - Confirmado por el usuario el diseño propuesto (gestión en `/superadmin/actualizaciones/`, toast exclusivo para usuarios regulares hasta pulsar `×`).
   - Implementados modelos `SystemUpdateNotice`/`SystemUpdateDismissal`, migraciones `0003` y `0004` (semilla `"Novedad: Implementadas mejoras de estabilidad en CashFlow :)"`), context processor, endpoint de cierre, UI toast, gestión en `superadmin_panel` y `accounts/test_update_toast.py`.
5. **2026-12-10 (Riesgo HIGH #1 — Endurecimiento de secretos y nuevo flujo de enlaces compartidos en `007`):**
   - Actualizada `constitution.md` (`R7.1`, `R7.6`, retirada de Sección 11.3 resuelta) y `specs/007-proyectos-valuaciones-y-enlaces-publicos/` (`spec.md`, `plan.md`, `tasks.md`).
   - Eliminados fallbacks/credenciales literales en `CashFlow/settings.py` (exige `SECRET_KEY` válida en producción), `CashFlow/db.py`, `create_superuser.py` (lee `DJANGO_SUPERUSER_*` del entorno) y `organizations/views.py` (`PROJECT_SHARE_PASSWORD`).
   - Implementado flujo de enlaces compartidos exclusivo para `Editor` (`@viewer_restricted`, botón/modal ocultos para `Viewer`), sin contraseña maestra al abrir el modal y con contraseña obligatoria por enlace (`ProjectShareLink.password_hash`) verificada al receptor en `proyecto_publico`.
6. **2026-12-10 (Limpieza de artefactos legacy Namecheap / cPanel / Passenger / Render):**
   - Eliminados `.github/workflows/deploy.yml`, `.cpanel.yml`, `passenger_wsgi.py`, `.user.ini.example`, `build.sh`, `scripts/run_cron_bcv.sh` y `logs/CRON.md`.
   - Limpiado `.onrender.com` del fallback de `ALLOWED_HOSTS` en `CashFlow/settings.py`, eliminada la referencia `.user.ini` en `.dockerignore` y actualizados `CLAUDE.md`, `inicio.txt`, `constitution.md` y `specs/002-tasas-cambio-bcv/` para reflejar únicamente el despliegue vigente en Coolify.
7. **2026-12-11 (Ajustes en `008`: tipografía Rubik, hora local Caracas, reportes sin Referencia/Notas, filtros precisos y modal de columnas):**
   - Actualizada `specs/008-dashboard-financiero-y-exportacion-reportes/` (`spec.md`, `plan.md`, `tasks.md`), `templates/base.html`/`reset.css` (`Rubik`) y `organizations/views.py`.
   - Eliminadas las columnas `Referencia` y `Notas` en `exportar_pdf_transacciones` y `exportar_xlsx_transacciones` manteniendo el diseño existente, corregida la etiqueta `"Filtro aplicado:"` en `_get_report_data`, añadido escape XML en `Paragraph` y sincronizados los enlaces de exportación en plantillas/JS.
   - Añadido modal `reportOptionsModal` (`report_options_modal.html` + `report_modal.js`) en `transacciones.html`, `detalle_proyecto.html` y `detalle_cuenta.html` con columnas obligatorias bloqueadas (`Fecha`, `Descripción`, `Montos`), opcionales (`Tasa` en BCV, `Estado`, `Centro de Costo`) y opciones de encabezado para mostrar/ocultar `"Organización:"` y `"Filtro aplicado:"` (`include_rate`, `include_status`, `include_cost_center`, `include_organization`, `include_filters`), persistiendo la última selección confirmada en `localStorage.report_column_prefs` y condicionando las opciones de reporte por moneda (`{% if has_bs %}`, `{% if has_usd %}`, `{% if has_eur %}`) en `transacciones.html` y `detalle_proyecto.html` (actualizado también `specs/007`).
8. **2026-12-11 (Feature `012-centros-costo-superadmin` — Diseño SDD e Implementación CRUD de Centros de Costo):**
   - Especificada `specs/012-centros-costo-superadmin/` (`spec.md`, `plan.md`, `tasks.md`) e implementado el módulo CRUD por organización en `/superadmin/centros-costo/` (`superadmin_panel/forms.py`, `views.py`, `urls.py`, `centros_costo.html`, navegación en `base.html`/`dashboard.html`/`organizaciones.html`, acordeón compartido `initOrgAccordion` en `superadmin.js` y tests `SuperadminCostCenterTests`).
9. **2026-12-22 (Unificación de gráficos en `Inicio`, `Transacciones`, `Mis Cuentas` y `Proyectos`):**
   - Actualizadas `specs/004`, `specs/005`, `specs/007` y `specs/008`.
   - Extraídos el helper `_build_charts_context` (`organizations/views.py`), el parcial `templates/organizations/partials/charts_grid.html` y el controlador `static/js/organizations/charts_panel.js` (`CFCharts`).
   - Incorporados los gráficos en `transacciones.html` y `detalle_cuenta.html` inicialmente ocultos tras el botón `"Visualizar gráficos"` / `"Ocultar gráficos"` junto a los botones de reportes con persistencia por usuario en `localStorage`, actualizado `detalle_proyecto.html` para incluir el gráfico `Gastos por Centro de Costo` cuando `localStorage.show_costcenter_chart !== 'no'`, y conectado el refresco AJAX en `transacciones.js`, `detalle_proyecto.js` y `Base/base.js`.

## Elementos `[NEEDS CLARIFICATION]` Abiertos

- Ninguno (`0` pendientes).
