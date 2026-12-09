# Plan Técnico (Estado Actual): Panel de Superadministración Global (`009-panel-superadmin`)

## 1. Enfoque Técnico y Arquitectura
La app `superadmin_panel/` no define modelos propios (`superadmin_panel/models.py` vacío); opera transversalmente sobre los modelos de `auth.User`, `accounts.Profile`, `BCV.ExchangeRateHistory` y `organizations.*`:
- **Aislamiento en dos puntos:**
  1. `SuperuserPanelMiddleware` (ubicado en `MIDDLEWARE` después de `PaldacaEmbedMiddleware` y `AuthenticationMiddleware`): intercepta todo `user.is_authenticated and user.is_superuser` fuera de `ALLOWED_PATH_PREFIXES` (`/superadmin/`, `/accounts/logout/`, `/accounts/password-reset/`, `/admin/`) más `/static/` y `/media/`.
  2. Decorador `@superadmin_required`: verifica autenticación y `is_superuser` (lanzando `PermissionDenied` → `403`), y ejecuta `clear_org_session(request)` para limpiar `org_id` y `org_name`.
- **Contexto visual dedicado:** `superadmin_panel.context_processors.superadmin_panel` evalúa `url_name.startswith('superadmin')` e inyecta `is_superadmin_panel` para que `templates/base.html` cambie el menú lateral al menú administrativo.
- **Wizard multi-entidad y matriz de permisos:** `crear_organizacion_wizard` y las vistas de acceso a proyectos operan dentro de `django.db.transaction.atomic()` reutilizando `organizations/amounts.py::create_initial_balance_transaction`.

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol en la feature |
|------|-------------------|
| `superadmin_panel/middleware.py` | `SuperuserPanelMiddleware` (confinamiento de superusuarios). |
| `superadmin_panel/decorators.py` | `@superadmin_required`. |
| `superadmin_panel/utils.py` | `clear_org_session(request)`. |
| `superadmin_panel/context_processors.py` | `superadmin_panel(request)` → `is_superadmin_panel`. |
| `superadmin_panel/forms.py` | `SuperadminUserCreateForm`, `SuperadminUserEditForm`, `SuperadminOrganizationForm`, `SuperadminOrganizationWizardForm`, `OrganizationAccessForm`, `ProjectAccessForm`, `BcvRateForm`. |
| `superadmin_panel/views.py` | Vistas de dashboard, usuarios, organizaciones/wizard, accesos a proyectos/matriz, tasas BCV (+ API JSON) y auditoría (+ snapshot). |
| `superadmin_panel/urls.py` | 19 rutas bajo `/superadmin/`. |
| `superadmin_panel/models.py`, `admin.py` | Archivos vacíos (sin modelos propios). |
| `CashFlow/settings.py` | Registro en `INSTALLED_APPS`, `MIDDLEWARE` y `TEMPLATES['OPTIONS']['context_processors']`. |
| `templates/base.html` | Renderizado del menú lateral de superadmin cuando `is_superadmin_panel=True`. |
| `templates/superadmin_panel/*.html` | `dashboard.html`, `usuarios.html`, `organizaciones.html`, `proyectos.html`, `tasas_bcv.html`, `auditoria.html` y `partials/auditoria_snapshot.html`. |
| `static/js/superadmin_panel/superadmin.js`, `static/css/superadmin_panel/superadmin.css` | Interactividad AJAX/modales (wizard, matriz de proyectos, calendario BCV, modal de instantánea) y estilos del panel. |
| `superadmin_panel/tests.py` | Clases `SuperadminPanelTests` (7 tests) y `SuperadminProjectAccessTests` (9 tests). |

---

## 3. Modelo de Datos y Contratos

### Contratos HTTP (bajo `/superadmin/`)
| Método y Ruta | Nombre URL | Respuesta / Efecto |
|---------------|------------|--------------------|
| `GET /superadmin/` | `superadmin_dashboard` | `200` con conteos globales (`organizations`, `users`, `accesses`, `projects`). |
| `GET /superadmin/usuarios/` | `superadmin_usuarios` | `200` listado de usuarios con `profile` y `orgs_count`. |
| `POST /superadmin/usuarios/guardar/` (`/<user_id>/`) | `superadmin_crear_usuario`, `superadmin_editar_usuario` | Crea/edita usuario y `Profile.edit` (protegiendo `is_superuser`/`is_active` propios). |
| `POST /superadmin/usuarios/eliminar/<user_id>/` | `superadmin_eliminar_usuario` | Elimina usuario (rechaza auto-eliminación). |
| `GET /superadmin/organizaciones/` | `superadmin_organizaciones` | `200` con organizaciones anotadas, formularios y `bcv_rate`. |
| `POST /superadmin/organizaciones/crear/` | `superadmin_crear_organizacion_wizard` | Alta atómica org + admins + cuentas + saldos iniciales; JSON (`200`/`400`) si AJAX o `302`. |
| `POST /superadmin/organizaciones/guardar/<org_id>/` | `superadmin_editar_organizacion` | Renombra organización y `302`. |
| `POST /superadmin/organizaciones/eliminar/<org_id>/` | `superadmin_eliminar_organizacion` | Elimina organización y `302`. |
| `POST /superadmin/organizaciones/<org_id>/accesos/` | `superadmin_accesos_organizacion` | Sincroniza `OrganizationAccess` de la org. |
| `GET /superadmin/proyectos/` | `superadmin_proyectos` | `200` con `org_rows` y `projects_data` agrupados por org. |
| `POST /superadmin/proyectos/<project_id>/accesos/` | `superadmin_accesos_proyecto` | Sincroniza `ProjectUserAccess` elegibles; `302` a `#org-<id>`. |
| `POST /superadmin/proyectos/matriz/<org_id>/` | `superadmin_matriz_accesos_proyectos` | Sincroniza matriz `proyectos propios × miembros`; `302` a `#org-<id>`. |
| `GET /superadmin/tasas-bcv/` | `superadmin_tasas_bcv` | `200` calendario mensual y últimos 15 registros BCV. |
| `GET /superadmin/tasas-bcv/api/` | `superadmin_tasas_bcv_api` | `200` JSON por `?date=` o `?year=&month=`; `400` si inválido. |
| `POST /superadmin/tasas-bcv/guardar/` | `superadmin_guardar_tasa_bcv` | `update_or_create` `ExchangeRateHistory(source='bcv')`. |
| `POST /superadmin/tasas-bcv/eliminar/<rate_id>/` | `superadmin_eliminar_tasa_bcv` | Elimina tasa `source='bcv'`. |
| `GET /superadmin/auditoria/` | `superadmin_auditoria` | `200` paginado (30/pág) con filtros `organization`, `action`, `search`. |
| `GET /superadmin/auditoria/<log_id>/instantanea/` | `superadmin_auditoria_snapshot` | `200` parcial HTML `auditoria_snapshot.html`. |

### Eventos de Logging (`debug_event`)
- `proyecto.accesos.actualizado` (`DEBUG`)
- `proyecto.accesos.matriz_actualizada` (`DEBUG`)

---

## 4. Dependencias Internas y Externas
- **Internas:**
  - `accounts.models.Profile` y `accounts.views.LoginView` (redirige superusuarios a `superadmin_dashboard`).
  - `BCV.models.ExchangeRateHistory` y `BCV.services.bcv_scrapper.get_rate_for_date`.
  - `organizations.models` (`Organization`, `OrganizationAccess`, `Account`, `Project`, `ProjectOrganizationAccess`, `ProjectUserAccess`, `Transaction`, `TransactionAuditLog`) y `organizations.amounts.create_initial_balance_transaction`.
  - `CashFlow.debug.debug_event` y `first_form_error`.
- **Externas:** Ninguna adicional a Django.

---

## 5. Decisiones Clave Inferidas
1. **Confinamiento estricto por middleware (`SuperuserPanelMiddleware`):** Evita que una cuenta superadmin acceda accidentalmente a vistas que requieren `session['org_id']` o `OrganizationAccess` y mezcle roles operativos con administración global.
2. **Preservación de accesos externos en la matriz por organización:** `actualizar_matriz_accesos_proyectos` opera exclusivamente sobre el conjunto `(proyectos de org) × (miembros de org)` para no revocar accidentalmente permisos otorgados a miembros de otras organizaciones en proyectos compartidos.
3. **Creación del usuario inicial y cuentas dentro del mismo `atomic()` del wizard:** Garantiza que una organización nunca quede creada sin administrador asignado o sin cuentas si falla cualquier validación intermedia.

---

## 6. Riesgos y Deuda Técnica (Informativo)
- Función sin uso `_resolve_account_amounts` en `superadmin_panel/views.py` (líneas 112-121).
- Falta cobertura automatizada directa para edición/eliminación de usuarios (incluyendo auto-edición), edición/eliminación de organizaciones, `actualizar_accesos_organizacion`, módulo `tasas_bcv` y visor `auditoria_transacciones` / `auditoria_snapshot`.
- `paldaca_embed` excluye `/superadmin/` de `PALDACA_EMBED_EXCLUDED_PREFIXES`, por lo que las rutas de superadmin nunca redirigen al shell del Portal.

---

## 7. Cumplimiento de `constitution.md`

| Regla | Estado | Detalle |
|-------|--------|---------|
| `R1.3`, `R3.6` (Aislamiento superadmin y orden de middlewares) | Cumple | `SuperuserPanelMiddleware` está tras `PaldacaEmbedMiddleware` y `@superadmin_required` limpia sesión org. |
| `R1.2` (Pistas monetarias aisladas en wizard) | Cumple | `SuperadminPanelTests::test_wizard_creates_bs_account` y `test_wizard_creates_usd_account_separately` lo verifican. |
| `R4.1`–`R4.4` (Convenciones y plantillas) | Cumple | FBVs en español, clases `cf-*`, sin comentarios `{# #}` multilínea. |
| `R5.1`–`R5.3` (Tests) | Cumple parcial | `superadmin_panel/tests.py` usa `TestCase` (nombres en inglés) con buena cobertura de permisos y matriz, faltando tests de tasas BCV y auditoría. |
| `R6.1`, `R6.4` (Logging y contratos JSON) | Cumple parcial | `proyecto.accesos.*` usa `debug_event` y los endpoints JSON usan `status=400`; otras mutaciones de superadmin solo usan `messages`. |
| `R8.6` (Atomicidad) | Cumple | Wizard y ambas vistas de accesos a proyectos ejecutan dentro de `transaction.atomic()`. |

---

## 8. Estrategia de Tests Existente
- **`superadmin_panel/tests.py` (`SuperadminPanelTests`, 7 tests):** Redirección en login de superusuario, bloqueo desde `dashboard`, HTTP `403` para usuario normal, acceso a listado de usuarios, bloqueo de auto-eliminación y wizard creando cuentas `BS` (con equivalente USD) y `USD` aislada.
- **`superadmin_panel/tests.py` (`SuperadminProjectAccessTests`, 9 tests):** Listado y estructura `projects_data`, `403` para no-superusuario, otorgar/revocar acceso por proyecto, ignorar no elegibles, elegibilidad de usuario en org compartida con `outside_count`, actualización masiva por matriz preservando accesos compartidos, redirección de `GET` y humo de `dashboard`/`organizaciones`.
